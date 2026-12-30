from playwright.sync_api import Page, expect

from config import Config
from pages.base_page import BasePage


class MerchantHeader(BasePage):
    """Top navigation bar of the merchant portal (menus, profile dropdown, logout)."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.orders_menu = page.get_by_text("Order", exact=True)
        self.pickup_request_link = page.locator("a[href='/pickup-request']")
        self.place_order_link = page.locator("a[href='/home']")
        self.orders_link = page.locator("a[href='/orderlist']")
        self.profile_dropdown = page.locator("span.username-limit-characters")
        self.logout_option = page.get_by_text("Logout", exact=True)
        self.logout_popup = page.locator(".modal-container-logout")
        self.logout_yes_button = self.logout_popup.get_by_role("button", name="Yes")

    def wait_until_loaded(self) -> None:
        expect(self.profile_dropdown).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)

    def go_to_place_order(self) -> None:
        self.click(self.orders_menu, "Order dropdown")
        self.click(self.place_order_link, "Place Order")
        self.page.wait_for_url("**/home")

    def go_to_orders(self) -> None:
        self.click(self.orders_menu, "Order dropdown")
        self.click(self.orders_link, "Orders")
        self.page.wait_for_url("**/orderlist")

    def go_to_pickup_request(self) -> None:
        self.click(self.orders_menu, "Order dropdown")
        self.click(self.pickup_request_link, "Pickup Request")
        self.page.wait_for_url("**/pickup-request")

    def logout(self) -> None:
        self.click(self.profile_dropdown, "Profile dropdown")
        self.click(self.logout_option, "Logout")
        expect(self.logout_popup).to_be_visible()
        self.checkpoint("Logout confirmation popup shown")
        self.click(self.logout_yes_button, "Logout popup -> Yes")
        self.page.wait_for_url("**/auth/login**", timeout=Config.PAGE_LOAD_TIMEOUT)
        self.log.info("Verified: merchant logged out")
