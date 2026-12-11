"""Lexicon-based review analysis. Never invents reviews.

If there is no review text, the result says analysis is unavailable.
"""
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import pandas as pd

from src.database import DATA_DIR

SAMPLE_REVIEWS_CSV = DATA_DIR / "sample_reviews.csv"
REVIEW_COLUMNS = ["review_id", "product_id", "rating", "review_text", "data_label"]
MIN_REVIEWS_FOR_SCORE = 3
UNAVAILABLE_MESSAGE = ("Review analysis unavailable: no genuine review text has been provided "
                       "for this listing.")

POSITIVE_WORDS = {
    "good", "great", "excellent", "love", "loved", "nice", "perfect", "comfortable", "comfy",
    "sturdy", "durable", "soft", "beautiful", "stylish", "premium", "worth", "amazing", "awesome",
    "lovely", "solid", "elegant", "gorgeous", "pretty", "happy", "recommend", "recommended",
    "impressive", "smooth", "spacious", "lightweight", "strong", "classy", "fantastic", "superb",
    "satisfied", "affordable",
}
NEGATIVE_WORDS = {
    "bad", "poor", "terrible", "awful", "worst", "disappointing", "disappointed", "flimsy",
    "broke", "broken", "tore", "torn", "ripped", "faded", "fades", "cheaply", "uncomfortable",
    "tight", "loose", "scratchy", "smelly", "smell", "overpriced", "waste", "defective",
    "damaged", "stiff", "faulty", "peeling", "peeled", "heavy",
}
NEGATORS = {"not", "no", "never", "hardly", "barely"}

THEMES = {
    "Quality": {"quality", "material", "stitching", "stitch", "build", "finish", "craftsmanship",
                "zip", "zipper", "fabric", "made"},
    "Comfort": {"comfort", "comfortable", "comfy", "soft", "fit", "fits", "cushion", "cushioned",
                "snug", "tight", "loose", "lightweight", "heavy"},
    "Durability": {"durable", "durability", "sturdy", "last", "lasted", "lasting", "broke",
                   "broken", "tore", "torn", "ripped", "flimsy", "strong", "wear", "faded",
                   "fades", "peeling", "peeled"},
    "Appearance": {"look", "looks", "design", "colour", "color", "style", "stylish", "beautiful",
                   "elegant", "pretty", "gorgeous", "classy", "appearance"},
    "Value": {"price", "value", "worth", "money", "overpriced", "affordable", "cost", "deal"},
}


@dataclass
class ReviewAnalysis:
    available: bool = False
    review_count: int = 0
    average_rating: Optional[float] = None
    positive_share: Optional[float] = None
    positive_themes: List[Tuple[str, int]] = field(default_factory=list)
    negative_themes: List[Tuple[str, int]] = field(default_factory=list)
    summary: str = UNAVAILABLE_MESSAGE
    is_demo: bool = False


def _clauses(text: str) -> List[str]:
    text = text.lower().replace("n't", " not")
    parts = re.split(r"[.!?;,\n]+|\bbut\b|\bhowever\b|\balthough\b", text)
    return [p for p in parts if p.strip()]


def _polarity(tokens: List[str]) -> int:
    """Sum of word polarities; a negator flips the next three words."""
    score, window = 0, 0
    for tok in tokens:
        if tok in NEGATORS:
            window = 3
            continue
        pol = 1 if tok in POSITIVE_WORDS else -1 if tok in NEGATIVE_WORDS else 0
        if pol and window > 0:
            pol = -pol
        score += pol
        if window > 0:
            window -= 1
    return score


def _join(names: List[str]) -> str:
    return ", ".join(n.lower() for n in names)


def analyse_reviews(texts, ratings=None, is_demo=False) -> ReviewAnalysis:
    """Analyse a list of review texts (and optional star ratings)."""
    cleaned = [(i, str(t).strip()) for i, t in enumerate(texts or [])
               if t is not None and str(t).strip() and str(t).lower() != "nan"]
    if not cleaned:
        return ReviewAnalysis(available=False, is_demo=is_demo)

    pos_counter, neg_counter = Counter(), Counter()
    positive_reviews = 0
    for _, text in cleaned:
        total = 0
        for clause in _clauses(text):
            tokens = re.findall(r"[a-z]+", clause)
            pol = _polarity(tokens)
            total += pol
            if pol == 0:
                continue
            for theme, words in THEMES.items():
                if words.intersection(tokens):
                    (pos_counter if pol > 0 else neg_counter)[theme] += 1
        if total > 0:
            positive_reviews += 1

    avg = None
    if ratings is not None:
        vals = pd.to_numeric(pd.Series([ratings[i] for i, _ in cleaned]), errors="coerce").dropna()
        if len(vals):
            avg = float(vals.mean())

    n = len(cleaned)
    share = positive_reviews / n
    pos_themes = pos_counter.most_common()
    neg_themes = neg_counter.most_common()

    parts = [f"Based on {n} review{'s' if n != 1 else ''}"
             + (f" (average rating {avg:.1f}/5)" if avg is not None else "") + "."]
    if pos_themes:
        parts.append("Reviewers most often praise: " + _join([t for t, _ in pos_themes[:3]]) + ".")
    if neg_themes:
        parts.append("Most frequent complaints concern: " + _join([t for t, _ in neg_themes[:3]]) + ".")
    if not pos_themes and not neg_themes:
        parts.append("No recurring themes were detected; the reviews may be too short or vague.")
    parts.append(f"{share:.0%} of reviews were mostly positive.")
    if n < 5:
        parts.append("Small sample - treat with caution.")
    if is_demo:
        parts.append("DEMONSTRATION DATA - not real customer reviews.")

    return ReviewAnalysis(True, n, avg, share, pos_themes, neg_themes, " ".join(parts), is_demo)


def load_sample_reviews(path=SAMPLE_REVIEWS_CSV) -> pd.DataFrame:
    """Load the clearly-labelled demonstration reviews (empty frame if missing)."""
    try:
        return pd.read_csv(path, dtype={"product_id": str})
    except Exception:
        return pd.DataFrame(columns=REVIEW_COLUMNS)


def reviews_for_product(reviews: Optional[pd.DataFrame], product_id: str) -> pd.DataFrame:
    if reviews is None or reviews.empty or "product_id" not in reviews.columns:
        return pd.DataFrame(columns=REVIEW_COLUMNS)
    return reviews[reviews["product_id"] == product_id]


def analyse_product_reviews(reviews: Optional[pd.DataFrame], product_id: str, is_demo=False) -> ReviewAnalysis:
    subset = reviews_for_product(reviews, product_id)
    if subset.empty:
        return ReviewAnalysis(available=False, is_demo=is_demo)
    ratings = subset["rating"].tolist() if "rating" in subset.columns else None
    return analyse_reviews(subset["review_text"].tolist(), ratings, is_demo)


def review_quality_score(reviews: Optional[pd.DataFrame], product_id: str) -> Optional[float]:
    """0..1 score from ratings + sentiment, or None when there are too few reviews."""
    analysis = analyse_product_reviews(reviews, product_id)
    if not analysis.available or analysis.review_count < MIN_REVIEWS_FOR_SCORE:
        return None
    if analysis.average_rating is not None:
        rating_part = (analysis.average_rating - 1) / 4
        return max(0.0, min(1.0, 0.6 * rating_part + 0.4 * analysis.positive_share))
    return analysis.positive_share
