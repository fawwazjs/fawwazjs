#!/usr/bin/env python3
"""Generate Cartographer / Expedition Log themed GitHub SVG cards for README.md.

Matches the vintage antique parchment & nautical cartography palette:
- Parchment background: #f6f0e1
- Grid lines:           #e8dfca (40px intervals)
- Subtle fill:          #ebe2cc
- Navy ink:             #1f2a44
- Slate secondary ink:  #5a6478
- Compass crimson:      #c0392b
- Botanical greens:     #c9d6c2, #93b79a, #5a8f6f, #1f5f4a

When GITHUB_TOKEN is provided (e.g. in GitHub Actions), fetches live stats via
GitHub GraphQL API. Otherwise falls back to the latest snapshot data.
"""

import datetime
import json
import math
import os
import re
import urllib.parse
import urllib.request

USERNAME = os.environ.get("GITHUB_USERNAME", "fawwazjs")
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

# Palette matching THE CARTOGRAPHER & EXPEDITION LOG
BG = "#f6f0e1"
GRID = "#e8dfca"
SUBTLE = "#ebe2cc"
INK = "#1f2a44"
SLATE = "#5a6478"
CRIMSON = "#c0392b"
GREEN_4 = "#1f5f4a"
GREEN_3 = "#5a8f6f"
GREEN_2 = "#93b79a"
GREEN_1 = "#c9d6c2"
OCHRE = "#b7791f"

FONT_SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Helvetica Neue',sans-serif"
FONT_MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"

# Latest verified live snapshot for fawwazjs (used when running offline without GITHUB_TOKEN)
DEFAULT_DATA = {
    "name": "Ahmad Fawwaz",
    "username": "fawwazjs",
    "created_year": 2021,
    "public_repos": 40,
    "followers": 5,
    "total_stars": 0,
    "total_contributions": 380,
    "year_contributions": 103,
    "total_commits_year": 87,
    "total_prs": 1,
    "total_issues": 5,
    "contributed_to": 9,
    "current_streak": 5,
    "longest_streak": 5,
    "languages": [
        ("TypeScript", 30.86, "#1f2a44"),
        ("Jupyter", 21.68, "#c0392b"),
        ("Python", 13.84, "#1f5f4a"),
        ("JavaScript", 10.54, "#b7791f"),
        ("CSS", 8.42, "#5a8f6f"),
        ("Java", 7.85, "#7b4b3a"),
        ("HTML", 3.71, "#8c5a6a"),
        ("PHP", 3.09, "#5a6478"),
    ],
    # 26 weeks of contribution intensity (oldest -> newest)
    "weekly_counts": [
        2, 1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 6,
        1, 9, 0, 3, 0, 0, 7, 4, 3, 4, 0, 3, 12,
    ],
    "week_labels": [
        "Jun", "", "", "", "Jul", "", "", "", "Aug", "", "", "", "Sep",
        "", "", "", "", "Oct", "", "", "", "Nov", "", "", "", "Dec",
    ],
    "pinned_repos": [
        ("ngelayar", "https://github.com/fawwazjs/ngelayar", ""),
    ],
}

LANG_COLORS = {
    "TypeScript": "#1f2a44",
    "Jupyter Notebook": "#c0392b",
    "Jupyter": "#c0392b",
    "Python": "#1f5f4a",
    "JavaScript": "#b7791f",
    "CSS": "#5a8f6f",
    "Java": "#7b4b3a",
    "HTML": "#8c5a6a",
    "PHP": "#5a6478",
    "C++": "#3b526b",
    "Shell": "#4a7c59",
    "Go": "#2d6a6a",
    "Rust": "#9e4731",
}
FALLBACK_LANG_COLORS = ["#1f2a44", "#c0392b", "#1f5f4a", "#b7791f", "#5a8f6f", "#7b4b3a", "#8c5a6a", "#5a6478"]


def _graphql(query, variables, token):
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "cartographer-readme-cards",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    if "errors" in res:
        raise RuntimeError(f"GraphQL error: {res['errors']}")
    return res["data"]


def fetch_live_data(username, token):
    base_query = """
    query($login: String!) {
      user(login: $login) {
        name
        login
        createdAt
        followers { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
          totalCount
          nodes {
            stargazerCount
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name }
              }
            }
          }
        }
        repositoriesContributedTo(contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]) {
          totalCount
        }
        pullRequests { totalCount }
        issues { totalCount }
        pinnedItems(first: 6, types: REPOSITORY) {
          nodes {
            ... on Repository {
              name
              url
              description
            }
          }
        }
        contributionsCollection {
          totalCommitContributions
          restrictedContributionsCount
          contributionCalendar {
            totalContributions
            weeks {
              firstDay
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """
    u = _graphql(base_query, {"login": username}, token)["user"]
    created_year = int(u["createdAt"][:4])
    today = datetime.date.today()

    # Fetch all-time yearly calendars in a single GraphQL query so total_contributions
    # and longest_streak always reflect true all-time activity (not just the last year).
    year_blocks = []
    for yr in range(created_year, today.year + 1):
        start_iso = f"{yr}-01-01T00:00:00Z"
        end_iso = f"{yr}-12-31T23:59:59Z"
        year_blocks.append(
            f'y{yr}: contributionsCollection(from: "{start_iso}", to: "{end_iso}") {{ '
            f'contributionCalendar {{ totalContributions weeks {{ contributionDays {{ date contributionCount }} }} }} }}'
        )
    all_years_query = f"query($login: String!) {{ user(login: $login) {{ {' '.join(year_blocks)} }} }}"
    all_years_data = _graphql(all_years_query, {"login": username}, token)["user"]

    # Deduplicate days by ISO date across all years for exact all-time totals & streaks
    day_counts = {}
    for yr in range(created_year, today.year + 1):
        cal_yr = all_years_data[f"y{yr}"]["contributionCalendar"]
        for w in cal_yr["weeks"]:
            for d in w["contributionDays"]:
                if d["date"] <= today.isoformat():
                    day_counts[d["date"]] = d["contributionCount"]

    sorted_dates = sorted(day_counts.keys())
    total_all_time = sum(day_counts.values())

    longest = 0
    cur = 0
    for dt in sorted_dates:
        if day_counts[dt] > 0:
            cur += 1
            if cur > longest:
                longest = cur
        else:
            cur = 0

    # Current streak ending today or yesterday
    current_streak = 0
    idx = len(sorted_dates) - 1
    if idx >= 0 and day_counts[sorted_dates[idx]] == 0:
        idx -= 1
    while idx >= 0 and day_counts[sorted_dates[idx]] > 0:
        current_streak += 1
        idx -= 1

    # Rolling last 12 months / last 26 weeks for the Voyage Chart
    cal = u["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    recent_weeks = weeks[-26:]
    weekly_counts = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in recent_weeks]
    week_labels = []
    seen_month = None
    for w in recent_weeks:
        dt = datetime.date.fromisoformat(w["firstDay"])
        m = dt.strftime("%b")
        if m != seen_month:
            week_labels.append(m)
            seen_month = m
        else:
            week_labels.append("")

    # Languages & stars
    lang_sizes = {}
    total_stars = 0
    for repo in u["repositories"]["nodes"]:
        total_stars += repo["stargazerCount"]
        for edge in repo["languages"]["edges"]:
            lname = edge["node"]["name"]
            if lname == "Jupyter Notebook":
                lname = "Jupyter"
            lang_sizes[lname] = lang_sizes.get(lname, 0) + edge["size"]

    total_bytes = sum(lang_sizes.values()) or 1
    top_langs = sorted(lang_sizes.items(), key=lambda kv: kv[1], reverse=True)[:8]
    languages = []
    for i, (lname, sz) in enumerate(top_langs):
        pct = round((sz / total_bytes) * 100.0, 2)
        col = LANG_COLORS.get(lname, FALLBACK_LANG_COLORS[i % len(FALLBACK_LANG_COLORS)])
        languages.append((lname, pct, col))

    pinned_repos = []
    for node in (u.get("pinnedItems") or {}).get("nodes") or []:
        if node and node.get("name"):
            pinned_repos.append((
                node["name"],
                node.get("url") or f"https://github.com/{u['login']}/{node['name']}",
                (node.get("description") or "").strip(),
            ))

    year_contribs = cal["totalContributions"]
    return {
        "name": u["name"] or u["login"],
        "username": u["login"],
        "created_year": created_year,
        "public_repos": u["repositories"]["totalCount"],
        "followers": u["followers"]["totalCount"],
        "total_stars": total_stars,
        "total_contributions": total_all_time,
        "year_contributions": year_contribs,
        "total_commits_year": u["contributionsCollection"]["totalCommitContributions"],
        "total_prs": u["pullRequests"]["totalCount"],
        "total_issues": u["issues"]["totalCount"],
        "contributed_to": u["repositoriesContributedTo"]["totalCount"],
        "current_streak": current_streak,
        "longest_streak": max(longest, current_streak),
        "languages": languages or DEFAULT_DATA["languages"],
        "weekly_counts": weekly_counts,
        "week_labels": week_labels,
        "pinned_repos": pinned_repos,
    }


def esc(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def parchment_shell(width, height, header_title, aria_label, extra_style=""):
    """Shared Cartographer parchment canvas, 40px grid, dashed frame, compass rose, and crimson header."""
    vlines = "".join(f'<line x1="{x}" y1="0" x2="{x}" y2="{height}" stroke="{GRID}"/>' for x in range(40, width, 40))
    hlines = "".join(f'<line x1="0" y1="{y}" x2="{width}" y2="{y}" stroke="{GRID}"/>' for y in range(40, height, 40))
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(aria_label)}">'
        f'<style>'
        f'.fade{{animation:fd .55s ease-out both}}@keyframes fd{{from{{opacity:0}}to{{opacity:1}}}}'
        f'{extra_style}'
        f'@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}'
        f'</style>'
        f'<rect x="0" y="0" width="{width}" height="{height}" rx="12" fill="{BG}"/>'
        f'{vlines}{hlines}'
        f'<rect x="6" y="6" width="{width - 12}" height="{height - 12}" rx="8" '
        f'fill="none" stroke="{INK}" stroke-opacity=".25" stroke-dasharray="4 4"/>'
        f'<g transform="translate({width - 50} 46)">'
        f'<circle r="20" fill="none" stroke="{INK}" stroke-opacity=".4"/>'
        f'<path d="M0 -17 L5 0 L0 17 L-5 0 Z" fill="{CRIMSON}"/>'
        f'<text y="-23" text-anchor="middle" font-family="{FONT_MONO}" font-size="10" fill="{INK}">N</text>'
        f'</g>'
        f'<text x="36" y="52" font-family="{FONT_MONO}" font-size="12" font-weight="700" '
        f'letter-spacing=".18em" fill="{CRIMSON}">◆ {esc(header_title)}</text>'
    )


def compute_rank(data):
    score = (
        data["year_contributions"] * 1.0
        + data["public_repos"] * 4.0
        + data["total_stars"] * 10.0
        + data["total_prs"] * 8.0
        + data["total_issues"] * 3.0
        + data["longest_streak"] * 3.0
    )
    if score >= 550:
        return "S", 0.92, "Master Navigator"
    if score >= 350:
        return "A", 0.78, "Seasoned Explorer"
    if score >= 200:
        return "B+", 0.68, "Field Cartographer"
    return "B", 0.56, "Pathfinder"


def render_stats_card(data):
    W, H = 880, 296
    rank, pct, title_rank = compute_rank(data)
    parts = [
        parchment_shell(
            W, H,
            "FIELD SURVEY · STATS & TERRITORIES",
            f"GitHub stats and top languages for {data['name']}",
        )
    ]

    # Left section: 2x3 metric grid with clean vertical hierarchy (zero collision at any number length)
    metrics = [
        ("TOTAL CONTRIBUTIONS", f"{data['total_contributions']}", "all-time logged"),
        ("COMMITS THIS YEAR", f"{data['total_commits_year']}", f"{data['year_contributions']} total steps"),
        ("CHARTED REPOS", f"{data['public_repos']}", f"★ {data['total_stars']} stars earned"),
        ("ACTIVE STREAK", f"{data['current_streak']} days", f"best {data['longest_streak']} days"),
        ("PULL REQUESTS", f"{data['total_prs']}", f"{data['contributed_to']} repos touched"),
        ("FIELD ISSUES", f"{data['total_issues']}", f"{data['followers']} followers"),
    ]
    for idx, (label, val, sub) in enumerate(metrics):
        col = idx % 2
        row = idx // 2
        x = 36 + col * 204
        y = 90 + row * 66
        parts.append(
            f'<g class="fade" style="animation-delay:{idx * 0.05:.2f}s">'
            f'<text x="{x}" y="{y}" font-family="{FONT_MONO}" font-size="10" font-weight="600" '
            f'letter-spacing=".12em" fill="{SLATE}">{esc(label)}</text>'
            f'<text x="{x}" y="{y + 24}" font-family="{FONT_SANS}" font-size="24" font-weight="800" '
            f'letter-spacing="-.02em" fill="{INK}">{esc(val)}</text>'
            f'<text x="{x}" y="{y + 40}" font-family="{FONT_MONO}" font-size="10.5" '
            f'fill="{SLATE}">{esc(sub)}</text>'
            f'</g>'
        )

    # Vertical dotted cartography divider
    parts.append(
        f'<line x1="448" y1="74" x2="448" y2="270" stroke="{INK}" stroke-opacity=".2" stroke-dasharray="3 4"/>'
    )

    # Right section top: Surveyor Rank Stamp + Header
    cx, cy, r = 514, 126, 36
    circ = 2 * math.pi * r
    dash = circ * pct
    parts.append(
        f'<g class="fade">'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{SUBTLE}" fill-opacity=".65" '
        f'stroke="{INK}" stroke-opacity=".18" stroke-width="4"/>'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{GREEN_4}" stroke-width="4.5" '
        f'stroke-linecap="round" stroke-dasharray="{dash:.1f} {circ:.1f}" '
        f'transform="rotate(-90 {cx} {cy})"/>'
        f'<circle cx="{cx}" cy="{cy}" r="{r - 8}" fill="none" stroke="{CRIMSON}" '
        f'stroke-opacity=".45" stroke-dasharray="2 3"/>'
        f'<text x="{cx}" y="{cy + 9}" text-anchor="middle" font-family="{FONT_SANS}" '
        f'font-size="24" font-weight="800" fill="{INK}">{esc(rank)}</text>'
        f'<text x="568" y="106" font-family="{FONT_MONO}" font-size="10" font-weight="700" '
        f'letter-spacing=".14em" fill="{CRIMSON}">SURVEYOR GRADE</text>'
        f'<text x="568" y="130" font-family="{FONT_SANS}" font-size="20" font-weight="800" '
        f'fill="{INK}">{esc(title_rank)}</text>'
        f'<text x="568" y="150" font-family="{FONT_MONO}" font-size="11" fill="{SLATE}">'
        f'Charting code since {data["created_year"]}</text>'
        f'</g>'
    )

    # Right section bottom: Top Languages stacked cartography bar + 2-column legend
    parts.append(
        f'<text x="476" y="190" font-family="{FONT_MONO}" font-size="10" font-weight="700" '
        f'letter-spacing=".14em" fill="{SLATE}">LANGUAGES CHARTED</text>'
    )
    bar_x, bar_y, bar_w, bar_h = 476, 200, 366, 12
    parts.append(
        f'<clipPath id="lang-clip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6"/></clipPath>'
        f'<g clip-path="url(#lang-clip)">'
    )
    total_pct = sum(p for _, p, _ in data["languages"]) or 100.0
    cur_x = bar_x
    for lname, pct_val, color in data["languages"]:
        seg_w = max(2.0, bar_w * (pct_val / total_pct))
        parts.append(f'<rect x="{cur_x:.2f}" y="{bar_y}" width="{seg_w + 0.5:.2f}" height="{bar_h}" fill="{color}"/>')
        cur_x += seg_w
    parts.append("</g>")
    parts.append(
        f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6" '
        f'fill="none" stroke="{INK}" stroke-opacity=".2"/>'
    )

    # 2x3 or 2x4 compact legend
    shown_langs = data["languages"][:6]
    for i, (lname, pct_val, color) in enumerate(shown_langs):
        col = i % 2
        row = i // 2
        lx = 476 + col * 188
        ly = 232 + row * 17
        parts.append(
            f'<circle cx="{lx + 4}" cy="{ly - 3.5}" r="3.5" fill="{color}"/>'
            f'<text x="{lx + 14}" y="{ly}" font-family="{FONT_MONO}" font-size="11" '
            f'fill="{INK}">{esc(lname)}</text>'
            f'<text x="{lx + 168}" y="{ly}" text-anchor="end" font-family="{FONT_MONO}" '
            f'font-size="10.5" fill="{SLATE}">{pct_val:.1f}%</text>'
        )

    parts.append("</svg>")
    return "".join(parts)


def medal_icon(kind):
    """Minimal antique cartography vector icons centered around (0, 0)."""
    if kind == "compass":
        return (
            f'<circle r="15" fill="none" stroke="{INK}" stroke-width="1.4" stroke-opacity=".55"/>'
            f'<path d="M0 -12 L3.5 0 L0 12 L-3.5 0 Z" fill="{CRIMSON}"/>'
            f'<path d="M-10 0 L0 -2.5 L10 0 L0 2.5 Z" fill="{INK}" fill-opacity=".6"/>'
        )
    if kind == "scroll":
        return (
            f'<rect x="-11" y="-11" width="22" height="22" rx="3" fill="{BG}" stroke="{INK}" stroke-width="1.5"/>'
            f'<path d="M-6 -4 H6 M-6 0 H6 M-6 4 H2" stroke="{GREEN_4}" stroke-width="1.6" stroke-linecap="round"/>'
            f'<circle cx="5" cy="5" r="2.3" fill="{CRIMSON}"/>'
        )
    if kind == "quill":
        return (
            f'<path d="M9 -11 C2 -9 -5 -2 -9 9 L-3 7 C2 2 7 -4 9 -11 Z" fill="{GREEN_4}" fill-opacity=".85" stroke="{INK}" stroke-width="1.2"/>'
            f'<path d="M-9 9 L-12 12 M-5 4 L4 -5" stroke="{CRIMSON}" stroke-width="1.5" stroke-linecap="round"/>'
        )
    if kind == "hourglass":
        return (
            f'<path d="M-8 -11 H8 M-8 11 H8 M-6 -11 L6 11 M6 -11 L-6 11" stroke="{INK}" stroke-width="1.5" stroke-linecap="round"/>'
            f'<path d="M-4 -8 H4 L0 -2 Z" fill="{CRIMSON}"/>'
            f'<path d="M-4 9 H4 L0 3 Z" fill="{GREEN_4}"/>'
        )
    if kind == "lantern":
        return (
            f'<path d="M0 -13 V-9 M-5 -9 H5 M-6 -6 H6 L5 8 H-5 Z M-7 10 H7" fill="none" stroke="{INK}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="M0 -3 C3 0 3 4 0 6 C-3 4 -3 0 0 -3 Z" fill="{CRIMSON}"/>'
        )
    # flag / seal
    return (
        f'<path d="M-7 11 V-11" stroke="{INK}" stroke-width="1.8" stroke-linecap="round"/>'
        f'<path d="M-7 -10 L9 -5 L-7 1 Z" fill="{GREEN_4}" stroke="{INK}" stroke-width="1.2" stroke-linejoin="round"/>'
        f'<circle cx="-7" cy="-11" r="2" fill="{CRIMSON}"/>'
    )


def render_trophies_card(data):
    W, H = 880, 248
    years = max(1, datetime.date.today().year - data["created_year"])
    n_langs = len(data["languages"])
    trophies = [
        ("EXPERIENCE", "A" if years >= 4 else "B", f"{years} Years", f"Since {data['created_year']}", min(1.0, years / 6.0), "hourglass"),
        ("REPOSITORIES", "A" if data["public_repos"] >= 25 else "B", f"{data['public_repos']} Repos", "Charted lands", min(1.0, data["public_repos"] / 40.0), "scroll"),
        ("COMMITS", "A" if data["total_contributions"] >= 500 else "B", f"{data['total_contributions']} Total", f"{data['year_contributions']} this yr", min(1.0, data["total_contributions"] / 500.0), "quill"),
        ("POLYGLOT", "S" if n_langs >= 7 else "A", f"{n_langs} Langs", data["languages"][0][0], min(1.0, n_langs / 8.0), "compass"),
        ("VOYAGE STREAK", "A" if data["longest_streak"] >= 14 else "B", f"{data['longest_streak']} Days", f"Now {data['current_streak']}d", min(1.0, data["longest_streak"] / 14.0), "lantern"),
        ("FIELD NOTES", "B" if (data["total_prs"] + data["total_issues"]) >= 5 else "C", f"{data['total_prs'] + data['total_issues']} Logs", f"{data['total_prs']} PR · {data['total_issues']} Iss", min(1.0, (data["total_prs"] + data["total_issues"]) / 15.0), "flag"),
    ]

    parts = [
        parchment_shell(
            W, H,
            "CARTOGRAPHER'S HONORS · TROPHIES",
            f"GitHub trophies for {data['name']}",
        )
    ]

    card_w = 126
    gap = 10
    start_x = 36
    card_y = 74
    card_h = 148

    for i, (title, rank, metric, sub, prog, icon_kind) in enumerate(trophies):
        x = start_x + i * (card_w + gap)
        cx = x + card_w / 2
        badge_bg = CRIMSON if rank == "S" else (GREEN_4 if rank == "A" else INK)
        parts.append(
            f'<g class="fade" style="animation-delay:{i * 0.06:.2f}s">'
            f'<rect x="{x}" y="{card_y}" width="{card_w}" height="{card_h}" rx="8" '
            f'fill="{SUBTLE}" fill-opacity=".55" stroke="{INK}" stroke-opacity=".22"/>'
            # Top title
            f'<text x="{cx}" y="{card_y + 20}" text-anchor="middle" font-family="{FONT_MONO}" '
            f'font-size="9.5" font-weight="700" letter-spacing=".09em" fill="{SLATE}">{esc(title)}</text>'
            # Medallion circle + icon
            f'<circle cx="{cx}" cy="{card_y + 58}" r="24" fill="{BG}" stroke="{INK}" stroke-opacity=".28"/>'
            f'<circle cx="{cx}" cy="{card_y + 58}" r="20" fill="none" stroke="{GREEN_3}" stroke-opacity=".45" stroke-dasharray="2 2"/>'
            f'<g transform="translate({cx} {card_y + 58})">{medal_icon(icon_kind)}</g>'
            # Wax-seal rank badge on bottom-right of medallion
            f'<circle cx="{cx + 18}" cy="{card_y + 74}" r="10" fill="{badge_bg}" stroke="{BG}" stroke-width="2"/>'
            f'<text x="{cx + 18}" y="{card_y + 77.5}" text-anchor="middle" font-family="{FONT_MONO}" '
            f'font-size="10" font-weight="800" fill="{BG}">{esc(rank)}</text>'
            # Metric value & sublabel
            f'<text x="{cx}" y="{card_y + 106}" text-anchor="middle" font-family="{FONT_SANS}" '
            f'font-size="15" font-weight="800" fill="{INK}">{esc(metric)}</text>'
            f'<text x="{cx}" y="{card_y + 122}" text-anchor="middle" font-family="{FONT_MONO}" '
            f'font-size="9.5" fill="{SLATE}">{esc(sub)}</text>'
            # Progress track
            f'<rect x="{x + 16}" y="{card_y + 132}" width="{card_w - 32}" height="5" rx="2.5" fill="{GRID}"/>'
            f'<rect x="{x + 16}" y="{card_y + 132}" width="{max(8, (card_w - 32) * prog):.1f}" height="5" rx="2.5" fill="{GREEN_4}"/>'
            f'</g>'
        )

    parts.append("</svg>")
    return "".join(parts)


def render_activity_card(data):
    W, H = 880, 276
    counts = data["weekly_counts"]
    labels = data["week_labels"]
    n = len(counts)
    max_val = max(max(counts), 4)
    # Round y-axis top nicely
    y_max = int(math.ceil(max_val / 4.0) * 4)

    parts = [
        parchment_shell(
            W, H,
            "VOYAGE CHART · CONTRIBUTION ACTIVITY (26 WEEKS)",
            f"Contribution activity graph for {data['name']}",
        )
    ]

    # Plot bounds
    px0, py0 = 64, 86
    pw, ph = 776, 130
    py1 = py0 + ph

    # Area gradient definition
    parts.append(
        f'<defs>'
        f'<linearGradient id="voyage-fill" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{GREEN_3}" stop-opacity="0.42"/>'
        f'<stop offset="100%" stop-color="{GREEN_1}" stop-opacity="0.04"/>'
        f'</linearGradient>'
        f'</defs>'
    )

    # Horizontal dashed latitude lines + y-axis ticks
    for step in range(5):
        frac = step / 4.0
        y = py1 - frac * ph
        val = int(round(frac * y_max))
        parts.append(
            f'<line x1="{px0}" y1="{y:.1f}" x2="{px0 + pw}" y2="{y:.1f}" '
            f'stroke="{INK}" stroke-opacity="{0.22 if step == 0 else 0.1}" '
            f'stroke-dasharray="{"" if step == 0 else "3 4"}"/>'
            f'<text x="{px0 - 10}" y="{y + 3.5:.1f}" text-anchor="end" font-family="{FONT_MONO}" '
            f'font-size="10" fill="{SLATE}">{val}</text>'
        )

    # Compute points
    pts = []
    for i, c in enumerate(counts):
        x = px0 + (i / max(1, n - 1)) * pw
        y = py1 - (c / y_max) * ph
        pts.append((x, y, c))

    # Build smooth monotone-ish cubic path (Catmull-Rom clamped to [py0, py1])
    path_d = f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        cp1x = p1[0] + (p2[0] - p0[0]) / 6.0
        cp1y = max(py0, min(py1, p1[1] + (p2[1] - p0[1]) / 6.0))
        cp2x = p2[0] - (p3[0] - p1[0]) / 6.0
        cp2y = max(py0, min(py1, p2[1] - (p3[1] - p1[1]) / 6.0))
        path_d += f" C {cp1x:.1f} {cp1y:.1f}, {cp2x:.1f} {cp2y:.1f}, {p2[0]:.1f} {p2[1]:.1f}"

    area_d = f"{path_d} L {pts[-1][0]:.1f} {py1:.1f} L {pts[0][0]:.1f} {py1:.1f} Z"
    parts.append(f'<path d="{area_d}" fill="url(#voyage-fill)" class="fade"/>')
    parts.append(
        f'<path d="{path_d}" fill="none" stroke="{GREEN_4}" stroke-width="2.5" '
        f'stroke-linecap="round" stroke-linejoin="round" class="fade"/>'
    )

    # Waypoint markers & peak callout
    peak_idx = max(range(n), key=lambda i: counts[i])
    for i, (x, y, c) in enumerate(pts):
        if i == peak_idx and c > 0:
            parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6.5" fill="{CRIMSON}" fill-opacity=".18"/>'
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.8" fill="{CRIMSON}" stroke="{BG}" stroke-width="1.5"/>'
            )
        elif c > 0:
            parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.8" fill="{BG}" stroke="{GREEN_4}" stroke-width="1.8"/>'
            )

        # Month label ticks
        lbl = labels[i] if i < len(labels) else ""
        if lbl:
            parts.append(
                f'<line x1="{x:.1f}" y1="{py1}" x2="{x:.1f}" y2="{py1 + 5}" stroke="{INK}" stroke-opacity=".35"/>'
                f'<text x="{x:.1f}" y="{py1 + 19}" text-anchor="middle" font-family="{FONT_MONO}" '
                f'font-size="10" fill="{SLATE}">{esc(lbl)}</text>'
            )

    # Footer metadata line matching Cartographer style
    active_weeks = sum(1 for c in counts if c > 0)
    parts.append(
        f'<text x="36" y="{H - 18}" font-family="{FONT_MONO}" font-size="11" fill="{SLATE}">'
        f'{data["year_contributions"]} contributions this year  ·  '
        f'{active_weeks} active weeks charted  ·  '
        f'peak {counts[peak_idx]} steps/wk</text>'
        f'<circle cx="{W - 186}" cy="{H - 22}" r="3.5" fill="{GREEN_4}"/>'
        f'<text x="{W - 176}" y="{H - 18}" font-family="{FONT_MONO}" font-size="10" fill="{SLATE}">route</text>'
        f'<circle cx="{W - 120}" cy="{H - 22}" r="3.5" fill="{CRIMSON}"/>'
        f'<text x="{W - 110}" y="{H - 18}" font-family="{FONT_MONO}" font-size="10" fill="{SLATE}">peak week</text>'
    )

    parts.append("</svg>")
    return "".join(parts)


def render_pinned_cards_html(data, v_tag):
    """Build GitSkins map-card links for all public pinned repositories (2 per row)."""
    username = urllib.parse.quote(data["username"], safe="")
    cards = []
    for idx, (name, url, desc) in enumerate(data.get("pinned_repos") or []):
        r_enc = urllib.parse.quote(name, safe="")
        alt = esc(f"{name}: {desc}" if desc else f"{name}: ")
        cards.append(
            f'<a href="{esc(url)}"><picture>'
            f'<source media="(prefers-color-scheme: light)" srcset="https://www.gitskins.com/api/section/map-card?username={username}&i={idx}&r={r_enc}&mode=light&v={v_tag}" />'
            f'<img src="https://www.gitskins.com/api/section/map-card?username={username}&i={idx}&r={r_enc}&mode=dark&v={v_tag}" width="49%" alt="{alt}" />'
            f'</picture></a>'
        )
    return "\n".join(cards)


def sync_readme_gitskins_cache_bust(root, data):
    """Sync pinned repo cards in '### Up close' and update &v=... cache-busters in README.md."""
    readme_path = os.path.join(root, "README.md")
    if not os.path.exists(readme_path):
        return
    now = datetime.datetime.now(datetime.timezone.utc)
    event_name = os.environ.get("GITHUB_EVENT_NAME", "")
    # Daily stamp prevents GitHub Camo from staying stuck on a stale GitSkins response;
    # manual workflow_dispatch adds HHMM to force an immediate cache refresh.
    stamp = now.strftime("%Y%m%d%H%M") if event_name == "workflow_dispatch" else now.strftime("%Y%m%d")
    v_tag = (
        f"f{data['followers']}-r{data['public_repos']}-s{data['total_stars']}"
        f"-c{data['total_contributions']}-st{data['current_streak']}-{stamp}"
    )
    with open(readme_path, "r", encoding="utf-8") as f:
        content = f.read()

    updated = content

    # 1. Auto-sync public pinned repositories inside the "### Up close" section
    pinned = data.get("pinned_repos") or []
    if pinned:
        cards_html = render_pinned_cards_html(data, v_tag)
        up_close_pat = re.compile(
            r"(### Up close\s*\n\n)(.*?)(\n\n<picture>\s*\n\s*<source[^>]*atlas-log)",
            re.S,
        )
        updated = up_close_pat.sub(lambda m: f"{m.group(1)}{cards_html}{m.group(3)}", updated, count=1)

    # 2. Refresh &v=... cache-buster on all GitSkins URLs
    def _repl(match):
        url = match.group(0)
        return re.sub(r"([?&]v=)[^&\"'\s)]+", rf"\g<1>{v_tag}", url)

    updated = re.sub(r"https://www\.gitskins\.com/api/section/[^\"'\s)]+", _repl, updated)
    if updated != content:
        with open(readme_path, "w", encoding="utf-8") as f:
            f.write(updated)
        print(f"Updated README.md (pinned={len(pinned)}, v={v_tag})")


def main():
    data = DEFAULT_DATA
    if TOKEN:
        try:
            data = fetch_live_data(USERNAME, TOKEN)
            print(f"Fetched live GitHub GraphQL stats for {USERNAME}")
        except Exception as exc:
            print(f"Warning: live fetch failed ({exc}); using fallback snapshot")

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = os.path.join(root, "assets")
    os.makedirs(out_dir, exist_ok=True)

    outputs = {
        "cartographer-stats.svg": render_stats_card(data),
        "cartographer-trophies.svg": render_trophies_card(data),
        "cartographer-activity.svg": render_activity_card(data),
    }
    for fname, svg in outputs.items():
        path = os.path.join(out_dir, fname)
        with open(path, "w", encoding="utf-8") as f:
            f.write(svg)
        print(f"Wrote {path} ({len(svg)} bytes)")

    sync_readme_gitskins_cache_bust(root, data)


if __name__ == "__main__":
    main()
