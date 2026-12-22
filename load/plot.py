"""Render median and observed min/max as a compact standalone SVG."""

from collections.abc import Mapping, Sequence
from html import escape
from pathlib import Path
from statistics import median

COLORS = ("#a3402b", "#165269", "#38692f", "#624a91")


def write_plot(
    path: Path,
    *,
    title: str,
    x_label: str,
    y_label: str,
    levels: Sequence[int],
    series: Mapping[str, Mapping[int, Sequence[float]]],
    limit: float | None = None,
) -> None:
    available = [
        value
        for line in series.values()
        for samples in line.values()
        for value in samples
    ]
    if not available or not levels:
        raise ValueError("A plot needs measured values")
    width, height = 800, 482
    left, top, right, bottom = 82, 73, 752, 340
    maximum = max([*available, limit or 0.0]) * 1.10 or 1.0

    def x(level: int) -> float:
        step = (right - left) / len(levels)
        return left + (levels.index(level) + 0.5) * step

    def y(value: float) -> float:
        return bottom - (bottom - top) * value / maximum

    def label(text: str, x_value: float, y_value: float, **attrs: str) -> str:
        extra = " ".join(
            f'{key.replace("_", "-")}="{escape(value)}"' for key, value in attrs.items()
        )
        return (
            f'<text x="{x_value:.1f}" y="{y_value:.1f}" {extra}>{escape(text)}</text>'
        )

    elements = [
        '<rect width="100%" height="100%" fill="#faf8f3"/>',
        label(title, left, 32, font_size="23", font_weight="700"),
        label(y_label, left, 57, font_size="14"),
    ]
    for step in range(5):
        number = maximum * step / 4
        elevation = y(number)
        elements.extend(
            [
                f'<path d="M {left} {elevation:.1f} H {right}" stroke="#dbd6cd"/>',
                label(f"{number:.0f}", left - 11, elevation + 5, text_anchor="end"),
            ]
        )
    if limit is not None:
        elevation = y(limit)
        elements.append(
            f'<path d="M {left} {elevation:.1f} H {right}" '
            'stroke="#5c4335" stroke-dasharray="6 4"/>'
        )
        elements.append(
            label(f"Цель {limit:g}", right - 4, elevation - 6, text_anchor="end")
        )
    for level in levels:
        elements.append(label(str(level), x(level), bottom + 25, text_anchor="middle"))
    elements.append(
        label(x_label, (left + right) / 2, bottom + 48, text_anchor="middle")
    )

    for index, (name, samples_by_level) in enumerate(series.items()):
        color = COLORS[index % len(COLORS)]
        offset = (index - (len(series) - 1) / 2) * 13
        points: list[tuple[float, float]] = []
        for level in levels:
            samples = samples_by_level.get(level, ())
            if not samples:
                continue
            center = x(level) + offset
            low, high, center_y = y(min(samples)), y(max(samples)), y(median(samples))
            points.append((center, center_y))
            elements.append(
                f'<path d="M {center:.1f} {low:.1f} V {high:.1f} '
                f"M {center - 4:.1f} {low:.1f} h 8 "
                f'M {center - 4:.1f} {high:.1f} h 8" '
                f'stroke="{color}" stroke-width="2"/>'
            )
        if points:
            line = " ".join(f"{p_x:.1f},{p_y:.1f}" for p_x, p_y in points)
            elements.append(
                f'<polyline points="{line}" fill="none" '
                f'stroke="{color}" stroke-width="2"/>'
            )
        elements.extend(
            f'<circle cx="{center:.1f}" cy="{center_y:.1f}" r="5" fill="{color}"/>'
            for center, center_y in points
        )
        legend_y = bottom + 76 + 20 * (index // 3)
        legend_x = left + 224 * (index % 3)
        elements.append(
            f'<circle cx="{legend_x}" cy="{legend_y - 4}" r="5" fill="{color}"/>'
        )
        elements.append(label(name, legend_x + 13, legend_y))
    elements.append(
        label(
            "Точка — медиана, отрезок — диапазон сохранённых измерений.",
            left,
            471,
            font_size="11",
        )
    )
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width} {height}" role="img">'
        f"<title>{escape(title)}</title>"
        '<g fill="#282521" font-family="system-ui,sans-serif" font-size="13">'
        + "".join(elements)
        + "</g></svg>\n",
        encoding="utf-8",
    )
