"""Profile ownership regression tests with synthetic accounts in disposable PostgreSQL."""
from datetime import timedelta
import os
import unittest
import uuid
from unittest.mock import patch

import pandas as pd
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.routes.auth import router as auth_router
from app.routes.recommendations import router as recommendations_router
from db.create_tables import create_tables

TEST_DB = os.getenv("VECRON_TEST_DATABASE_URL")


@unittest.skipUnless(TEST_DB, "Set VECRON_TEST_DATABASE_URL to disposable PostgreSQL")
class ProfileAuthorizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = "profile_auth_test_" + uuid.uuid4().hex
        with psycopg.connect(TEST_DB, autocommit=True) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(cls.schema)))
        cls.addClassCleanup(cls.drop_schema)
        cls.url = make_conninfo(TEST_DB, options=f"-csearch_path={cls.schema}")
        env = patch.dict(os.environ, {
            "DATABASE_URL": cls.url,
            "JWT_SECRET_KEY": "test-profile-signing-key-" + "A" * 48,
        })
        env.start()
        cls.addClassCleanup(env.stop)
        create_tables()
        app = FastAPI()
        app.include_router(auth_router)
        app.include_router(recommendations_router)
        cls.client = TestClient(app)

    @classmethod
    def drop_schema(cls):
        with psycopg.connect(TEST_DB, autocommit=True) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(cls.schema)))

    def setUp(self):
        with psycopg.connect(self.url) as conn:
            conn.execute("TRUNCATE users, interactions, password_reset_challenges, password_reset_limits RESTART IDENTITY")
        self.a, self.b = [self.register(name) for name in ("alpha", "beta")]

    def register(self, name):
        response = self.client.post("/auth/register", json={
            "email": f"{name}@example.com", "full_name": name.title(), "password": "test-password-123"
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    @staticmethod
    def headers(account):
        return {"Authorization": f"Bearer {account['access_token']}"}

    @staticmethod
    def profile(user_id=None, **overrides):
        data = {
            "experience_level": "Intermediate", "preferred_category": "Engineering",
            "skills": "Go, Redis", "preferred_location": "India", "preferred_workplace": "Hybrid",
            **overrides,
        }
        if user_id is not None:
            data["user_id"] = user_id
        return data

    def requests(self, target, headers):
        return (
            self.client.get(f"/auth/me/{target}", headers=headers),
            self.client.put("/auth/update-profile", headers=headers, json={"user_id": target, "skills": "Unexpected"}),
            self.client.post("/auth/complete-profile", headers=headers, json=self.profile(target)),
            self.client.get(f"/recommend/{target}", headers=headers),
        )

    def test_unauthenticated_and_invalid_tokens_are_rejected(self):
        target = self.b["user_id"]
        expired = create_access_token({"sub": str(self.a["user_id"]), "version": 0}, timedelta(seconds=-60))
        for headers in ({}, {"Authorization": "Bearer invalid-token"}, {"Authorization": f"Bearer {expired}"}):
            with self.subTest(headers=bool(headers)):
                responses = self.requests(target, headers)
                self.assertEqual([r.status_code for r in responses], [401] * 4)
                self.assertTrue(all("email" not in r.json() for r in responses))

    def test_cross_account_access_and_mutation_are_rejected(self):
        target = self.b["user_id"]
        before = self.client.get(f"/auth/me/{target}", headers=self.headers(self.b)).json()
        with patch("app.routes.recommendations.recommend_jobs_hybrid") as recommend:
            responses = self.requests(target, self.headers(self.a))
            self.assertEqual([r.status_code for r in responses], [403] * 4)
            recommend.assert_not_called()
        after = self.client.get(f"/auth/me/{target}", headers=self.headers(self.b)).json()
        self.assertEqual(before, after)
        self.assertEqual(after["email"], "beta@example.com")
        with psycopg.connect(self.url) as conn:
            self.assertEqual(conn.execute("SELECT profile_completed FROM users WHERE user_id=%s", (target,)).fetchone()[0], 0)

    def test_owner_can_complete_read_and_update_profile(self):
        own_id = self.a["user_id"]
        headers = self.headers(self.a)
        # Legacy numeric IDs from JavaScript and omission both work.
        complete = self.client.post("/auth/complete-profile", headers=headers,
                                    json=self.profile(own_id))
        self.assertEqual(complete.status_code, 200, complete.text)
        update = self.client.put("/auth/update-profile", headers=headers,
                                 json={"user_id": str(own_id), "skills": "Go, Docker", "preferred_location": "United Kingdom"})
        self.assertEqual(update.status_code, 200, update.text)
        self.assertEqual(self.client.put("/auth/update-profile", headers=headers,
                                        json={"preferred_workplace": "Remote"}).status_code, 200)
        self.assertEqual(self.client.post("/auth/complete-profile", headers=self.headers(self.b),
                                         json=self.profile()).status_code, 200)
        read = self.client.get(f"/auth/me/{own_id}", headers=headers)
        self.assertEqual(read.status_code, 200, read.text)
        self.assertEqual(read.json()["skills"], "Go, Docker")
        self.assertEqual(read.json()["preferred_location"], "United Kingdom")
        self.assertEqual(read.json()["preferred_workplace"], "Remote")
        self.assertEqual(read.json()["email"], "alpha@example.com")
        with psycopg.connect(self.url) as conn:
            self.assertEqual(conn.execute("SELECT profile_completed FROM users WHERE user_id=%s", (own_id,)).fetchone()[0], 1)
        with patch("app.routes.recommendations.recommend_jobs_hybrid", return_value=pd.DataFrame()) as recommend:
            response = self.client.get(f"/recommend/{own_id}", headers=headers)
            self.assertEqual(response.status_code, 200, response.text)
            recommend.assert_called_once_with(own_id, 5)

    def test_revoked_token_cannot_read_or_write_even_own_profile(self):
        own_id = self.a["user_id"]
        with psycopg.connect(self.url) as conn:
            conn.execute("UPDATE users SET auth_version=auth_version+1 WHERE user_id=%s", (own_id,))
        self.assertEqual([r.status_code for r in self.requests(own_id, self.headers(self.a))], [401] * 4)

    def test_unknown_target_does_not_disclose_account_existence(self):
        headers = self.headers(self.a)
        self.assertEqual([r.status_code for r in self.requests(999999, headers)], [403] * 4)
