#!/usr/bin/env python3
"""Sesteki çalgıları tanır (AudioSet / AST modeli). Kullanım: enstruman.py dosya [--json]"""
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
import torch
from transformers import ASTFeatureExtractor, ASTForAudioClassification

MODEL = "MIT/ast-finetuned-audioset-10-10-0.4593"
# AudioSet etiketi -> Türkçe ad. Sadece müzik aleti/ses etiketleri.
TR = {
    "Singing": "şarkı sesi", "Male singing": "erkek sesi", "Female singing": "kadın sesi",
    "Choir": "koro", "Guitar": "gitar", "Acoustic guitar": "akustik gitar",
    "Electric guitar": "elektro gitar", "Bass guitar": "bas gitar",
    "Plucked string instrument": "telli mızrap çalgı (saz/ud/kanun benzeri)",
    "Steel guitar, slide guitar": "slide gitar", "Banjo": "banjo", "Sitar": "sitar (saz benzeri)",
    "Mandolin": "mandolin", "Zither": "kanun benzeri (zither)", "Harp": "arp",
    "Violin, fiddle": "keman", "Cello": "viyolonsel", "Double bass": "kontrbas",
    "Bowed string instrument": "yaylı çalgı", "String section": "yaylı grubu",
    "Piano": "piyano", "Keyboard (musical)": "klavye", "Synthesizer": "synth",
    "Organ": "org", "Accordion": "akordeon",
    "Flute": "flüt/ney benzeri", "Wind instrument, woodwind instrument": "nefesli çalgı",
    "Clarinet": "klarnet", "Saxophone": "saksafon", "Harmonica": "mızıka",
    "Drum": "davul", "Drum kit": "bateri", "Snare drum": "trampet", "Bass drum": "bas davul",
    "Hi-hat": "hi-hat", "Cymbal": "zil", "Tambourine": "tef/def", "Percussion": "vurmalı",
    "Hand percussion": "el vurmalısı (darbuka/def)", "Conga": "konga", "Bongo": "bongo",
    "Shaker": "shaker", "Maraca": "marakas", "Clapping": "alkış", "Whistling": "ıslık",
}


def yukle(src: Path) -> np.ndarray:
    with tempfile.TemporaryDirectory() as t:
        w = Path(t) / "a.wav"
        subprocess.run(["ffmpeg", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000",
                        str(w)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with wave.open(str(w), "rb") as f:
            a = np.frombuffer(f.readframes(f.getnframes()), np.int16)
    return a.astype(np.float32) / 32768.0


def tani(src: Path, pencere=10, adim=10):
    ses = yukle(src)
    fe = ASTFeatureExtractor.from_pretrained(MODEL)
    m = ASTForAudioClassification.from_pretrained(MODEL).eval()
    id2 = m.config.id2label
    n, hop = pencere * 16000, adim * 16000
    parcalar = [ses[i:i + n] for i in range(0, max(1, len(ses) - n // 2), hop)]
    toplam = np.zeros(len(id2))
    zirve = np.zeros(len(id2))
    for p in parcalar:
        x = fe(p, sampling_rate=16000, return_tensors="pt")
        with torch.no_grad():
            pr = torch.sigmoid(m(**x).logits)[0].numpy()
        toplam += pr
        zirve = np.maximum(zirve, pr)
    ort = toplam / len(parcalar)
    sonuc = []
    for i, ad in id2.items():
        if ad in TR and ort[int(i)] >= 0.02:
            sonuc.append({"etiket": ad, "ad": TR[ad], "ortalama": round(float(ort[int(i)]), 2),
                          "zirve": round(float(zirve[int(i)]), 2)})
    return sorted(sonuc, key=lambda d: -d["ortalama"])


if __name__ == "__main__":
    r = tani(Path(sys.argv[1]))
    if "--json" in sys.argv:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        for d in r:
            print(f"{d['ad']:45s} ort={d['ortalama']:.2f} zirve={d['zirve']:.2f}")
