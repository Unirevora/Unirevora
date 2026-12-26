"""Refresh only the numeric layers of the wide and mobile illustrations."""

from datetime import date, timedelta
from pathlib import Path
from xml.etree import ElementTree

from public_stats import DAY_COUNT, collect

ASSETS = Path(__file__).resolve().parents[2] / "assets"
BEGIN = "<!-- data:start -->"
END = "<!-- data:end -->"


def text(x, y, value, size, anchor="middle", style="axis"):
    return (f'<text x="{x:g}" y="{y:g}" text-anchor="{anchor}" '
            f'class="{style}" font-size="{size}">{value}</text>')


def render(stats, narrow):
    days, projects = stats["days"], stats["projects"]
    start, end = (date.fromisoformat(stats[k]) for k in ("start", "end"))
    if (len(days) != DAY_COUNT or (end - start).days != DAY_COUNT - 1
            or type(projects) is not int or projects < 1
            or any(type(n) is not int or n < 0 for n in days)):
        raise ValueError("Invalid public project statistics")

    totals = (projects, sum(days), sum(n > 0 for n in days))
    caption = (f'公开项目 {totals[0]} 个。{start} 至 {end}，'
               f'个人提交 {totals[1]} 次，活跃 {totals[2]} 天。')
    parts = [f'<g role="img" aria-label="{caption}"><title>{caption}</title>']
    for i, number in enumerate(totals):
        size = min(48, 215 // len(str(number)))
        if narrow:
            parts.append(text(104 + i * 176, 145, number, size, style="number"))
        else:
            parts.append(text(250, 123 + i * 59, number, min(size, 42), "end", "number"))

    span = f"{start:%Y.%m.%d} – {end:%Y.%m.%d}"
    if narrow:
        parts.append(text(526, 239, span, 19, "end"))
        left, right, top, base = 68, 502, 270, 360
    else:
        parts.append(text(962, 55, span, 18, "end"))
        left, right, top, base = 364, 938, 86, 214

    # Keep zero visible and each day equally spaced, including days with no commits.
    peak = max(days)
    step = max(1, (peak + 2) // 3)
    if step > 5:
        step = ((step + 4) // 5) * 5
    tick_font = 20 if narrow else 16
    for j in range(4):
        y = base - j * (base - top) / 3
        dash = ' stroke-dasharray="3 5"' if j else ''
        parts.append(f'<path class="rule" d="M{left} {y:.2f}H{right}"{dash}/>')
        parts.append(text(left - 13, round(y + 5, 2), step * j, tick_font, "end"))

    pts = [(round(left + day * (right - left) / (DAY_COUNT - 1), 2),
            round(base - n * (base - top) / (step * 3), 2)) for day, n in enumerate(days)]
    path = "M" + " L".join(f"{x:g} {y:g}" for x, y in pts)
    parts.append(f'<path fill="url(#wash)" d="{path} V{base} H{left}Z"/>')
    parts.append(f'<path d="{path}" class="line" fill="none" stroke-width="2.5" '
                 'stroke-linejoin="round" stroke-linecap="round"/>')
    for i, (x, y) in enumerate(pts):
        if days[i]:
            parts.append(f'<circle cx="{x:g}" cy="{y:g}" r="2.5" class="line paper" stroke-width="1.8"/>')
    if peak:
        x, y = pts[days.index(peak)]
        parts.append(f'<circle class="peak signal" cx="{x:g}" cy="{y:g}" r="10"/>')
        parts.append(f'<circle class="peak" cx="{x:g}" cy="{y:g}" r="4.7"/>')
        parts.append(text(x, y - 13, peak, tick_font + 1, style="peak"))

    for index in ((0, 14, 28, 41) if narrow else (0, 7, 14, 21, 28, 35, 41)):
        stamp = start + timedelta(days=index)
        parts.append(text(pts[index][0], base + (35 if narrow else 32),
                          stamp.strftime("%m/%d"), tick_font))
    parts.append("</g>")
    return "\n" + "\n".join(parts) + "\n"


def refresh(stats, directory=ASSETS):
    # Validate both variants before touching either one. Keep the existing artwork
    # if a network request or a template validation fails.
    pending = {}
    for name, narrow in (("github.svg", False), ("github-narrow.svg", True)):
        target = directory / name
        old = target.read_text(encoding="utf-8")
        if old.count(BEGIN) != 1 or old.count(END) != 1 or old.index(BEGIN) > old.index(END):
            raise ValueError(f"Missing statistics markers in {name}")
        new = old.split(BEGIN)[0] + BEGIN + render(stats, narrow) + END + old.split(END)[1]
        ElementTree.fromstring(new)
        if old != new:
            pending[target] = new
    for target, content in pending.items():
        target.write_text(content, encoding="utf-8", newline="\n")
    return len(pending)


if __name__ == "__main__":
    snapshot = collect()
    count = refresh(snapshot)
    print(f"{snapshot['start']} to {snapshot['end']}, {count} illustrations updated")
