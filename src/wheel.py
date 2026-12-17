"""Étape 4 — « La roue chromatique des marques » : page interactive + affiche.

Chaque point est une marque, peint dans sa couleur de marque :
  angle   = teinte (0° en haut = rouge, sens horaire)
  rayon   = année de création (centre = ancien, bord = récent)
  taille  = notoriété (nb d'articles Wikipédia)
Les marques sans couleur (noir, gris, blanc) forment le noyau central.

Sortie : outputs/wheel.html (autonome, données incluses ; bouton d'export SVG pour l'affiche)
Usage  : python -m src.wheel
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.sectors import macro_sector

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = Path(__file__).with_name("wheel_template.html")
OUT = ROOT / "outputs" / "wheel.html"


def load() -> pd.DataFrame:
    companies = pd.read_csv(ROOT / "data" / "raw" / "companies.csv")
    colors = pd.read_csv(ROOT / "data" / "processed" / "logo_colors.csv")
    df = colors.merge(companies, on="qid", how="inner")
    df["sector"] = df["industries"].map(macro_sector)
    return df


def records(df: pd.DataFrame) -> list[dict]:
    out = []
    for r in df.itertuples():
        out.append({
            "n": r.name, "c": r.brand_hex, "f": r.brand_family,
            "h": float(r.hue), "s": r.sector,
            "y": int(r.founded) if pd.notna(r.founded) else None,
            "k": int(r.sitelinks), "p": r.country if isinstance(r.country, str) else "",
        })
    return out


def main() -> None:
    data = records(load())
    html = TEMPLATE.read_text(encoding="utf-8").replace(
        "__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"{len(data)} marques -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
