"""Price comparison architecture.

The catalogue only contains marketplace SEARCH links, so no prices exist by
default. Verified offers (from an authorised API, feed or manual entry) go into
data/verified_offers.csv. To connect a real source later, subclass PriceSource
and return a DataFrame with OFFER_COLUMNS - nothing else in the app changes.
"""
from typing import Dict, List, Optional

import pandas as pd

from src import database
from src.database import DATA_DIR

OFFERS_CSV = DATA_DIR / "verified_offers.csv"
OFFER_COLUMNS = ["product_id", "retailer", "product_title", "price_inr", "discount_percent",
                 "product_url", "last_updated", "quality_score"]
NO_PRICE_MESSAGE = "Check retailer for current price"
LIVE_PRICE_NOTICE = ("Live price comparison needs a supported product data source (an authorised "
                     "retailer API or price feed). This catalogue only holds marketplace search "
                     "links, so Price Pilot shows no prices and invents none. Add verified rows "
                     "to data/verified_offers.csv to enable comparison.")


def empty_offers() -> pd.DataFrame:
    return pd.DataFrame(columns=OFFER_COLUMNS)


def validate_offers(df: Optional[pd.DataFrame]) -> pd.DataFrame:
    """Keep only rows with a usable positive price; add missing optional columns."""
    if df is None or df.empty:
        return empty_offers()
    df = df.copy()
    for col in OFFER_COLUMNS:
        if col not in df.columns:
            df[col] = None
    df["price_inr"] = pd.to_numeric(df["price_inr"], errors="coerce")
    df["discount_percent"] = pd.to_numeric(df["discount_percent"], errors="coerce")
    df["quality_score"] = pd.to_numeric(df["quality_score"], errors="coerce").clip(0, 1)
    df = df[df["price_inr"].notna() & (df["price_inr"] > 0)
            & df["product_id"].notna() & df["retailer"].notna()]
    return df[OFFER_COLUMNS].reset_index(drop=True)


class PriceSource:
    """Interface for any source of verified offers."""

    def get_offers(self) -> pd.DataFrame:
        raise NotImplementedError


class CsvPriceSource(PriceSource):
    def __init__(self, path=OFFERS_CSV):
        self.path = path

    def get_offers(self) -> pd.DataFrame:
        try:
            return validate_offers(pd.read_csv(self.path))
        except Exception:
            return empty_offers()


class DatabasePriceSource(PriceSource):
    def get_offers(self) -> pd.DataFrame:
        try:
            return validate_offers(database.load_offers())
        except Exception:
            return empty_offers()


def load_offers(source: Optional[PriceSource] = None) -> pd.DataFrame:
    """Load verified offers and mirror them into SQLite (best effort)."""
    offers = (source or CsvPriceSource()).get_offers()
    try:
        database.save_offers(offers)
    except Exception:
        pass  # read-only file systems must not break the app
    return offers


def lowest_price_lookup(offers: Optional[pd.DataFrame]) -> Dict[str, dict]:
    """product_id -> cheapest verified offer."""
    lookup: Dict[str, dict] = {}
    if offers is None or offers.empty:
        return lookup
    for pid, group in offers.groupby("product_id"):
        best = group.sort_values("price_inr").iloc[0]
        lookup[str(pid)] = {
            "price": float(best["price_inr"]), "retailer": best["retailer"],
            "url": best["product_url"], "last_updated": best["last_updated"],
            "quality_score": None if pd.isna(best["quality_score"]) else float(best["quality_score"]),
        }
    return lookup


def format_price(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return NO_PRICE_MESSAGE
    return f"₹{value:,.0f}"


def build_comparison_table(offers: Optional[pd.DataFrame], product_ids: List[str],
                           catalogue: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """Verified offers for chosen products (discount shown only when supplied)."""
    columns = ["Product ID", "Product", "Retailer", "Listing title", "Price (₹)",
               "Discount (%)", "URL", "Last updated"]
    if offers is None or offers.empty or not product_ids:
        return pd.DataFrame(columns=columns)
    subset = offers[offers["product_id"].isin(product_ids)].copy()
    if subset.empty:
        return pd.DataFrame(columns=columns)
    names = {}
    if catalogue is not None and not catalogue.empty:
        names = dict(zip(catalogue["product_id"], catalogue["product_name"]))
    subset["Product"] = subset["product_id"].map(names).fillna(subset["product_id"])
    table = subset.rename(columns={
        "product_id": "Product ID", "retailer": "Retailer", "product_title": "Listing title",
        "price_inr": "Price (₹)", "discount_percent": "Discount (%)", "product_url": "URL",
        "last_updated": "Last updated"})
    return table[columns].sort_values(["Product ID", "Price (₹)"]).reset_index(drop=True)


def price_chart(table: pd.DataFrame):
    """Plotly grouped bar chart of verified prices, or None if there is nothing to plot."""
    if table is None or table.empty:
        return None
    import plotly.express as px
    fig = px.bar(table, x="Product", y="Price (₹)", color="Retailer", barmode="group",
                 title="Verified prices by retailer")
    fig.update_layout(template="plotly_white", margin=dict(t=50, b=10))
    return fig
