import psutil
import platform
from pathlib import Path


def collect_linux_battery_health():

    battery_paths = list(
        Path("/sys/class/power_supply").glob("BAT*")
    )

    if not battery_paths:
        return {
            "status": "unsupported"
        }

    battery_path = battery_paths[0]

    def read_value(filename):

        file_path = battery_path / filename

        if file_path.exists():
            try:
                return int(file_path.read_text().strip())
            except (ValueError, OSError):
                return None

        return None

    full_capacity = read_value("charge_full")
    design_capacity = read_value("charge_full_design")

    health = None

    if (
        full_capacity is not None
        and design_capacity is not None
        and design_capacity > 0
    ):
        health = round(
            (full_capacity / design_capacity) * 100,
            2
        )

    return {
        "status": "available",
        "full_charge_capacity": full_capacity,
        "design_capacity": design_capacity,
        "capacity_unit": "microampere_hours",
        "health_percent": health,
        "cycle_count": read_value("cycle_count")
    }


def collect_battery_status():

    battery = psutil.sensors_battery()

    if battery is None:
        return {
            "status": "unsupported"
        }

    return {
        "status": "available",
        "percent": battery.percent,
        "power_plugged": battery.power_plugged,
        "seconds_left": (
            battery.secsleft
            if battery.secsleft >= 0
            else None
        )
    }


def collect_battery_health():

    operating_system = platform.system()

    if operating_system == "Linux":
        return collect_linux_battery_health()

    if operating_system == "Windows":
        from agent.os_adapters.windows import collect_windows_battery_health

        return collect_windows_battery_health()

    return {"status": "unsupported"}


def collect_battery_information():

    return {
        "status": collect_battery_status(),
        "health": collect_battery_health()
    }
