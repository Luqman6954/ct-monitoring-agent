import psutil
import platform

from agent.os_adapters.windows import (
    collect_windows_memory_information
)

def collect_memory_information():
 # Windows memory information
    if platform.system() == "Windows":
        return collect_windows_memory_information()

  # Linux memory information
    memory = psutil.virtual_memory()
    swap = psutil.swap_memory()

    return {
        "ram": {
            "total_gb": round(memory.total / (1024 ** 3), 2),
            "available_gb": round(memory.available / (1024 ** 3), 2),
            "used_gb": round(memory.used / (1024 ** 3), 2),
            "usage_percent": memory.percent
        },

        "swap": {
            "total_gb": round(swap.total / (1024 ** 3), 2),
            "used_gb": round(swap.used / (1024 ** 3), 2),
            "free_gb": round(swap.free / (1024 ** 3), 2),
            "usage_percent": swap.percent
        }
    }
