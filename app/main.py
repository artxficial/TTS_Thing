import os
import sys
import warnings
from pathlib import Path

# pythonw has no terminal, so print() and error output have nowhere to go
# (and some libraries crash because of it), so send them to a log file instead
if sys.stdout is None or sys.stderr is None:
    log_file = open(Path(__file__).parent.parent / "log.txt", "w", buffering=1)
    sys.stdout = log_file
    sys.stderr = log_file

# These must be set before Kokoro and Hugging Face are imported
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["HF_HUB_OFFLINE"] = "1"
warnings.filterwarnings("ignore")

import queue
import threading
import time
import tkinter as tk
import traceback
from tkinter import messagebox, ttk

import keyboard

from focus import get_active_window, switch_to
from progress import LOADING_STEPS, events, show_progress

CABLE_NAME = "CABLE Input"
FOCUS_HOTKEY = "/"


def load():
    try:
        show_progress(0, "Loading PyTorch (slowest step)...")
        # Imported here instead of at the top, so the loading screen can appear
        # first instead of after these slow imports finish
        import sounddevice as sd
        from speaker import Speaker, find_downloaded_voices, find_output_device

        show_progress(1, "Loading voice model...")
        cable = find_output_device(CABLE_NAME)
        speakers = sd.default.device[1]
        speaker = Speaker([cable, speakers])

        show_progress(4, "Warming up...")
        speaker.warm_up()
        events.put(("ready", speaker, find_downloaded_voices()))
    except Exception:
        events.put(("error", traceback.format_exc()))


def build_app(root, speaker, voices):
    texts = queue.Queue()

    def speak_worker():
        while True:
            speaker.speak(texts.get())

    threading.Thread(target=speak_worker, daemon=True).start()

    voice_choice = tk.StringVar(value=speaker.voice)

    def on_voice_change(*args):
        speaker.voice = voice_choice.get()

    voice_choice.trace_add("write", on_voice_change)
    voice_menu = tk.OptionMenu(root, voice_choice, *voices)
    voice_menu.pack(padx=10, pady=(10, 0), anchor="w")

    entry = tk.Entry(root, width=50, font=("Segoe UI", 12))
    entry.pack(padx=10, pady=10)
    entry.focus()

    previous_window = None

    def on_enter(event):
        nonlocal previous_window
        text = entry.get().strip()
        if text:
            texts.put(text)
        entry.delete(0, tk.END)

        if previous_window:
            switch_to(previous_window)
            previous_window = None

    def on_escape(event):
        while not texts.empty():
            texts.get_nowait()
        speaker.stop()

    def on_focus_hotkey(event):
        nonlocal previous_window
        our_window = int(root.wm_frame(), 16)
        current_window = get_active_window()
        if current_window == our_window:
            return

        previous_window = current_window
        root.deiconify()
        switch_to(our_window)
        entry.focus_set()
        # The slash also reaches this box, so wait a moment and remove it
        root.after(50, lambda: entry.delete(0, tk.END))

    def on_close():
        keyboard.unhook_all()
        speaker.close()
        root.destroy()

    # keyboard runs its callback on its own thread, and tkinter must only be
    # touched from the main thread, so it sends an event instead
    keyboard.add_hotkey(FOCUS_HOTKEY, lambda: root.event_generate("<<FocusBox>>", when="tail"))
    root.bind("<<FocusBox>>", on_focus_hotkey)

    entry.bind("<Return>", on_enter)
    entry.bind("<Escape>", on_escape)
    root.protocol("WM_DELETE_WINDOW", on_close)


def main():
    root = tk.Tk()
    root.title("TTS Mic")
    root.attributes("-topmost", True)

    loading_label = tk.Label(root, text="Starting...", font=("Segoe UI", 11))
    loading_label.pack(padx=20, pady=(20, 5))
    loading_bar = ttk.Progressbar(root, length=350, maximum=LOADING_STEPS)
    loading_bar.pack(padx=20, pady=5)
    elapsed_label = tk.Label(root, text="0.0s", font=("Segoe UI", 9), fg="gray")
    elapsed_label.pack(padx=20, pady=(0, 15))
    start_time = time.time()

    def check_events():
        elapsed_label["text"] = f"{time.time() - start_time:.1f}s"

        while not events.empty():
            event = events.get_nowait()
            kind = event[0]

            if kind == "progress":
                _, step, label = event
                loading_bar["value"] = step
                loading_label["text"] = label

            elif kind == "ready":
                _, speaker, voices = event
                print(f"Loaded in {time.time() - start_time:.1f}s")
                loading_label.destroy()
                loading_bar.destroy()
                elapsed_label.destroy()
                root.title(f"TTS Mic ({speaker.device_name.upper()})")
                build_app(root, speaker, voices)
                return

            elif kind == "error":
                _, error_text = event
                messagebox.showerror("TTS Mic failed to start", error_text)
                root.destroy()
                return

        root.after(100, check_events)

    threading.Thread(target=load, daemon=True).start()
    check_events()
    root.mainloop()


if __name__ == "__main__":
    main()