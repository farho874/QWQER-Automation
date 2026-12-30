"""Central configuration. Values come from environment variables / the .env file,
so credentials are never hard-coded or committed to git."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent
APPS_DIR = PROJECT_ROOT / "apps"


def _newest_apk() -> str:
    apks = sorted(APPS_DIR.glob("*.apk"), key=lambda p: p.stat().st_mtime, reverse=True)
    return str(apks[0]) if apks else ""


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required setting '{name}'. Add it to your .env file (see .env.example).")
    return value


class Config:
    # Merchant portal
    MERCHANT_URL = os.getenv("MERCHANT_URL", "https://staging-merchant.qwqer.pk/")
    MERCHANT_USERNAME = _required("MERCHANT_USERNAME")
    MERCHANT_PASSWORD = _required("MERCHANT_PASSWORD")

    # Admin portal
    ADMIN_URL = os.getenv(
        "ADMIN_URL", "https://staging-admin.qwqer.pk/auth/login?next=/orders/pickup-requests"
    )
    ADMIN_USERNAME = _required("ADMIN_USERNAME")
    ADMIN_PASSWORD = _required("ADMIN_PASSWORD")

    # Mobile app (Android emulator)
    MOBILE_PHONE = os.getenv("MOBILE_PHONE", "")
    MOBILE_PASSWORD = os.getenv("MOBILE_PASSWORD", "")
    # Staging APK; empty = the newest .apk in the apps/ folder. Installed on the emulator by Appium
    APK_PATH = os.getenv("APK_PATH") or _newest_apk()
    APP_PACKAGE = os.getenv("APP_PACKAGE", "")      # optional: use the app already installed
    APP_ACTIVITY = os.getenv("APP_ACTIVITY", "")
    DEVICE_UDID = os.getenv("DEVICE_UDID", "")      # empty = running emulator (started if needed)
    APPIUM_SERVER_URL = os.getenv("APPIUM_SERVER_URL", "http://127.0.0.1:4723")

    # The QWQER Rider app
    APP_ID = os.getenv("APP_ID", "com.kaspar.qwqer.pakistan.partner")
    APP_SERVER = os.getenv("APP_SERVER", "Staging Server")  # option in the app's Server Switcher
    APP_API_HOST = os.getenv("APP_API_HOST", "staging-api.qwqer.pk")  # checked before the app is opened
    APP_PERMISSIONS = [
        "android.permission.POST_NOTIFICATIONS",
        "android.permission.ACCESS_FINE_LOCATION",
        "android.permission.ACCESS_COARSE_LOCATION",
        "android.permission.ACCESS_BACKGROUND_LOCATION",
        "android.permission.CAMERA",
    ]

    # Emulator
    # GPS position given to the emulator as "longitude,latitude" (QWQER warehouse, Model Town Lahore)
    EMULATOR_GPS = os.getenv("EMULATOR_GPS", "74.3260,31.4834")
    ANDROID_HOME = os.getenv("ANDROID_HOME") or r"D:\Android\Sdk"
    ANDROID_AVD_HOME = os.getenv("ANDROID_AVD_HOME") or r"D:\Android\avd"
    AVD_NAME = os.getenv("AVD_NAME", "qwqer_test")
    EMULATOR_BOOT_TIMEOUT = int(os.getenv("EMULATOR_BOOT_TIMEOUT", "300"))  # seconds
    MOBILE_TIMEOUT = int(os.getenv("MOBILE_TIMEOUT", "30"))  # seconds to wait for app elements
    MOBILE_NO_RESET = os.getenv("MOBILE_NO_RESET", "false").lower() == "true"  # false = fresh app data each run

    # Manual scanning on the phone: the test waits for a person to type the codes
    MANUAL_SCAN_ENTRIES = int(os.getenv("MANUAL_SCAN_ENTRIES", "5"))
    MANUAL_SCAN_TIMEOUT = int(os.getenv("MANUAL_SCAN_TIMEOUT", "60"))  # seconds

    # Partner the admin assigns pickup requests to: the driver who logs in to the mobile app.
    # Matched against the "Assign to" options, e.g. "tester club (3126509850)"
    PARTNER = os.getenv("PARTNER") or MOBILE_PHONE.lstrip("0")
    # The same driver's Partner/Driver ID, entered in admin Scans (Receiving / Handover)
    PARTNER_ID = os.getenv("PARTNER_ID", "102")
    SCAN_CITY = os.getenv("SCAN_CITY", "Lahore")

    # Delivery in the app: the first DELIVERED_COUNT orders are Delivered, the rest Not Delivered
    DELIVERED_COUNT = int(os.getenv("DELIVERED_COUNT", "3"))
    NOT_DELIVERED_REASON = os.getenv("NOT_DELIVERED_REASON", "Customer was not available Today")

    # New delivery merchant created by admin (Customers > Delivery Merchants > Add New Merchant).
    # The portal requires upper + lower case, a number and a special character in the password, and on
    # Submit refuses common ones ('Password is too common or easy to guess', e.g. Qwqer@1234).
    NEW_MERCHANT_PASSWORD = os.getenv("NEW_MERCHANT_PASSWORD", "Gulberg#Lhr2026")
    NEW_MERCHANT_CITY = os.getenv("NEW_MERCHANT_CITY", "Lahore")
    NEW_MERCHANT_MAP_SEARCH = os.getenv("NEW_MERCHANT_MAP_SEARCH", "gulberg lahore")
    NEW_MERCHANT_MAP_PICK = os.getenv("NEW_MERCHANT_MAP_PICK", "Gulberg, Lahore, Pakistan")

    # Orders placed by the merchant (one run places ORDER_COUNT orders with incrementing data)
    ORDER_COUNT = int(os.getenv("ORDER_COUNT", "5"))
    ORDER_ADDRESS = os.getenv("ORDER_ADDRESS", "Hafeez heights lahore gulberg")
    ORDER_ADDRESS_MATCH = os.getenv("ORDER_ADDRESS_MATCH", "Hafeez Heights")  # suggestion to pick
    ORDER_CUSTOMER_PREFIX = os.getenv("ORDER_CUSTOMER_PREFIX", "test")        # test01, test02...
    ORDER_PHONE_START = os.getenv("ORDER_PHONE_START", "03126509750")         # +1 per order
    ORDER_MERCHANT_ID_START = int(os.getenv("ORDER_MERCHANT_ID_START", "1"))  # 001, 002...
    ORDER_ITEM_DESCRIPTION = os.getenv("ORDER_ITEM_DESCRIPTION", "test")
    ORDER_DELIVERY_TYPE = os.getenv("ORDER_DELIVERY_TYPE", "Overnight")
    ORDER_WEIGHT = os.getenv("ORDER_WEIGHT", "5")
    ORDER_COD_AMOUNT = os.getenv("ORDER_COD_AMOUNT", "100")

    # Test data
    NUMBER_OF_PARCELS = os.getenv("NUMBER_OF_PARCELS", "5")

    # Delay between browser actions (milliseconds). 0 = full speed
    SLOW_MO = int(os.getenv("SLOW_MO", "1500"))

    # Timeouts (milliseconds)
    DEFAULT_TIMEOUT = int(os.getenv("DEFAULT_TIMEOUT", "30000"))
    PAGE_LOAD_TIMEOUT = int(os.getenv("PAGE_LOAD_TIMEOUT", "60000"))
