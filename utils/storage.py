import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
DATA = Path(os.getenv("LOCALAPPDATA", Path.home() / ".local/share")) / "HolidayCountdown"
DEFAULTS = dict(
    ics_url="https://www.shuyz.com/githubfiles/china-holiday-calender/master/holidayCal.ics",
    offwork_mid_time="12:00", offwork_time="18:00", refresh_interval_minutes=60,
    topmost=False, locked=False, opacity=1.0, theme="system", start_hidden=False,
    close_to_tray=True, tray_tip=True, geometry="",
)


def write_atomic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    out = NamedTemporaryFile(dir=path.parent, delete=False)
    tmp = Path(out.name)
    try:
        with out:
            out.write(text.encode("utf-8"))
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def load_config(path):
    options = DEFAULTS.copy()
    # Import the old source or PyInstaller configuration once.
    if not path.exists() and path == DATA / "config.json":
        path = ROOT / "config.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return options
    if isinstance(raw, dict):
        for key, default in DEFAULTS.items():
            value = raw.get(key)
            if isinstance(value, type(default)):
                options[key] = value
    options["opacity"] = min(1., max(.3, options["opacity"]))
    options["refresh_interval_minutes"] = min(1440, max(1, options["refresh_interval_minutes"]))
    return options
