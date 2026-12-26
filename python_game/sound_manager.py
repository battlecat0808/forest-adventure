"""Procedural Pygame sound effects synthesizer (zero external audio files needed)."""

import io
import math
import struct
import wave
from typing import Dict, Optional

import pygame


def _build_wav_bytes(
    freq_start: float,
    freq_end: float,
    duration_sec: float,
    waveform: str = "sine",
    volume: float = 0.3,
    sample_rate: int = 22050,
) -> bytes:
    """Generate a short mono 16-bit PCM WAV buffer in memory."""
    num_samples = max(1, int(duration_sec * sample_rate))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        phase = 0.0
        for i in range(num_samples):
            t = i / num_samples
            freq = freq_start + (freq_end - freq_start) * t
            phase += math.tau * freq / sample_rate
            if waveform == "square":
                raw = 1.0 if math.sin(phase) >= 0.0 else -1.0
            elif waveform == "noise":
                raw = math.sin(phase * 1.7) * math.cos(phase * 3.1)
            else:
                raw = math.sin(phase)
            envelope = (1.0 - t) ** 1.6
            sample = max(-32767, min(32767, int(raw * envelope * volume * 32767)))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


class SoundManager:
    """Manages synthesized sound effects and mute state for Forest Adventure."""

    def __init__(self) -> None:
        self.muted: bool = False
        self.enabled: bool = False
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.enabled = True
            self._init_sounds()
        except pygame.error:
            self.enabled = False

    def _init_sounds(self) -> None:
        specs = {
            "chop": (240.0, 110.0, 0.09, "square", 0.25),
            "hit": (190.0, 75.0, 0.12, "noise", 0.32),
            "pickup": (520.0, 840.0, 0.08, "sine", 0.24),
            "unload": (420.0, 660.0, 0.07, "sine", 0.20),
            "upgrade": (440.0, 880.0, 0.30, "sine", 0.30),
            "hurt": (160.0, 65.0, 0.18, "square", 0.30),
            "dash": (360.0, 720.0, 0.11, "sine", 0.26),
            "howl": (290.0, 470.0, 0.34, "sine", 0.28),
            "slam": (140.0, 48.0, 0.26, "noise", 0.36),
            "skill": (420.0, 960.0, 0.24, "sine", 0.30),
            "arrow": (680.0, 420.0, 0.06, "noise", 0.18),
            "magic": (540.0, 820.0, 0.11, "sine", 0.20),
            "tower": (740.0, 480.0, 0.05, "noise", 0.14),
        }
        for name, (f0, f1, dur, wave_type, vol) in specs.items():
            wav_data = _build_wav_bytes(f0, f1, dur, wave_type, vol)
            self.sounds[name] = pygame.mixer.Sound(file=io.BytesIO(wav_data))

    def play(self, name: str) -> None:
        if self.muted or not self.enabled:
            return
        snd: Optional[pygame.mixer.Sound] = self.sounds.get(name)
        if snd is not None:
            snd.play()

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        return self.muted
