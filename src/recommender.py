"""Explainable ranking engine.

Order of operations (mandatory exclusions ALWAYS come before scoring):
  1. category filter  2. remove excluded attributes  3. budget check (verified prices only)
  4. match wanted attributes  5. score with weights  6. split into exact / alternatives

Final score = weighted average of the components that actually have data.
Missing components (e.g. no reviews, no prices) are left out and the remaining
weights are re-normalised - nothing is invented. Edit DEFAULT_WEIGHTS to tune.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import pandas as pd

from src.price_comparator import lowest_price_lookup, format_price, NO_PRICE_MESSAGE
from src.product_filter import (filter_by_category, remove_excluded, match_requirements,
                                budget_status)
from src.requirement_parser import ParsedRequirements
from src.review_analyzer import review_quality_score

DEFAULT_WEIGHTS = {
    "requirement_match": 0.40,
    "review_quality": 0.25,
    "value_for_money": 0.20,
    "quality_indicators": 0.15,
}
COMPONENT_LABELS = {
    "requirement_match": "requirement match", "review_quality": "review quality",
    "value_for_money": "value for money", "quality_indicators": "quality indicators",
}


@dataclass
class Recommendation:
    product: dict
    final_score: float
    match_score: float
    matched: List[str]
    missing: List[str]
    type_matched: bool
    is_exact: bool
    price: Optional[float]
    price_info: Optional[dict]
    budget_status: str
    components: Dict[str, Optional[float]]
    weights_used: Dict[str, float]
    explanation: str


@dataclass
class RecommendationResult:
    exact: List[Recommendation] = field(default_factory=list)
    alternatives: List[Recommendation] = field(default_factory=list)
    messages: List[str] = field(default_factory=list)
    removed_by_exclusion: int = 0
    removed_by_budget: int = 0
    candidates_considered: int = 0

    def all_recommendations(self):
        return self.exact + self.alternatives


def _value_component(price, budget_max, cheapest):
    """1.0 = very good value. Only computed when a verified price exists."""
    if price is None:
        return None
    if budget_max:
        return max(0.0, min(1.0, 1 - price / budget_max))
    if cheapest:
        return max(0.0, min(1.0, cheapest / price))
    return None


def _combine(components: Dict[str, Optional[float]], weights: Dict[str, float]):
    available = {k: v for k, v in components.items() if v is not None and weights.get(k, 0) > 0}
    total = sum(weights[k] for k in available)
    if not total:
        return 0.0, {}
    used = {k: weights[k] / total for k in available}
    return 100 * sum(used[k] * available[k] for k in available), used


def _explain(parsed, match, price, status, used) -> str:
    parts = []
    if match.matched:
        parts.append("Matches your request: " + ", ".join(match.matched) + ".")
    if match.missing:
        parts.append("Does not match: " + ", ".join(match.missing) + ".")
    excluded = [f"{g}: {v}" for g, v in parsed.excluded_pairs()]
    excluded += [f"type: {s}" for s in parsed.excluded_subcategories]
    if excluded:
        parts.append("Contains none of your excluded attributes (" + ", ".join(excluded) + ").")
    if price is not None:
        parts.append(f"Lowest verified price: {format_price(price)}.")
    elif status != "no_budget":
        parts.append("Budget cannot be verified because " + NO_PRICE_MESSAGE.lower() + ".")
    else:
        parts.append(NO_PRICE_MESSAGE + ".")
    parts.append("Score based on: " + ", ".join(COMPONENT_LABELS[k] for k in used) + ".")
    return " ".join(parts)


def recommend(catalogue: pd.DataFrame, parsed: ParsedRequirements,
              offers: Optional[pd.DataFrame] = None, reviews: Optional[pd.DataFrame] = None,
              weights: Optional[Dict[str, float]] = None, strict_budget: bool = False,
              max_exact: int = 12, max_alternatives: int = 6) -> RecommendationResult:
    result = RecommendationResult()
    if catalogue is None or catalogue.empty:
        result.messages.append("The product catalogue is empty or could not be loaded.")
        return result
    if not (parsed.category or parsed.subcategory or parsed.has_attribute_requirements()):
        result.messages.append("I could not find a product type or attribute in your request. "
                               "Try mentioning what you want, e.g. 'black leather handbag'.")
        return result

    w = dict(weights or DEFAULT_WEIGHTS)
    if parsed.value_priority:  # "not too expensive" -> care more about value
        w["value_for_money"] = w.get("value_for_money", 0) * 1.5

    pool = filter_by_category(catalogue, parsed.category)
    if pool.empty:
        result.messages.append("No catalogue entries exist for that category.")
        return result

    pool, result.removed_by_exclusion = remove_excluded(pool, parsed)   # exclusions FIRST
    prices = lowest_price_lookup(offers)

    candidates = []
    for _, row in pool.iterrows():
        product = row.to_dict()
        status = budget_status(product["product_id"], parsed, prices)
        if status == "out_of_range" or (strict_budget and status == "unknown"):
            result.removed_by_budget += 1
            continue
        candidates.append((product, status))
    result.candidates_considered = len(candidates)
    if not candidates:
        result.messages.append("No products remain after applying your exclusions and budget.")
        return result

    cheapest = min((prices[p["product_id"]]["price"] for p, _ in candidates if p["product_id"] in prices),
                   default=None)
    scored = []
    for product, status in candidates:
        match = match_requirements(product, parsed)
        info = prices.get(product["product_id"])
        price = info["price"] if info else None
        components = {
            "requirement_match": match.score,
            "review_quality": review_quality_score(reviews, product["product_id"]),
            "value_for_money": _value_component(price, parsed.budget_max, cheapest),
            "quality_indicators": info["quality_score"] if info else None,
        }
        final, used = _combine(components, w)
        scored.append(Recommendation(
            product=product, final_score=round(final, 1), match_score=match.score,
            matched=match.matched, missing=match.missing, type_matched=match.type_matched,
            is_exact=match.all_matched, price=price, price_info=info, budget_status=status,
            components=components, weights_used=used,
            explanation=_explain(parsed, match, price, status, used)))

    def key(r):
        return (-r.final_score, -r.match_score, r.product["product_id"])

    exact = sorted([r for r in scored if r.is_exact], key=key)
    others = [r for r in scored if not r.is_exact and r.match_score > 0]
    others.sort(key=lambda r: (not r.type_matched,) + key(r))
    result.exact = exact[:max_exact]
    result.alternatives = others[:max_alternatives]

    if not exact:
        if parsed.subcategory and not any(r.type_matched for r in scored):
            result.messages.append(f"No '{parsed.subcategory}' entry remains after your exclusions/budget.")
        result.messages.append("No catalogue entry matches every requirement. Showing the closest "
                               "alternatives - they still respect all of your exclusions.")
        if not others:
            result.messages.append("No product shares any of your requirements. Try relaxing one.")
    if parsed.budget_max is not None and not prices:
        result.messages.append("Budget noted, but no verified prices are available, so budget "
                               "compliance cannot be confirmed. Check each retailer for the price.")
    return result
