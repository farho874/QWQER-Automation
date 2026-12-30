"""Admin > Scans: Receiving from Merchant and Handover to Partner. Both pages have the same top part:
City (react-select), Partner ID + Search (fills the partner's name/phone), CN # + Search."""
import re
from pathlib import Path

from playwright.sync_api import Page, expect

from config import Config
from pages.base_page import BasePage
from utils.reporting import REPORTS_DIR, add_data


class _ScanPage(BasePage):
    HEADING = ""

    def __init__(self, page: Page):
        super().__init__(page)
        self.heading = page.get_by_role("heading", name=self.HEADING)
        self.city_dropdown = page.locator(".select__control").first
        self.city_options = page.locator(".select__option")
        self.partner_id_input = page.locator("input[placeholder^='Enter Partner']")
        self.partner_search = page.get_by_role("button", name="Search").nth(0)
        self.partner_name = page.locator("input[disabled]").first
        self.cn_input = page.get_by_placeholder("CN Number")
        self.cn_search = page.get_by_role("button", name="Search").nth(1)
        self.scanned_rows = page.locator("table").last.locator("tbody tr")
        self.popup = page.locator(".swal2-popup:visible")

    def wait_until_loaded(self) -> None:
        expect(self.heading).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)

    def select_partner(self, city: str = Config.SCAN_CITY, partner_id: str = Config.PARTNER_ID) -> str:
        self.click(self.city_dropdown, "City dropdown")
        self.click(self.city_options.filter(has_text=city).first, f"City '{city}'")
        expect(self.city_dropdown).to_contain_text(city)
        self.fill(self.partner_id_input, partner_id, "Partner ID")
        self.click(self.partner_search, "Partner Search button")
        expect(self.partner_name).not_to_have_value("", timeout=Config.PAGE_LOAD_TIMEOUT)
        name = self.partner_name.input_value()
        self.checkpoint(f"Partner {partner_id} found: {name}")
        return name

    # ------------------------------------------------------------ negative checks

    def _popup_message(self, timeout: int = 6000) -> str:
        """Text of the alert the page shows (closed afterwards), or '' if none came up."""
        try:
            self.popup.first.wait_for(timeout=timeout)
        except Exception:
            return ""
        message = " ".join(self.popup.first.inner_text().replace("×", " ").split())
        confirm = self.popup.locator(".swal2-confirm")
        if confirm.count() and confirm.first.is_visible():
            confirm.first.click()
        else:
            self.page.keyboard.press("Escape")
        try:
            self.popup.first.wait_for(state="hidden", timeout=5000)
        except Exception:
            pass
        return message

    def try_partner(self, partner_id: str, city: str = Config.SCAN_CITY) -> tuple[str, str]:
        """Search a partner id; returns (partner name filled in, alert message)."""
        if city and city not in self.city_dropdown.inner_text():
            self.click(self.city_dropdown, "City dropdown")
            self.click(self.city_options.filter(has_text=city).first, f"City '{city}'")
        self.fill(self.partner_id_input, partner_id, "Partner ID")
        self.click(self.partner_search, "Partner Search button")
        message = self._popup_message()
        name = self.partner_name.input_value()
        self.checkpoint(f"Partner '{partner_id}': name '{name}', message '{message or 'none'}'")
        return name, message

    def try_cn(self, cn: str) -> tuple[bool, str]:
        """Scan a CN #; returns (row added to the scanned list?, alert message)."""
        rows_before = self.scanned_rows.count()
        self.fill(self.cn_input, cn, "CN #")
        self.click(self.cn_search, "CN Search button")
        message = self._popup_message()
        self.page.wait_for_timeout(1000)
        added = self.scanned_rows.count() > rows_before
        self.checkpoint(f"CN '{cn}': {'added to the list' if added else 'not added'}, message '{message or 'none'}'")
        return added, message

    def scan_orders(self, order_ids: list[str]) -> None:
        """Enter each order id in CN # and search; every order must be added to the scanned table."""
        start = self.scanned_rows.count()
        for n, order_id in enumerate(order_ids, start=1):
            self.fill(self.cn_input, order_id, "CN #")
            self.click(self.cn_search, "CN Search button")
            try:
                expect(self.scanned_rows).to_have_count(start + n, timeout=15000)
            except AssertionError:
                message = self.popup.inner_text().strip() if self.popup.count() else "no message"
                self.checkpoint(f"Order {order_id} not scanned")
                raise AssertionError(f"Order {order_id} was not added to the scanned list ({message})")
            expect(self.scanned_rows.filter(has_text=order_id)).to_have_count(1)
            self.log.info("Verified: %s scanned (%s/%s)", order_id, n, len(order_ids))
        self.checkpoint(f"All {len(order_ids)} orders scanned")


class AdminReceivingPage(_ScanPage):
    """Receiving from Merchant: orders picked up by the partner arrive at the warehouse."""
    HEADING = "Receiving From Merchant"

    def __init__(self, page: Page):
        super().__init__(page)
        self.completed_button = page.get_by_role("button", name="Completed")

    def complete(self, pr_number: str) -> None:
        """'Completed' shows a Pickup Request Summary; our request must be fully scanned, then Complete."""
        self.click(self.completed_button, "Completed button")
        expect(self.popup).to_contain_text("Pickup Request Summary")
        summary = self.popup.inner_text()
        block = summary.split(pr_number, 1)[1][:120] if pr_number in summary else ""
        assert block, f"{pr_number} is not in the Pickup Request Summary:\n{summary[:500]}"
        scanned = re.search(r"(\d+)\s*/\s*(\d+)\s*Scanned", block)
        assert scanned and scanned[1] == scanned[2], f"{pr_number} is not fully scanned: {' '.join(block.split())}"
        self.checkpoint(f"Pickup Request Summary: {pr_number} {scanned[1]}/{scanned[2]} scanned")
        self.click(self.popup.get_by_role("button", name="Complete", exact=True), "Summary popup -> Complete")
        self.page.wait_for_url("**/orders", timeout=Config.PAGE_LOAD_TIMEOUT)
        self.checkpoint("Receiving completed - orders at the warehouse")


class AdminHandoverPage(_ScanPage):
    """Handover to Partner (Bulk Order Handovers): give the orders to the partner for delivery."""
    HEADING = "Bulk Order Handovers"

    def __init__(self, page: Page):
        super().__init__(page)
        self.generate_pod_button = page.get_by_role("button", name="Generate POD")

    def generate_pod(self) -> None:
        self.click(self.generate_pod_button, "Generate POD button")
        expect(self.popup).to_contain_text("Are you sure")
        self.checkpoint("Generate POD confirmation")
        confirm = self.popup.locator(".swal2-confirm")
        name = confirm.inner_text().strip()
        try:
            with self.page.expect_download(timeout=Config.PAGE_LOAD_TIMEOUT) as download_info:
                self.click(confirm, f"Alert -> '{name}'")
            download = download_info.value
            path = Path(REPORTS_DIR) / "pod" / download.suggested_filename
            path.parent.mkdir(parents=True, exist_ok=True)
            download.save_as(path)
            add_data("Proof of Delivery (POD)", f"reports/pod/{path.name}")
            self.log.info("Verified: POD downloaded (%s)", path.name)
        except Exception as error:  # the status update matters more than the file
            self.log.warning("POD file was not downloaded: %s", str(error).splitlines()[0])
        # 'Order Status updated' is shown briefly, then the page moves to the handovers list
        self.page.wait_for_url("**/orders/handovers", timeout=Config.PAGE_LOAD_TIMEOUT)
        self.checkpoint("POD generated - orders handed over to the partner")
