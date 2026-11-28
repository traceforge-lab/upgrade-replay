"""Small dependency-free SVG charts for the README figures.

Every chart is a standalone SVG with light and dark themes (prefers-color-scheme), so it
reads on GitHub in either mode. Colors follow one validated palette: two categorical
series (blue, orange) and reserved status colors that always travel with a text label.
"""

from html import escape

W = 760
FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'

STYLE = """
<style>
  .surface { fill: #ffffff; }
  .ink { fill: #191919; }
  .ink2 { fill: #666666; }
  .grid { stroke: #e7e7e7; }
  .axis { stroke: #c2c2c2; }
  .s1 { fill: #257de0; stroke: #257de0; }
  .s2 { fill: #f47230; stroke: #f47230; }
  .good { fill: #0aac23; }
  .bad { fill: #dc3c3d; }
  .warn { fill: #fbb315; }
  .muted { fill: #c2c2c2; }
  .cell { fill: #f4f4f4; }
  .ring { stroke: #ffffff; }
  .on-fill { fill: #ffffff; }
  .on-warn { fill: #0b0b0b; }
  text { font-family: %s; }
  @media (prefers-color-scheme: dark) {
    .surface { fill: #191919; }
    .ink { fill: #efefef; }
    .ink2 { fill: #9c9c9c; }
    .grid { stroke: #303030; }
    .axis { stroke: #474747; }
    .s1 { fill: #338ced; stroke: #338ced; }
    .s2 { fill: #e76624; stroke: #e76624; }
    .muted { fill: #474747; }
    .cell { fill: #262626; }
    .ring { stroke: #191919; }
  }
</style>
""" % FONT


def _svg(height, body, title, desc):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
            f'viewBox="0 0 {W} {height}" role="img" aria-labelledby="t d">\n'
            f'<title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc>\n{STYLE}'
            f'<rect class="surface" width="{W}" height="{height}" rx="8"/>\n{body}</svg>\n')


def _text(x, y, text, cls="ink", size=13, anchor="start", weight=400):
    return (f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" font-size="{size}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{escape(str(text))}</text>\n')


def _header(title, subtitle):
    out = _text(24, 34, title, size=17, weight=600)
    if subtitle:
        out += _text(24, 56, subtitle, cls="ink2", size=13)
    return out


def _bar(x, y, w, h, cls):
    """Horizontal bar: square at the baseline, 4px rounded data end."""
    if w <= 0:
        return ""
    r = min(4, w / 2, h / 2)
    return (f'<path class="{cls}" d="M{x:.1f},{y:.1f} h{w - r:.1f} a{r},{r} 0 0 1 {r},{r} '
            f'v{h - 2 * r:.1f} a{r},{r} 0 0 1 -{r},{r} h-{w - r:.1f} z"/>\n')


def _ticks(maximum, count=5):
    step = max(1, round(maximum / count))
    return list(range(0, int(maximum) + 1, step))


def hbar(path, title, subtitle, rows, maximum=None, unit="", note=None):
    """rows: (label, value, cls, annotation)."""
    left, right, top, row_h, bar_h = 230, 150, 84, 40, 18
    height = top + row_h * len(rows) + 46 + (22 if note else 0)
    maximum = maximum or max(value for _, value, _, _ in rows) or 1
    scale = (W - left - right) / maximum
    body = _header(title, subtitle)
    for tick in _ticks(maximum):
        x = left + tick * scale
        body += f'<line class="grid" x1="{x:.1f}" x2="{x:.1f}" y1="{top - 8}" y2="{top + row_h * len(rows)}"/>\n'
        body += _text(x, top + row_h * len(rows) + 18, f"{tick}{unit}", cls="ink2", size=11, anchor="middle")
    for index, (label, value, cls, annotation) in enumerate(rows):
        y = top + index * row_h
        body += _text(left - 12, y + bar_h - 4, label, anchor="end")
        body += _bar(left, y, value * scale, bar_h, cls)
        body += _text(left + value * scale + 8, y + bar_h - 4, f"{value:g}{unit}", weight=600)
        if annotation:
            body += _text(left + value * scale + 8 + 9 * len(f"{value:g}{unit}") + 6, y + bar_h - 4,
                          annotation, cls="ink2", size=12)
    body += f'<line class="axis" x1="{left}" x2="{left}" y1="{top - 8}" y2="{top + row_h * len(rows)}"/>\n'
    if note:
        body += _text(24, height - 16, note, cls="ink2", size=12)
    desc = "; ".join(f"{label}: {value:g}{unit} {annotation or ''}".strip() for label, value, _, annotation in rows)
    _write(path, _svg(height, body, title, desc))


def lines(path, title, subtitle, xs, series, x_label, y_label, note=None):
    """series: (name, cls, values). Step lines with markers and direct end labels."""
    left, right, top, bottom = 64, 190, 84, 56
    height = 380 + (22 if note else 0)
    plot_h = height - top - bottom - (22 if note else 0)
    maximum = max(max(values) for _, _, values in series) or 1
    sx = (W - left - right) / (max(xs) - min(xs) or 1)
    sy = plot_h / maximum
    X = lambda v: left + (v - min(xs)) * sx  # noqa: E731
    Y = lambda v: top + plot_h - v * sy  # noqa: E731
    body = _header(title, subtitle)
    for tick in _ticks(maximum):
        body += f'<line class="grid" x1="{left}" x2="{W - right}" y1="{Y(tick):.1f}" y2="{Y(tick):.1f}"/>\n'
        body += _text(left - 10, Y(tick) + 4, tick, cls="ink2", size=11, anchor="end")
    for x in xs:
        body += _text(X(x), top + plot_h + 18, x, cls="ink2", size=11, anchor="middle")
    body += f'<line class="axis" x1="{left}" x2="{W - right}" y1="{Y(0):.1f}" y2="{Y(0):.1f}"/>\n'
    body += _text((left + W - right) / 2, top + plot_h + 38, x_label, cls="ink2", size=12, anchor="middle")
    body += (f'<text transform="translate(18 {top + plot_h / 2:.1f}) rotate(-90)" class="ink2" font-size="12" '
             f'text-anchor="middle">{escape(y_label)}</text>\n')
    ends = []
    for name, cls, values in reversed(series):
        points = []
        for i, (x, v) in enumerate(zip(xs, values)):
            if i:
                points.append(f"{X(x):.1f},{Y(values[i - 1]):.1f}")
            points.append(f"{X(x):.1f},{Y(v):.1f}")
        body += (f'<polyline class="{cls}" fill="none" stroke-width="2" stroke-linejoin="round" '
                 f'points="{" ".join(points)}" style="fill:none"/>\n')
        for x, v in zip(xs, values):
            body += f'<circle class="{cls} ring" cx="{X(x):.1f}" cy="{Y(v):.1f}" r="4" stroke-width="2" style="stroke-width:2"/>\n'
        ends.append([Y(values[-1]), name, cls, values[-1]])
    ends.sort()
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 18)
    for y, name, cls, value in ends:
        body += f'<rect class="{cls}" x="{W - right + 14}" y="{y - 9:.1f}" width="10" height="10" rx="2"/>\n'
        body += _text(W - right + 30, y, f"{name}: {value:g}", size=12, weight=600)
    if note:
        body += _text(24, height - 16, note, cls="ink2", size=12)
    desc = "; ".join(f"{name}: " + ", ".join(f"{x}={v:g}" for x, v in zip(xs, values)) for name, _, values in series)
    _write(path, _svg(height, body, title, desc))


def matrix(path, title, subtitle, columns, rows, legend, note=None, left=180):
    """rows: (label, [(cls, text), ...]). Cells are status fills with a text label inside."""
    top, cell_h = 108, 38
    col_w = (W - left - 24) / len(columns)
    height = top + cell_h * len(rows) + 56 + (22 if note else 0)
    body = _header(title, subtitle)
    for j, column in enumerate(columns):
        for k, part in enumerate(str(column).split("\n")):
            body += _text(left + j * col_w + col_w / 2, top - 26 + k * 15, part, cls="ink2", size=12,
                          anchor="middle", weight=600)
    for i, (label, cells) in enumerate(rows):
        y = top + i * cell_h
        body += _text(left - 12, y + cell_h / 2 + 4, label, anchor="end")
        for j, (cls, text) in enumerate(cells):
            x = left + j * col_w
            body += f'<rect class="{cls}" x="{x + 1:.1f}" y="{y + 1}" width="{col_w - 2:.1f}" height="{cell_h - 2}" rx="4"/>\n'
            ink = {"good": "on-fill", "bad": "on-fill", "warn": "on-warn", "s1": "on-fill", "s2": "on-fill"}.get(cls, "ink")
            body += _text(x + col_w / 2, y + cell_h / 2 + 4, text, cls=ink, size=12, anchor="middle", weight=600)
    x = 24
    ly = top + cell_h * len(rows) + 30
    for cls, text in legend:
        body += f'<rect class="{cls}" x="{x}" y="{ly - 10}" width="12" height="12" rx="2"/>\n'
        body += _text(x + 18, ly, text, cls="ink2", size=12)
        x += 30 + 7 * len(text)
    if note:
        body += _text(24, height - 14, note, cls="ink2", size=12)
    desc = "; ".join(f"{label}: " + ", ".join(f"{c}={t}" for c, (_, t) in zip(columns, cells)) for label, cells in rows)
    _write(path, _svg(height, body, title, desc))


def strip(path, title, subtitle, rows, axis, unit, marks, note=None):
    """Dot strips on a shared axis. rows: (label, [(value, cls, text)]), marks: (row, value, text)."""
    left, right, top, row_h = 200, 40, 100, 88
    lo, hi = axis
    height = top + row_h * len(rows) + 16 + (22 if note else 0)
    sx = (W - left - right) / (hi - lo)
    X = lambda v: left + (v - lo) * sx  # noqa: E731
    body = _header(title, subtitle)
    steps = round((hi - lo) / 0.05)
    for k in range(steps + 1):
        v = lo + k * 0.05
        if k % 2 == 0:
            body += f'<line class="grid" x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{top - 24}" y2="{top + row_h * len(rows) - 24}"/>\n'
            body += _text(X(v), top + row_h * len(rows) - 6, f"{v:.2f}{unit}", cls="ink2", size=11, anchor="middle")
    for i, (label, dots) in enumerate(rows):
        y = top + i * row_h
        body += _text(left - 14, y + 4, label, anchor="end")
        body += f'<line class="axis" x1="{left}" x2="{W - right}" y1="{y}" y2="{y}"/>\n'
        for value, cls, text in dots:
            body += f'<circle class="{cls}" cx="{X(value):.1f}" cy="{y}" r="8"/>\n'
            body += _text(X(value), y - 14, text, cls="ink2", size=11, anchor="middle")
    for row, value, text in marks:
        y = top + row * row_h
        body += (f'<path class="s1" d="M{X(value):.1f},{y + 12} l-7,12 h14 z"/>\n')
        body += _text(X(value), y + 38, text, size=11, anchor="middle", weight=600)
    if note:
        body += _text(24, height - 14, note, cls="ink2", size=12)
    desc = "; ".join(f"{label}: " + ", ".join(f"{v}{unit} {t}" for v, _, t in dots) for label, dots in rows)
    _write(path, _svg(height, body, title, desc))


def timeline(path, title, subtitle, rows, maximum, note=None):
    """rows: (label, cls, [(t, text, kind)]) with kind in ok/fail. Times in seconds."""
    left, right, top, row_h = 150, 40, 118, 92
    height = top + row_h * len(rows) + 4 + (22 if note else 0)
    sx = (W - left - right) / maximum
    X = lambda v: left + v * sx  # noqa: E731
    body = _header(title, subtitle)
    for tick in range(0, int(maximum) + 1):
        body += f'<line class="grid" x1="{X(tick):.1f}" x2="{X(tick):.1f}" y1="{top - 30}" y2="{top + row_h * len(rows) - 40}"/>\n'
        body += _text(X(tick), top + row_h * len(rows) - 22, f"{tick} s", cls="ink2", size=11, anchor="middle")
    for i, (label, cls, events) in enumerate(rows):
        y = top + i * row_h
        body += _text(left - 14, y + 4, label, anchor="end", weight=600)
        last = events[-1][0]
        body += f'<line class="axis" x1="{left}" x2="{X(last):.1f}" y1="{y}" y2="{y}" stroke-width="2"/>\n'
        placed = []
        for t, text, kind in events:
            x = X(t)
            level = 0
            while any(abs(x - px) < 70 and pl == level for px, pl in placed):
                level += 1
            placed.append((x, level))
            if kind == "fail":
                body += f'<path class="bad" d="M{x - 7:.1f},{y - 7} l14,14 m0,-14 l-14,14" stroke="#dc3c3d" stroke-width="3"/>\n'
            else:
                body += f'<circle class="{cls} ring" cx="{x:.1f}" cy="{y}" r="6" stroke-width="2"/>\n'
            label_y = y - 14 - level * 15 if level % 2 == 0 else y + 24 + (level - 1) * 15
            body += _text(x, label_y, text, cls="bad" if kind == "fail" else "ink2", size=11, anchor="middle",
                          weight=600 if kind == "fail" else 400)
    if note:
        body += _text(24, height - 14, note, cls="ink2", size=12)
    desc = "; ".join(f"{label}: " + ", ".join(f"{t}s {text}" for t, text, _ in events) for label, _, events in rows)
    _write(path, _svg(height, body, title, desc))


def _write(path, svg):
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(svg)
