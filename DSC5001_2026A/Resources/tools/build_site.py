"""Build the review hub, its downloadable HTML, and the PDF archive."""
from base64 import b64encode
from html import escape
from pathlib import Path
from urllib.parse import quote
import re


SITE = Path(__file__).resolve().parents[1]
REFERENCE = SITE / "assets" / "reference"
STANDALONE = "DSC5001 Statistical Machine Learning I.html"


def encoded(value):
    return b64encode(value).decode("ascii")


def build_home():
    template = (SITE / "tools" / "home.template.html").read_text(encoding="utf-8")
    styles = (SITE / "styles.css").read_text(encoding="utf-8")
    portable = (SITE / "tools" / "portable.js").read_text(encoding="utf-8")
    review = (SITE / "study" / "quick-review.html").read_text(encoding="utf-8")
    review = re.sub(r'<a href="[^"]+"[^>]*>← SDSC5001 review hub</a>', "", review)
    notes = encoded(review.encode())
    sheet = encoded((REFERENCE / "cheatsheet.pdf").read_bytes())
    cover = encoded((REFERENCE / "cheatsheet-1.webp").read_bytes())
    project = encoded((SITE / "assets" / "project" / "adjusted-rent.webp").read_bytes())
    offline = f'''
  <dialog class="notes-dialog" id="notes-dialog" aria-labelledby="notes-title">
    <header><span id="notes-title">Topics 1–9 review</span>
      <form method="dialog"><button class="button small-button">Close review</button></form>
    </header>
    <iframe id="offline-notes" title="Topics 1–9 review notes"></iframe>
  </dialog>
  <template id="review-data">{notes}</template>
  <template id="sheet-data">{sheet}</template>
  <script>{portable}</script>'''
    home = template.replace('<link rel="stylesheet" href="./styles.css">', "<style>\n" + styles + "</style>")
    home = home.replace('src="./assets/reference/cheatsheet-1.webp"', 'src="data:image/webp;base64,' + cover + '"')
    home = home.replace('src="./assets/project/adjusted-rent.webp"', 'src="data:image/webp;base64,' + project + '"')
    (SITE / "index.html").write_text(home.replace("<!-- PORTABLE_REVIEW -->", offline.strip()), encoding="utf-8")

    standalone = home.replace('<body>', '<body data-standalone>')
    standalone = standalone.replace('href="./', 'href="./Resources/')
    standalone = standalone.replace('href="../Lecture/', 'href="./Lecture/')
    (SITE.parent / STANDALONE).write_text(
        standalone.replace("<!-- PORTABLE_REVIEW -->", offline.strip()), encoding="utf-8"
    )


def build_archive():
    resources = []
    for document in sorted((REFERENCE / "archive").glob("*.pdf")):
        label = document.stem.removeprefix("SDSC5001_").replace("_", " ")
        resources.append(f'        <li><a href="./assets/reference/archive/{quote(document.name)}">{escape(label)}</a></li>')
    entries = "\n".join(resources)
    page = f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Reference archive · SDSC5001</title>
  <link rel="stylesheet" href="./styles.css">
</head>
<body>
  <header class="site-header"><div class="wrap header-inner">
    <a class="brand" href="./index.html"><span class="brand-mark" aria-hidden="true">∑</span> SDSC5001</a>
    <a class="back" href="./index.html#review">← Review hub</a>
  </div></header>
  <main class="wrap document-page">
    <h1>Reference archive</h1>
    <ul class="documents">
      <li><a href="./assets/reference/cheatsheet.pdf">Current A4 formula sheet (PDF)</a></li>
      <li><a href="./assets/reference/course-summary.pptx" download>Course summary and final exam (PPTX)</a></li>
      <li><a href="./assets/reference/sketch-practice.pdf">Sketch practice (PDF)</a></li>
    </ul>
    <h2>Earlier study sheets</h2>
    <ul class="documents">
{entries}
    </ul>
  </main>
</body>
</html>
'''
    (SITE / "archive.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    build_home()
    build_archive()
