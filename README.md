# PM Surya Ghar — Registered Vendor Intelligence Pipeline

> **A production-grade web scraper and data pipeline** for extracting district-wise solar vendor registration data from India's [PM Surya Ghar: Muft Bijli Yojana](https://pmsuryaghar.gov.in) portal.

---

## 🎯 Project Overview

The PM Surya Ghar scheme aims to install rooftop solar panels on 1 crore (10 million) households across India. This project programmatically extracts the **complete vendor registry** — including district-level installation counts and capacity — across all **36 states/UTs** and **~790 districts**.

### Key Metrics (Latest Scrape)
| Metric | Value |
|--------|-------|
| Total vendor-district records | **984,397** |
| Unique states/UTs covered | **36** |
| Unique districts covered | **788** |
| Unique registered vendors | **26,975** |
| Failed districts | **0** |

---

## 📁 Project Structure

```
pm_surya_ghar/
├── config.py              # Central configuration (paths, URLs, tuning)
├── requirements.txt       # Pinned Python dependencies
├── .gitignore
│
├── src/
│   ├── __init__.py
│   ├── scraper.py         # Production scraper (async Playwright)
│   └── utils.py           # Logging, CSV I/O, validation helpers
│
├── data/                  # Output datasets (gitignored)
│   ├── vendors_districtwise.csv
│   └── vendors_districtwise.xlsx
│
├── logs/                  # Run logs and failure reports
│   ├── scraper.log
│   └── failed_districts.csv
│
├── notebooks/             # Exploratory analysis
│   └── 01_data_overview.ipynb
│
└── docs/
    └── methodology.md     # Technical deep-dive
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Playwright (Chromium)

### Installation
```bash
# Clone the repository
git clone <repo-url>
cd pm_surya_ghar

# Install dependencies
pip install -r requirements.txt

# Install Playwright browsers (one-time)
playwright install chromium
```

### Run the Scraper
```bash
# Full scrape — all 36 states, ~790 districts
python -m src.scraper

# The scraper supports automatic resume:
# If interrupted, simply re-run and it picks up where it left off.
```

### Configuration
All parameters are in `config.py`:

```python
HEADLESS       = True          # Set False to watch the browser
SKIP_STATES    = set()         # Add state names (UPPERCASE) to skip
RETRY_ATTEMPTS = 2             # Retries per district on failure
DISTRICT_DELAY = (0.3, 0.8)   # Politeness delay between requests
```

---

## 🏗️ Architecture & Methodology

### The Challenge
The PM Surya Ghar portal is a **single-page Angular application** with PrimeNG dropdowns. Traditional HTTP scraping fails because:
1. Vendor data is loaded via authenticated XHR calls
2. Sessions are managed by Angular's internal state
3. The API returns district-level metrics only when queried in context

### The Solution
```
┌─────────────────────┐    ┌──────────────────────┐    ┌─────────────────┐
│  Playwright Browser  │───▶│  Select State/District│───▶│  Click "Apply"  │
│  (headless Chromium) │    │  via PrimeNG dropdowns│    │                 │
└─────────────────────┘    └──────────────────────┘    └────────┬────────┘
                                                                │
                           ┌──────────────────────┐             │
                           │  Intercept XHR resp   │◀────────────┘
                           │  getVendorByState...  │
                           └──────────┬───────────┘
                                      │
                           ┌──────────▼───────────┐
                           │  Extract per-vendor:  │
                           │  • Vendor details     │
                           │  • District installs  │
                           │  • District capacity  │
                           └──────────┬───────────┘
                                      │
                           ┌──────────▼───────────┐
                           │  Append to CSV        │
                           │  (streaming write)    │
                           └──────────────────────┘
```

### Critical Design Decision: `districtwiseInstallationAndCapacity`
The API returns **three** installation/capacity objects per vendor:
- `nationwiseInstallationAndCapacity` — total across India
- `statewiseInstallationAndCapacity` — total in the queried state
- `districtwiseInstallationAndCapacity` — total in the queried district

We exclusively use the **district-wise** field to prevent inflated double-counting. This ensures that a vendor operating in 30 districts doesn't have their nationwide 500 installations reported 30 times.

---

## 📊 Output Schema

| Column | Type | Description |
|--------|------|-------------|
| `state_name` | str | State / Union Territory name |
| `district_name` | str | District name |
| `vendor_id` | int | Unique vendor identifier |
| `vendor_name` | str | Registered company/firm name |
| `address` | str | Registered business address |
| `contact_number` | str | Contact phone number |
| `district_installations` | int | Installations completed **in this district** |
| `district_capacity_kw` | float | Installed capacity (kW) **in this district** |
| `contact_email` | str | Contact email address |
| `rating` | float | Consumer rating (1–5 scale) |
| `website_url` | str | Vendor website |

---

## 🛡️ Resilience Features

- **Auto-resume**: Reads existing CSV to skip already-scraped (state, district) pairs
- **Session recovery**: Detects HTTP 401 and refreshes the browser session
- **Structured logging**: Dual output to console + rotated log file
- **Failure tracking**: Every failed district is logged to `failed_districts.csv`
- **Polite scraping**: Configurable random delays between requests

---

## ⚖️ Disclaimer

This project scrapes **publicly available data** from the PM Surya Ghar portal for **academic and research purposes only**. The portal data is published by the Ministry of New and Renewable Energy, Government of India. Please use responsibly and in compliance with the portal's terms of service.

---

## 📄 License

This project is part of an academic portfolio. See individual file headers for details.
