"""Regroupement des secteurs Wikidata (très fins, en anglais) en ~12 macro-secteurs."""
from __future__ import annotations

# L'ordre compte : le premier macro-secteur dont un mot-clé apparaît l'emporte.
SECTOR_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("Tech & Télécoms", ("software", "internet", "computer", "information technology", "semiconductor",
                         "telecommunication", "electronics", "video game", "technology", "e-commerce")),
    ("Finance", ("bank", "financial", "insurance", "investment", "asset management", "payment")),
    ("Automobile", ("automotive", "car ", "motor vehicle", "tire", "tyre")),
    ("Transport & Logistique", ("airline", "aviation", "aerospace", "railway", "rail transport", "shipping",
                                "logistics", "transport", "courier", "delivery")),
    ("Énergie & Industrie", ("oil", "petroleum", "natural gas", "energy", "electric", "mining", "chemical",
                             "steel", "industrial", "manufacturing", "engineering", "construction", "utility")),
    ("Santé", ("pharmaceutical", "health", "medical", "biotechnology", "hospital")),
    ("Alimentation & Boissons", ("food", "beverage", "drink", "brewing", "beer", "restaurant", "fast food",
                                 "coffee", "confectionery", "dairy", "agriculture")),
    ("Mode & Luxe", ("fashion", "clothing", "apparel", "luxury", "cosmetic", "jewelry", "footwear", "textile")),
    ("Distribution", ("retail", "supermarket", "department store", "wholesale", "consumer goods")),
    ("Médias & Divertissement", ("media", "entertainment", "film", "television", "broadcasting", "music",
                                 "publishing", "newspaper", "toy", "sport")),
    ("Services", ("consulting", "service", "real estate", "hospitality", "hotel", "tourism", "advertising")),
]
OTHER = "Autre"


def macro_sector(industries: str | float | None) -> str:
    if not isinstance(industries, str) or not industries:
        return OTHER
    text = " " + industries.lower().replace("|", " | ") + " "
    for sector, keywords in SECTOR_KEYWORDS:
        if any(k in text for k in keywords):
            return sector
    return OTHER
