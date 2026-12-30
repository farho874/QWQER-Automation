"""Collects results, steps, test data and screenshots during the run, for the PDF report."""
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from utils.logger import ROOT_LOGGER_NAME

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"


@dataclass
class Step:
    time: str
    text: str
    level: str = "INFO"
    title: str = ""        # test case title; empty = a note, not a test case
    module: str = ""
    status: str = "PASSED"
    remark: str = ""

    @property
    def is_case(self) -> bool:
        return bool(self.title)


# Every action the framework logs is one test case: "Fill: Username = x" -> "Enter Username: x"
_CASE_PATTERNS = [
    (re.compile(r"^Opening (\S+) \(attempt 1/\d+\)$"), lambda m: f"Launch URL {m[1]}"),
    (re.compile(r"^(?:Fill|Type): (.+?) = $"), lambda m: f"Clear {m[1]}"),
    (re.compile(r"^(?:Fill|Type): (.+?) = (.+)$"), lambda m: f"Enter {m[1]}: {m[2]}"),
    (re.compile(r"^Select: (.+?) = (.+)$"), lambda m: f"Select {m[1]}: {m[2]}"),
    (re.compile(r"^Click: (.+)$"), lambda m: f"Click {m[1]}"),
    (re.compile(r"^Tap: (.+)$"), lambda m: f"Tap {m[1]}"),
    (re.compile(r"^Long press: (.+)$"), lambda m: f"Long press {m[1]}"),
    (re.compile(r"^Search partner: (.+)$"), lambda m: f"Search partner {m[1]}"),
    (re.compile(r"^Restart app$"), lambda m: "Restart app"),
    (re.compile(r"^Verified: (.+)$"), lambda m: f"Verify: {m[1]}"),
]


def case_title(message: str) -> str:
    for pattern, title in _CASE_PATTERNS:
        match = pattern.match(message)
        if match:
            return title(match)
    return ""


def module_of(logger_name: str) -> str:
    name = logger_name.rsplit(".", 1)[-1]
    if name.startswith("Merchant"):
        return "Merchant Portal"
    if name.startswith("Admin"):
        return "Admin Portal"
    if name.endswith("Screen"):
        return "Mobile App"
    if name in ("Mobile", "Emulator"):
        return "Device Setup"
    return "General"


@dataclass
class TestResult:
    name: str
    description: str = ""
    status: str = "NOT RUN"
    duration: float = 0.0
    error: str = ""
    steps: list = field(default_factory=list)
    screenshots: list = field(default_factory=list)  # (caption, path)
    data: dict = field(default_factory=dict)

    @property
    def cases(self) -> list[Step]:
        return [s for s in self.steps if s.is_case]

    def case_counts(self) -> dict:
        statuses = [c.status for c in self.cases]
        return {
            "Total": len(statuses),
            "Passed": statuses.count("PASSED"),
            "Failed": statuses.count("FAILED"),
            "Not Executed": statuses.count("NOT EXECUTED") + statuses.count("SKIPPED"),
        }

    def finalize_cases(self, baseline: list[dict]) -> None:
        """Set each test case's result from the scenario's outcome: all passed, or passed up to the
        step that failed. Steps after a failure are listed as NOT EXECUTED, taken from the last
        passing run of this scenario (`baseline`), so the report shows what the failure blocked."""
        executed = self.cases
        first_error_line = self.error.strip().splitlines()[0] if self.error.strip() else ""
        if self.status == "FAILED":
            if executed:
                executed[-1].status = "FAILED"
                executed[-1].remark = first_error_line
            else:
                self.steps.append(Step(time.strftime("%H:%M:%S"), "Test setup", title="Test setup",
                                       module="Device Setup", status="FAILED", remark=first_error_line))
            for case in baseline[len(executed):]:
                self.steps.append(Step("-", case["title"], title=case["title"], module=case["module"],
                                       status="NOT EXECUTED"))
        elif self.status == "SKIPPED" and not executed:
            self.steps.append(Step("-", "Test skipped", title="Test skipped", module="General",
                                   status="SKIPPED", remark=first_error_line))


class RunRecorder:
    def __init__(self):
        self.started = datetime.now()
        self.finished = None
        self.results: list[TestResult] = []
        self.current: TestResult | None = None
        stamp = self.started.strftime("%Y-%m-%d_%H-%M-%S")
        self.pdf_path = REPORTS_DIR / f"QWQER_Test_Report_{stamp}.pdf"
        self.screenshot_dir = REPORTS_DIR / "screenshots" / stamp

    def start_test(self, name: str, description: str) -> None:
        self.current = TestResult(name=name, description=description)
        self.results.append(self.current)

    def counts(self) -> dict:
        """Scenario (pytest test) counts."""
        statuses = [r.status for r in self.results]
        return {
            "Total": len(statuses),
            "Passed": statuses.count("PASSED"),
            "Failed": statuses.count("FAILED"),
            "Skipped": statuses.count("SKIPPED"),
        }

    def case_counts(self) -> dict:
        """Test case (step) counts over all scenarios."""
        total = {"Total": 0, "Passed": 0, "Failed": 0, "Not Executed": 0}
        for result in self.results:
            for key, value in result.case_counts().items():
                total[key] += value
        return total

    def finalize(self) -> None:
        """Give every test case its result; remember the steps of passing scenarios, used to list
        the steps a later failure did not reach."""
        from utils import run_state
        baselines = run_state.get("test_cases", {})
        for result in self.results:
            result.finalize_cases(baselines.get(result.name, []))
            if result.status == "PASSED":
                baselines[result.name] = [{"title": c.title, "module": c.module} for c in result.cases]
        run_state.set("test_cases", baselines)


recorder = RunRecorder()


def add_data(key: str, value) -> None:
    """Record a piece of test data (e.g. created PR number) to show in the report."""
    if recorder.current:
        recorder.current.data[key] = str(value)


def capture_screenshot(page, caption: str) -> None:
    """Save a screenshot and attach it to the running test.
    `page` is a Playwright page (web) or an Appium driver (mobile)."""
    result = recorder.current
    if result is None:
        return
    recorder.screenshot_dir.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9]+", "_", result.name)[:60]
    path = recorder.screenshot_dir / f"{safe_name}_{len(result.screenshots) + 1:02d}.png"
    try:
        if hasattr(page, "get_screenshot_as_file"):  # Appium / Selenium driver
            page.get_screenshot_as_file(str(path))
        else:  # Playwright page
            page.screenshot(path=str(path))
    except Exception as error:  # page may already be closed; never let reporting break a test
        result.steps.append(Step(time.strftime("%H:%M:%S"), f"Could not take screenshot '{caption}': {error}", "WARNING"))
        return
    result.screenshots.append((caption, str(path)))


class StepLogHandler(logging.Handler):
    """Turns every framework log line (clicks, fills, checks) into a report step."""

    def emit(self, record: logging.LogRecord) -> None:
        if recorder.current is not None:
            message = record.getMessage()
            recorder.current.steps.append(
                Step(time.strftime("%H:%M:%S", time.localtime(record.created)), message, record.levelname,
                     title=case_title(message), module=module_of(record.name))
            )


def install_step_logging() -> None:
    logger = logging.getLogger(ROOT_LOGGER_NAME)
    if not any(isinstance(h, StepLogHandler) for h in logger.handlers):
        logger.addHandler(StepLogHandler(level=logging.INFO))
