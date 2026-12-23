import math, sys
from PIL import Image, ImageDraw, ImageFilter
S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle([40, 40, S-40, S-40], radius=200, fill=(4, 12, 20, 255))
glow = Image.new("RGBA", (S, S), (0, 0, 0, 0)); g = ImageDraw.Draw(glow)
c = S // 2; cyan = (25, 195, 255, 255)
def arc(dr, r, a0, a1, w, col=cyan):
    dr.arc([c-r, c-r, c+r, c+r], a0, a1, fill=col, width=w)
for a in range(0, 360, 60): arc(g, 380, a, a + 38, 26)
for a in range(0, 360, 15): arc(g, 300, a, a + 9, 30, (25, 195, 255, 200))
arc(g, 220, 200, 340, 18); arc(g, 220, 20, 160, 18)
g.ellipse([c-130, c-130, c+130, c+130], outline=cyan, width=14)
g.ellipse([c-70, c-70, c+70, c+70], fill=(150, 230, 255, 255))
img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(18)))
img.alpha_composite(glow)
img.save(sys.argv[1])
