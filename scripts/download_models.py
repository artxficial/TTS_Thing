import os

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

from huggingface_hub import hf_hub_download, list_repo_files

REPO_ID = "hexgrad/Kokoro-82M"

for file in list_repo_files(REPO_ID):
    # The model itself, plus the English voices: "voices/a" = American, "voices/b" = British
    is_model = file in ("config.json", "kokoro-v1_0.pth")
    is_voice = file.startswith(("voices/a", "voices/b")) and file.endswith(".pt")
    if is_model or is_voice:
        print(f"Downloading {file}")
        hf_hub_download(REPO_ID, file)

print("Done.")
