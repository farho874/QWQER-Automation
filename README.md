# QWQER Automation

UI automation for the QWQER merchant portal, admin portal (web) and the Android app on an emulator (staging).
Built with **Python + Pytest**, **Playwright** for web and **Appium** for mobile, using the **Page Object Model**.

## Project structure

```
config/                 settings loaded from .env (URLs, credentials, timeouts, emulator)
pages/
  base_page.py          common web actions (open, click, fill, checkpoint)
  merchant/             merchant portal page objects (login, header, place order, pickup request, orders)
  admin/                admin portal page objects (login, header menus, pickup requests, scans, all orders)
  mobile/
    base_screen.py      common app actions (OCR read, tap, type, checkpoint, wait for manual entries)
    *_screen.py         login, home, pick up, scan and delivery screens
tests/                  positive test cases (full order flow, app check)
  negative/             negative test cases (invalid input in every form)
utils/
  logger.py             framework logger (every log line becomes a report step)
  reporting.py          collects results, steps, test data and screenshots during the run
  pdf_report.py         builds the PDF report
  emulator.py           starts the Android emulator and waits for it to boot
  mobile_driver.py      starts Appium and opens the app on the emulator
conftest.py             fixtures (browser, mobile_driver) + hooks that produce the PDF report
pytest.ini              pytest options (browser, screenshots, logging, markers)
run_tests.bat           double-click runner (all tests)
run_positive.bat        only positive tests
run_negative.bat        only negative tests
setup_mobile.bat        one-time mobile setup (Node.js, Android SDK + emulator, Appium)
start_emulator.bat      opens the Android emulator
apps/                   put the staging APK here
```

## Setup (one time)

```bash
pip install -r requirements.txt
python -m playwright install chromium
copy .env.example .env      # then fill in usernames/passwords
```

## Mobile setup (one time)

Mobile tests run on an **Android emulator** on this PC.

1. Run **`setup_mobile.bat`**: from a terminal (`.\setup_mobile.bat`) or by double-clicking it in
   **File Explorer** (double-clicking inside VS Code only opens it in the editor). No admin rights needed.
   It installs Node.js (portable), the Android SDK in `D:\Android` (adb, emulator, Android 14 image,
   ~2 GB the first time), creates the emulator **`qwqer_test`**, installs Appium + UiAutomator2,
   and sets `ANDROID_HOME` / `ANDROID_AVD_HOME` / `JAVA_HOME`. Reopen VS Code afterwards.
2. Put the staging APK in the **`apps\`** folder (the newest `.apk` there is used), or set `APK_PATH` in `.env`.
3. Check everything works: `pytest -m mobile` (starts the emulator, installs and opens the app,
   screenshot in the PDF).

- The tests start the emulator automatically if it isn't running, and leave it open afterwards so the
  next run doesn't wait for a boot. To open it yourself: `start_emulator.bat`.
- Appium is also started automatically (log: `reports/appium.log`).
- Before the app is opened the test checks the emulator can reach `staging-api.qwqer.pk`. If it can't
  (the emulator's DNS sometimes stops working and the app then hangs on its splash screen), the
  emulator's network is restarted, and if that doesn't help the emulator itself is restarted.
- The emulator accepts the PC keyboard, so manual scan entries can be typed directly into it.
- A delivery proof photo is put in the emulator's gallery before each run (`reports/delivery_proof.jpg`).
- The app sometimes freezes or shows "Error Occurred" after a delivery is saved; the test then restarts
  the app, checks the order's tab (Completed / Attempted) and only repeats the order if it was not saved.

### Manual scanning

Scan codes are typed into the app (in the emulator) by a person. In a screen object, call
`self.wait_for_manual_entries(count_entries)` before tapping Scan: the test beeps, waits until
`MANUAL_SCAN_ENTRIES` (5) entries are on screen, then continues. If they are not all entered within
`MANUAL_SCAN_TIMEOUT` (60 s) the test fails instead of pressing Scan. Both values are in `.env`.

### Partner

Admin assigns pickup requests to the partner in `PARTNER` (`.env`). Empty means the mobile app driver
from `MOBILE_PHONE`, i.e. "tester club (3126509850)", so the request appears in that driver's app.

Other flow settings in `.env`: `PARTNER_ID` (102, used in Scans), `SCAN_CITY` (Lahore),
`DELIVERED_COUNT` (3 of the 5 orders are Delivered, the rest Not Delivered) and `NOT_DELIVERED_REASON`.

New merchant settings: `NEW_MERCHANT_PASSWORD` (default `Gulberg#Lhr2026`; the portal needs upper and lower
case, a number and a special character, and refuses common passwords such as `Qwqer@1234` on Submit),
`NEW_MERCHANT_CITY`, `NEW_MERCHANT_MAP_SEARCH`, `NEW_MERCHANT_MAP_PICK`.

**Note:** "Completed" on Receiving from Merchant completes **every** pickup request of that partner
listed in its summary popup, not only the one of this run.

## Run tests

**Easiest:** double-click a batch file in the project folder. Each one opens the PDF report at the end.

| Command | Runs |
|---|---|
| `run_tests.bat` | everything: negative tests first, then the positive flow |
| `run_negative.bat` | only negative tests (invalid input must be refused), ~15 min |
| `run_positive.bat` | only positive tests (full order flow + app check), ~15 min |
| `run_negative.bat -m "negative and not creates_data"` | negative tests without the cases that create junk data when the app has a bug |

From a terminal:

```bash
pytest                          # all tests; browser visible, 1.5 s between actions (SLOW_MO in .env)
pytest -m negative              # only negative tests
pytest -m positive              # only positive tests
pytest -m pickup_request        # only the pickup request flow
pytest -m mobile                # only tests that need the emulator
pytest --slowmo 3000            # even slower web steps, for this run only
```

Speed is set by `SLOW_MO` in `.env` (milliseconds, `0` = full speed).
To run without a visible browser (e.g. on CI), remove `--headed` from `pytest.ini`.
Mobile tests are skipped until `APK_PATH` (or `APP_PACKAGE`) is set.

## Report

Every run creates a PDF in `reports/` named `QWQER_Test_Report_<date>_<time>.pdf`.

**Every step is one test case** (Launch URL, Enter Username, Enter Password, Click Sign In, Verify
login, Tap 'Phone Number', ...), numbered TC-001, TC-002, ... across the run. The report contains:
- overall result, and total / passed / failed / not executed test cases with the pass rate
- **Failure Impact** (only when something failed): the test case that failed, the reason, and how many
  later test cases could not run because of it
- run information (time, duration, environment, browser)
- **Result by Module**: test cases per Merchant Portal / Admin Portal / Mobile App
- scenario summary (each pytest test is a scenario made of many test cases)
- per scenario: description, test data (orders, PR number, partner, device), the full test case table
  (TC ID, module, step, time, result), failure reason, and screenshots of key steps from the browser
  and the emulator (plus a screenshot at the moment of failure)

When a scenario fails, the steps it did not reach are listed as NOT EXECUTED. Their names come from
the last passing run of that scenario (saved in `.state/run_state.json`).

A new test case appears automatically for every `click`, `fill`, `checkpoint` (web) or `tap_*`,
`type_text`, `checkpoint` (app) call, so new page objects need nothing extra.

To add a screenshot at a new step, call `self.checkpoint("caption")` in a page or screen object.
To add a value to "Test Data / Results", call `add_data("Label", value)` in a test.

Video of failed web tests is also kept in `test-results/`.

## Test cases

| Test | Steps |
|---|---|
| `test_order_lifecycle_from_pickup_to_delivery` | **Merchant:** login → Order → Place Order ×5 (address "Hafeez heights lahore gulberg", customer test01…test05, phone 03126509750 +1, Merchant Order Id +1, "test", Overnight, 5 kg, COD 100) → order ids read from Awaiting Pickup → Pickup Request → Create (5 parcels; after the day's last slot the next day is booked) → Logout. **Admin:** action on top request → Assign to the app driver (include inactive partners) → Update → "Driver Assigned". **App (emulator):** long-press logo → Staging Server → login → Welcome Ok → punch in (only if Off Duty) → Pick Up → New → "Reached Warehouse" on the card with our merchant **and** pickup slot → External Scanner: type the 5 order ids (keyboard mode + Add, "Scanned Orders" and the list checked) → tick → Yes → Logout (menu ☰ → Logout → Yes). **Admin:** Scans → Receiving from Merchant → City Lahore, Partner ID 102 → Search → CN # ×5 → Completed → summary popup (our PR n/n scanned) → Complete. Scans → Handover to Partner → City, Partner ID → CN # ×5 → Generate POD → "Yes, update it!" (POD PDF saved in `reports/pod/`). **App:** login → Delivery → Assigned → 3 orders Delivered (proof photo from gallery + "Amount is Collected") and 2 Not Delivered (reason "Customer was not available Today" + proof → Record Attempt) → Logout. **Merchant:** Orders → "Delivered" tab (count) → "Attempted" tab (count) → Logout. **Admin:** Orders → All Orders → From/To = today → Status Delivered → Search → Status Attempted → Search. Each run creates exactly **one** pickup request. |
| `test_mobile_app_opens_on_emulator` | Setup check: starts the emulator, installs and opens the app, waits for the login screen. |
| `test_admin_creates_delivery_merchant` | **Admin:** login → Customers → Delivery Merchants → Add New Merchant. **Register:** type Merchant, company name/email/phone, address, registration + operational city Lahore, sales person, login user name/phone/email, return email, password (`NEW_MERCHANT_PASSWORD`) → Continue. **Pickup location:** name, city Lahore, map search "gulberg lahore" → "Gulberg, Lahore, Pakistan" → Continue. **Finance:** bank, account no., NTN business name, payment terms 7 days → Submit → "Merchant Added" → merchant found in the list (username read from the row) → **Status** switch must be Active (switched on if it is off) → **Merchant portal:** the new merchant logs in with its username + password → logout. Names, emails and phones are unique per run (time stamp). Run alone: `run_tests.bat -m merchant`. |

### Negative tests (`tests/negative/`)

Every place that takes input gets invalid data; a case passes when the input is refused. Each data set
is its own scenario in the report, named `NEGATIVE: ...`.

| Where | Cases |
|---|---|
| Merchant login | empty username + password, empty password, empty username (Sign In disabled + "... is required"); wrong password, unregistered user ("Invalid Credentials") |
| Place Order | empty form (no Submit); Customer Name / Phone / Item Description / Weight / Address empty (Submit disabled); letters in Phone, Weight, COD and minus in Weight, COD (not typed); phone `0312` (browser: 11 characters needed); **creates_data:** weight `0`, COD `999999` |
| Pickup Request | parcels empty (Generate disabled), parcels `abc` (no request); **creates_data:** parcels `0` |
| Admin login | empty fields (Login disabled), wrong password, unregistered user ("Invalid Credentials") |
| Receiving / Handover | Partner ID `999999` ("No partner found"), `abc` ("Invalid partner id"), empty; CN `LHE-000000`, `ABC123`, empty (not added to the list) |
| New delivery merchant | password `12345678`, password without uppercase, Confirm Password different (Continue stays disabled) |
| App login | empty phone + password, empty phone ("Please Enter Phone Number"), empty password ("Please Enter Your Password"), wrong password, phone `0312`, unregistered phone ("Invalid Credentials") |

`creates_data` cases send the invalid data to the server. If the portal accepts it (a bug), a junk
order (customer `negtest`, Merchant Order Id `NEG...`) or a 0-parcel pickup request is created.

Notes:
- Merchant Order Ids must be unique, so numbering continues from the last run (saved in `.state/run_state.json`); if an id already exists the next number is used automatically.
- The app is a Flutter app with no accessible elements, so app screens are read with OCR (`utils/ocr.py`, rapidocr) and tapped by text position.
- `run_tests.bat` runs everything (smoke + full flow). Only the full flow: `run_tests.bat -m pickup_request`.

## Adding a new test

1. Add or extend a page object in `pages/` (locators in `__init__`, actions as methods).
   For the app, add a screen class in `pages/mobile/` that extends `BaseScreen`.
2. Write the test in `tests/test_*.py` using those objects. Keep locators out of tests.
3. A test that needs both web and the app just asks for both fixtures: `def test_x(page, mobile_driver):`

## Collaborators
Hi, I'm a new collaborator in this repository
