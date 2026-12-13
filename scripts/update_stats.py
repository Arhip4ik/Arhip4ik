#!/usr/bin/env python3
"""Generate Nothing OS styled GitHub activity SVG card (assets/stats.svg)."""

from __future__ import annotations

import datetime as dt
import json
import os
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USER", "Arhip4ik")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_PATH = Path(__file__).resolve().parent.parent / "assets" / "stats.svg"

LANG_COLORS = {
    "Kotlin": "#FFFFFF",
    "Python": "#D71921",
    "XML": "#8C8C91",
    "Shell": "#52525B",
    "HTML": "#A1A1AA",
    "Java": "#71717A",
}
FALLBACK_PALETTE = ["#D4D4D8", "#A1A1AA", "#71717A", "#52525B", "#3F3F46"]
WEEKDAYS_RU = ["П", "В", "С", "Ч", "П", "С", "В"]


def api_get(url: str) -> dict | list:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "ArhipLab-Profile-Bot/1.0",
            **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def graphql_contributions() -> tuple[int, dict[str, int]] | None:
    if not TOKEN:
        return None
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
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
    body = json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "ArhipLab-Profile-Bot/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        cal = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        days_map = {}
        for week in cal["weeks"]:
            for d in week["contributionDays"]:
                days_map[d["date"]] = d["contributionCount"]
        return int(cal["totalContributions"]), days_map
    except Exception:
        return None


def main() -> None:
    user = api_get(f"https://api.github.com/users/{USERNAME}")
    repos = api_get(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner")

    public_repos = int(user.get("public_repos", len(repos)))
    followers = int(user.get("followers", 0))
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in repos)

    lang_bytes: dict[str, int] = {}
    for repo in repos:
        if repo.get("fork"):
            continue
        langs = api_get(repo["languages_url"])
        for lang, count in langs.items():
            lang_bytes[lang] = lang_bytes.get(lang, 0) + int(count)

    gql = graphql_contributions()
    if gql is not None:
        total_contribs, day_counts = gql
    else:
        day_counts = {}
        try:
            events = api_get(f"https://api.github.com/users/{USERNAME}/events/public?per_page=100")
            for ev in events:
                day_iso = (ev.get("created_at") or "")[:10]
                if day_iso:
                    day_counts[day_iso] = day_counts.get(day_iso, 0) + 1
        except Exception:
            pass
        total_contribs = max(sum(day_counts.values()), 1)

    today = dt.date.today()
    # Align 21-day grid to 3 weeks ending on Sunday of current week
    days_since_mon = today.weekday()  # 0=Mon..6=Sun
    grid_end = today + dt.timedelta(days=(6 - days_since_mon))
    grid_start = grid_end - dt.timedelta(days=20)

    cells_svg = []
    for idx in range(21):
        d = grid_start + dt.timedelta(days=idx)
        row = idx // 7
        col = idx % 7
        x = 544 + col * 44
        y = 92 + row * 42
        iso = d.isoformat()
        cnt = day_counts.get(iso, 0)
        is_future = d > today
        is_today = d == today

        if is_future:
            fill = "#0D0D10"
            stroke = "#262629"
            dash = ' stroke-dasharray="3 3"'
            txt_col = "#3F3F46"
        elif is_today:
            fill = "#D71921" if cnt > 0 else "#18181B"
            stroke = "#D71921"
            dash = ""
            txt_col = "#FFFFFF"
        elif cnt >= 4:
            fill = "#FFFFFF"
            stroke = "#FFFFFF"
            dash = ""
            txt_col = "#000000"
        elif cnt >= 1:
            fill = "#27272E"
            stroke = "#3F3F46"
            dash = ""
            txt_col = "#EAEAEA"
        else:
            fill = "#121216"
            stroke = "#222227"
            dash = ""
            txt_col = "#686870"

        if is_today:
            cells_svg.append(
                f'<rect x="{x}" y="{y}" width="36" height="34" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.4">'
                f'<animate attributeName="opacity" values="1;0.65;1" dur="2.2s" repeatCount="indefinite" /></rect>'
                f'<text x="{x + 18}" y="{y + 21}" text-anchor="middle" fill="{txt_col}" '
                f'font-family="ui-monospace, monospace" font-size="11" font-weight="700">{d.day}</text>'
            )
        else:
            cells_svg.append(
                f'<rect x="{x}" y="{y}" width="36" height="34" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.4"{dash} />'
                f'<text x="{x + 18}" y="{y + 21}" text-anchor="middle" fill="{txt_col}" '
                f'font-family="ui-monospace, monospace" font-size="11" font-weight="700">{d.day}</text>'
            )

    weekday_headers = "".join(
        f'<text x="{544 + i * 44 + 18}" y="82" text-anchor="middle" fill="#8C8C91" '
        f'font-family="ui-monospace, monospace" font-size="10" font-weight="600">{lbl}</text>'
        for i, lbl in enumerate(WEEKDAYS_RU)
    )

    total_bytes = sum(lang_bytes.values()) or 1
    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:5]

    bar_x = 28
    bar_w = 824
    bar_segments = []
    legend_items = []
    cur_x = float(bar_x)
    legend_x = 28
    for i, (lang, b) in enumerate(sorted_langs):
        pct = b / total_bytes * 100.0
        seg_w = max(8.0, (b / total_bytes) * bar_w - (4.0 if i < len(sorted_langs) - 1 else 0.0))
        color = LANG_COLORS.get(lang, FALLBACK_PALETTE[i % len(FALLBACK_PALETTE)])
        bar_segments.append(
            f'<rect x="{cur_x:.1f}" y="240" width="{seg_w:.1f}" height="8" rx="4" fill="{color}" />'
        )
        cur_x += seg_w + 4.0

        label = f"{lang} {pct:.1f}%"
        legend_items.append(
            f'<circle cx="{legend_x + 4}" cy="266" r="4" fill="{color}" />'
            f'<text x="{legend_x + 14}" y="270" fill="#EAEAEA" font-family="ui-monospace, monospace" font-size="11">{label}</text>'
        )
        legend_x += len(label) * 7 + 28

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="294" viewBox="0 0 880 294" fill="none">
  <rect x="1" y="1" width="878" height="292" rx="25" fill="#09090B" stroke="#262629" stroke-width="2" />

  <!-- Header -->
  <g transform="translate(28, 24)">
    <rect width="34" height="34" rx="17" fill="#18181B" stroke="#27272A" stroke-width="1.2" />
    <circle cx="17" cy="17" r="5" fill="#D71921">
      <animate attributeName="opacity" values="1;0.35;1" dur="2.2s" repeatCount="indefinite" />
    </circle>
    <text x="48" y="23" fill="#FFFFFF" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="18" font-weight="700" letter-spacing="0.8">АКТИВНОСТЬ НА GITHUB</text>
  </g>

  <!-- 2x2 Stat Tiles -->
  <g transform="translate(28, 76)">
    <rect width="234" height="62" rx="16" fill="#111114" stroke="#222227" stroke-width="1" />
    <text x="18" y="30" fill="#FFFFFF" font-family="ui-monospace, monospace" font-size="22" font-weight="700">{total_stars}</text>
    <text x="18" y="49" fill="#8C8C91" font-family="ui-sans-serif, system-ui, sans-serif" font-size="12">Звёзд</text>

    <rect x="246" y="0" width="234" height="62" rx="16" fill="#111114" stroke="#222227" stroke-width="1" />
    <text x="264" y="30" fill="#FFFFFF" font-family="ui-monospace, monospace" font-size="22" font-weight="700">{total_contribs}</text>
    <text x="264" y="49" fill="#8C8C91" font-family="ui-sans-serif, system-ui, sans-serif" font-size="12">Вкладов за год</text>

    <rect x="0" y="72" width="234" height="62" rx="16" fill="#111114" stroke="#222227" stroke-width="1" />
    <text x="18" y="102" fill="#FFFFFF" font-family="ui-monospace, monospace" font-size="22" font-weight="700">{public_repos}</text>
    <text x="18" y="121" fill="#8C8C91" font-family="ui-sans-serif, system-ui, sans-serif" font-size="12">Публичных репо</text>

    <rect x="246" y="72" width="234" height="62" rx="16" fill="#111114" stroke="#222227" stroke-width="1" />
    <text x="264" y="102" fill="#FFFFFF" font-family="ui-monospace, monospace" font-size="22" font-weight="700">{followers}</text>
    <text x="264" y="121" fill="#8C8C91" font-family="ui-sans-serif, system-ui, sans-serif" font-size="12">Подписчиков</text>
  </g>

  <!-- 21-day Calendar -->
  <text x="544" y="62" fill="#8C8C91" font-family="ui-sans-serif, system-ui, sans-serif" font-size="12">Последние 21 день</text>
  {weekday_headers}
  {"".join(cells_svg)}

  <!-- Languages bar -->
  <text x="28" y="230" fill="#8C8C91" font-family="ui-sans-serif, system-ui, sans-serif" font-size="11">Языки публичных репозиториев</text>
  {"".join(bar_segments)}
  {"".join(legend_items)}
</svg>
"""
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(svg, encoding="utf-8")
    print(f"Generated {OUT_PATH} (repos={public_repos}, contribs={total_contribs}, stars={total_stars})")


if __name__ == "__main__":
    main()
