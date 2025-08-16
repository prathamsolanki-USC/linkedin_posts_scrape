# main.py
from scrapper import scrape_posts_batch   # uses the "login once, visit many" flow
import pandas as pd
from datetime import datetime
from pathlib import Path
from datetime import datetime
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

PROFILES = [
    ("arpitarawal", "arpita_posts.csv"),
    ("udaykiranch", "uday_posts.csv"),
    ("raj-vaibhaav", "raj_posts.csv"),
]

if __name__ == "__main__":
    # scrape each profile without logging in again
    data_by_profile = scrape_posts_batch(PROFILES, HOURS_THRESHOLD=24)

    # combine; DO NOT touch text
    combined = []
    for profile, rows in data_by_profile.items():
        for r in rows:
            r.setdefault("profile", profile)
            combined.append(r)

    if not combined:
        print("No rows scraped.")
        raise SystemExit(0)

    df = pd.DataFrame(combined)

    # ---- ONLY clean/format post_time_utc ----
    if "post_time_utc" in df.columns:
        local_tz = datetime.now().astimezone().tzinfo
        dt = pd.to_datetime(df["post_time_utc"], errors="coerce", utc=True)
        # convert to local time & format as 'YYYY-MM-DD HH:MM:SS'
        df["post_time_utc"] = (
            dt.dt.tz_convert(local_tz)
              .dt.strftime("%Y-%m-%d %H:%M:%S")
              .fillna("")  # keep blanks where we couldn't parse
        )

    df.drop(['author','link'],axis=1,inplace=True)
    # write the combined CSV (text is untouched)
    out = Path("combined_posts.csv")
    df.to_csv(out, index=False)

    date_str = datetime.now().strftime("%Y-%m-%d")
    out_path = Path.home() / "Desktop" / f"combined_posts_{date_str}.csv"
    df.to_csv(out_path, index=False)

    print(f"Combined rows: {len(df)} → {out.resolve()}")
