import unittest
from unittest.mock import patch

from agent.os_adapters.windows_storage import collect_windows_storage_health
from agent.collectors.storage import collect_storage_health


class WindowsStorageTests(unittest.TestCase):

    @patch("agent.os_adapters.windows_storage.run_powershell")
    def test_native_report_with_counters(self, run):
        run.return_value = [{
            "disk_number": 0, "health_status": "Warning",
            "counter_status": "collected", "temperature_celsius": 46,
            "wear_percent": 92, "read_errors_uncorrected": 3,
            "write_errors_uncorrected": 0,
            "operational_status": ["Online"],
        }]
        result = collect_windows_storage_health()[0]
        self.assertEqual(result["health_status"], "WARNING")
        self.assertEqual(result["wear_percent"], 92)
        self.assertEqual(result["read_errors_uncorrected"], 3)
        self.assertEqual(result["write_errors_uncorrected"], 0)
        self.assertNotIn("smart_passed", result)

    @patch("agent.os_adapters.windows_storage.run_powershell")
    def test_counters_unavailable_preserves_native_status(self, run):
        run.return_value = [{
            "disk_number": 2, "health_status": "0",
            "counter_status": "unavailable", "wear_percent": 99,
        }]
        result = collect_windows_storage_health()[2]
        self.assertEqual(result["health_status"], "HEALTHY")
        self.assertIsNone(result["wear_percent"])
        self.assertIsNone(result["read_errors_uncorrected"])

    @patch("agent.os_adapters.windows_storage.run_powershell")
    def test_unknown_sensor_values_not_reported_as_healthy(self, run):
        run.return_value = [{
            "disk_number": 1, "health_status": "Unknown",
            "counter_status": "collected", "temperature_celsius": 255,
            "wear_percent": 255, "read_errors_uncorrected": -1,
        }]
        result = collect_windows_storage_health()[1]
        self.assertEqual(result["status"], "unavailable")
        self.assertIsNone(result["health_status"])
        self.assertIsNone(result["temperature_celsius"])
        self.assertIsNone(result["wear_percent"])
        self.assertIsNone(result["read_errors_uncorrected"])

    @patch("agent.os_adapters.windows_storage.run_powershell", return_value=None)
    def test_powershell_failure(self, run):
        self.assertEqual(collect_windows_storage_health(), {})


    @patch("agent.collectors.storage.platform.system", return_value="Windows")
    @patch("agent.collectors.storage.collect_windows_storage_health")
    @patch("agent.collectors.storage.collect_smart_information")
    def test_native_and_smart_collections_stay_separate(self, smart, native, system):
        native.return_value = {
            0: {"source": "WINDOWS_STORAGE", "status": "collected", "health_status": "WARNING"},
            1: {"source": "WINDOWS_STORAGE", "status": "collected", "health_status": "HEALTHY"},
        }
        smart.return_value = {"status": "unsupported"}
        result = collect_storage_health([
            {"name": "PhysicalDrive0", "device": "disk0"},
            {"name": "PhysicalDrive1", "device": "disk1"},
        ])
        self.assertEqual(result[0]["native_health"]["health_status"], "WARNING")
        self.assertEqual(result[1]["native_health"]["health_status"], "HEALTHY")
        self.assertEqual(result[0]["smart_health"]["status"], "unsupported")
        self.assertNotIn("smart_passed", result[0]["native_health"])
        self.assertEqual(native.call_count, 1)


if __name__ == "__main__":
    unittest.main()
