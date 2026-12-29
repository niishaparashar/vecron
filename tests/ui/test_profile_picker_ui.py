"""Exercise the same profile pickers on every user-facing entry point."""
import os
from pathlib import Path
import unittest
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2] / "frontend"


class ProfilePickerTests(unittest.TestCase):
    def test_profile_edit_and_onboarding(self):
        with sync_playwright() as playwright:
            path = os.getenv("VECRON_TEST_CHROMIUM")
            browser = playwright.chromium.launch(**({"executable_path": path} if path else {}))
            try:
                page = browser.new_page(viewport={"width": 1024, "height": 800})
                page.add_init_script("""localStorage.setItem('user_id', '1');
                  localStorage.setItem('access_token', 'test');
                  localStorage.setItem('full_name','Test User');""")
                page.on("dialog", lambda dialog: dialog.accept())
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                profile = {"full_name":"Test User", "email":"test@example.com", "experience_level":"Beginner",
                           "skills":"Python, Legacy Skill", "preferred_location":"uk", "preferred_workplace":"Hybrid"}
                updates = []
                auth_headers = []
                def handle(route):
                    url = urlparse(route.request.url).path
                    if url.startswith("/auth/me/") or url in ("/auth/update-profile", "/auth/complete-profile") or url.startswith("/recommend/"):
                        auth_headers.append(route.request.headers.get("authorization"))
                    if url == "/auth/me/1":
                        return route.fulfill(json=profile)
                    if url in ("/auth/update-profile", "/auth/complete-profile"):
                        updates.append(route.request.post_data_json)
                        profile.update(route.request.post_data_json)
                        return route.fulfill(json={"message":"Profile updated"})
                    if url == "/recommend/1":
                        return route.fulfill(json={"recommendations":[]})
                    if url == "/opportunities/all":
                        return route.fulfill(json={"opportunities":[],"total":0,"internships":0,"full_time":0,"has_more":False})
                    if url == "/interactions/saved":
                        return route.fulfill(json={"saved_jobs":[]})
                    file = ROOT / url.lstrip("/")
                    if file.is_file(): return route.fulfill(path=file)
                    return route.fulfill(status=404, body="")
                page.route("http://vecron.test/**", handle)
                for path, skill in (("dashboard.html","Kubernetes"),("explore.html","Django REST Framework"),("saved.html","TensorFlow")):
                    page.goto("http://vecron.test/" + path)
                    page.locator("#profile-icon").click()
                    page.get_by_text("My Profile", exact=True).click()
                    page.locator("#pv-name").filter(has_text="Test User").wait_for()
                    page.get_by_role("button", name="Update", exact=True).click()
                    page.get_by_role("button", name="Remove Legacy Skill").wait_for()
                    search = page.locator("#skill-search")
                    search.fill(skill[:6])
                    page.locator("#skill-options").get_by_role("button", name=skill, exact=True).click()
                    page.get_by_role("button", name="Remove " + skill).wait_for()
                    search.fill("PYTHON")
                    self.assertEqual(page.locator("#skill-options").get_by_role("button", name="Python", exact=True).count(), 0)
                    search.fill("A <custom> skill")
                    page.get_by_role("button", name="Add custom skill: A <custom> skill").click()
                    page.get_by_role("button", name="Remove A <custom> skill").click()
                    location = page.locator("#preferred_location")
                    location.fill("uk")
                    page.locator(".country-options").get_by_role("button", name="United Kingdom", exact=True).click()
                    self.assertEqual(location.input_value(), "United Kingdom")
                    page.get_by_role("button", name="Save Changes").click()
                    page.locator("#profile-view").wait_for()
                    self.assertIn(skill, updates[-1]["skills"])
                    self.assertIn("Legacy Skill", updates[-1]["skills"])
                    self.assertEqual(updates[-1]["preferred_location"], "United Kingdom")
                # Onboarding shares the catalogue, including countries outside popular defaults.
                page.goto("http://vecron.test/profile.html")
                page.locator("#location").fill("liecht")
                page.get_by_role("button", name="Liechtenstein", exact=True).click()
                page.get_by_role("button", name="Continue").click()
                page.wait_for_url("**/skills.html")
                page.locator("#onboarding-skill-search").fill("AutoCAD")
                page.get_by_role("button", name="AutoCAD", exact=True).click()
                page.get_by_role("button", name="Complete Setup").click()
                page.wait_for_url("**/dashboard.html")
                self.assertEqual(updates[-1]["skills"], "AutoCAD")
                self.assertEqual(updates[-1]["preferred_location"], "Liechtenstein")
                self.assertTrue(auth_headers)
                self.assertTrue(all(header == "Bearer test" for header in auth_headers))
                self.assertEqual(errors, [])
            finally:
                browser.close()
