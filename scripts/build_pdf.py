#!/usr/bin/env python3
"""Render docs/设计文档.md to a print-ready HTML, then (optionally) to PDF.

No third-party dependency: it understands exactly the subset of Markdown used
by the design document (ATX headings, fenced code, pipe tables, lists,
blockquotes, rules, inline code/bold/links).

Usage:
    python3 scripts/build_pdf.py docs/设计文档.md docs/设计文档.html
    # then print to PDF with Edge/Chrome headless (see README)
"""
import html
import re
import sys


def inline(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    return text


def convert(md: str) -> str:
    lines = md.split("\n")
    out = []
    i = 0
    in_ul = False
    in_ol = False

    def close_lists():
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    while i < len(lines):
        line = lines[i]

        # fenced code
        if line.startswith("```"):
            close_lists()
            i += 1
            buf = []
            while i < len(lines) and not lines[i].startswith("```"):
                buf.append(html.escape(lines[i]))
                i += 1
            i += 1
            out.append("<pre><code>" + "\n".join(buf) + "</code></pre>")
            continue

        # table
        if line.startswith("|") and i + 1 < len(lines) and re.match(
                r"^\|[\s:|-]+\|$", lines[i + 1].strip()):
            close_lists()
            header = [c.strip() for c in line.strip().strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in
                             lines[i].strip().strip("|").split("|")])
                i += 1
            out.append("<table><thead><tr>" +
                       "".join(f"<th>{inline(c)}</th>" for c in header) +
                       "</tr></thead><tbody>")
            for r in rows:
                out.append("<tr>" +
                           "".join(f"<td>{inline(c)}</td>" for c in r) +
                           "</tr>")
            out.append("</tbody></table>")
            continue

        # headings
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            close_lists()
            level = len(m.group(1))
            out.append(f"<h{level}>{inline(m.group(2))}</h{level}>")
            i += 1
            continue

        # horizontal rule
        if line.strip() == "---":
            close_lists()
            out.append("<hr/>")
            i += 1
            continue

        # blockquote
        if line.startswith(">"):
            close_lists()
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i].lstrip("> ").rstrip())
                i += 1
            out.append("<blockquote>" + inline(" ".join(buf)) + "</blockquote>")
            continue

        # lists
        if re.match(r"^-\s+", line):
            if not in_ul:
                close_lists()
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{inline(re.sub(r"^-\s+", "", line))}</li>")
            i += 1
            continue
        if re.match(r"^\d+\.\s+", line):
            if not in_ol:
                close_lists()
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{inline(re.sub(r"^\d+\.\s+", "", line))}</li>")
            i += 1
            continue

        # A plain line right after a list item is a "lazy" continuation of
        # that item (wrapped Markdown), not a new paragraph.
        if (in_ul or in_ol) and out and out[-1].endswith("</li>"):
            if not line.strip():
                i += 1
                continue
            out[-1] = out[-1][:-5] + " " + inline(line.strip()) + "</li>"
            i += 1
            continue

        close_lists()

        if not line.strip():
            i += 1
            continue

        # paragraph: join until blank line or block element
        buf = [line.strip()]
        i += 1
        while (i < len(lines) and lines[i].strip()
               and not re.match(r"^(#{1,4}\s|```|\||>|-\s|\d+\.\s|---$)",
                                lines[i])):
            buf.append(lines[i].strip())
            i += 1
        out.append("<p>" + inline("".join(buf)) + "</p>")

    close_lists()
    body = "\n".join(out)
    # Markdown "loose" lists produce adjacent <ol>/<ul>; merge them so that
    # numbering stays continuous and bullets share one block.
    body = re.sub(r"</ol>\s*<ol>", "", body)
    body = re.sub(r"</ul>\s*<ul>", "", body)
    return body


CSS = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: "Microsoft YaHei", "Source Han Sans SC", "PingFang SC",
       "Noto Sans CJK SC", sans-serif; font-size: 10.5pt; line-height: 1.75;
       color: #1a1a1a; }
h1 { font-size: 20pt; margin: 0 0 6pt; letter-spacing: .5pt; }
h2 { font-size: 14pt; margin: 18pt 0 8pt; padding-bottom: 3pt;
     border-bottom: 1.5px solid #d0d0d0; page-break-after: avoid; }
h3 { font-size: 11.5pt; margin: 12pt 0 6pt; color: #222; page-break-after: avoid; }
p { margin: 5pt 0; text-align: justify; }
blockquote { margin: 8pt 0; padding: 6pt 10pt; background: #f6f7f9;
             border-left: 3px solid #9aa4b2; color: #333; font-size: 10pt; }
code { font-family: "Cascadia Mono", Consolas, "Courier New", monospace;
       font-size: 9pt; background: #f2f3f5; padding: 0 2px; border-radius: 2px; }
pre { background: #f7f8fa; border: 1px solid #e3e6ea; border-radius: 4px;
      padding: 8pt 10pt; overflow-x: auto; page-break-inside: avoid; }
pre code { background: none; padding: 0; font-size: 8.5pt; line-height: 1.5; }
table { border-collapse: collapse; width: 100%; margin: 8pt 0;
        font-size: 9.5pt; page-break-inside: avoid; }
th, td { border: 1px solid #cfd4da; padding: 4pt 6pt; text-align: left;
         vertical-align: top; }
th { background: #eef1f4; font-weight: 600; }
ul, ol { margin: 5pt 0 5pt 18pt; padding: 0; }
li { margin: 2pt 0; }
hr { border: none; border-top: 1px solid #ddd; margin: 14pt 0; }
a { color: #0b62c4; text-decoration: none; }
"""


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else src.rsplit(".", 1)[0] + ".html"
    md = open(src, encoding="utf-8").read()
    body = convert(md)
    doc = ("<!DOCTYPE html>\n<html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
           f"<title>{html.escape(src)}</title><style>{CSS}</style></head>"
           f"<body>{body}</body></html>")
    open(dst, "w", encoding="utf-8", newline="\n").write(doc)
    print(f"wrote {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
