"""Exercise public job-list and detail UI with bounded data and encoded descriptions."""
from pathlib import Path
import html
import unittest
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2] / "frontend"
# The live Vinted description uses entity-encoded markup; fixture is synthetic.
ENCODED = html.escape(
    '<div class="content-intro"><h2><strong>About role&nbsp;</strong></h2>'
    '<p>We build useful tools.</p><ul><li>Build systems</li><li>Collaborate</li></ul>'
    '<script>window.badScript = true</script><img src=x onerror="window.badImage=true">'
    '<a href="javascript:alert(1)" onclick="alert(2)">Unsafe link</a>'
    '<a href="https://example.com/">Company site</a></div>'
)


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
                        offset, limit = int(params["offset"][0]), int(params["limit"][0])
                        requests.append((offset, limit))
                        if len(requests) == 1:
                            return route.fulfill(status=503, body="temporarily unavailable")
                        jobs = [{"opportunity_id": i, "title": f"Job {i}", "company_name": "Example",
                                 "location": "Remote", "skills_required": "<img src=x onerror=alert(1)>",
                                 "posted_on": "2026-12-28"} for i in range(offset+1, min(offset+limit+1, 146))]
                        return route.fulfill(json={"opportunities": jobs, "total": 145,
                                            "internships": 5, "full_time": 140, "has_more": offset+limit<145})
                    if parsed.path == "/opportunities/1":
                        return route.fulfill(json={"opportunity_id": 1, "title": "Job 1",
                            "company_name": "Example", "job_description": ENCODED,
                            "apply_url": "https://example.com/"})
                    if parsed.path == "/interactions/saved":
                        return route.fulfill(json={"saved_jobs": []})
                    if parsed.path == "/interactions/interact":
                        return route.fulfill(json={"status": "interaction logged"})
                    file = ROOT / parsed.path.lstrip("/")
                    if file.is_file():
                        return route.fulfill(path=file)
                    return route.fulfill(status=404, body="")
                page.route("http://vecron.test/**", handle)
                page.goto("http://vecron.test/explore.html")
                page.get_by_role("button", name="Retry").click()
                page.wait_for_function("document.querySelectorAll('#all-opportunities .job-card').length === 100")
                self.assertIn("Showing 1–100 of 145", page.locator("#explore-status").inner_text())
                self.assertEqual(page.locator("#all-opportunities img").count(), 0)
                page.get_by_role("button", name="View Details", exact=True).first.click()
                description = page.locator("#job-detail-description")
                description.locator("h2").wait_for()
                self.assertEqual(description.locator("li").all_text_contents(), ["Build systems", "Collaborate"])
                self.assertNotIn("<li>", description.inner_text())
                self.assertNotIn("window.badScript", description.inner_text())
                self.assertEqual(description.locator("script,img,iframe,[onclick]").count(), 0)
                self.assertIsNone(description.get_by_text("Unsafe link").get_attribute("href"))
                self.assertEqual(description.get_by_text("Company site").get_attribute("href"), "https://example.com/")
                self.assertFalse(page.evaluate("Boolean(window.badScript || window.badImage)"))
                # A second parsing level for doubly escaped sources, and plain text safety.
                self.assertEqual(page.evaluate("""() => {
                    const host=document.createElement('div');
                    host.append(sanitizeJobDescription('&amp;lt;p&amp;gt;Double&amp;lt;/p&amp;gt;'));
                    return host.querySelector('p').textContent;
                }"""), "Double")
                page.get_by_role("button", name="Close job details").click()
                page.locator("#explore-top-next").click()
                page.wait_for_function("document.querySelectorAll('#all-opportunities .job-card').length === 45")
                self.assertTrue(page.locator("#explore-next").is_disabled())
                page.locator("#explore-page-size").select_option("40")
                page.wait_for_function("document.querySelectorAll('#all-opportunities .job-card').length === 40")
                page.locator("#explore-jump").fill("3")
                page.locator("#explore-go").click()
                page.wait_for_function("document.querySelector('#explore-status').textContent.includes('81–120')")
                self.assertIn((80, 40), requests)
            finally:
                browser.close()
