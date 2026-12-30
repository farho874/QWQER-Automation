"""Admin creates a new delivery merchant (Customers > Delivery Merchants > Add New Merchant)."""
import pytest
from playwright.sync_api import Page

from config import Config
from pages.admin import AdminHeader, AdminLoginPage, AdminMerchantsPage, new_merchant_data
from pages.merchant import MerchantHeader, MerchantLoginPage
from utils.reporting import add_data


@pytest.mark.merchant
def test_admin_creates_delivery_merchant(page: Page):
    """Admin logs in, opens Customers > Delivery Merchants > Add New Merchant and fills every required
    field: Register (type Merchant, company, Lahore as registration and operational city, login user,
    return email, password), Pickup location (Lahore, 'gulberg lahore' searched on the map and
    'Gulberg, Lahore, Pakistan' picked), Finance (bank, account, NTN name, payment terms) -> Submit.
    The new merchant must then be in the Delivery Merchants list with Status Active (switched on if
    needed), and must be able to log in to the merchant portal with its username and password."""
    data = new_merchant_data()
    add_data("Admin user", Config.ADMIN_USERNAME)
    add_data("New merchant", data.company_name)
    add_data("Login email / phone", f"{data.user_email} / {data.user_phone}")
    add_data("Password", "set from NEW_MERCHANT_PASSWORD (.env)")
    add_data("Pickup location", data.map_pick)

    AdminLoginPage(page).load().login(Config.ADMIN_USERNAME, Config.ADMIN_PASSWORD)
    header = AdminHeader(page)
    header.ensure_logged_in()
    header.go_to_delivery_merchants()

    merchants = AdminMerchantsPage(page)
    merchants.wait_until_loaded()
    merchants.create_merchant(data)
    username = merchants.verify_in_list(data)
    add_data("New merchant username", username)
    merchants.ensure_active(data.company_name)

    # ---------- The new merchant can log in to the merchant portal ----------
    MerchantLoginPage(page).load().login(username, data.password)
    merchant_header = MerchantHeader(page)
    merchant_header.wait_until_loaded()
    merchant_header.checkpoint(f"New merchant '{username}' logged in to the merchant portal")
    merchant_header.logout()
