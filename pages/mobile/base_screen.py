"""Base class for Android app screens (Appium). Mirrors pages/base_page.py for the web.

The QWQER Rider app is built with Flutter and does not expose its buttons and fields to Appium,
so screens are driven by what is visible: the screen is read with OCR (utils/ocr.py) and taps go
to the position of the text. Typing goes through adb to the focused field.
"""
import re
import time
from typing import Callable, Optional

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from config import Config
from utils import ocr
from utils.emulator import adb
from utils.logger import get_logger
from utils.reporting import REPORTS_DIR, capture_screenshot

By = AppiumBy


def _beep() -> None:
    """Audible alert so the tester knows the app needs input."""
    try:
        import winsound
        for _ in range(3):
            winsound.Beep(1200, 250)
    except Exception:
        pass


class BaseScreen:
    def __init__(self, driver):
        self.driver = driver
        self.log = get_logger(self.__class__.__name__)
        self.wait = WebDriverWait(driver, Config.MOBILE_TIMEOUT)
        self.udid = driver.capabilities.get("udid") or driver.capabilities.get("deviceUDID", "")
        size = driver.get_window_size()
        self.width, self.height = size["width"], size["height"]

    # ------------------------------------------------------------ reading the screen (OCR)

    POLL = 0.3  # seconds between screen reads while waiting

    def screen_text(self, top: int = 0, bottom: Optional[int] = None) -> list[ocr.TextBox]:
        """OCR the current screen (or only the band top..bottom, which is faster).
        The result is also kept in self.boxes so later lookups need no new read."""
        image = ocr.decode_png(self.driver.get_screenshot_as_png())
        self.boxes = ocr.read_text(image, top, bottom)
        return self.boxes

    def find_text(self, text: str, exact: bool = False) -> list[ocr.TextBox]:
        return ocr.find(self.screen_text(), text, exact)

    def find_in_last(self, text: str, exact: bool = False) -> list[ocr.TextBox]:
        """Look up text in the last screen read (no new OCR)."""
        return ocr.find(getattr(self, "boxes", []), text, exact)

    def is_text_visible(self, text: str) -> bool:
        return bool(self.find_text(text))

    def _report_slow_wait(self, started: float, what) -> bool:
        """After 10s of waiting, log once what the screen shows (helps to see unexpected popups)."""
        if time.monotonic() - started < 10:
            return False
        self.log.info("Still waiting for %s - screen shows: %s", what,
                       " | ".join(b.text for b in getattr(self, "boxes", []))[:400])
        return True

    def wait_for_text(self, text: str, timeout: Optional[int] = None, exact: bool = False) -> ocr.TextBox:
        """Wait until `text` is on screen; returns its top-most occurrence."""
        timeout = timeout or Config.MOBILE_TIMEOUT
        started = time.monotonic()
        deadline = started + timeout
        reported = False
        while True:
            boxes = self.find_text(text, exact)
            if boxes:
                return min(boxes, key=lambda b: b.y)
            if not reported:
                reported = self._report_slow_wait(started, repr(text))
            if time.monotonic() >= deadline:
                capture_screenshot(self.driver, f"'{text}' not found")
                raise AssertionError(f"Text '{text}' did not appear on the app screen within {timeout}s")
            time.sleep(self.POLL)

    def wait_for_any(self, texts: list[str], timeout: Optional[int] = None) -> str:
        """Wait until one of `texts` is on screen; returns the one found (screen kept in self.boxes)."""
        timeout = timeout or Config.MOBILE_TIMEOUT
        started = time.monotonic()
        deadline = started + timeout
        reported = False
        while True:
            boxes = self.screen_text()
            for text in texts:
                if ocr.find(boxes, text):
                    return text
            if not reported:
                reported = self._report_slow_wait(started, texts)
            if time.monotonic() >= deadline:
                capture_screenshot(self.driver, f"None of {texts} found")
                raise AssertionError(f"None of {texts} appeared on the app screen within {timeout}s")
            time.sleep(self.POLL)

    def wait_for_regex(self, pattern: str, timeout: Optional[int] = None) -> re.Match:
        timeout = timeout or Config.MOBILE_TIMEOUT
        deadline = time.monotonic() + timeout
        while True:
            for box in self.screen_text():
                match = re.search(pattern, box.text, re.IGNORECASE)
                if match:
                    return match
            if time.monotonic() >= deadline:
                capture_screenshot(self.driver, f"'{pattern}' not found")
                raise AssertionError(f"Nothing matching '{pattern}' appeared within {timeout}s")
            time.sleep(self.POLL)

    # ------------------------------------------------------------ actions

    def tap_xy(self, x: int, y: int, name: str) -> None:
        # adb input instead of an Appium gesture: Appium first waits for the screen to be idle,
        # which takes 10 s whenever a text field is focused (blinking cursor); adb taps at once
        self.log.info("Tap: %s", name)
        adb("shell", "input", "tap", str(int(x)), str(int(y)), serial=self.udid)
        time.sleep(0.3)

    def tap_box(self, box: ocr.TextBox, name: Optional[str] = None) -> None:
        self.tap_xy(box.x, box.y, name or f"'{box.text}'")

    def long_press_xy(self, x: int, y: int, name: str, duration_ms: int = 2000) -> None:
        self.log.info("Long press: %s", name)
        x, y = str(int(x)), str(int(y))
        adb("shell", "input", "swipe", x, y, x, y, str(duration_ms), serial=self.udid)  # swipe in place = long press
        time.sleep(0.3)

    def tap_text(self, text: str, timeout: Optional[int] = None, lowest: bool = False,
                 exact: bool = False) -> ocr.TextBox:
        """Tap the text on screen (top-most occurrence, or the lowest one with lowest=True)."""
        box = self.wait_for_text(text, timeout, exact)
        if lowest:
            box = max(self.find_in_last(text, exact) or [box], key=lambda b: b.y)
        self.tap_xy(box.x, box.y, f"'{text}'")
        return box

    def tap_text_now(self, text: str, lowest: bool = False, exact: bool = False) -> ocr.TextBox:
        """Tap text found in the last screen read (no new OCR); falls back to waiting for it."""
        boxes = self.find_in_last(text, exact)
        if not boxes:
            return self.tap_text(text, lowest=lowest, exact=exact)
        box = max(boxes, key=lambda b: b.y) if lowest else min(boxes, key=lambda b: b.y)
        self.tap_xy(box.x, box.y, f"'{text}'")
        return box

    def type_text(self, value: str, name: str, secret: bool = False) -> None:
        """Type into the focused field (adb keyboard input)."""
        self.log.info("Type: %s = %s", name, "******" if secret else value)
        adb("shell", "input", "text", value.replace(" ", "%s"), serial=self.udid)
        time.sleep(0.2)

    def keyboard_shown(self) -> bool:
        return "mInputShown=true" in adb("shell", "dumpsys input_method | grep mInputShown", serial=self.udid)

    def hide_keyboard(self) -> None:
        """Close the on-screen keyboard (Back closes only the keyboard while it is open)."""
        if self.keyboard_shown():
            adb("shell", "input", "keyevent", "4", serial=self.udid)
            time.sleep(0.5)

    def restart_app(self) -> None:
        self.log.info("Restart app")
        self.driver.terminate_app(Config.APP_ID)
        self.driver.activate_app(Config.APP_ID)

    def checkpoint(self, caption: str) -> None:
        """Log a verified milestone and attach an app screenshot to the PDF report."""
        self.log.info("Verified: %s", caption)
        capture_screenshot(self.driver, caption)

    # ------------------------------------------------------------ element helpers (native views)

    def find(self, locator):
        return self.wait.until(EC.visibility_of_element_located(locator))

    def is_visible(self, locator, timeout: int = 5) -> bool:
        try:
            WebDriverWait(self.driver, timeout).until(EC.visibility_of_element_located(locator))
            return True
        except TimeoutException:
            return False

    # ------------------------------------------------------------ manual input

    def wait_for_manual_entries(
        self,
        count_entries: Optional[Callable[[], int]] = None,
        expected: int = Config.MANUAL_SCAN_ENTRIES,
        timeout: int = Config.MANUAL_SCAN_TIMEOUT,
    ) -> None:
        """Pause the test while a person types into the app (emulator accepts the PC keyboard).
        Ends when count_entries() reaches `expected`, or after `timeout` (fails if entries are missing).
        If count_entries is None the test simply waits the full `timeout`."""
        self.log.warning("ACTION NEEDED: make %s entries in the emulator now - waiting up to %ss", expected, timeout)
        _beep()
        deadline = time.monotonic() + timeout
        if count_entries is None:
            while (remaining := deadline - time.monotonic()) > 0:
                self.log.info("Waiting for manual entry... %ss left", int(remaining))
                time.sleep(min(10, remaining))
            self.checkpoint("Manual entry time finished")
            return
        last = -1
        while True:
            count = count_entries()
            if count != last:
                self.log.info("Manual entries: %s/%s", count, expected)
                last = count
            if count >= expected:
                self.checkpoint(f"{count} manual entries done")
                return
            if time.monotonic() >= deadline:
                capture_screenshot(self.driver, "Manual entries incomplete")
                raise AssertionError(f"Only {count}/{expected} entries were made within {timeout}s")
            time.sleep(2)
