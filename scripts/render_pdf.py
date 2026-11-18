"""Render a generated BRD (or its companion files) from Markdown to a structured A4 PDF.

Usage: python render_pdf.py <file.md> [more.md ...] [--out-dir DIR]

Layout: title and a generated index on the first page; section headings on a grey band;
stage headings underlined; bold labels and status names on a soft grey highlight; compact
grey-bordered tables; stage acceptance criteria shown as a numbered "Given / when / then" list.

Needs markdown-it-py. Prints with Playwright (Edge, then Chromium) when installed, otherwise
with the Edge / Chrome command line. Writes <name>.pdf next to each input (or into --out-dir).
"""
import argparse
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from markdown_it import MarkdownIt

CSS = """
@page { size: A4; margin: 18mm 17mm 18mm 17mm; }
* { box-sizing: border-box; }
body { font-family: "DejaVu Sans", Verdana, "Segoe UI", Arial, sans-serif; font-size: 9.6pt;
       line-height: 1.45; color: #000; margin: 0; }
h1 { font-size: 20pt; line-height: 1.25; margin: 4mm 0 6mm; }
h2 { font-size: 13.5pt; background: #e6e6e6; padding: 6px 8px; margin: 9mm 0 4mm;
     page-break-after: avoid; }
hr.section { border: 0; border-top: 1px solid #bbb; margin: 6mm 0 0; }
h3 { font-size: 11.5pt; border-bottom: 1px solid #bbb; padding-bottom: 3px; margin: 7mm 0 3mm;
     page-break-after: avoid; }
h4 { font-size: 10pt; margin: 5mm 0 2mm; page-break-after: avoid; }
p { margin: 2mm 0; }
strong { font-weight: bold; }
p strong, li strong { background: #ececec; padding: 0 3px; border-radius: 2px; }
em { font-style: italic; }
ul, ol { margin: 1.5mm 0 2.5mm; padding-left: 8mm; }
li { margin: 0.6mm 0; }
ul ul, ol ul { list-style-type: circle; }
table { border-collapse: collapse; width: 100%; margin: 2mm 0 4mm; font-size: 8.4pt;
        page-break-inside: auto; }
tr { page-break-inside: avoid; }
th { background: #d9d9d9; text-align: left; font-weight: bold; }
th, td { border: 1px solid #999; padding: 4px 6px; vertical-align: top; }
td.num, th.num { width: 7mm; text-align: center; }
code { font-family: inherit; background: #ececec; padding: 0 3px; }
pre { background: #f4f4f4; padding: 6px; font-size: 8pt; white-space: pre-wrap; }
.ac li { margin: 1mm 0; }
.ac .covers { color: #666; font-size: 8pt; }
.ac strong { background: #ececec; padding: 0 3px; border-radius: 2px; }
.index { page-break-after: always; }
.index h2 { margin-top: 2mm; }
.index ul { list-style: none; padding: 0; margin: 0; }
.index li { border-bottom: 1px solid #e6e6e6; padding: 1.6mm 0; margin: 0; font-size: 8.8pt; }
.index li.top { font-weight: bold; padding-top: 2.6mm; }
.index li.sub { padding-left: 6mm; }
.index a { color: #000; text-decoration: none; }
"""

PROPER = set()  # words the document capitalises mid-sentence (roles, products, statuses)


def find_proper(md_text):
    plain = re.sub(r"[*_`|#>]", " ", md_text)
    return {w for w in re.findall(r"(?<=[a-z,;:]\s)([A-Z][a-zA-Z]+)", plain)}


def slug(text, seen):
    base = re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>", "", text).lower()).strip("-") or "s"
    s, n = base, 2
    while s in seen:
        s, n = f"{base}-{n}", n + 1
    seen.add(s)
    return s


def clause(cell):
    """Lower-case a cell's first word when it is an ordinary word, and drop its full stop."""
    text = cell.strip().rstrip(".")
    first = re.match(r"([A-Za-z]+)", re.sub(r"<[^>]+>", "", text))
    word = first.group(1) if first else ""
    if word and not (len(word) > 1 and word.isupper()) and word not in PROPER:
        i = text.find(first.group(1))
        text = text[:i] + text[i].lower() + text[i + 1:]
    return text


def criteria_to_list(table_html):
    """A table with columns # | Given | When | Then | Covers -> numbered Given/when/then list."""
    head = re.search(r"<thead>(.*?)</thead>", table_html, re.S)
    if not head:
        return None
    cols = [re.sub(r"<[^>]+>", "", c).strip().lower() for c in re.findall(r"<th[^>]*>(.*?)</th>", head.group(1), re.S)]
    if not ({"given", "when", "then"} <= set(cols)) or "feature" in cols:
        return None
    gi, wi, ti = cols.index("given"), cols.index("when"), cols.index("then")
    ci = cols.index("covers") if "covers" in cols else None
    items = []
    for row in re.findall(r"<tr>(.*?)</tr>", table_html.split("</thead>", 1)[1], re.S):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if len(cells) < len(cols):
            continue
        text = (f"<strong>Given</strong> {clause(cells[gi])}, <strong>when</strong> {clause(cells[wi])}, "
                f"<strong>then</strong> {clause(cells[ti])}.")
        if ci is not None and cells[ci].strip():
            text += f' <span class="covers">({cells[ci].strip()})</span>'
        items.append(f"<li>{text}</li>")
    return f'<ol class="ac">{"".join(items)}</ol>' if items else None


def number_columns(table_html):
    """Narrow, centred first column when it is a '#' column."""
    if not re.search(r"<th[^>]*>\s*#\s*</th>", table_html):
        return table_html
    table_html = re.sub(r"<th([^>]*)>\s*#\s*</th>", r'<th class="num"\1>#</th>', table_html, count=1)
    return re.sub(r"<tr>\s*<td([^>]*)>", r'<tr><td class="num"\1>', table_html)


def build_html(md_text, title_fallback):
    # Hidden ledger markers (<!-- F-012 -->) would print as text with html=False.
    md_text = re.sub(r"[ \t]*<!--.*?-->", "", md_text, flags=re.S)
    PROPER.clear()
    PROPER.update(find_proper(md_text))
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    # Drop a hand-written Index section; a linked one is generated from the headings.
    md_text = re.sub(r"(?ms)^##\s+Index\s*\n.*?(?=^##\s|\Z)", "", md_text)
    body = md.render(md_text)

    body = re.sub(r"<table>.*?</table>",
                  lambda m: criteria_to_list(m.group(0)) or number_columns(m.group(0)), body, flags=re.S)

    seen, index, title = set(), [], None

    def head(m):
        nonlocal title
        level, inner = int(m.group(1)), m.group(2)
        if level == 1 and title is None:
            title = inner
            return f"<h1>{inner}</h1>"
        anchor = slug(inner, seen)
        if level in (2, 3):
            index.append((level, inner, anchor))
        sep = '<hr class="section">' if level == 2 else ""
        return f'{sep}<h{level} id="{anchor}">{inner}</h{level}>'

    body = re.sub(r"<h([1-4])>(.*?)</h\1>", head, body, flags=re.S)
    first_hr = body.find('<hr class="section">')
    if first_hr != -1:
        body = body[:first_hr] + body[first_hr + len('<hr class="section">'):]

    items = "".join(
        f'<li class="{"top" if lvl == 2 else "sub"}"><a href="#{a}">{t}</a></li>' for lvl, t, a in index)
    title = title or html.escape(title_fallback)
    if title in body[:400]:
        body = body.replace(f"<h1>{title}</h1>", "", 1)
    index_html = f'<div class="index"><h1>{title}</h1><h2>Index</h2><ul>{items}</ul></div>'
    plain_title = re.sub(r"<[^>]+>", "", title)
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>{plain_title}</title>'
            f"<style>{CSS}</style></head><body>{index_html}{body}</body></html>")


def find_browser():
    for name in ("msedge", "microsoft-edge", "microsoft-edge-stable", "chrome", "google-chrome",
                 "google-chrome-stable", "chromium", "chromium-browser"):
        if shutil.which(name):
            return shutil.which(name)
    for path in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                 r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                 r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                 r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                 os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
                 "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                 "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                 "/Applications/Chromium.app/Contents/MacOS/Chromium",
                 "/usr/bin/microsoft-edge", "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable",
                 "/usr/bin/chromium", "/usr/bin/chromium-browser", "/snap/bin/chromium"):
        if os.path.exists(path):
            return path
    return None


FOOTER = ('<div style="font-size:7pt;color:#888;width:100%;text-align:center;">'
          '<span class="pageNumber"></span> / <span class="totalPages"></span></div>')


def print_pdf(html_text, out_pdf):
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            for channel in ("msedge", "chrome", None):
                try:
                    browser = p.chromium.launch(channel=channel) if channel else p.chromium.launch()
                    break
                except Exception:  # noqa: BLE001 — try the next installed browser
                    browser = None
            if browser:
                page = browser.new_page()
                page.set_content(html_text, wait_until="load")
                page.pdf(path=str(out_pdf), format="A4", print_background=True, prefer_css_page_size=True,
                         display_header_footer=True, header_template="<span></span>", footer_template=FOOTER)
                browser.close()
                return "playwright"
    except ImportError:
        pass
    exe = find_browser()
    if not exe:
        raise RuntimeError("No Edge/Chrome found and Playwright is not installed.")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "brd.html"
        src.write_text(html_text, encoding="utf-8")
        subprocess.run([exe, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={out_pdf}", src.as_uri()],
                       check=True, capture_output=True, timeout=120)
    return "browser-cli"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out-dir")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    for f in args.files:
        src = Path(f)
        out_dir = Path(args.out_dir) if args.out_dir else src.parent
        out_dir.mkdir(parents=True, exist_ok=True)
        out = (out_dir / src.with_suffix(".pdf").name).resolve()
        html_text = build_html(src.read_text(encoding="utf-8"), src.stem.replace("_", " "))
        how = print_pdf(html_text, out)
        print(f"{out} ({out.stat().st_size // 1024} KB, {how})")


if __name__ == "__main__":
    main()
