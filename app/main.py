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

from windows_api import get_active_window, switch_to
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
        from voice import Voice, find_downloaded_voices, find_output_device

        show_progress(1, "Loading voice model...")
        cable = find_output_device(CABLE_NAME)
        speakers = sd.default.device[1]
        voice = Voice({"mic": cable, "monitor": speakers})

        show_progress(4, "Warming up...")
        voice.warm_up()
        events.put(("ready", voice, find_downloaded_voices()))
    except Exception:
        events.put(("error", traceback.format_exc()))


def build_app(root, voice, voices):
    settings = load_settings()
    texts = queue.Queue()

    def speak_worker():
        while True:
            text, output_names = texts.get()
            voice.speak(text, output_names)

    threading.Thread(target=speak_worker, daemon=True).start()

    container = ttk.Frame(root, padding=15)
    container.pack(fill="both", expand=True)
    container.columnconfigure(0, weight=1)

    # Text box
    entry = ttk.Entry(container, font=("Segoe UI", 12))
    entry.grid(row=0, column=0, sticky="ew")
    entry.focus()
    hint_row = ttk.Frame(container)
    hint_row.grid(row=1, column=0, sticky="ew", pady=(4, 0))
    hint = ttk.Label(hint_row, text="Enter to speak  ·  Esc to stop", foreground="gray")
    hint.pack(side="left")
    settings_button = ttk.Button(hint_row, width=12)
    settings_button.pack(side="right")

    def on_preview():
        # Plays only in your speakers and keeps the text, so you can tweak it before sending
        text = entry.get().strip()
        if text:
            texts.put((text, ("monitor",)))
        entry.focus_set()

    preview_button = ttk.Button(hint_row, text="Preview", command=on_preview)
    preview_button.pack(side="right", padx=(0, 6))

    def add_slider(parent, row, label, from_, to, setting_key, on_change):
        # Every slider works the same way: snap to steps of 5, show the value,
        # update the voice while dragging, and save once it's let go
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=4)
        slider = ttk.Scale(parent, from_=from_, to=to, value=settings[setting_key])
        slider.grid(row=row, column=1, sticky="ew", padx=10)
        value_label = ttk.Label(parent, text=f"{settings[setting_key]}%", width=5)
        value_label.grid(row=row, column=2, sticky="e")

        def on_move(value):
            rounded = round(float(value) / 5) * 5
            value_label["text"] = f"{rounded}%"
            on_change(rounded)

        def on_release(event):
            settings[setting_key] = round(slider.get() / 5) * 5
            save_settings(settings)

        slider["command"] = on_move
        slider.bind("<ButtonRelease-1>", on_release)
        on_change(settings[setting_key])
        return slider

    # Voice section
    voice_section = ttk.LabelFrame(container, text="Voice", padding=10)
    voice_section.grid(row=2, column=0, sticky="ew", pady=(10, 0))
    voice_section.columnconfigure(1, weight=1)

    # The saved voices might have been deleted since, so only use them if they still exist
    if settings["voice"] in voices:
        voice.voice_name = settings["voice"]
    if settings["blend_voice"] in voices:
        voice.blend_voice_name = settings["blend_voice"]

    ttk.Label(voice_section, text="Voice").grid(row=0, column=0, sticky="w", pady=4)
    voice_menu = ttk.Combobox(voice_section, values=voices, state="readonly")
    voice_menu.set(voice.voice_name)
    voice_menu.grid(row=0, column=1, columnspan=2, sticky="ew", padx=(10, 0))

    ttk.Label(voice_section, text="Mix with").grid(row=1, column=0, sticky="w", pady=4)
    blend_menu = ttk.Combobox(voice_section, values=[NO_BLEND] + voices, state="readonly")
    blend_menu.set(voice.blend_voice_name or NO_BLEND)
    blend_menu.grid(row=1, column=1, columnspan=2, sticky="ew", padx=(10, 0))

    def set_blend_amount(value):
        voice.blend_amount = value / 100

    blend_slider = add_slider(voice_section, 2, "Mix", 0, 100, "blend_amount", set_blend_amount)

    def update_blend_slider():
        if voice.blend_voice_name:
            blend_slider.state(["!disabled"])
        else:
            blend_slider.state(["disabled"])

    def on_voice_change(event):
        voice.voice_name = voice_menu.get()
        settings["voice"] = voice.voice_name
        save_settings(settings)

    def on_blend_voice_change(event):
        if blend_menu.get() == NO_BLEND:
            voice.blend_voice_name = None
        else:
            voice.blend_voice_name = blend_menu.get()
        settings["blend_voice"] = voice.blend_voice_name
        save_settings(settings)
        update_blend_slider()

    voice_menu.bind("<<ComboboxSelected>>", on_voice_change)
    blend_menu.bind("<<ComboboxSelected>>", on_blend_voice_change)
    update_blend_slider()

    # Playback section
    playback_section = ttk.LabelFrame(container, text="Playback", padding=10)
    playback_section.grid(row=3, column=0, sticky="ew", pady=(10, 0))
    playback_section.columnconfigure(1, weight=1)

    def set_speed(value):
        voice.speed = value / 100

    def set_volume(value):
        # Only changes what you hear - the mic always gets the voice at full volume
        voice.outputs["monitor"].volume = value / 100

    add_slider(playback_section, 0, "Speed", 50, 200, "speed", set_speed)
    add_slider(playback_section, 1, "Volume", 0, 150, "monitor_volume", set_volume)

    # Bottom bar
    bottom_bar = ttk.Frame(container)
    bottom_bar.grid(row=4, column=0, sticky="ew", pady=(12, 0))

    ttk.Label(bottom_bar, text="Jump key").pack(side="left")
    hotkey_button = ttk.Button(bottom_bar, text=settings["focus_hotkey"], width=12)
    hotkey_button.pack(side="left", padx=(8, 0))

    voice.pronunciations = settings["pronunciations"]
    pronunciation_button = ttk.Button(
        bottom_bar,
        text="Pronunciations",
        command=lambda: open_pronunciation_window(root, voice, settings),
    )
    pronunciation_button.pack(side="left", padx=(8, 0))

    always_on_top = tk.BooleanVar(value=settings["always_on_top"])
    root.attributes("-topmost", always_on_top.get())

    def on_top_toggle():
        root.attributes("-topmost", always_on_top.get())
        settings["always_on_top"] = always_on_top.get()
        save_settings(settings)

    top_toggle = ttk.Checkbutton(bottom_bar, text="Always on top", variable=always_on_top, command=on_top_toggle)
    top_toggle.pack(side="right")

    # Keys and hotkeys
    previous_window = None

    def on_enter(event):
        nonlocal previous_window
        text = entry.get().strip()
        if text:
            texts.put((text, ("mic", "monitor")))
        entry.delete(0, tk.END)

        if previous_window:
            switch_to(previous_window)
            previous_window = None

    def on_escape(event):
        while not texts.empty():
            texts.get_nowait()
        voice.stop()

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
        # The hotkey's character can also reach this box, so wait a moment and remove it
        root.after(50, lambda: entry.delete(0, tk.END))

    def on_close():
        keyboard.unhook_all()
        voice.close()
        root.destroy()

    # keyboard runs its callback on its own thread, and tkinter must only be
    # touched from the main thread, so it sends an event instead
    def send_focus_event():
        root.event_generate("<<FocusBox>>", when="tail")

    hotkey_handle = keyboard.add_hotkey(settings["focus_hotkey"], send_focus_event)
    root.bind("<<FocusBox>>", on_focus_hotkey)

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
        hotkey_button.state(["!disabled"])

    def on_change_hotkey():
        hotkey_button["text"] = "Press a key..."
        hotkey_button.state(["disabled"])
        threading.Thread(target=wait_for_new_hotkey, daemon=True).start()
        check_new_hotkey()

    hotkey_button["command"] = on_change_hotkey

    entry.bind("<Return>", on_enter)
    entry.bind("<Escape>", on_escape)
    root.protocol("WM_DELETE_WINDOW", on_close)

    def fit_window():
        # Resize the window to fit what's showing, keeping any extra width the user added,
        # and never let it shrink smaller than that
        root.update_idletasks()
        width = max(root.winfo_width(), root.winfo_reqwidth())
        height = root.winfo_reqheight()
        root.minsize(root.winfo_reqwidth(), height)
        root.geometry(f"{width}x{height}")

    def show_settings_sections(visible):
        if visible:
            voice_section.grid()
            playback_section.grid()
            settings_button["text"] = "Settings ▴"
        else:
            # grid_remove hides a section but remembers where it goes, so grid() brings it back
            voice_section.grid_remove()
            playback_section.grid_remove()
            settings_button["text"] = "Settings ▾"
        fit_window()

    def on_settings_toggle():
        settings["show_settings"] = not settings["show_settings"]
        save_settings(settings)
        show_settings_sections(settings["show_settings"])

    settings_button["command"] = on_settings_toggle
    show_settings_sections(settings["show_settings"])


def main():
    root = tk.Tk()
    root.title("TTS Mic")
    root.attributes("-topmost", True)
    # "vista" is a theme built into tkinter on Windows that draws native Vista/Windows 7 style controls
    ttk.Style().theme_use("vista")

    loading_screen = ttk.Frame(root, padding=20)
    loading_screen.pack()
    loading_label = ttk.Label(loading_screen, text="Starting...", font=("Segoe UI", 11))
    loading_label.pack(pady=(0, 8))
    loading_bar = ttk.Progressbar(loading_screen, length=350, maximum=LOADING_STEPS)
    loading_bar.pack()
    elapsed_label = ttk.Label(loading_screen, text="0.0s", foreground="gray")
    elapsed_label.pack(pady=(8, 0))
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
                _, voice, voices = event
                print(f"Loaded in {time.time() - start_time:.1f}s")
                loading_screen.destroy()
                root.title(f"TTS Mic ({voice.device_name.upper()})")
                build_app(root, voice, voices)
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