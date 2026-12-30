import re
import time

from pages.mobile.base_screen import BaseScreen
from utils import ocr

SCANNED = re.compile(r"Scanned\s*Orders\s*:?\s*(\d+)", re.IGNORECASE)


class ScanScreen(BaseScreen):
    """Opened by 'Reached Warehouse': tabs External Scanner / Camera Scanner, the order id field,
    'Scanned Orders: n' and a tick (complete) button at the top right."""

    # Positions as a fraction of the screen (measured on a 1080x2400 screen)
    KEYBOARD_ICON = (0.917, 0.241)   # right end of the order id field: switches to typing mode
    ORDER_ID_FIELD = (0.435, 0.241)
    COMPLETE_TICK = (0.927, 0.092)

    add_button = None      # found once, then reused for every order
    count_band = None      # (top, bottom) of the 'Scanned Orders: n' line, read on its own (fast)

    def _xy(self, fraction: tuple[float, float]) -> tuple[int, int]:
        return int(self.width * fraction[0]), int(self.height * fraction[1])

    def wait_until_loaded(self, retries: int = 5) -> None:
        """The screen sometimes opens with 'Error Occurred. Please Try Again' - Retry fixes it."""
        for _ in range(retries + 1):
            found = self.wait_for_any(["External Scanner", "Retry"], timeout=60)
            if found == "External Scanner":
                self.checkpoint("Scan screen opened (External Scanner)")
                return
            self.log.info("Scan screen shows an error - pressing Retry")
            self.tap_text_now("Retry")
            time.sleep(1)
        raise AssertionError("Scan screen kept showing 'Error Occurred' after several retries")

    def _read_count(self, boxes) -> int | None:
        for box in boxes:
            match = SCANNED.search(box.text)
            if match:
                self.count_band = (max(0, box.top - 40), box.bottom + 40)
                return int(match.group(1))
        return None

    def scanned_count(self) -> int:
        """'Scanned Orders: n' (0 when not shown yet). Reads only that line once its position is known."""
        if self.count_band:
            count = self._read_count(self.screen_text(*self.count_band))
            if count is not None:
                return count
        return self._read_count(self.screen_text()) or 0

    def _ensure_typing_mode(self) -> None:
        """External Scanner mode submits after every character (built for a barcode scanner).
        The keyboard icon switches the field to typing mode, which has an 'Add' button."""
        if not ocr.find(self.screen_text(), "Add", exact=True):
            self.tap_xy(*self._xy(self.KEYBOARD_ICON), "Keyboard icon (type order id)")
            self.wait_for_text("Add", exact=True)
        self.add_button = max(self.find_in_last("Add", exact=True), key=lambda b: b.y)
        self._read_count(self.boxes)

    def _add_order(self, order_id: str, expected: int) -> bool:
        """Type one order id and press Add; True once 'Scanned Orders' reaches `expected`."""
        self.tap_xy(*self._xy(self.ORDER_ID_FIELD), "Order ID field")
        self.type_text(order_id, "Order ID")
        self.tap_box(self.add_button, "'Add'")
        deadline = time.monotonic() + 20
        full_check_at = time.monotonic() + 6
        while (count := self.scanned_count()) < expected:
            now = time.monotonic()
            if now >= full_check_at:  # not counted yet: look for an error message
                full_check_at = now + 6
                if self.find_text("Invalid"):
                    self.checkpoint(f"Order {order_id} rejected")
                    raise AssertionError(f"The app rejected order id {order_id}")
            if now >= deadline:
                self.log.warning("'Scanned Orders' stayed at %s after adding %s", count, order_id)
                return False
            time.sleep(self.POLL)
        self.log.info("Verified: %s scanned (Scanned Orders: %s)", order_id, count)
        return True

    def _missing_from_list(self, order_ids: list[str]) -> list[str]:
        """Order ids not shown in the scanned list (keyboard hidden so the whole list is visible)."""
        self.hide_keyboard()
        boxes = self.screen_text()
        return [o for o in order_ids if not ocr.find(boxes, o)]

    def scan_orders(self, order_ids: list[str]) -> None:
        self.tap_text_now("External Scanner")
        self._ensure_typing_mode()
        start = self.scanned_count()
        to_add = self._missing_from_list(order_ids) if start else list(order_ids)  # skip already scanned
        for n, order_id in enumerate(to_add, start=1):
            self._add_order(order_id, start + n)
        # A scan request can get no answer from the server: the app then drops that order from the
        # list although it was counted for a moment. Check the list and add such orders again.
        for _ in range(2):
            missing = self._missing_from_list(order_ids)
            if not missing:
                break
            self.log.warning("Not in the scanned list, adding again: %s", ", ".join(missing))
            for order_id in missing:
                self._add_order(order_id, self.scanned_count() + 1)
        count = self.scanned_count()
        missing = self._missing_from_list(order_ids)
        expected = len(order_ids)
        if count < expected or missing:
            self.checkpoint("Orders missing from the scanned list")
            raise AssertionError(f"Scanned Orders is {count} (expected {expected}); missing: {missing}")
        self.checkpoint(f"All {len(order_ids)} orders scanned")

    def complete_pickup(self) -> None:
        self.tap_xy(*self._xy(self.COMPLETE_TICK), "Tick button (complete pickup request)")
        self.wait_for_text("Are you sure")
        self.checkpoint("Complete pickup request confirmation")
        self.tap_text_now("Yes", exact=True)
        self.wait_for_any(["Completed successfully", "In Progress"], timeout=60)
        self.checkpoint("Pickup request completed - orders picked up")
