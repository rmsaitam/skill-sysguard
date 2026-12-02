#!/usr/bin/env python3
"""Render a SysGuard Markdown report to a self-contained HTML file."""
from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path
from typing import Iterable

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
ORDERED_RE = re.compile(r"^\d+\.\s+(.*)$")
CHECKBOX_RE = re.compile(r"^[-*]\s+\[([ xX])\]\s+(.*)$")
BULLET_RE = re.compile(r"^[-*]\s+(.*)$")
TABLE_SEPARATOR_RE = re.compile(r"^\|?[\s:-]+\|[\s:|-]*$")
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
INLINE_CODE_RE = re.compile(r"`([^`]+)`")
BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
SCHEME_RE = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]*):")
ALLOWED_LINK_SCHEMES = {"http", "https", "mailto"}

CSS = """
:root { color-scheme: light dark; --bg: #f8fafc; --fg: #0f172a; --muted: #475569; --accent: #059669; --panel: #ffffff; --border: #cbd5e1; }
@media (prefers-color-scheme: dark) { :root { --bg: #0f172a; --fg: #e2e8f0; --muted: #94a3b8; --accent: #34d399; --panel: #111827; --border: #334155; } }
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--fg); font: 16px/1.6 system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }
main { max-width: 980px; margin: 0 auto; padding: 2rem 1.25rem 4rem; }
h1, h2, h3, h4 { line-height: 1.25; margin-top: 2rem; }
h1 { border-bottom: 3px solid var(--accent); padding-bottom: .5rem; }
h2 { color: var(--accent); }
code { background: var(--panel); border: 1px solid var(--border); border-radius: 4px; padding: .1rem .3rem; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
pre { background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 1rem; overflow-x: auto; }
pre code { border: 0; padding: 0; background: transparent; }
table { width: 100%; border-collapse: collapse; margin: 1rem 0; background: var(--panel); }
th, td { border: 1px solid var(--border); padding: .5rem .65rem; text-align: left; vertical-align: top; }
th { background: color-mix(in srgb, var(--accent) 14%, var(--panel)); }
blockquote { border-left: 4px solid var(--accent); margin: 1rem 0; padding: .25rem 1rem; color: var(--muted); }
ul, ol { padding-left: 1.5rem; }
li { margin: .25rem 0; }
a { color: var(--accent); }
.unsafe-link { color: var(--muted); text-decoration: line-through; }
.meta { color: var(--muted); font-size: .9rem; }
"""


def safe_href(raw: str) -> str | None:
    value = raw
    for _ in range(5):
        decoded = html.unescape(value)
        if decoded == value:
            break
        value = decoded
    value = value.strip()
    if not value:
        return None
    if any(ord(char) < 0x20 or ord(char) == 0x7F for char in value):
        return None
    if "\\" in value or value.startswith("//"):
        return None
    if value.startswith("#"):
        return value
    scheme = SCHEME_RE.match(value)
    if scheme and scheme.group(1).lower() not in ALLOWED_LINK_SCHEMES:
        return None
    return value


def inline(text: str) -> str:
    escaped = html.escape(text, quote=False)
    escaped = INLINE_CODE_RE.sub(lambda match: f"<code>{match.group(1)}</code>", escaped)
    escaped = BOLD_RE.sub(lambda match: f"<strong>{match.group(1)}</strong>", escaped)

    def render_link(match: re.Match[str]) -> str:
        label = match.group(1)
        href = safe_href(match.group(2))
        if href is None:
            return f'<span class="unsafe-link">{label}</span>'
        return f'<a href="{html.escape(href, quote=True)}">{label}</a>'

    return LINK_RE.sub(render_link, escaped)


def render_table(lines: list[str]) -> str:
    rows = []
    for line in lines:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        rows.append(cells)
    if not rows:
        return ""
    header = rows[0]
    body = rows[2:] if len(rows) > 1 else []
    output = ["<table>", "<thead><tr>"]
    output.extend(f"<th>{inline(cell)}</th>" for cell in header)
    output.append("</tr></thead>")
    output.append("<tbody>")
    for row in body:
        output.append("<tr>")
        output.extend(f"<td>{inline(cell)}</td>" for cell in row)
        output.append("</tr>")
    output.append("</tbody></table>")
    return "\n".join(output)


def render_markdown(text: str) -> str:
    lines = text.splitlines()
    output: list[str] = []
    paragraph: list[str] = []
    list_type: str | None = None
    list_items: list[str] = []

    def flush_paragraph() -> None:
        nonlocal paragraph
        if paragraph:
            output.append(f"<p>{inline(' '.join(paragraph))}</p>")
            paragraph = []

    def flush_list() -> None:
        nonlocal list_type, list_items
        if list_type and list_items:
            tag = "ol" if list_type == "ol" else "ul"
            output.append(f"<{tag}>")
            output.extend(list_items)
            output.append(f"</{tag}>")
        list_type = None
        list_items = []

    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if stripped.startswith("```"):
            flush_paragraph()
            flush_list()
            language = stripped[3:].strip()
            code_lines: list[str] = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code_lines.append(lines[index])
                index += 1
            class_attr = f' class="language-{html.escape(language, quote=True)}"' if language else ""
            output.append(f"<pre><code{class_attr}>{html.escape(chr(10).join(code_lines))}</code></pre>")
            index += 1
            continue
        if not stripped:
            flush_paragraph()
            flush_list()
            index += 1
            continue
        heading = HEADING_RE.match(stripped)
        if heading:
            flush_paragraph()
            flush_list()
            level = len(heading.group(1))
            output.append(f"<h{level}>{inline(heading.group(2))}</h{level}>")
            index += 1
            continue
        if stripped.startswith("|") and index + 1 < len(lines) and TABLE_SEPARATOR_RE.match(lines[index + 1].strip()):
            flush_paragraph()
            flush_list()
            table_lines = [stripped, lines[index + 1].strip()]
            index += 2
            while index < len(lines) and lines[index].strip().startswith("|"):
                table_lines.append(lines[index].strip())
                index += 1
            output.append(render_table(table_lines))
            continue
        checkbox = CHECKBOX_RE.match(stripped)
        if checkbox:
            flush_paragraph()
            if list_type != "ul":
                flush_list()
                list_type = "ul"
            checked = " checked" if checkbox.group(1).lower() == "x" else ""
            list_items.append(
                f'<li><input type="checkbox" disabled{checked}> {inline(checkbox.group(2))}</li>'
            )
            index += 1
            continue
        bullet = BULLET_RE.match(stripped)
        if bullet:
            flush_paragraph()
            if list_type != "ul":
                flush_list()
                list_type = "ul"
            list_items.append(f"<li>{inline(bullet.group(1))}</li>")
            index += 1
            continue
        ordered = ORDERED_RE.match(stripped)
        if ordered:
            flush_paragraph()
            if list_type != "ol":
                flush_list()
                list_type = "ol"
            list_items.append(f"<li>{inline(ordered.group(1))}</li>")
            index += 1
            continue
        if stripped.startswith(">"):
            flush_paragraph()
            flush_list()
            output.append(f"<blockquote>{inline(stripped.lstrip('> '))}</blockquote>")
            index += 1
            continue
        if list_type:
            flush_list()
        paragraph.append(stripped)
        index += 1

    flush_paragraph()
    flush_list()
    return "\n".join(output)


def build_page(title: str, body: str) -> str:
    safe_title = html.escape(title, quote=True)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{safe_title}</title>\n<style>{CSS}</style>\n</head>\n<body>\n"
        f'<main>\n<div class="meta">Generated by SysGuard</div>\n{body}\n</main>\n'
        "</body>\n</html>\n"
    )


def render_file(source: Path, output: Path, title: str | None = None) -> Path:
    try:
        text = source.read_text(encoding="utf-8")
    except OSError as error:
        raise SystemExit(f"render-report: cannot read {source}: {error}")
    page_title = title or source.stem.replace("-", " ").title()
    html_page = build_page(page_title, render_markdown(text))
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(html_page, encoding="utf-8")
    except OSError as error:
        raise SystemExit(f"render-report: cannot write {output}: {error}")
    return output


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="Markdown report path")
    parser.add_argument("output", nargs="?", default=None, help="HTML output path")
    parser.add_argument("--title", default=None, help="HTML document title")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    source = Path(args.source)
    output = Path(args.output) if args.output else source.with_suffix(".html")
    result = render_file(source, output, args.title)
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
