import time

from config import Config
from pages.mobile.base_screen import BaseScreen
from utils import ocr

WELCOME = "driver ID is now active"  # text of the 'Welcome To QWQER Family' screen after login


class LoginScreen(BaseScreen):
    def wait_until_loaded(self) -> None:
        self.wait_for_text("Phone Number", timeout=60)

    def select_server(self, server: str = Config.APP_SERVER) -> None:
        """Long-press the QWQER logo on the login screen to open the Server Switcher and pick a server."""
        self.wait_until_loaded()
        logo_text = min(self.find_in_last("QWQER") or [self.wait_for_text("QWQER")], key=lambda b: b.y)
        # the icon sits just above its 'QWQER' caption
        self.long_press_xy(logo_text.x, logo_text.y - 90, "QWQER logo (open Server Switcher)")
        self.wait_for_text("Select Server Environment")
        self.checkpoint("Server Switcher opened")
        self.tap_text_now(server)
        # After switching, the app lands on an intermediate screen; a restart brings back the login
        time.sleep(1.5)
        self.restart_app()
        self.wait_until_loaded()
        self.log.info("Verified: %s selected", server)

    def login(self, phone: str, password: str) -> None:
        if not self.find_in_last("Password"):
            self.wait_until_loaded()
        # positions from one screen read are reused for both fields and the button
        self.tap_text_now("Phone Number")
        self.type_text(phone, "Phone Number")
        self.tap_text_now("Password")
        self.type_text(password, "Password", secret=True)
        self.hide_keyboard()
        self.checkpoint("App login details entered")
        self.tap_text_now("Log In", lowest=True)  # the button, not the 'Log In' title

        # After login the app may show a welcome popup and a location screen before Home
        welcome_done = False
        for _ in range(4):
            expected = ["Cash in Hand", "Enable Location"] + ([] if welcome_done else [WELCOME])
            found = self.wait_for_any(expected, timeout=60)
            if found == "Cash in Hand":
                break
            if found == WELCOME:
                self.checkpoint("Welcome To QWQER Family")
                self.tap_text_now("Ok", exact=True)
                # Tapped only once: while the screen fades out it can still be read, and a second
                # tap would land on the Home screen behind it (the Delivery Orders card)
                welcome_done = True
            elif found == "Enable Location":
                self._allow_location()
        self.log.info("Verified: Logged in to the app")

    # Messages the login screen shows for a rejected login (they stay only 1-2 seconds)
    LOGIN_ERRORS = ["Please Enter Phone Number", "Please Enter Your Password", "Invalid Credentials",
                    "Invalid Phone", "not registered", "Failed"]

    def attempt_login(self, phone: str, password: str, watch: int = 12) -> str:
        """Negative login: fill the fields (empty values are left empty), press Log In and return the
        error message seen, 'LOGGED IN' if the app let the user in, or '' if nothing was shown."""
        self.wait_until_loaded()
        self.tap_text_now("Phone Number")
        if phone:
            self.type_text(phone, "Phone Number")
        password_box = self.find_in_last("Password")
        if password_box:
            self.tap_box(password_box[0], "'Password'")
            if password:
                self.type_text(password, "Password", secret=True)
        self.hide_keyboard()
        self.tap_text_now("Log In", lowest=True)

        def answer_in(boxes) -> str:
            for message in self.LOGIN_ERRORS:
                found = ocr.find(boxes, message)
                if found:
                    return " ".join(b.text for b in found)
            if ocr.find(boxes, "Cash in Hand") or ocr.find(boxes, WELCOME):
                return "LOGGED IN"
            return ""

        # The message shows for only 1-2 s, shorter than one screen read: first take screenshots
        # quickly, then read them
        shots = []
        burst_end = time.monotonic() + 5
        while time.monotonic() < burst_end:
            shots.append(self.driver.get_screenshot_as_png())
        answer = ""
        for png in shots:
            answer = answer_in(ocr.read_text(ocr.decode_png(png)))
            if answer:
                break
        deadline = time.monotonic() + watch
        while not answer and time.monotonic() < deadline:  # e.g. a slow server answer
            answer = answer_in(self.screen_text())
        if answer == "LOGGED IN":
            self.checkpoint("App logged in")
        elif answer:
            self.checkpoint(f"App answered: {answer}")
        else:
            self.checkpoint("No message shown, still on the login screen")
        return answer

    def _allow_location(self) -> None:
        """Only shown if location permission is missing (permissions are normally granted up front)."""
        self.tap_text_now("Enable Location", lowest=True)
        for option in ("While using the app", "Allow all the time"):
            boxes = []
            for _ in range(5):
                boxes = self.find_text(option)
                if boxes:
                    break
                time.sleep(1)
            if boxes:
                self.tap_xy(boxes[0].x, boxes[0].y, option)
        if self.find_text("Location permission"):
            self.driver.back()  # leave the system settings page
