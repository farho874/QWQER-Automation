import time

from config import Config
from pages.mobile.base_screen import BaseScreen
from utils import ocr
from utils.emulator import adb


class PickupScreen(BaseScreen):
    """Pick Up list: tabs New / In Progress / Completed (New is open by default), one card per request."""

    @staticmethod
    def _find_card_button(boxes, merchant_name: str, slot: str):
        """'Reached Warehouse' of the card showing `merchant_name` (and `slot`, if given).
        A card reads top to bottom: 'Time slot : ..', 'Merchant Name :', the name, .., the button."""
        buttons = ocr.find(boxes, "Reached Warehouse")
        slots = sorted(ocr.find(boxes, "Time slot"), key=lambda b: b.y)
        for merchant in sorted(ocr.find(boxes, merchant_name), key=lambda b: b.y):
            if slot:
                above = [s for s in slots if s.y < merchant.y]
                if not above or not ocr.find([above[-1]], slot):  # the card's own slot line
                    continue
            below = [b for b in buttons if b.y > merchant.y]
            if below:
                return min(below, key=lambda b: b.y)
        return None

    def open_assigned_request(self, merchant_name: str, slot: str = "", timeout: int = 90) -> None:
        """On the New tab, press 'Reached Warehouse' on the card of `merchant_name` with time slot
        `slot` (e.g. '09:00 am to 11:00 am', as admin shows it): the request the admin has just
        assigned to this driver. Older requests of the same merchant in another slot are not touched."""
        what = f"'{merchant_name}'" + (f" ({slot})" if slot else "")
        deadline = time.monotonic() + timeout
        reopen_at = time.monotonic() + 10  # cards load a moment after the tabs
        scrolled = False
        boxes = self.screen_text()
        while True:
            button = self._find_card_button(boxes, merchant_name, slot)
            if button:
                self.checkpoint(f"Assigned pickup request of {what} in New tab")
                self.tap_box(button, f"Reached Warehouse ({merchant_name})")
                return
            if time.monotonic() >= deadline:
                self.checkpoint("Assigned request not found")
                raise AssertionError(f"No pickup request of {what} in the app's New tab within {timeout}s")
            if time.monotonic() < reopen_at:
                time.sleep(self.POLL)
                boxes = self.screen_text()
                continue
            reopen_at = time.monotonic() + 10
            if not scrolled:  # the card may be further down the list
                scrolled = True
                self.log.info("Scroll the list down")
                x = str(self.width // 2)
                adb("shell", "input", "swipe", x, str(int(self.height * 0.8)), x, str(int(self.height * 0.35)),
                    "400", serial=self.udid)
                time.sleep(1)
                boxes = self.screen_text()
                continue
            # the list may not have refreshed yet: reopen it
            scrolled = False
            self.driver.back()
            time.sleep(1)
            self.tap_text("Pick Up")
            self.wait_for_text("In Progress", timeout=Config.MOBILE_TIMEOUT)
            self.tap_text_now("New", exact=True)
            time.sleep(1)
            boxes = self.screen_text()
