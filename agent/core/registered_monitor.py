"""Monitoring runner using an approved automatic-registration profile."""
import json
import logging
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from agent.core.automatic_registration import NoRedirect, validate_backend

FAST_INTERVAL = 30
HEALTH_INTERVAL = 600
HEARTBEAT_INTERVAL = 60
EVENT_INTERVAL = 600
MAX_QUEUE_RECORDS = 5000
MAX_QUEUE_BYTES = 32 * 1024 * 1024
MAX_SAMPLE_BYTES = 1024 * 1024


@dataclass(frozen=True)
class Delivery:
    kind: str
    code: int = 0
    retry_after: int = 0


class Transport:
    def __init__(self, backend, token):
        self.backend = validate_backend(backend)
        self._token = token

    def post(self, endpoint, payload):
        try:
            body = json.dumps(payload, allow_nan=False).encode("utf-8")
        except (ValueError, TypeError):
            return Delivery("rejected")
        request = Request(
            self.backend + endpoint,
            data=body,
            method="POST",
            headers={
                "Authorization": "Bearer " + self._token,
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
        )
        try:
            with build_opener(NoRedirect()).open(request, timeout=10) as response:
                data = json.loads(response.read(65537))
                if isinstance(data, dict) and data.get("status") == "success":
                    return Delivery("ok", response.status)
                return Delivery("temporary", response.status)
        except HTTPError as error:
            code = error.code
            if code in (401, 403):
                return Delivery("unauthorized", code)
            if code == 429:
                try:
                    delay = max(10, min(300, int(error.headers.get("Retry-After", 30))))
                except (ValueError, TypeError):
                    delay = 30
                return Delivery("temporary", code, delay)
            if code >= 500 or code in (408, 425):
                return Delivery("temporary", code)
            # Only confirmed data-validation/conflict errors are permanent.
            # A 404, unexpected redirect, or misconfigured server must not
            # silently erase queued measurements.
            if code in (400, 409, 413, 415, 422):
                return Delivery("rejected", code)
            return Delivery("temporary", code)
        except (URLError, TimeoutError, OSError, ValueError, UnicodeError):
            return Delivery("temporary")


class TelemetryQueue:
    """Persist first, then transmit. Remove only after a confirmed response."""
    def __init__(self, path, max_records=MAX_QUEUE_RECORDS, max_bytes=MAX_QUEUE_BYTES):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS samples (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                payload TEXT NOT NULL,
                size_bytes INTEGER NOT NULL
            )
        """)
        self.db.commit()
        self.max_records = max_records
        self.max_bytes = max_bytes

    def put(self, payload):
        text = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        size = len(text.encode("utf-8"))
        if size > min(MAX_SAMPLE_BYTES, self.max_bytes):
            raise ValueError("Telemetry sample exceeds queue limit.")
        dropped = 0
        with self.db:
            self.db.execute("INSERT INTO samples(payload,size_bytes) VALUES (?,?)", (text, size))
            count, total = self.db.execute(
                "SELECT COUNT(*), COALESCE(SUM(size_bytes),0) FROM samples"
            ).fetchone()
            while count > self.max_records or total > self.max_bytes:
                row = self.db.execute(
                    "SELECT id,size_bytes FROM samples ORDER BY id LIMIT 1"
                ).fetchone()
                self.db.execute("DELETE FROM samples WHERE id=?", (row[0],))
                count -= 1
                total -= row[1]
                dropped += 1
        return dropped

    def peek(self):
        row = self.db.execute(
            "SELECT id,payload FROM samples ORDER BY id LIMIT 1"
        ).fetchone()
        return (row[0], json.loads(row[1])) if row else None

    def remove(self, item_id):
        with self.db:
            self.db.execute("DELETE FROM samples WHERE id=?", (item_id,))

    def count(self):
        return self.db.execute("SELECT COUNT(*) FROM samples").fetchone()[0]

    def close(self):
        self.db.close()


class MonitorRunner:
    def __init__(self, collector, transport, queue, device_id, logger=None, event_collector=None):
        self.collector = collector
        self.transport = transport
        self.queue = queue
        self.device_id = device_id
        self.event_collector = event_collector
        self.next_events = 0
        self.log = logger or logging.getLogger("ict-agent")
        self.next_fast = self.next_health = self.next_heartbeat = self.next_delivery = 0
        self.delivery_backoff = self.heartbeat_backoff = 10
        self.authorized = True
        self.heartbeat_confirmed = False
        self.collected_count = 0
        self.delivered_count = 0
        self.rejected_count = 0

    def collect(self, kind):
        try:
            sample = (self.collector.collect_fast() if kind == "fast"
                      else self.collector.collect_health())
            if not isinstance(sample, dict):
                raise ValueError("Collector returned an invalid sample.")
            dropped = self.queue.put({"telemetry_type": kind, "data": sample})
            self.collected_count += 1
            self.log.info("%s telemetry collected. Pending: %s", kind, self.queue.count())
            if dropped:
                self.log.warning("Queue capacity reached; discarded %s oldest sample(s).", dropped)
        except Exception as error:
            self.log.warning("%s collection failed: %s", kind, type(error).__name__)


    def collect_events(self):
        if self.event_collector is None:
            return

        try:
            events = self.event_collector(self.device_id)

            if not isinstance(events, list):
                raise ValueError("Invalid event collection.")

            if not events:
                return

            for offset in range(0, len(events), 10):
                batch = events[offset:offset + 10]

                dropped = self.queue.put({
                    "telemetry_type": "events",
                    "data": batch
                })

                if dropped:
                    self.log.warning(
                        "Queue capacity reached; discarded %s records.",
                        dropped
                    )

            self.log.info(
                "%s system events collected. Pending: %s",
                len(events),
                self.queue.count()
            )

        except Exception as error:
            self.log.warning(
                "System event collection failed: %s",
                type(error).__name__
            )

    def heartbeat(self, now):
        result = self.transport.post("/api/v1/agent/heartbeat", {
            "device_id": self.device_id,
            "agent_status": "running",
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
        if result.kind == "ok":
            self.heartbeat_confirmed = True
            self.heartbeat_backoff = 10
            self.next_heartbeat = now + HEARTBEAT_INTERVAL
            self.log.info("Heartbeat delivered.")
        elif result.kind == "unauthorized":
            self.authorized = False
            self.log.error("Device authorization denied. Monitoring stopped.")
        else:
            self.next_heartbeat = now + max(self.heartbeat_backoff, result.retry_after)
            self.heartbeat_backoff = min(300, self.heartbeat_backoff * 2)
            self.log.warning("Heartbeat not confirmed; retry scheduled.")

    def drain(self, now):
        for _ in range(20):
            row = self.queue.peek()
            if row is None:
                self.delivery_backoff = 10
                self.next_delivery = now + 5
                return
            item_id, sample = row
            result = self.transport.post("/api/v1/telemetry", sample)
            if result.kind == "ok":
                self.queue.remove(item_id)
                self.delivered_count += 1
                self.delivery_backoff = 10
                self.log.info("Telemetry delivered. Pending: %s", self.queue.count())
            elif result.kind == "unauthorized":
                self.authorized = False
                self.log.error("Device authorization denied. Pending telemetry preserved.")
                return
            elif result.kind == "rejected":
                self.queue.remove(item_id)
                self.rejected_count += 1
                self.log.warning("Server permanently rejected sample (HTTP %s). Removed from send queue.", result.code)
            else:
                self.next_delivery = now + max(self.delivery_backoff, result.retry_after)
                self.delivery_backoff = min(300, self.delivery_backoff * 2)
                self.log.warning("Backend unavailable or response unconfirmed; pending telemetry preserved.")
                return
        self.next_delivery = now + 2

    def step(self, now=None):
        now = time.monotonic() if now is None else now
        if not self.authorized:
            return
        # Check authorization before collecting new conditions.
        if now >= self.next_heartbeat:
            self.heartbeat(now)
        if not self.authorized:
            return
        if now >= self.next_fast:
            self.collect("fast")
            self.next_fast = now + FAST_INTERVAL
        if now >= self.next_health:
            self.collect("health")
            self.next_health = now + HEALTH_INTERVAL
        if now >= self.next_events:
            self.collect_events()
            self.next_events = now + EVENT_INTERVAL
        if now >= self.next_delivery:
            self.drain(now)
