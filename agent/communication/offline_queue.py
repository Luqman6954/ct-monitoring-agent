import json
import os

from pathlib import Path


class OfflineQueue:

    def __init__(self, file_path="data/offline_queue.json"):

        self.file_path = Path(file_path)

        # Create data directory if it does not exist
        self.file_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        # Create empty queue file if it does not exist
        if not self.file_path.exists():

            self._save_to_file([])

    def _read_from_file(self):

        try:

            with open(self.file_path, "r") as file:

                data = json.load(file)

                if isinstance(data, list):
                    return data

                return []

        except (FileNotFoundError, json.JSONDecodeError):

            return []

    def _save_to_file(self, data):

        temporary_file = self.file_path.with_suffix(".tmp")

        with open(temporary_file, "w") as file:

            json.dump(
                data,
                file,
                indent=4
            )

        # Replace old file safely
        os.replace(
            temporary_file,
            self.file_path
        )

    def save(self, telemetry):

        queue = self._read_from_file()

        queue.append(telemetry)

        self._save_to_file(queue)

        print("Telemetry saved to offline queue.")

    def get_all(self):

        return self._read_from_file()

    def remove(self, index):

        queue = self._read_from_file()

        if 0 <= index < len(queue):

            queue.pop(index)

            self._save_to_file(queue)

            return True

        return False

    def count(self):

        return len(self._read_from_file())
