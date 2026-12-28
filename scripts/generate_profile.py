#!/usr/bin/env python3
"""
Generate animated GitHub profile SVGs (hero-habib.svg & stats-card.svg)
for habibetun using the portrait image and live GitHub API stats.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORTRAIT_PATH = ROOT / "assets" / "images" / "portrait.jpg"
SVG_DIR = ROOT / "assets" / "svg"

USERNAME = "habibetun"
DISPLAY_NAME = "Habib"
ROLE_TITLE = "Full-Stack Developer · Computer Engineering Student"
FOCUS_LINE = "Backend Architecture • System Design • Cybersecurity"
SPECIALTIES = "Modern Web Apps • Clean Architecture • APIs"
STACK_LINE = "Next.js • React • TypeScript • Prisma • MySQL • Node.js"

ASCII_CHARS = " .,:;i1tfLCG08@"


def fetch_json(url: str, token: str | None = None) -> dict | list | None:
    """Fetch JSON from GitHub REST API with optional bearer token."""
    headers = {
        "User-Agent": f"{USERNAME}-profile-generator",
        "Accept": "application/vnd.github+json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None


def get_github_stats() -> dict:
    """Collect public GitHub profile and repository metrics with safe fallback."""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    user_data = fetch_json(f"https://api.github.com/users/{USERNAME}", token) or {}
    repos_data = fetch_json(
        f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner",
        token,
    )

    public_repos = int(user_data.get("public_repos", 0) or 0)
    followers = int(user_data.get("followers", 0) or 0)
    total_stars = 0
    lang_counts: dict[str, int] = {}

    if isinstance(repos_data, list):
        for repo in repos_data:
            if not isinstance(repo, dict):
                continue
            total_stars += int(repo.get("stargazers_count", 0) or 0)
            lang = repo.get("language")
            if lang:
                lang_counts[lang] = lang_counts.get(lang, 0) + 1

    if lang_counts:
        total_lang_repos = sum(lang_counts.values())
        sorted_langs = sorted(lang_counts.items(), key=lambda x: x[1], reverse=True)[:4]
        languages = [
            (name, max(5, round((count / total_lang_repos) * 100)))
            for name, count in sorted_langs
        ]
    else:
        languages = [
            ("TypeScript", 45),
            ("JavaScript", 25),
            ("Next.js / React", 18),
            ("SQL / Prisma", 12),
        ]

    return {
        "public_repos": public_repos,
        "total_stars": total_stars,
        "followers": followers,
        "languages": languages,
        "updated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
    }


def pixels_to_ascii_grid(pixels: list[list[tuple[int, int, int]]]) -> list[list[tuple[str, str]]]:
    """Convert an RGB pixel matrix (rows x cols) to colored ASCII cells."""
    h = len(pixels)
    w = len(pixels[0]) if h else 0
    lums = [
        [0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b in row]
        for row in pixels
    ]

    grid: list[list[tuple[str, str]]] = []
    for y in range(h):
        row_cells: list[tuple[str, str]] = []
        for x in range(w):
            r, g, b = pixels[y][x]
            lum = lums[y][x]
            if lum < 16:
                row_cells.append((" ", "#05080F"))
                continue
            # Suppress isolated single-pixel star noise on black backgrounds.
            nbrs = sum(
                1
                for dy in (-1, 0, 1)
                for dx in (-1, 0, 1)
                if 0 <= y + dy < h and 0 <= x + dx < w and lums[y + dy][x + dx] >= 16
            )
            if nbrs < 3:
                row_cells.append((" ", "#05080F"))
                continue
            lifted = (lum / 255.0) ** 0.58
            idx = min(len(ASCII_CHARS) - 1, max(1, int(lifted * (len(ASCII_CHARS) - 1))))
            ch = ASCII_CHARS[idx]
            if b > 135 and g > 135 and lum > 170:
                color = "#00F2FE"
            elif g > r + 20:
                color = "#39D353"
            elif lum > 155:
                color = "#E2E8F0"
            elif lum > 85:
                color = "#7DD3FC"
            elif lum > 40:
                color = "#94A3B8"
            else:
                color = "#475569"
            row_cells.append((ch, color))
        grid.append(row_cells)
    return grid


def image_to_ascii_lines(img_path: Path, cols: int = 52, rows: int = 29) -> list[list[tuple[str, str]]]:
    """Crop tightly to the subject silhouette, boost contrast, and convert to colored ASCII cells."""
    from PIL import Image, ImageOps

    raw = Image.open(img_path).convert("RGB")
    gray = raw.convert("L")
    mask = gray.point(lambda p: 255 if p > 22 else 0)
    bbox = mask.getbbox()
    if bbox:
        w, h = raw.size
        pad_x = int((bbox[2] - bbox[0]) * 0.04)
        pad_y = int((bbox[3] - bbox[1]) * 0.04)
        crop_box = (
            max(0, bbox[0] - pad_x),
            max(0, bbox[1] - pad_y),
            min(w, bbox[2] + pad_x),
            min(h, bbox[3] + pad_y),
        )
        raw = raw.crop(crop_box)

    img = ImageOps.autocontrast(raw, cutoff=1).resize((cols, rows), Image.Resampling.LANCZOS)
    pixels = [[img.getpixel((x, y)) for x in range(cols)] for y in range(rows)]
    return pixels_to_ascii_grid(pixels)


def render_ascii_tspan_rows(grid: list[list[tuple[str, str]]], start_x: int = 26, start_y: int = 64, line_h: float = 10.2) -> str:
    """Render ASCII grid as animated SVG <text> rows with grouped color spans."""
    lines_svg: list[str] = []
    for row_idx, row in enumerate(grid):
        y = round(start_y + row_idx * line_h, 1)
        delay = round(row_idx * 0.03, 2)
        spans: list[str] = []
        cur_color = row[0][1]
        buf: list[str] = []
        for ch, color in row:
            if color == cur_color:
                buf.append(ch)
            else:
                text_chunk = html.escape("".join(buf)).replace(" ", "&#160;")
                spans.append(f'<tspan fill="{cur_color}">{text_chunk}</tspan>')
                cur_color = color
                buf = [ch]
        if buf:
            text_chunk = html.escape("".join(buf)).replace(" ", "&#160;")
            spans.append(f'<tspan fill="{cur_color}">{text_chunk}</tspan>')

        lines_svg.append(
            f'<text x="{start_x}" y="{y}" class="ascii-row" style="animation-delay:{delay}s">{"".join(spans)}</text>'
        )
    return "\n    ".join(lines_svg)


def generate_hero_svg(ascii_grid: list[list[tuple[str, str]]]) -> str:
    """Build the 900x380 terminal hero SVG with animated ASCII portrait and neofetch info."""
    ascii_markup = render_ascii_tspan_rows(ascii_grid)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 380" width="900" height="380" role="img" aria-label="{html.escape(DISPLAY_NAME)} - {html.escape(ROLE_TITLE)}">
  <defs>
    <linearGradient id="bg-grad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#070B12"/>
      <stop offset="100%" stop-color="#0B1220"/>
    </linearGradient>
    <linearGradient id="accent-grad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00F2FE"/>
      <stop offset="100%" stop-color="#39D353"/>
    </linearGradient>
    <style>
      .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
      .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
      .ascii-row {{
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        font-size: 9.2px;
        white-space: pre;
        opacity: 0;
        animation: fadeInRow 0.35s ease forwards;
      }}
      .info-row {{
        opacity: 0;
        animation: fadeInRow 0.45s ease forwards;
      }}
      .pulse {{
        animation: pulseGlow 2.2s ease-in-out infinite;
      }}
      .cursor {{
        animation: blink 1s step-end infinite;
      }}
      @keyframes fadeInRow {{
        from {{ opacity: 0; }}
        to {{ opacity: 1; }}
      }}
      @keyframes pulseGlow {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.35; }}
      }}
      @keyframes blink {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0; }}
      }}
    </style>
  </defs>

  <!-- Terminal Window Frame -->
  <rect x="1" y="1" width="898" height="378" rx="14" fill="url(#bg-grad)" stroke="#1E293B" stroke-width="1.5"/>
  <rect x="1" y="1" width="898" height="36" rx="14" fill="#0F172A"/>
  <rect x="1" y="24" width="898" height="13" fill="#0F172A"/>
  <line x1="1" y1="37" x2="899" y2="37" stroke="#1E293B" stroke-width="1"/>

  <!-- Window Controls -->
  <circle cx="24" cy="19" r="5.5" fill="#EF4444"/>
  <circle cx="44" cy="19" r="5.5" fill="#F59E0B"/>
  <circle cx="64" cy="19" r="5.5" fill="#39D353"/>
  <text x="450" y="23" text-anchor="middle" fill="#64748B" font-size="12" class="mono">habib@habibetun: ~/whoami</text>

  <!-- Left ASCII Portrait Panel -->
  <rect x="18" y="50" width="332" height="312" rx="10" fill="#05080F" stroke="#1E293B" stroke-width="1"/>
  {ascii_markup}

  <!-- Right Identity & Specs Panel -->
  <g transform="translate(376, 62)">
    <!-- Command Prompt -->
    <text x="0" y="14" fill="#39D353" font-size="13" class="mono">$ <tspan fill="#E2E8F0">neofetch --habib</tspan><tspan fill="#00F2FE" class="cursor">_</tspan></text>

    <!-- Display Name + Live Status -->
    <g class="info-row" style="animation-delay:0.15s">
      <text x="0" y="54" fill="url(#accent-grad)" font-size="30" font-weight="800" class="sans">{html.escape(DISPLAY_NAME)}</text>
      <text x="98" y="52" fill="#64748B" font-size="15" class="mono">@{USERNAME}</text>
      <circle cx="482" cy="45" r="5" fill="#39D353" class="pulse"/>
      <text x="470" y="49" text-anchor="end" fill="#39D353" font-size="11.5" font-weight="600" class="mono">ONLINE</text>
    </g>

    <!-- Role Title -->
    <g class="info-row" style="animation-delay:0.25s">
      <text x="0" y="82" fill="#E2E8F0" font-size="15" font-weight="600" class="sans">{html.escape(ROLE_TITLE)}</text>
      <line x1="0" y1="98" x2="490" y2="98" stroke="#1E293B" stroke-width="1"/>
    </g>

    <!-- Specs Rows -->
    <g class="info-row" style="animation-delay:0.35s">
      <text x="0" y="126" fill="#00F2FE" font-size="12.5" font-weight="700" class="mono">FOCUS</text>
      <text x="105" y="126" fill="#CBD5E1" font-size="12" class="mono">{html.escape(FOCUS_LINE)}</text>
    </g>

    <g class="info-row" style="animation-delay:0.45s">
      <text x="0" y="154" fill="#00F2FE" font-size="12.5" font-weight="700" class="mono">DOMAINS</text>
      <text x="105" y="154" fill="#CBD5E1" font-size="12" class="mono">{html.escape(SPECIALTIES)}</text>
    </g>

    <g class="info-row" style="animation-delay:0.55s">
      <text x="0" y="182" fill="#00F2FE" font-size="12.5" font-weight="700" class="mono">STACK</text>
      <text x="105" y="182" fill="#CBD5E1" font-size="12" class="mono">{html.escape(STACK_LINE)}</text>
    </g>

    <!-- Badges -->
    <g class="info-row" style="animation-delay:0.65s" transform="translate(0, 212)">
      <rect x="0" y="0" width="96" height="28" rx="6" fill="#0F172A" stroke="#00F2FE" stroke-opacity="0.45"/>
      <text x="48" y="18" text-anchor="middle" fill="#00F2FE" font-size="11.5" font-weight="600" class="mono">Next.js</text>

      <rect x="106" y="0" width="114" height="28" rx="6" fill="#0F172A" stroke="#39D353" stroke-opacity="0.45"/>
      <text x="163" y="18" text-anchor="middle" fill="#39D353" font-size="11.5" font-weight="600" class="mono">TypeScript</text>

      <rect x="230" y="0" width="132" height="28" rx="6" fill="#0F172A" stroke="#38BDF8" stroke-opacity="0.45"/>
      <text x="296" y="18" text-anchor="middle" fill="#38BDF8" font-size="11.5" font-weight="600" class="mono">Prisma &amp; MySQL</text>

      <rect x="372" y="0" width="118" height="28" rx="6" fill="#0F172A" stroke="#64748B" stroke-opacity="0.45"/>
      <text x="431" y="18" text-anchor="middle" fill="#E2E8F0" font-size="11.5" font-weight="600" class="mono">Cybersecurity</text>
    </g>

    <!-- Palette Swatches -->
    <g class="info-row" style="animation-delay:0.75s" transform="translate(0, 266)">
      <rect x="0" y="0" width="22" height="10" rx="2" fill="#070B12" stroke="#334155"/>
      <rect x="28" y="0" width="22" height="10" rx="2" fill="#00F2FE"/>
      <rect x="56" y="0" width="22" height="10" rx="2" fill="#39D353"/>
      <rect x="84" y="0" width="22" height="10" rx="2" fill="#38BDF8"/>
      <rect x="112" y="0" width="22" height="10" rx="2" fill="#E2E8F0"/>
      <text x="490" y="9" text-anchor="end" fill="#475569" font-size="11" class="mono">habib-dev.ir</text>
    </g>
  </g>
</svg>
"""


def generate_stats_svg(stats: dict) -> str:
    """Build the 900x210 live telemetry and capabilities SVG."""
    bar_colors = ["#00F2FE", "#39D353", "#38BDF8", "#A855F7"]
    bars_svg: list[str] = []
    for idx, (lang, pct) in enumerate(stats["languages"]):
        y = 58 + idx * 34
        color = bar_colors[idx % len(bar_colors)]
        bar_w = max(14, round(320 * (pct / 100.0)))
        delay = round(0.1 + idx * 0.1, 2)
        bars_svg.append(
            f"""<g transform="translate(460, {y})">
      <text x="0" y="0" fill="#CBD5E1" font-size="12" class="mono">{html.escape(lang)}</text>
      <text x="405" y="0" text-anchor="end" fill="{color}" font-size="12" font-weight="700" class="mono">{pct}%</text>
      <rect x="0" y="8" width="405" height="7" rx="3.5" fill="#0F172A"/>
      <rect x="0" y="8" width="{bar_w}" height="7" rx="3.5" fill="{color}" class="bar-fill" style="animation-delay:{delay}s"/>
    </g>"""
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 210" width="900" height="210" role="img" aria-label="GitHub Telemetry for {USERNAME}">
  <defs>
    <style>
      .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
      .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
      .bar-fill {{
        transform-origin: left center;
        animation: growBar 0.7s ease-out both;
      }}
      @keyframes growBar {{
        from {{ transform: scaleX(0); }}
        to {{ transform: scaleX(1); }}
      }}
    </style>
  </defs>

  <rect x="1" y="1" width="898" height="208" rx="14" fill="#070B12" stroke="#1E293B" stroke-width="1.5"/>

  <!-- Left Telemetry Cards -->
  <text x="28" y="34" fill="#00F2FE" font-size="13" font-weight="700" class="mono">&gt; GITHUB TELEMETRY</text>
  <line x1="28" y1="44" x2="420" y2="44" stroke="#1E293B" stroke-width="1"/>

  <g transform="translate(28, 60)">
    <rect x="0" y="0" width="186" height="58" rx="8" fill="#0B1220" stroke="#1E293B"/>
    <text x="14" y="22" fill="#64748B" font-size="11" class="mono">PUBLIC REPOS</text>
    <text x="14" y="45" fill="#E2E8F0" font-size="22" font-weight="700" class="mono">{stats["public_repos"]}</text>

    <rect x="202" y="0" width="186" height="58" rx="8" fill="#0B1220" stroke="#1E293B"/>
    <text x="216" y="22" fill="#64748B" font-size="11" class="mono">TOTAL STARS</text>
    <text x="216" y="45" fill="#39D353" font-size="22" font-weight="700" class="mono">{stats["total_stars"]}</text>

    <rect x="0" y="70" width="186" height="58" rx="8" fill="#0B1220" stroke="#1E293B"/>
    <text x="14" y="92" fill="#64748B" font-size="11" class="mono">FOLLOWERS</text>
    <text x="14" y="115" fill="#00F2FE" font-size="22" font-weight="700" class="mono">{stats["followers"]}</text>

    <rect x="202" y="70" width="186" height="58" rx="8" fill="#0B1220" stroke="#1E293B"/>
    <text x="216" y="92" fill="#64748B" font-size="11" class="mono">LAST SYNC</text>
    <text x="216" y="115" fill="#94A3B8" font-size="15" font-weight="600" class="mono">{stats["updated_at"]}</text>
  </g>

  <!-- Right Language & Stack Mix -->
  <text x="460" y="34" fill="#39D353" font-size="13" font-weight="700" class="mono">&gt; CORE CAPABILITIES &amp; LANGUAGES</text>
  <line x1="460" y1="44" x2="865" y2="44" stroke="#1E293B" stroke-width="1"/>
  {"".join(bars_svg)}
</svg>
"""


def main() -> None:
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    if not PORTRAIT_PATH.exists():
        raise FileNotFoundError(f"Portrait not found at {PORTRAIT_PATH}")

    ascii_grid = image_to_ascii_lines(PORTRAIT_PATH)
    stats = get_github_stats()

    (SVG_DIR / "hero-habib.svg").write_text(generate_hero_svg(ascii_grid), encoding="utf-8")
    (SVG_DIR / "stats-card.svg").write_text(generate_stats_svg(stats), encoding="utf-8")
    print("Generated hero-habib.svg and stats-card.svg successfully.")


if __name__ == "__main__":
    main()
