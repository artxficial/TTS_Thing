import os
import sys
import warnings

from settings import DATA_FOLDER, load_settings, save_settings

# pythonw has no terminal, so print() and error output have nowhere to go
# (and some libraries crash because of it), so send them to a log file instead
if sys.stdout is None or sys.stderr is None:
    log_file = open(DATA_FOLDER / "log.txt", "w", buffering=1)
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
from pronunciation_window import open_pronunciation_window

CABLE_NAME = "CABLE Input"
NO_BLEND = "(none)"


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
    settings = load_settings()
    texts = queue.Queue()

    def speak_worker():
        while True:
            speaker.speak(texts.get())

    threading.Thread(target=speak_worker, daemon=True).start()

    # The saved voice might have been deleted since, so only use it if it still exists
    if settings["voice"] in voices:
        speaker.voice = settings["voice"]
    voice_choice = tk.StringVar(value=speaker.voice)

    def on_voice_change(*args):
        speaker.voice = voice_choice.get()
        settings["voice"] = speaker.voice
        save_settings(settings)

    top_row = tk.Frame(root)
    top_row.pack(padx=10, pady=(10, 0), fill="x")

    voice_choice.trace_add("write", on_voice_change)
    voice_menu = tk.OptionMenu(top_row, voice_choice, *voices)
    voice_menu.pack(side="left")

    always_on_top = tk.BooleanVar(value=settings["always_on_top"])
    root.attributes("-topmost", always_on_top.get())

    def on_top_toggle():
        root.attributes("-topmost", always_on_top.get())
        settings["always_on_top"] = always_on_top.get()
        save_settings(settings)

    top_toggle = tk.Checkbutton(top_row, text="Always on top", variable=always_on_top, command=on_top_toggle)
    top_toggle.pack(side="right")

    blend_row = tk.Frame(root)
    blend_row.pack(padx=10, pady=(5, 0), fill="x")
    tk.Label(blend_row, text="Mix with:").pack(side="left")

    if settings["blend_voice"] in voices:
        speaker.blend_voice = settings["blend_voice"]
    speaker.blend_amount = settings["blend_amount"] / 100

    blend_choice = tk.StringVar(value=speaker.blend_voice or NO_BLEND)
    blend_menu = tk.OptionMenu(blend_row, blend_choice, NO_BLEND, *voices)
    blend_menu.pack(side="left", padx=5)

    blend_slider = tk.Scale(blend_row, from_=0, to=100, orient="horizontal", length=150, label="Mix %")
    blend_slider.set(settings["blend_amount"])
    blend_slider.pack(side="left", padx=5)

    def update_slider_state():
        if speaker.blend_voice:
            blend_slider["state"] = "normal"
        else:
            blend_slider["state"] = "disabled"

    def on_blend_voice_change(*args):
        if blend_choice.get() == NO_BLEND:
            speaker.blend_voice = None
        else:
            speaker.blend_voice = blend_choice.get()
        settings["blend_voice"] = speaker.blend_voice
        save_settings(settings)
        update_slider_state()

    def on_slider_move(value):
        speaker.blend_amount = int(value) / 100

    def on_slider_release(event):
        # Saving only when the slider is let go, not on every tiny move
        settings["blend_amount"] = blend_slider.get()
        save_settings(settings)

    blend_choice.trace_add("write", on_blend_voice_change)
    blend_slider["command"] = on_slider_move
    blend_slider.bind("<ButtonRelease-1>", on_slider_release)
    update_slider_state()

    speed_row = tk.Frame(root)
    speed_row.pack(padx=10, pady=(5, 0), fill="x")
    speaker.speed = settings["speed"] / 100

    speed_slider = tk.Scale(speed_row, from_=50, to=200, resolution=5, orient="horizontal", length=250, label="Speed %")
    speed_slider.set(settings["speed"])
    speed_slider.pack(side="left")

    def on_speed_move(value):
        speaker.speed = int(value) / 100

    def on_speed_release(event):
        settings["speed"] = speed_slider.get()
        save_settings(settings)

    speed_slider["command"] = on_speed_move
    speed_slider.bind("<ButtonRelease-1>", on_speed_release)

    speaker.pronunciations = settings["pronunciations"]
    pronunciation_button = tk.Button(
        speed_row,
        text="Pronunciations...",
        command=lambda: open_pronunciation_window(root, speaker, settings),
    )
    pronunciation_button.pack(side="right", anchor="s")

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
    def send_focus_event():
        root.event_generate("<<FocusBox>>", when="tail")

    hotkey_handle = keyboard.add_hotkey(settings["focus_hotkey"], send_focus_event)
    root.bind("<<FocusBox>>", on_focus_hotkey)

    hotkey_row = tk.Frame(root)
    hotkey_row.pack(padx=10, pady=(0, 10), fill="x")
    tk.Label(hotkey_row, text="Jump-to-box key:").pack(side="left")
    hotkey_button = tk.Button(hotkey_row, text=settings["focus_hotkey"], width=12)
    hotkey_button.pack(side="left", padx=5)

    new_hotkeys = queue.Queue()

    def wait_for_new_hotkey():
        # Blocks until a key (or combination like ctrl+/) is pressed and released
        new_hotkeys.put(keyboard.read_hotkey(suppress=False))

    def check_new_hotkey():
        nonlocal hotkey_handle
        if new_hotkeys.empty():
            root.after(100, check_new_hotkey)
            return

        new_hotkey = new_hotkeys.get()
        # Esc cancels, since it already means "stop" in this app
        if new_hotkey != "esc":
            keyboard.remove_hotkey(hotkey_handle)
            hotkey_handle = keyboard.add_hotkey(new_hotkey, send_focus_event)
            settings["focus_hotkey"] = new_hotkey
            save_settings(settings)

        hotkey_button["text"] = settings["focus_hotkey"]
        hotkey_button["state"] = "normal"

    def on_change_hotkey():
        hotkey_button["text"] = "Press a key..."
        hotkey_button["state"] = "disabled"
        threading.Thread(target=wait_for_new_hotkey, daemon=True).start()
        check_new_hotkey()

    hotkey_button["command"] = on_change_hotkey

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