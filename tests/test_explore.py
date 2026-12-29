"""Explore list regression tests against disposable PostgreSQL."""
import os
import unittest
import uuid
from unittest.mock import patch

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routes.opportunities import router
from db.create_tables import create_tables

TEST_DB = os.getenv("VECRON_TEST_DATABASE_URL")


@unittest.skipUnless(TEST_DB, "Set VECRON_TEST_DATABASE_URL to a disposable PostgreSQL database")
class ExploreTests(unittest.TestCase):
    def test_bounded_pages_and_detail(self):
        schema = "explore_test_" + uuid.uuid4().hex
        with psycopg.connect(TEST_DB, autocommit=True) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            url = make_conninfo(TEST_DB, options=f"-csearch_path={schema}")
            with patch.dict(os.environ, {"DATABASE_URL": url}):
                create_tables()
                with psycopg.connect(url) as conn:
                    conn.execute("""
                        INSERT INTO opportunities (
                            company_name, title, employment_type, experience_level,
                            skills_required, department, category, location, workplace_type,
                            posted_on, job_description
                        )
                        SELECT 'Company', 'Job ' || i, CASE WHEN i <= 20 THEN 'Internship' ELSE 'Full-time' END,
                               'Junior', 'Python', 'Engineering', 'Software', 'Remote', 'Remote',
                               '2026-12-28'::date, repeat('x', 8000)
                        FROM generate_series(1,85) AS i
                    """)
                app = FastAPI()
                app.include_router(router)
                client = TestClient(app)
                all_ids = []
                for offset, expected_length in [(0, 40), (40, 40), (80, 5)]:
                    result = client.get(f"/opportunities/all?limit=40&offset={offset}")
                    self.assertEqual(result.status_code, 200)
                    data = result.json()
                    self.assertEqual((data["total"], data["internships"], data["full_time"]), (85, 20, 65))
                    self.assertEqual(len(data["opportunities"]), expected_length)
                    self.assertEqual(data["has_more"], offset < 80)
                    for card in data["opportunities"]:
                        self.assertNotIn("job_description", card)
                        all_ids.append(card["opportunity_id"])
                self.assertEqual(all_ids, list(range(85, 0, -1)))
                self.assertEqual(client.get("/opportunities/all?limit=1000").status_code, 422)
                self.assertEqual(client.get("/opportunities/all?offset=-1").status_code, 422)
                detail = client.get("/opportunities/85")
                self.assertEqual(detail.status_code, 200)
                self.assertEqual(len(detail.json()["job_description"]), 8000)
        finally:
            with psycopg.connect(TEST_DB, autocommit=True) as conn:
                conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
