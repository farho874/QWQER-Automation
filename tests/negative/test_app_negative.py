"""Negative tests for the driver app login (emulator). A case passes when the app refuses the login."""
import re

import pytest

from config import Config


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())  # OCR drops spaces: compare letters and digits only


@pytest.mark.mobile
@pytest.mark.parametrize("phone, password, expected", [
    pytest.param("", "", "Please Enter Phone Number", id="empty phone and password"),
    pytest.param("", "Test@12345", "Please Enter Phone Number", id="empty phone"),
    pytest.param(Config.MOBILE_PHONE, "", "Please Enter Your Password", id="empty password"),
    pytest.param(Config.MOBILE_PHONE, "Wrong@123", "Invalid Credentials", id="wrong password"),
    pytest.param("0312", "Wrong@123", "", id="phone number too short"),
    pytest.param("03000000001", "Wrong@123", "", id="unregistered phone number"),
])
def test_app_login_rejected(app_login, phone, password, expected):
    """App login with missing or wrong details must be refused (the app stays on the login screen)."""
    app_login.restart_app()  # empty fields for every case
    answer = app_login.attempt_login(phone, password)
    assert answer != "LOGGED IN", f"BUG: the app logged in with phone {phone!r}"
    if expected:
        assert _norm(expected) in _norm(answer), f"Expected '{expected}', the app showed '{answer or 'nothing'}'"
