from datetime import datetime, timezone


class Heartbeat:

    def __init__(self, api_client, device_id):

        self.api_client = api_client
        self.device_id = device_id

    def send(self):

        heartbeat_data = {
            "device_id": self.device_id,
            "agent_status": "running",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

        response = self.api_client.post(
            "/api/v1/agent/heartbeat",
            heartbeat_data
        )

        if response is None:

            print("Heartbeat delivery failed.")

            return False

        if not isinstance(response, dict) or response.get("status") != "success":

            print("Backend did not confirm heartbeat.")

            return False

        print("Heartbeat sent successfully.")

        return True
