#!/usr/bin/env python3
"""Contact sheet: sheet.py out.png cols thumb_w file..."""
import sys
from PIL import Image, ImageDraw
out, cols, tw = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
ims = []
for f in sys.argv[4:]:
    im = Image.open(f).convert("RGB"); h = int(im.height * tw / im.width)
    ims.append((f.rsplit("/", 1)[-1].rsplit(".", 1)[0], im.resize((tw, h))))
th = max(i.height for _, i in ims) + 14
rows = (len(ims) + cols - 1) // cols
S = Image.new("RGB", (cols * tw, rows * th), "white"); d = ImageDraw.Draw(S)
for n, (name, im) in enumerate(ims):
    x, y = (n % cols) * tw, (n // cols) * th
    S.paste(im, (x, y + 12)); d.text((x + 2, y), name[-22:], fill="black")
S.save(out)
