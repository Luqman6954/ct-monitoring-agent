from agent.collectors.disk_capacity import collect_disk_capacity
from datetime import datetime, timezone
from agent.collectors.system_info import collect_system_information
from agent.collectors.cpu import collect_cpu_information
from agent.collectors.memory import collect_memory_information
from agent.collectors.network import collect_network_information
from agent.collectors.disk_activity import collect_disk_activity
from agent.collectors.disk_rates import DiskRateCalculator
from agent.collectors.storage import (collect_storage_inventory,collect_storage_health)
from agent.collectors.battery import (collect_battery_status,collect_battery_health)


class TelemetryCollector:

    def __init__(self):
        self.disk_rate_calculator = DiskRateCalculator()

    
    def collect_fast(self):

        telemetry = {

            "collected_at": datetime.now(timezone.utc).isoformat(),

            "system": collect_system_information(),

            "cpu": collect_cpu_information(),

            "memory": collect_memory_information(),

            "battery": collect_battery_status(),

            "network": collect_network_information(),

            "disk_activity": collect_disk_activity(),

            "disk_capacity": collect_disk_capacity()

        }

        disk_rates = self.disk_rate_calculator.calculate_rates(
            telemetry["disk_activity"],
            __import__("time").monotonic()
        )

        telemetry["disk_rates"] = disk_rates

        return telemetry

    def collect_health(self):

        storage_devices = collect_storage_inventory()

        telemetry = {

            "collected_at": datetime.now(timezone.utc).isoformat(),

            "battery_health": collect_battery_health(),

            "storage_health": collect_storage_health(
                storage_devices
            )

        }

        return telemetry
