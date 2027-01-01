import platform

from agent.os_adapters.windows import (
    collect_windows_system_information
)

from agent.collectors.cpu import get_processor_name


def collect_system_information():

    operating_system = platform.system()

    # Windows information
    if operating_system == "Windows":

        return collect_windows_system_information()

    # Linux information
    elif operating_system == "Linux":

        return {
            "status": "available",
            "computer_name": platform.node(),
            "operating_system": "Linux",
            "os_release": platform.release(),
            "os_version": platform.version(),
            "os_build": None,
            "architecture": platform.machine(),
            "processor": get_processor_name(),
            "manufacturer": None,
            "model": None
        }

    # Unsupported operating system
    else:

        return {
            "status": "unsupported",
            "operating_system": operating_system
        }
