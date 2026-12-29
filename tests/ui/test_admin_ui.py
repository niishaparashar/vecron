"""Browser regression test with fake API data; no production credentials."""
from pathlib import Path
import unittest
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2] / "frontend"
BATCH = {
    "status": "success", "created_at": "2026-12-29T06:06:36",
    "received_count": 30, "inserted_count": 0, "updated_count": 30,
}
ANALYTICS = {
    "total_users": 5, "registered_today": 0, "total_interactions": 33,
    "top_skills": [{"skill": skill, "count": 2} for skill in
                   ("Python", "JavaScript", "Machine Learning", "SQL", "AWS")],
}
MOCK = {
    "/admin/analytics": ANALYTICS,
    "/admin/users": {"users": [{"user_id": 1, "full_name": "Test", "email": "test@example.com",
                               "skills": "A <b>skill</b>", "preferred_location": "X <i>city</i>"}]},
    "/admin/ingestion-logs": {"latest": BATCH, "logs": [BATCH]},
}


class AdminLayoutTests(unittest.TestCase):
    def test_desktop_and_mobile_layout(self):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                for width, height in [(1536, 864), (390, 844)]:
                    with self.subTest(width=width):
                        page = browser.new_page(viewport={"width": width, "height": height})
                        page.add_init_script("""
                            localStorage.setItem('access_token', 'test');
                            localStorage.setItem('is_admin', 'true');
                            localStorage.setItem('full_name', 'Test Admin');
                        """)
                        calls = []
                        errors = []
                        page.on("pageerror", lambda err: errors.append(str(err)))

                        def handle(route):
                            path = urlparse(route.request.url).path
                            if path in MOCK:
                                calls.append(path)
                                return route.fulfill(json=MOCK[path])
                            file = ROOT / path.lstrip("/")
                            if file.is_file():
                                return route.fulfill(path=file)
                            return route.fulfill(status=404, body="")

                        page.route("http://vecron.test/**", handle)
                        page.goto("http://vecron.test/admin.html")
                        page.locator("#top-skill .skill-chip").last.wait_for()
                        page.wait_for_function("document.querySelector('#ingestion-received').textContent === '30'")
                        self.assertEqual(page.locator(".skill-chip").all_text_contents(),
                                         ["Python", "JavaScript", "Machine Learning", "SQL", "AWS"])
                        self.assertEqual(calls.count("/admin/analytics"), 1)
                        self.assertEqual(page.get_by_text("Latest Batch Status", exact=True).count(), 1)
                        self.assertEqual(page.get_by_text("Batch Received", exact=True).count(), 1)
                        heights = page.locator(".stat-box").evaluate_all(
                            "(elements) => elements.map(e => e.getBoundingClientRect().height)")
                        self.assertLess(max(heights), 230)
                        self.assertFalse(page.evaluate("document.documentElement.scrollWidth > innerWidth"))
                        self.assertEqual(page.locator("#users-table .skills-text").inner_text(), "A <b>skill</b>")
                        self.assertEqual(page.locator("#users-table tbody b, #users-table tbody i").count(), 0)
                        self.assertEqual(errors, [])
                        page.close()
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
