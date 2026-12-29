"""Check reversible state across detail modal, Explore, Saved Jobs, and reload."""
from pathlib import Path
import unittest
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2] / "frontend"
JOB = {"opportunity_id": 1, "title": "Example job", "company_name": "Example",
       "location": "Remote", "experience_level": "Junior", "skills_required": "Python"}


class SavedUITests(unittest.TestCase):
    def test_save_unsave_and_reload(self):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 864})
                page.add_init_script("localStorage.setItem('access_token', 'test');")
                state = {"saved": False}
                changes = []
                def handle(route):
                    path = urlparse(route.request.url).path
                    if path == "/opportunities/all":
                        return route.fulfill(json={"opportunities": [JOB], "total": 1, "internships": 0,
                                                  "full_time": 1, "has_more": False})
                    if path == "/opportunities/1":
                        return route.fulfill(json={**JOB, "job_description": "<p>Description</p>"})
                    if path == "/interactions/saved" and route.request.method == "GET":
                        return route.fulfill(json={"saved_jobs": [JOB] if state["saved"] else []})
                    if path == "/interactions/saved/1" and route.request.method == "PUT":
                        state["saved"] = route.request.post_data_json["saved"]
                        changes.append(state["saved"])
                        return route.fulfill(json=state)
                    if path == "/interactions/interact":
                        return route.fulfill(json={"status": "interaction logged"})
                    file = ROOT / path.lstrip("/")
                    if file.is_file(): return route.fulfill(path=file)
                    return route.fulfill(status=404, body="")
                page.route("http://vecron.test/**", handle)
                page.goto("http://vecron.test/explore.html")
                button = page.locator("#all-opportunities [data-save-job='1']")
                button.click()
                page.wait_for_function("document.querySelector('#all-opportunities [data-save-job]').textContent === 'Saved'")
                self.assertTrue(button.is_enabled())
                page.get_by_role("button", name="View Details", exact=True).first.click()
                detail = page.locator("#job-detail-save")
                detail.wait_for()
                self.assertEqual(detail.inner_text(), "Saved")
                detail.click()
                page.wait_for_function("document.querySelector('#job-detail-save').textContent === 'Save'")
                self.assertEqual(button.inner_text(), "Save")
                page.get_by_role("button", name="Close job details").click()
                button.click()
                page.wait_for_function("document.querySelector('#all-opportunities [data-save-job]').textContent === 'Saved'")
                page.goto("http://vecron.test/saved.html")
                saved = page.locator("#saved-jobs [data-save-job='1']")
                saved.wait_for()
                self.assertTrue(saved.is_enabled())
                saved.click()
                page.get_by_text("You have not saved any jobs yet.", exact=True).wait_for()
                page.reload()
                page.get_by_text("You have not saved any jobs yet.", exact=True).wait_for()
                self.assertEqual(changes, [True, False, True, False])
            finally:
                browser.close()
