"""Multilingual Whisper, local weights only. Prefer CUDA with CPU recovery."""
import os
from pathlib import Path
from core.bus import BUS


class STT:
    def __init__(self, cfg):
        self.cfg = cfg["stt"]
        self.model = None
        self.device = "standby"
        cuda = Path.home() / "AppData/Local/Programs/Ollama/lib/ollama/cuda_v12"
        if os.name == "nt" and cuda.is_dir():
            self.dll = os.add_dll_directory(str(cuda))
            os.environ["PATH"] = str(cuda) + os.pathsep + os.environ["PATH"]

    def load(self, cpu=False):
        import ctranslate2
        from faster_whisper import WhisperModel
        gpu = not cpu and self.cfg["device"] != "cpu" and ctranslate2.get_cuda_device_count()
        self.device = "cuda" if gpu else "cpu"
        self.model = WhisperModel(self.cfg["model"], device=self.device,
                                  compute_type=self.cfg["compute_type"] if gpu else "int8",
                                  cpu_threads=4, local_files_only=True)
        BUS.emit("stt_device", self.device)

    def transcribe(self, audio, on_partial=None):
        for attempt in range(2):
            try:
                if self.model is None:
                    self.load(cpu=bool(attempt))
                segments, info = self.model.transcribe(
                    audio, language=self.cfg.get("language") or None,
                    condition_on_previous_text=False, beam_size=self.cfg.get("beam_size", 5),
                    vad_filter=False, no_speech_threshold=0.55,
                    hotwords="Jarvis, VS Code, Python, GitHub, build, read, Ollama"
                )
                text = ""
                for seg in segments:
                    if seg.no_speech_prob > 0.8 and seg.avg_logprob < -0.65:
                        continue
                    text += seg.text
                    BUS.emit("partial", text.strip())
                    if on_partial:
                        on_partial(text.strip())
                return text.strip()
            except RuntimeError:
                if self.device != "cuda" or attempt:
                    raise
                BUS.emit("notice", "CUDA unavailable. Retrying on the CPU.")
                self.model = None
