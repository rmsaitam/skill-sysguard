from __future__ import annotations

from pathlib import Path

import pytest

import render_report as rr


def test_headings_paragraphs_lists_and_quotes():
    markdown = """\
# Title

A paragraph
continued on the next line.

- one
- two

1. first
2. second

> quoted text
"""
    output = rr.render_markdown(markdown)
    assert "<h1>Title</h1>" in output
    assert "<p>A paragraph continued on the next line.</p>" in output
    assert "<ul>" in output and "<li>one</li>" in output and "<li>two</li>" in output
    assert "<ol>" in output and "<li>first</li>" in output and "<li>second</li>" in output
    assert "<blockquote>quoted text</blockquote>" in output


def test_inline_formatting_and_escaping():
    output = rr.render_markdown("## H2\n\n**bold** and `code` and [site](https://example.com?a=1&b=2)\n")
    assert "<h2>H2</h2>" in output
    assert "<strong>bold</strong>" in output
    assert "<code>code</code>" in output
    assert '<a href="https://example.com?a=1&amp;b=2">site</a>' in output


def test_fenced_code_is_escaped():
    output = rr.render_markdown("```python\nprint('<x>')\n```\n")
    assert '<pre><code class="language-python">' in output
    assert "&lt;x&gt;" in output
    assert "<x>" not in output


def test_tables_and_checkboxes():
    markdown = """\
| A | B |
| --- | --- |
| 1 | 2 |

- [x] done
- [ ] todo
"""
    output = rr.render_markdown(markdown)
    assert "<table>" in output
    assert "<th>A</th>" in output
    assert "<td>1</td>" in output
    assert 'type="checkbox" disabled checked' in output
    assert 'type="checkbox" disabled>' in output


def test_table_without_body_and_list_transitions():
    output = rr.render_markdown("| A | B |\n| --- | --- |\n")
    assert "<tbody>" in output
    assert "</tbody></table>" in output

    output = rr.render_markdown("- item\n\nparagraph\n\n1. step\n")
    assert output.index("<ul>") < output.index("paragraph") < output.index("<ol>")


def test_build_page_escapes_title():
    page = rr.build_page("<Report>", "<p>body</p>")
    assert "<title>&lt;Report&gt;</title>" in page
    assert "<p>body</p>" in page
    assert "prefers-color-scheme" in page


def test_render_file_and_cli(tmp_path, capsys):
    source = tmp_path / "report.md"
    source.write_text("# Report\n\nHello **world**.\n", encoding="utf-8")
    output = tmp_path / "nested" / "report.html"
    result = rr.render_file(source, output)
    assert result == output
    assert output.is_file()
    assert "<h1>Report</h1>" in output.read_text(encoding="utf-8")
    assert "<strong>world</strong>" in output.read_text(encoding="utf-8")

    assert rr.main([str(source)]) == 0
    assert (tmp_path / "report.html").is_file()
    assert str(tmp_path / "report.html") in capsys.readouterr().out

    custom = tmp_path / "custom.html"
    assert rr.main([str(source), str(custom), "--title", "Custom"]) == 0
    assert "<title>Custom</title>" in custom.read_text(encoding="utf-8")


def test_render_file_errors(tmp_path):
    with pytest.raises(SystemExit, match="cannot read"):
        rr.render_file(tmp_path / "missing.md", tmp_path / "out.html")

    source = tmp_path / "report.md"
    source.write_text("# Report\n", encoding="utf-8")
    target = tmp_path / "directory"
    target.mkdir()
    with pytest.raises(SystemExit, match="cannot write"):
        rr.render_file(source, target)


def test_empty_content():
    assert rr.render_markdown("") == ""
    page = rr.build_page("Empty", "")
    assert "<title>Empty</title>" in page
