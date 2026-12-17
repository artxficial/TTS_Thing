import numpy as np
import sounddevice as sd

SAMPLE_RATE = 24000
BLOCK_SIZE = 2400  # 0.1 seconds of audio, so stopping feels instant


class AudioOutput:
    def __init__(self, device):
        self.volume = 1.0  # 1.0 is normal, 0.5 is half as loud
        self.stream = sd.OutputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", device=device)
        self.stream.start()

    def write(self, audio, stopped):
        # Audio has to stay between -1 and 1, or turning it up past 100% crackles
        audio = np.clip(audio * self.volume, -1, 1)
        for start in range(0, len(audio), BLOCK_SIZE):
            if stopped.is_set():
                return
            self.stream.write(audio[start:start + BLOCK_SIZE])

    def close(self):
        self.stream.stop()
        self.stream.close()