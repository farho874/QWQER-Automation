"""Small values remembered between runs (e.g. the last Merchant Order Id used, which the portal
does not allow twice). Stored in .state/run_state.json (git-ignored)."""
import json

from config.config import PROJECT_ROOT

STATE_FILE = PROJECT_ROOT / ".state" / "run_state.json"


def load() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def get(key: str, default=None):
    return load().get(key, default)


def set(key: str, value) -> None:  # noqa: A001 - module-level helper
    state = load()
    state[key] = value
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
