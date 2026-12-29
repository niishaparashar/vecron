"""Exercise Explore with fake API responses, including 503 recovery."""
from pathlib import Path
import unittest
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2] / "frontend"


class ExploreLayoutTests(unittest.TestCase):
    def test_explore_pagination_and_retry(self):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 864})
                page.add_init_script("localStorage.setItem('access_token', 'test');")
                requests = []
                def handle(route):
                    parsed = urlparse(route.request.url)
                    if parsed.path == "/opportunities/all":
                        params = parse_qs(parsed.query)
                        offset = int(params["offset"][0])
                        requests.append(offset)
                        if len(requests) == 1:
                            return route.fulfill(status=503, body="temporarily unavailable")
                        jobs = [{"opportunity_id": i, "title": f"Job {i}", "company_name": "Example",
                                 "location": "Remote", "skills_required": "<img src=x onerror=alert(1)>",
                                 "posted_on": "2026-12-28"} for i in range(offset+1, min(offset+41, 46))]
                        return route.fulfill(json={"opportunities": jobs, "total": 45,
                                            "internships": 5, "full_time": 40, "has_more": offset == 0})
                    if parsed.path == "/interactions/saved":
                        return route.fulfill(json={"saved_jobs": []})
                    file = ROOT / parsed.path.lstrip("/")
                    if file.is_file():
                        return route.fulfill(path=file)
                    return route.fulfill(status=404, body="")
                page.route("http://vecron.test/**", handle)
                page.goto("http://vecron.test/explore.html")
                page.get_by_role("button", name="Retry").click()
                page.wait_for_function("document.querySelectorAll('#all-opportunities .job-card').length === 40")
                self.assertIn("Showing 1–40 of 45", page.locator("#explore-status").inner_text())
                self.assertEqual(page.locator("#all-opportunities img").count(), 0)
                page.get_by_role("button", name="Next").click()
                page.wait_for_function("document.querySelectorAll('#all-opportunities .job-card').length === 5")
                self.assertTrue(page.get_by_role("button", name="Next").is_disabled())
                page.get_by_role("button", name="Previous").click()
                page.wait_for_function("document.querySelectorAll('#all-opportunities .job-card').length === 40")
                self.assertEqual(requests, [0,0,40,0])
            finally:
                browser.close()
