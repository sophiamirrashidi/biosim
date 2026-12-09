#!/usr/bin/env python3
"""Generate a clean, simple physical entity & sensor diagram of the Mars Greenhouse Farm.

Shows only real hardware components, resource flows, and physical sensors —
no software layer names, code identifiers, or specification clutter.

Outputs:
    mars_simulation/figures/farm_entity_diagram.svg
    mars_simulation/figures/farm_entity_diagram.png
"""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIG_DIR = ROOT / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _render_svg_to_png(svg_path: Path, width: int = 2400, height: int = 1350) -> None:
    """Render 16:9 SVG to high-resolution PNG using macOS qlmanage + sips."""
    svg_text = svg_path.read_text()
    w, h = 1600, 900
    pad_y = -(w - h) // 2
    padded = svg_text.replace(
        f'viewBox="0 0 {w} {h}" width="{w}" height="{h}"',
        f'viewBox="0 {pad_y} {w} {w}" width="{w}" height="{w}"',
    )
    tmp_svg = Path(f"/tmp/{svg_path.stem}_pad.svg")
    tmp_png = Path(f"/tmp/{svg_path.stem}_pad.svg.png")
    out_png = svg_path.with_suffix(".png")
    tmp_svg.write_text(padded)
    subprocess.run(
        ["qlmanage", "-t", "-s", str(width), "-o", "/tmp", str(tmp_svg)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        ["sips", "-c", str(height), str(width), str(tmp_png), "--out", str(out_png)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    tmp_svg.unlink(missing_ok=True)
    tmp_png.unlink(missing_ok=True)


def _card(
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    subtitle: str,
    fill: str,
    stroke: str,
    header_fill: str,
    sensors: list[str] | None = None,
) -> str:
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="2.4"/>',
        f'<rect x="{x}" y="{y}" width="{w}" height="34" rx="12" fill="{header_fill}"/>',
        f'<rect x="{x}" y="{y + 20}" width="{w}" height="14" fill="{header_fill}"/>',
        f'<text x="{x + w / 2}" y="{y + 23}" text-anchor="middle" font-size="16" font-weight="700" fill="#FFFFFF">{_esc(title)}</text>',
    ]
    if subtitle:
        parts.append(
            f'<text x="{x + w / 2}" y="{y + 58}" text-anchor="middle" font-size="14" fill="#334155">{_esc(subtitle)}</text>'
        )

    if sensors:
        # Render clean sensor pills neatly inside bottom area of the card
        sy = y + h - 38 if len(sensors) <= 2 else y + h - 68
        cols = min(2, len(sensors)) if len(sensors) > 1 else 1
        pill_w = (w - 28 - (cols - 1) * 8) / cols
        for idx, sname in enumerate(sensors):
            row = idx // cols
            col = idx % cols
            # Center single orphan item on last row
            if idx == len(sensors) - 1 and len(sensors) % 2 == 1 and len(sensors) > 1:
                px = x + (w - pill_w) / 2
            else:
                px = x + 14 + col * (pill_w + 8)
            py = sy + row * 30
            parts.append(
                f'<rect x="{px:.1f}" y="{py:.1f}" width="{pill_w:.1f}" height="24" rx="12" fill="#EFF6FF" stroke="#2563EB" stroke-width="1.5"/>'
            )
            parts.append(
                f'<text x="{px + pill_w / 2:.1f}" y="{py + 16:.1f}" text-anchor="middle" font-size="12.5" font-weight="700" fill="#1D4ED8">{_esc(sname)}</text>'
            )
    return "\n".join(parts)


def _arrow(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: str,
    label: str = "",
    lx: float | None = None,
    ly: float | None = None,
    dashed: bool = False,
    marker: str = "arrow-slate",
    label_bg: bool = True,
) -> str:
    dash_attr = ' stroke-dasharray="6,4"' if dashed else ""
    out = [
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="2.8"{dash_attr} marker-end="url(#{marker})"/>'
    ]
    if label:
        lines = label.split("\n")
        tx = (x1 + x2) / 2 if lx is None else lx
        ty = (y1 + y2) / 2 - 8 if ly is None else ly
        if label_bg:
            max_chars = max(len(line) for line in lines)
            bw = max_chars * 8.0 + 12
            bh = len(lines) * 16 + 4
            out.append(
                f'<rect x="{tx - bw / 2:.1f}" y="{ty - 14:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="4" fill="#FFFFFF" fill-opacity="0.95"/>'
            )
        for i, ln in enumerate(lines):
            out.append(
                f'<text x="{tx}" y="{ty + i * 16}" text-anchor="middle" font-size="13.5" font-weight="700" fill="{color}">{_esc(ln)}</text>'
            )
    return "\n".join(out)


def build_diagram() -> None:
    w, h = 1600, 900
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        'font-family="Helvetica Neue, Arial, sans-serif">',
        "<defs>",
    ]
    for name, color in [
        ("arrow-slate", "#475569"),
        ("arrow-amber", "#D97706"),
        ("arrow-red", "#DC2626"),
        ("arrow-blue", "#0284C7"),
        ("arrow-green", "#15803D"),
        ("arrow-purple", "#7C3AED"),
    ]:
        svg.append(
            f'<marker id="{name}" markerWidth="10" markerHeight="10" refX="8" refY="3.5" orient="auto">'
            f'<polygon points="0 0, 9 3.5, 0 7" fill="{color}"/></marker>'
        )
    svg.append("</defs>")

    # Background
    svg.append(f'<rect width="{w}" height="{h}" fill="#FFFFFF"/>')

    # Header
    svg.append('<rect x="0" y="0" width="1600" height="78" fill="#0F172A"/>')
    svg.append(
        '<text x="36" y="36" font-size="26" font-weight="700" fill="#FFFFFF">'
        'Mars Greenhouse Farm: Physical Components &amp; Sensors</text>'
    )
    svg.append(
        '<text x="36" y="61" font-size="15" fill="#CBD5E1">'
        'Physical plant entities, resource couplings, and measurement probes inside our bioregenerative habitat</text>'
    )

    # Legend inside top header
    leg = [
        ("#D97706", "Power"),
        ("#DC2626", "Heat"),
        ("#7C3AED", "CO2"),
        ("#0284C7", "Water"),
        ("#2563EB", "Physical Sensor"),
    ]
    lx = 1020
    for col, txt in leg:
        if "Sensor" in txt:
            svg.append(f'<rect x="{lx}" y="24" width="16" height="14" rx="7" fill="#EFF6FF" stroke="{col}" stroke-width="1.8"/>')
        else:
            svg.append(f'<rect x="{lx}" y="25" width="12" height="12" rx="3" fill="{col}"/>')
        svg.append(f'<text x="{lx + 21}" y="36" font-size="13.5" fill="#E2E8F0">{_esc(txt)}</text>')
        lx += len(txt) * 8 + 42

    # -------------------------------------------------------------------------
    # LEFT COLUMN (x=36..328, w=292): MARS ENVIRONMENT & POWER
    # -------------------------------------------------------------------------
    svg.append(
        _card(
            36,
            106,
            292,
            162,
            "Mars Exterior",
            "Cold surface & solar dust storms",
            fill="#F8FAFC",
            stroke="#475569",
            header_fill="#334155",
            sensors=["Exterior Temp Sensor"],
        )
    )

    svg.append(
        _card(
            36,
            326,
            292,
            148,
            "Solar Array",
            "Converts sunlight to electricity",
            fill="#FFFBEB",
            stroke="#D97706",
            header_fill="#B45309",
            sensors=["Solar Power Meter"],
        )
    )

    svg.append(
        _card(
            36,
            532,
            292,
            154,
            "Battery Storage",
            "Stores solar power for night & storms",
            fill="#FFFBEB",
            stroke="#D97706",
            header_fill="#D97706",
            sensors=["Battery Level Meter"],
        )
    )

    # Left column vertical arrows
    svg.append(_arrow(182, 268, 182, 324, "#D97706", "Sunlight", lx=228, ly=302, marker="arrow-amber"))
    svg.append(_arrow(182, 474, 182, 530, "#D97706", "Charging", lx=230, ly=508, marker="arrow-amber"))

    # -------------------------------------------------------------------------
    # CENTER HERO CONTAINER (x=446..1130, w=684): INSULATED GREENHOUSE CABIN
    # -------------------------------------------------------------------------
    svg.append(
        '<rect x="446" y="106" width="684" height="630" rx="18" fill="#F0FDF4" stroke="#15803D" stroke-width="3.2"/>'
    )
    svg.append('<rect x="446" y="106" width="684" height="40" rx="18" fill="#166534"/>')
    svg.append('<rect x="446" y="130" width="684" height="16" fill="#166534"/>')
    svg.append(
        '<text x="788" y="132" text-anchor="middle" font-size="18.5" font-weight="700" fill="#FFFFFF">'
        'Insulated Greenhouse Cabin</text>'
    )

    # 1. Electric Heater (x=468..748, w=280)
    svg.append(
        _card(
            468,
            172,
            280,
            154,
            "Electric Heater",
            "Primary cabin warming unit",
            fill="#FEF2F2",
            stroke="#DC2626",
            header_fill="#B91C1C",
            sensors=["Heater Power Meter"],
        )
    )

    # 2. Cabin Air & Radiator (x=806..1108, w=302)
    svg.append(
        _card(
            806,
            172,
            302,
            192,
            "Cabin Air",
            "Mixed habitat atmosphere",
            fill="#FFFFFF",
            stroke="#15803D",
            header_fill="#15803D",
            sensors=[
                "Temp Probe",
                "CO2 NDIR Sensor",
                "O2 Sensor",
                "Pressure & RH",
            ],
        )
    )

    # 3. Grow Lights (LEDs) (x=464..754, w=290 for generous sensor pill padding)
    svg.append(
        _card(
            464,
            382,
            290,
            172,
            "LED Grow Lights",
            "Crop lighting + 90% waste heat",
            fill="#FFF7ED",
            stroke="#EA580C",
            header_fill="#C2410C",
            sensors=["Lamp Power Meter", "PAR Sensor"],
        )
    )

    # 4. Lettuce Shelf (x=806..1108, w=302)
    svg.append(
        _card(
            806,
            416,
            302,
            188,
            "Hydroponic Lettuce Bed",
            "Grows crop, inhales CO2, transpires H2O",
            fill="#FFFFFF",
            stroke="#16A34A",
            header_fill="#16A34A",
            sensors=["Root-Zone Level Probe"],
        )
    )

    # 5. Radiator & Biomass Store cleanly inside bottom of Greenhouse
    svg.append(
        _card(
            468,
            606,
            280,
            106,
            "Radiator Louvers",
            "Dumps excess heat to Mars sky",
            fill="#F8FAFC",
            stroke="#475569",
            header_fill="#475569",
        )
    )

    svg.append(
        _card(
            806,
            626,
            302,
            86,
            "Biomass Harvest Store",
            "Collects harvested lettuce crop",
            fill="#ECFDF5",
            stroke="#15803D",
            header_fill="#15803D",
        )
    )

    # Left Gutter Arrows (between x=328 and x=446 = 118 px gutter)
    # Heat loss / Radiator out from Greenhouse -> Mars Exterior
    svg.append(
        _arrow(
            446,
            186,
            330,
            186,
            "#DC2626",
            "Hull & Radiator\nHeat Loss",
            lx=388,
            ly=162,
            marker="arrow-red",
        )
    )
    # Power bus from Battery -> Heater & Grow Lights
    svg.append(_arrow(328, 578, 466, 255, "#D97706", "", marker="arrow-amber"))
    svg.append(
        _arrow(
            328,
            605,
            466,
            472,
            "#D97706",
            "Power Bus",
            lx=388,
            ly=566,
            marker="arrow-amber",
        )
    )

    # Interior Arrows (between x=748/754 and x=806)
    svg.append(_arrow(748, 248, 804, 248, "#DC2626", "Heat", lx=776, ly=236, marker="arrow-red"))
    svg.append(_arrow(696, 382, 804, 336, "#DC2626", "90% Heat", lx=738, ly=350, marker="arrow-red"))
    svg.append(_arrow(754, 472, 804, 472, "#D97706", "PAR", lx=779, ly=460, marker="arrow-amber"))
    # Cabin Air <-> Lettuce Bed
    svg.append(_arrow(920, 364, 920, 414, "#7C3AED", "CO2", lx=890, ly=394, marker="arrow-purple"))
    svg.append(_arrow(995, 416, 995, 366, "#15803D", "O2 + Vapor", lx=1052, ly=394, marker="arrow-green"))
    # Lettuce Bed -> Biomass Store
    svg.append(_arrow(957, 604, 957, 624, "#15803D", "", marker="arrow-green"))

    # -------------------------------------------------------------------------
    # RIGHT COLUMN (x=1234..1564, w=330; gutter 1130..1234 = 104 px)
    # -------------------------------------------------------------------------
    svg.append(
        _card(
            1234,
            106,
            330,
            138,
            "CO2 Tank",
            "Compressed carbon dioxide supply",
            fill="#F5F3FF",
            stroke="#7C3AED",
            header_fill="#6D28D9",
            sensors=["Tank Level Sensor"],
        )
    )

    svg.append(
        _card(
            1234,
            274,
            330,
            122,
            "CO2 Injector",
            "Meters CO2 gas into cabin air",
            fill="#F5F3FF",
            stroke="#7C3AED",
            header_fill="#7C3AED",
            sensors=["Flow Sensor"],
        )
    )

    svg.append(
        _card(
            1234,
            432,
            330,
            138,
            "Dehumidifier & Water Recycler",
            "Condenses vapor & purifies water",
            fill="#F0F9FF",
            stroke="#0284C7",
            header_fill="#0369A1",
            sensors=["Recycler Power & Flow"],
        )
    )

    svg.append(
        _card(
            1234,
            600,
            330,
            150,
            "Water Storage Tanks",
            "Potable, Grey & Dirty Water",
            fill="#F0F9FF",
            stroke="#0284C7",
            header_fill="#0284C7",
            sensors=["Tank Level Sensors"],
        )
    )

    # Right Column Arrows
    svg.append(_arrow(1399, 244, 1399, 272, "#7C3AED", "", marker="arrow-purple"))
    # CO2 Injector -> Cabin Air
    svg.append(
        _arrow(
            1234,
            325,
            1110,
            255,
            "#7C3AED",
            "CO2 Feed",
            lx=1180,
            ly=272,
            marker="arrow-purple",
        )
    )
    # Cabin Vapor -> Dehumidifier / Recycler
    svg.append(
        _arrow(
            1108,
            325,
            1232,
            475,
            "#0284C7",
            "Air Vapor",
            lx=1182,
            ly=392,
            marker="arrow-blue",
        )
    )
    svg.append(_arrow(1399, 570, 1399, 598, "#0284C7", "Clean H2O", lx=1456, ly=589, marker="arrow-blue"))
    # Water Tanks -> Lettuce Bed (Irrigation)
    svg.append(
        _arrow(
            1234,
            640,
            1110,
            548,
            "#0284C7",
            "Irrigation",
            lx=1182,
            ly=574,
            marker="arrow-blue",
        )
    )

    # Bottom Power line: Battery -> Dehumidifier & Water Recycler (routed cleanly outside Water Tanks)
    svg.append(
        '<path d="M 182 686 L 182 778 L 1582 778 L 1582 501 L 1566 501" fill="none" stroke="#D97706" '
        'stroke-width="2.5" stroke-dasharray="6,4" marker-end="url(#arrow-amber)"/>'
    )
    svg.append(
        '<rect x="650" y="766" width="320" height="22" rx="4" fill="#FFFFFF"/>'
    )
    svg.append(
        '<text x="810" y="782" text-anchor="middle" font-size="13.5" font-weight="700" fill="#B45309">'
        'Power Feed to Water Recycler</text>'
    )

    # Clean simple footer
    svg.append(
        '<rect x="36" y="814" width="1528" height="58" rx="10" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.8"/>'
    )
    svg.append(
        '<text x="800" y="849" text-anchor="middle" font-size="16" font-weight="600" fill="#1E293B">'
        'Controllers read only the physical sensor pills (noisy &amp; fault-prone) and command the Heater, Grow Lights, Radiator, CO2 Injector &amp; Water Loop.</text>'
    )

    svg.append("</svg>")

    svg_path = FIG_DIR / "farm_entity_diagram.svg"
    svg_path.write_text("\n".join(svg))
    _render_svg_to_png(svg_path)
    print(f"Generated {svg_path} and {svg_path.with_suffix('.png')}")


if __name__ == "__main__":
    build_diagram()
