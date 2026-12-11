from src.requirement_parser import parse_requirements

FURRY = "I want a stylish furry handbag. I don't want brown. My budget is ₹1,000."


def test_positive_attribute_extraction():
    p = parse_requirements("I need a black leather handbag")
    assert p.category == "Bags and handbags"
    assert p.subcategory == "handbag"
    assert p.desired["colour"] == ["black"]
    assert p.desired["material"] == ["leather"]


def test_negative_attribute_extraction():
    p = parse_requirements("I need a black leather handbag, but I don't want anything too expensive or bulky.")
    assert p.excluded["size"] == ["bulky"]
    assert "bulky" not in p.desired.get("size", [])
    assert p.value_priority is True


def test_colour_exclusion_never_becomes_preference():
    p = parse_requirements(FURRY)
    assert p.excluded["colour"] == ["brown"]
    assert "brown" not in p.desired.get("colour", [])
    assert p.desired["texture"] == ["furry"]
    assert p.desired["style"] == ["stylish"]


def test_exclusion_cues_and_lists():
    p = parse_requirements("black sandals, avoid red or pink")
    assert p.excluded["colour"] == ["red", "pink"]
    assert p.desired["colour"] == ["black"]
    p = parse_requirements("not brown but black tote bag")
    assert p.excluded["colour"] == ["brown"] and p.desired["colour"] == ["black"]
    p = parse_requirements("a bag without leather, except in tan")
    assert p.excluded["material"] == ["leather"]
    assert p.excluded["colour"] == ["tan"]


def test_budget_extraction():
    assert parse_requirements(FURRY).budget_max == 1000
    assert parse_requirements("shoes under 2k").budget_max == 2000
    assert parse_requirements("watch maximum budget Rs. 1,500").budget_max == 1500
    p = parse_requirements("tote bag between 500 and 1500")
    assert (p.budget_min, p.budget_max) == (500, 1500)
    assert parse_requirements("black bag").budget_max is None


def test_empty_query():
    p = parse_requirements("   ")
    assert p.category is None and not p.desired_pairs()
