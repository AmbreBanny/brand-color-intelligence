"""Étape 5 — Data story : page éditoriale publiable (GitHub Pages / portfolio).

Lit les résultats de src.analyze (outputs/*.csv), les injecte dans docs/index.html
et copie la roue interactive dans docs/wheel.html.

Usage : python -m src.story
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
DOCS = ROOT / "docs"
TEMPLATE = Path(__file__).with_name("story_template.html")


def payload() -> dict:
    fam = pd.read_csv(OUT / "02_family_by_sector.csv")
    fam = fam[fam["sector"] != "Autre"]
    sizes = fam.groupby("sector")["n"].sum()
    by_sector = {
        s: {"n": int(sizes[s]), **dict(zip(g["brand_family"], g["pct"].astype(float)))}
        for s, g in fam.groupby("sector")
    }
    overall = pd.read_csv(OUT / "04_overall.csv")
    era = pd.read_csv(OUT / "03_by_era.csv")
    tests = pd.read_csv(OUT / "06_tests.csv")
    chi, rho = tests.iloc[0], tests.iloc[1]
    companies = pd.read_csv(ROOT / "data" / "raw" / "companies.csv")
    colors = pd.read_csv(ROOT / "data" / "processed" / "logo_colors.csv")
    brands = companies[companies["qid"].isin(colors["qid"])]
    return {
        "countries": int(brands["country"].nunique()),
        "oldest": int(brands["founded"].min()),
        "total": int(overall["n"].sum()),
        "overall": dict(zip(overall["brand_family"], overall["pct"].astype(float))),
        "sectors": by_sector,
        "era": era.to_dict(orient="records"),
        "chi2": {"chi2": float(chi["chi2"]), "p": float(chi["p_value"]),
                 "v": float(chi["cramers_v"]), "n": int(chi["n"])},
        "rho": {"rho": float(rho["rho"]), "p": float(rho["p_value"]), "n": int(rho["n"])},
    }


def main() -> None:
    DOCS.mkdir(exist_ok=True)
    data = payload()
    html = TEMPLATE.read_text(encoding="utf-8").replace(
        "__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    (DOCS / "index.html").write_text(html, encoding="utf-8")
    shutil.copy(OUT / "wheel.html", DOCS / "wheel.html")
    (DOCS / ".nojekyll").touch()
    print(f"docs/index.html + docs/wheel.html ({data['total']} marques)")


if __name__ == "__main__":
    main()
