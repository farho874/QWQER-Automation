from playwright.sync_api import Page, expect

from config import Config
from pages.admin.login_page import AdminLoginPage
from pages.base_page import BasePage


class AdminHeader(BasePage):
    """Top menu of the admin portal."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.scans_menu = page.get_by_role("banner").get_by_text("Scans", exact=True).first
        self.orders_menu = page.get_by_role("banner").get_by_text("Orders", exact=True).first
        self.open_menu = page.locator(".dropdown-menu.show")
        self.orders_submenu = self.open_menu.locator("a.dropdown-toggle", has_text="Orders")
        self.receiving_link = page.get_by_role("link", name="Receiving from Merchant")
        self.handover_link = page.get_by_role("link", name="Handover to Partner")
        self.all_orders_link = page.get_by_role("link", name="All Orders", exact=True)
        self.customers_menu = page.get_by_role("banner").get_by_role("button", name="Customers")
        self.delivery_merchants_link = page.get_by_role("link", name="Delivery Merchants").first

    def ensure_logged_in(self) -> None:
        """Use the open admin session, or log in if there is none."""
        if not self.page.url.startswith(Config.ADMIN_URL.split("/auth")[0]):
            self.open(Config.ADMIN_URL.split("/auth")[0] + "/orders/pickup-requests")
        login = AdminLoginPage(self.page)
        try:
            self.scans_menu.wait_for(timeout=10000)
            self.log.info("Verified: admin already logged in")
        except Exception:
            login.load().login(Config.ADMIN_USERNAME, Config.ADMIN_PASSWORD)
            expect(self.scans_menu).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)

    def _wait_for_page(self, url: str) -> bool:
        """Wait for the new page. Leaving a scan page with a partner selected first asks 'Are you sure?
        You want to move away from this page?' - answered 'Yes, leave'. True if that alert came up."""
        try:
            self.page.wait_for_url(url, timeout=5000)
            return False
        except Exception:
            self._confirm_alert(5000)
            self.page.wait_for_url(url, timeout=Config.PAGE_LOAD_TIMEOUT)
            return True

    def go_to_receiving_from_merchant(self) -> None:
        self.click(self.scans_menu, "Scans menu")
        self.click(self.receiving_link, "Receiving from Merchant")
        self._wait_for_page("**/scans/receiving-from-merchant")

    def _confirm_alert(self, timeout: int) -> bool:
        """Answer Yes to a confirmation alert if one comes up within `timeout` ms."""
        confirm = self.page.locator(".swal2-popup:visible .swal2-confirm").first
        try:
            confirm.wait_for(timeout=timeout)
            name = confirm.inner_text().strip()
            self.log.info("Click: Alert '%s'", name)
            confirm.click(timeout=5000)
        except Exception:  # none came up, or it closed by itself
            return False
        try:
            self.page.locator(".swal2-popup").first.wait_for(state="detached", timeout=5000)
        except Exception:
            pass
        return True

    def go_to_handover_to_partner(self) -> None:
        self.click(self.scans_menu, "Scans menu")
        self.click(self.handover_link, "Handover to Partner")
        # A confirmation may also come up when the Handover page opens: answer Yes
        if not self._wait_for_page("**/scans/delivery-handovers"):
            self._confirm_alert(3000)

    def go_to_delivery_merchants(self) -> None:
        self.click(self.customers_menu, "Customers menu")
        self.click(self.delivery_merchants_link, "Delivery Merchants")
        self._wait_for_page("**/customers/merchant-users")

    def go_to_all_orders(self) -> None:
        self.click(self.orders_menu, "Orders menu")
        self.click(self.orders_submenu, "Orders submenu")
        self.click(self.all_orders_link, "All Orders")
        self._wait_for_page("**/orders")
