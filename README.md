# TTS Mic

Type text and it gets spoken into your microphone, using the Kokoro voice model. Windows only.

## Setup (one time)

1. **Install Python 3.12**
   - Go to python.org/downloads/windows and get the **Python install manager**.
   - After installing it, open PowerShell and run: `py install 3.12`

2. **Install VB-Cable** (the virtual microphone)
   - Download it from vb-audio.com/Cable
   - Unzip it, right-click `VBCABLE_Setup_x64.exe` → **Run as administrator** → **Install**
   - Restart your PC.
   - Check that **Settings → System → Sound → Output** is still your speakers/headphones, not "CABLE Input".

3. **Double-click `install.bat`** and wait until it says "All done".
   If you have an NVIDIA graphics card, it uses it automatically for faster speech (bigger download, about 3 GB).

## Using it

- Double-click `run.bat`. Wait for "Ready" - the first start takes a while. It updates itself automatically.
- In Discord or your game, set your microphone to **CABLE Output**.
- Press **/** from anywhere to jump to the text box.
- Type and press **Enter** to speak. You go back to the window you were in.
- **Esc** stops the speech.
- Pick a different voice from the dropdown: `a` = American, `b` = British, `f` = female, `m` = male (for example `bf_emma`).

## If something goes wrong

- **"Not enough memory" / "paging file is too small":** turn on "Automatically manage paging file size" in Windows' Virtual memory settings and restart.
- **Error about `caffe2_nvrtc.dll` or another .dll:** install the Microsoft Visual C++ Redistributable (X64) and update your NVIDIA driver, then restart.
- **The / key does nothing in a game:** run `run.bat` as administrator.
- **Can't see the window over a game:** set the game to borderless windowed.
- **Slow startup:** add the TTS folder and `C:\Users\<you>\.cache\huggingface` as exclusions in Windows Security.