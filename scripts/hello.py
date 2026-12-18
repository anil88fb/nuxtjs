#!/usr/bin/env python3
"""Örnek Python betiği: proje dosyalarını özetler."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    print(f"Python {sys.version.split()[0]}")
    print(f"Proje: {pkg.get('name', '?')}")
    print("Bağımlılıklar:", ", ".join(pkg.get("dependencies", {})) or "-")


if __name__ == "__main__":
    main()
