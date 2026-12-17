import os
import warnings

# These must be set before Kokoro and Hugging Face are imported
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["HF_HUB_OFFLINE"] = "1"
warnings.filterwarnings("ignore")

from progress import show_progress

show_progress(0, "Loading PyTorch (slowest step)...")

import queue
import threading
import tkinter as tk

import keyboard
import sounddevice as sd

from focus import get_active_window, switch_to
from speaker import Speaker, find_downloaded_voices, find_output_device

show_progress(1, "Loading voice model...")

CABLE_NAME = "CABLE Input"
FOCUS_HOTKEY = "/"


def main():
    cable = find_output_device(CABLE_NAME)
    speakers = sd.default.device[1]
    speaker = Speaker([cable, speakers])
    show_progress(4, "Warming up...")
    speaker.warm_up()
    show_progress(5, "Opening window...")

    texts = queue.Queue()

    def speak_worker():
        while True:
            speaker.speak(texts.get())

    threading.Thread(target=speak_worker, daemon=True).start()

    root = tk.Tk()
    root.title("TTS Mic")
    root.attributes("-topmost", True)
    show_progress(6, f"Ready! Running on {speaker.device_name.upper()}.")
    print()

    voice_choice = tk.StringVar(value=speaker.voice)

    def on_voice_change(*args):
        speaker.voice = voice_choice.get()

    voice_choice.trace_add("write", on_voice_change)
    voice_menu = tk.OptionMenu(root, voice_choice, *find_downloaded_voices())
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
    root.mainloop()


if __name__ == "__main__":
    main()