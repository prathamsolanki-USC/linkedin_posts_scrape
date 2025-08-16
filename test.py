import pandas as pd
from pathlib import Path
df = pd.read_csv("combined_posts.csv")

df.to_csv(Path.home() / "Desktop" / "combined_posts.csv", index=False)