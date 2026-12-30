from dataclasses import dataclass

from playwright.sync_api import Page, expect

from config import Config
from pages.base_page import BasePage
from pages.merchant.orders_page import MerchantOrdersPage
from utils import run_state


@dataclass
class OrderData:
    customer_name: str
    phone: str
    merchant_order_id: str
    address: str = Config.ORDER_ADDRESS
    address_match: str = Config.ORDER_ADDRESS_MATCH
    item_description: str = Config.ORDER_ITEM_DESCRIPTION
    delivery_type: str = Config.ORDER_DELIVERY_TYPE
    weight: str = Config.ORDER_WEIGHT
    cod_amount: str = Config.ORDER_COD_AMOUNT


def next_merchant_order_id() -> int:
    """Merchant Order Ids must be unique per merchant, so numbering continues from the last run."""
    return max(Config.ORDER_MERCHANT_ID_START, run_state.get("last_merchant_order_id", 0) + 1)


def build_orders(count: int = Config.ORDER_COUNT) -> list[OrderData]:
    """test01/test02..., phone +1 each, merchant order id continuing from the last run
    (001, 002... on the first run) - same address, type, weight, COD."""
    start_phone = int(Config.ORDER_PHONE_START)
    width = len(Config.ORDER_PHONE_START)
    start_id = next_merchant_order_id()
    return [
        OrderData(
            customer_name=f"{Config.ORDER_CUSTOMER_PREFIX}{n:02d}",
            phone=str(start_phone + n - 1).zfill(width),
            merchant_order_id=f"{start_id + n - 1:03d}",
        )
        for n in range(1, count + 1)
    ]


class MerchantPlaceOrderPage(BasePage):
    def __init__(self, page: Page):
        super().__init__(page)
        self.address_input = page.get_by_placeholder("Delivery Address*")
        self.address_options = page.locator(".autocomplete-dropdown [role='option']")
        self.customer_name_input = page.locator("input[name='name']")
        self.destination_city = page.locator("select[name='destination_city']")
        self.phone_input = page.locator("input[name='phone']")
        self.merchant_order_id_input = page.locator("input[name='merchant_order_id']")
        self.item_description_input = page.locator("input[name='description']")
        self.delivery_type_select = page.locator("select[name='delivery_type']")
        self.weight_input = page.locator("input[name='weight']")
        self.cod_amount_input = page.locator("input[name='collection_amount']")
        self.submit_button = page.get_by_role("button", name="Submit", exact=True)
        # Shown instead of Submit while the form is incomplete
        self.calculate_button = page.get_by_role("button", name="Calculate Shipment Rate")
        self.result_popup = page.locator(".swal2-title").first
        # Field by the name used in tests and in the report
        self.fields = {
            "Customer Name": self.customer_name_input,
            "Phone Number": self.phone_input,
            "Merchant Order Id": self.merchant_order_id_input,
            "Item Description": self.item_description_input,
            "Weight": self.weight_input,
            "COD Amount": self.cod_amount_input,
            "Delivery Address": self.address_input,
        }

    def wait_until_loaded(self) -> None:
        expect(self.address_input).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)

    def fill_form(self, order: OrderData, with_address: bool = True) -> None:
        self.address_input.clear()
        if with_address:
            self.log.info("Fill: Delivery Address = %s", order.address)
            self.address_input.press_sequentially(order.address, delay=50)
            option = self.address_options.filter(has_text=order.address_match).first
            expect(option).to_be_visible()
            self.click(option, f"Address suggestion '{option.inner_text().strip()}'")

        self.fill(self.customer_name_input, order.customer_name, "Customer Name")
        expect(self.destination_city).to_have_value("1")  # Lahore is selected by default
        self.fill(self.phone_input, order.phone, "Phone Number")
        self.fill(self.merchant_order_id_input, order.merchant_order_id, "Merchant Order Id")
        self.fill(self.item_description_input, order.item_description, "Item Description")
        self.log.info("Select: Delivery Type = %s", order.delivery_type)
        self.delivery_type_select.select_option(label=order.delivery_type)
        self.fill(self.weight_input, order.weight, "Weight")
        self.fill(self.cod_amount_input, order.cod_amount, "COD Amount")

    # ------------------------------------------------------------ negative checks

    def submit_enabled(self) -> bool:
        """True if an enabled Submit button is shown (the form counts as complete)."""
        self.page.wait_for_timeout(500)
        return self.submit_button.count() > 0 and self.submit_button.is_visible() and self.submit_button.is_enabled()

    def type_into(self, field: str, value: str) -> str:
        """Type `value` key by key into a field and return what the field kept (inputs that only
        allow digits drop letters and '-')."""
        locator = self.fields[field]
        locator.clear()
        self.log.info("Type: %s = %s", field, value)
        locator.press_sequentially(value, delay=30)
        return locator.input_value()

    def submit_and_read(self) -> str:
        """Press Submit and return the result: the popup title, the browser's own validation
        message of the first invalid field, or '' if nothing happened."""
        self.click(self.submit_button, "Submit button")
        try:
            expect(self.result_popup).to_be_visible(timeout=8000)
            return self.result_popup.inner_text().strip()
        except AssertionError:
            pass
        for name, locator in self.fields.items():
            message = locator.evaluate("e => e.validationMessage")
            if message:
                return f"{name}: {message}"
        return ""

    def place_order(self, order: OrderData) -> str:
        """Fill and submit one order. Returns its order id (e.g. 'LHE-096568'), read from the
        Awaiting Pickup list the portal opens after a successful submit."""
        self.log.info("Placing order: %s / %s / merchant order id %s",
                      order.customer_name, order.phone, order.merchant_order_id)
        self.fill_form(order)
        self.checkpoint(f"Order form filled ({order.customer_name})")

        for _ in range(50):
            self.click(self.submit_button, "Submit button")
            toast = self.page.locator(".swal2-title").first
            expect(toast).to_be_visible(timeout=Config.PAGE_LOAD_TIMEOUT)
            message = toast.inner_text().strip()
            if "already exists" not in message:
                break
            # Merchant Order Id used before (e.g. by a manual order): take the next number
            self.page.keyboard.press("Escape")
            expect(toast).to_be_hidden()
            used = int(order.merchant_order_id)
            run_state.set("last_merchant_order_id", used)
            order.merchant_order_id = f"{used + 1:03d}"
            self.log.info("Merchant Order Id %03d already exists - using %s", used, order.merchant_order_id)
            self.fill(self.merchant_order_id_input, order.merchant_order_id, "Merchant Order Id")
        assert message == "Order Placed Successfully", f"Order not placed: {message}"
        run_state.set("last_merchant_order_id", int(order.merchant_order_id))
        self.page.wait_for_url("**/orderlist", timeout=Config.PAGE_LOAD_TIMEOUT)
        order_id = MerchantOrdersPage(self.page).newest_order_id(order.customer_name, order.phone)
        self.checkpoint(f"Order {order_id} placed ({order.customer_name}) - in Awaiting Pickup")
        return order_id
