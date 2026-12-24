"""Interruptible Kokoro output with a playback-clocked level meter."""
import threading
import numpy as np
import sounddevice as sd
from core.bus import BUS


class TTS:
    def __init__(self, cfg):
        self.cfg = cfg["tts"]
        self.engine = None
        self.enabled = True
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.playing = False

    def stop(self):
        self.stop_event.set()

    def say(self, text, cancel=None):
        if not self.enabled or not text.strip():
            return
        with self.lock:
            self.stop_event.clear()
            def stopped():
                return self.stop_event.is_set() or (cancel and cancel.is_set()) or not self.enabled
            if stopped():
                return
            try:
                if self.engine is None:
                    from kokoro_onnx import Kokoro
                    self.engine = Kokoro(self.cfg["model_path"], self.cfg["voices_path"])
                samples, rate = self.engine.create(text[:450], voice=self.cfg["voice"],
                                                   speed=self.cfg["speed"], lang="en-us")
                if stopped():
                    return
                self.playing = True
                with sd.OutputStream(samplerate=rate, channels=1, dtype="float32",
                                     latency="low") as out:
                    step = rate // 30
                    for i in range(0, len(samples), step):
                        if stopped():
                            out.abort()
                            break
                        chunk = samples[i:i+step].astype("float32")
                        out.write(chunk)
                        BUS.emit("level", "", value=float(min(1, np.abs(chunk).mean()*10)), source="out")
            except Exception as exc:
                BUS.emit("notice", f"Voice output unavailable: {exc}")
            finally:
                self.playing = False
                BUS.emit("level", "", value=0, source="out")
