import platform
import re

from agent.os_adapters.linux import discover_storage_devices
from agent.os_adapters.windows import discover_windows_storage_devices
from agent.collectors.smart import collect_smart_information
from agent.os_adapters.windows_storage import collect_windows_storage_health


def collect_storage_inventory():

    operating_system = platform.system()

    if operating_system == "Linux":
        return discover_storage_devices()

    if operating_system == "Windows":
        return discover_windows_storage_devices()

    return []


def collect_storage_health(storage_devices):

    results = []
    operating_system = platform.system()

    native_health = (
        collect_windows_storage_health()
        if operating_system == "Windows" and storage_devices else {}
    )

    for device in storage_devices:

        native_info = None

        if operating_system == "Linux":

            smart_info = collect_smart_information(
                device["device"]
            )

        elif operating_system == "Windows":

            match = re.fullmatch(
                r"PhysicalDrive(\d+)",
                device["name"],
                re.IGNORECASE
            )

            if match:

                native_info = native_health.get(int(match.group(1)))

                smart_info = collect_smart_information(
                    f"/dev/pd{match.group(1)}"
                )

                smart_info["device"] = device["device"]

            else:
                smart_info = {
                    "status": "unsupported"
                }

        else:

            smart_info = {
                "status": "unsupported"
            }

        item = {
            "storage": device,
            "smart_health": smart_info,
        }

        if operating_system == "Windows":
            item["native_health"] = native_info or {
                "source": "WINDOWS_STORAGE",
                "status": "unavailable",
                "counter_status": "unavailable",
            }

        results.append(item)

    return results


def collect_storage_information():

    return collect_storage_health(
        collect_storage_inventory()
    )
