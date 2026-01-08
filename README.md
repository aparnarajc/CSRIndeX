## CSRIndeX

CSRIndeX is a Python-based research software for computing normative corporate social responsibility (CSR) spending benchmarks and disclosure-based CSR indices using U.S. SEC Form 10-K filings.

---

## What this software does

- Downloads Form 10-K filings from the SEC EDGAR system
- Extracts CSR-related narrative disclosures
- Computes disclosure-based CSR metrics
- Computes normative CSR spending targets as a percentage of firm profitability

---

## Requirements

- Python 3.8 or later
- Internet connection (for SEC data access)

---

## Installation

Install required packages:

```bash
pip install -r requirements.txt
```
---

## Usage

## Usage

CSRIndeX is designed to be imported and executed from a Python script or interactive environment.

The tickers of Apple Inc. and Microsoft are shown below as an example.  
A single company can be analysed by passing a list of length one.
The user can input the required csr spending percentage and the start and end years for which they want the data.

```python
from csrindex import csrindex

df = csrindex(
    tickers=['AAPL', 'MSFT'],
    csr_target_pct=2.0,
    start_year=2020,
    end_year=2025
)

print(df)


---

## Output

The output is:

The output contains firm-year CSR metrics and is a CSV file and a pandas DataFrame containing:

- ticker
- fiscal_year
- net_profit_usd
- csr_target_pct
- csr_target_amount_usd
- DQ (Disclosure Quality)
- TB (Thematic Balance)
- CSRIndeX
- status

---

## Notes

CSRIndeX does not infer actual CSR expenditure. It computes normative CSR benchmarks based on firm profitability using publicly available SEC data. The fiscal-year net income is obtained from the SEC XBRL Company Facts API using fiscal-year identifiers.

---
