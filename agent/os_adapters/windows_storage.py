"""Read-only Windows Storage Management diagnostics.

MSFT_Disk.Number is the OS disk number. Use Get-Disk's actual disk
object with Get-StorageReliabilityCounter rather than guessing a
Get-PhysicalDisk DeviceId or claiming a SMART test was performed.
"""
from agent.os_adapters.windows import run_powershell


def _counter(value, maximum=None):
    if type(value) is not int or value < 0:
        return None
    if maximum is not None and value > maximum:
        return None
    return value


def collect_windows_storage_health():
    command = r"""
    $ErrorActionPreference = 'Stop'
    $results = @(
        Get-Disk -ErrorAction Stop | ForEach-Object {
            $disk = $_
            $counters = $null
            $counterStatus = 'unavailable'
            try {
                $counters = Get-StorageReliabilityCounter -Disk $disk -ErrorAction Stop
                if ($null -ne $counters) { $counterStatus = 'collected' }
            } catch {
                $counterStatus = 'unavailable'
            }
            [PSCustomObject]@{
                disk_number = $disk.Number
                health_status = if ($null -ne $disk.HealthStatus) { [string]$disk.HealthStatus } else { $null }
                operational_status = @($disk.OperationalStatus | ForEach-Object { [string]$_ })
                counter_status = $counterStatus
                temperature_celsius = $counters.Temperature
                power_on_hours = $counters.PowerOnHours
                wear_percent = $counters.Wear
                read_errors_uncorrected = $counters.ReadErrorsUncorrected
                write_errors_uncorrected = $counters.WriteErrorsUncorrected
            }
        }
    )
    ConvertTo-Json -InputObject $results -Depth 4 -Compress
    """
    raw = run_powershell(command)
    if not isinstance(raw, list):
        return {}

    health_map = {
        "0": "HEALTHY", "healthy": "HEALTHY",
        "1": "WARNING", "warning": "WARNING",
        "2": "UNHEALTHY", "unhealthy": "UNHEALTHY",
    }
    result = {}
    for record in raw:
        if not isinstance(record, dict):
            continue
        number = _counter(record.get("disk_number"), 2**32 - 1)
        if number is None:
            continue
        state = health_map.get(str(record.get("health_status")).lower())
        counters_available = record.get("counter_status") == "collected"
        temp = _counter(record.get("temperature_celsius"), 150) if counters_available else None
        result[number] = {
            "source": "WINDOWS_STORAGE",
            "status": "collected" if state is not None else "unavailable",
            "health_status": state,
            "counter_status": "collected" if counters_available else "unavailable",
            "operational_status": [
                str(x)[:100] for x in record.get("operational_status", [])[:32]
                if isinstance(x, (str, int)) and not isinstance(x, bool)
            ] if isinstance(record.get("operational_status"), list) else [],
            "temperature_celsius": temp if temp and temp > 0 else None,
            "power_on_hours": _counter(record.get("power_on_hours")) if counters_available else None,
            "wear_percent": _counter(record.get("wear_percent"), 254) if counters_available else None,
            "read_errors_uncorrected": _counter(record.get("read_errors_uncorrected")) if counters_available else None,
            "write_errors_uncorrected": _counter(record.get("write_errors_uncorrected")) if counters_available else None,
        }
    return result
