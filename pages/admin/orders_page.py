import datetime

from playwright.sync_api import Page, expect

from config import Config
from pages.base_page import BasePage


class AdminAllOrdersPage(BasePage):
    """Orders > Orders > All Orders, with filters City, Zone, Status (multi-select), dates..."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.heading = page.get_by_role("heading", name="Orders", exact=True)
        self.status_dropdown = page.locator(".select__control").nth(2)  # City, Zone, Status, ...
        self.status_options = page.locator(".select__menu .select__option")
        self.from_date = page.locator("input[type='date']").nth(0)
        self.to_date = page.locator("input[type='date']").nth(1)
        self.search_button = page.get_by_role("button", name="Search", exact=True)
        self.rows = page.locator("table tbody tr")
        self.selected_statuses: list[str] = []

    def wait_until_loaded(self) -> None:
        expect(self.heading).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)
        expect(self.status_dropdown).to_be_visible()

    def set_dates_to_today(self) -> None:
        today = datetime.date.today()
        self.fill(self.from_date, today.isoformat(), "From Date")
        self.fill(self.to_date, today.isoformat(), "To Date")

    def filter_status(self, status: str) -> None:
        """Make `status` the only selected status (the dropdown keeps earlier choices otherwise)."""
        self.click(self.status_dropdown, "Status dropdown")
        for previous in self.selected_statuses:
            # clicking a selected option again removes it
            self.click(self.status_options.filter(has_text=previous).first, f"Status '{previous}' (remove)")
        self.click(self.status_options.filter(has_text=status).first, f"Status '{status}'")
        self.selected_statuses = [status]
        self.heading.click()  # close the menu (Escape would clear the selection)
        expect(self.status_dropdown).to_have_text(status)

    def search(self, wait_ms: int = 3000) -> list[str]:
        """Search and return the CN numbers listed (first page)."""
        self.click(self.search_button, "Search button")
        self.page.wait_for_load_state("networkidle")
        self.page.wait_for_timeout(wait_ms)  # let the result be seen
        return [row.locator("td").first.inner_text().strip() for row in self.rows.all()]

    def verify_orders_with_status(self, status: str, order_ids: list[str]) -> int:
        self.filter_status(status)
        listed = self.search()
        missing = [o for o in order_ids if o not in listed]
        assert not missing, f"Orders not listed under '{status}' for today in admin: {missing}"
        self.checkpoint(f"All Orders (today) - {status}: {len(listed)} order(s) incl. {', '.join(order_ids)}")
        return len(listed)
