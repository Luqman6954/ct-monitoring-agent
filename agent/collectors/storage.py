import platform
import re

from agent.os_adapters.linux import discover_storage_devices
from agent.os_adapters.windows import discover_windows_storage_devices
from agent.collectors.smart import collect_smart_information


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

    for device in storage_devices:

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

        results.append({
            "storage": device,
            "smart_health": smart_info
        })

    return results


def collect_storage_information():

    return collect_storage_health(
        collect_storage_inventory()
    )
