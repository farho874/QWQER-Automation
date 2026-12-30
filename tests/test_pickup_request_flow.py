"""End-to-end order flow across the merchant portal, admin portal and the driver app (emulator):
orders -> pickup request -> pickup in the app -> warehouse receiving -> handover -> delivery."""
import pytest
from playwright.sync_api import Page

from config import Config
from pages.admin import (
    AdminAllOrdersPage, AdminHandoverPage, AdminHeader, AdminLoginPage, AdminPickupRequestsPage,
    AdminReceivingPage,
)
from pages.merchant import (
    MerchantHeader, MerchantLoginPage, MerchantOrdersPage, MerchantPickupRequestPage,
    MerchantPlaceOrderPage, build_orders,
)
from pages.mobile import DeliveryScreen, HomeScreen, LoginScreen, PickupScreen, ScanScreen
from utils.reporting import add_data


@pytest.mark.e2e
@pytest.mark.pickup_request
@pytest.mark.mobile
def test_order_lifecycle_from_pickup_to_delivery(page: Page, mobile_driver):
    """Merchant places 5 orders and creates one pickup request; admin assigns it to the app driver.
    In the app the driver selects the staging server, logs in, punches in, opens the request with
    'Reached Warehouse', enters the 5 order ids, completes the pickup and logs out.
    Admin receives the orders at the warehouse (Scans > Receiving from Merchant > Completed) and
    hands them over to the partner (Scans > Handover to Partner > Generate POD).
    The driver logs in again, marks 3 orders Delivered and 2 Not Delivered, and logs out.
    The merchant portal shows them under Delivered / Attempted, and so does admin All Orders (today)."""
    add_data("Merchant user", Config.MERCHANT_USERNAME)
    add_data("Admin user", Config.ADMIN_USERNAME)
    add_data("App driver", f"{Config.MOBILE_PHONE} (Partner ID {Config.PARTNER_ID})")

    # ---------- Merchant: place orders ----------
    MerchantLoginPage(page).load().login(Config.MERCHANT_USERNAME, Config.MERCHANT_PASSWORD)
    header = MerchantHeader(page)
    header.wait_until_loaded()

    order_ids = []
    for order in build_orders(Config.ORDER_COUNT):
        header.go_to_place_order()
        place_order = MerchantPlaceOrderPage(page)
        place_order.wait_until_loaded()
        order_ids.append(place_order.place_order(order))
    add_data("Orders placed", ", ".join(order_ids))

    # ---------- Merchant: one pickup request ----------
    header.go_to_pickup_request()
    pickup_page = MerchantPickupRequestPage(page)
    pickup_page.wait_until_loaded()
    pr_number = pickup_page.create_pickup_request(Config.NUMBER_OF_PARCELS)
    add_data("Pickup request created", pr_number)
    header.logout()

    # ---------- Admin: assign the request to the app driver ----------
    AdminLoginPage(page).load().login(Config.ADMIN_USERNAME, Config.ADMIN_PASSWORD)
    admin_requests = AdminPickupRequestsPage(page)
    admin_requests.wait_until_loaded()
    admin_requests.verify_top_request_is(pr_number)
    merchant_name = admin_requests.get_top_merchant_name()
    pickup_slot = admin_requests.get_top_pickup_slot()
    add_data("Pickup slot", pickup_slot)
    admin_requests.open_top_request_action()
    partner = admin_requests.assign_partner(Config.PARTNER)
    add_data("Partner assigned", partner)
    admin_requests.verify_top_request_status("Driver Assigned")

    # ---------- Driver app: pick up the orders, then log out ----------
    login = LoginScreen(mobile_driver)
    login.select_server(Config.APP_SERVER)
    login.login(Config.MOBILE_PHONE, Config.MOBILE_PASSWORD)

    home = HomeScreen(mobile_driver)
    home.wait_until_loaded()
    home.ensure_punched_in()
    home.open_pickups()

    PickupScreen(mobile_driver).open_assigned_request(merchant_name, pickup_slot)

    scan = ScanScreen(mobile_driver)
    scan.wait_until_loaded()
    scan.scan_orders(order_ids)
    scan.complete_pickup()
    home.logout()

    # ---------- Admin: receive the orders at the warehouse ----------
    admin = AdminHeader(page)
    admin.ensure_logged_in()
    admin.go_to_receiving_from_merchant()
    receiving = AdminReceivingPage(page)
    receiving.wait_until_loaded()
    receiving.select_partner(Config.SCAN_CITY, Config.PARTNER_ID)
    receiving.scan_orders(order_ids)
    receiving.complete(pr_number)

    # ---------- Admin: hand the orders over to the partner ----------
    admin.go_to_handover_to_partner()
    handover = AdminHandoverPage(page)
    handover.wait_until_loaded()
    handover.select_partner(Config.SCAN_CITY, Config.PARTNER_ID)
    handover.scan_orders(order_ids)
    handover.generate_pod()

    # ---------- Driver app: deliver ----------
    delivered = order_ids[:Config.DELIVERED_COUNT]
    not_delivered = order_ids[Config.DELIVERED_COUNT:]
    add_data("Delivered in app", ", ".join(delivered))
    add_data("Not Delivered in app", f"{', '.join(not_delivered)} ({Config.NOT_DELIVERED_REASON})")

    login.wait_until_loaded()
    login.login(Config.MOBILE_PHONE, Config.MOBILE_PASSWORD)  # staging stays selected after logout
    home.wait_until_loaded()
    home.open_deliveries()
    deliveries = DeliveryScreen(mobile_driver)
    deliveries.open_assigned_tab()
    for order_id in delivered:
        deliveries.mark_delivered(order_id)
    for order_id in not_delivered:
        deliveries.mark_not_delivered(order_id, Config.NOT_DELIVERED_REASON)
    home.logout()

    # ---------- Merchant: Delivered / Attempted ----------
    MerchantLoginPage(page).load().login(Config.MERCHANT_USERNAME, Config.MERCHANT_PASSWORD)
    header.wait_until_loaded()
    header.go_to_orders()
    merchant_orders = MerchantOrdersPage(page)
    merchant_orders.wait_until_loaded()
    add_data("Merchant 'Delivered' count", merchant_orders.verify_status_tab("Delivered", delivered))
    add_data("Merchant 'Attempted' count", merchant_orders.verify_status_tab("Attempted", not_delivered))
    header.logout()

    # ---------- Admin: All Orders for today ----------
    admin.ensure_logged_in()
    admin.go_to_all_orders()
    all_orders = AdminAllOrdersPage(page)
    all_orders.wait_until_loaded()
    all_orders.set_dates_to_today()
    add_data("Admin today 'Delivered'", all_orders.verify_orders_with_status("Delivered", delivered))
    add_data("Admin today 'Attempted'", all_orders.verify_orders_with_status("Attempted", not_delivered))
    add_data("Final status", f"{len(delivered)} Delivered, {len(not_delivered)} Attempted")
