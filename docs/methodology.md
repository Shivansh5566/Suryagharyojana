# Methodology — Technical Deep-Dive

## 1. Problem Statement

The **PM Surya Ghar: Muft Bijli Yojana** portal provides a public registry of empanelled solar vendors searchable by state and district. However:

- There is no bulk download or public API
- The portal is a Single-Page Application (Angular + PrimeNG)
- Data is loaded dynamically via authenticated XHR requests
- Vendor metrics come in three scopes (nation / state / district) and the correct scope must be selected deliberately

## 2. Approach Evolution

### Phase 1 — Naïve HTTP Requests (Failed)
Direct `requests`/`httpx` calls to the vendor API returned `401 Unauthorized` because the portal uses session-based authentication that Angular manages internally.

### Phase 2 — API Intercept via Playwright
Using Playwright to load the portal, we intercepted the `getStateDistrict` API response to obtain the state/district mapping with internal IDs. We then made programmatic POST requests using Playwright's `page.request` context (which carries the browser's session cookies). **This worked for some states but hit `401` errors for others due to session expiry.**

### Phase 3 — Full UI Automation (Production)
The final approach uses **UI interaction** to maintain a valid session:
1. Open the portal in headless Chromium
2. Click the State dropdown → select a state
3. Click the District dropdown → select a district
4. Click "Apply" → intercept the XHR response
5. Parse the JSON and extract `districtwiseInstallationAndCapacity`

This approach is slower (~30 min for all districts) but achieves **100% success rate** because the browser maintains a valid Angular session throughout.

## 3. The District-Wise Data Fix

### The Bug
Early versions extracted `nationwiseInstallationAndCapacity`, which reports a vendor's **total** installations across all of India. When queried per-district, this meant a vendor with 500 installations nationwide would show "500" in every single district they operate in — a massive double-counting problem.

### The Fix
The API response includes three installation objects:

```json
{
  "nationwiseInstallationAndCapacity": {
    "installationCount": 500,    // ← WRONG for district analysis
    "installedCapacity": 2000
  },
  "statewiseInstallationAndCapacity": {
    "installationCount": 120,
    "installedCapacity": 480
  },
  "districtwiseInstallationAndCapacity": {
    "installationCount": 15,     // ← CORRECT
    "installedCapacity": 60
  }
}
```

We exclusively extract `districtwiseInstallationAndCapacity` to ensure each row reflects only the installations attributable to that specific district.

## 4. Resilience Mechanisms

| Mechanism | Implementation |
|-----------|---------------|
| **Resume** | On startup, reads existing CSV to build a set of `(state, district)` pairs; skips any already-processed pairs |
| **Retry** | Each district gets N attempts (configurable); exponential backoff on failure |
| **Session Recovery** | On HTTP 401, reloads the page and re-selects the current state before retrying |
| **Failure Logging** | Failed districts are logged to `failed_districts.csv` for targeted re-scraping |
| **Streaming Writes** | Each vendor row is appended immediately (no in-memory accumulation) to prevent data loss on crash |

## 5. Data Validation

After scraping, the pipeline runs `validate_dataset()` which checks:
- Total row count
- Unique state / district / vendor counts
- Null vendor names
- Installation and capacity totals

These stats are logged and can be used for regression testing between scrape runs.
