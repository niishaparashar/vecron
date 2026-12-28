"""Regression tests. Set VECRON_TEST_DATABASE_URL to a disposable PostgreSQL DB."""
import csv
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import psycopg
import requests
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo
from psycopg import sql

# Only use deliberately supplied test database; never reuse production DATABASE_URL.
TEST_DB = os.getenv("VECRON_TEST_DATABASE_URL")
os.environ.setdefault("VECRON_INGESTION_KEY", "test-ingestion-key")
from scripts import sync_jobs
from scripts.export_opportunities import export_opportunities


def job(i):
    return {
        "company_name": "Example Company",
        "title": f"Software Engineer {i}",
        "employment_type": "Full-time",
        "experience_level": "Junior",
        "skills_required": "Python",
        "department": "Engineering",
        "category": "Software Engineering",
        "location": "Remote",
        "workplace_type": "Remote",
        "posted_on": "2026-12-28",
        "apply_url": f"https://example.com/{i}",
        "job_description": "A synthetic description.",
    }


class SyncTests(unittest.TestCase):
    @patch("scripts.sync_jobs.time.sleep")
    @patch("scripts.sync_jobs.requests.post")
    def test_batches_retry_transient_gateway_errors(self, post, sleep):
        ok = Mock(status_code=200)
        post.side_effect = [Mock(status_code=502), ok, ok, ok]
        sync_jobs.push_opportunities([job(i) for i in range(101)])
        batches = [c.kwargs["json"]["opportunities"] for c in post.call_args_list]
        self.assertEqual([len(b) for b in batches], [50, 50, 50, 1])
        self.assertEqual(batches[0], batches[1])
        sleep.assert_called_once_with(5)

    @patch("scripts.sync_jobs.requests.post")
    def test_auth_error_does_not_retry_or_continue(self, post):
        response = Mock(status_code=401)
        response.raise_for_status.side_effect = requests.HTTPError("Unauthorized")
        post.return_value = response
        with self.assertRaises(requests.HTTPError):
            sync_jobs.push_opportunities([job(i) for i in range(51)])
        post.assert_called_once()


class RouteTests(unittest.TestCase):
    """HTTP regression tests that work without a running database."""
    def setUp(self):
        from fastapi import FastAPI
        from app.routes.admin import router
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)
        self.env = patch.dict(os.environ, {"N8N_INGESTION_KEY": "test-ingestion-key"})
        self.env.start()
        self.addCleanup(self.env.stop)

    @patch("app.routes.admin.get_db")
    def test_ingestion_no_longer_reads_whole_table_or_writes_csv(self, get_db):
        conn = get_db.return_value
        cursor = conn.cursor.return_value
        cursor.fetchone.side_effect = [None, {"opportunity_id": 41}]
        cursor.fetchall.side_effect = AssertionError("Full table loaded during ingestion")
        response = self.client.post("/admin/opportunities/ingest",
                                    json={"opportunities": [job(1), job(2)]},
                                    headers={"X-Ingestion-Key": "test-ingestion-key"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"received": 2, "inserted": 1, "updated": 1, "csv_path": None})
        conn.commit.assert_called_once()
        conn.close.assert_called_once()
        cursor.fetchall.assert_not_called()
        statements = [" ".join(c.args[0].split()) for c in cursor.execute.call_args_list]
        self.assertFalse(any("SELECT opportunity_id, company_name" in sql for sql in statements))
        self.assertTrue(any("pg_advisory_xact_lock" in sql for sql in statements))
        self.assertTrue(any("INSERT INTO ingestion_logs" in sql for sql in statements))

    @patch("app.routes.admin.get_db")
    def test_failed_insert_rolls_back_and_records_failure(self, get_db):
        connection = Mock()
        failure_connection = Mock()
        get_db.side_effect = [connection, failure_connection]
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = None
        def execute(statement, *args):
            if "INSERT INTO opportunities" in statement:
                raise RuntimeError("simulated insertion failure")
        cursor.execute.side_effect = execute
        response = self.client.post("/admin/opportunities/ingest",
                                    json={"opportunities": [job(1)]},
                                    headers={"X-Ingestion-Key": "test-ingestion-key"})
        self.assertEqual(response.status_code, 500)
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()
        connection.close.assert_called_once()
        failure_connection.commit.assert_called_once()
        failure_connection.close.assert_called_once()


@unittest.skipUnless(TEST_DB, "Set VECRON_TEST_DATABASE_URL to a disposable PostgreSQL database")
class IngestionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import uuid
        cls.schema = "vecron_test_" + uuid.uuid4().hex
        with psycopg.connect(TEST_DB, autocommit=True) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(cls.schema)))
        cls.env = patch.dict(os.environ, {
            "DATABASE_URL": make_conninfo(TEST_DB, options=f"-csearch_path={cls.schema}"),
            "N8N_INGESTION_KEY": "test-ingestion-key",
        })
        cls.env.start()
        cls.addClassCleanup(cls.env.stop)
        cls.addClassCleanup(cls.drop_schema)
        from app.main import app
        cls.client = TestClient(app)

    @classmethod
    def drop_schema(cls):
        with psycopg.connect(TEST_DB, autocommit=True) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(cls.schema)))

    def setUp(self):
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            conn.execute("TRUNCATE opportunities, interactions, ingestion_logs RESTART IDENTITY")

    def ingest(self, jobs, key="test-ingestion-key"):
        return self.client.post("/admin/opportunities/ingest",
                                json={"opportunities": jobs},
                                headers={"X-Ingestion-Key": key})

    def test_full_sync_and_safe_repeat(self):
        jobs = [job(i) for i in range(431)]
        def post(url, json, headers, timeout):
            return self.client.post("/admin/opportunities/ingest", json=json,
                                    headers=headers)
        with patch("scripts.sync_jobs.requests.post", side_effect=post) as mocked:
            sync_jobs.push_opportunities(jobs)
            sync_jobs.push_opportunities(jobs)
        self.assertEqual(mocked.call_count, 18)
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM opportunities").fetchone()[0], 431)
            self.assertEqual(conn.execute("SELECT sum(inserted_count), sum(updated_count) FROM ingestion_logs").fetchone(), (431, 431))
            self.assertEqual(conn.execute("SELECT count(*) FROM pg_indexes WHERE indexname = 'opportunities_ingestion_lookup_idx' AND schemaname = current_schema()").fetchone()[0], 1)
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "snapshot.csv"
            export_opportunities(output)
            with output.open() as f:
                self.assertEqual(len(list(csv.DictReader(f))), 431)

    def test_wrong_key_and_invalid_batch_are_not_persisted(self):
        self.assertEqual(self.ingest([job(1)], "incorrect").status_code, 401)
        invalid = dict(job(2), posted_on="2026-99-99")
        self.assertEqual(self.ingest([job(1), invalid]).status_code, 500)
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM opportunities").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT count(*) FROM ingestion_logs WHERE status='failed'").fetchone()[0], 2)
