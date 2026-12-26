#!/usr/bin/env python3
"""Generate the profile's GitHub stats SVGs from the public GitHub REST API."""
import html
import os
import requests
from datetime import datetime, timedelta, timezone
from collections import Counter

USER = "myselfsneha"
API = "https://api.github.com"
TOKEN = os.getenv("GITHUB_TOKEN", "")
HEADERS = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"

def get(path, params=None):
    response = requests.get(API + path, headers=HEADERS, params=params, timeout=30)
    response.raise_for_status()
    return response.json()

def fmt(n):
    return f"{n:,}"

def svg_start(width, height, title):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(title)}">
<defs>
  <linearGradient id="border" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#00ff9c"/><stop offset=".52" stop-color="#8b5cf6"/><stop offset="1" stop-color="#38bdf8"/></linearGradient>
  <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#00ff9c"/><stop offset=".55" stop-color="#8b5cf6"/><stop offset="1" stop-color="#38bdf8"/></linearGradient>
  <filter id="glow"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="15" fill="#0b1020" stroke="url(#border)" stroke-width="1.5"/>
<path d="M16 42 H{width-16}" stroke="#263248"/>
<circle cx="22" cy="22" r="4" fill="#ff5f57"/><circle cx="36" cy="22" r="4" fill="#febc2e"/><circle cx="50" cy="22" r="4" fill="#28c840"/>
<text x="68" y="26" fill="#8b9bb4" font-family="monospace" font-size="11">~/myselfsneha/{title.lower().replace(" ", "_")}</text>
'''

def label(x, y, value, size=12, color="#91a3bd", weight="normal"):
    return f'<text x="{x}" y="{y}" fill="{color}" font-family="monospace" font-size="{size}" font-weight="{weight}">{html.escape(str(value))}</text>'

def metric(x, y, number, caption, accent):
    return (f'<text x="{x}" y="{y}" fill="{accent}" font-family="monospace" font-size="27" font-weight="700">{html.escape(str(number))}</text>'
            f'<text x="{x}" y="{y+23}" fill="#91a3bd" font-family="monospace" font-size="11">{html.escape(caption)}</text>')

def save(name, body):
    os.makedirs("profile", exist_ok=True)
    with open(f"profile/{name}", "w", encoding="utf-8") as f:
        f.write(body + "</svg>\n")

repos = get(f"/users/{USER}/repos", {"per_page": 100, "sort": "updated", "type": "owner"})
repos = [r for r in repos if not r.get("fork")]
stars = sum(r.get("stargazers_count", 0) for r in repos)
forks = sum(r.get("forks_count", 0) for r in repos)
languages = Counter()
for r in repos:
    try:
        languages.update(get(f"/repos/{USER}/{r['name']}/languages"))
    except requests.RequestException:
        pass

prs = issues = 0
try:
    prs = get("/search/issues", {"q": f"author:{USER} type:pr", "per_page": 1}).get("total_count", 0)
    issues = get("/search/issues", {"q": f"author:{USER} type:issue", "per_page": 1}).get("total_count", 0)
except requests.RequestException:
    pass

events = get(f"/users/{USER}/events/public", {"per_page": 100})
push_days = set()
event_commits = 0
for event in events:
    if event.get("type") == "PushEvent":
        day = event.get("created_at", "")[:10]
        if day:
            push_days.add(day)
        event_commits += len(event.get("payload", {}).get("commits", []))

stats = svg_start(900, 190, "Git Stats")
stats += label(24, 68, "04 // git stats", 13, "#00ff9c", "bold")
stats += label(24, 91, "Live public repository snapshot", 11)
stats += metric(36, 137, fmt(stars), "TOTAL STARS", "#00ff9c")
stats += metric(250, 137, fmt(forks), "FORKS", "#8b5cf6")
stats += metric(440, 137, fmt(prs), "PULL REQUESTS", "#38bdf8")
stats += metric(630, 137, fmt(issues), "ISSUES", "#00ff9c")
stats += label(24, 174, f"{len(repos)} public non-fork repositories  //  recent public push events: {fmt(event_commits)} commits", 10, "#64748b")
save("stats.svg", stats)

langs = svg_start(760, 270, "Top Languages")
langs += label(24, 68, "LANGUAGE DISTRIBUTION", 13, "#00ff9c", "bold")
total = sum(languages.values()) or 1
top = languages.most_common(7)
palette = ["#00ff9c", "#8b5cf6", "#38bdf8", "#f472b6", "#fbbf24", "#a3e635", "#fb7185"]
bar_x, bar_y, bar_w = 26, 92, 708
cursor = bar_x
for i, (name, amount) in enumerate(top):
    segment = bar_w * amount / total
    langs += f'<rect x="{cursor:.1f}" y="{bar_y}" width="{max(segment, 1):.1f}" height="12" rx="3" fill="{palette[i]}"/>'
    cursor += segment
for i, (name, amount) in enumerate(top):
    y = 137 + (i // 2) * 32
    x = 28 + (i % 2) * 360
    pct = amount / total * 100
    langs += f'<circle cx="{x}" cy="{y-4}" r="4" fill="{palette[i]}"/>'
    langs += label(x+14, y, name, 12, "#dbe7f5", "bold")
    langs += label(x+250, y, f"{pct:.1f}%", 11, "#91a3bd")
if not top:
    langs += label(28, 145, "Language data is not available yet.", 12)
langs += label(24, 250, "Based on GitHub-reported language bytes across public non-fork repositories.", 10, "#64748b")
save("top-languages.svg", langs)

today = datetime.now(timezone.utc).date()
dates = {datetime.fromisoformat(d).date() for d in push_days}
current = 0
cursor_day = today
while cursor_day in dates:
    current += 1
    cursor_day -= timedelta(days=1)
if current == 0 and (today - timedelta(days=1)) in dates:
    current = 1
longest = best = 0
for d in sorted(dates):
    if best and d == previous + timedelta(days=1):
        best += 1
    else:
        best = 1
    longest = max(longest, best)
    previous = d
active = len(dates)
streak = svg_start(900, 190, "Contribution Streak")
streak += label(24, 68, "PUBLIC ACTIVITY // PUSH EVENTS", 13, "#00ff9c", "bold")
streak += metric(42, 126, f"{current} days", "CURRENT STREAK", "#00ff9c")
streak += metric(330, 126, f"{longest} days", "LONGEST STREAK", "#8b5cf6")
streak += metric(620, 126, fmt(active), "ACTIVE DAYS IN EVENT WINDOW", "#38bdf8")
streak += label(24, 174, "Calculated from GitHub's latest 100 public events; private contributions are not included.", 10, "#64748b")
save("streak.svg", streak)
print("Generated profile/stats.svg, profile/top-languages.svg and profile/streak.svg")
