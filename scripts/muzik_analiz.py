#!/usr/bin/env python3
"""Müzik analizi + Suno prompt üretici.

Kullanım: muzik_analiz.py dosya.mp3 [--json]

Çıkarır: tempo, kalıp (makam tahmini), karar sesi, enerji, parlaklık,
perküsif oran, tahmini duygu ve enstrüman ipuçları; sonra Suno için
"style" prompt'u üretir. Makam/enstrüman sonuçları TAHMİNDİR; en iyi
sonucu tek sesli (monofonik) melodilerde verir.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import librosa
import numpy as np

# Karardan itibaren yaklaşık perde aralıkları (cent). Yaklaşık değerlerdir.
MAKAMLAR = {
    "Rast":      [0, 204, 384, 498, 702, 906, 1086],
    "Uşşak":     [0, 114, 294, 498, 702, 792, 996],
    "Hüseyni":   [0, 114, 294, 498, 702, 906, 996],
    "Hicaz":     [0, 114, 384, 498, 702, 792, 996],
    "Nihavend":  [0, 204, 294, 498, 702, 792, 1086],
    "Kürdi":     [0, 90, 294, 498, 702, 792, 996],
    "Buselik":   [0, 204, 294, 498, 702, 792, 996],
    "Hüzzam":    [0, 114, 294, 498, 612, 792, 996],
    "Saba":      [0, 114, 294, 384, 612, 792, 996],
    "Mahur":     [0, 204, 408, 498, 702, 906, 1110],
}
MAKAM_DUYGU = {
    "Rast": "ferah, dengeli, vakur",
    "Uşşak": "tatlı hüzün, sıcak, naif",
    "Hüseyni": "derin hüzün, yürekten, ağırbaşlı",
    "Hicaz": "dramatik, hasret, doğulu, gizemli",
    "Nihavend": "romantik, nostaljik, hüzünlü",
    "Kürdi": "karanlık, ağır, içe dönük",
    "Buselik": "melankolik, sade, minör",
    "Hüzzam": "yakıcı hüzün, acı, yalvaran",
    "Saba": "kederli, ağıt, yürek burkan",
    "Mahur": "neşeli, parlak, majör",
}
MAKAM_ENST = {
    "Hicaz": "ney, ud, kanun, darbuka",
    "Uşşak": "saz, ney, ud, bendir",
    "Hüseyni": "saz, kemençe, ud, def",
    "Nihavend": "keman, piyano, ud, kanun",
    "Rast": "ney, tanbur, kanun, ud",
    "Saba": "ney, keman, ud, kanun",
    "Hüzzam": "ney, tanbur, ud, kemençe",
    "Kürdi": "ud, ney, bağlama, def",
    "Buselik": "piyano, keman, ud, ney",
    "Mahur": "keman, kanun, ud, darbuka",
}
NOTALAR = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def sesi_hazirla(src: Path, wav: Path) -> None:
    subprocess.run(["ffmpeg", "-y", "-i", str(src), "-vn", "-ac", "1",
                    "-ar", "22050", str(wav)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def nota_adi(hz: float) -> str:
    m = 69 + 12 * np.log2(hz / 440.0)
    i = int(round(m))
    sapma = (m - i) * 100
    return f"{NOTALAR[i % 12]}{i // 12 - 1} ({sapma:+.0f} cent)"


def makam_bul(y, sr):
    f0, _, olasilik = librosa.pyin(
        y, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C7"), sr=sr)
    ok = ~np.isnan(f0) & (olasilik > 0.5)
    if ok.sum() < 30:
        return None
    cent = 1200 * np.log2(f0[ok] / 440.0)  # 440 Hz'e göre cent
    # 1 cent çözünürlüklü periyodik (oktav katlı) histogram
    hist = np.zeros(1200)
    for c in cent:
        hist[int(round(c)) % 1200] += 1
    hist = np.convolve(np.r_[hist[-15:], hist, hist[:15]],
                       np.hanning(21) / np.hanning(21).sum(), "same")[15:-15]
    hist /= hist.sum()
    en_iyi = []
    for ad, aralik in MAKAMLAR.items():
        for karar in range(1200):
            idx = [(karar + a) % 1200 for a in aralik]
            ic = sum(hist[i] for i in idx)
            # karar sesine ağırlık: sesin sık bitirdiği/durduğu yer
            skor = ic + 0.5 * hist[karar]
            en_iyi.append((skor, ad, karar))
    en_iyi.sort(reverse=True)
    skor, ad, karar = en_iyi[0]
    ikinci = next((s, a) for s, a, k in en_iyi if a != ad)
    hz = 440.0 * 2 ** (karar / 1200)
    while hz < 110:
        hz *= 2
    while hz >= 220:
        hz /= 2
    return {"makam": ad, "karar": nota_adi(hz), "guven": round(float(skor), 2),
            "alternatif": ikinci[1], "alt_skor": round(float(ikinci[0]), 2)}


def analiz(yol: Path) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        sesi_hazirla(yol, wav)
        y, sr = librosa.load(wav, sr=22050, mono=True)
    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    tempo = float(np.atleast_1d(tempo)[0])
    rms = float(np.mean(librosa.feature.rms(y=y)))
    parlak = float(np.mean(librosa.feature.spectral_centroid(y=y, sr=sr)))
    duz = float(np.mean(librosa.feature.spectral_flatness(y=y)))
    harm, perk = librosa.effects.hpss(y)
    perk_oran = float(np.sum(perk ** 2) / (np.sum(y ** 2) + 1e-9))
    return {"sure_sn": round(len(y) / sr, 1), "tempo_bpm": round(tempo),
            "enerji": round(rms, 3), "parlaklik_hz": round(parlak),
            "nefes_gurultu": round(duz, 4), "perkusif_oran": round(perk_oran, 2),
            "makam": makam_bul(harm, sr)}


def ipuclari(a: dict) -> list:
    n = []
    if a["perkusif_oran"] > 0.35:
        n.append("belirgin vurmalı çalgı (darbuka/def/bendir benzeri)")
    if a["nefes_gurultu"] > 0.02 and a["parlaklik_hz"] < 3000:
        n.append("nefesli çalgı olasılığı (ney/duduk benzeri)")
    if a["parlaklik_hz"] > 2500:
        n.append("parlak/telli tınısı (kanun/keman/saz benzeri)")
    elif a["parlaklik_hz"] < 1500:
        n.append("sıcak ve yumuşak tını (ud/tanbur/viyolonsel benzeri)")
    return n or ["belirsiz (bunu elle belirt)"]


def suno_prompt(a: dict) -> str:
    m = a["makam"]["makam"] if a["makam"] else None
    parcalar = []
    if m:
        parcalar.append(f"{m} makamı")
        parcalar.append(MAKAM_DUYGU[m])
    parcalar.append(f"{a['tempo_bpm']} BPM")
    parcalar.append("enerjik" if a["enerji"] > 0.12 else "sakin, geniş atmosferik")
    if m:
        parcalar.append(f"enstrümanlar: {MAKAM_ENST[m]}")
    parcalar.append("instrumental, no vocals, Turkish classical / modern fusion")
    parcalar.append("quarter-tone microtonal scale, sub-bass, warm reverb")
    return ", ".join(parcalar)


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    a = analiz(Path(sys.argv[1]))
    a["enstruman_ipuclari"] = ipuclari(a)
    a["suno_prompt"] = suno_prompt(a)
    if "--json" in sys.argv:
        print(json.dumps(a, ensure_ascii=False, indent=2))
        return
    for k, v in a.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
