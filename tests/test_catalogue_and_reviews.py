import pandas as pd

from src.catalogue_manager import (build_catalogue, validate_catalogue, EXPECTED_COUNTS,
                                   build_search_url, AMAZON_SEARCH_URL)
from src.requirement_parser import VOCABULARY, SUBCATEGORIES
from src.review_analyzer import analyse_reviews, UNAVAILABLE_MESSAGE
from src.price_comparator import validate_offers, format_price, NO_PRICE_MESSAGE


def test_catalogue_is_valid_and_distributed():
    df = build_catalogue()
    assert validate_catalogue(df) == []
    assert df["product_id"].nunique() == 500
    assert df["category"].value_counts().to_dict() == EXPECTED_COUNTS


def test_urls_are_encoded_search_links_and_no_fake_data():
    df = build_catalogue()
    assert df["amazon_url"].str.startswith("https://www.amazon.in/s?k=").all()
    assert df["flipkart_url"].str.startswith("https://www.flipkart.com/search?q=").all()
    assert not df["amazon_url"].str.contains(" ").any()
    assert (df["brand"] == "").all()
    assert (df["link_type"] == "marketplace_search").all()
    assert build_search_url(AMAZON_SEARCH_URL, "a b&c") == AMAZON_SEARCH_URL + "a+b%26c"


def test_catalogue_values_match_parser_vocabulary():
    df = build_catalogue()
    for group, col in [("colour", "colour"), ("material", "material"), ("texture", "texture"),
                       ("style", "style"), ("size", "size"), ("use", "intended_use")]:
        assert set(df[col]) <= set(VOCABULARY[group]), group
    valid = {(c, s) for c, subs in SUBCATEGORIES.items() for s in subs}
    assert set(zip(df["category"], df["subcategory"])) <= valid


def test_review_analysis_unavailable_without_data():
    a = analyse_reviews([])
    assert not a.available and a.summary == UNAVAILABLE_MESSAGE


def test_review_themes_and_negation():
    a = analyse_reviews(["Very comfortable and stylish.", "Not comfortable, and the strap broke.",
                         "Great value for money."], [5, 2, 5])
    themes_pos = dict(a.positive_themes)
    themes_neg = dict(a.negative_themes)
    assert themes_pos.get("Comfort", 0) >= 1 and themes_pos.get("Value", 0) >= 1
    assert themes_neg.get("Comfort", 0) >= 1 and themes_neg.get("Durability", 0) >= 1
    assert round(a.average_rating, 2) == 4.0


def test_price_helpers_never_invent_prices():
    assert format_price(None) == NO_PRICE_MESSAGE
    assert validate_offers(pd.DataFrame()).empty
    bad = pd.DataFrame([{"product_id": "X", "retailer": "R", "price_inr": "abc"}])
    assert validate_offers(bad).empty
