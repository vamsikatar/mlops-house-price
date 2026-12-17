"""Turn the handbook chapters into docs/House-Price-Handbook.pdf.

Run from the project root (needs Google Chrome):
    uv run --with markdown --with pygments --with pypdf python docs/handbook/build.py

Code listings are copied from the real files each time, so they always match the project.
"""

import html
import os
import re
import subprocess
import tempfile
from pathlib import Path

import markdown
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_for_filename
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, TextStringObject

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
OUTPUT = ROOT / "docs" / "House-Price-Handbook.pdf"
CHROME = os.getenv("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
CODE = re.compile(r"^@@code (\S+)(?: (\d+)-(\d+))?$", re.M)


def listing(match: re.Match) -> str:
    path, first, last = match.groups()
    lines = (ROOT / path).read_text().splitlines()
    start = int(first or 1)
    text = "\n".join(lines[start - 1 : int(last or len(lines))])
    lexer = get_lexer_for_filename("x.js" if path.endswith(".html") else path, stripnl=False)
    body = highlight(text, lexer, HtmlFormatter(nowrap=True)).rstrip("\n").split("\n")
    rows = "".join(
        f'<div class="row"><span class="no">{n}</span><code>{line or " "}</code></div>'
        for n, line in enumerate(body, start)
    )
    return f'\n<div class="listing"><div class="file-name">{html.escape(path)}</div>{rows}</div>\n'


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def page_html(pages: dict[str, int]) -> str:
    text = "\n\n".join(p.read_text() for p in sorted(HERE.glob("[0-9]-*.md")))
    listings: list[str] = []

    def park(match: re.Match) -> str:
        listings.append(listing(match))
        return f"\n\nLISTING{len(listings) - 1}END\n\n"

    body = markdown.markdown(
        CODE.sub(park, text),
        extensions=["tables", "fenced_code", "admonition", "codehilite", "sane_lists"],
        extension_configs={"codehilite": {"guess_lang": False}},
    )
    for i, code in enumerate(listings):
        body = body.replace(f"<p>LISTING{i}END</p>", code)
    titles = [re.sub("<.*?>", "", t) for t in re.findall(r"<h1>(.*?)</h1>", body)]
    body = re.sub(
        r"<h1>(.*?)</h1>",
        lambda m: f'<h1 id="{slug(re.sub("<.*?>", "", m[1]))}">{m[1]}</h1>',
        body,
    )
    toc = "".join(
        f'<a href="#{slug(t)}"><span>{t}</span><span>{pages.get(t, "")}</span></a>'
        for t in titles[1:]
    )
    body = body.replace("<p>@@toc</p>", f'<h2>Contents</h2><nav class="toc">{toc}</nav>')
    css = (HERE / "style.css").read_text() + HtmlFormatter(style="default").get_style_defs("")
    cover = (
        '<section class="cover"><p>The Maple &amp; Stone story</p>'
        "<div>How a house price predictor really works</div>"
        "<p>Every file, every tool and every decision, explained for a newcomer</p></section>"
    )
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f"<title>House Price Handbook</title><style>{css}</style></head>"
        f"<body>{cover}{body}</body></html>"
    )


def render(pages: dict[str, int]) -> None:
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "book.html"
        source.write_text(page_html(pages))
        subprocess.run(
            [CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
             "--generate-pdf-document-outline", f"--user-data-dir={folder}/profile",
             f"--print-to-pdf={OUTPUT}", source.as_uri()],
            check=True, capture_output=True, timeout=120,
        )  # fmt: skip


def chapter_pages() -> dict[str, int]:
    """Read back which page each chapter landed on, for the contents page."""
    reader = PdfReader(OUTPUT)
    return {
        single(item.title): reader.get_destination_page_number(item) + 1
        for item in reader.outline
        if not isinstance(item, list)
    }


def single(title: str) -> str:
    """Chrome writes some bookmark titles twice in a row; keep one copy."""
    half = len(title) // 2
    return title[:half] if title[:half] == title[half:] else title


def tidy_bookmarks() -> None:
    writer = PdfWriter(clone_from=OUTPUT)

    def walk(node) -> None:
        while node is not None:
            node = node.get_object()
            if "/Title" in node:
                node[NameObject("/Title")] = TextStringObject(single(str(node["/Title"])))
            if "/First" in node:
                walk(node["/First"])
            node = node.get("/Next")

    walk(writer.root_object["/Outlines"])
    writer.write(OUTPUT)


if __name__ == "__main__":
    render({})
    render(chapter_pages())  # second pass: now the contents page knows the page numbers
    tidy_bookmarks()
    print(f"Wrote {OUTPUT.relative_to(ROOT)}, {len(PdfReader(OUTPUT).pages)} pages")
