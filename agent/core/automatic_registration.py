"""First-run registration client. Credentials never appear in UI or logs."""
import base64
import ctypes
import ipaddress
import json
import os
import platform
import secrets
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

AGENT_VERSION = "1.0.0"
POLL_SECONDS = 10
REGISTRATION_PATH = "/api/v1/agent/registration-requests"


class RegistrationError(Exception):
    def __init__(self, message, retry_after=10):
        super().__init__(message)
        self.retry_after = retry_after


def default_directory():
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ICTMaintenanceAgent"
    return Path.home() / ".ict-maintenance-agent"


def validate_backend(value):
    value = value.strip().rstrip("/")
    parsed = urlsplit(value)
    if parsed.scheme not in ("https", "http") or not parsed.hostname:
        raise ValueError("Enter a valid backend address, including http:// or https://.")
    if parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path:
        raise ValueError("Enter only the backend origin, without login information or URL paths.")
    try:
        parsed.port
    except ValueError:
        raise ValueError("Enter a valid server port.") from None
    if parsed.scheme == "http":
        try:
            is_local = ipaddress.ip_address(parsed.hostname).is_loopback
        except ValueError:
            is_local = parsed.hostname.lower() == "localhost"
        if not is_local:
            raise ValueError("Remote registration requires HTTPS. HTTP is allowed only for localhost testing.")
    return value


def _dpapi(data, decrypt=False):
    """Windows current-user DPAPI. No machine-wide decryption flag."""
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD),
                    ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

    buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    result = Blob()
    dll = ctypes.WinDLL("crypt32", use_last_error=True)
    fn = dll.CryptUnprotectData if decrypt else dll.CryptProtectData
    fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p,
                   ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                   wintypes.DWORD, ctypes.POINTER(Blob)]
    fn.restype = wintypes.BOOL
    if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise OSError("Windows credential protection failed.")
    try:
        return ctypes.string_at(result.pbData, result.cbData)
    finally:
        free = ctypes.WinDLL("kernel32").LocalFree
        free.argtypes = [ctypes.c_void_p]
        free.restype = ctypes.c_void_p
        free(result.pbData)


class StateStore:
    def __init__(self, directory=None):
        self.directory = Path(directory or default_directory())
        self.path = self.directory / "registration.state"

    @contextmanager
    def setup_lock(self):
        self.directory.mkdir(
            parents=True, exist_ok=True, mode=0o700
        )

        if os.name != "nt":
            os.chmod(self.directory, 0o700)

        fd = os.open(
            self.directory / "setup.lock",
            os.O_CREAT | os.O_RDWR,
            0o600
        )

        with os.fdopen(fd, "r+b") as lock:
            lock.seek(0)

            try:
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(
                        lock.fileno(),
                        msvcrt.LK_NBLCK,
                        1
                    )
                else:
                    import fcntl
                    fcntl.flock(
                        lock.fileno(),
                        fcntl.LOCK_EX | fcntl.LOCK_NB
                    )

            except OSError:
                raise RegistrationError(
                    "Another setup window is already open."
                ) from None

            yield

    def load(self):
        if not self.path.exists():
            return None
        if os.name != "nt":
            os.chmod(self.directory, 0o700)
            os.chmod(self.path, 0o600)
        raw = self.path.read_bytes()
        if os.name == "nt":
            if not raw.startswith(b"DPAPI1:"):
                raise RegistrationError("Unrecognized or unprotected Windows state file.")
            raw = _dpapi(base64.b64decode(raw[7:]), decrypt=True)
        state = json.loads(raw)
        if state.get("version") != 1:
            raise RegistrationError("Unsupported local registration state.")
        return state

    def save(self, state):
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        if os.name != "nt":
            os.chmod(self.directory, 0o700)
        raw = json.dumps(state, indent=2).encode("utf-8")
        if os.name == "nt":
            raw = b"DPAPI1:" + base64.b64encode(_dpapi(raw))
        fd, name = tempfile.mkstemp(prefix=".registration-", dir=self.directory)
        try:
            with os.fdopen(fd, "wb") as file:
                file.write(raw)
                file.flush()
                os.fsync(file.fileno())
            if os.name != "nt":
                os.chmod(name, 0o600)
            os.replace(name, self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)


def detect_device():
    manufacturer = model = None
    processor = platform.processor() or None
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"HARDWARE\DESCRIPTION\System\BIOS") as key:
                try:
                    manufacturer = winreg.QueryValueEx(key, "SystemManufacturer")[0]
                except OSError:
                    pass
                try:
                    model = winreg.QueryValueEx(key, "SystemProductName")[0]
                except OSError:
                    pass
            if not processor:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                    r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                    processor = winreg.QueryValueEx(key, "ProcessorNameString")[0]
        except OSError:
            pass
    elif platform.system() == "Linux":
        def read(path):
            try:
                return Path(path).read_text().strip() or None
            except OSError:
                return None
        manufacturer = read("/sys/class/dmi/id/sys_vendor")
        model = read("/sys/class/dmi/id/product_name")
        if not processor:
            info = read("/proc/cpuinfo") or ""
            processor = next((line.split(":", 1)[1].strip() for line in info.splitlines()
                              if line.startswith("model name") and ":" in line), None)
    ram = None
    try:
        import psutil
        ram = round(psutil.virtual_memory().total / (1024 ** 3), 2)
    except (ImportError, OSError):
        pass
    def cleaned(value, maximum):
        return str(value).strip()[:maximum] if value else None
    return {
        "computer_name": cleaned(platform.node(), 150) or "Computer",
        "manufacturer": cleaned(manufacturer, 100),
        "model": cleaned(model, 100),
        "processor": cleaned(processor, 250),
        "ram_gb": ram,
        "operating_system": cleaned(platform.system(), 100) or "Unknown",
        "os_version": cleaned(platform.version(), 500) or "Unknown",
        "architecture": cleaned(platform.machine(), 50) or "Unknown",
        "agent_version": AGENT_VERSION
    }


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class RegistrationClient:
    def __init__(self, store):
        self.store = store

    def begin(self, name, location, backend, previous=None):
        if not name.strip() or not location.strip():
            raise ValueError("Device name and location are required.")
        if len(name.strip()) > 150 or len(location.strip()) > 150:
            raise ValueError("Name and location must be 150 characters or fewer.")
        if previous and previous.get("status") not in ("REJECTED", "EXPIRED"):
            raise RegistrationError("An existing registration must be resumed rather than replaced.")
        state = {
            "version": 1,
            "backend_url": validate_backend(backend),
            "registration_token": secrets.token_urlsafe(48),
            "device_token": secrets.token_urlsafe(48),
            "status": "NEW",
            "request_id": None,
            "asset_id": None,
            "agent_id": None,
            "metadata": {
                **detect_device(),
                "device_id": previous["metadata"]["device_id"] if previous else str(uuid.uuid4()),
                "device_name": name.strip(),
                "location": location.strip()
            }
        }
        # Persist both credentials before sending anything over the network.
        self.store.save(state)
        return state

    def _post(self, backend, path, token, data=None):
        backend = validate_backend(backend)
        body = json.dumps(data).encode() if data is not None else b""
        req = Request(backend + path, data=body, method="POST",
                      headers={"Authorization": "Bearer " + token,
                               "Content-Type": "application/json",
                               "Accept": "application/json"})
        try:
            with build_opener(NoRedirect()).open(req, timeout=10) as response:
                payload = response.read(65537)
                if len(payload) > 65536:
                    raise RegistrationError("The server response is too large.")
                result = json.loads(payload)
        except HTTPError as error:
            messages = {
                401: "The registration credential was not accepted.",
                403: "The device is no longer authorized.",
                409: "Registration conflict. Ask the administrator to review existing requests.",
                422: "The server rejected the computer details.",
                429: "Too many requests. Waiting before retrying."
            }
            try:
                retry = max(10, min(300, int(error.headers.get("Retry-After", 10))))
            except (ValueError, TypeError):
                retry = 10
            raise RegistrationError(messages.get(error.code, f"Server returned HTTP {error.code}."), retry) from None
        except (URLError, TimeoutError, OSError):
            raise RegistrationError("Backend unavailable. The request is saved; retrying automatically.") from None
        except (ValueError, UnicodeError):
            raise RegistrationError("The backend returned an invalid response.") from None
        if not isinstance(result, dict):
            raise RegistrationError("The backend returned an invalid response.")
        return result

    def advance(self, state):
        if state["status"] in ("APPROVED", "REJECTED", "EXPIRED"):
            return state
        if not state.get("request_id"):
            path = REGISTRATION_PATH
            payload = {**state["metadata"], "device_token": state["device_token"]}
        else:
            path = REGISTRATION_PATH + "/status"
            payload = None
        result = self._post(state["backend_url"], path,
                            state["registration_token"], payload)
        status = result.get("status")
        if status not in ("PENDING", "APPROVED", "REJECTED", "EXPIRED"):
            raise RegistrationError("Unrecognized registration status.")
        try:
            request_id = str(uuid.UUID(result["id"]))
            if state.get("request_id") and request_id != state["request_id"]:
                raise ValueError()
            if status == "APPROVED":
                asset_id = str(uuid.UUID(result["asset_id"]))
                agent_id = str(uuid.UUID(result["agent_id"]))
            else:
                asset_id = agent_id = None
        except (ValueError, TypeError, KeyError, AttributeError):
            raise RegistrationError("The server returned inconsistent registration identifiers.") from None
        updated = {**state, "status": status, "request_id": request_id,
                   "asset_id": asset_id, "agent_id": agent_id,
                   "expires_at": result.get("expires_at"),
                   "decision_reason": str(result.get("decision_reason") or "")[:1000]}
        if status == "APPROVED":
            # The device secret was already saved; no secret needs to be transmitted back.
            updated.pop("registration_token", None)
        self.store.save(updated)
        return updated
