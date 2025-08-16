from playwright.sync_api import sync_playwright
import time
import random
import csv
import re
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Optional

from dotenv import load_dotenv
import os

load_dotenv()
# Define LinkedIn credentials
linkedin_email = os.getenv("LINKEDIN_EMAIL")
linkedin_password = os.getenv("LINKEDIN_PASSWORD")

# URL of the LinkedIn profile's activity feed
PROFILE_ACTIVITY_URL = "https://www.linkedin.com/in/arpitarawal/recent-activity/all/"
PROFILE_ACTIVITY_URL = "https://www.linkedin.com/in/udaykiranch/recent-activity/all/"

# Time window (in hours) for filtering posts.  Adjust as needed.
HOURS_THRESHOLD = 48  # last 24 hours

def relative_time_to_datetime(relative: str) -> Optional[datetime]:
    match = re.match(r"(\d+)\s*(mo|[smhdwy])$", relative.lower())
    if not match:
        return None
    quantity, unit = int(match.group(1)), match.group(2)
    now = datetime.now(timezone.utc)
    if unit == "s":
        delta = timedelta(seconds=quantity)
    elif unit == "m":      # minutes
        delta = timedelta(minutes=quantity)
    elif unit == "h":
        delta = timedelta(hours=quantity)
    elif unit == "d":
        delta = timedelta(days=quantity)
    elif unit == "w":
        delta = timedelta(weeks=quantity)
    elif unit == "mo":     # months (approx)
        delta = timedelta(days=30 * quantity)
    elif unit == "y":
        delta = timedelta(days=365 * quantity)
    else:
        return None
    return now - delta



def scrape_linkedin() -> List[Dict[str, str]]:
    """Log in to LinkedIn, navigate to the profile activity feed, extract posts, and return them as a list."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()

        # Step 1: Navigate to LinkedIn login page and sign in
        page.goto("https://www.linkedin.com/login")
        page.wait_for_selector("input#username")
        page.fill("input#username", linkedin_email)
        page.fill("input#password", linkedin_password)
        page.click("button[type='submit']")
        time.sleep(10)  # Wait for login to complete

        # Step 2: Navigate to the profile's 'Recent Activity' page
        page.goto(PROFILE_ACTIVITY_URL)

        # Step 3: Scroll to load more posts (adjust the range for more scrolling)
        for _ in range(3):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(3)  # Give the page time to load posts

        # Step 4: Extract posts
        post_containers = page.query_selector_all("div.feed-shared-update-v2")
        results: List[Dict[str, str]] = []
        cutoff = datetime.now(timezone.utc) - timedelta(hours=HOURS_THRESHOLD)

        for container in post_containers:
            # Extract author
            author_el = container.query_selector("span.feed-shared-actor__name")
            author = author_el.inner_text().strip() if author_el else ""

            # Extract relative time and convert to datetime
            # Extract relative time
            timestamp_el = container.query_selector(
                "span.update-components-actor__sub-description span[aria-hidden='true']")
            print(timestamp_el)
            relative_time = timestamp_el.inner_text().strip() if timestamp_el else ""
            relative_time = relative_time.split("•", 1)[0].strip()  # <— add this
            print("relative time",relative_time)

            # Convert relative time to datetime
            post_time: Optional[datetime] = None
            if relative_time:
                # The relative time will be in formats like "15m", "2d", etc.
                time_match = re.search(r"\b(\d+)\s*(mo|[smhdwy])\b", relative_time.lower())
                if time_match:
                    num = int(time_match.group(1))
                    unit = time_match.group(2)
                    post_time = relative_time_to_datetime(f"{num}{unit}")

            # Skip posts older than the threshold
            if post_time and post_time < cutoff:
                continue

            # Extract post text (try multiple selectors)
            text_el = (
                container.query_selector("span.break-words")
                or container.query_selector("div.update-components-text")
                or container.query_selector("div.feed-shared-update-v2__description-wrapper")
            )
            text = text_el.inner_text().strip() if text_el else ""

            # Extract the link to the post
            link_el = container.query_selector("a.app-aware-link")
            link = link_el.get_attribute("href").strip() if link_el else ""

            # Extract reposted status
            reposted = False
            reposted_el = container.query_selector("span.update-components-header__text-view")
            if reposted_el and "reposted this" in reposted_el.inner_text().strip():
                reposted = True

            # Append reposted status to the results
            results.append(
                {
                    "author": author,
                    "relative_time": relative_time,
                    "post_time_utc": post_time.isoformat() if post_time else "",
                    "text": text,
                    "link": link,
                    "reposted": reposted,  # Add reposted status
                }
            )

        browser.close()
        return results

def save_to_csv(posts: List[Dict[str, str]], filename: str = "linkedin_posts.csv") -> None:
    """Save the list of post dictionaries to a CSV file."""
    if not posts:
        print("No posts to save.")
        return
    with open(filename, "w", newline="", encoding="utf-8") as csvfile:
        fieldnames = posts[0].keys()
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for post in posts:
            writer.writerow(post)
    print(f"Saved {len(posts)} posts to {filename}")

# Run the scraper and save results
if __name__ == "__main__":
    posts = scrape_linkedin()
    print(posts)
    save_to_csv(posts)
