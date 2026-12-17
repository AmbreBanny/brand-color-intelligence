"""Étape 1 — Collecte : entreprises + logos depuis Wikidata / Wikimedia Commons.

Sorties :
  data/raw/companies.csv   une ligne par entreprise
  data/logos/<qid>.png     logo rendu en PNG (330 px de large)

Usage :
  python -m src.collect [--reuse]
"""
from __future__ import annotations

import argparse
import hashlib
import io
import os
import time
from pathlib import Path
from urllib.parse import quote, unquote

import pandas as pd
import requests
from PIL import Image

try:  # cairo n'est pas toujours installé (Windows notamment)
    import cairosvg
except (ImportError, OSError):
    cairosvg = None

SPARQL_URL = "https://query.wikidata.org/sparql"
# Wikimedia bride fortement les robots sans contact : renseigner BCI_CONTACT
# (URL du repo ou e-mail), cf. https://meta.wikimedia.org/wiki/User-Agent_policy
USER_AGENT = "brand-color-intelligence/0.1 ({})".format(
    os.environ.get("BCI_CONTACT", "open-source data analysis project"))
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
LOGOS = ROOT / "data" / "logos"
LOGO_WIDTH = 330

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

# Requête en deux temps : la requête unique (avec libellés et GROUP BY) dépasse
# la limite de 60 s du service SPARQL.
LIST_QUERY = """
SELECT ?company ?logo ?sitelinks WHERE {{
  VALUES ?type {{ {types} }}
  ?company wdt:P31 ?type ;
           wdt:P154 ?logo ;
           wikibase:sitelinks ?sitelinks .
  FILTER(?sitelinks >= {min_sitelinks})
}}
ORDER BY DESC(?sitelinks)
LIMIT {limit}
"""

DETAILS_QUERY = """
SELECT ?company ?companyLabel
       (GROUP_CONCAT(DISTINCT ?industryLabel; SEPARATOR="|") AS ?industries)
       (MIN(YEAR(?inception)) AS ?founded)
       (SAMPLE(?countryLabel) AS ?country)
WHERE {{
  VALUES ?company {{ {qids} }}
  OPTIONAL {{ ?company wdt:P452 ?industry .
             ?industry rdfs:label ?industryLabel . FILTER(LANG(?industryLabel) = "en") }}
  OPTIONAL {{ ?company wdt:P571 ?inception . }}
  OPTIONAL {{ ?company wdt:P17 ?c . ?c rdfs:label ?countryLabel . FILTER(LANG(?countryLabel) = "en") }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en,fr". }}
}}
GROUP BY ?company ?companyLabel
"""
BATCH = 150


def session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    return s


def sparql(s: requests.Session, query: str) -> list[dict]:
    for attempt in range(3):
        r = s.get(SPARQL_URL, params={"query": query, "format": "json"}, timeout=120)
        if r.status_code in (429, 500, 502, 503, 504) and attempt < 2:
            time.sleep(10 * (attempt + 1))
            continue
        r.raise_for_status()
        return [{k: v["value"] for k, v in b.items()} for b in r.json()["results"]["bindings"]]
    raise RuntimeError("unreachable")


def qid(uri: str) -> str:
    return uri.rsplit("/", 1)[-1]


def fetch_companies(s: requests.Session, min_sitelinks: int, limit: int) -> pd.DataFrame:
    rows = sparql(s, LIST_QUERY.format(types=" ".join(COMPANY_TYPES),
                                       min_sitelinks=min_sitelinks, limit=limit))
    base = pd.DataFrame({
        "qid": [qid(r["company"]) for r in rows],
        "logo_file": [unquote(r["logo"].rsplit("/", 1)[-1]) for r in rows],
        "sitelinks": [int(r["sitelinks"]) for r in rows],
    })
    # Une entreprise peut avoir plusieurs logos : on garde le premier.
    base = base.drop_duplicates("qid").reset_index(drop=True)

    details = []
    ids = base["qid"].tolist()
    for i in range(0, len(ids), BATCH):
        chunk = " ".join(f"wd:{q}" for q in ids[i:i + BATCH])
        details += sparql(s, DETAILS_QUERY.format(qids=chunk))
        print(f"  détails {min(i + BATCH, len(ids))}/{len(ids)}")
    det = pd.DataFrame({
        "qid": [qid(r["company"]) for r in details],
        "name": [r.get("companyLabel") for r in details],
        "industries": [r.get("industries", "") for r in details],
        "founded": [int(r["founded"]) if r.get("founded") else None for r in details],
        "country": [r.get("country") for r in details],
    }).astype({"founded": "Int64"})
    df = base.merge(det, on="qid", how="left")
    return df[["qid", "name", "logo_file", "sitelinks", "industries", "founded", "country"]]


def logo_url(filename: str) -> str:
    """URL du logo à télécharger.

    - Avec cairosvg : le fichier original (upload.wikimedia.org, chemin dérivé du MD5
      du nom), les SVG étant rendus localement.
    - Sans cairosvg : pour un SVG, le PNG rendu par Wikimedia (Special:FilePath).
    """
    if filename.lower().endswith(".svg") and cairosvg is None:
        return (f"https://commons.wikimedia.org/wiki/Special:FilePath/"
                f"{quote(filename)}?width={LOGO_WIDTH}")
    name = filename.replace(" ", "_")
    h = hashlib.md5(name.encode()).hexdigest()
    return f"https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{quote(name)}"


def to_png(content: bytes, filename: str, width: int = LOGO_WIDTH) -> bytes:
    if filename.lower().endswith(".svg") and cairosvg is not None:
        return cairosvg.svg2png(bytestring=content, output_width=width)
    img = Image.open(io.BytesIO(content)).convert("RGBA")
    img.thumbnail((width, width * 4))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def get_with_backoff(s: requests.Session, url: str, tries: int = 5) -> requests.Response:
    for attempt in range(tries):
        r = s.get(url, timeout=60)
        if r.status_code == 429 and attempt < tries - 1:
            wait = int(r.headers.get("Retry-After", 0) or 0) or 30 * (attempt + 1)
            print(f"  … limite de débit, pause {wait}s")
            time.sleep(wait)
            continue
        r.raise_for_status()
        return r
    raise RuntimeError("unreachable")


def download_logos(s: requests.Session, df: pd.DataFrame, pause: float = 0.3) -> pd.Series:
    LOGOS.mkdir(parents=True, exist_ok=True)
    ok = []
    for i, (qid, filename) in enumerate(zip(df["qid"], df["logo_file"]), 1):
        path = LOGOS / f"{qid}.png"
        if path.exists():
            ok.append(True)
            continue
        try:
            path.write_bytes(to_png(get_with_backoff(s, logo_url(filename)).content, filename))
            ok.append(True)
        except Exception as e:  # réseau, SVG invalide, image corrompue…
            print(f"  ! {qid} {filename}: {e}")
            ok.append(False)
        if i % 100 == 0:
            print(f"  logos {i}/{len(df)}")
        time.sleep(pause)  # politesse envers les serveurs Wikimedia
    return pd.Series(ok, index=df.index)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--min-sitelinks", type=int, default=15,
                   help="notoriété minimale (nb d'articles Wikipédia liés)")
    p.add_argument("--limit", type=int, default=2500)
    p.add_argument("--skip-logos", action="store_true")
    p.add_argument("--reuse", action="store_true",
                   help="réutiliser data/raw/companies.csv au lieu de réinterroger Wikidata")
    args = p.parse_args()

    s = session()
    out = RAW / "companies.csv"
    RAW.mkdir(parents=True, exist_ok=True)
    if args.reuse and out.exists():
        df = pd.read_csv(out)
    else:
        df = fetch_companies(s, args.min_sitelinks, args.limit)
        df.to_csv(out, index=False)  # sauvegardé avant les logos, en cas d'interruption
    print(f"{len(df)} entreprises")
    if not args.skip_logos:
        df["logo_downloaded"] = download_logos(s, df)
        print(f"{df['logo_downloaded'].sum()} logos téléchargés")
        df.to_csv(out, index=False)


if __name__ == "__main__":
    main()
