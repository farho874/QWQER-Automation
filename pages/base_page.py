from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page

from config import Config
from utils.logger import get_logger
from utils.reporting import capture_screenshot


class BasePage:
    """Common actions shared by every page object."""

    def __init__(self, page: Page):
        self.page = page
        self.log = get_logger(self.__class__.__name__)

    def open(self, url: str, attempts: int = 5) -> None:
        """Navigate to url, retrying on transient network errors (connection reset, QUIC, etc.)
        with a longer pause each time (3, 6, 9, 12 s)."""
        for attempt in range(1, attempts + 1):
            self.log.info("Opening %s (attempt %s/%s)", url, attempt, attempts)
            try:
                self.page.goto(url, timeout=Config.PAGE_LOAD_TIMEOUT)
                return
            except PlaywrightError as error:
                if "net::ERR_" not in str(error) or attempt == attempts:
                    raise
                self.log.warning("Network error, retrying: %s", str(error).splitlines()[0])
                self.page.wait_for_timeout(3000 * attempt)

    def click(self, locator: Locator, name: str) -> None:
        self.log.info("Click: %s", name)
        locator.click()

    def fill(self, locator: Locator, value: str, name: str, secret: bool = False) -> None:
        self.log.info("Fill: %s = %s", name, "******" if secret else value)
        locator.fill(value)

    def checkpoint(self, caption: str) -> None:
        """Log a verified milestone and attach a screenshot of it to the PDF report."""
        self.log.info("Verified: %s", caption)
        capture_screenshot(self.page, caption)

    def toast(self, text: str) -> Locator:
        """SweetAlert2 toast used by the merchant portal."""
        return self.page.locator(".swal2-title", has_text=text)
