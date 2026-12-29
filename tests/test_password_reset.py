"""Password recovery tests on an isolated PostgreSQL schema; mail is always mocked."""
import os
import unittest
import uuid
from unittest.mock import patch
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from fastapi.testclient import TestClient

TEST_DB = os.getenv("VECRON_TEST_DATABASE_URL")


@unittest.skipUnless(TEST_DB, "Set VECRON_TEST_DATABASE_URL to a disposable PostgreSQL DB")
class PasswordResetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = "vecron_auth_test_" + uuid.uuid4().hex
        with psycopg.connect(TEST_DB, autocommit=True) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(cls.schema)))
        cls.env = patch.dict(os.environ, {
            "DATABASE_URL": make_conninfo(TEST_DB, options=f"-csearch_path={cls.schema}"),
            "JWT_SECRET_KEY": "test-signing-key-" + "A"*48,
            "PASSWORD_RESET_SECRET": "test-reset-secret-" + "B"*48,
            "BREVO_API_KEY": "test-only-not-a-real-key",
            "BREVO_SENDER_EMAIL": "sender@example.com",
        })
        cls.env.start()
        cls.addClassCleanup(cls.env.stop)
        cls.addClassCleanup(cls.drop_schema)
        from db.create_tables import create_tables
        create_tables()
        from app.main import app
        cls.client = TestClient(app)

    @classmethod
    def drop_schema(cls):
        with psycopg.connect(TEST_DB, autocommit=True) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(cls.schema)))

    def setUp(self):
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            conn.execute("TRUNCATE users, interactions, password_reset_challenges, password_reset_limits RESTART IDENTITY")
        result = self.client.post("/auth/register", json={
            "email": "student@example.com", "full_name": "Test User", "password": "old-password-123",
        })
        self.assertEqual(result.status_code, 200, result.text)
        self.old_token = result.json()["access_token"]

    def post(self, verb, **kwargs):
        return self.client.post("/auth/password-reset/" + verb, json={"email": "student@example.com", **kwargs})

    @patch("app.routes.password_reset.send_otp")
    def test_full_flow_and_session_revocation(self, mail):
        first = self.post("request")
        unknown = self.post("request", email="missing@example.com")
        self.assertEqual(first.json(), unknown.json())
        self.assertEqual(first.status_code, 200)
        mail.assert_called_once()
        code = mail.call_args.args[1]
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            stored = conn.execute("SELECT code_digest FROM password_reset_challenges").fetchone()[0]
            self.assertNotEqual(stored, code)
            self.assertEqual(len(stored), 64)
        wrong = "999999" if code != "999999" else "000000"
        self.assertEqual(self.post("verify", code=wrong).status_code, 400)
        response = self.post("verify", code=code)
        self.assertEqual(response.status_code, 200, response.text)
        token = response.json()["reset_token"]
        self.assertEqual(self.post("verify", code=code).status_code, 400)
        self.assertEqual(self.post("complete", reset_token=token, new_password="short").status_code, 422)
        response = self.post("complete", reset_token=token, new_password="new-strong-password")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.post("complete", reset_token=token, new_password="another-password").status_code, 400)
        self.assertEqual(self.client.get("/interactions/saved", headers={"Authorization": f"Bearer {self.old_token}"}).status_code, 401)
        self.assertEqual(self.client.post("/auth/login", json={"email": "student@example.com", "password": "old-password-123"}).status_code, 401)
        login = self.client.post("/auth/login", json={"email": "student@example.com", "password": "new-strong-password"})
        self.assertEqual(login.status_code, 200, login.text)
        self.assertEqual(self.client.get("/interactions/saved", headers={"Authorization": f"Bearer {login.json()['access_token']}"}).status_code, 200)

    @patch("app.routes.password_reset.send_otp")
    def test_attempt_limiter_and_request_cooldown(self, mail):
        self.post("request")
        self.post("request")
        mail.assert_called_once()
        code = mail.call_args.args[1]
        wrong = "999999" if code != "999999" else "000000"
        for _ in range(5):
            self.assertEqual(self.post("verify", code=wrong).status_code, 400)
        self.assertEqual(self.post("verify", code=code).status_code, 400)
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            self.assertEqual(conn.execute("SELECT attempts_left FROM password_reset_challenges").fetchone()[0], 0)

    @patch("app.routes.password_reset.send_otp")
    def test_expired_otp_and_token(self, mail):
        self.post("request")
        code = mail.call_args.args[1]
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            conn.execute("UPDATE password_reset_challenges SET expires_at=now()-interval '1 second'")
        self.assertEqual(self.post("verify", code=code).status_code, 400)
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            conn.execute("DELETE FROM password_reset_limits")
        self.post("request")
        code = mail.call_args.args[1]
        token = self.post("verify", code=code).json()["reset_token"]
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            conn.execute("UPDATE password_reset_challenges SET token_expires_at=now()-interval '1 second'")
        self.assertEqual(self.post("complete", reset_token=token, new_password="new-strong-password").status_code, 400)

    @patch("app.routes.password_reset.send_otp")
    def test_unconfigured_mail_disabled(self, mail):
        with patch.dict(os.environ, {"BREVO_API_KEY": ""}):
            self.assertEqual(self.post("request").status_code, 503)
        mail.assert_not_called()
