"""Draws the last year of GitHub contributions as terminal characters, with two koi eating them.

Usage: GITHUB_TOKEN=... python koi_contributions.py <user> <output dir>
       python koi_contributions.py <user> <output dir> --data calendar.json
Only needs the Python standard library.
"""
import json
import os
import sys
import urllib.request
from html import escape
from pathlib import Path

BLUE, WHITE, RED, DIM, DEEP = "#1793d1", "#f0f6fc", "#f0523d", "#8b949e", "#0e5f8c"
BG, BORDER, DOT = "#0f141a", "#2b323b", "#36434f"
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
MARKS = [None, ("o", "#12689b"), ("o", BLUE), ("O", "#45b0e6"), ("@", "#a5dbf7")]
QUERY = """query($login: String!) { user(login: $login) { contributionsCollection { contributionCalendar {
  totalContributions weeks { contributionDays { date weekday contributionCount contributionLevel } } } } } }"""


def fetch(user):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "koi-contributions"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        answer = json.load(response)
    if answer.get("errors"):
        sys.exit(f"GitHub API error: {answer['errors']}")
    return answer["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def fish(koi, art, total):
    """One koi: poses drawn in advance, glided along its path so the movement stays smooth."""
    cw, lh, step = art["cw"], art["lh"], 1 / art["fps"]
    parts = []
    for i, (mask, runs) in enumerate(koi["frames"]):
        # the background-coloured mask keeps the grid from showing through the body
        cover = "".join(f"M{c * cw:.1f} {r * lh:g}h{n * cw:.1f}v{lh:g}h-{n * cw:.1f}z" for c, r, n in mask)
        text = "".join(
            f'<text class="{k}" x="{c * cw:.1f}" y="{r * lh + 5.8:g}"'
            + (f' textLength="{len(t) * cw:.1f}"' if len(t) > 1 else "") + f">{escape(t)}</text>"
            for k, c, r, t in runs
        )
        delay = koi["start"] + i * step - total
        parts.append(f'<g class="s" style="animation-delay:{delay:.3f}s"><path d="{cover}" fill="{BG}"/>{text}</g>')
    stops = "".join(
        f"{100 * (koi['start'] + i * step) / total:.3f}%{{transform:translate({x}px,{y}px)}}"
        for i, (x, y) in enumerate(koi["origin"])
    )
    first, last = koi["origin"][0], koi["origin"][-1]
    css = (f"@keyframes {koi['name']}{{0%{{transform:translate({first[0]}px,{first[1]}px)}}{stops}"
           f"100%{{transform:translate({last[0]}px,{last[1]}px)}}}}")
    return css, f'<g class="m" style="animation-name:{koi["name"]}">{"".join(parts)}</g>'


def bite(x, y, layout, fps):
    """When and where a koi's mouth gets closest to a letter."""
    best = None
    for koi in layout["koi"]:
        for i, (mx, my) in enumerate(koi["mouth"]):
            distance = (mx - x) ** 2 + (my - y) ** 2
            # the first good chance wins over a slightly closer one later on
            if best is None or distance < best[0] - 60:
                best = (distance, koi["start"] + i / fps, mx - x, my - y)
    return best[1:]


def draw(calendar, art, layout, weeks, caption_below):
    shown = calendar["weeks"][-weeks:]
    width, top, left = layout["width"], art["top"], 24
    pitch = (width - 48) / weeks
    height = round(top + 7 * pitch + (66 if caption_below else 34))
    total = max(koi["start"] + len(koi["frames"]) / art["fps"] for koi in layout["koi"]) + 1.5
    percent = lambda seconds: f"{100 * seconds / total:.2f}%"

    css, dots, food = [], [], []
    for w, week in enumerate(shown):
        for day in week["contributionDays"]:
            x, y = left + (w + 0.5) * pitch, top + (day["weekday"] + 0.5) * pitch
            place = f'x="{x:.1f}" y="{y + 3.5:.1f}"'
            dots.append(f'<text class="o" {place}>·</text>')
            mark = MARKS[LEVELS.index(day["contributionLevel"])]
            if mark:
                when, dx, dy = bite(x, y, layout, art["fps"])
                name = f"e{w}-{day['weekday']}"
                css.append(
                    f"@keyframes {name}{{0%,{percent(when - .3)}{{transform:none;opacity:1}}"
                    f"{percent(when)}{{transform:translate({dx * .8:.1f}px,{dy * .8:.1f}px);opacity:.9}}"
                    f"{percent(when + .04)}{{transform:translate({dx * .8:.1f}px,{dy * .8:.1f}px);opacity:0}}"
                    f"{percent(when + .1)},96%{{transform:none;opacity:0}}100%{{transform:none;opacity:1}}}}"
                )
                food.append(f'<text class="c" {place} fill="{mark[1]}" style="animation-name:{name}">{mark[0]}</text>')
    swimmers = []
    for koi in layout["koi"]:
        rules, body = fish(koi, art, total)
        css.append(rules)
        swimmers.append(body)

    if len(shown) == len(calendar["weeks"]):
        count, period = calendar["totalContributions"], "year"
    else:
        count, period = sum(d["contributionCount"] for week in shown for d in week["contributionDays"]), f"{round(weeks / 4.345)} months"
    caption = f"{count:,} contributions in the last {period}"
    spot = f'x="24" y="{height - 20}"' if caption_below else f'x="{width - 24}" y="38" text-anchor="end"'
    style = (
        'text{font:700 7px "JetBrains Mono","Fira Code",ui-monospace,SFMono-Regular,Menlo,Consolas,"DejaVu Sans Mono",monospace;white-space:pre}'
        f".a{{fill:{WHITE}}}.r{{fill:{RED}}}.b{{fill:{BLUE}}}.g{{fill:{DIM}}}.d{{fill:{DEEP}}}"
        f".o,.c{{font-size:12px;text-anchor:middle}}.o{{fill:{DOT}}}.p{{font-weight:400;font-size:14px}}.n{{font-weight:400;font-size:13px;fill:{DIM}}}"
        f".m,.c{{animation:{total:.2f}s linear infinite}}.s{{visibility:hidden;animation:s {total:.2f}s steps(1) infinite}}"
        f"@keyframes s{{0%{{visibility:visible}}{100 / art['fps'] / total:.4f}%,100%{{visibility:hidden}}}}" + "".join(css)
        + "@media (prefers-reduced-motion:reduce){.m{display:none}.c{animation:none!important}}"
    )
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -10 {width} {height + 10}" width="{width}" height="{height + 10}" role="img" aria-labelledby="t" xml:space="preserve">',
        f'<title id="t">{caption}, eaten by two koi made of terminal characters</title><style>{style}</style>',
        f'<clipPath id="k"><rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="9"/></clipPath>',
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="9" fill="{BG}" stroke="{BORDER}"/>',
        f'<g clip-path="url(#k)">{"".join(dots)}{"".join(food)}{"".join(swimmers)}</g>',
        f'<text class="p" x="24" y="38" fill="{BLUE}">$<tspan fill="{DIM}" dx="8">./koi --feed</tspan></text><text class="n" {spot}>{caption}</text>',
        "</svg>\n",
    ])


def main():
    user, out = sys.argv[1], Path(sys.argv[2])
    if "--data" in sys.argv:
        calendar = json.loads(Path(sys.argv[sys.argv.index("--data") + 1]).read_text(encoding="utf-8"))
    else:
        calendar = fetch(user)
    art = json.loads(Path(__file__).with_name("koi-frames.json").read_text(encoding="utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    for name, layout, weeks, below in (("contributions", "desktop", len(calendar["weeks"]), False), ("contributions-mobile", "mobile", 26, True)):
        (out / f"{name}.svg").write_text(draw(calendar, art, art[layout], weeks, below), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
