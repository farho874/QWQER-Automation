"""Appium server management and Android driver creation (emulator)."""
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

import pytest
from appium import webdriver
from appium.options.android import UiAutomator2Options

from config import Config
from utils.emulator import SETUP_HINT, EmulatorError, adb, configure_android_env, ensure_emulator_running
from utils.logger import get_logger
from utils.reporting import REPORTS_DIR, add_data

log = get_logger("Mobile")


class AppiumServer:
    def __init__(self, url: str):
        self.url = url.rstrip("/")
        self.process = None
        self.log_file = None

    def is_running(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.url}/status", timeout=3) as response:
                return response.status == 200
        except Exception:
            return False

    def start(self) -> None:
        if self.is_running():
            log.info("Using Appium server already running at %s", self.url)
            return
        configure_android_env()  # Appium inherits ANDROID_HOME / JAVA_HOME / PATH from here
        appium = shutil.which("appium")
        if not appium:
            pytest.fail(f"Appium is not installed. {SETUP_HINT}", pytrace=False)
        port = self.url.rsplit(":", 1)[-1]
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        self.log_file = open(REPORTS_DIR / "appium.log", "w", encoding="utf-8")
        log.info("Starting Appium server on port %s (log: reports/appium.log)", port)
        self.process = subprocess.Popen([appium, "--port", port], stdout=self.log_file, stderr=subprocess.STDOUT)
        for _ in range(60):
            if self.is_running():
                return
            time.sleep(1)
        self.stop()
        pytest.fail("Appium server did not start within 60s - see reports/appium.log", pytrace=False)

    def stop(self) -> None:
        if self.process:
            log.info("Stopping Appium server")
            # appium is a .cmd wrapper on Windows: kill the whole process tree
            subprocess.run(["taskkill", "/PID", str(self.process.pid), "/T", "/F"], capture_output=True)
            self.process = None
        if self.log_file:
            self.log_file.close()
            self.log_file = None


def ensure_app_configured() -> None:
    if not (Config.APK_PATH or Config.APP_PACKAGE):
        pytest.skip("Mobile app not configured yet: put the staging APK in the apps\\ folder (or set APK_PATH in .env)")
    if Config.APK_PATH and not Path(Config.APK_PATH).exists():
        pytest.fail(f"APK not found: {Config.APK_PATH}", pytrace=False)


def prepare_device(udid: str) -> None:
    """Grant the app's permissions (so no system popups appear) and put the emulator's GPS at the
    warehouse, which the app sends with 'Reached Warehouse' and every scan.
    Also installs the APK if needed and, unless MOBILE_NO_RESET, clears the app data so every run
    starts at the login screen."""
    installed = adb("shell", "pm", "path", Config.APP_ID, serial=udid).startswith("package:")
    if not installed:
        if not Config.APK_PATH:
            pytest.fail(f"{Config.APP_ID} is not installed and no APK is configured", pytrace=False)
        log.info("Installing %s", Path(Config.APK_PATH).name)
        adb("install", "-r", str(Path(Config.APK_PATH).resolve()), serial=udid, timeout=300)
    if not Config.MOBILE_NO_RESET:
        adb("shell", "am", "force-stop", Config.APP_ID, serial=udid)
        adb("shell", "pm", "clear", Config.APP_ID, serial=udid)
        log.info("App data cleared (fresh start at login)")
    for permission in Config.APP_PERMISSIONS:
        adb("shell", "pm", "grant", Config.APP_ID, permission, serial=udid)
    push_proof_image(udid)
    if udid.startswith("emulator-"):
        longitude, latitude = Config.EMULATOR_GPS.split(",")
        adb("emu", "geo", "fix", longitude.strip(), latitude.strip(), serial=udid)
        log.info("Emulator GPS set to %s, %s", latitude.strip(), longitude.strip())


PROOF_ON_DEVICE = "/sdcard/Pictures/qwqer_delivery_proof.jpg"


def push_proof_image(udid: str) -> None:
    """Put a 'delivery proof' picture in the device gallery; the app needs one for Delivered /
    Not Delivered. It is re-added every run so it is the newest photo in the picker."""
    import cv2
    import numpy as np

    image_path = REPORTS_DIR / "delivery_proof.jpg"
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    image = np.full((800, 600, 3), 255, np.uint8)
    cv2.rectangle(image, (40, 40), (560, 760), (40, 140, 40), 8)
    cv2.putText(image, "QWQER", (150, 330), cv2.FONT_HERSHEY_SIMPLEX, 2.4, (20, 100, 20), 6)
    cv2.putText(image, "Delivery proof", (110, 430), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (60, 60, 60), 3)
    cv2.putText(image, "(automation test)", (130, 500), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (100, 100, 100), 2)
    cv2.imwrite(str(image_path), image)
    adb("shell", "rm", "-f", PROOF_ON_DEVICE, serial=udid)
    adb("push", str(image_path), PROOF_ON_DEVICE, serial=udid)
    adb("shell", "content", "call", "--method", "scan_volume", "--uri", "content://media",
        "--arg", "external_primary", serial=udid)
    log.info("Delivery proof image added to the device gallery")


def create_android_driver():
    ensure_app_configured()
    try:
        udid = ensure_emulator_running()
    except EmulatorError as error:
        pytest.fail(str(error), pytrace=False)

    options = UiAutomator2Options()
    options.platform_name = "Android"
    options.automation_name = "UiAutomator2"
    options.udid = udid
    # The app is installed/reset by prepare_device(); Appium only needs to know which app it is
    options.app_package = Config.APP_PACKAGE or Config.APP_ID
    if Config.APP_ACTIVITY:
        options.app_activity = Config.APP_ACTIVITY
    options.no_reset = Config.MOBILE_NO_RESET  # false = app data cleared, so every run starts at login
    options.auto_grant_permissions = True
    options.auto_launch = False             # grant permissions + set GPS first, then open the app
    options.adb_exec_timeout = 120_000      # first APK install on a fresh emulator can be slow
    # The session is opened at the start of the test but the app is only used after the web
    # steps (orders, pickup request, assignment), so it must survive several idle minutes
    options.new_command_timeout = 1800

    log.info("Starting app on %s", udid)
    driver = webdriver.Remote(Config.APPIUM_SERVER_URL, options=options)
    prepare_device(udid)
    driver.activate_app(Config.APP_ID)
    caps = driver.capabilities
    add_data("Device", f"{caps.get('deviceModel', 'Android emulator')} ({udid})")
    add_data("Android version", caps.get("platformVersion", ""))
    if Config.APK_PATH:
        add_data("APK", Path(Config.APK_PATH).name)
    return driver
