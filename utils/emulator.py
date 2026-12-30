"""Android emulator control: find SDK tools, start the AVD and wait until Android has booted.

Run directly to just open the emulator:   python -m utils.emulator
"""
import os
import subprocess
import sys
import time
from pathlib import Path

from config import Config
from utils.logger import get_logger

log = get_logger("Emulator")

SETUP_HINT = "Run setup_mobile.bat once (see README, 'Mobile setup')."


class EmulatorError(RuntimeError):
    pass


def configure_android_env() -> None:
    """Make sure this process (and Appium, started from it) sees the Android SDK and Java,
    even if VS Code was opened before setup_mobile.bat set the variables."""
    os.environ.setdefault("ANDROID_HOME", Config.ANDROID_HOME)
    os.environ.setdefault("ANDROID_SDK_ROOT", os.environ["ANDROID_HOME"])
    os.environ.setdefault("ANDROID_AVD_HOME", Config.ANDROID_AVD_HOME)
    if "JAVA_HOME" not in os.environ:
        jdks = sorted(Path(r"C:\Program Files\Java").glob("jdk*"), reverse=True)
        if jdks:
            os.environ["JAVA_HOME"] = str(jdks[0])
    node_dir = Path(os.getenv("LOCALAPPDATA", "")) / "Programs" / "nodejs"
    sdk = Path(os.environ["ANDROID_HOME"])
    extra = [str(sdk / "platform-tools"), str(sdk / "emulator"), str(node_dir)]
    path = os.environ.get("PATH", "").split(os.pathsep)
    os.environ["PATH"] = os.pathsep.join([p for p in extra if p not in path] + path)


def tool(name: str) -> str:
    sdk = Path(os.getenv("ANDROID_HOME", Config.ANDROID_HOME))
    candidates = {"adb": sdk / "platform-tools" / "adb.exe", "emulator": sdk / "emulator" / "emulator.exe"}
    path = candidates[name]
    if not path.exists():
        raise EmulatorError(f"{name} not found at {path}. {SETUP_HINT}")
    return str(path)


def adb(*args: str, serial: str = "", timeout: int = 60) -> str:
    command = [tool("adb")] + (["-s", serial] if serial else []) + list(args)
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                            timeout=timeout)
    return (result.stdout or "").strip()


def online_devices() -> list[str]:
    """Serials of devices/emulators adb can talk to, e.g. ['emulator-5554']."""
    lines = adb("devices").splitlines()[1:]
    return [line.split()[0] for line in lines if line.strip().endswith("\tdevice")]


def is_booted(serial: str) -> bool:
    return adb("shell", "getprop", "sys.boot_completed", serial=serial, timeout=15) == "1"


def wait_for_boot(timeout: int) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for serial in online_devices():
            if is_booted(serial):
                return serial
        time.sleep(3)
    raise EmulatorError(f"Emulator did not finish booting within {timeout}s")


def can_reach_api(serial: str) -> bool:
    """True if the device can resolve and reach the staging API (the app hangs on its splash
    screen without it)."""
    try:
        # a hanging DNS lookup would block ping itself, hence the device-side timeout as well
        out = adb("shell", "timeout", "8", "ping", "-c", "1", "-W", "3", Config.APP_API_HOST,
                  serial=serial, timeout=15)
    except subprocess.TimeoutExpired:
        return False
    return "1 received" in out


def ensure_internet(serial: str) -> bool:
    """Check the emulator's internet; turn its network off and on if names don't resolve."""
    if can_reach_api(serial):
        return True
    log.warning("Emulator cannot reach %s - restarting its network", Config.APP_API_HOST)
    for command in (["svc", "wifi", "disable"], ["svc", "data", "disable"]):
        adb("shell", *command, serial=serial)
    time.sleep(2)
    for command in (["svc", "wifi", "enable"], ["svc", "data", "enable"]):
        adb("shell", *command, serial=serial)
    for _ in range(10):
        time.sleep(2)
        if can_reach_api(serial):
            log.info("Emulator internet is back")
            return True
    return False


def ensure_emulator_running() -> str:
    """Return the serial of a booted emulator/device with working internet, starting the AVD if
    none is running. The emulator is left open after the tests so the next run doesn't wait for a boot."""
    configure_android_env()
    if Config.DEVICE_UDID:
        return Config.DEVICE_UDID
    for serial in online_devices():
        if is_booted(serial):
            log.info("Using running emulator %s", serial)
            if ensure_internet(serial):
                return serial
            if not serial.startswith("emulator-"):
                raise EmulatorError(f"Device {serial} has no internet ({Config.APP_API_HOST} unreachable)")
            log.warning("Still no internet - restarting the emulator")
            adb("emu", "kill", serial=serial)
            time.sleep(5)
            break

    emulator = tool("emulator")
    avds = subprocess.run([emulator, "-list-avds"], capture_output=True, text=True, timeout=60).stdout.split()
    if Config.AVD_NAME not in avds:
        raise EmulatorError(f"Emulator '{Config.AVD_NAME}' does not exist (found: {avds or 'none'}). {SETUP_HINT}")

    log.info("Starting emulator '%s' (first boot can take a few minutes)", Config.AVD_NAME)
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    subprocess.Popen(
        # Public DNS servers: the emulator's default DNS relay sometimes stops resolving names
        [emulator, "-avd", Config.AVD_NAME, "-no-boot-anim", "-dns-server", "8.8.8.8,1.1.1.1"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
        creationflags=flags, close_fds=True,
    )
    serial = wait_for_boot(Config.EMULATOR_BOOT_TIMEOUT)
    if not ensure_internet(serial):
        raise EmulatorError(f"Emulator has no internet: {Config.APP_API_HOST} is unreachable. "
                            "Check the PC's internet connection.")
    log.info("Emulator ready: %s", serial)
    return serial


if __name__ == "__main__":
    import logging

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    try:
        print(f"Emulator ready: {ensure_emulator_running()}")
    except EmulatorError as error:
        print(f"ERROR: {error}")
        sys.exit(1)
