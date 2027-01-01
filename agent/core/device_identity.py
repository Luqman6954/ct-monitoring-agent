import json
import uuid

from pathlib import Path


class DeviceIdentity:

    def __init__(self):

        self.storage_directory = (
            Path.home() / ".ict-monitoring-agent"
        )

        self.identity_file = (
            self.storage_directory / "device_id.json"
        )

        self.storage_directory.mkdir(
            parents=True,
            exist_ok=True
        )

    def _generate_device_id(self):

        return str(uuid.uuid4())

    def get_device_id(self):

        if self.identity_file.exists():

            with open(self.identity_file, "r") as file:

                identity = json.load(file)

            device_id = identity.get("device_id")

            if not device_id:
                raise ValueError("Device ID is missing")

            uuid.UUID(device_id)

            return device_id

        device_id = self._generate_device_id()

        identity = {
            "device_id": device_id
        }

        temporary_file = self.identity_file.with_suffix(".tmp")

        with open(temporary_file, "w") as file:

            json.dump(identity, file, indent=4)

        temporary_file.replace(self.identity_file)

        return device_id
