import json
import subprocess


def discover_storage_devices():

    try:
        result = subprocess.run(
            [
                "lsblk",
                "--json",
                "-d",
                "-o",
                "NAME,TYPE,SIZE,MODEL,ROTA,TRAN"
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=10
        )

        data = json.loads(result.stdout)

        devices = []

        for device in data.get("blockdevices", []):

            if device.get("type") != "disk":
                continue

            rota = device.get("rota")

            devices.append({
                "device": f"/dev/{device['name']}",
                "name": device.get("name"),
                "model": device.get("model"),
                "size": device.get("size"),
                "rotational": (
                    bool(int(rota))
                    if rota is not None else None
                ),
                "interface": device.get("tran")
            })

        return devices

    except subprocess.TimeoutExpired:
        return []

    except (subprocess.CalledProcessError, json.JSONDecodeError):
        return []
