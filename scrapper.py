from playwright.sync_api import sync_playwright
import time
import csv
import re
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Optional, Tuple
from dotenv import load_dotenv
import os


def relative_time_to_datetime(relative: str) -> Optional[datetime]:
    m = re.match(r"(\d+)\s*(mo|[smhdwy])$", relative.lower())
    if not m:
        return None
    q, unit = int(m.group(1)), m.group(2).lower()
    now = datetime.now(timezone.utc)
    if unit == "s":
        d = timedelta(seconds=q)
    elif unit == "m":
        d = timedelta(minutes=q)
    elif unit == "h":
        d = timedelta(hours=q)
    elif unit == "d":
        d = timedelta(days=q)
    elif unit == "w":
        d = timedelta(weeks=q)
    elif unit == "mo":
        d = timedelta(days=30 * q)
    elif unit == "y":
        d = timedelta(days=365 * q)
    else:
        return None
    return now - d


def _scrape_profile_on_current_page(page, profile_name: str, cutoff: datetime) -> List[Dict[str, str]]:
    """Assumes you're already logged in. Navigates to the profile and scrapes posts."""
    url = f"https://www.linkedin.com/in/{profile_name}/recent-activity/all/"
    page.goto(url)
    try:
        page.wait_for_selector("div.feed-shared-update-v2", timeout=15000)
    except Exception:
        # sometimes content is delayed; give it a nudge
        page.wait_for_timeout(2000)

    # Scroll to load a bit more
    for _ in range(3):
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(1200)

    containers = page.query_selector_all("div.feed-shared-update-v2")
    results: List[Dict[str, str]] = []

    for c in containers:
        # Author
        author_el = c.query_selector("span.feed-shared-actor__name")
        author = author_el.inner_text().strip() if author_el else ""

        # Relative time
        ts_el = c.query_selector("span.update-components-actor__sub-description span[aria-hidden='true']")
        relative_time = ts_el.inner_text().strip() if ts_el else ""
        relative_time = relative_time.split("•", 1)[0].strip()

        post_time: Optional[datetime] = None
        if relative_time:
            m = re.search(r"\b(\d+)\s*(mo|[smhdwy])\b", relative_time.lower())
            if m:
                num, unit = int(m.group(1)), m.group(2)
                post_time = relative_time_to_datetime(f"{num}{unit}")

        if post_time and post_time < cutoff:
            continue

        # Text
        text_el = (
            c.query_selector("span.break-words")
            or c.query_selector("div.update-components-text")
            or c.query_selector("div.feed-shared-update-v2__description-wrapper")
        )
        text = text_el.inner_text().strip() if text_el else ""

        # Link
        link_el = c.query_selector("a.app-aware-link")
        link = link_el.get_attribute("href").strip() if link_el else ""

        # Repost?
        reposted = False
        rep_el = c.query_selector("span.update-components-header__text-view")
        if rep_el and "reposted this" in rep_el.inner_text().strip():
            reposted = True

        results.append(
            {
                "author": author,
                "relative_time": relative_time,
                "post_time_utc": post_time.isoformat() if post_time else "",
                "text": text,
                "link": link,
                "reposted": reposted,
            }
        )

    return results


def scrape_posts_batch(profiles: List[Tuple[str, str]], HOURS_THRESHOLD: int) -> Dict[str, List[Dict[str, str]]]:
    """
    Log in once, visit each profile in `profiles`, and scrape posts.
    `profiles` is a list of (profile_name, output_csv_path).
    Returns dict: {profile_name: [rows...]}

    Example:
        profiles = [("arpitarawal", "arpita_posts.csv"), ("udaykiranch", "uday_posts.csv")]
        all_rows = scrape_posts_batch(profiles, HOURS_THRESHOLD=24)
    """
    load_dotenv()
    email = os.getenv("LINKEDIN_EMAIL")
    password = os.getenv("LINKEDIN_PASSWORD")
    if not email or not password:
        raise RuntimeError("Set LINKEDIN_EMAIL and LINKEDIN_PASSWORD in your environment / .env")

    cutoff = datetime.now(timezone.utc) - timedelta(hours=HOURS_THRESHOLD)
    out: Dict[str, List[Dict[str, str]]] = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()

        # Login once
        page.goto("https://www.linkedin.com/login")
        page.fill("input#username", email)
        page.fill("input#password", password)
        page.click("button[type='submit']")
        time.sleep(10)

        # Loop profiles without logging in again
        for profile_name, output_path in profiles:
            rows = _scrape_profile_on_current_page(page, profile_name, cutoff)
            out[profile_name] = rows

            # write per-profile CSV if a path is provided
            if rows and output_path:
                fieldnames = list(rows[0].keys())
                os.makedirs(os.path.dirname(os.path.abspath(output_path)) or ".", exist_ok=True)
                with open(output_path, "w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=fieldnames)
                    w.writeheader()
                    w.writerows(rows)
                print(f"[{profile_name}] saved {len(rows)} rows → {output_path}")
            else:
                print(f"[{profile_name}] no rows")

        browser.close()

    return out


# Backwards-compatible single-profile function (still logs in once internally)
def scrape_post(profile_name: str, HOURS_THRESHOLD: int, output_file_path: str):
    data = scrape_posts_batch([(profile_name, output_file_path)], HOURS_THRESHOLD)
    return data.get(profile_name, [])
