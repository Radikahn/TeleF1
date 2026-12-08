"""Build report/report.pdf from report/report.md.

Images are written as `![caption](path)` on a line of their own, with paths relative to report/.
Each becomes a full-width figure with its caption underneath, numbered in order ("Figure 3.").
A figure whose file doesn't exist is left out with a warning, and the numbers close up, so the
report builds before every screenshot is taken.

Usage: uv run --group report python report/build.py   (or: make report)
"""

from __future__ import annotations

import re
from pathlib import Path

from markdown_pdf import MarkdownPdf, Section

REPORT = Path(__file__).resolve().parent
ROOT = REPORT.parent
SOURCE = REPORT / "report.md"
OUT = REPORT / "report.pdf"

PAGE = "Letter"
MARGIN = 54                     # points (0.75 in)
WIDTH = 612 - 2 * MARGIN        # usable width of a Letter page, in points

IMAGE = re.compile(r"^!\[(?P<caption>[^\]]*)\]\((?P<path>[^)]+)\)\s*$")

CSS = """
body { font-family: sans-serif; font-size: 9.5pt; line-height: 1.35; color: #111; }
h1 { font-size: 17pt; margin: 0 0 4pt 0; }
h2 { font-size: 12.5pt; margin: 12pt 0 4pt 0; color: #1d5fae; }
h3 { font-size: 10.5pt; margin: 9pt 0 3pt 0; }
p, li { margin: 0 0 5pt 0; }
table { border-collapse: collapse; margin: 3pt 0 7pt 0; font-size: 8.2pt; }
th { text-align: left; border-bottom: 0.8pt solid #6f7b88; }
th, td { border: 0.5pt solid #b9c2cc; padding: 2pt 4pt; }
pre { font-family: monospace; font-size: 7.6pt; background-color: #f4f4f2; padding: 4pt; margin: 3pt 0 7pt 0; }
code { font-family: monospace; font-size: 8.6pt; }
blockquote { margin: 4pt 0; padding-left: 6pt; color: #8a3b12; }
.figure { text-align: center; margin: 4pt 0 0 0; }
.caption { font-size: 8.2pt; color: #555; text-align: center; margin: 2pt 0 8pt 0; }
hr { border: 0; border-top: 0.5pt solid #ccc; }
"""


def figure(number: int, caption: str, path: str) -> str | None:
    """HTML for one figure, or None if its file is missing. Paths become relative to the repo root,
    which is the archive the PDF renderer reads images from."""
    file = (REPORT / path).resolve()
    if not file.exists():
        print(f"  skipped missing figure: {path}")
        return None
    src = file.relative_to(ROOT).as_posix()
    return (f'<div class="figure"><img src="{src}" width="{WIDTH}"/></div>\n'
            f'<p class="caption"><b>Figure {number}.</b> {caption}</p>\n')


def markdown() -> str:
    lines, number = [], 0
    for line in SOURCE.read_text().splitlines():
        m = IMAGE.match(line)
        if not m:
            lines.append(line)
            continue
        html = figure(number + 1, m["caption"], m["path"])
        if html:
            number += 1
            lines += ["", html, ""]
    return "\n".join(lines)


def main() -> None:
    pdf = MarkdownPdf(toc_level=2, optimize=True)
    pdf.meta["title"] = "TeleF1: Indexing a Formula 1 Race and Telemetry Database"
    pdf.meta["author"] = "Radman Shahbazkhan"
    pdf.add_section(Section(markdown(), toc=True, root=str(ROOT), paper_size=PAGE,
                            borders=(MARGIN, MARGIN, -MARGIN, -MARGIN)), user_css=CSS)
    pdf.save(OUT)
    print(f"wrote {OUT.relative_to(ROOT)} ({pdf.page_num} pages)")


if __name__ == "__main__":
    main()
