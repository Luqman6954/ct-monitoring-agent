
class DiskRateCalculator:

    def __init__(self):
        self.previous_read_bytes = {}
        self.previous_write_bytes = {}
        self.previous_read_count = {}
        self.previous_write_count = {}
        self.previous_busy_time = {}
        self.previous_time = {}

    def calculate_rates(self, disk_data, current_time):

        results = []

        for disk in disk_data:

            device = disk["device"]

            current_read_bytes = disk["read_bytes"]
            current_write_bytes = disk["write_bytes"]

            current_read_count = disk["read_count"]
            current_write_count = disk["write_count"]

            previous_time = self.previous_time.get(device)

            if previous_time is None:

                self._save_previous_values(
                    disk, current_time
                )

                continue

            elapsed_seconds = current_time - previous_time

            if elapsed_seconds <= 0:
                continue

            read_speed = (
                current_read_bytes -
                self.previous_read_bytes[device]
            ) / elapsed_seconds

            write_speed = (
                current_write_bytes -
                self.previous_write_bytes[device]
            ) / elapsed_seconds

            read_iops = (
                current_read_count -
                self.previous_read_count[device]
            ) / elapsed_seconds

            write_iops = (
                current_write_count -
                self.previous_write_count[device]
            ) / elapsed_seconds

            busy_time = disk.get("busy_time_ms")

            busy_percent = None

            previous_busy = self.previous_busy_time.get(device)

            if busy_time is not None and previous_busy is not None:

                busy_delta = busy_time - previous_busy

                busy_percent = min(
                    100.0,
                    max(0.0, (busy_delta / (elapsed_seconds * 1000)) * 100)
                )

            results.append({

                "device": device,

                "read_speed_mb_per_sec": round(
                    max(0, read_speed) / (1024 ** 2), 3
                ),

                "write_speed_mb_per_sec": round(
                    max(0, write_speed) / (1024 ** 2), 3
                ),

                "read_iops": round(max(0, read_iops), 2),

                "write_iops": round(max(0, write_iops), 2),

                "busy_percent": busy_percent

            })

            self._save_previous_values(
                disk, current_time
            )

        return results

    def _save_previous_values(self, disk, current_time):

        device = disk["device"]

        self.previous_read_bytes[device] = disk["read_bytes"]
        self.previous_write_bytes[device] = disk["write_bytes"]

        self.previous_read_count[device] = disk["read_count"]
        self.previous_write_count[device] = disk["write_count"]

        self.previous_busy_time[device] = disk.get("busy_time_ms")

        self.previous_time[device] = current_time
