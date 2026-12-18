"""Cross-platform technical slide deck builder (HTML/PDF, Marp Markdown, and native PPTX).

- HTML & Marp modes require zero external dependencies (Python 3.10+ stdlib only).
- PPTX mode uses `python-pptx` when installed.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PLUGIN_ROOT / "config.json"
LOCAL_CONFIG_PATH = PLUGIN_ROOT / "config.local.json"

DEFAULT_STYLE: dict[str, str] = {
    "author": "",
    "theme": "slate",
    "primaryColor": "#0F172A",
    "accentColor": "#2563EB",
    "backgroundColor": "#FFFFFF",
    "surfaceColor": "#F8FAFC",
    "textColor": "#1E293B",
    "mutedColor": "#64748B",
    "fontHeading": "Segoe UI",
    "fontBody": "Segoe UI",
    "footerText": "",
}


def load_deck_style() -> dict[str, str]:
    style = dict(DEFAULT_STYLE)
    for path in (CONFIG_PATH, LOCAL_CONFIG_PATH):
        try:
            if path.is_file():
                cfg = json.loads(path.read_text(encoding="utf-8"))
                deck_cfg = cfg.get("deck", {})
                if isinstance(deck_cfg, dict):
                    for k, v in deck_cfg.items():
                        if v is not None:
                            style[k] = str(v)
        except Exception:
            pass
    return style


def audit_deck_density(spec: dict[str, Any]) -> list[str]:
    warnings: list[str] = []
    slides = spec.get("slides") or []
    for idx, slide in enumerate(slides, start=1):
        bullets = slide.get("bullets") or []
        if len(bullets) > 6:
            warnings.append(f"Slide {idx}: {len(bullets)} bullet (consigliato <= 5 per leggibilità).")
        for b in bullets:
            if len(str(b)) > 140:
                warnings.append(f"Slide {idx}: punto troppo lungo ({len(str(b))} caratteri), valuta di sintetizzarlo.")
                break
    return warnings


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def render_html_slide(slide: dict[str, Any], idx: int, total: int, footer: str) -> str:
    layout = str(slide.get("layout") or "bullets").lower()
    title = _esc(slide.get("title") or "")
    subtitle = _esc(slide.get("subtitle") or "")
    kicker = _esc(slide.get("kicker") or "")
    callout = _esc(slide.get("callout") or "")
    meta = _esc(slide.get("meta") or "")
    notes = _esc(slide.get("notes") or "")

    header_html = ""
    if layout not in {"title", "closing"}:
        kicker_html = f'<div class="kicker">{kicker}</div>' if kicker else ""
        header_html = f'<div class="slide-header">{kicker_html}<h2>{title}</h2></div>'

    body_html = ""
    if layout == "title":
        body_html = f"""
        <div class="hero">
          <div class="accent-bar"></div>
          <h1>{title}</h1>
          {f'<p class="hero-sub">{subtitle}</p>' if subtitle else ''}
          {f'<div class="hero-meta">{meta}</div>' if meta else ''}
        </div>
        """
    elif layout == "closing":
        bullets = slide.get("bullets") or []
        items = "".join(f"<li>{_esc(b)}</li>" for b in bullets)
        body_html = f"""
        <div class="hero closing">
          <div class="accent-bar"></div>
          <h1>{title}</h1>
          {f'<ul class="bullets closing-bullets">{items}</ul>' if items else ''}
          {f'<div class="hero-meta">{meta}</div>' if meta else ''}
        </div>
        """
    elif layout == "two_column":
        left = slide.get("left") or {}
        right = slide.get("right") or {}
        left_items = "".join(f"<li>{_esc(b)}</li>" for b in (left.get("bullets") or []))
        right_items = "".join(f"<li>{_esc(b)}</li>" for b in (right.get("bullets") or []))
        body_html = f"""
        <div class="two-col">
          <div class="card">
            <h3>{_esc(left.get('heading') or '')}</h3>
            <ul class="bullets">{left_items}</ul>
          </div>
          <div class="card card-accent">
            <h3>{_esc(right.get('heading') or '')}</h3>
            <ul class="bullets">{right_items}</ul>
          </div>
        </div>
        """
    elif layout == "metrics":
        metrics = slide.get("metrics") or []
        cards = []
        for m in metrics:
            cards.append(
                f"""
                <div class="metric-card">
                  <div class="metric-value">{_esc(m.get('value') or '')}</div>
                  <div class="metric-label">{_esc(m.get('label') or '')}</div>
                  {f'<div class="metric-detail">{_esc(m.get("detail"))}</div>' if m.get("detail") else ''}
                </div>
                """
            )
        body_html = f'<div class="metrics-grid">{"".join(cards)}</div>'
    elif layout == "code":
        lang = _esc(slide.get("language") or "")
        code = _esc(slide.get("code") or "")
        bullets = slide.get("bullets") or []
        items = "".join(f"<li>{_esc(b)}</li>" for b in bullets)
        body_html = f"""
        <div class="code-layout">
          <pre class="code-block"><code class="lang-{lang}">{code}</code></pre>
          {f'<ul class="bullets">{items}</ul>' if items else ''}
        </div>
        """
    elif layout == "table":
        headers = slide.get("headers") or []
        rows = slide.get("rows") or []
        th = "".join(f"<th>{_esc(h)}</th>" for h in headers)
        tr_list = []
        for row in rows:
            tds = "".join(f"<td>{_esc(cell)}</td>" for cell in row)
            tr_list.append(f"<tr>{tds}</tr>")
        body_html = f"""
        <div class="table-wrap">
          <table>
            <thead><tr>{th}</tr></thead>
            <tbody>{"".join(tr_list)}</tbody>
          </table>
        </div>
        """
    elif layout == "diagram":
        mermaid = _esc(slide.get("mermaid") or "")
        bullets = slide.get("bullets") or []
        items = "".join(f"<li>{_esc(b)}</li>" for b in bullets)
        body_html = f"""
        <div class="diagram-layout">
          <div class="diagram-box"><pre class="mermaid">{mermaid}</pre></div>
          {f'<ul class="bullets">{items}</ul>' if items else ''}
        </div>
        """
    else:  # bullets
        bullets = slide.get("bullets") or []
        items = "".join(f"<li>{_esc(b)}</li>" for b in bullets)
        body_html = f'<ul class="bullets">{items}</ul>'

    callout_html = f'<div class="callout">{callout}</div>' if callout else ""
    notes_html = f'<aside class="speaker-notes"><strong>Note relatore:</strong> {notes}</aside>' if notes else ""
    footer_html = (
        f'<div class="slide-footer"><span>{_esc(footer)}</span><span>{idx} / {total}</span></div>'
        if layout != "title"
        else ""
    )

    return f"""
    <section class="slide layout-{layout}" data-index="{idx - 1}">
      {header_html}
      <div class="slide-body">{body_html}{callout_html}</div>
      {footer_html}
      {notes_html}
    </section>
    """


def build_html(spec: dict[str, Any], style: dict[str, str], output_path: Path) -> None:
    slides = spec.get("slides") or []
    footer = str(spec.get("footer") or style.get("footerText") or spec.get("title") or "")
    has_mermaid = any(str(s.get("layout") or "").lower() == "diagram" and s.get("mermaid") for s in slides)
    rendered_slides = "\n".join(
        render_html_slide(s, i, len(slides), footer) for i, s in enumerate(slides, start=1)
    )

    mermaid_script = (
        """<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
<script>if (window.mermaid) { mermaid.initialize({ startOnLoad: true, theme: 'neutral' }); }</script>"""
        if has_mermaid
        else ""
    )

    doc = f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{_esc(spec.get('title') or 'Presentazione Tecnica')}</title>
<style>
  :root {{
    --primary: {style['primaryColor']};
    --accent: {style['accentColor']};
    --bg: {style['backgroundColor']};
    --surface: {style['surfaceColor']};
    --text: {style['textColor']};
    --muted: {style['mutedColor']};
    --font-head: "{style['fontHeading']}", -apple-system, BlinkMacSystemFont, "Inter", sans-serif;
    --font-body: "{style['fontBody']}", -apple-system, BlinkMacSystemFont, "Inter", sans-serif;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: #0b1120;
    color: var(--text);
    font-family: var(--font-body);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    min-height: 100vh;
    overflow: hidden;
  }}
  .deck {{
    position: relative;
    width: min(96vw, calc(96vh * 16 / 9));
    aspect-ratio: 16 / 9;
  }}
  .slide {{
    display: none;
    position: absolute;
    inset: 0;
    background: var(--bg);
    border-radius: 12px;
    padding: 52px 64px 44px;
    box-shadow: 0 24px 60px rgba(0,0,0,0.45);
    flex-direction: column;
    justify-content: space-between;
    overflow: hidden;
  }}
  .slide.active {{ display: flex; }}
  .slide.layout-title, .slide.layout-closing {{
    background: linear-gradient(135deg, var(--primary) 0%, #1e293b 100%);
    color: #f8fafc;
    justify-content: center;
  }}
  .accent-bar {{
    width: 72px; height: 6px; border-radius: 3px;
    background: var(--accent); margin-bottom: 24px;
  }}
  .hero h1 {{
    font-family: var(--font-head);
    font-size: clamp(28px, 3.8vw, 52px);
    line-height: 1.15;
    margin: 0 0 18px;
  }}
  .hero-sub {{
    font-size: clamp(16px, 1.8vw, 24px);
    color: #cbd5e1;
    margin: 0 0 28px;
    max-width: 82%;
  }}
  .hero-meta {{ font-size: 16px; color: #94a3b8; margin-top: 24px; }}
  .closing-bullets li {{ color: #e2e8f0; }}
  .kicker {{
    text-transform: uppercase;
    letter-spacing: 0.09em;
    font-size: 13px;
    font-weight: 700;
    color: var(--accent);
    margin-bottom: 6px;
  }}
  .slide-header h2 {{
    font-family: var(--font-head);
    font-size: clamp(22px, 2.5vw, 34px);
    color: var(--primary);
    margin: 0 0 18px;
    line-height: 1.2;
  }}
  .slide-body {{ flex: 1; display: flex; flex-direction: column; justify-content: center; gap: 20px; }}
  .bullets {{
    margin: 0; padding-left: 26px;
    font-size: clamp(15px, 1.55vw, 22px);
    line-height: 1.55;
  }}
  .bullets li {{ margin-bottom: 12px; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 28px; }}
  .card {{
    background: var(--surface);
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 24px 28px;
  }}
  .card-accent {{ border-top: 4px solid var(--accent); }}
  .card h3 {{ margin: 0 0 14px; color: var(--primary); font-size: 20px; }}
  .metrics-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 24px;
  }}
  .metric-card {{
    background: var(--surface);
    border: 1px solid #e2e8f0;
    border-left: 5px solid var(--accent);
    border-radius: 10px;
    padding: 24px;
  }}
  .metric-value {{ font-size: clamp(28px, 3.4vw, 46px); font-weight: 800; color: var(--accent); }}
  .metric-label {{ font-size: 18px; font-weight: 700; color: var(--primary); margin-top: 6px; }}
  .metric-detail {{ font-size: 14px; color: var(--muted); margin-top: 6px; }}
  .code-block {{
    background: #0f172a; color: #e2e8f0;
    padding: 20px 24px; border-radius: 10px;
    font-family: "Cascadia Code", "JetBrains Mono", Consolas, monospace;
    font-size: 15px; line-height: 1.45;
    overflow: auto; margin: 0;
  }}
  .diagram-box {{
    background: var(--surface); border: 1px solid #e2e8f0;
    border-radius: 10px; padding: 18px; text-align: center;
  }}
  .diagram-box pre.mermaid {{ margin: 0; font-family: inherit; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 17px; }}
  th {{ background: var(--primary); color: #fff; text-align: left; padding: 12px 16px; }}
  td {{ padding: 12px 16px; border-bottom: 1px solid #e2e8f0; }}
  tr:nth-child(even) td {{ background: var(--surface); }}
  .callout {{
    background: #eff6ff; border-left: 4px solid var(--accent);
    padding: 12px 18px; border-radius: 6px;
    font-size: 16px; font-weight: 600; color: var(--primary);
  }}
  .slide-footer {{
    display: flex; justify-content: space-between;
    font-size: 13px; color: var(--muted);
    border-top: 1px solid #e2e8f0; padding-top: 10px; margin-top: 12px;
  }}
  .speaker-notes {{
    display: none;
    position: absolute; left: 24px; right: 24px; bottom: 16px;
    background: rgba(15, 23, 42, 0.94); color: #f8fafc;
    padding: 12px 16px; border-radius: 8px; font-size: 14px;
  }}
  body.show-notes .speaker-notes {{ display: block; }}
  .hud {{
    position: fixed; bottom: 12px; right: 16px;
    color: #94a3b8; font-size: 12px; user-select: none;
  }}
  @media print {{
    @page {{ size: 1280px 720px; margin: 0; }}
    body {{ background: #fff; display: block; overflow: visible; }}
    .deck {{ width: 1280px; aspect-ratio: auto; }}
    .slide {{
      display: flex !important; position: relative;
      width: 1280px; height: 720px; border-radius: 0; box-shadow: none;
      page-break-after: always; break-after: page;
    }}
    .hud, .speaker-notes {{ display: none !important; }}
  }}
</style>
</head>
<body>
  <main class="deck">
    {rendered_slides}
  </main>
  <div class="hud">← / → naviga · N note · F schermo intero · Ctrl+P stampa PDF</div>
  <script>
    const slides = Array.from(document.querySelectorAll('.slide'));
    let current = 0;
    function show(i) {{
      current = Math.max(0, Math.min(slides.length - 1, i));
      slides.forEach((s, idx) => s.classList.toggle('active', idx === current));
    }}
    show(0);
    document.addEventListener('keydown', (e) => {{
      if (['ArrowRight', 'Space', 'PageDown'].includes(e.code)) {{ e.preventDefault(); show(current + 1); }}
      else if (['ArrowLeft', 'PageUp'].includes(e.code)) {{ e.preventDefault(); show(current - 1); }}
      else if (e.code === 'Home') show(0);
      else if (e.code === 'End') show(slides.length - 1);
      else if (e.key === 'n' || e.key === 'N') document.body.classList.toggle('show-notes');
      else if (e.key === 'f' || e.key === 'F') {{
        if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
        else document.exitFullscreen?.();
      }}
    }});
  </script>
  {mermaid_script}
</body>
</html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(doc, encoding="utf-8")


def build_marp(spec: dict[str, Any], style: dict[str, str], output_path: Path) -> None:
    footer = str(spec.get("footer") or style.get("footerText") or spec.get("title") or "")
    lines: list[str] = [
        "---",
        "marp: true",
        "paginate: true",
        "size: 16:9",
        f'footer: "{footer}"',
        "style: |",
        "  section {",
        f"    font-family: '{style['fontBody']}', sans-serif;",
        f"    color: {style['textColor']};",
        f"    background-color: {style['backgroundColor']};",
        "  }",
        f"  h1, h2, h3 {{ color: {style['primaryColor']}; }}",
        f"  strong {{ color: {style['accentColor']}; }}",
        "  section.lead {",
        f"    background: linear-gradient(135deg, {style['primaryColor']} 0%, #1e293b 100%);",
        "    color: #f8fafc;",
        "  }",
        "  section.lead h1, section.lead h2 { color: #ffffff; }",
        "---",
        "",
    ]

    slides = spec.get("slides") or []
    for idx, slide in enumerate(slides):
        if idx > 0:
            lines.extend(["---", ""])
        layout = str(slide.get("layout") or "bullets").lower()
        title = str(slide.get("title") or "")
        kicker = str(slide.get("kicker") or "")
        if layout in {"title", "closing"}:
            lines.append("<!-- _class: lead -->")
            if layout == "title":
                lines.append("<!-- _paginate: false -->")
            lines.append(f"# {title}")
            if slide.get("subtitle"):
                lines.append(f"\n### {slide['subtitle']}")
            for b in slide.get("bullets") or []:
                lines.append(f"- {b}")
            if slide.get("meta"):
                lines.append(f"\n_{slide['meta']}_")
        else:
            if kicker:
                lines.append(f"**{kicker.upper()}**")
            lines.append(f"## {title}\n")
            if layout == "two_column":
                left = slide.get("left") or {}
                right = slide.get("right") or {}
                lines.append(f"### {left.get('heading', '')}")
                for b in left.get("bullets") or []:
                    lines.append(f"- {b}")
                lines.append(f"\n### {right.get('heading', '')}")
                for b in right.get("bullets") or []:
                    lines.append(f"- {b}")
            elif layout == "metrics":
                for m in slide.get("metrics") or []:
                    detail = f" — {m['detail']}" if m.get("detail") else ""
                    lines.append(f"- **{m.get('value', '')}** {m.get('label', '')}{detail}")
            elif layout == "code":
                lang = str(slide.get("language") or "")
                lines.append(f"```{lang}\n{slide.get('code', '')}\n```")
                for b in slide.get("bullets") or []:
                    lines.append(f"- {b}")
            elif layout == "table":
                headers = slide.get("headers") or []
                rows = slide.get("rows") or []
                if headers:
                    lines.append("| " + " | ".join(str(h) for h in headers) + " |")
                    lines.append("| " + " | ".join("---" for _ in headers) + " |")
                for r in rows:
                    lines.append("| " + " | ".join(str(c) for c in r) + " |")
            elif layout == "diagram":
                lines.append(f"```mermaid\n{slide.get('mermaid', '')}\n```")
                for b in slide.get("bullets") or []:
                    lines.append(f"- {b}")
            else:
                for b in slide.get("bullets") or []:
                    lines.append(f"- {b}")

        if slide.get("callout"):
            lines.append(f"\n> {slide['callout']}")
        if slide.get("notes"):
            lines.append(f"\n<!--\n{slide['notes']}\n-->")
        lines.append("")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        return (15, 23, 42)
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def build_pptx(spec: dict[str, Any], style: dict[str, str], output_path: Path) -> bool:
    try:
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.util import Inches, Pt
    except ImportError:
        print(
            "Nota: 'python-pptx' non è installato. Installa con `pip install python-pptx` per generare .pptx nativi.",
            file=sys.stderr,
        )
        return False

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    primary = RGBColor(*_hex_to_rgb(style["primaryColor"]))
    accent = RGBColor(*_hex_to_rgb(style["accentColor"]))
    text_rgb = RGBColor(*_hex_to_rgb(style["textColor"]))
    muted_rgb = RGBColor(*_hex_to_rgb(style["mutedColor"]))
    white = RGBColor(255, 255, 255)
    surface = RGBColor(*_hex_to_rgb(style["surfaceColor"]))

    footer = str(spec.get("footer") or style.get("footerText") or spec.get("title") or "")
    slides = spec.get("slides") or []

    for idx, s in enumerate(slides, start=1):
        slide = prs.slides.add_slide(blank_layout)
        layout = str(s.get("layout") or "bullets").lower()

        if layout in {"title", "closing"}:
            bg = slide.background.fill
            bg.solid()
            bg.fore_color.rgb = primary

            bar = slide.shapes.add_shape(1, Inches(0.9), Inches(1.8), Inches(1.1), Inches(0.1))
            bar.fill.solid()
            bar.fill.fore_color.rgb = accent
            bar.line.fill.background()

            tb = slide.shapes.add_textbox(Inches(0.9), Inches(2.1), Inches(11.5), Inches(2.2))
            tf = tb.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = str(s.get("title") or "")
            p.font.size = Pt(40)
            p.font.bold = True
            p.font.color.rgb = white
            p.font.name = style["fontHeading"]

            if s.get("subtitle"):
                p2 = tf.add_paragraph()
                p2.text = str(s["subtitle"])
                p2.font.size = Pt(20)
                p2.font.color.rgb = RGBColor(203, 213, 225)
                p2.space_before = Pt(14)

            for b in s.get("bullets") or []:
                pb = tf.add_paragraph()
                pb.text = f"• {b}"
                pb.font.size = Pt(18)
                pb.font.color.rgb = RGBColor(226, 232, 240)
                pb.space_before = Pt(8)

            if s.get("meta"):
                mt = slide.shapes.add_textbox(Inches(0.9), Inches(6.2), Inches(11.5), Inches(0.5))
                mp = mt.text_frame.paragraphs[0]
                mp.text = str(s["meta"])
                mp.font.size = Pt(14)
                mp.font.color.rgb = RGBColor(148, 163, 184)
        else:
            # Header
            if s.get("kicker"):
                kb = slide.shapes.add_textbox(Inches(0.8), Inches(0.45), Inches(11.7), Inches(0.35))
                kp = kb.text_frame.paragraphs[0]
                kp.text = str(s["kicker"]).upper()
                kp.font.size = Pt(11)
                kp.font.bold = True
                kp.font.color.rgb = accent

            hb = slide.shapes.add_textbox(Inches(0.8), Inches(0.78), Inches(11.7), Inches(0.8))
            hp = hb.text_frame.paragraphs[0]
            hp.text = str(s.get("title") or "")
            hp.font.size = Pt(28)
            hp.font.bold = True
            hp.font.color.rgb = primary
            hp.font.name = style["fontHeading"]

            if layout == "two_column":
                for col_idx, side_key in enumerate(("left", "right")):
                    side = s.get(side_key) or {}
                    left_in = 0.8 + col_idx * 6.05
                    box = slide.shapes.add_shape(1, Inches(left_in), Inches(1.8), Inches(5.65), Inches(4.5))
                    box.fill.solid()
                    box.fill.fore_color.rgb = surface
                    box.line.color.rgb = accent if col_idx == 1 else RGBColor(226, 232, 240)
                    tf = box.text_frame
                    tf.word_wrap = True
                    p0 = tf.paragraphs[0]
                    p0.text = str(side.get("heading") or "")
                    p0.font.size = Pt(18)
                    p0.font.bold = True
                    p0.font.color.rgb = primary
                    for b in side.get("bullets") or []:
                        pb = tf.add_paragraph()
                        pb.text = f"• {b}"
                        pb.font.size = Pt(15)
                        pb.font.color.rgb = text_rgb
                        pb.space_before = Pt(8)
            elif layout == "metrics":
                metrics = s.get("metrics") or []
                count = max(1, len(metrics))
                card_w = min(3.7, (11.7 - 0.3 * (count - 1)) / count)
                for mi, m in enumerate(metrics):
                    x = 0.8 + mi * (card_w + 0.3)
                    box = slide.shapes.add_shape(1, Inches(x), Inches(2.1), Inches(card_w), Inches(3.2))
                    box.fill.solid()
                    box.fill.fore_color.rgb = surface
                    box.line.color.rgb = accent
                    tf = box.text_frame
                    tf.word_wrap = True
                    p0 = tf.paragraphs[0]
                    p0.text = str(m.get("value") or "")
                    p0.font.size = Pt(34)
                    p0.font.bold = True
                    p0.font.color.rgb = accent
                    p1 = tf.add_paragraph()
                    p1.text = str(m.get("label") or "")
                    p1.font.size = Pt(16)
                    p1.font.bold = True
                    p1.font.color.rgb = primary
                    p1.space_before = Pt(8)
                    if m.get("detail"):
                        p2 = tf.add_paragraph()
                        p2.text = str(m["detail"])
                        p2.font.size = Pt(13)
                        p2.font.color.rgb = muted_rgb
                        p2.space_before = Pt(6)
            elif layout == "table":
                headers = s.get("headers") or []
                rows = s.get("rows") or []
                if headers:
                    tbl_shape = slide.shapes.add_table(
                        len(rows) + 1, len(headers), Inches(0.8), Inches(1.85), Inches(11.7), Inches(4.2)
                    )
                    tbl = tbl_shape.table
                    for ci, h in enumerate(headers):
                        cell = tbl.cell(0, ci)
                        cell.text = str(h)
                        cell.fill.solid()
                        cell.fill.fore_color.rgb = primary
                        for p in cell.text_frame.paragraphs:
                            p.font.color.rgb = white
                            p.font.bold = True
                            p.font.size = Pt(14)
                    for ri, row in enumerate(rows, start=1):
                        for ci, val in enumerate(row[: len(headers)]):
                            cell = tbl.cell(ri, ci)
                            cell.text = str(val)
                            for p in cell.text_frame.paragraphs:
                                p.font.color.rgb = text_rgb
                                p.font.size = Pt(13)
            else:
                body_box = slide.shapes.add_textbox(Inches(0.8), Inches(1.8), Inches(11.7), Inches(4.5))
                tf = body_box.text_frame
                tf.word_wrap = True
                first = True
                if layout == "code" and s.get("code"):
                    p = tf.paragraphs[0]
                    p.text = str(s["code"])
                    p.font.name = "Consolas"
                    p.font.size = Pt(13)
                    p.font.color.rgb = primary
                    first = False
                elif layout == "diagram" and s.get("mermaid"):
                    p = tf.paragraphs[0]
                    p.text = f"[Diagramma Mermaid]\n{s['mermaid']}"
                    p.font.name = "Consolas"
                    p.font.size = Pt(12)
                    p.font.color.rgb = muted_rgb
                    first = False
                for b in s.get("bullets") or []:
                    p = tf.paragraphs[0] if first else tf.add_paragraph()
                    first = False
                    p.text = f"• {b}"
                    p.font.size = Pt(18)
                    p.font.color.rgb = text_rgb
                    p.space_before = Pt(10)

            if s.get("callout"):
                cb = slide.shapes.add_textbox(Inches(0.8), Inches(6.25), Inches(11.7), Inches(0.45))
                cp = cb.text_frame.paragraphs[0]
                cp.text = str(s["callout"])
                cp.font.size = Pt(14)
                cp.font.bold = True
                cp.font.color.rgb = accent

            fb = slide.shapes.add_textbox(Inches(0.8), Inches(6.85), Inches(11.7), Inches(0.35))
            fp = fb.text_frame.paragraphs[0]
            fp.text = f"{footer}    |    {idx} / {len(slides)}"
            fp.font.size = Pt(11)
            fp.font.color.rgb = muted_rgb

        if s.get("notes"):
            slide.notes_slide.notes_text_frame.text = str(s["notes"])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Genera presentazioni tecniche (HTML/PDF, Marp, PPTX) da JSON.")
    parser.add_argument("spec", help="File JSON con la scaletta della presentazione")
    parser.add_argument("--output", "-o", required=True, help="Percorso file di output (es. deck.html o deck)")
    parser.add_argument(
        "--format",
        "-f",
        choices=("html", "marp", "pptx", "all"),
        default="html",
        help="Formato di uscita",
    )
    args = parser.parse_args()

    spec_path = Path(args.spec).expanduser().resolve()
    if not spec_path.is_file():
        print(f"Errore: file spec non trovato: {spec_path}", file=sys.stderr)
        return 2

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    style = load_deck_style()
    warnings = audit_deck_density(spec)
    out = Path(args.output).expanduser().resolve()
    generated: list[str] = []

    if args.format == "html":
        build_html(spec, style, out)
        generated.append(str(out))
    elif args.format == "marp":
        build_marp(spec, style, out)
        generated.append(str(out))
    elif args.format == "pptx":
        if not build_pptx(spec, style, out):
            return 1
        generated.append(str(out))
    else:
        stem = out.with_suffix("")
        html_out = stem.with_suffix(".html")
        marp_out = stem.with_suffix(".md")
        pptx_out = stem.with_suffix(".pptx")
        build_html(spec, style, html_out)
        generated.append(str(html_out))
        build_marp(spec, style, marp_out)
        generated.append(str(marp_out))
        if build_pptx(spec, style, pptx_out):
            generated.append(str(pptx_out))

    print(f"Presentazione generata ({len(spec.get('slides') or [])} slide):")
    for g in generated:
        print(f"  - {g}")
    if warnings:
        print("Avvisi densità slide:")
        for w in warnings:
            print(f"  - {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
