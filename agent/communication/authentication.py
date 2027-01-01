import os
import stat

from pathlib import Path


class AgentAuthentication:

    def __init__(self):

        self.token = os.getenv("AGENT_TOKEN")

        self.token_file = (
            Path.home()
            / ".ict-monitoring-agent"
            / "agent_token"
        )

    def get_token(self):

        if self.token:
            return self.token.strip()

        if self.token_file.exists():

            if os.name == "posix":

                permissions = stat.S_IMODE(
                    self.token_file.stat().st_mode
                )

                if permissions & 0o077:
                    raise ValueError(
                        "Device token file permissions are insecure"
                    )

            token = self.token_file.read_text().strip()

            if token:
                return token

        raise ValueError(
            "Device is not enrolled. Device token is missing."
        )
