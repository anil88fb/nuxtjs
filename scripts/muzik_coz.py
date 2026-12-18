#!/usr/bin/env python3
"""Şarkıyı çözer ve Suno prompt'u üretir.

Kullanım: muzik_coz.py sarki.mp3 [--cikti klasor]

Adımlar: vokal/enstrümantal ayırma -> çalgı tanıma (enstrümantal) ->
vokal perdesi (torchcrepe) -> temperli mi makamsal mı testi -> tonalite
(majör/minör) veya makam eşleşmesi -> Suno prompt'u.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import librosa
import numpy as np
import torch
import torchcrepe

sys.path.insert(0, str(Path(__file__).parent))
import enstruman  # noqa: E402
import muzik_analiz as ma  # noqa: E402

NOTA = ["La", "La#", "Si", "Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#"]
# Krumhansl-Kessler profilleri (C=0)
MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
C_NOTA = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]


def ayir(kaynak: Path, cikti: Path):
    cikti.mkdir(parents=True, exist_ok=True)
    subprocess.run(["audio-separator", str(kaynak), "--model_filename",
                    "UVR-MDX-NET-Inst_HQ_3.onnx", "--output_dir", str(cikti)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    v = next(cikti.glob("*Vocals*"))
    i = next(cikti.glob("*Instrumental*"))
    return v, i


def vokal_perde(yol: Path):
    y, sr = librosa.load(yol, sr=16000, mono=True)
    f0, p = torchcrepe.predict(torch.tensor(y)[None], sr, 160, 50, 1000, "full",
                               batch_size=512, return_periodicity=True)
    f0, p = f0[0].numpy(), p[0].numpy()
    ok = (p > 0.6) & (f0 > 0)
    return 1200 * np.log2(f0[ok] / 440.0)  # A4'e göre cent


def temperli_mi(cent):
    """Notaların 12-TET ızgarasından ortalama sapması (0 = tam temperli, 50 = ızgara dışı)."""
    sapma = np.abs(((cent + 50) % 100) - 50)
    return float(np.median(sapma)), float(np.mean(sapma > 25))


def tonalite(cent):
    pc = np.zeros(12)
    for c in cent:
        pc[int(round(c / 100)) % 12] += 1  # 0 = La
    c_pc = np.roll(pc, 9)  # C = 0'a çevir
    sk = []
    for t in range(12):
        sk.append((np.corrcoef(c_pc, np.roll(MAJ, t))[0, 1], t, "majör"))
        sk.append((np.corrcoef(c_pc, np.roll(MIN, t))[0, 1], t, "minör"))
    sk.sort(reverse=True)
    return [(f"{C_NOTA[t]} {mod}", round(float(s), 2)) for s, t, mod in sk[:3]]


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1])
    out = Path(sys.argv[sys.argv.index("--cikti") + 1]) if "--cikti" in sys.argv \
        else Path(tempfile.mkdtemp())
    print("1/4 vokal ve enstrümantal ayrılıyor...")
    voc, ins = ayir(src, out)
    print("2/4 çalgılar tanınıyor...")
    cal = enstruman.tani(ins)
    print("3/4 vokal perdesi çıkarılıyor...")
    cent = vokal_perde(voc)
    med, oran = temperli_mi(cent)
    ton = tonalite(cent)
    tempo = ma.analiz(src)
    temperli = med < 12 and oran < 0.25
    belirsiz = not temperli and med < 20 and oran < 0.4
    print("\n=== SONUÇ ===")
    print(f"Tempo: {tempo['tempo_bpm']} BPM | süre: {tempo['sure_sn']} sn")
    print("Çalgılar:", "; ".join(f"{d['ad']} ({d['ortalama']:.2f})" for d in cal) or "belirsiz")
    print(f"Perde ızgarası: medyan sapma {med:.0f} cent, ızgara dışı oran {oran:.2f} -> "
          + ("12'li temperli (çeyrek ses yok, makamsal değil)" if temperli
             else "belirsiz: sapmalar var ama ses kayması/vibrato olabilir, makam güvenilmez" if belirsiz
             else "çeyrek sesler var, makamsal"))
    print("Tonalite adayları:", ton)
    if not temperli and not belirsiz:
        print("Makam:", ma.analiz(voc)["makam"])
    mod = ton[0][0].split()[-1]
    duygu = "melancholic, bittersweet" if mod == "minör" else "hopeful but bittersweet"
    gitar = any("gitar" in d["ad"] for d in cal)
    calgi = "acoustic guitar" if gitar else "acoustic plucked strings"
    prompt = (f"acoustic Turkish pop ballad, {ton[0][0].replace('majör','major').replace('minör','minor')}, "
              f"{tempo['tempo_bpm']} BPM, {duygu}, {calgi}, soft percussion, warm bass, "
              "intimate close-mic feel, instrumental, no vocals")
    print("\nSuno prompt:\n" + prompt)


if __name__ == "__main__":
    main()
