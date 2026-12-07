# make_commit_card.py: counts public commits and private contributions for every year, then draws a dark SVG card.
# Used by: .github/workflows/commit-card.yml. Uses: nothing local.

import json
import os
import urllib.request
from datetime import datetime, timezone

# Config
GITHUB_TOKEN = os.environ["GITHUB_TOKEN"]
USERNAME = os.environ.get("USERNAME_TO_COUNT", "UdayangaWeearakoon")
OUTPUT_PATH = os.environ.get("OUTPUT_PATH", "stats/commit-card.svg")
API_URL = "https://api.github.com/graphql"

# Colours match the github_dark theme of the other profile cards
BACKGROUND = "#0d1117"
BORDER = "#30363d"
ACCENT = "#58a6ff"
TEXT = "#c9d1d9"
MUTED = "#8b949e"

YEAR_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      totalPullRequestContributions
      restrictedContributionsCount
    }
  }
}
"""

START_QUERY = "query($login: String!) { user(login: $login) { createdAt } }"


# ---- GitHub API helpers ----

def run_query(query: str, variables: dict) -> dict:
    """Send one GraphQL query and return its data block."""
    body = json.dumps({"query": query, "variables": variables}).encode()
    headers = {"Authorization": f"Bearer {GITHUB_TOKEN}", "Content-Type": "application/json"}
    request = urllib.request.Request(API_URL, data=body, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if "errors" in result:
        raise RuntimeError(result["errors"])
    return result["data"]


def load_start_year() -> int:
    """Return the year the GitHub account was created."""
    created_at = run_query(START_QUERY, {"login": USERNAME})["user"]["createdAt"]
    return int(created_at[:4])


def load_year_counts(year: int) -> dict:
    """Return public commits, pull requests and private contributions for one year."""
    # GitHub only allows a range of up to one year per query, so we ask year by year
    variables = {"login": USERNAME, "from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"}
    counts = run_query(YEAR_QUERY, variables)["user"]["contributionsCollection"]
    return {
        "public_commits": counts["totalCommitContributions"],
        "pull_requests": counts["totalPullRequestContributions"],
        "private": counts["restrictedContributionsCount"],
    }


# ---- Card drawing ----

def draw_row(x: int, y: int, label: str, value: int) -> str:
    """Return one small label/value pair as SVG text."""
    return (
        f'<text x="{x}" y="{y}" fill="{MUTED}" font-size="12">{label}</text>'
        f'<text x="{x + 150}" y="{y}" fill="{TEXT}" font-size="12" font-weight="600" text-anchor="end">{value:,}</text>'
    )


def build_svg(totals: dict) -> str:
    """Return the full SVG card for the summed totals."""
    rows = [
        draw_row(25, 152, "Public commits", totals["public_commits"]),
        draw_row(25, 177, "Private contributions", totals["private"]),
        draw_row(190, 152, "Pull requests", totals["pull_requests"]),
        draw_row(190, 177, "Commits this year", totals["this_year"]),
    ]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="360" height="200" viewBox="0 0 360 200" font-family="'Segoe UI', Ubuntu, sans-serif">
  <rect x="1" y="1" width="358" height="198" rx="6" fill="{BACKGROUND}" stroke="{BORDER}"/>
  <text x="25" y="35" fill="{ACCENT}" font-size="18" font-weight="600">Commits</text>
  <text x="25" y="92" fill="{TEXT}" font-size="44" font-weight="700">{totals["total"]:,}</text>
  <text x="25" y="115" fill="{MUTED}" font-size="12">Total commits, public and private repos</text>
  {"".join(rows)}
</svg>
"""


# ---- Entry point ----

def main() -> None:
    """Sum every year since the account was created and save the card."""
    try:
        # Step 1: count each year since the account was created
        start_year = load_start_year()
        this_year = datetime.now(timezone.utc).year
        yearly = [load_year_counts(year) for year in range(start_year, this_year + 1)]

        # Step 2: add the years together
        totals = {key: sum(year[key] for year in yearly) for key in yearly[0]}
        totals["total"] = totals["public_commits"] + totals["private"]
        totals["this_year"] = yearly[-1]["public_commits"] + yearly[-1]["private"]

        # Step 3: write the card
        os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
        with open(OUTPUT_PATH, "w", encoding="utf-8") as file:
            file.write(build_svg(totals))
        print(f"Saved {OUTPUT_PATH}: {totals}")
    except Exception as error:
        raise SystemExit(f"Could not build the commit card: {error}")


if __name__ == "__main__":
    main()
