import inspect
from datetime import datetime

import pytest
from appium.webdriver import Remote as AppiumDriver
from playwright.sync_api import Page as PlaywrightPage

from config import Config
from utils.mobile_driver import AppiumServer, create_android_driver, ensure_app_configured
from utils.pdf_report import build_pdf_report
from utils.reporting import capture_screenshot, install_step_logging, recorder


# ---------------------------------------------------------------- browser setup

@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    # Delay between every browser action so the run can be followed on screen.
    # --slowmo on the command line takes priority over SLOW_MO in .env
    slow_mo = browser_type_launch_args.get("slow_mo") or Config.SLOW_MO
    # Not --disable-quic: on this network plain HTTPS to the staging sites is then reset
    # (ERR_CONNECTION_RESET); an occasional ERR_QUIC_PROTOCOL_ERROR is retried by BasePage.open
    return {**browser_type_launch_args, "slow_mo": slow_mo}


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    # Navbar menus are only rendered on wide screens (xl breakpoint), so use a desktop viewport
    return {**browser_context_args, "viewport": {"width": 1440, "height": 900}}


@pytest.fixture(autouse=True)
def _default_timeouts(request):
    # Only for tests that use the browser; mobile-only tests must not open one
    if "page" in request.fixturenames:
        page = request.getfixturevalue("page")
        page.set_default_timeout(Config.DEFAULT_TIMEOUT)
        page.set_default_navigation_timeout(Config.PAGE_LOAD_TIMEOUT)
    yield


# ---------------------------------------------------------------- mobile (Appium) setup

@pytest.fixture(scope="session")
def appium_server():
    """Uses a running Appium server, or starts one for the test session."""
    server = AppiumServer(Config.APPIUM_SERVER_URL)
    server.start()
    yield server
    server.stop()


@pytest.fixture
def mobile_driver(request):
    """Appium driver for the Android app on the emulator (started if needed)."""
    ensure_app_configured()  # skip cleanly before touching Appium if no APK is set yet
    request.getfixturevalue("appium_server")
    driver = create_android_driver()
    yield driver
    driver.quit()


# ---------------------------------------------------------------- PDF report

def pytest_configure(config):
    install_step_logging()


@pytest.hookimpl(tryfirst=True)  # before pytest's own -m filtering, which needs these markers
def pytest_collection_modifyitems(config, items):
    """Tests in tests/negative are 'negative', all others 'positive' (select with -m negative / -m positive).
    When both kinds run, the negative tests go first."""
    for item in items:
        is_negative = "negative" in item.path.parts
        item.add_marker(pytest.mark.negative if is_negative else pytest.mark.positive)
    items.sort(key=lambda item: 0 if item.get_closest_marker("negative") else 1)  # stable: keeps file order


def pytest_runtest_setup(item):
    name = item.originalname or item.name
    name = name.removeprefix("test_").replace("_", " ").capitalize()
    callspec = getattr(item, "callspec", None)
    parts = [p for p in callspec.id.split("-") if p not in ("chromium", "firefox", "webkit")] if callspec else []
    if parts:  # one scenario per data set, e.g. "Merchant login rejected [wrong password]"
        name += f" [{', '.join(parts)}]"
    if item.get_closest_marker("negative"):
        name = "NEGATIVE: " + name
    description = inspect.cleandoc(item.function.__doc__ or "")
    recorder.start_test(name, description)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    result = recorder.current
    if result is None:
        return

    # Only the test body ("call") decides the result, unless setup itself failed or skipped
    if report.when == "call" or (report.when == "setup" and not report.passed):
        result.duration += report.duration
        if report.passed:
            result.status = "PASSED"
        elif report.skipped:
            result.status = "SKIPPED"
            result.error = str(report.longrepr[-1]) if isinstance(report.longrepr, tuple) else str(report.longrepr)
        else:
            result.status = "FAILED"
            result.error = call.excinfo.exconly() if call.excinfo else report.longreprtext
            for value in item.funcargs.values():
                if isinstance(value, PlaywrightPage):
                    capture_screenshot(value, "Browser at the moment of failure")
                elif isinstance(value, AppiumDriver):
                    capture_screenshot(value, "App at the moment of failure")
                elif isinstance(getattr(value, "driver", None), AppiumDriver):  # a screen object
                    capture_screenshot(value.driver, "App at the moment of failure")


def pytest_sessionfinish(session, exitstatus):
    if not recorder.results:  # e.g. --collect-only
        return
    recorder.finished = datetime.now()
    recorder.finalize()
    browsers = session.config.getoption("browser", default=None) or ["chromium"]
    run_info = {
        "Environment": "Staging",
        "Merchant portal": Config.MERCHANT_URL,
        "Admin portal": Config.ADMIN_URL.split("?")[0],
        "Browser": ", ".join(browsers),
    }
    try:
        path = build_pdf_report(recorder, run_info)
    except Exception as error:  # a reporting problem must not hide the test result
        print(f"\nCould not create PDF report: {error}")
        return
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    if reporter:
        reporter.write_sep("-", f"PDF report: {path}")
