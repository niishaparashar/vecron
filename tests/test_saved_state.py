"""Saved-state concurrency tests against a disposable PostgreSQL database."""
import os
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routes.interactions import router
from app.core.security import create_access_token
from db.create_tables import create_tables

TEST_DB = os.getenv("VECRON_TEST_DATABASE_URL")


@unittest.skipUnless(TEST_DB, "Set VECRON_TEST_DATABASE_URL to a disposable PostgreSQL database")
class SavedStateTests(unittest.TestCase):
    def test_idempotency_concurrency_isolation_and_legacy_save(self):
        schema = "saved_test_" + uuid.uuid4().hex
        with psycopg.connect(TEST_DB, autocommit=True) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            url = make_conninfo(TEST_DB, options=f"-csearch_path={schema}")
            with patch.dict(os.environ, {"DATABASE_URL": url, "JWT_SECRET_KEY": "test-secret-" + "X" * 48}):
                create_tables()
                with psycopg.connect(url) as conn:
                    conn.execute("""
                        INSERT INTO users (full_name,email,password_hash) VALUES
                        ('Test A','a@example.com','test-hash'),
                        ('Test B','b@example.com','test-hash')
                    """)
                    conn.execute("""
                        INSERT INTO opportunities (
                            company_name,title,employment_type,experience_level,skills_required,
                            department,category,location,workplace_type,posted_on
                        ) VALUES
                        ('Company','Job 1','Full-time','Junior','Python','Engineering','Software','Remote','Remote','2026-12-28'),
                        ('Company','Job 2','Full-time','Junior','Python','Engineering','Software','Remote','Remote','2026-12-28')
                    """)
                app = FastAPI()
                app.include_router(router)
                def headers(user):
                    return {"Authorization": "Bearer " + create_access_token({"sub": str(user), "version": 0})}
                def put(user, opportunity_id, saved):
                    with TestClient(app) as client:
                        response = client.put(f"/interactions/saved/{opportunity_id}",
                                              headers=headers(user), json={"saved": saved})
                        return response.status_code, response.json()
                def legacy_save():
                    with TestClient(app) as client:
                        return client.post("/interactions/interact", headers=headers(1),
                                           json={"opportunity_id": 1, "interaction_type": "save"}).status_code

                self.assertEqual(put(2, 1, True), (200, {"saved": True}))
                self.assertEqual(put(1, 2, True), (200, {"saved": True}))
                with TestClient(app) as client:
                    for interaction in ("view", "apply"):
                        self.assertEqual(client.post("/interactions/interact", headers=headers(1),
                                                     json={"opportunity_id": 1, "interaction_type": interaction}).status_code, 200)
                    self.assertIn(client.put("/interactions/saved/1", json={"saved": True}).status_code, (401, 403))
                    self.assertEqual(client.put("/interactions/saved/1", headers=headers(1),
                                                json={"saved": "false"}).status_code, 422)
                    self.assertEqual(client.put("/interactions/saved/999", headers=headers(1),
                                                json={"saved": True}).status_code, 404)

                # Simultaneous repeated saves, mixing old and new clients.
                with ThreadPoolExecutor(max_workers=6) as pool:
                    responses = list(pool.map(lambda i: legacy_save() if i % 2 else put(1, 1, True)[0], range(12)))
                self.assertEqual(responses, [200] * 12)
                with psycopg.connect(url) as conn:
                    self.assertEqual(conn.execute("""
                        SELECT count(*) FROM interactions WHERE user_id=1 AND opportunity_id=1
                            AND interaction_type='save'
                    """).fetchone()[0], 1)
                with TestClient(app) as client:
                    self.assertEqual({j["opportunity_id"] for j in client.get(
                        "/interactions/saved", headers=headers(1)).json()["saved_jobs"]}, {1, 2})
                with ThreadPoolExecutor(max_workers=6) as pool:
                    responses = list(pool.map(lambda _: put(1, 1, False), range(12)))
                self.assertEqual(responses, [(200, {"saved": False})] * 12)
                with psycopg.connect(url) as conn:
                    self.assertEqual(conn.execute("""
                        SELECT interaction_type FROM interactions WHERE user_id=1 AND opportunity_id=1
                        ORDER BY interaction_type
                    """).fetchall(), [("apply",), ("view",)])
                    self.assertEqual(conn.execute("""
                        SELECT user_id, opportunity_id FROM interactions
                        WHERE interaction_type='save' ORDER BY user_id, opportunity_id
                    """).fetchall(), [(1,2),(2,1)])
                with TestClient(app) as client:
                    self.assertEqual({j["opportunity_id"] for j in client.get(
                        "/interactions/saved", headers=headers(1)).json()["saved_jobs"]}, {2})
                    self.assertEqual({j["opportunity_id"] for j in client.get(
                        "/interactions/saved", headers=headers(2)).json()["saved_jobs"]}, {1})
                self.assertEqual(put(1, 1, True), (200, {"saved": True}))
        finally:
            with psycopg.connect(TEST_DB, autocommit=True) as conn:
                conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
