"""Negative tests for every place the admin portal takes input: login and the Scans pages
(Receiving from Merchant, Handover to Partner). A case passes when the portal refuses the input."""
import pytest
from playwright.sync_api import Page

from config import Config
from pages.admin import (
    AdminHandoverPage, AdminHeader, AdminLoginPage, AdminMerchantsPage, AdminReceivingPage, new_merchant_data,
)


# ---------------------------------------------------------------- login

@pytest.mark.parametrize("username, password, expected", [
    pytest.param("", "", "Login disabled", id="empty username and password"),
    pytest.param(Config.ADMIN_USERNAME, "", "Login disabled", id="empty password"),
    pytest.param("", "Test@12345", "Login disabled", id="empty username"),
    pytest.param(Config.ADMIN_USERNAME, "Wrong@Pass123", "Invalid Credentials", id="wrong password"),
    pytest.param("no_such_admin_xyz", "Wrong@Pass123", "Invalid Credentials", id="unregistered username"),
])
def test_admin_login_rejected(page: Page, username, password, expected):
    """Admin login with missing or wrong credentials must be refused."""
    login = AdminLoginPage(page).load()
    answer = login.attempt_login(username, password)
    assert expected.lower() in answer.lower(), f"Expected '{expected}', the portal answered '{answer}'"
    assert "/auth/login" in page.url, f"Login page was left: {page.url}"


# ---------------------------------------------------------------- scans

SCAN_PAGES = {
    "Receiving from Merchant": (AdminHeader.go_to_receiving_from_merchant, AdminReceivingPage),
    "Handover to Partner": (AdminHeader.go_to_handover_to_partner, AdminHandoverPage),
}


def _open_scan_page(page: Page, name: str):
    go_to, page_class = SCAN_PAGES[name]
    scan_page = page_class(page)
    if scan_page.heading.is_visible():
        page.reload()  # already there (previous case): start with an empty page
    else:
        go_to(AdminHeader(page))
    scan_page.wait_until_loaded()
    return scan_page


@pytest.mark.parametrize("scan_page", SCAN_PAGES)
@pytest.mark.parametrize("partner_id, expected", [
    pytest.param("999999", "No partner found", id="unknown partner id"),
    pytest.param("abc", "Invalid partner id", id="letters in partner id"),
    pytest.param("", "", id="empty partner id"),
])
def test_scan_invalid_partner(admin_page: Page, scan_page, partner_id, expected):
    """An unknown or invalid Partner ID must not select a partner."""
    page = _open_scan_page(admin_page, scan_page)
    name, message = page.try_partner(partner_id)
    assert not name, f"Partner id {partner_id!r} was accepted: partner '{name}'"
    if expected:
        assert expected.lower() in message.lower(), f"Expected '{expected}', the portal answered '{message}'"


@pytest.mark.parametrize("scan_page", SCAN_PAGES)
@pytest.mark.parametrize("cn", [
    pytest.param("LHE-000000", id="order that does not exist"),
    pytest.param("ABC123", id="wrong CN format"),
    pytest.param("", id="empty CN"),
])
def test_scan_invalid_cn(admin_page: Page, scan_page, cn):
    """An invalid CN # must not be added to the scanned list."""
    page = _open_scan_page(admin_page, scan_page)
    page.select_partner(Config.SCAN_CITY, Config.PARTNER_ID)
    added, message = page.try_cn(cn)
    assert not added, f"BUG: CN {cn!r} was added to the scanned list ({message})"
    if not message:
        page.checkpoint(f"CN {cn!r} refused, but no message is shown")


# ---------------------------------------------------------------- new delivery merchant

@pytest.mark.parametrize("password, confirm", [
    pytest.param("12345678", "12345678", id="digits only password 12345678"),
    pytest.param("qwqer@1234", "qwqer@1234", id="password without uppercase"),
    pytest.param("Qwqer@1234", "Qwqer@9999", id="confirm password different"),
])
def test_new_merchant_weak_password(admin_page: Page, password, confirm):
    """Add New Merchant with every field valid except the password: Continue must stay disabled
    (the portal needs upper and lower case, a number and a special character)."""
    merchants = AdminMerchantsPage(admin_page)
    if merchants.heading.is_visible():
        admin_page.reload()
    else:
        AdminHeader(admin_page).go_to_delivery_merchants()
    merchants.wait_until_loaded()
    merchants.open_form()
    data = new_merchant_data()
    data.password = password
    merchants.fill_register_step(data)
    merchants.fill(merchants.confirm_password, confirm, "Confirm Password", secret=True)
    admin_page.wait_for_timeout(500)
    error = merchants.password_error()
    merchants.checkpoint(f"Password refused - Continue {'enabled' if merchants.continue_button.is_enabled() else 'disabled'}"
                         f", message '{error or 'none'}'")
    assert merchants.continue_button.is_disabled(), "BUG: Continue is enabled with an invalid password"
