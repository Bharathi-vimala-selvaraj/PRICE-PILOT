# 🛍️ Price Pilot
### Your Needs. Your Budget. The Best Deal.

<p align="center">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=24&pause=1000&color=36BCF7&center=true&vCenter=true&width=700&lines=Shop+Smarter%2C+Not+Harder!;Your+Preferences+Matter.;Find+Products+That+Match+Your+Needs.;Smart+Discovery.+Better+Decisions." alt="Animated Price Pilot tagline" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9%2B-blue?logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/Streamlit-Application-FF4B4B?logo=streamlit&logoColor=white" />
  <img src="https://img.shields.io/badge/Pandas-Data%20Processing-150458?logo=pandas&logoColor=white" />
  <img src="https://img.shields.io/badge/SQLite-Database-003B57?logo=sqlite&logoColor=white" />
  <img src="https://img.shields.io/badge/Pytest-Testing-0A9EDC?logo=pytest&logoColor=white" />
</p>

---

## 💡 About the Project

**Price Pilot** is a Python-based intelligent shopping discovery platform designed to solve a common problem in online shopping: finding products that match both a user's preferences and budget.

Traditional shopping platforms primarily depend on keyword-based searches. Price Pilot takes a different approach by understanding what users **want** and, more importantly, what they **don't want**.

It processes natural-language requirements, identifies product attributes, applies mandatory exclusion rules, and ranks suitable products using an explainable recommendation algorithm.

### 🎯 The Idea Behind Price Pilot

Imagine searching for:

> "I want a stylish furry handbag. I don't want brown. My budget is ₹1,000."

Price Pilot interprets the requirement as:

| Parameter | Extracted Requirement |
|---|---|
| 🛍️ Category | Handbag |
| 💖 Desired attributes | Stylish, Furry |
| 🚫 Excluded attributes | Brown |
| 💰 Budget | ₹1,000 |

Instead of simply matching keywords, the system eliminates products containing explicitly unwanted attributes before evaluating the remaining products.

**The goal: Recommendations based on what users actually need, not just what they search for.**

---

## ✨ Key Features

| Feature | Description |
|---|---|
| 🧠 Natural Language Processing | Extracts product categories, preferences, exclusions, synonyms and budget constraints. |
| 🚫 Smart Exclusion Filtering | Removes products containing explicitly unwanted attributes before scoring. |
| ⭐ Explainable Recommendation Engine | Ranks eligible products using weighted scoring criteria. |
| 🛒 500-Entry Product Catalogue | Generates a structured product catalogue with Amazon India and Flipkart search links. |
| 📝 Review Intelligence | Identifies common themes, complaints and summaries from user-provided review text. |
| 💰 Price Comparison Framework | Supports verified retailer offers through a modular price-source architecture. |
| 📊 Interactive Dashboard | Provides requirement analysis, search results, comparison, review insights and project information. |

---

## ⚙️ How Price Pilot Works

The application follows a structured product-discovery pipeline.

```mermaid
flowchart TD
    A["🗣️ User Requirement"] --> B["🧠 Natural Language Parsing"]
    B --> C["🔍 Extract Category, Budget and Attributes"]
    C --> D["🚫 Apply Mandatory Exclusions"]
    D --> E["🛍️ Filter Eligible Products"]
    E --> F["⭐ Weighted Recommendation Scoring"]
    F --> G["📊 Rank and Explain Results"]
    G --> H["💰 Product Discovery and Comparison"]

    style A fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    style D fill:#fee2e2,stroke:#dc2626,color:#991b1b
    style F fill:#fef3c7,stroke:#d97706,color:#92400e
    style H fill:#dcfce7,stroke:#16a34a,color:#166534
```

### ⭐ Recommendation Algorithm

Price Pilot uses a weighted recommendation model to evaluate eligible products.

| Evaluation Criteria | Weight |
|---|---:|
| 🎯 Preference Matching | 40% |
| ⭐ Reviews | 25% |
| 💎 Value for Money | 20% |
| 🏆 Quality Indicators | 15% |
| **Total** | **100%** |

**What makes it interesting?**

- Mandatory exclusions are applied before recommendation scoring.
- Products are evaluated using multiple criteria instead of keyword similarity alone.
- Missing data is excluded from scoring.
- Remaining weights are automatically re-normalised.
- Recommendations include explanations to improve transparency.

---

## 🛠️ Technology Stack

<p align="center">
  <img src="https://skillicons.dev/icons?i=python,sqlite,github" alt="Technology icons" />
</p>

| Technology | Application |
|---|---|
| 🐍 Python | Core application logic and business rules |
| 🎨 Streamlit | Interactive user interface |
| 🐼 Pandas | Product catalogue processing and manipulation |
| 🗄️ SQLite | Database operations |
| 📈 Plotly | Data visualization |
| 🧪 Pytest | Application testing |
| 📄 CSV | Product and review data storage |

---

## 🏗️ Project Architecture

```text
Price_Pilot/
│
├── 📄 app.py
├── 📄 generate_catalogue.py
├── 📄 requirements.txt
│
├── 📁 data/
│   ├── products.csv
│   ├── sample_reviews.csv
│   └── verified_offers.csv
│
├── 📁 src/
│   ├── requirement_parser.py
│   ├── product_filter.py
│   ├── recommender.py
│   ├── review_analyzer.py
│   ├── price_comparator.py
│   ├── catalogue_manager.py
│   └── database.py
│
├── 📁 tests/
├── 📁 .streamlit/
└── 📁 .github/
```

### 🔍 Core Modules

| Module | Responsibility |
|---|---|
| `requirement_parser.py` | Natural-language requirement extraction, negation and synonyms |
| `product_filter.py` | Category, budget, attribute and exclusion filtering |
| `recommender.py` | Weighted recommendation scoring and explanations |
| `review_analyzer.py` | Review theme and complaint analysis |
| `price_comparator.py` | Verified retailer offer comparison |
| `catalogue_manager.py` | Catalogue generation, validation and loading |
| `database.py` | SQLite database operations |

The modular architecture separates individual responsibilities, making the application easier to maintain, test and extend.

---

## 🔐 Data Integrity & Reliability

Price Pilot distinguishes between product discovery and verified retailer information.

- 📦 The 500-entry catalogue contains generated product search terms, not verified retailer listings.
- 🔗 Amazon India and Flipkart links lead to product searches.
- 💰 Live prices, discounts, ratings and reviews are not fabricated.
- ✅ Budget eligibility and value-for-money comparisons require verified offer data.
- 📝 Demonstration review data is clearly identified.
- 🔌 The price comparison module is designed to support authorised APIs and retailer feeds.

This approach prioritises transparent recommendations over misleading product claims.

---

## 🚀 Future Enhancements

| Planned Feature | Objective |
|---|---|
| 🌐 Live Price Integration | Connect authorised retailer APIs for real-time pricing. |
| 📉 Price History Tracking | Track historical prices and identify potential deals. |
| 🤖 Advanced NLP | Introduce ML-based natural-language understanding. |
| 🌍 Multilingual Search | Support Indian languages for product discovery. |
| ❤️ Personalised Shopping | Add user accounts, saved preferences and wishlists. |

---

## 💎 Engineering Highlights

Through Price Pilot, the following concepts are brought together in a practical application:

- 🧠 Natural-language processing fundamentals.
- 🔍 Rule-based query interpretation and attribute extraction.
- 🚫 Constraint-based product filtering.
- ⭐ Weighted recommendation algorithms.
- 📊 Explainable decision-making systems.
- 🗄️ Structured data management and SQLite integration.
- 🧩 Modular Python application architecture.
- 🧪 Software testing and validation.

---

<p align="center">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=22&pause=1000&color=36BCF7&center=true&vCenter=true&width=600&lines=Price+Pilot+%F0%9F%9B%8D%EF%B8%8F;Your+Needs.+Your+Budget.+The+Best+Deal." alt="Price Pilot closing animation" />
</p>

<p align="center">
  <b>✨ Smarter Discovery. Meaningful Choices. Better Shopping. ✨</b>
</p>
