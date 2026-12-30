import datetime
import re

from playwright.sync_api import Page, expect

from config import Config
from pages.base_page import BasePage


class MerchantPickupRequestPage(BasePage):
    def __init__(self, page: Page):
        super().__init__(page)
        self.create_pickup_request_button = page.get_by_role("button", name="Create Pickup Request")
        self.modal = page.locator("form.add-pickup-request-form")
        self.parcels_input = self.modal.locator("#parcels")
        self.pickup_date = self.modal.locator("input.custom-date-picker")
        self.list_to_date = page.locator("input.custom-date-picker").nth(1)  # list filter: From, To
        self.no_window = self.modal.get_by_text("No Pickup Window Found")
        self.generate_button = self.modal.get_by_role("button", name="Generate Pickup Request")
        self.first_row_id = page.locator("table.table tbody tr").first.locator("td").nth(1)
        self.new_tab = page.get_by_role("tab", name=re.compile(r"^New \(\d+\)$"))

    def wait_until_loaded(self) -> None:
        expect(self.create_pickup_request_button).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)
        expect(self.new_tab).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)
        # List up to tomorrow: late in the day a new request is booked for the next day
        self._choose_tomorrow(self.list_to_date, "Filter To date")
        self.page.wait_for_timeout(2000)

    def _choose_tomorrow(self, date_input, name: str) -> None:
        """Pick tomorrow in a react-datepicker field."""
        tomorrow = datetime.date.today() + datetime.timedelta(days=1)
        self.click(date_input, name)
        if tomorrow.month != datetime.date.today().month:
            self.click(self.page.locator(".react-datepicker__navigation--next"), "Next month")
        day = self.page.locator(
            f".react-datepicker__day--{tomorrow.day:03d}:not(.react-datepicker__day--outside-month)").first
        self.click(day, f"{name} {tomorrow:%d-%b-%Y}")
        expect(date_input).to_have_value(tomorrow.strftime("%d-%b-%Y"))

    def _pick_next_day(self) -> None:
        """Late in the day there is no pickup window left for today: take the next day instead."""
        self.log.info("No pickup window left today - using the next day")
        self._choose_tomorrow(self.pickup_date, "Pickup Date")
        expect(self.no_window).to_be_hidden(timeout=15000)

    def new_requests_count(self) -> int:
        """Number shown on the 'New (n)' tab."""
        return int(re.search(r"\((\d+)\)", self.new_tab.inner_text()).group(1))

    def open_form(self) -> None:
        self.click(self.create_pickup_request_button, "Create Pickup Request button")
        expect(self.modal).to_be_visible()
        self.page.wait_for_timeout(1500)  # pickup windows load for the selected date
        if self.no_window.is_visible():
            self._pick_next_day()

    def generate_enabled(self) -> bool:
        return self.generate_button.is_enabled()

    def attempt(self, number_of_parcels: str) -> tuple[bool, str]:
        """Negative check: try to generate a request with `number_of_parcels`.
        Returns (request created?, message shown). The form must be open (open_form)."""
        count_before = self.new_requests_count()
        self.fill(self.parcels_input, number_of_parcels, "Number of parcels")
        if not self.generate_enabled():
            self.checkpoint("Generate Pickup Request button disabled")
            return False, "Generate disabled"
        self.click(self.generate_button, "Generate pickup request button")
        popup = self.page.locator(".swal2-popup").first
        try:
            expect(popup).to_be_visible(timeout=10000)
            message = " ".join(popup.inner_text().replace("×", " ").split())
        except AssertionError:
            message = ""
        self.page.wait_for_timeout(2000)
        created = self.new_requests_count() > count_before
        self.checkpoint(f"Portal answered: {message or 'no message'}")
        return created, message

    def create_pickup_request(self, number_of_parcels: str) -> str:
        """Creates exactly ONE pickup request and returns its PR number (e.g. 'PR-003190')."""
        count_before = self.new_requests_count()
        self.log.info("New pickup requests before: %s", count_before)
        self.click(self.create_pickup_request_button, "Create Pickup Request button")
        expect(self.modal).to_be_visible()
        self.page.wait_for_timeout(1500)  # pickup windows load for the selected date
        if self.no_window.is_visible():
            self._pick_next_day()
        self.fill(self.parcels_input, number_of_parcels, "Number of parcels")
        assert not self.no_window.is_visible(), "No pickup window available (today or the next day)"
        expect(self.generate_button).to_be_enabled()
        self.checkpoint("Pickup request form filled")
        self.click(self.generate_button, "Generate pickup request button")
        expect(self.toast("Pickup Request Generated Successfully")).to_be_visible()
        expect(self.modal).to_be_hidden()
        # Guard: exactly one request must have been created
        expect(self.new_tab).to_have_text(f"New ({count_before + 1})")
        self.log.info("New pickup requests after: %s (exactly one created)", count_before + 1)
        expect(self.first_row_id).to_contain_text("PR-")
        pr_number = self.first_row_id.inner_text().strip()
        self.checkpoint(f"Pickup request {pr_number} created (exactly one)")
        return pr_number
