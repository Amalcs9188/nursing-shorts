"""One-time helper: downloads the Health Icons listed in icons.py (CC0) and saves them as large
white PNGs in nursing/icons/. Needs `pip install pymupdf` (only on the machine running this,
not on GitHub Actions - the PNGs are kept in the repo)."""
import os
import sys
import urllib.request

import pymupdf
from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))
from icons import ICON_DIR, SOURCES  # noqa: E402

BASE = "https://raw.githubusercontent.com/resolvetosavelives/healthicons/main/public/icons/svg/filled/"
SIZE = 512

os.makedirs(ICON_DIR, exist_ok=True)
for name, path in SOURCES.items():
    out = os.path.join(ICON_DIR, name + ".png")
    if os.path.exists(out):
        continue
    svg = urllib.request.urlopen(BASE + path + ".svg", timeout=30).read()
    doc = pymupdf.open(stream=svg, filetype="svg")
    page = doc[0]
    zoom = SIZE / max(page.rect.width, page.rect.height)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=True)
    img = Image.frombytes("RGBA", (pix.width, pix.height), pix.samples)
    white = Image.new("RGBA", img.size, (255, 255, 255, 0))
    white.putalpha(img.getchannel("A"))            # keep the shape, make it white
    white.crop(white.getbbox()).save(out)
    print("saved", name)
print("done:", len(SOURCES), "icons in", ICON_DIR)
