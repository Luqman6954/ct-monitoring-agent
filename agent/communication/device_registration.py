import platform

from agent.core.device_identity import DeviceIdentity


class DeviceRegistration:

    def __init__(self, api_client):

        self.api_client = api_client

        self.identity = DeviceIdentity()

    def collect_device_information(self):

        return {
            "device_id": self.identity.get_device_id(),
            "computer_name": platform.node(),
            "operating_system": platform.system(),
            "os_version": platform.version(),
            "architecture": platform.machine(),
            "agent_version": "1.0.0"
        }

    def register(self):

        device_information = self.collect_device_information()

        print("\n===== DEVICE REGISTRATION =====")

        print("Device ID:", device_information["device_id"])
        print("Computer:", device_information["computer_name"])
        print("Operating System:", device_information["operating_system"])

        response = self.api_client.post(
            "/api/v1/agent/register",
            device_information
        )

        if response is None:

            print("Device registration failed: Backend unavailable.")

            return False

        if not isinstance(response, dict):

            print("Device registration failed: Invalid response.")

            return False

        if response.get("status") != "success":

            print("Device registration rejected.")

            print("Reason:", response.get("message"))

            return False

        print("Device registered successfully.")

        return True
