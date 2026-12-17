"""Étape 1 — Collecte : entreprises + logos depuis Wikidata / Wikimedia Commons.

Sorties :
  data/raw/companies.csv   une ligne par entreprise
  data/logos/<qid>.png     logo rendu en PNG (256 px de large)

Usage :
  python -m src.collect --min-sitelinks 25 --limit 1500
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path
from urllib.parse import quote, unquote

import pandas as pd
import requests

SPARQL_URL = "https://query.wikidata.org/sparql"
USER_AGENT = "brand-color-intelligence/0.1 (open-source data analysis project)"
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
LOGOS = ROOT / "data" / "logos"

# Types d'organisations considérés comme des entreprises (P31 direct, pour éviter
# un P279* trop coûteux qui fait expirer le service SPARQL).
COMPANY_TYPES = [
    "wd:Q4830453",  # business
    "wd:Q891723",   # public company
    "wd:Q783794",   # company
    "wd:Q6881511",  # enterprise
    "wd:Q167037",   # corporation
    "wd:Q658255",   # subsidiary
    "wd:Q1589009",  # privately held company
]

QUERY = """
SELECT ?company ?companyLabel ?logo ?sitelinks
       (GROUP_CONCAT(DISTINCT ?industryLabel; SEPARATOR="|") AS ?industries)
       (MIN(YEAR(?inception)) AS ?founded)
       (SAMPLE(?countryLabel) AS ?country)
WHERE {{
  VALUES ?type {{ {types} }}
  ?company wdt:P31 ?type ;
           wdt:P154 ?logo ;
           wikibase:sitelinks ?sitelinks .
  FILTER(?sitelinks >= {min_sitelinks})
  OPTIONAL {{ ?company wdt:P452 ?industry .
             ?industry rdfs:label ?industryLabel . FILTER(LANG(?industryLabel) = "en") }}
  OPTIONAL {{ ?company wdt:P571 ?inception . }}
  OPTIONAL {{ ?company wdt:P17 ?c . ?c rdfs:label ?countryLabel . FILTER(LANG(?countryLabel) = "en") }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en,fr". }}
}}
GROUP BY ?company ?companyLabel ?logo ?sitelinks
ORDER BY DESC(?sitelinks)
LIMIT {limit}
"""


def session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    return s


def fetch_companies(s: requests.Session, min_sitelinks: int, limit: int) -> pd.DataFrame:
    query = QUERY.format(types=" ".join(COMPANY_TYPES), min_sitelinks=min_sitelinks, limit=limit)
    r = s.get(SPARQL_URL, params={"query": query, "format": "json"}, timeout=120)
    r.raise_for_status()
    rows = []
    for b in r.json()["results"]["bindings"]:
        val = lambda k: b.get(k, {}).get("value")  # noqa: E731
        rows.append({
            "qid": val("company").rsplit("/", 1)[-1],
            "name": val("companyLabel"),
            "logo_file": unquote(val("logo").rsplit("/", 1)[-1]),
            "sitelinks": int(val("sitelinks")),
            "industries": val("industries") or "",
            "founded": int(val("founded")) if val("founded") else None,
            "country": val("country"),
        })
    df = pd.DataFrame(rows)
    # Une entreprise peut avoir plusieurs logos : on garde le premier (le plus souvent l'actuel).
    return df.drop_duplicates("qid").reset_index(drop=True)


def logo_url(filename: str, width: int = 256) -> str:
    # Special:FilePath rend les SVG en PNG à la largeur demandée.
    return f"https://commons.wikimedia.org/wiki/Special:FilePath/{quote(filename)}?width={width}"


def download_logos(s: requests.Session, df: pd.DataFrame, pause: float = 0.2) -> pd.Series:
    LOGOS.mkdir(parents=True, exist_ok=True)
    ok = []
    for qid, filename in zip(df["qid"], df["logo_file"]):
        path = LOGOS / f"{qid}.png"
        if path.exists():
            ok.append(True)
            continue
        try:
            r = s.get(logo_url(filename), timeout=60)
            r.raise_for_status()
            path.write_bytes(r.content)
            ok.append(True)
        except requests.RequestException as e:
            print(f"  ! {qid} {filename}: {e}")
            ok.append(False)
        time.sleep(pause)  # politesse envers les serveurs Wikimedia
    return pd.Series(ok, index=df.index)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--min-sitelinks", type=int, default=25,
                   help="notoriété minimale (nb d'articles Wikipédia liés)")
    p.add_argument("--limit", type=int, default=1500)
    p.add_argument("--skip-logos", action="store_true")
    args = p.parse_args()

    s = session()
    df = fetch_companies(s, args.min_sitelinks, args.limit)
    print(f"{len(df)} entreprises récupérées")
    if not args.skip_logos:
        df["logo_downloaded"] = download_logos(s, df)
        print(f"{df['logo_downloaded'].sum()} logos téléchargés")
    RAW.mkdir(parents=True, exist_ok=True)
    df.to_csv(RAW / "companies.csv", index=False)


if __name__ == "__main__":
    main()
