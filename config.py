"""
config.py
---------
Central configuration for the PM Surya Ghar Vendor Scraper.
All paths, URLs, and tuning parameters live here.
"""
from pathlib import Path

# ── Project Paths ────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR     = PROJECT_ROOT / "data"
LOGS_DIR     = PROJECT_ROOT / "logs"

# Output files
OUTPUT_CSV   = DATA_DIR / "vendors_districtwise.csv"
OUTPUT_XLSX  = DATA_DIR / "vendors_districtwise.xlsx"
FAILED_CSV   = LOGS_DIR / "failed_districts.csv"

# ── Target Portal ────────────────────────────────────────────────────
PORTAL_URL   = "https://pmsuryaghar.gov.in/#/registered-vendors"
VENDOR_API   = (
    "https://pmsuryaghar.gov.in/authenticate/api/verifyAccess/"
    "website/api/registeredVendor/getVendorByStateDistrict"
)

# ── Scraper Tuning ───────────────────────────────────────────────────
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)

HEADLESS         = True          # Run browser in headless mode
PAGE_LOAD_WAIT   = 6            # Seconds to wait after page load
DISTRICT_DELAY   = (0.3, 0.8)  # Random delay range between districts (s)
RETRY_ATTEMPTS   = 2            # Retries per district on failure
RESPONSE_TIMEOUT = 25_000       # Timeout for API response (ms)
AUTH_BACKOFF     = 3            # Sleep seconds on 401 before retry

# ── CSV Schema ───────────────────────────────────────────────────────
CSV_HEADERS = [
    "state_name",
    "district_name",
    "vendor_id",
    "vendor_name",
    "address",
    "contact_number",
    "district_installations",
    "district_capacity_kw",
    "contact_email",
    "rating",
    "website_url",
]

# ── States to Skip (already collected in a prior run) ────────────────
# Set to empty set {} to scrape all states.
SKIP_STATES: set[str] = set()
