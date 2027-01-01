import platform
import psutil


def collect_disk_capacity():

    results = []
    seen = set()
    operating_system = platform.system()

    for partition in psutil.disk_partitions(all=False):

        # Monitor local disks only
        if operating_system == "Windows":
            if "fixed" not in partition.opts.lower().split(","):
                continue

        elif operating_system == "Linux":
            if not partition.device.startswith("/dev/"):
                continue

            if partition.device.startswith("/dev/loop"):
                continue

        if partition.device in seen:
            continue

        try:
            usage = psutil.disk_usage(partition.mountpoint)

        except (OSError, PermissionError):
            continue

        results.append({
            "device": partition.mountpoint,
            "total_bytes": usage.total,
            "used_bytes": usage.used,
            "free_bytes": usage.free,
            "usage_percent": usage.percent
        })

        seen.add(partition.device)

        if len(results) >= 128:
            break

    return results
