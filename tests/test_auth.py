import base64
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient

from api import auth
from api.routes import app
from gst import web

GOOGLE = {"GOOGLE_CLIENT_ID": "test-id", "GOOGLE_CLIENT_SECRET": "test-secret", "DAILY_LIMIT": "2"}


def person(**changes):
    return {"aud": "test-id", "iss": "https://accounts.google.com", "exp": time.time() + 60,
            "email": "Asha@Example.com", "email_verified": True} | changes


@patch.dict(os.environ, GOOGLE)
class SignIn(unittest.TestCase):
    def setUp(self):
        auth.used.clear()
        self.client = TestClient(app, follow_redirects=False)

    def sign_in(self, details):
        url = self.client.get("/auth/start").headers["location"]
        state = parse_qs(urlsplit(url).query)["state"][0]
        with patch.object(auth, "exchange", return_value=details):
            return self.client.get(f"/auth/callback?code=abc&state={state}")

    def test_signed_out_is_blocked(self):
        self.assertEqual(self.client.get("/").headers["location"], "/login")
        self.assertEqual(self.client.get("/api/rates").status_code, 401)
        self.assertEqual(self.client.get("/health").status_code, 200)
        self.assertEqual(self.client.get("/privacy").status_code, 200)
        self.assertEqual(self.client.get("/favicon.svg").status_code, 200)

    def test_sign_in_and_out(self):
        self.assertEqual(self.sign_in(person()).headers["location"], "/")
        self.assertEqual(self.client.get("/api/me").json(), {"email": "asha@example.com"})
        self.client.get("/logout")
        self.assertEqual(self.client.get("/api/me").status_code, 401)

    def test_wrong_state_is_refused(self):
        self.client.get("/auth/start")
        with patch.object(auth, "exchange", return_value=person()) as exchange:
            self.client.get("/auth/callback?code=abc&state=guess")
        exchange.assert_not_called()

    def test_token_for_another_app_or_unverified_is_refused(self):
        for bad in (person(aud="other"), person(email_verified=False), person(exp=time.time() - 1)):
            self.assertEqual(self.sign_in(bad).status_code, 403)

    def test_forged_or_expired_cookie(self):
        good = auth.sign("a@b.com")
        body = base64.urlsafe_b64encode(b'["evil@b.com", 9999999999]').decode()
        self.assertEqual(auth.read(good), "a@b.com")
        self.assertEqual(auth.read(f"{body}.{good.split('.')[1]}"), "")
        self.assertEqual(auth.read(auth.sign("a@b.com", now=1)), "")

    def test_daily_limit_is_per_person(self):
        auth.count_question("a")
        auth.count_question("a")
        with self.assertRaises(auth.HTTPException):
            auth.count_question("a")
        auth.count_question("b")

    def test_confirmed_rates_are_private(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(web, "SAVED", Path(folder) / "r.json"):
            web.save_rate("laptop", 18, [], "a")
            self.assertEqual(web.saved_rates("b"), [])
            self.assertEqual(len(web.saved_rates("a")), 1)


if __name__ == "__main__":
    unittest.main()
