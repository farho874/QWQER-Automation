from playwright.sync_api import Page, expect

from config import Config
from pages.base_page import BasePage


class AdminLoginPage(BasePage):
    def __init__(self, page: Page):
        super().__init__(page)
        self.username_input = page.locator("input[name='username']")
        self.password_input = page.locator("input[name='password']")
        self.login_button = page.locator("button[type='submit']")
        self.popup = page.locator(".swal2-popup")

    def load(self) -> "AdminLoginPage":
        self.open(Config.ADMIN_URL)
        expect(self.username_input).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)
        return self

    def attempt_login(self, username: str, password: str) -> str:
        """Negative login: 'Login disabled' if the button stays disabled, else the popup text."""
        self.fill(self.username_input, username, "Username")
        self.fill(self.password_input, password, "Password", secret=True)
        if not self.login_button.is_enabled():
            self.checkpoint("Login button disabled")
            return "Login disabled"
        self.click(self.login_button, "Login button")
        expect(self.popup).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)
        message = " ".join(self.popup.inner_text().replace("×", " ").split())
        self.checkpoint(f"Portal answered: {message}")
        return message

    def login(self, username: str, password: str) -> None:
        self.fill(self.username_input, username, "Username")
        self.fill(self.password_input, password, "Password", secret=True)
        self.click(self.login_button, "Login button")
        # The login URL carries ?next=/orders/pickup-requests, so we land there by default
        self.page.wait_for_url("**/orders/pickup-requests**", timeout=Config.PAGE_LOAD_TIMEOUT)
