"""Hard filters (category, exclusions, budget) and attribute matching."""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import pandas as pd

from src.requirement_parser import ParsedRequirements

# parser attribute group -> catalogue column
GROUP_TO_COLUMN = {
    "colour": "colour", "material": "material", "texture": "texture",
    "style": "style", "size": "size", "use": "intended_use",
}
TYPE_WEIGHT = 2.0   # matching the requested product type counts double
ATTRIBUTE_WEIGHT = 1.0


def _clean(value) -> str:
    return "" if value is None or (isinstance(value, float) and pd.isna(value)) else str(value).strip().lower()


def filter_by_category(df: pd.DataFrame, category: Optional[str]) -> pd.DataFrame:
    """Keep only one category (or everything if no category is given)."""
    if df is None or df.empty or not category:
        return df.copy() if df is not None else pd.DataFrame()
    return df[df["category"] == category].copy()


def find_exclusion_violations(product, parsed: ParsedRequirements) -> List[str]:
    """Reasons why a product breaks a mandatory exclusion (empty list = fine)."""
    reasons = []
    for group, values in parsed.excluded.items():
        column = GROUP_TO_COLUMN.get(group)
        if not column:
            continue
        actual = _clean(product.get(column))
        for value in values:
            if actual and actual == value.lower():
                reasons.append(f"{group}: {value}")
    if _clean(product.get("subcategory")) in [s.lower() for s in parsed.excluded_subcategories]:
        reasons.append(f"type: {product.get('subcategory')}")
    return reasons


def remove_excluded(df: pd.DataFrame, parsed: ParsedRequirements) -> Tuple[pd.DataFrame, int]:
    """Drop every product containing an excluded attribute. Returns (kept, removed_count)."""
    if df is None or df.empty:
        return (df.copy() if df is not None else pd.DataFrame()), 0
    mask = [bool(find_exclusion_violations(row, parsed)) for _, row in df.iterrows()]
    removed = sum(mask)
    kept = df[[not m for m in mask]].copy()
    return kept, removed


@dataclass
class MatchResult:
    matched: List[str] = field(default_factory=list)
    missing: List[str] = field(default_factory=list)
    score: float = 0.0          # 0..1 weighted share of requirements met
    type_matched: bool = False
    all_matched: bool = False


def match_requirements(product, parsed: ParsedRequirements) -> MatchResult:
    """Compare a product with the wanted attributes and requested product type."""
    result = MatchResult()
    total = got = 0.0
    if parsed.subcategory:
        total += TYPE_WEIGHT
        if _clean(product.get("subcategory")) == parsed.subcategory.lower():
            got += TYPE_WEIGHT
            result.type_matched = True
            result.matched.append(f"type: {parsed.subcategory}")
        else:
            result.missing.append(f"type: {parsed.subcategory}")
    for group, value in parsed.desired_pairs():
        total += ATTRIBUTE_WEIGHT
        if _clean(product.get(GROUP_TO_COLUMN[group])) == value.lower():
            got += ATTRIBUTE_WEIGHT
            result.matched.append(f"{group}: {value}")
        else:
            result.missing.append(f"{group}: {value}")
    result.score = (got / total) if total else 1.0
    result.all_matched = not result.missing
    if not parsed.subcategory:
        result.type_matched = True
    return result


def budget_status(product_id: str, parsed: ParsedRequirements, price_lookup: Dict[str, dict]) -> str:
    """'within' / 'out_of_range' only when a VERIFIED price exists; otherwise 'unknown'.

    'no_budget' means the user set no budget at all.
    """
    if parsed.budget_max is None and parsed.budget_min is None:
        return "no_budget"
    info = price_lookup.get(product_id)
    if not info:
        return "unknown"
    price = info["price"]
    if parsed.budget_max is not None and price > parsed.budget_max:
        return "out_of_range"
    if parsed.budget_min is not None and price < parsed.budget_min:
        return "out_of_range"
    return "within"
