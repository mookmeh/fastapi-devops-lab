"""Smoke tests against the running service, from a client's perspective."""

import json
import os
import unittest
from urllib.request import urlopen


BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


class NoticeAPITests(unittest.TestCase):
    def get_json(self, path):
        with urlopen(f"{BASE_URL}{path}", timeout=5) as response:
            self.assertEqual(response.status, 200)
            return json.load(response)

    def test_server_is_alive(self):
        self.assertEqual(self.get_json("/health/live"), {"status": "alive"})

    def test_service_is_ready(self):
        self.assertEqual(self.get_json("/health/ready"), {"status": "ready"})

    def test_user_can_read_a_notice(self):
        payload = self.get_json("/notice")
        self.assertIn("notice", payload, "Response is missing the notice field")
        notice = payload["notice"]
        self.assertIsInstance(notice, str)
        self.assertTrue(notice.strip())
