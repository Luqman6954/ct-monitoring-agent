from agent.communication.api_client import APIClient
from agent.communication.offline_queue import OfflineQueue


class TelemetrySender:

    def __init__(self, api_client, offline_queue=None):

        self.api_client = api_client

        self.offline_queue = offline_queue or OfflineQueue()

    def _send_or_queue(self, telemetry):

        response = self.api_client.post(
            "/api/v1/telemetry",
            telemetry
        )

        # Backend is unavailable
        if response is None:

            print("Backend unavailable.")

            self.offline_queue.save(telemetry)

            print("Telemetry stored for later delivery.")

            return None

        # Backend rejected the telemetry
        if response.get("status") != "success":

            print("Backend rejected telemetry.")

            print("Reason:", response.get("message"))

            return response

        # Telemetry successfully delivered
        print("Telemetry delivered successfully.")

        return response
    def send_fast_telemetry(self, telemetry):

        data = {
            "telemetry_type": "fast",
            "data": telemetry
        }

        return self._send_or_queue(data)

    def send_health_telemetry(self, telemetry):

        data = {
            "telemetry_type": "health",
            "data": telemetry
        }

        return self._send_or_queue(data)
    def retry_pending_telemetry(self):

        pending = self.offline_queue.get_all()

        if not pending:
            return

        print(
            f"\nRetrying {len(pending)} pending telemetry records..."
        )

        for telemetry in pending:

            response = self.api_client.post(
                "/api/v1/telemetry",
                telemetry
            )

            if not isinstance(response, dict) or response.get("status") != "success":

                print("Backend did not confirm delivery.")

                print("Telemetry remains queued.")

                break

            self.offline_queue.remove(0)

            print("Queued telemetry delivered successfully.")
