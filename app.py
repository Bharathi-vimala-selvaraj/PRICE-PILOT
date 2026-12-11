"""Price Pilot - Streamlit user interface. Run with: streamlit run app.py"""
import html

import pandas as pd
import streamlit as st

from src import database
from src import price_comparator as pc
from src.catalogue_manager import load_catalogue
from src.recommender import recommend, DEFAULT_WEIGHTS, COMPONENT_LABELS
from src.requirement_parser import (ATTRIBUTE_GROUPS, CATEGORY_NAMES, SUBCATEGORIES,
                                    SUBCATEGORY_TO_CATEGORY, VOCABULARY, ParsedRequirements,
                                    parse_requirements)
from src.review_analyzer import (analyse_product_reviews, analyse_reviews, load_sample_reviews,
                                 UNAVAILABLE_MESSAGE)

st.set_page_config(page_title="Price Pilot", page_icon="🧭", layout="wide")

PAGES = ["Home", "Requirement Analysis", "Search Results", "Comparison", "Review Insights", "About"]
EXAMPLES = [
    "I want a stylish furry handbag. I don't want brown. My budget is ₹1,000.",
    "I need a black leather handbag, but I don't want anything too expensive or bulky.",
    "Comfortable white sneakers under ₹2,000, avoid mesh",
]
ALL_SUBCATEGORIES = [s for c in CATEGORY_NAMES for s in SUBCATEGORIES[c]]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&display=swap');
html, body, [class*="css"] { font-family: 'Poppins', 'Segoe UI', sans-serif; }
.pp-header { padding: 0.4rem 0 1rem 0; border-bottom: 1px solid #E5E7EB; margin-bottom: 1.2rem; }
.pp-logo { font-size: 2rem; font-weight: 700; color: #1F2937; letter-spacing: 1px; }
.pp-logo span { color: #4F46E5; }
.pp-tag { color: #6B7280; font-size: 0.95rem; }
.pp-chip { display:inline-block; padding: 2px 12px; margin: 2px 4px 2px 0; border-radius: 999px;
           background:#EEF2FF; color:#3730A3; font-size:0.82rem; font-weight:500; }
.pp-chip.bad { background:#FEE2E2; color:#991B1B; }
.pp-chip.cat { background:#CCFBF1; color:#115E59; }
.pp-chip.grey { background:#F3F4F6; color:#374151; }
div[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------- data loading
@st.cache_data(show_spinner=False)
def get_catalogue():
    df = load_catalogue()
    try:
        database.save_products(df)
    except Exception:
        pass  # a read-only disk must not stop the app
    return df


@st.cache_data(show_spinner=False)
def get_offers():
    return pc.load_offers()


@st.cache_data(show_spinner=False)
def get_demo_reviews():
    return load_sample_reviews()


def init_state():
    defaults = {"nav": "Home", "search_id": 0, "parsed": None, "result": None,
                "strict_budget": False, "home_error": ""}
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


# ---------------------------------------------------------------- callbacks
def store_search(parsed: ParsedRequirements):
    st.session_state.parsed = parsed
    st.session_state.search_id += 1
    st.session_state.result = recommend(get_catalogue(), parsed, offers=get_offers(),
                                        strict_budget=st.session_state.strict_budget)


def run_search():
    query = st.session_state.get("home_query", "").strip()
    if not query:
        st.session_state.home_error = "Please describe what you are looking for."
        return
    st.session_state.home_error = ""
    parsed = parse_requirements(query)
    budget = st.session_state.get("home_budget", 0)
    if budget and budget > 0:
        parsed.budget_max = float(budget)
    chosen = st.session_state.get("home_category", "Any category")
    if chosen != "Any category":
        parsed.category = chosen
        if parsed.subcategory and SUBCATEGORY_TO_CATEGORY.get(parsed.subcategory) != chosen:
            parsed.subcategory = None
    store_search(parsed)
    st.session_state.nav = "Requirement Analysis"


def set_example(text):
    st.session_state.home_query = text


def apply_corrections(sid):
    old = st.session_state.parsed
    new = ParsedRequirements(original_query=old.original_query)
    cat = st.session_state[f"ed_{sid}_category"]
    sub = st.session_state[f"ed_{sid}_sub"]
    new.category = None if cat == "Any category" else cat
    new.subcategory = None if sub == "Any type" else sub
    if new.subcategory:
        new.category = SUBCATEGORY_TO_CATEGORY[new.subcategory]
    for group in ATTRIBUTE_GROUPS:
        want = list(st.session_state[f"ed_{sid}_{group}_want"])
        avoid = list(st.session_state[f"ed_{sid}_{group}_avoid"])
        new.desired[group] = [v for v in want if v not in avoid]   # excluded always wins
        new.excluded[group] = avoid
    budget = st.session_state[f"ed_{sid}_budget"]
    new.budget_max = float(budget) if budget and budget > 0 else None
    new.budget_min = old.budget_min
    new.excluded_subcategories = [s for s in old.excluded_subcategories if s != new.subcategory]
    new.value_priority = old.value_priority
    st.session_state.strict_budget = bool(st.session_state[f"ed_{sid}_strict"])
    store_search(new)
    st.session_state.nav = "Search Results"


# ---------------------------------------------------------------- small UI helpers
def chips(items, css=""):
    if not items:
        return "<span class='pp-chip grey'>none</span>"
    return "".join(f"<span class='pp-chip {css}'>{html.escape(str(i))}</span>" for i in items)


def header():
    st.markdown("<div class='pp-header'><div class='pp-logo'>🧭 PRICE<span>PILOT</span></div>"
                "<div class='pp-tag'>Your Needs. Your Budget. The Best Deal.</div></div>",
                unsafe_allow_html=True)


def render_card(rec):
    p = rec.product
    with st.container(border=True):
        st.markdown(chips([p["category"]], "cat") + chips([p["subcategory"]], "grey")
                    + ("" if rec.is_exact else chips(["closest alternative"], "bad")),
                    unsafe_allow_html=True)
        st.markdown(f"#### {html.escape(p['product_name']).title()}")
        attrs = [f"{k}: {p[k]}" for k in ("colour", "material", "texture", "style") if p.get(k)]
        st.markdown(chips(attrs), unsafe_allow_html=True)
        st.progress(min(1.0, rec.final_score / 100), text=f"Match score: {rec.final_score:.0f} / 100")
        if rec.matched:
            st.markdown("✅ " + " · ".join(html.escape(m) for m in rec.matched))
        if rec.missing:
            st.markdown("➖ " + " · ".join(html.escape(m) for m in rec.missing))
        if rec.price is not None:
            st.markdown(f"**{pc.format_price(rec.price)}** (verified, {html.escape(str(rec.price_info['retailer']))})")
        else:
            st.markdown(f"**{pc.NO_PRICE_MESSAGE}**")
        if rec.budget_status == "within":
            st.success("Verified price is within your budget.")
        elif rec.budget_status == "unknown":
            st.info("Budget cannot be verified - price unknown.")
        st.caption(rec.explanation)
        c1, c2 = st.columns(2)
        c1.link_button("🛒 Search on Amazon", p["amazon_url"])
        c2.link_button("🛍️ Search on Flipkart", p["flipkart_url"])


# ---------------------------------------------------------------- pages
def page_home():
    st.markdown("### What are you looking for?")
    st.text_area("Describe it in your own words", key="home_query", height=110,
                 placeholder="e.g. I want a stylish furry handbag. I don't want brown. My budget is ₹1,000.")
    c1, c2 = st.columns(2)
    c1.number_input("Budget in ₹ (optional, overrides the budget in your text)", min_value=0,
                    step=100, value=0, key="home_budget")
    c2.selectbox("Category", ["Any category"] + CATEGORY_NAMES, key="home_category")
    st.button("🔍 Find my best deal", type="primary", on_click=run_search)
    if st.session_state.home_error:
        st.warning(st.session_state.home_error)
    st.markdown("**Try an example:**")
    for i, text in enumerate(EXAMPLES):
        st.button(text, key=f"ex_{i}", on_click=set_example, args=(text,))
    st.caption("Price Pilot understands what you want AND what you don't want, then ranks "
               "products by how well they fit - not just by price.")


def page_analysis():
    parsed = st.session_state.parsed
    if parsed is None:
        st.info("Run a search from the Home page first.")
        return
    sid = st.session_state.search_id
    st.markdown("#### Your request")
    st.markdown(f"> {html.escape(parsed.original_query)}")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**Detected preferences**")
        items = ([f"type: {parsed.subcategory}"] if parsed.subcategory else []) + \
                [f"{g}: {v}" for g, v in parsed.desired_pairs()]
        st.markdown(chips(items), unsafe_allow_html=True)
        st.caption(f"Category: {parsed.category or 'not detected'}")
    with c2:
        st.markdown("**Excluded attributes**")
        items = [f"{g}: {v}" for g, v in parsed.excluded_pairs()] + \
                [f"type: {s}" for s in parsed.excluded_subcategories]
        st.markdown(chips(items, "bad"), unsafe_allow_html=True)
    with c3:
        st.markdown("**Budget**")
        if parsed.budget_max:
            st.markdown(f"Up to **₹{parsed.budget_max:,.0f}**")
        else:
            st.warning("No budget detected. Enter one below.")
        if parsed.value_priority:
            st.caption("You mentioned price sensitivity - value for money gets extra weight.")
    if parsed.unrecognised:
        st.caption("Words not used for matching: " + ", ".join(parsed.unrecognised))

    with st.form(f"edit_form_{sid}"):
        st.markdown("##### Correct my understanding")
        a, b = st.columns(2)
        cat_opts = ["Any category"] + CATEGORY_NAMES
        a.selectbox("Category", cat_opts, key=f"ed_{sid}_category",
                    index=cat_opts.index(parsed.category) if parsed.category in cat_opts else 0)
        sub_opts = ["Any type"] + ALL_SUBCATEGORIES
        b.selectbox("Product type", sub_opts, key=f"ed_{sid}_sub",
                    index=sub_opts.index(parsed.subcategory) if parsed.subcategory in sub_opts else 0)
        for group in ATTRIBUTE_GROUPS:
            w, x = st.columns(2)
            w.multiselect(f"Want ({group})", VOCABULARY[group], key=f"ed_{sid}_{group}_want",
                          default=parsed.desired.get(group, []))
            x.multiselect(f"Avoid ({group})", VOCABULARY[group], key=f"ed_{sid}_{group}_avoid",
                          default=parsed.excluded.get(group, []))
        st.number_input("Maximum budget in ₹ (0 = none)", min_value=0, step=100,
                        value=int(parsed.budget_max or 0), key=f"ed_{sid}_budget")
        st.checkbox("Hide products whose price I cannot verify", key=f"ed_{sid}_strict",
                    value=st.session_state.strict_budget,
                    help="With the default catalogue no prices are verified, so this hides everything.")
        st.form_submit_button("Apply and find products", type="primary",
                              on_click=apply_corrections, args=(sid,))


def page_results():
    result = st.session_state.result
    if result is None:
        st.info("Run a search from the Home page first.")
        return
    st.markdown("#### Recommended products")
    for msg in result.messages:
        st.warning(msg)
    st.caption(f"{result.candidates_considered} products considered · "
               f"{result.removed_by_exclusion} removed for containing excluded attributes · "
               f"{result.removed_by_budget} removed by verified-price budget check")
    if result.exact:
        cols = st.columns(2)
        for i, rec in enumerate(result.exact):
            with cols[i % 2]:
                render_card(rec)
    if result.alternatives:
        st.markdown("#### Closest alternatives")
        st.caption("These miss at least one of your wishes but never contain an excluded attribute.")
        cols = st.columns(2)
        for i, rec in enumerate(result.alternatives):
            with cols[i % 2]:
                render_card(rec)
    if not result.exact and not result.alternatives and not result.messages:
        st.info("No products found. Try relaxing your requirements.")
    with st.expander("How is the score calculated?"):
        st.write("Weights (re-normalised over the data that is actually available):")
        st.table(pd.DataFrame({"Component": [COMPONENT_LABELS[k] for k in DEFAULT_WEIGHTS],
                               "Weight": [f"{v:.0%}" for v in DEFAULT_WEIGHTS.values()]}))
        st.write("With the default catalogue there are no verified prices, reviews or quality "
                 "feeds, so the score equals the requirement match. Nothing is invented.")


def page_comparison():
    result = st.session_state.result
    if result is None or not result.all_recommendations():
        st.info("Search first, then compare the recommended products here.")
        return
    recs = {r.product["product_id"]: r for r in result.all_recommendations()}
    labels = {pid: f"{pid} - {r.product['product_name']}" for pid, r in recs.items()}
    chosen = st.multiselect("Choose 2-4 products to compare", list(recs), default=list(recs)[:3],
                            format_func=lambda pid: labels[pid], max_selections=4)
    if not chosen:
        return
    rows = {}
    for pid in chosen:
        r = recs[pid]
        p = r.product
        rows[labels[pid]] = {
            "Category": p["category"], "Type": p["subcategory"], "Colour": p["colour"],
            "Material": p["material"], "Texture": p["texture"], "Style": p["style"],
            "Size": p["size"], "Intended use": p["intended_use"],
            "Brand": p["brand"] or "Not specified",
            "Match score": f"{r.final_score:.0f}/100",
            "Matched": ", ".join(r.matched) or "-", "Missing": ", ".join(r.missing) or "-",
            "Price": pc.format_price(r.price),
        }
    st.dataframe(pd.DataFrame(rows))
    table = pc.build_comparison_table(get_offers(), chosen, get_catalogue())
    if table.empty:
        st.info(pc.LIVE_PRICE_NOTICE)
    else:
        st.markdown("##### Verified retailer prices")
        st.dataframe(table)
        fig = pc.price_chart(table)
        if fig is not None:
            st.plotly_chart(fig)


def show_analysis(analysis):
    if not analysis.available:
        st.info(UNAVAILABLE_MESSAGE)
        return
    if analysis.is_demo:
        st.warning("DEMONSTRATION DATA - these are not real customer reviews.")
    st.write(analysis.summary)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Positive themes**")
        st.markdown(chips([f"{t} ({n})" for t, n in analysis.positive_themes]), unsafe_allow_html=True)
    with c2:
        st.markdown("**Complaints**")
        st.markdown(chips([f"{t} ({n})" for t, n in analysis.negative_themes], "bad"), unsafe_allow_html=True)


def page_reviews():
    st.markdown("#### Review insights")
    st.info("The catalogue holds search terms, not individual listings, so no real reviews are "
            "attached to it. Paste or upload genuine reviews below, or view the labelled demo data.")
    tab1, tab2, tab3 = st.tabs(["Paste reviews", "Upload CSV", "Demo data"])
    with tab1:
        text = st.text_area("One review per line", height=180, key="paste_reviews")
        if st.button("Analyse pasted reviews"):
            show_analysis(analyse_reviews(text.splitlines()))
    with tab2:
        st.caption("CSV needs a 'review_text' column and optionally a 'rating' column.")
        up = st.file_uploader("Reviews CSV", type="csv")
        if up is not None:
            try:
                df = pd.read_csv(up)
                if "review_text" not in df.columns:
                    st.error("The CSV must contain a 'review_text' column.")
                else:
                    ratings = df["rating"].tolist() if "rating" in df.columns else None
                    show_analysis(analyse_reviews(df["review_text"].tolist(), ratings))
            except Exception as exc:
                st.error(f"Could not read that file: {exc}")
    with tab3:
        demo = get_demo_reviews()
        if demo.empty:
            st.info("No demonstration data file found.")
        else:
            pid = st.selectbox("Demo product ID", sorted(demo["product_id"].unique()))
            name = get_catalogue().set_index("product_id")["product_name"].get(pid, "")
            st.caption(f"Catalogue entry: {name}")
            show_analysis(analyse_product_reviews(demo, pid, is_demo=True))


def page_about():
    st.markdown("""
#### About Price Pilot
Shopping sites rely on keywords, so *"furry handbag, not brown"* can return brown bags. Price Pilot
reads what you want **and** what you want to avoid, removes unsuitable products first, then ranks
what is left with an explainable score.

**Technology:** Python, Streamlit, Pandas, SQLite, Plotly. Requirement understanding uses
transparent rule-based NLP (vocabulary, synonyms, negation scopes, regular expressions) - no paid AI API.

**Current limitations**
- The 500 catalogue entries are marketplace *search terms*, not verified product listings.
- No live prices, discounts, ratings or reviews are available; Price Pilot shows
  "Check retailer for current price" and never invents data.
- Review analysis works only on review text you supply (or clearly labelled demo data).
- Rule-based parsing understands English shopping phrases, not every possible sentence.
- Live price comparison needs an authorised data source - the architecture is ready for one.
""")


# ---------------------------------------------------------------- main
def main():
    init_state()
    header()
    with st.sidebar:
        st.radio("Navigate", PAGES, key="nav")
        st.caption("Prices and reviews are never fabricated. Unknown means unknown.")
    {"Home": page_home, "Requirement Analysis": page_analysis, "Search Results": page_results,
     "Comparison": page_comparison, "Review Insights": page_reviews, "About": page_about
     }[st.session_state.nav]()


main()
