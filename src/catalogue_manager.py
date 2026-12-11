"""Builds, validates and loads the 500-entry product-search catalogue.

IMPORTANT: every entry is a *marketplace search term*, not a verified product
listing. No brands, prices, ratings or product URLs are invented. Links are
plain search URLs on Amazon India and Flipkart.

Run `python -m src.catalogue_manager` (or `python generate_catalogue.py`) to
regenerate data/products.csv.
"""
from pathlib import Path
from urllib.parse import quote_plus

import pandas as pd

from src.database import DATA_DIR
from src.requirement_parser import (BAGS, SHOES, CLOTHING, WATCHES, ELECTRONICS, HOME,
                                    CATEGORY_NAMES)

PRODUCTS_CSV = DATA_DIR / "products.csv"
AMAZON_SEARCH_URL = "https://www.amazon.in/s?k="
FLIPKART_SEARCH_URL = "https://www.flipkart.com/search?q="
LINK_TYPE = "marketplace_search"
PRICE_STATUS = "Check retailer for current price"

CATALOGUE_COLUMNS = [
    "product_id", "product_name", "category", "subcategory", "brand", "colour", "material",
    "texture", "style", "size", "intended_use", "search_keywords", "amazon_url",
    "flipkart_url", "link_type", "price_status",
]

EXPECTED_COUNTS = {BAGS: 100, SHOES: 100, CLOTHING: 100, WATCHES: 75, ELECTRONICS: 75, HOME: 50}

# Which textures make sense for which material (keeps entries realistic).
MATERIAL_TEXTURES = {
    "leather": ["smooth", "quilted", "textured", "glossy", "studded"],
    "faux leather": ["smooth", "glossy", "quilted", "matte", "studded"],
    "canvas": ["woven", "textured", "matte"],
    "nylon": ["smooth", "quilted", "matte"],
    "jute": ["woven", "textured"],
    "faux fur": ["furry", "furry", "soft"],
    "velvet": ["soft", "smooth"],
    "polyester": ["smooth", "quilted", "matte", "printed"],
    "silk": ["smooth", "glossy", "printed"],
    "suede": ["soft", "matte"],
    "mesh": ["woven", "textured"],
    "rubber": ["smooth", "matte", "textured"],
    "cotton": ["soft", "printed", "plain", "ribbed"],
    "linen": ["textured", "plain", "soft"],
    "denim": ["textured", "smooth"],
    "wool": ["soft", "ribbed", "textured"],
    "fleece": ["furry", "soft"],
    "plastic": ["glossy", "matte", "smooth"],
    "metal": ["glossy", "matte", "textured"],
    "aluminium": ["matte", "smooth"],
    "glass": ["glossy", "smooth"],
    "ceramic": ["glossy", "matte", "smooth"],
    "wood": ["textured", "smooth", "matte"],
    "stainless steel": ["glossy", "matte", "smooth"],
    "silicone": ["soft", "matte", "smooth"],
    "fabric": ["woven", "soft", "textured"],
}

COLOURS_FASHION = ["black", "brown", "tan", "beige", "white", "red", "pink", "blue", "green",
                   "grey", "maroon", "navy", "yellow", "cream"]
COLOURS_WATCH = ["black", "brown", "silver", "gold", "blue", "white", "grey", "green", "navy",
                 "red", "pink", "tan", "beige", "yellow"]
COLOURS_TECH = ["black", "white", "grey", "silver", "blue", "red", "pink", "green", "navy", "beige"]
COLOURS_HOME = ["white", "beige", "cream", "brown", "grey", "green", "blue", "pink", "black",
                "yellow", "red", "navy", "maroon", "tan"]

DEFAULT_USES_CLOTHING = ["daily", "office", "party", "college", "travel"]

SPECS = [
    {"category": BAGS, "prefix": "BAG", "count": 100, "colours": COLOURS_FASHION,
     "styles": ["stylish", "minimalist", "vintage", "trendy", "elegant", "classic", "casual",
                "formal", "bohemian"],
     "sizes": ["compact", "medium", "spacious", "bulky", "lightweight"],
     "uses": ["office", "travel", "college", "party", "daily", "wedding"],
     "subcategories": {
         "handbag": {"materials": ["faux fur", "leather", "faux leather", "canvas", "faux fur", "velvet", "jute"]},
         "tote bag": {"materials": ["canvas", "jute", "leather", "faux leather", "nylon"]},
         "sling bag": {"materials": ["nylon", "leather", "faux leather", "canvas", "polyester"]},
         "backpack": {"materials": ["nylon", "polyester", "canvas", "leather", "faux leather"]},
         "clutch": {"materials": ["velvet", "faux leather", "leather", "faux fur", "silk"]},
         "laptop bag": {"materials": ["nylon", "polyester", "leather", "canvas", "faux leather"]},
         "duffel bag": {"materials": ["nylon", "canvas", "polyester", "leather"]},
         "shoulder bag": {"materials": ["leather", "faux leather", "canvas", "faux fur", "suede"]},
     }},
    {"category": SHOES, "prefix": "SHO", "count": 100, "colours": COLOURS_FASHION,
     "styles": ["casual", "formal", "sporty", "trendy", "classic", "ethnic", "stylish", "minimalist"],
     "sizes": ["lightweight", "medium", "bulky"],
     "uses": ["daily", "office", "party", "outdoor", "wedding"],
     "subcategories": {
         "sneakers": {"materials": ["mesh", "canvas", "leather", "faux leather", "rubber"],
                      "uses": ["daily", "college", "travel", "outdoor"]},
         "running shoes": {"materials": ["mesh", "rubber", "polyester"],
                           "uses": ["running", "gym", "daily"], "styles": ["sporty", "casual", "trendy", "minimalist"]},
         "sandals": {"materials": ["leather", "faux leather", "rubber", "jute"],
                     "uses": ["daily", "travel", "outdoor", "college"]},
         "heels": {"materials": ["faux leather", "leather", "velvet", "suede", "silk"],
                   "uses": ["party", "office", "wedding", "festive"], "styles": ["stylish", "elegant", "formal", "classic", "trendy"]},
         "flats": {"materials": ["faux leather", "leather", "canvas", "suede", "velvet"],
                   "uses": ["daily", "office", "college", "party"]},
         "boots": {"materials": ["leather", "suede", "faux leather", "faux fur"],
                   "uses": ["outdoor", "daily", "party", "travel"]},
         "loafers": {"materials": ["leather", "suede", "faux leather", "canvas"],
                     "uses": ["office", "daily", "party", "wedding"], "styles": ["formal", "classic", "casual", "stylish"]},
         "slippers": {"materials": ["rubber", "faux fur", "cotton", "silicone"],
                      "uses": ["home", "daily", "outdoor"], "styles": ["casual", "minimalist", "trendy"]},
     }},
    {"category": CLOTHING, "prefix": "CLO", "count": 100, "colours": COLOURS_FASHION,
     "styles": ["casual", "formal", "ethnic", "trendy", "classic", "sporty", "elegant", "bohemian", "minimalist"],
     "sizes": ["lightweight", "medium", "bulky"], "uses": DEFAULT_USES_CLOTHING,
     "subcategories": {
         "t-shirt": {"materials": ["cotton", "polyester", "linen"]},
         "shirt": {"materials": ["cotton", "linen", "polyester", "silk"]},
         "kurti": {"materials": ["cotton", "linen", "silk", "polyester"],
                   "styles": ["ethnic", "elegant", "casual", "classic", "trendy"], "uses": ["daily", "office", "festive", "wedding"]},
         "jeans": {"materials": ["denim"]},
         "dress": {"materials": ["cotton", "silk", "velvet", "polyester", "linen"],
                   "uses": ["party", "daily", "wedding", "office"]},
         "hoodie": {"materials": ["cotton", "fleece", "polyester", "wool"],
                    "uses": ["college", "daily", "travel", "outdoor", "gym"], "styles": ["casual", "sporty", "trendy", "minimalist"]},
         "jacket": {"materials": ["leather", "faux leather", "denim", "wool", "fleece", "nylon", "faux fur"],
                    "uses": ["outdoor", "travel", "daily", "party"]},
         "saree": {"materials": ["silk", "cotton", "polyester", "linen"],
                   "styles": ["ethnic", "elegant", "classic", "bohemian"], "uses": ["wedding", "festive", "party", "daily", "office"]},
         "track pants": {"materials": ["cotton", "polyester", "fleece"],
                         "uses": ["gym", "running", "daily", "travel"], "styles": ["sporty", "casual", "minimalist", "trendy"]},
         "skirt": {"materials": ["cotton", "denim", "faux leather", "velvet", "polyester"],
                   "uses": ["party", "daily", "college", "office"]},
     }},
    {"category": WATCHES, "prefix": "WAT", "count": 75, "colours": COLOURS_WATCH,
     "styles": ["classic", "sporty", "minimalist", "elegant", "premium", "vintage", "stylish", "casual", "formal"],
     "sizes": ["compact", "medium", "bulky"], "uses": ["daily", "office", "party", "wedding", "gifting"],
     "subcategories": {
         "analog watch": {"materials": ["stainless steel", "leather", "metal", "faux leather"]},
         "digital watch": {"materials": ["silicone", "plastic", "rubber"], "uses": ["gym", "running", "daily", "outdoor"],
                           "styles": ["sporty", "casual", "rugged", "minimalist", "trendy"]},
         "smart watch": {"materials": ["silicone", "metal", "aluminium", "rubber"], "uses": ["gym", "daily", "office", "running"],
                         "styles": ["sporty", "premium", "minimalist", "trendy", "modern"]},
         "sunglasses": {"materials": ["plastic", "metal"], "uses": ["daily", "travel", "outdoor", "party"]},
         "belt": {"materials": ["leather", "faux leather", "canvas"], "uses": ["office", "daily", "party", "wedding"]},
         "wallet": {"materials": ["leather", "faux leather", "canvas", "suede"], "uses": ["daily", "office", "gifting", "travel"]},
         "scarf": {"materials": ["silk", "wool", "cotton", "polyester"], "uses": ["daily", "travel", "party", "gifting"]},
         "cap": {"materials": ["cotton", "canvas", "polyester", "wool"], "uses": ["daily", "outdoor", "gym", "travel"],
                 "styles": ["casual", "sporty", "trendy", "classic", "minimalist"]},
         "bracelet": {"materials": ["metal", "leather", "silicone", "stainless steel"], "uses": ["daily", "party", "wedding", "gifting"]},
     }},
    {"category": ELECTRONICS, "prefix": "ELE", "count": 75, "colours": COLOURS_TECH,
     "styles": ["premium", "minimalist", "portable", "trendy", "rugged"],
     "sizes": ["compact", "medium", "lightweight"], "uses": ["office", "travel", "daily", "gaming", "gym", "home"],
     "subcategories": {
         "wireless earbuds": {"materials": ["plastic", "silicone"], "styles": ["wireless", "premium", "minimalist", "sporty", "trendy", "portable"],
                              "uses": ["gym", "travel", "daily", "office", "gaming"]},
         "headphones": {"materials": ["plastic", "faux leather", "metal", "silicone"], "styles": ["wireless", "wired", "premium", "minimalist", "sporty", "rugged"],
                        "uses": ["gaming", "office", "travel", "daily"]},
         "bluetooth speaker": {"materials": ["plastic", "fabric", "rubber", "metal"], "styles": ["portable", "rugged", "premium", "minimalist", "trendy", "wireless"],
                               "uses": ["home", "outdoor", "travel", "party"]},
         "power bank": {"materials": ["plastic", "aluminium", "metal"], "styles": ["portable", "premium", "rugged", "minimalist", "trendy"],
                        "uses": ["travel", "daily", "office", "outdoor"]},
         "phone case": {"materials": ["silicone", "plastic", "faux leather", "rubber"], "styles": ["trendy", "rugged", "minimalist", "premium", "elegant", "stylish"],
                        "uses": ["daily", "travel", "gifting"]},
         "keyboard": {"materials": ["plastic", "aluminium"], "styles": ["wireless", "wired", "premium", "minimalist", "portable", "rugged"],
                      "uses": ["gaming", "office", "home"]},
         "mouse": {"materials": ["plastic", "rubber", "aluminium"], "styles": ["wireless", "wired", "minimalist", "premium", "portable", "sporty"],
                   "uses": ["gaming", "office", "home", "travel"]},
         "laptop stand": {"materials": ["aluminium", "metal", "wood", "plastic"], "styles": ["portable", "minimalist", "premium", "modern", "rugged"],
                          "uses": ["office", "home", "travel"]},
         "webcam": {"materials": ["plastic", "metal"], "styles": ["premium", "minimalist", "portable", "modern", "wired"],
                    "uses": ["office", "home", "gaming"]},
         "smart bulb": {"materials": ["plastic", "glass"], "styles": ["modern", "minimalist", "wireless", "trendy", "premium"],
                        "uses": ["home", "gifting", "daily"]},
     }},
    {"category": HOME, "prefix": "HOM", "count": 50, "colours": COLOURS_HOME,
     "styles": ["minimalist", "vintage", "bohemian", "elegant", "classic", "ethnic", "modern", "rustic", "trendy"],
     "sizes": ["compact", "medium", "spacious"], "uses": ["home", "gifting", "festive", "daily"],
     "subcategories": {
         "cushion cover": {"materials": ["cotton", "velvet", "faux fur", "linen", "polyester"]},
         "table lamp": {"materials": ["metal", "wood", "ceramic", "glass"]},
         "wall clock": {"materials": ["wood", "metal", "plastic", "glass"]},
         "curtains": {"materials": ["cotton", "linen", "polyester", "velvet", "silk"]},
         "bedsheet": {"materials": ["cotton", "linen", "polyester", "silk"]},
         "vase": {"materials": ["ceramic", "glass", "metal", "wood"]},
         "bath towel": {"materials": ["cotton"]},
         "storage basket": {"materials": ["jute", "cotton", "metal", "wood", "plastic"]},
         "rug": {"materials": ["wool", "cotton", "jute", "faux fur", "polyester"]},
         "photo frame": {"materials": ["wood", "metal", "glass", "plastic"]},
     }},
]


def build_search_url(base_url: str, term: str) -> str:
    """Append a properly URL-encoded search term to a marketplace search URL."""
    return base_url + quote_plus(term)


def _build_name(style, colour, texture, material, subcategory):
    """Readable search term, skipping words that would be redundant."""
    parts = []
    if style not in subcategory.split():
        parts.append(style)
    parts.append(colour)
    skip_texture = texture in ("plain", "smooth") or (texture == "furry" and "fur" in material)
    if not skip_texture:
        parts.append(texture)
    parts.append(material)
    parts.append(subcategory)
    return " ".join(parts)


def _generate_category(spec):
    subs = list(spec["subcategories"].items())
    n = len(subs)
    counters = [0] * n
    names, rows = set(), []
    i = guard = 0
    while len(rows) < spec["count"]:
        guard += 1
        if guard > spec["count"] * 60:
            raise RuntimeError(f"Could not generate enough unique entries for {spec['category']}")
        si = i % n
        i += 1
        sub, info = subs[si]
        k = counters[si]
        counters[si] += 1
        mats = info["materials"]
        material = mats[k % len(mats)]
        textures = MATERIAL_TEXTURES[material]
        texture = textures[(k // len(mats)) % len(textures)]
        colours = spec["colours"]
        colour = colours[(k * 3 + si * 2) % len(colours)]
        styles = info.get("styles", spec["styles"])
        style = styles[(k * 5 + si) % len(styles)]
        sizes = info.get("sizes", spec["sizes"])
        size = sizes[(k + si) % len(sizes)]
        uses = info.get("uses", spec["uses"])
        use = uses[(k * 2 + si) % len(uses)]
        name = _build_name(style, colour, texture, material, sub)
        if name in names:
            continue
        names.add(name)
        pid = f"{spec['prefix']}-{len(rows) + 1:03d}"
        keywords = "; ".join(dict.fromkeys([name, sub, colour, material, texture, style, size, use,
                                            spec["category"].lower()]))
        rows.append({
            "product_id": pid, "product_name": name, "category": spec["category"],
            "subcategory": sub, "brand": "", "colour": colour, "material": material,
            "texture": texture, "style": style, "size": size, "intended_use": use,
            "search_keywords": keywords,
            "amazon_url": build_search_url(AMAZON_SEARCH_URL, name),
            "flipkart_url": build_search_url(FLIPKART_SEARCH_URL, name),
            "link_type": LINK_TYPE, "price_status": PRICE_STATUS,
        })
    return rows


def build_catalogue() -> pd.DataFrame:
    """Generate the full 500-entry catalogue deterministically."""
    rows = []
    for spec in SPECS:
        rows.extend(_generate_category(spec))
    return pd.DataFrame(rows, columns=CATALOGUE_COLUMNS)


def validate_catalogue(df: pd.DataFrame):
    """Return a list of problems (empty list = catalogue is valid)."""
    problems = []
    missing = [c for c in CATALOGUE_COLUMNS if c not in df.columns]
    if missing:
        return [f"Missing columns: {missing}"]
    if len(df) != 500:
        problems.append(f"Expected 500 rows, found {len(df)}")
    if df["product_id"].duplicated().any():
        problems.append("Duplicate product IDs found")
    if df["product_name"].duplicated().any():
        problems.append("Duplicate product names found")
    counts = df["category"].value_counts().to_dict()
    for cat, expected in EXPECTED_COUNTS.items():
        if counts.get(cat, 0) != expected:
            problems.append(f"{cat}: expected {expected}, found {counts.get(cat, 0)}")
    return problems


def save_catalogue(df: pd.DataFrame, path=PRODUCTS_CSV):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8")


def load_catalogue(path=PRODUCTS_CSV, auto_generate=True) -> pd.DataFrame:
    """Load products.csv. Generates it if missing; returns an empty frame on failure."""
    path = Path(path)
    try:
        if not path.exists():
            if not auto_generate:
                return pd.DataFrame(columns=CATALOGUE_COLUMNS)
            save_catalogue(build_catalogue(), path)
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        for col in CATALOGUE_COLUMNS:
            if col not in df.columns:
                df[col] = ""
        return df[CATALOGUE_COLUMNS]
    except Exception:
        return pd.DataFrame(columns=CATALOGUE_COLUMNS)


def main():
    df = build_catalogue()
    problems = validate_catalogue(df)
    if problems:
        raise SystemExit("Catalogue validation failed: " + "; ".join(problems))
    save_catalogue(df)
    print(f"Wrote {len(df)} entries to {PRODUCTS_CSV}")
    print(df["category"].value_counts().to_string())


if __name__ == "__main__":
    main()
