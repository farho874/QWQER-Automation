"""Fixtures shared by the negative tests: one logged-in browser tab per portal and one app session,
reused by all cases of a test file so each case does not log in again."""
import pytest

from config import Config
from pages.admin import AdminHeader, AdminLoginPage
from pages.merchant import MerchantHeader, MerchantLoginPage
from pages.mobile import LoginScreen
from utils.mobile_driver import create_android_driver, ensure_app_configured


def _new_page(browser, browser_context_args):
    context = browser.new_context(**browser_context_args)
    page = context.new_page()
    page.set_default_timeout(Config.DEFAULT_TIMEOUT)
    page.set_default_navigation_timeout(Config.PAGE_LOAD_TIMEOUT)
    return context, page


@pytest.fixture(scope="module")
def merchant_page(browser, browser_context_args):
    """Browser tab logged in to the merchant portal."""
    context, page = _new_page(browser, browser_context_args)
    MerchantLoginPage(page).load().login(Config.MERCHANT_USERNAME, Config.MERCHANT_PASSWORD)
    MerchantHeader(page).wait_until_loaded()
    yield page
    context.close()


@pytest.fixture(scope="module")
def admin_page(browser, browser_context_args):
    """Browser tab logged in to the admin portal."""
    context, page = _new_page(browser, browser_context_args)
    # Reloading a scan page with a partner selected asks the browser's 'Leave site?' - answer Leave
    page.on("dialog", lambda dialog: dialog.accept())
    AdminLoginPage(page).load().login(Config.ADMIN_USERNAME, Config.ADMIN_PASSWORD)
    AdminHeader(page).ensure_logged_in()
    yield page
    context.close()


@pytest.fixture(scope="module")
def app_login(appium_server):
    """The app on its login screen, with the staging server selected."""
    ensure_app_configured()
    driver = create_android_driver()
    screen = LoginScreen(driver)
    screen.select_server(Config.APP_SERVER)
    yield screen
    driver.quit()
