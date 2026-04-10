"""
scraper.py
----------
Production-grade scraper for the PM Surya Ghar vendor portal.

Strategy:
    1. Launch a headless Chromium browser via Playwright.
    2. Navigate to the Registered Vendors page.
    3. Discover all states from the UI dropdown (no hardcoding).
    4. For each state → district, trigger the portal's own "Apply" button
       and intercept the authenticated XHR response.
    5. Extract the `districtwiseInstallationAndCapacity` object for each
       vendor to get properly district-segregated metrics.
    6. Stream results row-by-row to CSV with built-in resume support.

Usage:
    python -m src.scraper            # from project root
    python src/scraper.py            # direct execution
"""

import asyncio
import logging
import random
import sys
from pathlib import Path

from playwright.async_api import async_playwright

# ── Resolve imports whether run as module or directly ────────────────
_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import config as cfg
from src.utils import (
    append_csv_row,
    export_excel,
    init_csv,
    load_processed_pairs,
    setup_logging,
    validate_dataset,
)

logger = logging.getLogger("pm_surya_ghar")


# ─────────────────────────────────────────────────────────────────────
# Core scraping logic
# ─────────────────────────────────────────────────────────────────────

async def scrape_all_states() -> None:
    """Main entry point: scrape every state/district on the portal."""

    # ── Initialise ───────────────────────────────────────────────────
    setup_logging(cfg.LOGS_DIR)
    logger.info("=" * 60)
    logger.info("PM Surya Ghar — District-wise Vendor Scraper")
    logger.info("=" * 60)

    init_csv(cfg.OUTPUT_CSV, cfg.CSV_HEADERS)
    init_csv(cfg.FAILED_CSV, ["state", "district", "error"])

    processed = load_processed_pairs(cfg.OUTPUT_CSV)

    # ── Launch browser ───────────────────────────────────────────────
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=cfg.HEADLESS)
        ctx = await browser.new_context(user_agent=cfg.USER_AGENT)
        page = await ctx.new_page()

        logger.info(f"Navigating to portal: {cfg.PORTAL_URL}")
        await page.goto(cfg.PORTAL_URL, wait_until="networkidle")
        await asyncio.sleep(cfg.PAGE_LOAD_WAIT)

        # ── Discover dropdowns ───────────────────────────────────────
        dropdowns = page.locator("p-dropdown")
        dd_count = await dropdowns.count()
        logger.debug(f"Found {dd_count} p-dropdown elements on page")

        if dd_count < 4:
            # Fallback: try by formcontrolname
            state_dd = page.locator('p-dropdown[formcontrolname="stateName"]')
            if not await state_dd.count():
                state_dd = page.locator('p-dropdown[formcontrolname="stateId"]')
            dist_dd = page.locator('p-dropdown[formcontrolname="districtName"]')
            if not await dist_dd.count():
                dist_dd = page.locator('p-dropdown[formcontrolname="districtId"]')
            if not await state_dd.count():
                logger.critical("Cannot locate State dropdown. Aborting.")
                await browser.close()
                return
        else:
            # Positional approach (index 2 = State, index 3 = District)
            state_dd = dropdowns.nth(2)
            dist_dd = dropdowns.nth(3)

        # ── Read state list ──────────────────────────────────────────
        states = await _read_dropdown_items(page, state_dd)
        target_states = [
            s for s in states
            if s.upper() not in cfg.SKIP_STATES and "Select" not in s
        ]
        logger.info(f"Targeting {len(target_states)} / {len(states)} states")

        # ── State → District loop ────────────────────────────────────
        scraped_total = 0

        for s_idx, state_name in enumerate(target_states, 1):
            logger.info(f"[{s_idx}/{len(target_states)}] STATE: {state_name}")

            if not await _select_dropdown_item(page, state_dd, state_name):
                continue
            await asyncio.sleep(2)  # wait for districts to populate

            districts = await _read_dropdown_items(page, dist_dd)
            logger.info(f"  → {len(districts)} districts")

            for d_idx, dist_name in enumerate(districts, 1):
                if (state_name, dist_name) in processed:
                    continue

                count = await _scrape_district(
                    page, state_dd, dist_dd,
                    state_name, dist_name,
                    d_idx, len(districts),
                )
                scraped_total += count
                await asyncio.sleep(random.uniform(*cfg.DISTRICT_DELAY))

        await browser.close()

    # ── Post-processing ──────────────────────────────────────────────
    logger.info(f"Scrape complete — {scraped_total:,} new rows written")
    export_excel(cfg.OUTPUT_CSV, cfg.OUTPUT_XLSX)
    stats = validate_dataset(cfg.OUTPUT_CSV)
    logger.info("Done ✓")
    return stats


# ─────────────────────────────────────────────────────────────────────
# Helper functions
# ─────────────────────────────────────────────────────────────────────

async def _read_dropdown_items(page, dropdown) -> list[str]:
    """Open a PrimeNG dropdown, read its items, and close it."""
    await dropdown.click()
    await asyncio.sleep(1)
    elements = await page.locator("li.p-dropdown-item").all()
    items = []
    for el in elements:
        text = await el.text_content()
        if text and "Select" not in text:
            items.append(text.strip())
    await page.keyboard.press("Escape")
    await asyncio.sleep(0.3)
    return items


async def _select_dropdown_item(page, dropdown, label: str) -> bool:
    """Select an item from a PrimeNG dropdown by its visible label."""
    try:
        await dropdown.click()
        await asyncio.sleep(0.5)
        item = page.locator("li.p-dropdown-item").filter(has_text=label).first
        await item.click()
        return True
    except Exception as e:
        logger.warning(f"Could not select '{label}': {e}")
        await page.keyboard.press("Escape")
        return False


async def _scrape_district(
    page, state_dd, dist_dd,
    state_name: str, dist_name: str,
    d_idx: int, d_total: int,
) -> int:
    """Scrape vendor data for a single district. Returns row count."""

    for attempt in range(1, cfg.RETRY_ATTEMPTS + 1):
        try:
            # Select district
            if not await _select_dropdown_item(page, dist_dd, dist_name):
                raise RuntimeError("Dropdown selection failed")
            await asyncio.sleep(0.5)

            # Click Apply and intercept the XHR response
            async with page.expect_response(
                lambda r: "getVendorByStateDistrict" in r.url,
                timeout=cfg.RESPONSE_TIMEOUT,
            ) as resp_info:
                await page.locator('button:has-text("Apply")').first.click()

            resp = await resp_info.value
            if resp.status != 200:
                raise RuntimeError(f"HTTP {resp.status}")

            data = await resp.json()
            vendors = data if isinstance(data, list) else data.get("data", [])

            # Write rows
            count = 0
            for v in vendors:
                vid = str(v.get("vendorId", ""))
                vname = str(v.get("vendorName", ""))
                if not vid and not vname:
                    continue

                dw = v.get("districtwiseInstallationAndCapacity", {}) or {}

                append_csv_row(cfg.OUTPUT_CSV, [
                    state_name,
                    dist_name,
                    vid,
                    vname,
                    str(v.get("address", "")),
                    str(v.get("contactPersonMobile", "")),
                    dw.get("installationCount", 0),
                    dw.get("installedCapacity", 0),
                    str(v.get("contactPersonEmail", "")),
                    str(v.get("rating", "")),
                    str(v.get("websiteUrl", "")),
                ])
                count += 1

            logger.info(
                f"  [{d_idx}/{d_total}] {dist_name}: {count} vendors"
            )
            return count

        except Exception as e:
            logger.warning(
                f"  [{d_idx}/{d_total}] {dist_name} — "
                f"attempt {attempt}/{cfg.RETRY_ATTEMPTS}: {e}"
            )
            await asyncio.sleep(2)

            # Re-authenticate on 401
            if "401" in str(e):
                logger.info("  Session expired — refreshing page")
                await page.reload(wait_until="networkidle")
                await asyncio.sleep(cfg.AUTH_BACKOFF)
                await _select_dropdown_item(page, state_dd, state_name)
                await asyncio.sleep(1.5)

    # All retries exhausted
    logger.error(f"  FAILED: {state_name} → {dist_name}")
    append_csv_row(cfg.FAILED_CSV, [state_name, dist_name, "Max retries exceeded"])
    return 0


# ─────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    asyncio.run(scrape_all_states())
