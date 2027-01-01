import tempfile
import unittest
from pathlib import Path

from agent.core.registered_monitor import Delivery, MonitorRunner, TelemetryQueue


class Collector:
    def collect_fast(self):
        return {"cpu": {"usage_percent": 20}, "memory": {"ram": {"usage_percent": 50}}}
    def collect_health(self):
        return {"battery_health": None, "storage_health": []}


class FakeTransport:
    def __init__(self, heartbeat="ok", telemetry="ok"):
        self.heartbeat = heartbeat
        self.telemetry = telemetry
        self.calls = []
    def post(self, endpoint, payload):
        self.calls.append((endpoint, payload))
        return Delivery(self.heartbeat if endpoint.endswith("heartbeat") else self.telemetry)


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "queue.sqlite3"
        self.queue = TelemetryQueue(self.path)

    def tearDown(self):
        self.queue.close()
        self.tmp.cleanup()

    def test_approved_agent_cycle(self):
        transport = FakeTransport()
        runner = MonitorRunner(Collector(), transport, self.queue, "test-device")
        runner.step(100)
        self.assertEqual(self.queue.count(), 0)
        self.assertEqual(len(transport.calls), 3)
        self.assertEqual(transport.calls[0][1]["device_id"], "test-device")
        self.assertTrue(runner.heartbeat_confirmed)

    def test_offline_recovery(self):
        transport = FakeTransport(telemetry="temporary")
        runner = MonitorRunner(Collector(), transport, self.queue, "test-device")
        runner.step(100)
        self.assertEqual(self.queue.count(), 2)
        transport.telemetry = "ok"
        runner.step(111)
        self.assertEqual(self.queue.count(), 0)

    def test_revoked_agent_never_collects(self):
        transport = FakeTransport(heartbeat="unauthorized")
        runner = MonitorRunner(Collector(), transport, self.queue, "test-device")
        runner.step(100)
        self.assertFalse(runner.authorized)
        self.assertEqual(self.queue.count(), 0)
        self.assertEqual(len(transport.calls), 1)

    def test_queue_persists_after_restart(self):
        self.queue.put({"telemetry_type": "fast", "data": {"test": 1}})
        self.queue.close()
        self.queue = TelemetryQueue(self.path)
        self.assertEqual(self.queue.count(), 1)
        self.assertEqual(self.queue.peek()[1]["data"]["test"], 1)

    def test_bounded_queue(self):
        self.queue.close()
        self.queue = TelemetryQueue(self.path, max_records=2)
        for index in range(3):
            self.queue.put({"test": index})
        self.assertEqual(self.queue.count(), 2)
        self.assertEqual(self.queue.peek()[1]["test"], 1)


if __name__ == "__main__":
    unittest.main()
