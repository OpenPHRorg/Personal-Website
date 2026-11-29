#!/usr/bin/env python3
"""
Single-source deterministic generator & verifier for Muse Agent Layer artifacts:
- executive-ops/data/muse_layer.js
- executive-ops/agents/<slug>/index.html (6 public case-study pages)
- executive-ops/deck/index.html (8-slide interactive web briefing + print PDF styles)
- executive-ops/exports/muse-agent-layer-sep-nov-2026.pdf (8-page vector PDF)
- executive-ops/exports/muse-agent-layer-sep-nov-2026.pptx (8-slide widescreen PPTX)
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

import fitz  # PyMuPDF
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

SCRIPT_DIR = Path(__file__).resolve().parent
EXEC_OPS_DIR = SCRIPT_DIR.parent
DATA_JSON = EXEC_OPS_DIR / "data" / "muse_layer.json"
DATA_JS = EXEC_OPS_DIR / "data" / "muse_layer.js"
AGENTS_DIR = EXEC_OPS_DIR / "agents"
DECK_DIR = EXEC_OPS_DIR / "deck"
EXPORTS_DIR = EXEC_OPS_DIR / "exports"

PDF_PATH = EXPORTS_DIR / "muse-agent-layer-sep-nov-2026.pdf"
PPTX_PATH = EXPORTS_DIR / "muse-agent-layer-sep-nov-2026.pptx"

FONT_SERIF_BOLD = Path("C:/Windows/Fonts/georgiab.ttf")
FONT_SANS = Path("C:/Windows/Fonts/arial.ttf")
FONT_SANS_BOLD = Path("C:/Windows/Fonts/arialbd.ttf")


def esc(val: object) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def write_muse_js(data: dict) -> None:
    DATA_JS.write_text(
        "window.MUSE_AGENT_DATA = " + json.dumps(data, indent=2, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )


def _format_sop_step(step: str) -> str:
    if ":" in step:
        head, tail = step.split(":", 1)
        return f'<strong class="font-semibold text-slate-900">{esc(head)}:</strong>{esc(tail)}'
    return esc(step)


def render_agent_page(agent: dict, prev_agent: dict, next_agent: dict) -> str:
    sop_rows = "\n".join(
        f"""          <li class="flex items-start gap-3.5 p-4 rounded-xl bg-slate-50/90 border border-slate-200/80">
            <span class="w-7 h-7 rounded-full bg-slate-900 text-white text-xs font-bold flex items-center justify-center flex-shrink-0 mt-0.5 tnum">{idx}</span>
            <p class="text-sm text-slate-700 leading-relaxed">{_format_sop_step(step)}</p>
          </li>"""
        for idx, step in enumerate(agent["sop"], 1)
    )

    ts = agent["timeSeries"]
    traj_cards = "\n".join(
        f"""          <div class="bg-slate-50 border border-slate-200/80 rounded-xl p-4">
            <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">{esc(tr["label"])}</p>
            <p class="text-lg font-serif font-bold text-slate-900 mt-1 tnum">{esc(tr["value"])}</p>
            <p class="text-xs text-slate-500 mt-1 leading-snug">{esc(tr["detail"])}</p>
          </div>"""
        for tr in ts["trajectories"]
    )

    bars = ts["bars"]
    max_val = max([b["value"] for b in bars] + [1])
    bar_rows = []
    for b in bars:
        val = b["value"]
        pct = max(4, round((val / max_val) * 100, 1)) if val > 0 else 0
        fill_cls = "bg-blue-600 h-2.5 rounded-full" if val > 0 else "bg-emerald-500 h-2.5 rounded-full"
        disp_cls = "text-slate-900" if val > 0 else "text-emerald-700"
        bar_rows.append(
            f"""          <div class="space-y-1.5">
            <div class="flex flex-wrap items-baseline justify-between gap-2 text-xs">
              <span class="font-semibold text-slate-800 tnum">{esc(b["period"])}</span>
              <span class="font-mono font-semibold {disp_cls} tnum">{esc(b["display"])}</span>
            </div>
            <div class="w-full h-2.5 bg-slate-100 border border-slate-200/70 rounded-full overflow-hidden">
              <div class="{fill_cls}" style="width: {pct}%"></div>
            </div>
            <p class="text-xs text-slate-500 leading-snug">{esc(b["note"])}</p>
          </div>"""
        )
    bars_html = "\n".join(bar_rows)

    metric_rows = "\n".join(
        f"""            <tr class="hover:bg-slate-50/70 transition-colors">
              <td class="py-3 px-5 font-mono text-xs font-semibold text-slate-600 whitespace-nowrap tnum align-top">{esc(row["date"])}</td>
              <td class="py-3 px-5 text-sm text-slate-800 leading-relaxed">{esc(row["metric"])}</td>
            </tr>"""
        for row in agent["datedMetrics"]
    )

    live_surface = agent.get("liveSurface") or ""
    live_url = agent.get("liveUrl")
    dot_html = """<span class="relative flex h-2 w-2"><span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span><span class="relative inline-flex rounded-full h-2 w-2 bg-emerald-600"></span></span>"""
    if live_url:
        if str(live_url).startswith("http"):
            live_badge_html = (
                f'<a href="{esc(live_url)}" target="_blank" rel="noopener noreferrer" '
                f'class="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100 transition-colors">'
                f'{dot_html}Live &bull; {esc(live_surface)} &rarr;</a>'
            )
        else:
            rel_href = "../../../" + str(live_url).lstrip("/")
            live_badge_html = (
                f'<a href="{esc(rel_href)}" '
                f'class="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100 transition-colors">'
                f'{dot_html}Live &bull; {esc(live_surface)} &rarr;</a>'
            )
    else:
        live_badge_html = (
            f'<span class="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">'
            f'{dot_html}Live &bull; {esc(live_surface)}</span>'
        )

    return f"""<!DOCTYPE html>
<html lang="en" class="scroll-smooth scroll-pt-24">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(agent["name"])} &mdash; Agent Case Study | Caleb Li AI Ops</title>
  <meta name="description" content="{esc(agent["summary"])}" />
  <meta name="theme-color" content="#ffffff" />
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><rect width='100' height='100' rx='20' fill='%230f172a'/><text x='50' y='65' font-family='serif' font-size='45' font-weight='bold' fill='white' text-anchor='middle'>CL<tspan fill='%232563eb'>.</tspan></text></svg>" />
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Playfair+Display:ital,wght@0,600;0,700;1,600&display=swap" rel="stylesheet" />
  <script>
    tailwind.config = {{
      theme: {{
        extend: {{
          fontFamily: {{
            sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
            serif: ['Playfair Display', 'Georgia', 'serif'],
          }}
        }}
      }}
    }};
  </script>
  <style>
    body {{
      background-color: #ffffff;
      color: #334155;
      line-height: 1.7;
      -webkit-font-smoothing: antialiased;
    }}
    .tnum {{
      font-variant-numeric: tabular-nums;
    }}
    .glass-card {{
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 1rem;
    }}
  </style>
</head>
<body class="antialiased relative overflow-x-hidden">
  <header class="fixed w-full top-0 z-50 bg-white/95 backdrop-blur-md border-b border-slate-200/80">
    <nav class="container mx-auto px-6 py-4 flex justify-between items-center max-w-5xl">
      <div class="flex items-center gap-2.5 text-sm">
        <a href="../../../" class="font-serif text-xl font-bold text-slate-900 tracking-wide">CL<span class="text-blue-600">.</span></a>
        <span class="text-slate-300">/</span>
        <a href="../../" class="text-xs font-semibold uppercase tracking-widest text-slate-500 hover:text-slate-900">AI Ops</a>
        <span class="text-slate-300">/</span>
        <span class="text-xs font-semibold uppercase tracking-widest text-blue-700">Agent Study</span>
      </div>
      <div class="flex items-center gap-2.5">
        <a href="../../../#live-agents" class="px-3.5 py-1.5 text-xs font-semibold text-slate-700 bg-white border border-slate-200 rounded-full hover:border-slate-300 hover:text-slate-900 transition-all">&larr; Live Agents</a>
        <a href="../../#agents" class="hidden sm:inline-flex px-3.5 py-1.5 text-xs font-semibold text-slate-600 bg-slate-50 border border-slate-200 rounded-full hover:border-slate-300 hover:text-slate-900 transition-all">AI Ops Hub</a>
        <a href="../../deck/" class="hidden sm:inline-flex px-3.5 py-1.5 text-xs font-semibold text-white bg-slate-900 rounded-full hover:bg-slate-800 transition-all">8-Slide Deck</a>
      </div>
    </nav>
  </header>

  <main class="container mx-auto px-6 md:px-10 pt-28 pb-20 max-w-5xl space-y-10">
    <section class="pb-8 border-b border-slate-200">
      <div class="flex flex-wrap items-center gap-2.5 mb-4">
        {live_badge_html}
        <span class="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200">{esc(agent["layerBadge"])}</span>
        <span class="inline-flex items-center px-3 py-1 rounded-full text-xs font-medium bg-slate-100 text-slate-700 border border-slate-200 tnum">{esc(agent["headlineStats"])}</span>
      </div>
      <h1 class="text-3xl md:text-5xl font-serif font-bold text-slate-900 tracking-tight mb-3">{esc(agent["name"])}</h1>
      <p class="text-base md:text-lg text-slate-600 max-w-3xl mb-5">{esc(agent["role"])} &mdash; {esc(agent["summary"])}</p>
      <div class="flex flex-wrap items-center gap-2 text-xs font-semibold">
        <a href="#narrative" class="px-3 py-1.5 rounded-full bg-slate-100 text-slate-700 hover:bg-slate-200 transition-colors">01. Narrative</a>
        <a href="#sop" class="px-3 py-1.5 rounded-full bg-slate-100 text-slate-700 hover:bg-slate-200 transition-colors">02. SOP</a>
        <a href="#dated-metrics" class="px-3 py-1.5 rounded-full bg-slate-100 text-slate-700 hover:bg-slate-200 transition-colors">03. Time-Series &amp; Dated Impact</a>
      </div>
    </section>

    <!-- 1. Narrative -->
    <section id="narrative" class="glass-card p-6 md:p-8 border-t-4 border-t-slate-900">
      <span class="text-[11px] font-semibold uppercase tracking-widest text-blue-600">Section 01</span>
      <h2 class="text-2xl font-serif font-semibold text-slate-900 mt-1 mb-4">1. Narrative</h2>
      <p class="text-base text-slate-700 leading-relaxed">{esc(agent["narrative"])}</p>
    </section>

    <!-- 2. Standard Operating Procedure -->
    <section id="sop" class="glass-card p-6 md:p-8 border-t-4 border-t-blue-600">
      <span class="text-[11px] font-semibold uppercase tracking-widest text-blue-600">Section 02</span>
      <h2 class="text-2xl font-serif font-semibold text-slate-900 mt-1 mb-5">2. Standard Operating Procedure (SOP)</h2>
      <ol class="space-y-3">
{sop_rows}
      </ol>
    </section>

    <!-- 3. Time-Series & Dated Impact Metrics -->
    <section id="dated-metrics" class="glass-card overflow-hidden border-t-4 border-t-emerald-600">
      <div class="px-6 py-5 border-b border-slate-200 bg-slate-50/70 flex flex-wrap items-center justify-between gap-2">
        <div>
          <span class="text-[11px] font-semibold uppercase tracking-widest text-emerald-700">Section 03</span>
          <h2 class="text-2xl font-serif font-semibold text-slate-900 mt-0.5">3. Time-Series &amp; Dated Impact Metrics</h2>
          <p class="text-xs text-slate-500 mt-1 tnum">{esc(ts["summary"])}</p>
        </div>
        <span class="text-xs font-medium text-slate-500 tnum">{len(agent["datedMetrics"])} Verified Milestones</span>
      </div>

      <div id="timeseries-chart" class="p-6 border-b border-slate-200 space-y-6">
        <div>
          <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h3 class="text-sm font-semibold text-slate-800 uppercase tracking-wider">{esc(ts["title"])}</h3>
            <span class="text-xs font-medium text-slate-400 tnum">{esc(ts["unit"])}</span>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 mb-6">
{traj_cards}
          </div>
          <div class="space-y-4">
{bars_html}
          </div>
        </div>
      </div>

      <div class="px-6 py-3.5 bg-slate-50/40 border-b border-slate-200 flex items-center justify-between">
        <h3 class="text-sm font-semibold text-slate-800 uppercase tracking-wider">Dated Impact Metrics Log</h3>
        <span class="text-xs text-slate-400">Chronological Verified Outcomes</span>
      </div>
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse">
          <thead>
            <tr class="border-b border-slate-200 bg-white">
              <th class="py-3 px-5 font-semibold text-slate-500 text-xs uppercase tracking-wider whitespace-nowrap">Date</th>
              <th class="py-3 px-5 font-semibold text-slate-500 text-xs uppercase tracking-wider">Verified Outcome / Deliverable</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
{metric_rows}
          </tbody>
        </table>
      </div>
    </section>

    <!-- Switch Agent Navigation -->
    <section class="flex flex-wrap items-center justify-between gap-4 pt-4">
      <a href="../{esc(prev_agent["slug"])}/" class="glass-card px-5 py-3 text-xs font-semibold text-slate-700 hover:border-slate-300 hover:text-slate-900 transition-all">
        &larr; {esc(prev_agent["name"])}
      </a>
      <a href="../../../#live-agents" class="text-xs font-semibold text-blue-600 hover:underline">Back to Live Agents on Front Page</a>
      <a href="../{esc(next_agent["slug"])}/" class="glass-card px-5 py-3 text-xs font-semibold text-slate-700 hover:border-slate-300 hover:text-slate-900 transition-all">
        {esc(next_agent["name"])} &rarr;
      </a>
    </section>
  </main>

  <footer class="border-t border-slate-200 py-8 bg-slate-50/50">
    <div class="container mx-auto px-6 max-w-5xl flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-500">
      <p>&copy; <span id="currentYear"></span> Caleb Li &bull; Executive AI Operating Model</p>
      <p class="text-slate-400">Sanitized public outcomes &bull; Privacy firewall enforced</p>
    </div>
  </footer>
  <script>
    document.getElementById('currentYear').textContent = new Date().getFullYear();
  </script>
</body>
</html>
"""


def render_deck_page(data: dict) -> str:
    slides = data["slides"]
    total = len(slides)
    meta = data["meta"]

    slide_sections = []
    for s in slides:
        bullets_html = "\n".join(
            f"""          <li class="flex items-start gap-3">
            <span class="w-2 h-2 rounded-full bg-blue-600 flex-shrink-0 mt-2.5"></span>
            <span class="text-sm md:text-base text-slate-700 leading-relaxed">{esc(b)}</span>
          </li>"""
            for b in s["bullets"]
        )
        slide_sections.append(
            f"""      <article class="deck-slide glass-card p-7 md:p-10 border-t-4 border-t-slate-900 flex flex-col justify-between min-h-[420px]" data-slide-index="{s["number"] - 1}">
        <div>
          <div class="flex flex-wrap items-center justify-between gap-3 mb-5">
            <span class="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200">{esc(s["eyebrow"])}</span>
            <span class="text-xs font-mono font-semibold text-slate-400 tnum">Slide {s["number"]} of {total}</span>
          </div>
          <h2 class="text-2xl md:text-4xl font-serif font-bold text-slate-900 tracking-tight mb-3">{esc(s["title"])}</h2>
          <p class="text-base text-slate-500 mb-6">{esc(s["subtitle"])}</p>
          <div class="inline-flex items-center px-4 py-2 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs md:text-sm font-semibold mb-6 tnum">
            {esc(s["callout"])}
          </div>
          <ul class="space-y-3.5">
{bullets_html}
          </ul>
        </div>
        <div class="pt-6 mt-8 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
          <span>Caleb Li &bull; Muse Agent Layer &amp; 4-Tier AI Operating Model</span>
          <span class="tnum">{esc(meta["period"])} &bull; Updated {esc(meta["updated"])}</span>
        </div>
      </article>"""
        )

    slides_html = "\n".join(slide_sections)
    pills_html = "\n".join(
        f"""        <button type="button" data-slide-jump="{s["number"] - 1}" class="slide-pill px-3 py-1.5 rounded-full text-xs font-semibold border border-slate-200 bg-white text-slate-600 hover:border-slate-300 tnum">{s["number"]}. {esc(s["title"].split(" — ")[0])}</button>"""
        for s in slides
    )

    return f"""<!DOCTYPE html>
<html lang="en" class="scroll-smooth">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(meta["title"])} &mdash; 8-Slide Briefing | Caleb Li</title>
  <meta name="description" content="{esc(meta["subtitle"])}" />
  <meta name="theme-color" content="#ffffff" />
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><rect width='100' height='100' rx='20' fill='%230f172a'/><text x='50' y='65' font-family='serif' font-size='45' font-weight='bold' fill='white' text-anchor='middle'>CL<tspan fill='%232563eb'>.</tspan></text></svg>" />
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Playfair+Display:ital,wght@0,600;0,700;1,600&display=swap" rel="stylesheet" />
  <script>
    tailwind.config = {{
      theme: {{
        extend: {{
          fontFamily: {{
            sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
            serif: ['Playfair Display', 'Georgia', 'serif'],
          }}
        }}
      }}
    }};
  </script>
  <style>
    body {{
      background-color: #f8fafc;
      color: #334155;
      line-height: 1.65;
      -webkit-font-smoothing: antialiased;
    }}
    .tnum {{ font-variant-numeric: tabular-nums; }}
    .glass-card {{
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 1rem;
      box-shadow: 0 12px 30px -15px rgba(15, 23, 42, 0.1);
    }}
    @media print {{
      @page {{ size: landscape; margin: 0.4in; }}
      body {{ background: #ffffff; }}
      .no-print {{ display: none !important; }}
      .deck-slide {{
        display: flex !important;
        break-after: page;
        page-break-after: always;
        box-shadow: none !important;
        min-height: 92vh !important;
      }}
    }}
  </style>
</head>
<body class="antialiased">
  <header class="no-print fixed w-full top-0 z-50 bg-white/95 backdrop-blur-md border-b border-slate-200/80">
    <nav class="container mx-auto px-6 py-3.5 flex flex-wrap justify-between items-center gap-3 max-w-5xl">
      <div class="flex items-center gap-2.5">
        <a href="../../" class="font-serif text-xl font-bold text-slate-900">CL<span class="text-blue-600">.</span></a>
        <span class="text-slate-300">/</span>
        <a href="../" class="text-xs font-semibold uppercase tracking-widest text-slate-500 hover:text-slate-900">AI Ops</a>
        <span class="text-slate-300">/</span>
        <span class="text-xs font-semibold uppercase tracking-widest text-blue-700">8-Slide Deck</span>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <a id="deck-download-pdf" href="../{esc(meta["pdfHref"])}" download="muse-agent-layer-sep-nov-2026.pdf" class="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold text-white bg-slate-900 hover:bg-slate-800 rounded-full transition-all">
          Download PDF
        </a>
        <a id="deck-download-pptx" href="../{esc(meta["pptxHref"])}" download="muse-agent-layer-sep-nov-2026.pptx" class="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-full transition-all">
          Download PPTX
        </a>
        <button id="deck-print-btn" type="button" class="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold text-slate-700 bg-white border border-slate-200 hover:border-slate-300 rounded-full transition-all">
          Print View
        </button>
        <a href="../" class="inline-flex items-center px-3 py-1.5 text-xs font-semibold text-slate-600 hover:text-slate-900">&larr; Back</a>
      </div>
    </nav>
  </header>

  <main class="container mx-auto px-6 md:px-10 pt-24 pb-16 max-w-5xl space-y-6">
    <div class="no-print flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-2">
        <button id="deck-prev-btn" type="button" class="px-4 py-2 text-xs font-semibold text-slate-700 bg-white border border-slate-200 rounded-full hover:border-slate-300 transition-all">&larr; Previous</button>
        <button id="deck-next-btn" type="button" class="px-4 py-2 text-xs font-semibold text-slate-700 bg-white border border-slate-200 rounded-full hover:border-slate-300 transition-all">Next &rarr;</button>
        <span id="deck-counter" class="text-xs font-mono text-slate-500 ml-2 tnum">1 / {total}</span>
      </div>
      <span class="text-xs text-slate-500">Keyboard: Left / Right arrows &bull; Exports share the exact canonical metrics</span>
    </div>

    <div class="no-print flex flex-wrap gap-2" id="deck-slide-pills">
{pills_html}
    </div>

    <section id="deck-slides-stage" class="space-y-6">
{slides_html}
    </section>
  </main>

  <script src="../data/muse_layer.js"></script>
  <script>
    (function () {{
      let activeIndex = 0;
      const slideEls = Array.from(document.querySelectorAll('.deck-slide'));
      const pillEls = Array.from(document.querySelectorAll('[data-slide-jump]'));
      const counterEl = document.getElementById('deck-counter');

      function showSlide(idx) {{
        const total = slideEls.length;
        if (!total) return;
        activeIndex = ((idx % total) + total) % total;
        slideEls.forEach(function (el, i) {{
          el.classList.toggle('hidden', i !== activeIndex);
        }});
        pillEls.forEach(function (btn, i) {{
          const active = i === activeIndex;
          btn.className = active
            ? 'slide-pill px-3 py-1.5 rounded-full text-xs font-semibold border border-slate-900 bg-slate-900 text-white tnum'
            : 'slide-pill px-3 py-1.5 rounded-full text-xs font-semibold border border-slate-200 bg-white text-slate-600 hover:border-slate-300 tnum';
        }});
        if (counterEl) counterEl.textContent = (activeIndex + 1) + ' / ' + total;
      }}

      document.getElementById('deck-prev-btn').addEventListener('click', function () {{ showSlide(activeIndex - 1); }});
      document.getElementById('deck-next-btn').addEventListener('click', function () {{ showSlide(activeIndex + 1); }});
      document.getElementById('deck-print-btn').addEventListener('click', function () {{ window.print(); }});
      pillEls.forEach(function (btn) {{
        btn.addEventListener('click', function () {{
          showSlide(Number(btn.getAttribute('data-slide-jump') || 0));
        }});
      }});
      document.addEventListener('keydown', function (e) {{
        if (e.key === 'ArrowRight') showSlide(activeIndex + 1);
        if (e.key === 'ArrowLeft') showSlide(activeIndex - 1);
      }});

      showSlide(0);
    }})();
  </script>
</body>
</html>
"""


def _pdf_safe(text: str) -> str:
    return text.replace("→", "->") if not FONT_SANS.exists() else text


def build_pdf(data: dict) -> None:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    total = len(data["slides"])
    meta = data["meta"]

    use_ttf = FONT_SERIF_BOLD.exists() and FONT_SANS.exists() and FONT_SANS_BOLD.exists()
    sans_font = fitz.Font(fontfile=str(FONT_SANS)) if use_ttf else None
    sans_bold_font = fitz.Font(fontfile=str(FONT_SANS_BOLD)) if use_ttf else None
    serif_bold_font = fitz.Font(fontfile=str(FONT_SERIF_BOLD)) if use_ttf else None

    c_navy = (0.059, 0.090, 0.165)      # #0f172a
    c_blue = (0.145, 0.388, 0.922)      # #2563eb
    c_blue_bg = (0.937, 0.965, 1.0)     # #eff6ff
    c_em = (0.016, 0.471, 0.341)        # #047857
    c_em_bg = (0.925, 0.992, 0.961)     # #ecfdf5
    c_slate = (0.200, 0.255, 0.333)     # #334155
    c_muted = (0.392, 0.455, 0.545)     # #64748b
    c_border = (0.886, 0.910, 0.941)    # #e2e8f0
    c_card = (0.973, 0.980, 0.988)      # #f8fafc

    for slide in data["slides"]:
        page = doc.new_page(width=960, height=540)
        if use_ttf:
            page.insert_font(fontname="CLSans", fontfile=str(FONT_SANS))
            page.insert_font(fontname="CLSansB", fontfile=str(FONT_SANS_BOLD))
            page.insert_font(fontname="CLSerifB", fontfile=str(FONT_SERIF_BOLD))
            f_sans, f_sans_b, f_serif_b = "CLSans", "CLSansB", "CLSerifB"
        else:
            f_sans, f_sans_b, f_serif_b = "helv", "hebo", "tibo"

        # Top navy stripe + outer container
        page.draw_rect(fitz.Rect(0, 0, 960, 10), color=c_navy, fill=c_navy)
        page.draw_rect(fitz.Rect(36, 30, 924, 504), color=c_border, fill=(1, 1, 1), width=1.2)

        # Eyebrow pill
        eyebrow = _pdf_safe(slide["eyebrow"].upper())
        eb_w = (sans_bold_font.text_length(eyebrow, fontsize=9.5) + 22) if sans_bold_font else max(160, len(eyebrow) * 6.5 + 22)
        pill_rect = fitz.Rect(58, 48, min(520, 58 + eb_w), 70)
        page.draw_rect(pill_rect, color=c_blue_bg, fill=c_blue_bg)
        page.insert_text(fitz.Point(69, 63), eyebrow, fontname=f_sans_b, fontsize=9.5, color=c_blue)

        # Top-right slide number
        slide_lbl = f"SLIDE {slide['number']} OF {total}"
        page.insert_text(fitz.Point(820, 63), slide_lbl, fontname=f_sans_b, fontsize=9.5, color=c_muted)

        # Title
        title_box = fitz.Rect(58, 82, 902, 142)
        rc_t = page.insert_textbox(title_box, _pdf_safe(slide["title"]), fontname=f_serif_b, fontsize=21.5, color=c_navy, lineheight=1.2)
        if rc_t < 0:
            raise RuntimeError(f"PDF title overflow on slide {slide['number']}: {slide['title']}")

        # Subtitle
        sub_box = fitz.Rect(58, 144, 902, 180)
        rc_s = page.insert_textbox(sub_box, _pdf_safe(slide["subtitle"]), fontname=f_sans, fontsize=11.5, color=c_muted, lineheight=1.25)
        if rc_s < 0:
            raise RuntimeError(f"PDF subtitle overflow on slide {slide['number']}")

        # Callout strip
        callout_rect = fitz.Rect(58, 186, 902, 218)
        page.draw_rect(callout_rect, color=(0.655, 0.953, 0.816), fill=c_em_bg, width=1.0)
        page.insert_textbox(
            fitz.Rect(70, 194, 890, 216),
            _pdf_safe(slide["callout"]),
            fontname=f_sans_b,
            fontsize=11,
            color=c_em,
        )

        # Bullets card
        bullets_panel = fitz.Rect(58, 230, 902, 466)
        page.draw_rect(bullets_panel, color=c_border, fill=c_card, width=0.8)

        y = 244.0
        for bullet in slide["bullets"]:
            page.draw_circle(fitz.Point(76, y + 6.5), 3.0, color=c_blue, fill=c_blue)
            txt = _pdf_safe(bullet)
            box = fitz.Rect(88, y, 886, 462)
            rc_b = page.insert_textbox(box, txt, fontname=f_sans, fontsize=11.0, color=c_slate, lineheight=1.24)
            if rc_b < 0:
                raise RuntimeError(f"PDF bullet overflow on slide {slide['number']}: {txt}")
            w = sans_font.text_length(txt, fontsize=11.0) if sans_font else len(txt) * 5.8
            lines = max(1, int(w // 785) + 1)
            y += lines * 14.5 + 11.0

        # Footer
        page.draw_line(fitz.Point(58, 476), fitz.Point(902, 476), color=c_border, width=0.8)
        page.insert_text(
            fitz.Point(58, 493),
            f"Caleb Li  |  {meta['title']}  |  $0 Free Tiers & Privacy Firewall Enforced",
            fontname=f_sans,
            fontsize=9,
            color=c_muted,
        )
        page.insert_text(
            fitz.Point(790, 493),
            f"Updated {meta['updated']}",
            fontname=f_sans,
            fontsize=9,
            color=c_muted,
        )

    doc.save(str(PDF_PATH), garbage=4, deflate=True)
    doc.close()


def build_pptx(data: dict) -> None:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    total = len(data["slides"])
    meta = data["meta"]

    rgb_navy = RGBColor(15, 23, 42)
    rgb_blue = RGBColor(37, 99, 235)
    rgb_blue_bg = RGBColor(239, 246, 255)
    rgb_em = RGBColor(4, 120, 87)
    rgb_em_bg = RGBColor(236, 253, 245)
    rgb_em_border = RGBColor(167, 243, 208)
    rgb_slate = RGBColor(51, 65, 85)
    rgb_muted = RGBColor(100, 116, 139)
    rgb_border = RGBColor(226, 232, 240)
    rgb_card = RGBColor(248, 250, 252)
    rgb_white = RGBColor(255, 255, 255)

    for slide_data in data["slides"]:
        slide = prs.slides.add_slide(blank_layout)

        # Background white card
        top_bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.14))
        top_bar.fill.solid()
        top_bar.fill.fore_color.rgb = rgb_navy
        top_bar.line.fill.background()

        outer = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(0.4), Inches(12.333), Inches(6.65))
        outer.adjustments[0] = 0.02
        outer.fill.solid()
        outer.fill.fore_color.rgb = rgb_white
        outer.line.color.rgb = rgb_border
        outer.line.width = Pt(1.2)

        # Eyebrow badge
        pill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.85), Inches(0.68), Inches(3.2), Inches(0.36))
        pill.adjustments[0] = 0.5
        pill.fill.solid()
        pill.fill.fore_color.rgb = rgb_blue_bg
        pill.line.fill.background()
        ptf = pill.text_frame
        ptf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p_para = ptf.paragraphs[0]
        p_para.alignment = PP_ALIGN.CENTER
        p_run = p_para.add_run()
        p_run.text = slide_data["eyebrow"].upper()
        p_run.font.name = "Segoe UI"
        p_run.font.size = Pt(10)
        p_run.font.bold = True
        p_run.font.color.rgb = rgb_blue

        # Slide number top right
        num_box = slide.shapes.add_textbox(Inches(10.5), Inches(0.68), Inches(1.95), Inches(0.36))
        ntf = num_box.text_frame
        np = ntf.paragraphs[0]
        np.alignment = PP_ALIGN.RIGHT
        nr = np.add_run()
        nr.text = f"Slide {slide_data['number']} of {total}"
        nr.font.name = "Segoe UI"
        nr.font.size = Pt(11)
        nr.font.bold = True
        nr.font.color.rgb = rgb_muted

        # Title
        title_box = slide.shapes.add_textbox(Inches(0.85), Inches(1.16), Inches(11.6), Inches(0.82))
        ttf = title_box.text_frame
        ttf.word_wrap = True
        tp = ttf.paragraphs[0]
        tr = tp.add_run()
        tr.text = slide_data["title"]
        tr.font.name = "Georgia"
        tr.font.size = Pt(28)
        tr.font.bold = True
        tr.font.color.rgb = rgb_navy

        # Subtitle
        sub_box = slide.shapes.add_textbox(Inches(0.85), Inches(1.98), Inches(11.6), Inches(0.45))
        stf = sub_box.text_frame
        stf.word_wrap = True
        sp = stf.paragraphs[0]
        sr = sp.add_run()
        sr.text = slide_data["subtitle"]
        sr.font.name = "Segoe UI"
        sr.font.size = Pt(14)
        sr.font.color.rgb = rgb_muted

        # Callout strip
        cshape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.85), Inches(2.55), Inches(11.6), Inches(0.5))
        cshape.adjustments[0] = 0.2
        cshape.fill.solid()
        cshape.fill.fore_color.rgb = rgb_em_bg
        cshape.line.color.rgb = rgb_em_border
        cshape.line.width = Pt(1)
        ctf = cshape.text_frame
        ctf.vertical_anchor = MSO_ANCHOR.MIDDLE
        ctf.margin_left = Inches(0.2)
        cp = ctf.paragraphs[0]
        cr = cp.add_run()
        cr.text = slide_data["callout"]
        cr.font.name = "Segoe UI"
        cr.font.size = Pt(13)
        cr.font.bold = True
        cr.font.color.rgb = rgb_em

        # Bullets container card
        bcard = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.85), Inches(3.22), Inches(11.6), Inches(3.15))
        bcard.adjustments[0] = 0.04
        bcard.fill.solid()
        bcard.fill.fore_color.rgb = rgb_card
        bcard.line.color.rgb = rgb_border
        bcard.line.width = Pt(0.8)

        btf = bcard.text_frame
        btf.word_wrap = True
        btf.margin_left = Inches(0.32)
        btf.margin_right = Inches(0.32)
        btf.margin_top = Inches(0.24)
        btf.margin_bottom = Inches(0.2)

        for idx, bullet in enumerate(slide_data["bullets"]):
            bp = btf.paragraphs[0] if idx == 0 else btf.add_paragraph()
            bp.space_after = Pt(10)
            b_dot = bp.add_run()
            b_dot.text = "●  "
            b_dot.font.name = "Segoe UI"
            b_dot.font.size = Pt(11)
            b_dot.font.color.rgb = rgb_blue

            b_run = bp.add_run()
            b_run.text = bullet
            b_run.font.name = "Segoe UI"
            b_run.font.size = Pt(14)
            b_run.font.color.rgb = rgb_slate

        # Footer
        f_box = slide.shapes.add_textbox(Inches(0.85), Inches(6.55), Inches(11.6), Inches(0.32))
        ftf = f_box.text_frame
        fp = ftf.paragraphs[0]
        fr = fp.add_run()
        fr.text = f"Caleb Li  •  {meta['title']}  •  Updated {meta['updated']}  •  Privacy Firewall Enforced"
        fr.font.name = "Segoe UI"
        fr.font.size = Pt(10)
        fr.font.color.rgb = rgb_muted

    prs.save(str(PPTX_PATH))


def verify_exports(data: dict) -> None:
    expected_slides = data["slides"]
    expected_count = len(expected_slides)

    # 1. Verify PDF
    if not PDF_PATH.exists():
        raise FileNotFoundError(f"Missing PDF: {PDF_PATH}")
    doc = fitz.open(str(PDF_PATH))
    if len(doc) != expected_count:
        raise AssertionError(f"PDF page count {len(doc)} != expected {expected_count}")
    for i, slide in enumerate(expected_slides):
        raw_txt = doc[i].get_text()
        norm_txt = " ".join(raw_txt.split())
        if slide["title"] not in norm_txt and _pdf_safe(slide["title"]) not in norm_txt:
            raise AssertionError(f"PDF slide {i+1} missing title '{slide['title']}' in '{norm_txt[:120]}'")
        if "\ufffd" in raw_txt or "﴾" in raw_txt:
            raise AssertionError(f"PDF slide {i+1} contains corrupted glyph")
    doc.close()

    # 2. Verify PPTX
    if not PPTX_PATH.exists():
        raise FileNotFoundError(f"Missing PPTX: {PPTX_PATH}")
    prs = Presentation(str(PPTX_PATH))
    if len(prs.slides) != expected_count:
        raise AssertionError(f"PPTX slide count {len(prs.slides)} != expected {expected_count}")
    for i, slide in enumerate(expected_slides):
        texts = "\n".join(
            shape.text for shape in prs.slides[i].shapes if getattr(shape, "has_text_frame", False)
        )
        if slide["title"] not in texts:
            raise AssertionError(f"PPTX slide {i+1} missing title '{slide['title']}'")
        if slide["callout"] not in texts:
            raise AssertionError(f"PPTX slide {i+1} missing callout '{slide['callout']}'")

    print(
        f"VERIFIED EXPORTS: PDF ({PDF_PATH.stat().st_size:,} bytes, {expected_count} pages) & "
        f"PPTX ({PPTX_PATH.stat().st_size:,} bytes, {expected_count} slides)"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build & verify Muse Agent Layer static pages and PDF/PPTX deck")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()

    data = json.loads(DATA_JSON.read_text(encoding="utf-8"))
    if not args.verify_only:
        write_muse_js(data)

        agents = data["agents"]
        for i, agent in enumerate(agents):
            prev_a = agents[(i - 1) % len(agents)]
            next_a = agents[(i + 1) % len(agents)]
            out_dir = AGENTS_DIR / agent["slug"]
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "index.html").write_text(render_agent_page(agent, prev_a, next_a), encoding="utf-8")

        DECK_DIR.mkdir(parents=True, exist_ok=True)
        (DECK_DIR / "index.html").write_text(render_deck_page(data), encoding="utf-8")

        build_pdf(data)
        build_pptx(data)
        print(f"Generated muse_layer.js, {len(agents)} agent pages, deck/index.html, PDF & PPTX.")

    verify_exports(data)


if __name__ == "__main__":
    main()
