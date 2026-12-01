"""Generate dark and light isometric 3D GitHub contribution SVGs."""

import json
import os
import urllib.request
from datetime import datetime
from pathlib import Path

GITHUB_USERNAME = os.environ.get("GITHUB_USERNAME", "the-photographrr")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")

# Isometric geometry constants
TILE_W = 12
TILE_H = 6
MAX_BAR_HEIGHT = 95
ORIGIN_X = 110
ORIGIN_Y = 175

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "border": "#30363d",
        "divider": "#21262d",
        "title": "#e6edf3",
        "stat_label": "#8b949e",
        "stat_num": "#3fb950",
        "stat_sub": "#7d8590",
        "palette": {
            0: ("#161b22", "#11151b", "#0b0e12"),
            1: ("#0e4429", "#0a3620", "#072817"),
            2: ("#006d32", "#005828", "#00431e"),
            3: ("#26a641", "#1f8c36", "#18722b"),
            4: ("#39d353", "#2eb846", "#239d39"),
        },
    },
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "divider": "#eaeef2",
        "title": "#1f2328",
        "stat_label": "#656d76",
        "stat_num": "#1a7f37",
        "stat_sub": "#656d76",
        "palette": {
            0: ("#ebedf0", "#dfe2e6", "#d0d4d9"),
            1: ("#9be9a8", "#85d392", "#6ebc7b"),
            2: ("#40c463", "#34ad54", "#289645"),
            3: ("#30a14e", "#268a40", "#1c7333"),
            4: ("#216e39", "#19582c", "#114220"),
        },
    },
}


def fetch_contributions(username: str, token: str) -> dict:
    query = """
    query($userName:String!) {
      user(login: $userName){
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                contributionCount
                date
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"userName": username}}).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "the-photographrr-3d-contrib",
        },
    )
    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL Error: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def calculate_stats(weeks: list[dict]) -> dict:
    days = [d for w in weeks for d in w["contributionDays"]]
    total = sum(d["contributionCount"] for d in days)
    busiest = max(days, key=lambda d: d["contributionCount"])

    longest_streak = current_streak = temp_streak = 0
    longest_range = ("", "")
    temp_start = ""

    for d in days:
        if d["contributionCount"] > 0:
            if temp_streak == 0:
                temp_start = d["date"]
            temp_streak += 1
            if temp_streak >= longest_streak:
                longest_streak = temp_streak
                longest_range = (temp_start, d["date"])
        else:
            temp_streak = 0

    rev_days = list(reversed(days))
    idx = 1 if rev_days and rev_days[0]["contributionCount"] == 0 else 0
    curr_end = curr_start = ""
    while idx < len(rev_days) and rev_days[idx]["contributionCount"] > 0:
        if current_streak == 0:
            curr_end = rev_days[idx]["date"]
        curr_start = rev_days[idx]["date"]
        current_streak += 1
        idx += 1

    return {
        "total": total,
        "busiest_count": busiest["contributionCount"],
        "busiest_date": busiest["date"],
        "longest_streak": longest_streak,
        "longest_range": longest_range,
        "current_streak": current_streak,
        "current_range": (curr_start, curr_end),
        "start_date": days[0]["date"],
        "end_date": days[-1]["date"],
    }


def level_to_int(level_str: str) -> int:
    return {
        "NONE": 0,
        "FIRST_QUARTILE": 1,
        "SECOND_QUARTILE": 2,
        "THIRD_QUARTILE": 3,
        "FOURTH_QUARTILE": 4,
    }.get(level_str, 0)


def fmt_date(date_str: str) -> str:
    if not date_str:
        return "N/A"
    return datetime.strptime(date_str, "%Y-%m-%d").strftime("%b %d")


def build_svg(calendar: dict, theme_name: str = "dark") -> str:
    t = THEMES[theme_name]
    weeks = calendar["weeks"]
    stats = calculate_stats(weeks)
    max_count = max(stats["busiest_count"], 1)

    svg = [
        '<svg width="860" height="540" viewBox="0 0 860 540" xmlns="http://www.w3.org/2000/svg">',
        "<defs>",
        '  <filter id="peakGlow" x="-40%" y="-40%" width="180%" height="180%">',
        '    <feGaussianBlur stdDeviation="2.4" result="blur"/>',
        '    <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>',
        "  </filter>",
        "</defs>",
        "<style>",
        f'  .bg {{ fill: {t["bg"]}; }}',
        f'  .title {{ font: 700 15px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: {t["title"]}; }}',
        f'  .stat-label {{ font: 600 13px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: {t["stat_label"]}; }}',
        f'  .stat-num {{ font: 800 34px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: {t["stat_num"]}; animation: statPulse 3.2s ease-in-out infinite; }}',
        f'  .stat-sub {{ font: 500 12px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: {t["stat_sub"]}; }}',
        "  .bar { opacity: 0; animation: rise 0.6s cubic-bezier(0.16, 1, 0.3, 1) forwards; }",
        "  .bar-active { opacity: 0; animation: rise 0.6s cubic-bezier(0.16, 1, 0.3, 1) forwards, waveFloat 4.2s ease-in-out infinite; }",
        "  .bar-peak { opacity: 0; animation: rise 0.6s cubic-bezier(0.16, 1, 0.3, 1) forwards, waveFloat 3.4s ease-in-out infinite, peakPulse 2.4s ease-in-out infinite; }",
        "  .live-dot { animation: dotPulse 1.8s ease-in-out infinite; }",
        "  @keyframes rise { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: translateY(0); } }",
        "  @keyframes waveFloat { 0%, 100% { transform: translateY(0px); } 50% { transform: translateY(-2.5px); } }",
        "  @keyframes peakPulse { 0%, 100% { filter: drop-shadow(0 0 2px rgba(57, 211, 83, 0.5)); } 50% { filter: drop-shadow(0 0 7px rgba(57, 211, 83, 0.95)); } }",
        "  @keyframes statPulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.78; } }",
        "  @keyframes dotPulse { 0%, 100% { opacity: 1; r: 4; } 50% { opacity: 0.35; r: 2.8; } }",
        "</style>",
        f'<rect class="bg" width="860" height="540" rx="12" stroke="{t["border"]}" stroke-width="1"/>',
        f'<circle cx="28" cy="31" r="4" fill="{t["stat_num"]}" class="live-dot"/>',
        f'<text x="40" y="36" class="title">{stats["total"]:,} contributions in the last year (@{GITHUB_USERNAME})</text>',
        f'<line x1="0" y1="54" x2="860" y2="54" stroke="{t["divider"]}" stroke-width="1"/>',
    ]

    for w_idx, week in enumerate(weeks):
        for d_idx, day in enumerate(week["contributionDays"]):
            count = day["contributionCount"]
            lvl = level_to_int(day["contributionLevel"])
            top_c, left_c, right_c = t["palette"][lvl]

            h = 3 if count == 0 else max(8, (count / max_count) * MAX_BAR_HEIGHT)

            cx = ORIGIN_X + (w_idx - d_idx) * TILE_W
            cy = ORIGIN_Y + (w_idx + d_idx) * TILE_H

            b_right = (cx + TILE_W, cy)
            b_bottom = (cx, cy + TILE_H)
            b_left = (cx - TILE_W, cy)

            t_top = (cx, cy - TILE_H - h)
            t_right = (cx + TILE_W, cy - h)
            t_bottom = (cx, cy + TILE_H - h)
            t_left = (cx - TILE_W, cy - h)

            delay = round((w_idx * 0.015) + (d_idx * 0.02), 3)
            wave_delay = round(0.8 + (w_idx * 0.05) + (d_idx * 0.06), 3)
            if lvl == 4:
                bar_cls = "bar-peak"
                anim_style = f"animation-delay: {delay}s, {wave_delay}s, {wave_delay}s"
            elif count > 0:
                bar_cls = "bar-active"
                anim_style = f"animation-delay: {delay}s, {wave_delay}s"
            else:
                bar_cls = "bar"
                anim_style = f"animation-delay: {delay}s"
            svg.append(f'<g class="{bar_cls}" style="{anim_style}">')
            svg.append(f"<title>{day['date']}: {count} contributions</title>")
            svg.append(
                f'<polygon points="{t_top[0]},{t_top[1]} {t_right[0]},{t_right[1]} {t_bottom[0]},{t_bottom[1]} {t_left[0]},{t_left[1]}" fill="{top_c}"/>'
            )
            svg.append(
                f'<polygon points="{t_left[0]},{t_left[1]} {t_bottom[0]},{t_bottom[1]} {b_bottom[0]},{b_bottom[1]} {b_left[0]},{b_left[1]}" fill="{left_c}"/>'
            )
            svg.append(
                f'<polygon points="{t_bottom[0]},{t_bottom[1]} {t_right[0]},{t_right[1]} {b_right[0]},{b_right[1]} {b_bottom[0]},{b_bottom[1]}" fill="{right_c}"/>'
            )
            svg.append("</g>")

    l_start, l_end = fmt_date(stats["longest_range"][0]), fmt_date(stats["longest_range"][1])
    c_start, c_end = fmt_date(stats["current_range"][0]), fmt_date(stats["current_range"][1])

    svg.extend(
        [
            '<text x="615" y="105" class="stat-label" text-anchor="end">1 year total</text>',
            f'<text x="615" y="142" class="stat-num" text-anchor="end">{stats["total"]:,}</text>',
            '<text x="625" y="124" class="title">contributions</text>',
            f'<text x="625" y="141" class="stat-sub">{fmt_date(stats["start_date"])} — {fmt_date(stats["end_date"])}</text>',
            '<text x="615" y="190" class="stat-label" text-anchor="end">Busiest day</text>',
            f'<text x="615" y="227" class="stat-num" text-anchor="end">{stats["busiest_count"]}</text>',
            '<text x="625" y="209" class="title">contributions</text>',
            f'<text x="625" y="226" class="stat-sub">{fmt_date(stats["busiest_date"])}</text>',
            '<text x="145" y="345" class="stat-label" text-anchor="end">Longest streak</text>',
            f'<text x="145" y="382" class="stat-num" text-anchor="end">{stats["longest_streak"]}</text>',
            '<text x="155" y="364" class="title">days</text>',
            f'<text x="155" y="381" class="stat-sub">{l_start} — {l_end}</text>',
            '<text x="145" y="425" class="stat-label" text-anchor="end">Current streak</text>',
            f'<text x="145" y="462" class="stat-num" text-anchor="end">{stats["current_streak"]}</text>',
            '<text x="155" y="444" class="title">days</text>',
            f'<text x="155" y="461" class="stat-sub">{c_start} — {c_end}</text>',
            "</svg>",
        ]
    )

    return "\n".join(svg)


if __name__ == "__main__":
    if not GITHUB_TOKEN:
        raise ValueError("GITHUB_TOKEN environment variable is required.")
    cal = fetch_contributions(GITHUB_USERNAME, GITHUB_TOKEN)
    out_dir = Path(__file__).resolve().parent
    for theme in ("dark", "light"):
        (out_dir / f"contrib_3d_{theme}.svg").write_text(build_svg(cal, theme), encoding="utf-8")
