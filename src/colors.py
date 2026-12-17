"""Étape 2 — Extraction des couleurs dominantes de chaque logo.

Pour chaque logo :
  1. on ignore les pixels transparents ;
  2. on détecte un éventuel fond opaque (couleur uniforme sur la bordure) et on l'ignore ;
  3. k-means (k=5) sur les pixels restants -> palette + part de chaque couleur ;
  4. la « couleur de marque » = la couleur chromatique la plus présente (>= 10 % du logo),
     sinon la couleur achromatique dominante (noir / gris / blanc).

Sortie : data/processed/logo_colors.csv
Usage  : python -m src.colors
"""
from __future__ import annotations

import colorsys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from sklearn.cluster import KMeans

ROOT = Path(__file__).resolve().parents[1]
LOGOS = ROOT / "data" / "logos"
OUT = ROOT / "data" / "processed" / "logo_colors.csv"

K = 5
MIN_CHROMATIC_SHARE = 0.10
ACHROMATIC = {"black", "gray", "white"}


def hue_family(rgb: tuple[int, int, int]) -> str:
    """Classe une couleur RGB dans une famille de teinte lisible par un humain."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if l >= 0.92:
        return "white"
    # Un vert ou un bleu très sombre mais saturé reste une couleur (ex. vert Carlsberg).
    if l <= 0.06 or (l <= 0.16 and s <= 0.4):
        return "black"
    if s <= 0.15 or (l >= 0.85 and s <= 0.3):
        return "gray"
    deg = h * 360
    for limit, name in [(15, "red"), (40, "orange"), (65, "yellow"), (165, "green"),
                        (195, "cyan"), (255, "blue"), (290, "purple"), (345, "pink")]:
        if deg < limit:
            return name
    return "red"


def to_hex(rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*(int(round(c)) for c in rgb))


def load_pixels(path: Path, max_side: int = 128) -> np.ndarray:
    """Pixels RGB opaques du logo, fond uniforme retiré. Shape (n, 3)."""
    img = Image.open(path).convert("RGBA")
    img.thumbnail((max_side, max_side))
    arr = np.asarray(img).astype(float)
    rgb, alpha = arr[..., :3], arr[..., 3]

    mask = alpha > 128
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    border_alpha = np.concatenate([alpha[0], alpha[-1], alpha[:, 0], alpha[:, -1]])
    opaque_border = border[border_alpha > 128]
    # Fond opaque : >= 90 % de la bordure à moins de 20 unités de la couleur médiane.
    if len(opaque_border) >= 0.9 * len(border):
        bg = np.median(opaque_border, axis=0)
        if (np.linalg.norm(opaque_border - bg, axis=1) < 20).mean() >= 0.9:
            mask &= np.linalg.norm(rgb - bg, axis=-1) >= 20
    return rgb[mask]


def palette(pixels: np.ndarray, k: int = K, seed: int = 0) -> list[tuple[str, float, str]]:
    """[(hex, part, famille), ...] trié par part décroissante."""
    k = min(k, len(np.unique(pixels, axis=0)))
    km = KMeans(n_clusters=k, n_init=4, random_state=seed).fit(pixels)
    counts = np.bincount(km.labels_, minlength=k) / len(pixels)
    out = [(to_hex(c), float(sh), hue_family(tuple(c))) for c, sh in zip(km.cluster_centers_, counts)]
    return sorted(out, key=lambda t: -t[1])


def brand_color(pal: list[tuple[str, float, str]]) -> tuple[str, str]:
    chromatic = [p for p in pal if p[2] not in ACHROMATIC and p[1] >= MIN_CHROMATIC_SHARE]
    hex_, _, fam = chromatic[0] if chromatic else pal[0]
    return hex_, fam


def hsl(hex_: str) -> tuple[float, float, float]:
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return round(h * 360, 1), round(s, 3), round(l, 3)


def analyse_logo(path: Path) -> dict | None:
    pixels = load_pixels(path)
    if len(pixels) < 20:
        return None
    pal = palette(pixels)
    hex_, fam = brand_color(pal)
    h, s, l = hsl(hex_)
    n_chromatic = len({p[2] for p in pal if p[2] not in ACHROMATIC and p[1] >= 0.05})
    return {
        "qid": path.stem,
        "brand_hex": hex_, "brand_family": fam,
        "hue": h, "saturation": s, "lightness": l,
        "n_colors": n_chromatic,  # nb de familles chromatiques notables (>= 5 %)
        "palette": "|".join(f"{c}:{sh:.2f}" for c, sh, _ in pal),
    }


def main() -> None:
    rows = []
    paths = sorted(LOGOS.glob("*.png"))
    for i, path in enumerate(paths, 1):
        try:
            row = analyse_logo(path)
        except Exception as e:  # fichier corrompu, format inattendu…
            print(f"  ! {path.name}: {e}")
            continue
        if row:
            rows.append(row)
        if i % 100 == 0:
            print(f"{i}/{len(paths)}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT, index=False)
    print(f"{len(rows)} logos analysés -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
