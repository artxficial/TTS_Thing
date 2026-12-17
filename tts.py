import ctypes
import os
import queue
import threading
import tkinter as tk
import warnings
from pathlib import Path

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["HF_HUB_OFFLINE"] = "1"
warnings.filterwarnings("ignore")

import keyboard
import numpy as np
import sounddevice as sd
import torch
from huggingface_hub.constants import HF_HUB_CACHE
from kokoro import KPipeline

SAMPLE_RATE = 24000
DEFAULT_VOICE = "af_heart"
CABLE_NAME = "CABLE Input"
FOCUS_HOTKEY = "/"
BLOCK_SIZE = 2400  # 0.1 seconds of audio, so stopping feels instant
ENGLISH_ACCENTS = ("a", "b")
VOICES_FOLDER = Path(HF_HUB_CACHE) / "models--hexgrad--Kokoro-82M" / "snapshots"


def find_output_device(name):
    for index, device in enumerate(sd.query_devices()):
        if name in device["name"] and device["max_output_channels"] > 0:
            return index
    raise RuntimeError(f"No output device found containing '{name}'")


def switch_to(target_window):
    # Windows only lets the app you're currently using hand over keyboard focus,
    # so this briefly joins that app's input thread to make the switch allowed
    user32 = ctypes.windll.user32
    current_window = user32.GetForegroundWindow()
    current_thread = user32.GetWindowThreadProcessId(current_window, None)
    our_thread = ctypes.windll.kernel32.GetCurrentThreadId()
    user32.AttachThreadInput(current_thread, our_thread, True)
    user32.BringWindowToTop(target_window)
    user32.SetForegroundWindow(target_window)
    user32.AttachThreadInput(current_thread, our_thread, False)


def find_downloaded_voices():
    # English voices only: "a" = American, "b" = British
    voices = set()
    for accent in ENGLISH_ACCENTS:
        for path in VOICES_FOLDER.glob(f"*/voices/{accent}*.pt"):
            voices.add(path.stem)
    return sorted(voices)


class Speaker:
    def __init__(self, devices):
        if torch.cuda.is_available():
            self.device_name = "cuda"
        else:
            self.device_name = "cpu"

        # Each accent needs its own pronunciation rules, but they share one model
        american = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M", device=self.device_name)
        british = KPipeline(lang_code="b", repo_id="hexgrad/Kokoro-82M", model=american.model)
        self.pipelines = {"a": american, "b": british}
        self.voice = DEFAULT_VOICE
        self.stopped = threading.Event()
        self.streams = []
        for device in devices:
            stream = sd.OutputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", device=device)
            stream.start()
            self.streams.append(stream)

    def warm_up(self):
        for _ in self.pipelines[self.voice[0]]("Hello.", voice=self.voice):
            pass

    def write_until_stopped(self, stream, audio):
        for start in range(0, len(audio), BLOCK_SIZE):
            if self.stopped.is_set():
                return
            stream.write(audio[start:start + BLOCK_SIZE])

    def play(self, audio):
        threads = []
        for stream in self.streams:
            thread = threading.Thread(target=self.write_until_stopped, args=(stream, audio))
            thread.start()
            threads.append(thread)

        for thread in threads:
            thread.join()

    def speak(self, text):
        self.stopped.clear()
        chunks = queue.Queue()

        voice = self.voice
        pipeline = self.pipelines[voice[0]]

        def generate():
            for _, _, audio in pipeline(text, voice=voice):
                if self.stopped.is_set():
                    break
                chunks.put(audio.cpu().numpy().astype(np.float32))
            chunks.put(None)

        threading.Thread(target=generate).start()

        while True:
            audio = chunks.get()
            if audio is None or self.stopped.is_set():
                break
            self.play(audio)

    def stop(self):
        self.stopped.set()

    def close(self):
        for stream in self.streams:
            stream.stop()
            stream.close()


def main():
    print("Loading Kokoro...")
    cable = find_output_device(CABLE_NAME)
    speakers = sd.default.device[1]
    speaker = Speaker([cable, speakers])
    speaker.warm_up()
    print(f"Ready. Running on {speaker.device_name.upper()}.")

    texts = queue.Queue()

    def speak_worker():
        while True:
            speaker.speak(texts.get())

    threading.Thread(target=speak_worker, daemon=True).start()

    root = tk.Tk()
    root.title("TTS Mic")
    root.attributes("-topmost", True)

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
        current_window = ctypes.windll.user32.GetForegroundWindow()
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
