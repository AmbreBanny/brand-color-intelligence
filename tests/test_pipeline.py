import numpy as np
import pandas as pd
from PIL import Image

from src.analyze import sector_test
from src.colors import analyse_logo, hue_family
from src.sectors import macro_sector


def make_logo(path, fg, bg=None, size=100):
    """Carré de couleur fg (40 % de la surface) sur fond bg, ou transparent."""
    img = Image.new("RGBA", (size, size), (*bg, 255) if bg else (0, 0, 0, 0))
    arr = np.array(img)
    arr[20:80, 20:80] = (*fg, 255)
    Image.fromarray(arr).save(path)
    return path


def test_hue_family():
    assert hue_family((0, 82, 204)) == "blue"
    assert hue_family((230, 30, 40)) == "red"
    assert hue_family((255, 255, 255)) == "white"
    assert hue_family((10, 10, 10)) == "black"
    assert hue_family((128, 128, 128)) == "gray"
    assert hue_family((30, 180, 60)) == "green"
    assert hue_family((0, 50, 30)) == "green"    # vert très sombre mais saturé
    assert hue_family((32, 32, 31)) == "black"   # noir adouci


def test_transparent_logo(tmp_path):
    row = analyse_logo(make_logo(tmp_path / "Q1.png", (0, 82, 204)))
    assert row["brand_family"] == "blue"
    assert row["qid"] == "Q1"


def test_opaque_white_background_is_ignored(tmp_path):
    row = analyse_logo(make_logo(tmp_path / "Q2.png", (230, 30, 40), bg=(255, 255, 255)))
    assert row["brand_family"] == "red"
    # Le fond blanc ne doit pas apparaître dans la palette.
    assert "#ffffff" not in row["palette"]


def test_black_logo_stays_black(tmp_path):
    row = analyse_logo(make_logo(tmp_path / "Q3.png", (5, 5, 5)))
    assert row["brand_family"] == "black"


def test_macro_sector():
    assert macro_sector("software industry|internet") == "Tech & Télécoms"
    assert macro_sector("banking") == "Finance"
    assert macro_sector("") == "Autre"
    assert macro_sector(float("nan")) == "Autre"


def test_sector_test_detects_association():
    rng = np.random.default_rng(0)
    rows = []
    for sector, fav in [("Tech & Télécoms", "blue"), ("Alimentation & Boissons", "red"), ("Finance", "green")]:
        for i in range(60):
            fam = fav if rng.random() < 0.7 else rng.choice(["blue", "red", "green"])
            rows.append({"qid": f"{sector}{i}", "sector": sector, "brand_family": fam})
    resid, stats = sector_test(pd.DataFrame(rows))
    assert stats["p_value"] < 0.001
    assert resid.loc["Tech & Télécoms", "blue"] > 2
