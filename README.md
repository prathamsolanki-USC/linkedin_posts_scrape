Scrapes recent posts from LinkedIn profile activity pages using Playwright.

## Setup
```bash
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt  # if you have one, otherwise pip install playwright python-dotenv pandas
playwright install chromium
LINKEDIN_EMAIL=your_email@example.com
LINKEDIN_PASSWORD=your_password
Run
python main.py
linkedin-posts
