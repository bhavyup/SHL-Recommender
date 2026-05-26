from pathlib import Path
from textwrap import wrap
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

SRC = Path("APPROACH.md")
OUT = Path("assignment") / "approach.pdf"

text = SRC.read_text(encoding="utf-8")

lines = []
for raw in text.splitlines():
    line = raw.rstrip()
    if line.startswith("#"):
        heading = line.lstrip("#").strip()
        if heading:
            lines.append(heading.upper())
            lines.append("")
        continue
    lines.append(line)

wrapped = []
for line in lines:
    if not line.strip():
        wrapped.append("")
        continue
    safe = line.encode("ascii", "ignore").decode("ascii")
    wrapped.extend(wrap(safe, width=95))

OUT.parent.mkdir(parents=True, exist_ok=True)

c = canvas.Canvas(str(OUT), pagesize=letter)
width, height = letter
margin = 54
line_height = 12
x = margin
y = height - margin

for line in wrapped:
    if y < margin:
        c.showPage()
        y = height - margin
    c.drawString(x, y, line)
    y -= line_height

c.save()
print(f"Wrote {OUT}")
