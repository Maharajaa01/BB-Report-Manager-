"""Draw the BB Reports app icon into frontend/public/icons/.

Run with the bench Python (it has Pillow):  ../../../env/bin/python scripts/make-icons.py
The PNGs are committed; re-run only to change the design.

- icon-{192,512}.png   rounded square, "purpose: any"
- maskable-512.png     full-bleed, artwork inside the 80% safe zone, "purpose: maskable"
- apple-touch-icon.png 180px full-bleed (iOS rounds the corners itself)
- favicon-32.png
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "public" / "icons"
S = 1024  # master size; everything is drawn here and downscaled

INDIGO = (46, 49, 146)  # --accent
WHITE = (255, 255, 255)
BARS = [(0, 174, 239), (236, 0, 140), (159, 211, 58), (237, 28, 36)]  # chart palette
BAR_HEIGHTS = [0.45, 0.70, 0.55, 1.0]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def artwork(scale: float) -> Image.Image:
	"""White card with "BB" and a bar chart, centred, occupying `scale` of the canvas."""
	img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
	d = ImageDraw.Draw(img)
	box = S * scale
	x0 = (S - box) / 2
	y0 = (S - box) / 2

	# "BB" wordmark
	font = ImageFont.truetype(FONT, int(box * 0.36))
	l, t, r, b = d.textbbox((0, 0), "BB", font=font)
	d.text((S / 2 - (r - l) / 2 - l, y0 - t), "BB", font=font, fill=WHITE)

	# bar chart on a baseline
	chart_top = y0 + box * 0.44
	base = y0 + box
	n = len(BARS)
	gap = box * 0.06
	bw = (box - gap * (n - 1)) / n
	for i, (colour, h) in enumerate(zip(BARS, BAR_HEIGHTS)):
		bx = x0 + i * (bw + gap)
		top = base - (base - chart_top) * h
		d.rounded_rectangle([bx, top, bx + bw, base], radius=bw * 0.18, fill=colour)
	return img


def background(rounded: bool) -> Image.Image:
	img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
	d = ImageDraw.Draw(img)
	if rounded:
		d.rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.22), fill=INDIGO)
	else:
		d.rectangle([0, 0, S, S], fill=INDIGO)
	return img


def compose(rounded: bool, scale: float) -> Image.Image:
	return Image.alpha_composite(background(rounded), artwork(scale))


def save(img: Image.Image, size: int, name: str) -> None:
	img.resize((size, size), Image.LANCZOS).save(OUT / name, optimize=True)
	print(f"wrote icons/{name}")


def main() -> None:
	OUT.mkdir(parents=True, exist_ok=True)
	any_icon = compose(rounded=True, scale=0.62)
	full_bleed = compose(rounded=False, scale=0.62)
	maskable = compose(rounded=False, scale=0.52)  # inside the 80% safe circle

	save(any_icon, 512, "icon-512.png")
	save(any_icon, 192, "icon-192.png")
	save(maskable, 512, "maskable-512.png")
	save(full_bleed, 180, "apple-touch-icon.png")
	save(any_icon, 32, "favicon-32.png")


if __name__ == "__main__":
	main()
