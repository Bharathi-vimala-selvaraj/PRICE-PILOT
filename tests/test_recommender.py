import pandas as pd

from src.product_filter import filter_by_category
from src.recommender import recommend
from src.requirement_parser import parse_requirements


def make_catalogue():
    base = {"brand": "", "size": "medium", "intended_use": "daily",
            "amazon_url": "a", "flipkart_url": "f"}
    rows = [
        ("B1", "Bags and handbags", "handbag", "black", "faux fur", "furry", "stylish"),
        ("B2", "Bags and handbags", "handbag", "brown", "faux fur", "furry", "stylish"),
        ("B3", "Bags and handbags", "handbag", "blue", "faux fur", "furry", "casual"),
        ("B4", "Bags and handbags", "tote bag", "black", "canvas", "woven", "stylish"),
        ("S1", "Shoes and footwear", "sandals", "black", "leather", "smooth", "casual"),
    ]
    return pd.DataFrame([dict(base, product_id=r[0], product_name=f"item {r[0]}", category=r[1],
                              subcategory=r[2], colour=r[3], material=r[4], texture=r[5],
                              style=r[6]) for r in rows])


def ids(items):
    return [r.product["product_id"] for r in items]


def test_category_filtering():
    df = filter_by_category(make_catalogue(), "Shoes and footwear")
    assert list(df["product_id"]) == ["S1"]


def test_ranking_puts_best_match_first():
    res = recommend(make_catalogue(), parse_requirements("stylish furry handbag"))
    assert ids(res.exact)[0] in ("B1", "B2")
    assert res.exact[0].final_score == 100.0
    assert ids(res.alternatives)[0] == "B3"          # partial match comes after exact ones


def test_excluded_attributes_never_recommended():
    res = recommend(make_catalogue(), parse_requirements("stylish furry handbag, I don't want brown"))
    assert "B2" not in ids(res.all_recommendations())
    assert ids(res.exact) == ["B1"]
    assert res.removed_by_exclusion == 1


def test_unknown_price_never_claimed_within_budget():
    res = recommend(make_catalogue(), parse_requirements("black handbag under 1000"))
    assert all(r.budget_status == "unknown" for r in res.all_recommendations())
    assert any("cannot be confirmed" in m for m in res.messages)


def test_verified_price_over_budget_is_removed():
    offers = pd.DataFrame([{"product_id": "B1", "retailer": "Demo", "product_title": "t",
                            "price_inr": 1500, "discount_percent": None, "product_url": "u",
                            "last_updated": "2025-01-01", "quality_score": None}])
    res = recommend(make_catalogue(), parse_requirements("black handbag under 1000"), offers=offers)
    assert "B1" not in ids(res.all_recommendations())
    assert res.removed_by_budget == 1


def test_no_exact_match_gives_alternatives_that_respect_exclusions():
    res = recommend(make_catalogue(), parse_requirements("stylish furry blue handbag, no brown"))
    assert res.exact == []
    assert ids(res.alternatives) and "B2" not in ids(res.alternatives)
    assert any("closest" in m for m in res.messages)


def test_empty_results_and_empty_catalogue():
    res = recommend(make_catalogue(), parse_requirements("red leather sandals, avoid leather"))
    assert res.exact == [] and res.alternatives == []
    assert recommend(pd.DataFrame(), parse_requirements("handbag")).messages
    assert recommend(make_catalogue(), parse_requirements("asdf qwer")).messages
