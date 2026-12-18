#!/usr/bin/env python3
"""Ses/video dosyasını yazıya çevirir. Kullanım: dinle.py dosya [dil]"""
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel


def main() -> None:
    src = Path(sys.argv[1])
    lang = sys.argv[2] if len(sys.argv) > 2 else "tr"
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        subprocess.run(["ffmpeg", "-y", "-i", str(src), "-vn", "-ac", "1",
                        "-ar", "16000", str(wav)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        model = WhisperModel("small", compute_type="int8")
        with wave.open(str(wav), "rb") as w:
            audio = np.frombuffer(w.readframes(w.getnframes()), np.int16)
        audio = audio.astype(np.float32) / 32768.0
        segs, _ = model.transcribe(audio, language=lang)
        for s in segs:
            print(f"[{s.start:6.1f}s] {s.text.strip()}")


if __name__ == "__main__":
    main()
