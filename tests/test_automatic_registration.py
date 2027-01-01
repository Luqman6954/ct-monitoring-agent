import tempfile
import unittest
import uuid
import os
from pathlib import Path
from unittest.mock import patch

from agent.core.automatic_registration import (
    StateStore, RegistrationClient, RegistrationError,
    validate_backend, REGISTRATION_PATH
)


class RegistrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = StateStore(Path(self.tmp.name) / "profile")
        self.client = RegistrationClient(self.store)
        self.state = self.client.begin("Lab PC", "Lab A", "http://127.0.0.1:8000")
        self.request_id = str(uuid.uuid4())

    def tearDown(self):
        self.tmp.cleanup()

    def test_credentials_saved_and_distinct(self):
        saved = self.store.load()
        self.assertEqual(saved, self.state)
        self.assertEqual(len(saved["device_token"]), 64)
        self.assertEqual(len(saved["registration_token"]), 64)
        self.assertNotEqual(saved["device_token"], saved["registration_token"])
        if os.name != "nt":
            self.assertEqual(self.store.path.stat().st_mode & 0o777, 0o600)

    def test_submit_resume_and_approve(self):
        with patch.object(self.client, "_post", return_value={
            "id": self.request_id, "status": "PENDING"
        }) as post:
            state = self.client.advance(self.state)
            self.assertEqual(state["status"], "PENDING")
            self.assertEqual(post.call_args.args[1], REGISTRATION_PATH)
            self.assertEqual(post.call_args.args[3]["device_token"], self.state["device_token"])
        restarted = RegistrationClient(self.store)
        asset_id, agent_id = str(uuid.uuid4()), str(uuid.uuid4())
        with patch.object(restarted, "_post", return_value={
            "id": self.request_id, "status": "APPROVED",
            "asset_id": asset_id, "agent_id": agent_id
        }) as post:
            result = restarted.advance(self.store.load())
            self.assertEqual(post.call_args.args[1], REGISTRATION_PATH + "/status")
            self.assertEqual(result["status"], "APPROVED")
            self.assertEqual(result["asset_id"], asset_id)
            self.assertNotIn("registration_token", result)
            self.assertEqual(result["device_token"], self.state["device_token"])

    def test_network_error_preserves_credentials(self):
        with patch.object(self.client, "_post", side_effect=RegistrationError("Offline")):
            with self.assertRaises(RegistrationError):
                self.client.advance(self.state)
        self.assertEqual(self.store.load(), self.state)

    def test_rejected_request_can_retry(self):
        with patch.object(self.client, "_post", return_value={
            "id": self.request_id, "status": "REJECTED",
            "decision_reason": "Test rejection"
        }):
            rejected = self.client.advance(self.state)
        new = self.client.begin("Lab PC", "Lab A", "http://localhost:8000", rejected)
        self.assertEqual(new["metadata"]["device_id"], self.state["metadata"]["device_id"])
        self.assertNotEqual(new["device_token"], self.state["device_token"])

    def test_remote_http_rejected(self):
        with self.assertRaises(ValueError):
            validate_backend("http://192.168.1.2:8000")
        self.assertEqual(validate_backend("https://example.test/"), "https://example.test")

    def test_no_parallel_setup(self):
        with self.store.setup_lock():
            with self.assertRaises(RegistrationError):
                with self.store.setup_lock():
                    pass


if __name__ == "__main__":
    unittest.main()
