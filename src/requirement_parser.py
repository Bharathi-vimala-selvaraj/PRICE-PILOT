"""Rule-based natural-language requirement parser.

Turns a sentence such as
    "I want a stylish furry handbag. I don't want brown. My budget is ₹1,000."
into a ParsedRequirements object that keeps WANTED and EXCLUDED attributes apart.

How negation works (explainable, no ML):
  1. Text is normalised (lower-case, contractions expanded: "don't" -> "do not").
  2. The budget is pulled out with regular expressions and removed from the text.
  3. Words are scanned left to right. A negation cue ("not", "no", "avoid",
     "without", "except", ...) switches on "negating" mode. Everything recognised
     while negating mode is on goes into the EXCLUDED lists.
  4. Negating mode switches off at punctuation or at words like "but"/"however".
  5. At the end, anything that is both wanted and excluded is removed from the
     wanted list, so an excluded attribute can never be a positive preference.
"""
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

# ----------------------------------------------------------------------------
# Vocabulary (canonical value -> list of phrases a user might type)
# ----------------------------------------------------------------------------
BAGS = "Bags and handbags"
SHOES = "Shoes and footwear"
CLOTHING = "Clothing"
WATCHES = "Watches and accessories"
ELECTRONICS = "Electronics"
HOME = "Home and lifestyle"
CATEGORY_NAMES = [BAGS, SHOES, CLOTHING, WATCHES, ELECTRONICS, HOME]

ATTRIBUTE_GROUPS = ["colour", "material", "texture", "style", "size", "use"]

COLOUR_SYNONYMS = {
    "black": ["black"],
    "brown": ["brown", "chocolate brown", "dark brown"],
    "tan": ["tan", "camel"],
    "beige": ["beige"],
    "white": ["white"],
    "cream": ["cream", "ivory", "off white"],
    "red": ["red", "crimson"],
    "pink": ["pink"],
    "blue": ["blue", "sky blue"],
    "navy": ["navy", "navy blue"],
    "green": ["green", "olive"],
    "grey": ["grey", "gray", "charcoal"],
    "maroon": ["maroon", "burgundy"],
    "yellow": ["yellow", "mustard"],
    "silver": ["silver"],
    "gold": ["gold", "golden"],
    "purple": ["purple", "violet", "lavender"],
    "orange": ["orange"],
}

MATERIAL_SYNONYMS = {
    "leather": ["leather", "genuine leather", "real leather"],
    "faux leather": ["faux leather", "pu leather", "vegan leather", "synthetic leather",
                     "artificial leather", "leatherette"],
    "canvas": ["canvas"],
    "nylon": ["nylon"],
    "jute": ["jute", "burlap"],
    "faux fur": ["faux fur", "fake fur", "artificial fur"],
    "velvet": ["velvet"],
    "polyester": ["polyester"],
    "silk": ["silk"],
    "suede": ["suede"],
    "mesh": ["mesh"],
    "rubber": ["rubber"],
    "cotton": ["cotton"],
    "linen": ["linen"],
    "denim": ["denim"],
    "wool": ["wool", "woollen", "woolen"],
    "fleece": ["fleece"],
    "plastic": ["plastic"],
    "metal": ["metal", "metallic"],
    "aluminium": ["aluminium", "aluminum"],
    "glass": ["glass"],
    "ceramic": ["ceramic"],
    "wood": ["wood", "wooden"],
    "stainless steel": ["stainless steel", "steel"],
    "silicone": ["silicone"],
    "fabric": ["fabric", "cloth"],
}

TEXTURE_SYNONYMS = {
    "furry": ["furry", "fur", "fluffy", "fuzzy", "plush", "hairy"],
    "smooth": ["smooth", "sleek"],
    "quilted": ["quilted", "padded"],
    "woven": ["woven", "braided"],
    "textured": ["textured", "embossed"],
    "glossy": ["glossy", "shiny"],
    "matte": ["matte"],
    "studded": ["studded", "spiked"],
    "ribbed": ["ribbed"],
    "soft": ["soft", "cozy", "cosy"],
    "printed": ["printed", "patterned", "floral"],
    "plain": ["plain", "solid"],
}

STYLE_SYNONYMS = {
    "stylish": ["stylish", "chic", "fashionable", "trendsetting"],
    "minimalist": ["minimalist", "minimal", "simple"],
    "vintage": ["vintage", "retro"],
    "trendy": ["trendy", "trending"],
    "elegant": ["elegant", "classy", "graceful"],
    "classic": ["classic", "timeless"],
    "ethnic": ["ethnic", "traditional", "indian"],
    "sporty": ["sporty", "athletic"],
    "premium": ["premium", "luxury", "luxurious", "high end"],
    "casual": ["casual"],
    "formal": ["formal"],
    "bohemian": ["bohemian", "boho"],
    "wireless": ["wireless", "bluetooth", "cordless"],
    "wired": ["wired"],
    "portable": ["portable", "travel friendly"],
    "rugged": ["rugged", "tough", "heavy duty"],
    "modern": ["modern", "contemporary"],
    "rustic": ["rustic", "farmhouse"],
}

SIZE_SYNONYMS = {
    "compact": ["compact", "small", "mini", "tiny", "slim"],
    "medium": ["medium", "mid size"],
    "spacious": ["spacious", "large", "big", "roomy", "huge"],
    "bulky": ["bulky", "heavy", "oversized", "chunky"],
    "lightweight": ["lightweight", "light weight"],
}

USE_SYNONYMS = {
    "office": ["office", "work", "workwear", "professional"],
    "travel": ["travel", "trip", "vacation", "holiday"],
    "college": ["college", "university", "school", "campus"],
    "party": ["party", "evening", "clubbing"],
    "daily": ["daily", "everyday", "day to day"],
    "wedding": ["wedding", "bridal"],
    "festive": ["festive", "festival", "diwali"],
    "gym": ["gym", "workout", "fitness"],
    "outdoor": ["outdoor", "hiking", "trekking"],
    "running": ["running", "jogging"],
    "gaming": ["gaming", "gamer"],
    "home": ["home use", "for home"],
    "gifting": ["gift", "gifting", "present"],
}

GROUP_SYNONYMS = {
    "colour": COLOUR_SYNONYMS,
    "material": MATERIAL_SYNONYMS,
    "texture": TEXTURE_SYNONYMS,
    "style": STYLE_SYNONYMS,
    "size": SIZE_SYNONYMS,
    "use": USE_SYNONYMS,
}

# Public list of canonical values per group (used by the UI and by tests).
VOCABULARY: Dict[str, List[str]] = {g: sorted(GROUP_SYNONYMS[g]) for g in ATTRIBUTE_GROUPS}

# (category, subcategory, phrases). Generic category words use subcategory None.
PRODUCT_TYPES: List[Tuple[str, Optional[str], List[str]]] = [
    (BAGS, "handbag", ["handbag", "handbags", "hand bag", "hand bags", "purse", "purses", "ladies bag"]),
    (BAGS, "tote bag", ["tote", "totes", "tote bag", "tote bags"]),
    (BAGS, "sling bag", ["sling", "sling bag", "sling bags", "crossbody", "cross body bag"]),
    (BAGS, "backpack", ["backpack", "backpacks", "rucksack", "bagpack"]),
    (BAGS, "clutch", ["clutch", "clutches"]),
    (BAGS, "laptop bag", ["laptop bag", "laptop bags", "laptop sleeve"]),
    (BAGS, "duffel bag", ["duffel bag", "duffle bag", "duffel", "duffle", "gym bag"]),
    (BAGS, "shoulder bag", ["shoulder bag", "shoulder bags"]),
    (BAGS, None, ["bag", "bags"]),
    (SHOES, "sneakers", ["sneaker", "sneakers"]),
    (SHOES, "running shoes", ["running shoes", "running shoe", "jogging shoes"]),
    (SHOES, "sandals", ["sandal", "sandals"]),
    (SHOES, "heels", ["heel", "heels", "high heels", "stilettos"]),
    (SHOES, "flats", ["flats", "ballet flats", "ballerinas"]),
    (SHOES, "boots", ["boot", "boots"]),
    (SHOES, "loafers", ["loafer", "loafers"]),
    (SHOES, "slippers", ["slipper", "slippers", "flip flops", "flip flop"]),
    (SHOES, None, ["shoe", "shoes", "footwear"]),
    (CLOTHING, "t-shirt", ["t shirt", "t shirts", "tshirt", "tshirts", "tee", "tees"]),
    (CLOTHING, "shirt", ["shirt", "shirts"]),
    (CLOTHING, "kurti", ["kurti", "kurtis", "kurta", "kurtas"]),
    (CLOTHING, "jeans", ["jeans"]),
    (CLOTHING, "dress", ["dress", "dresses", "gown", "gowns"]),
    (CLOTHING, "hoodie", ["hoodie", "hoodies", "sweatshirt", "sweatshirts"]),
    (CLOTHING, "jacket", ["jacket", "jackets", "coat", "coats"]),
    (CLOTHING, "saree", ["saree", "sarees", "sari", "saris"]),
    (CLOTHING, "track pants", ["track pants", "trackpants", "joggers", "track pant"]),
    (CLOTHING, "skirt", ["skirt", "skirts"]),
    (CLOTHING, None, ["clothes", "clothing", "apparel", "outfit", "outfits"]),
    (WATCHES, "analog watch", ["analog watch", "analogue watch", "analog watches"]),
    (WATCHES, "digital watch", ["digital watch", "digital watches"]),
    (WATCHES, "smart watch", ["smart watch", "smartwatch", "smart watches", "smartwatches"]),
    (WATCHES, "sunglasses", ["sunglasses", "shades"]),
    (WATCHES, "belt", ["belt", "belts"]),
    (WATCHES, "wallet", ["wallet", "wallets"]),
    (WATCHES, "scarf", ["scarf", "scarves", "stole", "stoles"]),
    (WATCHES, "cap", ["cap", "caps", "hat", "hats"]),
    (WATCHES, "bracelet", ["bracelet", "bracelets"]),
    (WATCHES, None, ["watch", "watches", "wrist watch", "accessories", "accessory"]),
    (ELECTRONICS, "wireless earbuds", ["earbuds", "earbud", "earphones", "earphone", "tws"]),
    (ELECTRONICS, "headphones", ["headphones", "headphone", "headset", "headsets"]),
    (ELECTRONICS, "bluetooth speaker", ["bluetooth speaker", "bluetooth speakers", "speaker", "speakers"]),
    (ELECTRONICS, "power bank", ["power bank", "powerbank", "power banks"]),
    (ELECTRONICS, "phone case", ["phone case", "phone cases", "phone cover", "mobile cover", "back cover"]),
    (ELECTRONICS, "keyboard", ["keyboard", "keyboards"]),
    (ELECTRONICS, "mouse", ["mouse", "mice"]),
    (ELECTRONICS, "laptop stand", ["laptop stand", "laptop stands"]),
    (ELECTRONICS, "webcam", ["webcam", "webcams"]),
    (ELECTRONICS, "smart bulb", ["smart bulb", "smart bulbs", "smart light"]),
    (ELECTRONICS, None, ["electronics", "electronic", "gadget", "gadgets"]),
    (HOME, "cushion cover", ["cushion cover", "cushion covers", "cushion", "cushions"]),
    (HOME, "table lamp", ["table lamp", "table lamps", "lamp", "lamps"]),
    (HOME, "wall clock", ["wall clock", "wall clocks", "clock", "clocks"]),
    (HOME, "curtains", ["curtain", "curtains"]),
    (HOME, "bedsheet", ["bedsheet", "bedsheets", "bed sheet", "bed sheets"]),
    (HOME, "vase", ["vase", "vases"]),
    (HOME, "bath towel", ["bath towel", "bath towels", "towel", "towels"]),
    (HOME, "storage basket", ["storage basket", "storage baskets", "basket", "baskets"]),
    (HOME, "rug", ["rug", "rugs", "carpet", "carpets"]),
    (HOME, "photo frame", ["photo frame", "photo frames", "frame", "frames"]),
    (HOME, None, ["home decor", "decor", "lifestyle", "home and lifestyle"]),
]

SUBCATEGORIES: Dict[str, List[str]] = {c: [] for c in CATEGORY_NAMES}
for _cat, _sub, _phrases in PRODUCT_TYPES:
    if _sub and _sub not in SUBCATEGORIES[_cat]:
        SUBCATEGORIES[_cat].append(_sub)
SUBCATEGORY_TO_CATEGORY = {s: c for c, subs in SUBCATEGORIES.items() for s in subs}

PRICE_SYNONYMS = {
    "expensive": ["expensive", "costly", "pricey", "overpriced"],
    "cheap": ["cheap", "affordable", "inexpensive", "budget friendly", "low cost"],
}

# ----------------------------------------------------------------------------
# Lexicon: phrase -> (kind, value)
# ----------------------------------------------------------------------------
def _build_lexicon():
    lex = {}
    for group, table in GROUP_SYNONYMS.items():
        for canonical, phrases in table.items():
            for phrase in phrases:
                lex[phrase] = (group, canonical)
    for category, sub, phrases in PRODUCT_TYPES:
        for phrase in phrases:
            lex[phrase] = ("product", (category, sub))
    for canonical, phrases in PRICE_SYNONYMS.items():
        for phrase in phrases:
            lex[phrase] = ("price", canonical)
    return lex


LEXICON = _build_lexicon()
MAX_PHRASE_WORDS = max(len(p.split()) for p in LEXICON)

NEGATION_CUES = {"not", "no", "never", "avoid", "avoiding", "without", "exclude",
                 "excluding", "except", "hate", "dislike", "nor", "neither", "skip"}
BOUNDARIES = {",", ".", ";", ":", "!", "?", "but", "however", "although", "though",
              "also", "instead"}
POSITIVE_CUES = {"want", "need", "prefer", "looking", "love", "wish", "require",
                 "searching", "seeking", "interested", "show", "find", "get"}
STOPWORDS = {
    "i", "a", "an", "the", "and", "or", "of", "for", "to", "in", "on", "at", "is", "are",
    "be", "it", "my", "me", "we", "you", "your", "that", "this", "these", "those", "with",
    "some", "any", "anything", "something", "one", "ones", "too", "very", "much", "more",
    "really", "so", "do", "does", "did", "have", "has", "am", "m", "d", "ll", "s", "t",
    "would", "should", "could", "can", "will", "like", "looking", "want", "need", "prefer",
    "love", "please", "good", "best", "nice", "buy", "budget", "price", "rs", "inr", "rupees",
    "under", "below", "above", "over", "than", "less", "max", "maximum", "min", "minimum",
    "around", "within", "colour", "color", "type", "kind", "pair", "set", "item", "product",
    "but", "also", "just", "only", "if", "as", "from", "by", "up", "upto", "its", "i'd", "ill",
}

# ----------------------------------------------------------------------------
# Data structure returned by the parser
# ----------------------------------------------------------------------------
@dataclass
class ParsedRequirements:
    original_query: str = ""
    category: Optional[str] = None
    subcategory: Optional[str] = None
    desired: Dict[str, List[str]] = field(default_factory=dict)
    excluded: Dict[str, List[str]] = field(default_factory=dict)
    excluded_subcategories: List[str] = field(default_factory=list)
    budget_max: Optional[float] = None
    budget_min: Optional[float] = None
    value_priority: bool = False  # user hinted they care about price ("not too expensive")
    unrecognised: List[str] = field(default_factory=list)

    def desired_pairs(self):
        return [(g, v) for g in ATTRIBUTE_GROUPS for v in self.desired.get(g, [])]

    def excluded_pairs(self):
        return [(g, v) for g in ATTRIBUTE_GROUPS for v in self.excluded.get(g, [])]

    def has_attribute_requirements(self):
        return bool(self.desired_pairs())

    def to_dict(self):
        return {
            "category": self.category,
            "subcategory": self.subcategory,
            "desired": {g: v for g, v in self.desired.items() if v},
            "excluded": {g: v for g, v in self.excluded.items() if v},
            "excluded_subcategories": list(self.excluded_subcategories),
            "budget_max": self.budget_max,
            "budget_min": self.budget_min,
            "value_priority": self.value_priority,
        }


# ----------------------------------------------------------------------------
# Text helpers
# ----------------------------------------------------------------------------
def normalise_text(text: str) -> str:
    """Lower-case, expand contractions and turn hyphens into spaces."""
    t = (text or "").lower().replace("’", "'").replace("‘", "'")
    t = t.replace("won't", "will not").replace("can't", "can not").replace("cannot", "can not")
    t = re.sub(r"\b(\w+)n't\b", r"\1 not", t)
    t = re.sub(r"\b(do|does|did|is|are)nt\b", r"\1 not", t)
    t = re.sub(r"\b(?:other than|apart from|except for|aside from)\b", "except", t)
    t = re.sub(r"\b(?:anything|everything|any (?:colou?r|material|style|type))\s+but\b", "except", t)
    return t.replace("-", " ")


_CUR = r"(?:₹|rs\.?|inr)"
_NUM = r"(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|lakhs?|lacs?)?"
_BETWEEN = re.compile(rf"between\s*{_CUR}?\s*{_NUM}\s*(?:and|to)\s*{_CUR}?\s*{_NUM}")
_MAX_CUE = re.compile(
    r"(?:under|below|less than|within|upto|up to|maximum budget(?: of| is)?|maximum(?: of)?|"
    r"max budget(?: of| is)?|max(?: of)?|budget(?: of| is)?|around|at most|not more than|"
    r"no more than|not exceeding|cheaper than|lower than)\s*(?:of\s*)?"
    rf"{_CUR}?\s*{_NUM}"
)
_MIN_CUE = re.compile(rf"(?:over|above|at least|minimum(?: of)?|more than)\s*{_CUR}?\s*{_NUM}")
_CUR_PREFIX = re.compile(rf"{_CUR}\s*{_NUM}")
_CUR_SUFFIX = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(k)?\s*(?:rupees|rs\b|inr|/-)")


def _to_number(number: str, suffix: Optional[str]) -> Optional[float]:
    try:
        value = float(number.replace(",", "").rstrip("."))
    except ValueError:
        return None
    suffix = (suffix or "").lower()
    if suffix in ("k", "thousand"):
        value *= 1000
    elif suffix.startswith(("lakh", "lac")):
        value *= 100000
    return value if value > 0 else None


def extract_budget(text: str) -> Tuple[Optional[float], Optional[float], str]:
    """Return (min_budget, max_budget, text_with_budget_phrases_removed)."""
    budget_min = budget_max = None
    m = _BETWEEN.search(text)
    if m:
        a, b = _to_number(m.group(1), m.group(2)), _to_number(m.group(3), m.group(4))
        if a and b:
            budget_min, budget_max = min(a, b), max(a, b)
        text = text[:m.start()] + " " + text[m.end():]
    m = _MAX_CUE.search(text)
    if m and budget_max is None:
        budget_max = _to_number(m.group(1), m.group(2))
        text = text[:m.start()] + " " + text[m.end():]
    m = _MIN_CUE.search(text)
    if m and budget_min is None:
        budget_min = _to_number(m.group(1), m.group(2))
        text = text[:m.start()] + " " + text[m.end():]
    if budget_max is None:
        m = _CUR_PREFIX.search(text)
        if m:
            budget_max = _to_number(m.group(1), m.group(2))
            text = text[:m.start()] + " " + text[m.end():]
    if budget_max is None:
        m = _CUR_SUFFIX.search(text)
        if m:
            budget_max = _to_number(m.group(1), m.group(2))
            text = text[:m.start()] + " " + text[m.end():]
    return budget_min, budget_max, text


def _lookup(phrase: str):
    if phrase in LEXICON:
        return LEXICON[phrase]
    if phrase.endswith("s") and phrase[:-1] in LEXICON:  # simple plural handling
        return LEXICON[phrase[:-1]]
    return None


def _longest_match(tokens: List[str], i: int):
    """Longest phrase (up to MAX_PHRASE_WORDS words) starting at tokens[i]."""
    for n in range(min(MAX_PHRASE_WORDS, len(tokens) - i), 0, -1):
        phrase_tokens = tokens[i:i + n]
        if any(not t.isalpha() for t in phrase_tokens):
            continue
        hit = _lookup(" ".join(phrase_tokens))
        if hit:
            return hit, n
    return None, 0


def _add(table: Dict[str, List[str]], group: str, value: str):
    values = table.setdefault(group, [])
    if value not in values:
        values.append(value)


# ----------------------------------------------------------------------------
# Main entry point
# ----------------------------------------------------------------------------
def parse_requirements(query: str) -> ParsedRequirements:
    """Understand a free-text shopping request."""
    parsed = ParsedRequirements(original_query=query or "")
    if not query or not query.strip():
        return parsed

    text = normalise_text(query)
    parsed.budget_min, parsed.budget_max, text = extract_budget(text)
    tokens = re.findall(r"[a-z]+|[,.;:!?]", text)

    negating = False   # are we inside a negation scope?
    captured = False   # did we already capture something negative in this scope?
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in BOUNDARIES:
            negating = captured = False
            i += 1
            continue
        if tok in NEGATION_CUES:
            negating, captured = True, False
            i += 1
            continue
        if negating and captured and tok in POSITIVE_CUES:
            negating = captured = False
            i += 1
            continue

        hit, length = _longest_match(tokens, i)
        if hit:
            kind, value = hit
            if kind in ATTRIBUTE_GROUPS:
                _add(parsed.excluded if negating else parsed.desired, kind, value)
            elif kind == "product":
                category, sub = value
                if negating:
                    if sub and sub not in parsed.excluded_subcategories:
                        parsed.excluded_subcategories.append(sub)
                else:
                    if parsed.category is None:
                        parsed.category = category
                    if sub and parsed.subcategory is None and parsed.category == category:
                        parsed.subcategory = sub
            elif kind == "price":
                # "not too expensive" or "cheap/affordable" -> user cares about price
                if (value == "expensive" and negating) or (value == "cheap" and not negating):
                    parsed.value_priority = True
            if negating:
                captured = True
            i += length
            continue

        if tok.isalpha() and tok not in STOPWORDS and tok not in POSITIVE_CUES and len(tok) > 2:
            if tok not in parsed.unrecognised:
                parsed.unrecognised.append(tok)
        i += 1

    # Safety rule: an excluded value can never remain a positive preference.
    for group in ATTRIBUTE_GROUPS:
        banned = set(parsed.excluded.get(group, []))
        if banned and group in parsed.desired:
            parsed.desired[group] = [v for v in parsed.desired[group] if v not in banned]
    if parsed.subcategory in parsed.excluded_subcategories:
        parsed.subcategory = None
    return parsed
