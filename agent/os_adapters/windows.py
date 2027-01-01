import json
import subprocess


def run_powershell(command):

    try:
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                command
            ],
            capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            text=True,
            timeout=15
        )

        if result.returncode != 0:
            return None

        if not result.stdout.strip():
            return None

        return json.loads(result.stdout)

    except (
        FileNotFoundError,
        subprocess.TimeoutExpired,
        json.JSONDecodeError
    ):
        return None


def collect_windows_system_information():

    command = """
    $ErrorActionPreference = 'Stop'

    $computer = Get-CimInstance Win32_ComputerSystem
    $os = Get-CimInstance Win32_OperatingSystem
    $processor = Get-CimInstance Win32_Processor |
                 Select-Object -First 1

    [PSCustomObject]@{
        status = "available"
        computer_name = $computer.Name
        operating_system = "Windows"
        os_release = $os.Caption
        os_version = $os.Version
        os_build = $os.BuildNumber
        architecture = $os.OSArchitecture
        processor = $processor.Name
        manufacturer = $computer.Manufacturer
        model = $computer.Model
    } | ConvertTo-Json -Compress
    """

    information = run_powershell(command)

    if not isinstance(information, dict):
        return {
            "status": "collection_error",
            "error": "Unable to collect Windows system information"
        }

    return information
def collect_windows_cpu_information():

    command = """
    $ErrorActionPreference = 'Stop'

    $processor = Get-CimInstance Win32_Processor |
                 Select-Object -First 1

    [PSCustomObject]@{
        processor = $processor.Name
        physical_cores = $processor.NumberOfCores
        logical_cores = $processor.NumberOfLogicalProcessors
        usage_percent = $processor.LoadPercentage
        frequency = @{
            current_mhz = $processor.CurrentClockSpeed
            max_mhz = $processor.MaxClockSpeed
        }
        temperature_celsius = $null
        temperature_source = $null
        core_temperatures_celsius = @()
    } | ConvertTo-Json -Compress -Depth 3
    """

    information = run_powershell(command)

    if not isinstance(information, dict):
        return {
            "status": "collection_error",
            "error": "Unable to collect Windows CPU information"
        }

    return information


def collect_windows_memory_information():

    command = """
    $ErrorActionPreference = 'Stop'

    $os = Get-CimInstance Win32_OperatingSystem

    $pageFiles = @(Get-CimInstance Win32_PageFileUsage)

    $pageFileTotal = 0
    $pageFileUsed = 0

    foreach ($pageFile in $pageFiles) {
        $pageFileTotal += $pageFile.AllocatedBaseSize
        $pageFileUsed += $pageFile.CurrentUsage
    }

    $pageFileFree = $pageFileTotal - $pageFileUsed

    $ramTotal = $os.TotalVisibleMemorySize
    $ramFree = $os.FreePhysicalMemory
    $ramUsed = $ramTotal - $ramFree

    [PSCustomObject]@{
        ram = @{
            total_gb = [math]::Round($ramTotal / 1MB, 2)
            available_gb = [math]::Round($ramFree / 1MB, 2)
            used_gb = [math]::Round($ramUsed / 1MB, 2)
            usage_percent = if ($ramTotal -gt 0) {
                [math]::Round(($ramUsed / $ramTotal) * 100, 2)
            } else { 0 }
        }

        swap = @{
            total_gb = [math]::Round($pageFileTotal / 1024, 2)
            used_gb = [math]::Round($pageFileUsed / 1024, 2)
            free_gb = [math]::Round($pageFileFree / 1024, 2)
            usage_percent = if ($pageFileTotal -gt 0) {
                [math]::Round(($pageFileUsed / $pageFileTotal) * 100, 2)
            } else { 0 }
        }
    } | ConvertTo-Json -Compress -Depth 3
    """

    information = run_powershell(command)

    if not isinstance(information, dict):
        return {
            "status": "collection_error",
            "error": "Unable to collect Windows memory information"
        }

    return information
def discover_windows_storage_devices():

    command = """
    $ErrorActionPreference = 'Stop'

    $disks = @(
        Get-CimInstance Win32_DiskDrive |
        ForEach-Object {

            [PSCustomObject]@{
                device = $_.DeviceID
                name = "PhysicalDrive$($_.Index)"
                model = $_.Model
                size = if ($_.Size) {
                    "$([math]::Round($_.Size / 1GB, 2)) GB"
                } else {
                    $null
                }
                rotational = $null
                interface = $_.InterfaceType
            }
        }
    )

    ConvertTo-Json -InputObject $disks -Compress -Depth 3
    """

    information = run_powershell(command)

    if not isinstance(information, list):
        return []

    return information


def collect_windows_battery_health():

    command = r"""
    $design = @(
        Get-CimInstance -Namespace root\wmi `
            -ClassName BatteryStaticData `
            -ErrorAction SilentlyContinue
    )

    $full = @(
        Get-CimInstance -Namespace root\wmi `
            -ClassName BatteryFullChargedCapacity `
            -ErrorAction SilentlyContinue
    )

    $cycles = @(
        Get-CimInstance -Namespace root\wmi `
            -ClassName BatteryCycleCount `
            -ErrorAction SilentlyContinue
    )

    foreach ($battery in $design) {

        $charge = $full |
            Where-Object {
                $_.InstanceName -eq $battery.InstanceName
            } | Select-Object -First 1

        $cycle = $cycles |
            Where-Object {
                $_.InstanceName -eq $battery.InstanceName
            } | Select-Object -First 1

        if (
            $battery.DesignedCapacity -gt 0 -and
            $battery.DesignedCapacity -lt 4294967295 -and
            $charge.FullChargedCapacity -gt 0 -and
            $charge.FullChargedCapacity -lt 4294967295
        ) {

            [PSCustomObject]@{
                status = "available"
                design_capacity = $battery.DesignedCapacity
                full_charge_capacity = $charge.FullChargedCapacity
                capacity_unit = "reported_capacity_units"
                health_percent = [math]::Round(
                    ($charge.FullChargedCapacity /
                    $battery.DesignedCapacity) * 100, 2
                )
                cycle_count = if (
                    $cycle -and
                    $cycle.CycleCount -lt 4294967295
                ) {
                    $cycle.CycleCount
                } else {
                    $null
                }
            } | ConvertTo-Json -Compress

            return
        }
    }

    [PSCustomObject]@{
        status = "unavailable"
    } | ConvertTo-Json -Compress
    """

    information = run_powershell(command)

    if not isinstance(information, dict):
        return {"status": "unavailable"}

    return information
