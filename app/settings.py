import copy
import json
from pathlib import Path

# Files created while the app runs (settings, logs) - not part of the download
DATA_FOLDER = Path(__file__).parent.parent / "data"
DATA_FOLDER.mkdir(exist_ok=True)
SETTINGS_FILE = DATA_FOLDER / "settings.json"
DEFAULTS = {
    "focus_hotkey": "/",
    "voice": "af_heart",
    "always_on_top": True,
    "show_settings": False,
    "blend_voice": None,
    "blend_amount": 50,
    "speed": 100,
    "pronunciations": {},
    "monitor_volume": 100,
}


def load_settings():
    # deepcopy so changing the settings never changes DEFAULTS itself
    settings = copy.deepcopy(DEFAULTS)
    if SETTINGS_FILE.exists():
        settings.update(json.loads(SETTINGS_FILE.read_text()))
    return settings


def save_settings(settings):
    SETTINGS_FILE.write_text(json.dumps(settings, indent=4))