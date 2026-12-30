import re

from playwright.sync_api import Page, expect

from config import Config
from pages.base_page import BasePage


def international(phone: str) -> str:
    """03126509750 -> +923126509750 (format shown on the order cards)."""
    return "+92" + phone[1:] if phone.startswith("0") else phone


class MerchantOrdersPage(BasePage):
    """Order > Orders list. The 'Awaiting Pickup' tab is selected by default, newest order first."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.awaiting_pickup_tab = page.get_by_role("tab", name=re.compile(r"^Awaiting Pickup"))
        self.picked_up_tab = page.get_by_role("tab", name=re.compile(r"^Picked Up"))
        self.order_cards = page.locator(".order-list .order-sidebar")

    def wait_until_loaded(self) -> None:
        expect(self.awaiting_pickup_tab).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)
        expect(self.awaiting_pickup_tab).to_have_attribute("aria-selected", "true")

    @staticmethod
    def _order_id(card) -> str:
        match = re.search(r"Order:\s*#(\S+)", card.inner_text())
        assert match, f"No order id on card: {card.inner_text()[:100]}"
        return match.group(1)

    def newest_order_id(self, customer_name: str, phone: str) -> str:
        """Order id of the top card, after checking it belongs to this customer."""
        self.wait_until_loaded()
        card = self.order_cards.first
        expect(card).to_contain_text(customer_name, timeout=Config.PAGE_LOAD_TIMEOUT)
        expect(card).to_contain_text(international(phone))
        order_id = self._order_id(card)
        self.log.info("Verified: order %s is in Awaiting Pickup (%s, %s)", order_id, customer_name, phone)
        return order_id

    def verify_status_tab(self, status: str, order_ids: list[str], wait_ms: int = 3000) -> int:
        """Open the tab of `status` (e.g. 'Delivered'), read its count '(n)' and check the given
        orders are listed there. Returns the count."""
        tab = self.page.get_by_role("tab", name=re.compile(rf"^{re.escape(status)}\s*\(\d+\)"))
        self.click(tab, f"'{status}' tab")
        expect(tab).to_have_attribute("aria-selected", "true")
        expect(self.order_cards.filter(has_text=order_ids[-1])).to_have_count(1, timeout=Config.PAGE_LOAD_TIMEOUT)
        self.page.wait_for_timeout(wait_ms)  # let the result be seen
        count = int(re.search(r"\((\d+)\)", tab.inner_text()).group(1))
        listed = {self._order_id(card) for card in self.order_cards.all()}
        missing = [o for o in order_ids if o not in listed]
        assert not missing, f"Orders not in '{status}' on the merchant portal: {missing}"
        assert count >= len(order_ids), f"'{status}' shows {count}, expected at least {len(order_ids)}"
        self.checkpoint(f"Merchant '{status}' count: {count} (incl. {', '.join(order_ids)})")
        return count

    def verify_picked_up(self, order_ids: list[str]) -> None:
        """Open the 'Picked Up' tab and check every order id is listed there."""
        self.wait_until_loaded()
        self.click(self.picked_up_tab, "'Picked Up' tab")
        expect(self.picked_up_tab).to_have_attribute("aria-selected", "true")
        expect(self.order_cards.filter(has_text=order_ids[-1])).to_have_count(1, timeout=Config.PAGE_LOAD_TIMEOUT)
        listed = {self._order_id(card) for card in self.order_cards.all()}
        missing = [o for o in order_ids if o not in listed]
        assert not missing, f"Orders not in 'Picked Up' on the merchant portal: {missing}"
        self.checkpoint(f"All {len(order_ids)} orders are in 'Picked Up' on the merchant portal")
