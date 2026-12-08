#!/usr/bin/env python3
"""Generate clean, minimalist visual diagrams for the Problem Definition slides.

Outputs:
    mars_simulation/figures/problem_control_loop.{svg,png}
    mars_simulation/figures/why_thermostat_fails_grid.{svg,png}
"""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIG_DIR = ROOT / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _render_svg_to_png(svg_path: Path, width: int = 2400, height: int = 1100, vb_h: int = 733) -> None:
    """Render SVG (1600 x vb_h) to high-resolution PNG using macOS qlmanage + sips."""
    svg_text = svg_path.read_text()
    w = 1600
    pad_y = -(w - vb_h) // 2
    padded = svg_text.replace(
        f'viewBox="0 0 {w} {vb_h}" width="{w}" height="{vb_h}"',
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


def build_control_loop_diagram() -> None:
    """Crisp closed-loop schematic for Slide 4a (The Control Game)."""
    w, h = 1600, 733
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        'font-family="Helvetica Neue, Arial, sans-serif">',
        "<defs>",
    ]
    for name, color in [("arr-navy", "#1E293B"), ("arr-red", "#DC2626"), ("arr-blue", "#1D4ED8")]:
        svg.append(
            f'<marker id="{name}" markerWidth="10" markerHeight="10" refX="8" refY="3.5" orient="auto">'
            f'<polygon points="0 0, 9 3.5, 0 7" fill="{color}"/></marker>'
        )
    svg.append("</defs>")
    svg.append(f'<rect width="{w}" height="{h}" fill="#FFFFFF"/>')

    # Node 1: Physical Plant (Top Left -> Center-Left)
    svg.append('<rect x="110" y="90" width="440" height="210" rx="18" fill="#F0FDF4" stroke="#15803D" stroke-width="3.2"/>')
    svg.append('<rect x="110" y="90" width="440" height="48" rx="18" fill="#166534"/>')
    svg.append('<rect x="110" y="122" width="440" height="16" fill="#166534"/>')
    svg.append('<text x="330" y="122" text-anchor="middle" font-size="22" font-weight="700" fill="#FFFFFF">Physical Greenhouse Plant</text>')
    svg.append('<text x="330" y="176" text-anchor="middle" font-size="20" font-weight="600" fill="#0F172A">True State x_k is HIDDEN</text>')
    svg.append('<text x="330" y="212" text-anchor="middle" font-size="18" fill="#475569">x_{k+1} = f(x_k, u_{k-1}, w_k, f_act)</text>')
    svg.append('<rect x="135" y="240" width="390" height="36" rx="10" fill="#DCFCE7" stroke="#16A34A" stroke-width="1.5"/>')
    svg.append('<text x="330" y="264" text-anchor="middle" font-size="16" font-weight="700" fill="#166534">Disturbance w_k: Mars Day/Night &amp; Storms</text>')

    # Node 2: Sensor Fault Channel (Top Right)
    svg.append('<rect x="680" y="115" width="280" height="160" rx="16" fill="#FEF2F2" stroke="#DC2626" stroke-width="2.8"/>')
    svg.append('<text x="820" y="160" text-anchor="middle" font-size="21" font-weight="700" fill="#991B1B">Sensor Channel</text>')
    svg.append('<text x="820" y="196" text-anchor="middle" font-size="18" fill="#1E293B">0.5 h lag + noise</text>')
    svg.append('<text x="820" y="228" text-anchor="middle" font-size="17" font-weight="600" fill="#DC2626">+ Sensor Faults f_sens</text>')
    svg.append('<text x="820" y="256" text-anchor="middle" font-size="15.5" fill="#475569">(bias, drift, stuck, dropout)</text>')

    # Node 3: Causal Policy pi (Bottom Right)
    svg.append('<rect x="1080" y="115" width="410" height="160" rx="18" fill="#EFF6FF" stroke="#1D4ED8" stroke-width="3.2"/>')
    svg.append('<rect x="1080" y="115" width="410" height="46" rx="18" fill="#1D4ED8"/>')
    svg.append('<rect x="1080" y="145" width="410" height="16" fill="#1D4ED8"/>')
    svg.append('<text x="1285" y="146" text-anchor="middle" font-size="22" font-weight="700" fill="#FFFFFF">Causal Policy  π</text>')
    svg.append('<text x="1285" y="196" text-anchor="middle" font-size="19" font-weight="600" fill="#0F172A">Maps y(0..k) → u(k)</text>')
    svg.append('<text x="1285" y="232" text-anchor="middle" font-size="17" fill="#475569">Must satisfy φ_hard for ALL faults</text>')
    svg.append('<text x="1285" y="258" text-anchor="middle" font-size="16" font-weight="700" fill="#1D4ED8">No future lookahead, no truth access</text>')

    # Node 4: Actuation Lag + Actuator Faults (Bottom Center-Left)
    svg.append('<rect x="520" y="385" width="560" height="155" rx="16" fill="#FFF7ED" stroke="#EA580C" stroke-width="2.8"/>')
    svg.append('<text x="800" y="428" text-anchor="middle" font-size="22" font-weight="700" fill="#9A3412">1-Hour Actuation Delay &amp; Actuator Faults</text>')
    svg.append('<text x="800" y="466" text-anchor="middle" font-size="19" fill="#1E293B">Command u(k) takes effect at step k+1</text>')
    svg.append('<text x="800" y="504" text-anchor="middle" font-size="17" font-weight="600" fill="#C2410C">Faults f_act: heater burnout, stuck CO2 valve, lamp drop, solar loss</text>')

    # Top horizontal arrows: Plant -> Sensor Channel -> Policy
    svg.append('<line x1="550" y1="195" x2="672" y2="195" stroke="#1E293B" stroke-width="3.2" marker-end="url(#arr-navy)"/>')
    svg.append('<text x="612" y="178" text-anchor="middle" font-size="18" font-weight="700" fill="#0F172A">h(x_k)</text>')

    svg.append('<line x1="960" y1="195" x2="1072" y2="195" stroke="#1D4ED8" stroke-width="3.2" marker-end="url(#arr-blue)"/>')
    svg.append('<text x="1018" y="178" text-anchor="middle" font-size="18" font-weight="700" fill="#1D4ED8">y_k</text>')

    # Feedback path: Policy -> Delay/Faults -> Plant
    svg.append('<path d="M 1285 275 L 1285 462 L 1088 462" fill="none" stroke="#1D4ED8" stroke-width="3.2" marker-end="url(#arr-blue)"/>')
    svg.append('<text x="1336" y="385" text-anchor="middle" font-size="19" font-weight="700" fill="#1D4ED8">u(k)</text>')

    svg.append('<path d="M 520 462 L 330 462 L 330 308" fill="none" stroke="#DC2626" stroke-width="3.2" marker-end="url(#arr-red)"/>')
    svg.append('<text x="274" y="395" text-anchor="middle" font-size="18" font-weight="700" fill="#DC2626">u(k-1)</text>')

    # Bottom assumption pills
    pills = [
        ("Discretization", "1 h BioSim ZOH  (τ = 35.1 h ≫ 1 h)"),
        ("Known Physics", "Known C_th, UA; idealized 0 W radiator"),
        ("Fault Scope", "1–2 concurrent faults above noise floor"),
        ("Hardware Layer", "Sub-second electrical relays offloaded"),
    ]
    px = 95
    for title, body in pills:
        svg.append(f'<rect x="{px}" y="592" width="335" height="96" rx="12" fill="#F8FAFC" stroke="#94A3B8" stroke-width="2"/>')
        svg.append(f'<text x="{px + 168}" y="628" text-anchor="middle" font-size="17.5" font-weight="700" fill="#0F172A">{_esc(title)}</text>')
        svg.append(f'<text x="{px + 168}" y="662" text-anchor="middle" font-size="15.5" fill="#475569">{_esc(body)}</text>')
        px += 358

    svg.append("</svg>")
    out = FIG_DIR / "problem_control_loop.svg"
    out.write_text("\n".join(svg))
    _render_svg_to_png(out, width=2400, height=1100, vb_h=733)
    print(f"Generated {out} and .png")


def build_why_hard_grid() -> None:
    """Clean 2x2 visual tile grid for Slide 6 (Why a Simple Thermostat Fails)."""
    w, h = 1600, 733
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        'font-family="Helvetica Neue, Arial, sans-serif">',
        "<defs>",
        '<marker id="arr" markerWidth="9" markerHeight="9" refX="7" refY="3.5" orient="auto">'
        '<polygon points="0 0, 8 3.5, 0 7" fill="#334155"/></marker>',
        "</defs>",
        f'<rect width="{w}" height="{h}" fill="#FFFFFF"/>',
    ]

    cards = [
        {
            "x": 55, "y": 30, "num": "1", "title": "Hidden Truth & Lag",
            "accent": "#DC2626", "bg": "#FEF2F2",
            "headline": "+3.5 °C sensor bias looks like real warming",
            "sub": "Mistakes appear 1 h late across a 35 h thermal lag",
            "mini": "lag",
        },
        {
            "x": 825, "y": 30, "num": "2", "title": "Tight Subsystem Coupling",
            "accent": "#D97706", "bg": "#FFFBEB",
            "headline": "90% of LED light power becomes cabin heat",
            "sub": "Dimming LEDs while heating saves only ~10% net power",
            "mini": "couple",
        },
        {
            "x": 55, "y": 382, "num": "3", "title": "Conflicting Objectives",
            "accent": "#0284C7", "bg": "#F0F9FF",
            "headline": "Cooling for 18–25 °C growth dumps heat",
            "sub": "Dust storms need banked afternoon heat to survive night",
            "mini": "conflict",
        },
        {
            "x": 825, "y": 382, "num": "4", "title": "Unenumerable Fault Space",
            "accent": "#7C3AED", "bg": "#F5F3FF",
            "headline": "5 fault kinds × 7 channels × timing pairs",
            "sub": "Exhaustive scenario testing cannot cover every failure",
            "mini": "space",
        },
    ]

    for c in cards:
        x, y, cw, ch = c["x"], c["y"], 720, 316
        ac = c["accent"]
        svg.append(f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" rx="18" fill="{c["bg"]}" stroke="{ac}" stroke-width="2.8"/>')
        # Number circle
        svg.append(f'<circle cx="{x + 48}" cy="{y + 48}" r="24" fill="{ac}"/>')
        svg.append(f'<text x="{x + 48}" y="{y + 56}" text-anchor="middle" font-size="22" font-weight="700" fill="#FFFFFF">{c["num"]}</text>')
        svg.append(f'<text x="{x + 88}" y="{y + 56}" font-size="25" font-weight="700" fill="#0F172A">{_esc(c["title"])}</text>')

        # Inner mini-graphic box
        mx, my, mw, mh = x + 28, y + 88, cw - 56, 114
        svg.append(f'<rect x="{mx}" y="{my}" width="{mw}" height="{mh}" rx="12" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.6"/>')

        if c["mini"] == "lag":
            for bx, lbl in [(mx + 22, "Actuator (k-1)"), (mx + 240, "1 h Plant Delay"), (mx + 462, "Noisy Probe y_k")]:
                svg.append(f'<rect x="{bx}" y="{my + 30}" width="176" height="54" rx="10" fill="#FEE2E2" stroke="{ac}" stroke-width="1.8"/>')
                svg.append(f'<text x="{bx + 88}" y="{my + 63}" text-anchor="middle" font-size="16.5" font-weight="700" fill="#7F1D1D">{lbl}</text>')
            svg.append(f'<line x1="{mx+198}" y1="{my+57}" x2="{mx+234}" y2="{my+57}" stroke="#334155" stroke-width="2.6" marker-end="url(#arr)"/>')
            svg.append(f'<line x1="{mx+416}" y1="{my+57}" x2="{mx+456}" y2="{my+57}" stroke="#334155" stroke-width="2.6" marker-end="url(#arr)"/>')
        elif c["mini"] == "couple":
            for bx, lbl, col in [(mx + 24, "Battery", "#FEF3C7"), (mx + 244, "LEDs (10% PAR)", "#FFEDD5"), (mx + 474, "90% Cabin Heat", "#FEE2E2")]:
                svg.append(f'<rect x="{bx}" y="{my + 30}" width="166" height="54" rx="10" fill="{col}" stroke="{ac}" stroke-width="1.8"/>')
                svg.append(f'<text x="{bx + 83}" y="{my + 63}" text-anchor="middle" font-size="16.5" font-weight="700" fill="#78350F">{lbl}</text>')
            svg.append(f'<line x1="{mx+190}" y1="{my+57}" x2="{mx+238}" y2="{my+57}" stroke="#334155" stroke-width="2.6" marker-end="url(#arr)"/>')
            svg.append(f'<line x1="{mx+410}" y1="{my+57}" x2="{mx+468}" y2="{my+57}" stroke="#334155" stroke-width="2.6" marker-end="url(#arr)"/>')
        elif c["mini"] == "conflict":
            svg.append(f'<rect x="{mx + 30}" y="{my + 26}" width="248" height="62" rx="10" fill="#E0F2FE" stroke="#0284C7" stroke-width="1.8"/>')
            svg.append(f'<text x="{mx + 154}" y="{my + 63}" text-anchor="middle" font-size="17" font-weight="700" fill="#075985">Dump Heat (18–25 °C)</text>')
            svg.append(f'<text x="{mx + 332}" y="{my + 65}" text-anchor="middle" font-size="26" font-weight="700" fill="#0F172A">⇄</text>')
            svg.append(f'<rect x="{mx + 386}" y="{my + 26}" width="248" height="62" rx="10" fill="#FEF3C7" stroke="#D97706" stroke-width="1.8"/>')
            svg.append(f'<text x="{mx + 510}" y="{my + 63}" text-anchor="middle" font-size="17" font-weight="700" fill="#92400E">Save Heat for Storm</text>')
        elif c["mini"] == "space":
            chips = ["bias", "drift", "stuck", "dropout", "burnout", "pairs"]
            cx = mx + 22
            for ch_txt in chips:
                svg.append(f'<rect x="{cx}" y="{my + 34}" width="94" height="44" rx="10" fill="#EDE9FE" stroke="#7C3AED" stroke-width="1.6"/>')
                svg.append(f'<text x="{cx + 47}" y="{my + 62}" text-anchor="middle" font-size="16" font-weight="700" fill="#5B21B6">{ch_txt}</text>')
                cx += 104

        # Takeaway lines inside card
        svg.append(f'<text x="{x + 30}" y="{y + 244}" font-size="21" font-weight="700" fill="#0F172A">{_esc(c["headline"])}</text>')
        svg.append(f'<text x="{x + 30}" y="{y + 280}" font-size="17.5" fill="#475569">{_esc(c["sub"])}</text>')

    svg.append("</svg>")
    out = FIG_DIR / "why_thermostat_fails_grid.svg"
    out.write_text("\n".join(svg))
    _render_svg_to_png(out, width=2400, height=1100, vb_h=733)
    print(f"Generated {out} and .png")


if __name__ == "__main__":
    build_control_loop_diagram()
    build_why_hard_grid()
