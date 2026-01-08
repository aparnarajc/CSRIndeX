# =========================
# CSRIndeX
# =========================

import os
import re
import math
import time
import requests
import pandas as pd
import nltk

from sec_edgar_downloader import Downloader
from nltk.corpus import stopwords

# -------------------------
# NLTK setup
# -------------------------
nltk.download("stopwords", quiet=True)

# -------------------------
# SEC API setup
# -------------------------

SEC_HEADERS = {
    "User-Agent": "CSRIndeX research"
}

# -------------------------
# SEC helpers
# -------------------------

_CIK_CACHE = None
_NET_INCOME_CACHE = {}

def get_cik_from_ticker(ticker):
    """
    Resolve ticker to CIK using SEC mapping.
    Cached after first download.
    """
    global _CIK_CACHE

    if _CIK_CACHE is None:
        url = "https://www.sec.gov/files/company_tickers.json"
        _CIK_CACHE = requests.get(url, headers=SEC_HEADERS).json()

    for entry in _CIK_CACHE.values():
        if entry["ticker"].upper() == ticker.upper():
            return str(entry["cik_str"]).zfill(10)

    return None


def get_net_income_by_fy(ticker):
    """
    Return a dict: { fiscal_year : net_income }
    using SEC XBRL Company Facts API.
    """
    if ticker in _NET_INCOME_CACHE:
        return _NET_INCOME_CACHE[ticker]

    cik = get_cik_from_ticker(ticker)
    if cik is None:
        return {}

    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    resp = requests.get(url, headers=SEC_HEADERS)

    if resp.status_code != 200:
        return {}

    facts = resp.json().get("facts", {})
    gaap = facts.get("us-gaap", {})
    net_income = gaap.get("NetIncomeLoss", {})

    units = net_income.get("units", {}).get("USD", [])

    fy_map = {}

    for item in units:
        if (
            item.get("form") == "10-K"
            and item.get("fp") == "FY"
            and "fy" in item
        ):
            fy_map[item["fy"]] = int(item["val"])

    _NET_INCOME_CACHE[ticker] = fy_map
    return fy_map

# -------------------------
# Filing helpers
# -------------------------

def extract_year_from_accession(accession):
    try:
        year_suffix = int(accession.split("-")[1])
        return 1900 + year_suffix if year_suffix >= 90 else 2000 + year_suffix
    except:
        return None

def extract_report_year(text):
    match = re.search(r"CONFORMED PERIOD OF REPORT:\s*(\d{8})", text)
    return int(match.group(1)[:4]) if match else None

# -------------------------
# CSR text and metrics
# -------------------------

def extract_csr_text(text, keywords):
    return " ".join(
        line for line in text.split("\n")
        if any(k in line.lower() for k in keywords)
    )

def clean_and_tokenize(text):
    text = re.sub(r"[^a-z\s]", " ", text.lower())
    tokens = text.split()
    stop_words = set(stopwords.words("english"))
    return [t for t in tokens if t not in stop_words]

def disclosure_quality(tokens, indicators):
    return sum(
        any(k in tokens for k in keywords)
        for keywords in indicators.values()
    ) / len(indicators)

def thematic_balance(tokens, indicators):
    counts = [sum(t in keywords for t in tokens)
              for keywords in indicators.values()]
    total = sum(counts)
    if total == 0:
        return 0.0
    entropy = -sum(
        (c / total) * math.log(c / total)
        for c in counts if c > 0
    )
    return entropy / math.log(len(counts))

# -------------------------
# Core single-firm engine
# -------------------------

def run_csrindex(
    ticker,
    csr_target_pct,
    start_year=None,
    end_year=None
):
    """
    Core CSRIndeX engine for a single ticker.
    Fiscal-year aligned.
    """

    ticker = ticker.upper()

    csr_keywords = [
        "sustainability", "sustainable", "environment",
        "climate", "carbon", "emission", "energy",
        "employee", "workforce", "diversity",
        "community", "health", "safety",
        "governance", "ethics", "compliance"
    ]

    csr_indicators = {
        "environment": ["environment", "climate", "carbon", "emission", "energy"],
        "social": ["employee", "workforce", "diversity", "community", "health", "safety"],
        "governance": ["governance", "ethics", "compliance"]
    }

    # Download filings
    dl = Downloader(".", "your_email@domain.com")
    dl.get("10-K", ticker)

    base_path = f"sec-edgar-filings/{ticker}/10-K"

    if not os.path.exists(base_path):
        return pd.DataFrame([{
            "ticker": ticker,
            "status": "Ticker not found or no SEC filings available"
        }])

    filings = os.listdir(base_path)
    net_income_fy = get_net_income_by_fy(ticker)

    results = []

    for filing in filings:
        filing_year = extract_year_from_accession(filing)

        if filing_year is None:
            continue
        if start_year and filing_year < start_year:
            continue
        if end_year and filing_year > end_year:
            continue

        filing_path = os.path.join(base_path, filing)
        report_file = os.path.join(filing_path, "full-submission.txt")

        if not os.path.exists(report_file):
            continue

        with open(report_file, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()

        report_year = extract_report_year(text)

        # --- Fiscal-year aligned net income ---
        net_profit = net_income_fy.get(report_year)

        if net_profit is None:
            status = "Net profit not available for FY"
            csr_target_amount = None
        else:
            status = "OK"
            csr_target_amount = (csr_target_pct / 100) * net_profit

        csr_text = extract_csr_text(text, csr_keywords)
        tokens = clean_and_tokenize(csr_text)

        dq = disclosure_quality(tokens, csr_indicators)
        tb = thematic_balance(tokens, csr_indicators)

        results.append({
            "ticker": ticker,
            "fiscal_year": report_year,
            "net_profit_usd": net_profit,
            "csr_target_pct": csr_target_pct,
            "csr_target_amount_usd": csr_target_amount,
            "DQ": dq,
            "TB": tb,
            "CSRIndeX": 0.4 * dq + 0.6 * tb,
            "status": status
        })

    if not results:
        return pd.DataFrame([{
            "ticker": ticker,
            "status": "No filings in specified year range"
        }])

    return pd.DataFrame(results).sort_values("fiscal_year")

# -------------------------
# For batch running - for both single and multi-company
# -------------------------

def csrindex(
    tickers,
    csr_target_pct=2.0,
    start_year=None,
    end_year=None,
    output_file="csrindex_output.csv"
):
    """
    Unified CSRIndeX interface.
    tickers must be provided as a list.
    """

    if not isinstance(tickers, list):
        raise TypeError("Tickers must be provided as a list, e.g. ['AAPL']")

    all_results = []

    for ticker in tickers:
        df = run_csrindex(
            ticker=ticker,
            csr_target_pct=csr_target_pct,
            start_year=start_year,
            end_year=end_year
        )
        all_results.append(df)

    final_df = pd.concat(all_results, ignore_index=True)
    final_df.to_csv(output_file, index=False)
    return final_df
