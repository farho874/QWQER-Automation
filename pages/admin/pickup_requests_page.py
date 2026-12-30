import datetime

from playwright.sync_api import Page, expect

from config import Config
from pages.base_page import BasePage


class AdminPickupRequestsPage(BasePage):
    def __init__(self, page: Page):
        super().__init__(page)
        self.first_row = page.locator("tbody.tableContent tr").first
        self.first_row_pr_number = self.first_row.locator("td").nth(1)
        # "Three lines" action icon of the top-most request
        self.first_row_action_button = page.locator("#updateStatus-0")

        # Update Status modal
        self.modal = page.locator(".modal.show")
        self.assign_to_dropdown = self.modal.locator(".select__control")
        self.assign_to_input = self.modal.locator("input.select__input")
        self.include_inactive_checkbox = self.modal.get_by_label("Include Inactive Partners")
        self.dropdown_options = page.locator(".select__menu .select__option")
        self.update_button = self.modal.get_by_role("button", name="Update")

    def wait_until_loaded(self) -> None:
        expect(self.first_row_action_button).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)
        self.checkpoint("Admin login successful - Pickup Requests page opened")
        # List up to tomorrow: late in the day the merchant's request is booked for the next day
        tomorrow = datetime.date.today() + datetime.timedelta(days=1)
        self.fill(self.page.locator("input[type='date']").nth(1), tomorrow.isoformat(), "To Date")
        self.click(self.page.get_by_role("button", name="Search", exact=True), "Search button")
        self.page.wait_for_load_state("networkidle")
        expect(self.first_row_action_button).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)

    def get_top_pr_number(self) -> str:
        return self.first_row_pr_number.inner_text().strip()

    def get_top_merchant_name(self) -> str:
        """Merchant (company) name of the top request, as the driver app shows it on the card."""
        return self.first_row.locator("td").nth(2).locator("p").first.inner_text().strip()

    def get_top_pickup_slot(self) -> str:
        """Pickup Slot of the top request, e.g. '09:00 am to 11:00 am' (the app card shows the same)."""
        return " ".join(self.first_row.locator("td").nth(4).inner_text().split())

    def verify_top_request_is(self, pr_number: str) -> None:
        top = self.get_top_pr_number()
        assert top == pr_number, f"Top request in admin is {top}, expected the one just created ({pr_number})"
        self.log.info("Verified: top request in admin is %s", pr_number)

    def open_top_request_action(self) -> None:
        self.click(self.first_row_action_button, "Action button (three lines) of top request")
        expect(self.modal).to_be_visible()

    def select_partner(self, partner: str = "") -> str:
        """Pick a partner in 'Assign to'. `partner` is part of the option text (name or phone,
        e.g. '3126509850'); empty picks the first option. Returns the full option text."""
        self.click(self.assign_to_dropdown, "'Assign to' dropdown")
        # The open menu overlaps the checkbox, so close it before ticking
        self.page.keyboard.press("Escape")
        self.click(self.include_inactive_checkbox, "'Include Inactive Partners' checkbox")
        expect(self.include_inactive_checkbox).to_be_checked()

        self.click(self.assign_to_dropdown, "'Assign to' dropdown")
        if partner:
            self.log.info("Search partner: %s", partner)
            self.assign_to_input.press_sequentially(partner)
            option = self.dropdown_options.filter(has_text=partner).first
        else:
            option = self.dropdown_options.first
        expect(option).to_be_visible()
        selected = option.inner_text().strip()
        self.click(option, f"Partner option '{selected}'")
        self.checkpoint(f"Partner '{selected}' selected in 'Assign to'")
        return selected

    def assign_partner(self, partner: str = "") -> str:
        """Assign the open pickup request to a partner and save. Returns the partner selected."""
        selected = self.select_partner(partner)
        self.click(self.update_button, "Update button")
        return selected

    def verify_top_request_status(self, status: str) -> None:
        expect(self.modal).to_be_hidden()
        expect(self.first_row).to_contain_text(status)
        self.checkpoint(f"Top request status is '{status}'")
