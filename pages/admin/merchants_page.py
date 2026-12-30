"""Admin > Customers > Delivery Merchants: the merchant list and the 3-step 'Add New Merchant' form
(Register: company + login details -> pickup location on the map + permissions -> Finance -> Submit)."""
import re
import time
from dataclasses import dataclass, field

from playwright.sync_api import Page, expect

from config import Config
from pages.base_page import BasePage


@dataclass
class NewMerchantData:
    company_name: str
    company_email: str
    company_phone: str
    user_name: str
    user_phone: str
    user_email: str
    return_email: str
    password: str = Config.NEW_MERCHANT_PASSWORD
    merchant_type: str = "Merchant"
    city: str = Config.NEW_MERCHANT_CITY
    address: str = "Gulberg III, Lahore"
    sales_person: str = "Automation"
    pickup_name: str = "Gulberg Warehouse"
    map_search: str = Config.NEW_MERCHANT_MAP_SEARCH
    map_pick: str = Config.NEW_MERCHANT_MAP_PICK
    bank: str = "HBL"
    bank_account: str = field(default="")
    payment_terms_days: str = "7"


def new_merchant_data() -> NewMerchantData:
    """Unique company, email and phone numbers for every run (taken from the current time)."""
    stamp = time.strftime("%y%m%d%H%M%S")
    phone = f"03{int(time.time()) % 10**9:09d}"
    user_phone = f"03{(int(time.time()) + 1) % 10**9:09d}"
    return NewMerchantData(
        company_name=f"Auto Merchant {stamp}",
        company_email=f"auto.merchant.{stamp}@example.com",
        company_phone=phone,
        user_name=f"Auto User {stamp}",
        user_phone=user_phone,
        user_email=f"auto.user.{stamp}@example.com",
        return_email=f"auto.return.{stamp}@example.com",
        pickup_name=f"Gulberg Warehouse {stamp}",  # a name used before makes Submit fail ('unexpected error')
        bank_account=f"0011{stamp}",
    )


class AdminMerchantsPage(BasePage):
    def __init__(self, page: Page):
        super().__init__(page)
        self.heading = page.get_by_role("heading", name="Delivery Merchants")
        self.add_button = page.get_by_role("button", name="Add New Merchant")
        self.modal = page.locator(".modal.show")
        m = self.modal
        self.continue_button = m.get_by_role("button", name="Continue")
        self.submit_button = m.get_by_role("button", name="Submit")
        # step 1 - Register
        self.merchant_type = m.locator("select[name='merchant_type']")
        self.company_name = m.locator("input[name='company_name']")
        self.company_email = m.locator("input[name='company_email']")
        self.company_phone = m.locator("input[name='company_phone_number']")
        self.address = m.locator("textarea[name='address']")
        self.registration_city = m.locator("select[name='registration_city']")
        self.operational_cities = m.locator(".select__control").first
        self.city_options = page.locator(".select__option")
        self.sales_person = m.locator("input[name='sales_person']")
        self.user_name = m.locator("input[name='name']")
        self.user_phone = m.locator("input[name='phone_number']")
        self.user_email = m.locator("input[name='email']")
        self.add_email_button = m.get_by_role("button", name="Add Email")
        self.return_email = m.locator("input[name='return_emails']").first
        self.password = m.locator("input[name='password']")
        self.confirm_password = m.locator("input[name='confirm_password']")
        # step 2 - pickup location
        self.pickup_name = m.locator("input[name='pickup_name']")
        self.pickup_city = m.locator("select[name='pickup_city']")
        self.map_search = m.get_by_placeholder("Search Places ...")
        self.map_suggestions = m.locator(".suggestion-item")
        self.map_address = m.get_by_text("Google Formatted Address")
        # step 3 - Finance
        self.bank = m.get_by_placeholder("Bank", exact=True)
        self.bank_account = m.get_by_role("textbox", name="Merchant Bank Account Number")
        self.ntn_business_name = m.get_by_placeholder("NTN Registered Business Name")
        self.payment_terms = m.get_by_role("spinbutton", name="Payment Terms (Days)")
        # list filter
        # the list filter row comes before the (hidden) form in the page, hence .first
        self.filter_company = page.locator("div.col-lg-3", has_text="Company Name").locator("input.form-control").first
        self.rows = page.locator("table tbody tr")

    def wait_until_loaded(self) -> None:
        expect(self.heading).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)

    def _select(self, locator, label: str, name: str) -> None:
        self.log.info("Select: %s = %s", name, label)
        locator.select_option(label=label)

    def open_form(self) -> None:
        self.click(self.add_button, "Add New Merchant button")
        expect(self.modal).to_be_visible()

    def password_error(self) -> str:
        """Message shown under the password field ('' if none)."""
        # a plain <span> without a class, so found by its wording
        error = self.modal.get_by_text(re.compile(r"Must be at least|do(es)? not match", re.IGNORECASE))
        texts = [t for t in error.all_inner_texts() if t.strip()]
        return " ".join(" ".join(dict.fromkeys(texts)).split())

    def fill_register_step(self, data: NewMerchantData) -> None:
        """Step 1 of the form: company and login details."""
        self._select(self.merchant_type, data.merchant_type, "Type")
        self.fill(self.company_name, data.company_name, "Company Name")
        self.fill(self.company_email, data.company_email, "Company Email")
        self.fill(self.company_phone, data.company_phone, "Company Phone Number")
        self.fill(self.address, data.address, "Organization Address")
        self._select(self.registration_city, data.city, "Registration City")
        self.click(self.operational_cities, "Operational Cities dropdown")
        self.click(self.city_options.filter(has_text=data.city).first, f"Operational City '{data.city}'")
        self.page.keyboard.press("Escape")
        self.fill(self.sales_person, data.sales_person, "Sales Person")
        self.fill(self.user_name, data.user_name, "Registration User Name")
        self.fill(self.user_phone, data.user_phone, "Registration User Phone Number")
        self.fill(self.user_email, data.user_email, "Registration Email")
        if not self.return_email.count():
            self.click(self.add_email_button, "Add Email button")
        self.fill(self.return_email, data.return_email, "Return Email")
        self.fill(self.password, data.password, "Password", secret=True)
        self.fill(self.confirm_password, data.password, "Confirm Password", secret=True)

    def _continue_to(self, next_field, step: str, attempts: int = 4) -> None:
        """Press Continue until `next_field` (first field of the next step) shows.
        Continue first asks the server whether the merchant exists (api/core/merchant/exist). On this
        network that request sometimes fails (ERR_QUIC_PROTOCOL_ERROR after the connection was idle
        while the form was filled); the portal then silently stays on the step, so Continue is pressed again."""
        failed = []
        on_failed = lambda request: failed.append(f"{request.url.split('/api/')[-1]} ({request.failure})")
        self.page.on("requestfailed", on_failed)
        try:
            for attempt in range(attempts):
                self.click(self.continue_button, "Continue button")
                try:
                    expect(next_field).to_be_visible(timeout=12000)
                    return
                except AssertionError:
                    popup = self.page.locator(".swal2-popup:visible")
                    if popup.count():
                        message = " ".join(popup.first.inner_text().replace("×", " ").split())
                        self.checkpoint(f"Portal answered: {message}")
                        raise AssertionError(f"Could not continue to {step}: {message}")
                    self.log.warning("%s did not open%s - pressing Continue again", step,
                                     f" (request failed: {failed[-1]})" if failed else "")
        finally:
            self.page.remove_listener("requestfailed", on_failed)
        invalid = self.modal.evaluate(
            "m => [...m.querySelectorAll('input, select, textarea')].filter(e => !e.checkValidity())"
            ".map(e => (e.name || e.placeholder || e.tagName) + ': ' + e.validationMessage)")
        self.checkpoint(f"{step} did not open")
        raise AssertionError(f"Continue did not open {step} after {attempts} tries. Failed requests: "
                             f"{failed or 'none'}; fields the form reports as invalid: {invalid or 'none'}")

    def create_merchant(self, data: NewMerchantData) -> None:
        self.open_form()
        self.fill_register_step(data)
        expect(self.continue_button).to_be_enabled()
        self.checkpoint("Register step 1 filled (company and login details)")
        self._continue_to(self.pickup_name, "the pickup location step")

        # Step 2: initial pickup location on the map
        self.fill(self.pickup_name, data.pickup_name, "Initial Pickup Location Name")
        self._select(self.pickup_city, data.city, "Initial Pickup City")
        self.map_search.click()
        self.log.info("Fill: Map search = %s", data.map_search)
        self.map_search.press_sequentially(data.map_search, delay=60)
        suggestion = self.map_suggestions.filter(has_text=data.map_pick).first
        expect(suggestion).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)
        self.click(suggestion, f"Map suggestion '{data.map_pick}'")
        expect(self.map_address).to_contain_text("Lahore")
        self.checkpoint(f"Pickup location set on the map: {data.map_pick}")
        self._continue_to(self.bank, "the Finance step")

        # Step 3: Finance
        self.fill(self.bank, data.bank, "Bank")
        self.fill(self.bank_account, data.bank_account, "Bank Account Number")
        self.fill(self.ntn_business_name, data.company_name, "NTN Registered Business Name")
        self.fill(self.payment_terms, data.payment_terms_days, "Payment Terms (Days)")
        self.checkpoint("Finance step filled")
        self.click(self.submit_button, "Submit button")

        popup = self.page.locator(".swal2-popup").first
        expect(popup).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)
        message = " ".join(popup.inner_text().replace("×", " ").split())
        self.checkpoint(f"Portal answered: {message}")
        assert "merchant added" in message.lower() or "success" in message.lower(), \
            f"Merchant was not created: {message}"
        confirm = popup.locator(".swal2-confirm")
        if confirm.count() and confirm.is_visible():
            confirm.click()
        expect(self.modal).to_be_hidden(timeout=Config.PAGE_LOAD_TIMEOUT)

    def _row(self, company_name: str):
        return self.rows.filter(has_text=company_name).first

    def verify_in_list(self, data: NewMerchantData) -> str:
        """The new merchant is listed (company name filter + Search). Returns its login username
        (the portal makes it from the registration email)."""
        self.fill(self.filter_company, data.company_name, "Company Name filter")
        self.click(self.page.get_by_role("button", name="Search", exact=True), "Search button")
        row = self._row(data.company_name)
        expect(row).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)
        cells = [c.strip() for c in row.locator("td").all_inner_texts()]  # key, name, username, type, company...
        username = cells[2]
        self.checkpoint(f"Merchant '{data.company_name}' is in the list - customer key {cells[0]}, username {username}")
        return username

    def ensure_active(self, company_name: str) -> None:
        """The Status switch of the merchant must be on (new merchants normally start active)."""
        switch = self._row(company_name).locator("input[name='status']")
        if switch.is_checked():
            self.checkpoint(f"Status of '{company_name}' is Active")
            return
        self.click(switch, f"Status switch of '{company_name}'")
        confirm = self.page.locator(".swal2-popup:visible .swal2-confirm")
        try:
            confirm.wait_for(timeout=5000)
            self.click(confirm, f"Alert '{confirm.inner_text().strip()}'")
        except Exception:
            pass
        expect(switch).to_be_checked(timeout=Config.PAGE_LOAD_TIMEOUT)
        self.checkpoint(f"Status of '{company_name}' switched to Active")
