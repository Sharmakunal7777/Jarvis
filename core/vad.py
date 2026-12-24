"""Use the local Silero ONNX weights bundled with the wake model. No Torch Hub."""
import numpy as np


class VAD:
    def __init__(self, cfg):
        self.threshold = cfg["audio"]["vad_threshold"]
        try:
            from openwakeword.vad import VAD as Silero
            self.model = Silero()
            self.backend = "silero"
        except (ImportError, OSError, RuntimeError):
            import webrtcvad
            self.model = webrtcvad.Vad(cfg["audio"]["vad_aggressiveness"])
            self.backend = "webrtc"

    def is_speech(self, frame):
        if self.backend == "webrtc":
            return self.model.is_speech(frame, 16000)
        pcm = np.frombuffer(frame, dtype=np.int16)
        return self.model.predict(pcm, frame_size=len(pcm)) >= self.threshold
