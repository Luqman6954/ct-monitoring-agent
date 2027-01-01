
import psutil
import platform
from agent.os_adapters.windows import collect_windows_cpu_information

def get_processor_name():

    processor = platform.processor()

    # Linux-specific processor identification
    if platform.system() == "Linux":

        try:
            with open("/proc/cpuinfo", "r") as file:

                for line in file:

                    if line.startswith("model name"):

                        return line.split(":", 1)[1].strip()

        except OSError:
            pass

    return processor or None


def collect_cpu_information():

    # Windows CPU information
    if platform.system() == "Windows":
        return collect_windows_cpu_information()

    # Linux CPU information
    cpu_info = {
        "processor": get_processor_name(),
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(logical=True),
        "usage_percent": psutil.cpu_percent(interval=1),
        "frequency": None,
        "temperature_celsius": None,
	"temperature_source": None,
	"core_temperatures_celsius": []
    }

    # CPU frequency
    frequency = psutil.cpu_freq()

    if frequency:
        cpu_info["frequency"] = {
            "current_mhz": frequency.current,
            "min_mhz": frequency.min,
            "max_mhz": frequency.max
        }

        # CPU temperature monitoring
    try:
        temperatures = psutil.sensors_temperatures()

        # Prefer the CPU package temperature
        coretemp = temperatures.get("coretemp", [])

        for entry in coretemp:

            if entry.label == "Package id 0":

                cpu_info["temperature_celsius"] = entry.current
                cpu_info["temperature_source"] = "coretemp"

            elif entry.label.startswith("Core"):

                cpu_info["core_temperatures_celsius"].append({
                    "core": entry.label,
                    "temperature_celsius": entry.current
                })

        # Fallback to Dell CPU sensor if coretemp is unavailable
        if cpu_info["temperature_celsius"] is None:

            dell_sensors = temperatures.get("dell_smm", [])

            for entry in dell_sensors:

                if entry.label == "CPU":

                    cpu_info["temperature_celsius"] = entry.current
                    cpu_info["temperature_source"] = "dell_smm"
                    break

    except (AttributeError, OSError):
        pass

    return cpu_info
