import time

from pages.mobile.base_screen import BaseScreen


class HomeScreen(BaseScreen):
    def wait_until_loaded(self) -> None:
        self.wait_for_text("Cash in Hand", timeout=60)

    def ensure_punched_in(self) -> None:
        """Turn the attendance toggle on ('Status: On Duty'). If already on duty it is left alone,
        because pressing the toggle then would end the shift."""
        status = (self.find_in_last("Status") or [self.wait_for_text("Status")])[0]
        if "onduty" in status.text.lower().replace(" ", ""):
            self.checkpoint("Already punched in (Status: On Duty)")
            return
        hint = self.find_in_last("Press the toggle button")
        if hint:
            # Off Duty layout: the toggle is centred between 'Status: Off Duty' and the hint below it
            self.tap_xy(hint[0].x, (status.bottom + hint[0].top) // 2, "Attendance toggle (Punch In)")
        else:
            # On Duty layout: the toggle is at the right end of the status row
            self.tap_xy(int(self.width * 0.886), status.y + 25, "Attendance toggle (Punch In)")
        found = self.wait_for_any(["On Duty", "Yes", "Confirm"], timeout=30)
        if found != "On Duty":
            self.tap_text_now(found)
            self.wait_for_text("On Duty", timeout=30)
        self.checkpoint("Punched in (Status: On Duty)")

    def open_pickups(self) -> None:
        self.tap_text_now("Pick Up")
        self.wait_for_text("In Progress", timeout=60)  # tabs New / In Progress / Completed

    def open_deliveries(self) -> None:
        self.tap_text_now("Delivery", exact=True)
        self.wait_for_text("Total Delivery Orders", timeout=60)  # tabs Assigned / Completed / Attempted

    def go_home(self) -> None:
        """Go back to Home from any inner screen (Back on Home would close the app, so check first)."""
        for _ in range(5):
            if self.find_text("Cash in Hand"):
                return
            self.log.info("Back")
            self.driver.back()
            time.sleep(1)
        self.wait_until_loaded()

    def logout(self) -> None:
        """Menu (three lines, top left) > Logout > Yes."""
        self.go_home()
        self.tap_xy(int(self.width * 0.073), int(self.height * 0.065), "Menu (three lines)")
        self.wait_for_text("Logout")
        self.tap_text_now("Logout")
        self.wait_for_text("Yes", exact=True)
        self.checkpoint("Logout confirmation")
        self.tap_text_now("Yes", exact=True)
        self.wait_for_text("Phone Number", timeout=60)
        self.checkpoint("Logged out of the app")
