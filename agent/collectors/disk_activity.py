import platform
import psutil

from agent.os_adapters.linux import discover_storage_devices
from agent.os_adapters.windows import discover_windows_storage_devices


def collect_disk_activity():

    operating_system = platform.system()

    if operating_system == "Linux":
        devices = discover_storage_devices()

    elif operating_system == "Windows":
        devices = discover_windows_storage_devices()

    else:
        devices = []

    try:
        counters = psutil.disk_io_counters(perdisk=True) or {}

    except (OSError, RuntimeError):
        return []

    inventory = {
        device["name"].lower(): device
        for device in devices
    }

    results = []

    for name, counter in counters.items():

        device = inventory.get(name.lower())

        if operating_system == "Linux" and device is None:
            continue

        results.append({
            "device": name,
            "model": device.get("model") if device else None,
            "read_count": counter.read_count,
            "write_count": counter.write_count,
            "read_bytes": counter.read_bytes,
            "write_bytes": counter.write_bytes,
            "read_time_ms": counter.read_time,
            "write_time_ms": counter.write_time,
            "busy_time_ms": getattr(counter, "busy_time", None)
        })

    return results
