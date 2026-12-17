"""Étape 3 — Analyse : SQL (DuckDB) + tests statistiques.

Questions :
  Q1. La couleur d'une marque dépend-elle de son secteur ?  (chi², V de Cramér, résidus)
  Q2. Les marques changent-elles de couleurs selon leur époque de création ?
  Q3. Quelle est la répartition globale des couleurs de marque ?

Sorties : outputs/*.csv et data/processed/brands.duckdb
Usage   : python -m src.analyze
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, spearmanr

from src.sectors import OTHER, macro_sector

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"
OUT = ROOT / "outputs"
DB = ROOT / "data" / "processed" / "brands.duckdb"
MIN_GROUP = 15  # taille minimale d'un secteur / d'une famille pour le test du chi²


def build(con: duckdb.DuckDBPyConnection) -> None:
    companies = pd.read_csv(ROOT / "data" / "raw" / "companies.csv")
    companies["sector"] = companies["industries"].map(macro_sector)
    logo_colors = pd.read_csv(ROOT / "data" / "processed" / "logo_colors.csv")
    con.register("companies", companies)
    con.register("logo_colors", logo_colors)
    con.execute((SQL / "01_build.sql").read_text())


def cramers_v(table: pd.DataFrame) -> tuple[float, float, float]:
    chi2, p, _, _ = chi2_contingency(table)
    n = table.to_numpy().sum()
    r, k = table.shape
    return chi2, p, float(np.sqrt(chi2 / (n * (min(r, k) - 1))))


def sector_test(brands: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = brands[brands["sector"] != OTHER]
    df = df[df.groupby("sector")["qid"].transform("size") >= MIN_GROUP]
    df = df[df.groupby("brand_family")["qid"].transform("size") >= MIN_GROUP]
    table = pd.crosstab(df["sector"], df["brand_family"])
    chi2, p, v = cramers_v(table)
    # Résidus standardisés ajustés : |r| > 2 = sur/sous-représentation significative.
    n = table.to_numpy().sum()
    expected = np.outer(table.sum(axis=1), table.sum(axis=0)) / n
    row_p = table.sum(axis=1).to_numpy()[:, None] / n
    col_p = table.sum(axis=0).to_numpy()[None, :] / n
    resid = (table - expected) / np.sqrt(expected * (1 - row_p) * (1 - col_p))
    stats = {"test": "chi2 secteur x couleur", "chi2": round(float(chi2), 2), "p_value": float(p),
             "cramers_v": round(v, 3), "n": int(n)}
    return resid.round(2), stats


def era_test(brands: pd.DataFrame) -> dict:
    df = brands.dropna(subset=["founded"])
    rho, p = spearmanr(df["founded"], df["saturation"])
    return {"test": "spearman année de création x saturation", "rho": round(float(rho), 3),
            "p_value": float(p), "n": len(df)}


def main() -> None:
    OUT.mkdir(exist_ok=True)
    con = duckdb.connect(str(DB))
    build(con)
    for name in ("02_family_by_sector", "03_by_era", "04_overall"):
        con.execute((SQL / f"{name}.sql").read_text()).df().to_csv(OUT / f"{name}.csv", index=False)

    brands = con.execute("SELECT * FROM brands").df()
    resid, s1 = sector_test(brands)
    resid.to_csv(OUT / "05_sector_residuals.csv")
    s2 = era_test(brands)
    pd.DataFrame([s1, s2]).to_csv(OUT / "06_tests.csv", index=False)

    print(f"{len(brands)} marques analysées")
    for s in (s1, s2):
        print(" ", s)
    top = resid.stack().sort_values()
    print("Plus fortes sur-représentations :")
    print(top[top > 2].sort_values(ascending=False).head(8).to_string())


if __name__ == "__main__":
    main()
