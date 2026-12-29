from pathlib import Path
from urllib.parse import urlparse
import unittest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2] / "frontend"


class PasswordResetUITests(unittest.TestCase):
    def test_eyes_and_reset_flow(self):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1366, "height": 768})
            errors, payloads = [], []
            page.on("pageerror", lambda err: errors.append(str(err)))
            def handle(route):
                path = urlparse(route.request.url).path
                if path.startswith("/auth/password-reset/"):
                    payloads.append((path, route.request.post_data_json))
                    return route.fulfill(json={
                        "/auth/password-reset/request": {"message": "Check your inbox."},
                        "/auth/password-reset/verify": {"message": "Verified.", "reset_token": "test-reset-token"},
                        "/auth/password-reset/complete": {"message": "Password changed."},
                    }[path])
                file = ROOT / (path.lstrip("/") or "index.html")
                return route.fulfill(path=file) if file.is_file() else route.fulfill(status=404, body="")
            page.route("http://vecron.test/**", handle)
            page.goto("http://vecron.test/")
            page.get_by_role("button", name="Sign in", exact=True).first.click()
            eye = page.locator("[data-password-target=login-password]")
            eye.click()
            self.assertEqual(page.locator("#login-password").get_attribute("type"), "text")
            eye.click()
            self.assertEqual(page.locator("#login-password").get_attribute("type"), "password")
            page.locator("#login-email").fill("student@example.com")
            page.locator("#forgot-password").click()
            self.assertEqual(page.locator("#reset-email").input_value(), "student@example.com")
            page.get_by_role("button", name="Send verification code").click()
            page.locator("#reset-code").fill("123456")
            page.get_by_role("button", name="Verify code").click()
            page.locator("#reset-new-password").fill("new-strong-password")
            page.locator("#reset-confirm-password").fill("new-strong-password")
            page.get_by_role("button", name="Change password").click()
            page.get_by_text("Password changed.", exact=True).wait_for()
            self.assertEqual(len(payloads), 3)
            self.assertEqual(payloads[2][1]["reset_token"], "test-reset-token")
            self.assertIsNone(page.evaluate("localStorage.getItem('reset_token')"))
            self.assertEqual(errors, [])
            browser.close()
