import time

from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from config import Config
from pages.mobile.base_screen import BaseScreen, By
from utils import ocr
from utils.emulator import adb

# Android photo picker (native, so found by id) - the proof image pushed by prepare_device is the newest photo
PICKER_THUMBNAIL = (By.ID, "com.google.android.providers.media.module:id/icon_thumbnail")


class DeliveryScreen(BaseScreen):
    """Delivery: tabs Assigned / Completed / Attempted, a Search box and one card per order with
    'Not Delivered' and 'Delivered' buttons."""

    def open_assigned_tab(self) -> None:
        self.screen_text()
        self.tap_text_now("Assigned", exact=True)
        self.wait_for_text("Total Delivery Orders")

    # ------------------------------------------------------------ finding an order

    def _card_button(self, order_id: str, button: str):
        """The `button` ('Delivered' / 'Not Delivered') of the card showing `order_id`, if on screen."""
        cards = ocr.find(self.boxes, f"Tracking No {order_id}")
        if not cards:
            return None
        card = min(cards, key=lambda b: b.y)
        below = [b for b in ocr.find(self.boxes, button, exact=True) if b.y > card.y]
        return min(below, key=lambda b: b.y) if below else None

    def _search(self, order_id: str) -> None:
        """Type the order id in Search (clearing the previous search first)."""
        total = (ocr.find(self.boxes, "Total Delivery Orders") or [self.wait_for_text("Total Delivery Orders")])[0]
        field = min((b for b in self.boxes if b.y > total.bottom), key=lambda b: b.y)  # first line below
        for attempt in range(3):
            self.tap_xy(field.x, field.y, "Search field")
            adb("shell", "input", "keycombination", "113", "29", serial=self.udid)  # Ctrl+A
            adb("shell", "input", "keyevent", "67", serial=self.udid)               # Delete
            self.tap_xy(field.x, field.y, "Search field")
            self.type_text(order_id, "Search")
            time.sleep(1.5)
            self.hide_keyboard()
            # the text is lost if the list was still reloading when it was typed: check the field
            if ocr.find(self.screen_text(), order_id[-5:]):  # in the field or on the found card
                return
            self.log.warning("Search field does not show %s - typing again", order_id)

    def _open_order(self, order_id: str, button: str) -> None:
        self.screen_text()
        target = self._card_button(order_id, button)
        if target is None:
            self._search(order_id)
            deadline = time.monotonic() + Config.MOBILE_TIMEOUT
            while (target := self._card_button(order_id, button)) is None:
                # the search left exactly one order: use it even if OCR misread a character of its id
                if any(b.text.replace(" ", "").endswith(":1") for b in ocr.find(self.boxes, "Total Delivery Orders")):
                    only = ocr.find(self.boxes, button, exact=True)
                    if len(only) == 1:
                        target = only[0]
                        break
                if time.monotonic() >= deadline:
                    self.checkpoint(f"Order {order_id} not found")
                    raise AssertionError(f"Order {order_id} is not in the app's Assigned deliveries")
                time.sleep(self.POLL)
                self.screen_text()
        self.tap_box(target, f"'{button}' ({order_id})")

    # ------------------------------------------------------------ actions

    def _add_proof(self) -> None:
        self.tap_text_now("Gallery")
        thumbnail = WebDriverWait(self.driver, Config.MOBILE_TIMEOUT).until(EC.element_to_be_clickable(PICKER_THUMBNAIL))
        self.log.info("Tap: proof image in the photo picker")
        thumbnail.click()
        self.wait_for_text("1/2")  # one proof image attached

    def _in_tab(self, order_id: str, tab: str) -> bool:
        """True if `order_id` is listed under `tab` (Completed / Attempted)."""
        self.screen_text()
        self.tap_text_now(tab, exact=True)
        time.sleep(2)
        self.wait_for_text("Total Delivery Orders")
        if not ocr.find(self.boxes, f"Tracking No {order_id}"):
            self._search(order_id)
            time.sleep(1)
            self.screen_text()
        return bool(ocr.find(self.boxes, f"Tracking No {order_id}"))

    def _with_recovery(self, action, order_id: str, done_tab: str) -> None:
        """Run `action(order_id)`. The app sometimes freezes (or goes black) after the photo picker,
        even though the order was saved: then restart it, check whether the order already moved to
        `done_tab`, and if not, do the order once more."""
        try:
            action(order_id)
            return
        except AssertionError as error:
            self.log.warning("App did not respond (%s) - restarting it", str(error).splitlines()[0])
        self.restart_app()
        if self.wait_for_any(["Cash in Hand", "Ok"], timeout=90) == "Ok":
            self.tap_text_now("Ok", exact=True)
            self.wait_for_text("Cash in Hand", timeout=60)
        self.tap_text_now("Delivery", exact=True)
        self.wait_for_text("Total Delivery Orders", timeout=60)
        if self._in_tab(order_id, done_tab):
            self.checkpoint(f"{order_id} is already in {done_tab} (saved before the app froze)")
        else:
            self.log.info("%s is not in %s yet - trying again", order_id, done_tab)
            self.open_assigned_tab()
            action(order_id)
        self.open_assigned_tab()

    def mark_delivered(self, order_id: str) -> None:
        self._with_recovery(self._mark_delivered, order_id, "Completed")

    def mark_not_delivered(self, order_id: str, reason: str = Config.NOT_DELIVERED_REASON) -> None:
        self._with_recovery(lambda oid: self._mark_not_delivered(oid, reason), order_id, "Attempted")

    def _mark_delivered(self, order_id: str) -> None:
        self._open_order(order_id, "Delivered")
        self.wait_for_text("Order Delivery")
        self._add_proof()
        self._tick_amount_collected()
        self._submit("Order Delivered", f"Delivery of {order_id}: proof added, amount collected",
                     ["delivered successfully", "Total Delivery Orders"])
        self.log.info("Verified: %s marked Delivered", order_id)

    def _checkbox_ticked(self, x: int, y: int) -> bool:
        """A ticked checkbox is filled green; an empty one is white with a dark border."""
        image = ocr.decode_png(self.driver.get_screenshot_as_png())
        half = int(self.width * 0.02)
        patch = image[y - half:y + half, x - half:x + half].astype(int)
        blue, green, red = patch[..., 0], patch[..., 1], patch[..., 2]
        return float(((green > red + 40) & (green > blue + 40)).mean()) > 0.3

    def _tick_amount_collected(self) -> None:
        """COD order: tick 'Amount <n> is Collected.' - without it the delivery is not saved.
        The line appears a moment after the photo picker closes, so it is waited for on a fresh
        screen read, and the tick is checked on the screenshot (tapped again if it did not take)."""
        deadline = time.monotonic() + 8
        while not (amount := self.find_text("Collected")):
            if time.monotonic() >= deadline:
                self.log.info("No 'Amount ... is Collected' checkbox on the form (no COD amount)")
                return
            time.sleep(0.5)
        box = min(amount, key=lambda b: b.y)
        x, y = box.left - int(self.width * 0.06), box.y
        for attempt in range(3):
            if self._checkbox_ticked(x, y):
                self.log.info("Verified: checkbox '%s' is ticked", box.text)
                return
            if attempt:
                self.log.warning("Checkbox '%s' is still empty - tapping it again", box.text)
            self.hide_keyboard()
            self.tap_xy(x, y, f"Checkbox '{box.text}'")
            time.sleep(0.8)
        if not self._checkbox_ticked(x, y):
            raise AssertionError(f"Checkbox '{box.text}' could not be ticked")
        self.log.info("Verified: checkbox '%s' is ticked", box.text)

    def _submit(self, button: str, caption: str, done: list[str]) -> None:
        """Press the form's submit button. The keyboard (still linked to the Search field) can pop up
        after the photo picker closes and cover the button, so it is closed and the screen re-read
        first; if the form is still open after the tap, that is repeated once."""
        for attempt in range(2):
            self.hide_keyboard()
            self.wait_for_text(button, exact=True)
            if attempt == 0:
                self.checkpoint(caption)
            self.tap_text_now(button, lowest=True, exact=True)
            try:
                # after saving, the list sometimes fails to reload ('Error Occurred' + Retry)
                if self.wait_for_any(done + ["Retry"], timeout=30) == "Retry":
                    self.log.info("Delivery list shows an error after saving - pressing Retry")
                    self.tap_text_now("Retry")
                    self.wait_for_text("Total Delivery Orders", timeout=30)
                return
            except AssertionError:
                if attempt or not self.find_in_last(button, exact=True) and not self.keyboard_shown():
                    raise
                self.log.warning("'%s' was not accepted - pressing it again", button)

    def _mark_not_delivered(self, order_id: str, reason: str) -> None:
        self._open_order(order_id, "Not Delivered")
        self.wait_for_text("Choose Reason")
        self.tap_text_now("Choose Reason")
        self.tap_text(reason)
        self.wait_for_text("Record Attempt")
        self._add_proof()
        self._submit("Record Attempt", f"Not Delivered {order_id}: reason '{reason}', proof added",
                     ["Total Delivery Orders"])
        self.log.info("Verified: %s marked Not Delivered (%s)", order_id, reason)
