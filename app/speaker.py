import queue
import re
import threading
from pathlib import Path

import numpy as np
import sounddevice as sd
import torch
from huggingface_hub.constants import HF_HUB_CACHE
from kokoro import KPipeline

from progress import show_progress

SAMPLE_RATE = 24000
DEFAULT_VOICE = "af_heart"
BLOCK_SIZE = 2400  # 0.1 seconds of audio, so stopping feels instant
ENGLISH_ACCENTS = ("a", "b")
VOICES_FOLDER = Path(HF_HUB_CACHE) / "models--hexgrad--Kokoro-82M" / "snapshots"


def find_output_device(name):
    for index, device in enumerate(sd.query_devices()):
        if name in device["name"] and device["max_output_channels"] > 0:
            return index
    raise RuntimeError(f"No output device found containing '{name}'")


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
        show_progress(2, "Loading British pronunciation...")
        british = KPipeline(lang_code="b", repo_id="hexgrad/Kokoro-82M", model=american.model)
        self.pipelines = {"a": american, "b": british}
        self.voice = DEFAULT_VOICE
        self.blend_voice = None
        self.blend_amount = 0.5  # how much of blend_voice to mix in, from 0 to 1
        self.speed = 1.0  # 1.0 is normal, 1.3 is 30% faster
        self.pronunciations = {}  # word: how to say it
        self.stopped = threading.Event()

        show_progress(3, "Opening audio devices...")
        self.streams = []
        for device in devices:
            stream = sd.OutputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", device=device)
            stream.start()
            self.streams.append(stream)

    def current_voice(self):
        if not self.blend_voice:
            return self.voice

        # A voice is a list of numbers, so a blend is a weighted average of two voices
        pipeline = self.pipelines[self.voice[0]]
        first = pipeline.load_voice(self.voice)
        second = pipeline.load_voice(self.blend_voice)
        return first * (1 - self.blend_amount) + second * self.blend_amount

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

    def fix_pronunciations(self, text):
        for word, sounds_like in self.pronunciations.items():
            # \b means "edge of a word", so "art" doesn't change inside "party"
            pattern = rf"\b{re.escape(word)}\b"
            text = re.sub(pattern, sounds_like, text, flags=re.IGNORECASE)
        return text

    def speak(self, text):
        text = self.fix_pronunciations(text)
        self.stopped.clear()
        chunks = queue.Queue()

        # The first voice's accent decides the pronunciation rules
        pipeline = self.pipelines[self.voice[0]]
        voice = self.current_voice()
        speed = self.speed

        def generate():
            for _, _, audio in pipeline(text, voice=voice, speed=speed):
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