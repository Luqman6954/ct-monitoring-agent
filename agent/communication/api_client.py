import requests
from agent.communication.authentication import AgentAuthentication

class APIClient:

    def __init__(self, base_url, token=None, timeout=10):

        self.base_url = base_url.rstrip("/")

        self.timeout = timeout

        self.session = requests.Session()

        if token is None:

            auth = AgentAuthentication()

            token = auth.get_token()

        self.session.headers.update({
            "Authorization": f"Bearer {token}"
        })
    def get(self, endpoint):

        url = f"{self.base_url}/{endpoint.lstrip('/')}"

        try:

            response = self.session.get(
                url,
                timeout=self.timeout
            )

            response.raise_for_status()

            return response.json()

        except requests.exceptions.RequestException as error:

            print(f"API connection error: {error}")

            return None

    def post(self, endpoint, data):

        url = f"{self.base_url}/{endpoint.lstrip('/')}"

        try:

            response = self.session.post(
                url,
                json=data,
                timeout=self.timeout
            )

            return response.json()

        except requests.exceptions.ConnectionError as error:

            print(f"API connection error: {error}")

            return None

        except requests.exceptions.Timeout as error:

            print(f"API timeout error: {error}")

            return None

        except requests.exceptions.RequestException as error:

            print(f"API request error: {error}")

            return None

        except ValueError:

            print("API returned invalid JSON response.")

            return None
