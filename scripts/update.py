import io
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

REPO = "artxficial/TTS_Thing"
BRANCH = "main"
VERSION_URL = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/version.txt"
ZIP_URL = f"https://github.com/{REPO}/archive/refs/heads/{BRANCH}.zip"
APP_FOLDER = Path(__file__).parent.parent
# Files from before the folders were reorganized
OLD_FILES = ("tts.py", "update.py", "download_models.py", "README.txt", "app/speaker.py", "app/focus.py")
SKIPPED = ("venv", ".git", "data")


def parse_version(text):
    # Turns "1.10.2" into (1, 10, 2) so versions compare number by number:
    # (1, 10) is newer than (1, 9), even though "1.10" < "1.9" as text
    parts = []
    for part in text.strip().lstrip("\ufeff").split("."):
        parts.append(int(part))
    return tuple(parts)


def read_local_version():
    version_file = APP_FOLDER / "version.txt"
    if not version_file.exists():
        return (0,)
    return parse_version(version_file.read_text())


def read_online_version():
    with urllib.request.urlopen(VERSION_URL, timeout=5) as response:
        return parse_version(response.read().decode())


def download_and_replace_files():
    with urllib.request.urlopen(ZIP_URL, timeout=30) as response:
        archive = zipfile.ZipFile(io.BytesIO(response.read()))

    # GitHub puts everything inside a folder like "TTS_Thing-main/"
    top_folder = archive.namelist()[0]
    for name in archive.namelist():
        relative_path = name[len(top_folder):]
        if not relative_path or relative_path.endswith("/"):
            continue
        if relative_path.split("/")[0] in SKIPPED:
            continue

        target = APP_FOLDER / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(name) as source, open(target, "wb") as destination:
            shutil.copyfileobj(source, destination)


def install_requirements():
    requirements = str(APP_FOLDER / "requirements.txt")
    uv = shutil.which("uv") or str(Path.home() / ".local" / "bin" / "uv.exe")
    if Path(uv).exists():
        subprocess.run([uv, "pip", "install", "--python", sys.executable, "-r", requirements])
    else:
        # Older installs were made with pip instead of uv
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", requirements])


def delete_old_files():
    for name in OLD_FILES:
        old_file = APP_FOLDER / name
        if old_file.exists():
            old_file.unlink()


def main():
    delete_old_files()

    print("Checking for updates...")
    try:
        local_version = read_local_version()
        online_version = read_online_version()
    except Exception as error:
        print(f"Couldn't check for updates ({error}). Starting anyway.")
        return

    if online_version <= local_version:
        print("Up to date.")
        return

    print("Updating to the newest version...")
    old_requirements = (APP_FOLDER / "requirements.txt").read_text()
    download_and_replace_files()

    if (APP_FOLDER / "requirements.txt").read_text() != old_requirements:
        print("Installing new packages...")
        install_requirements()

    print("Update done.")


if __name__ == "__main__":
    main()