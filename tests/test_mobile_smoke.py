"""Checks the mobile setup: emulator running, Appium running, app opens. Skipped until an APK is in apps/."""
import pytest

from config import Config
from pages.mobile import BaseScreen
from utils.reporting import add_data


@pytest.mark.mobile
def test_mobile_app_opens_on_emulator(mobile_driver):
    """Starts the Android emulator if needed, installs and opens the QWQER app and checks its
    login screen is shown."""
    screen = BaseScreen(mobile_driver)
    screen.wait_for_text("Phone Number", timeout=90)
    add_data("App package", Config.APP_ID)
    screen.checkpoint("App opened on the emulator (login screen)")
