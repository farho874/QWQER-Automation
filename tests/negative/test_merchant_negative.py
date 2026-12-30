"""Negative tests for every place the merchant portal takes input: login, Place Order, Pickup Request.
A case passes when the portal refuses the invalid input."""
import time

import pytest
from playwright.sync_api import Page

from config import Config
from pages.merchant import MerchantHeader, MerchantLoginPage, MerchantPickupRequestPage, MerchantPlaceOrderPage
from pages.merchant.place_order_page import OrderData

PLACED = "Order Placed Successfully"


# ---------------------------------------------------------------- login

@pytest.mark.parametrize("username, password, expected", [
    pytest.param("", "", "Username is required", id="empty username and password"),
    pytest.param(Config.MERCHANT_USERNAME, "", "Password is required", id="empty password"),
    pytest.param("", "Test@12345", "Username is required", id="empty username"),
    pytest.param(Config.MERCHANT_USERNAME, "Wrong@Pass123", "Invalid Credentials", id="wrong password"),
    pytest.param("no_such_merchant_xyz", "Wrong@Pass123", "Invalid Credentials", id="unregistered username"),
])
def test_merchant_login_rejected(page: Page, username, password, expected):
    """Merchant login with missing or wrong credentials must be refused with a message."""
    login = MerchantLoginPage(page).load()
    answer = login.attempt_login(username, password)
    assert expected.lower() in answer.lower(), f"Expected '{expected}', the portal answered '{answer}'"
    assert "/auth/login" in page.url, f"Login page was left: {page.url}"


# ---------------------------------------------------------------- place order

def _valid_order() -> OrderData:
    # Own Merchant Order Id, so an order a bug lets through does not touch the positive flow's numbering
    return OrderData(customer_name="negtest", phone=Config.ORDER_PHONE_START,
                     merchant_order_id=f"NEG{int(time.time())}")


def _open_place_order(page: Page) -> MerchantPlaceOrderPage:
    page.reload()  # drops a popup or form left by the previous case
    MerchantHeader(page).wait_until_loaded()
    MerchantHeader(page).go_to_place_order()
    form = MerchantPlaceOrderPage(page)
    form.wait_until_loaded()
    return form


def test_place_order_empty_form(merchant_page: Page):
    """With nothing filled in, the order cannot be submitted."""
    form = _open_place_order(merchant_page)
    assert not form.submit_enabled(), "Submit is available on an empty form"
    assert form.calculate_button.is_disabled(), "Calculate Shipment Rate is enabled on an empty form"
    form.checkpoint("Empty form: Submit not available, Calculate Shipment Rate disabled")


@pytest.mark.parametrize("field", ["Customer Name", "Phone Number", "Item Description", "Weight", "Delivery Address"])
def test_place_order_required_field_empty(merchant_page: Page, field):
    """All other fields valid, one required field left empty: Submit must stay disabled."""
    form = _open_place_order(merchant_page)
    form.fill_form(_valid_order(), with_address=field != "Delivery Address")
    if field != "Delivery Address":
        form.fill(form.fields[field], "", field)
    assert not form.submit_enabled(), f"Submit is enabled with '{field}' empty"
    form.checkpoint(f"'{field}' empty: Submit disabled")


@pytest.mark.parametrize("field, value", [
    pytest.param("Phone Number", "abcd", id="letters in phone"),
    pytest.param("Weight", "abc", id="letters in weight"),
    pytest.param("Weight", "-5", id="negative weight"),
    pytest.param("COD Amount", "abc", id="letters in COD"),
    pytest.param("COD Amount", "-100", id="negative COD"),
])
def test_place_order_field_rejects_characters(merchant_page: Page, field, value):
    """Number fields must not accept letters or a minus sign."""
    form = _open_place_order(merchant_page)
    kept = form.type_into(field, value)
    assert not any(c.isalpha() or c == "-" for c in kept), f"'{field}' accepted '{value}' (field shows '{kept}')"
    form.checkpoint(f"'{field}' refused '{value}' (field shows '{kept}')")


def test_place_order_short_phone(merchant_page: Page):
    """A phone number shorter than 11 digits must stop the order."""
    form = _open_place_order(merchant_page)
    order = _valid_order()
    order.phone = "0312"
    form.fill_form(order)
    result = form.submit_and_read()
    form.checkpoint(f"Short phone '0312': {result or 'nothing happened'}")
    assert PLACED not in result, "Order was placed with phone number '0312'"


@pytest.mark.creates_data
@pytest.mark.parametrize("field, value", [
    pytest.param("weight", "0", id="weight 0"),
    pytest.param("cod_amount", "999999", id="COD above the allowed maximum"),
])
def test_place_order_invalid_value_submitted(merchant_page: Page, field, value):
    """Submitted to the server: the portal must refuse the order. If it does not, an order is created
    (a bug) - it has customer 'negtest' and a Merchant Order Id starting with NEG."""
    form = _open_place_order(merchant_page)
    order = _valid_order()
    setattr(order, field, value)
    form.fill_form(order)
    result = form.submit_and_read()
    form.checkpoint(f"{field} = {value}: {result or 'nothing happened'}")
    assert PLACED not in result, f"BUG: order was placed with {field} = {value}"


# ---------------------------------------------------------------- pickup request

def _open_pickup_form(page: Page) -> MerchantPickupRequestPage:
    page.reload()  # closes a form left open by the previous case
    MerchantHeader(page).wait_until_loaded()
    MerchantHeader(page).go_to_pickup_request()
    pickup = MerchantPickupRequestPage(page)
    pickup.wait_until_loaded()
    pickup.open_form()
    return pickup


def test_pickup_request_parcels_empty(merchant_page: Page):
    """Without a number of parcels the request cannot be generated."""
    pickup = _open_pickup_form(merchant_page)
    created, answer = pickup.attempt("")
    assert not created and answer == "Generate disabled", f"Request with no parcels: {answer}"


@pytest.mark.parametrize("parcels", [
    pytest.param("abc", id="letters"),
    pytest.param("0", id="zero", marks=pytest.mark.creates_data),
])
def test_pickup_request_invalid_parcels(merchant_page: Page, parcels):
    """An invalid number of parcels must not create a pickup request."""
    pickup = _open_pickup_form(merchant_page)
    created, answer = pickup.attempt(parcels)
    assert not created, f"BUG: pickup request created with {parcels!r} parcels ({answer})"
    if not answer:
        pickup.checkpoint("Request refused, but the error message is empty")
