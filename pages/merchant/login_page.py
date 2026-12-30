from playwright.sync_api import Page, expect

from config import Config
from pages.base_page import BasePage


class MerchantLoginPage(BasePage):
    def __init__(self, page: Page):
        super().__init__(page)
        self.username_input = page.locator("input[name='username']")
        self.password_input = page.locator("input[name='password']")
        self.sign_in_button = page.get_by_role("button", name="SIGN IN")
        self.field_errors = page.locator(".error")
        self.popup = page.locator(".swal2-popup")

    def load(self) -> "MerchantLoginPage":
        self.open(Config.MERCHANT_URL)
        expect(self.username_input).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)
        return self

    def attempt_login(self, username: str, password: str) -> str:
        """Negative login: returns what the portal answered. If Sign In stays disabled the field
        errors are returned (e.g. 'Username is required'), else the popup text ('Invalid Credentials')."""
        self.fill(self.username_input, username, "Username")
        self.fill(self.password_input, password, "Password", secret=True)
        if not self.sign_in_button.is_enabled():
            errors = "; ".join(t.strip() for t in self.field_errors.all_inner_texts() if t.strip())
            self.checkpoint(f"Sign In button disabled - {errors or 'no message'}")
            return f"Sign In disabled: {errors}"
        self.click(self.sign_in_button, "Sign In button")
        expect(self.popup).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)
        message = " ".join(self.popup.inner_text().replace("×", " ").split())
        self.checkpoint(f"Portal answered: {message}")
        return message

    def login(self, username: str, password: str) -> None:
        self.fill(self.username_input, username, "Username")
        self.fill(self.password_input, password, "Password", secret=True)
        self.click(self.sign_in_button, "Sign In button")
        expect(self.toast("Login Successful")).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)
        self.checkpoint("Merchant login successful")
