"""Génère l'icône de l'application (assets/icon.png et assets/icon.ico).

    python packaging/make_icons.py
"""
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = 1024


def draw(size=S):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = size * 0.06
    d.rounded_rectangle((m, m, size - m, size - m), radius=size * 0.22, fill="#15171c")
    u = size / 24
    w = size * 0.062
    for x, h in ((6.5, 2.2), (9.25, 5.0), (12, 7.6), (14.75, 4.0), (17.5, 1.4)):
        cx = x * u
        d.rounded_rectangle((cx - w / 2, (12 - h) * u, cx + w / 2, (12 + h) * u),
                            radius=w / 2, fill="#ffffff")
    return img


if __name__ == "__main__":
    big = draw()
    big.resize((512, 512), Image.LANCZOS).save(os.path.join(ROOT, "assets", "icon.png"))
    big.save(os.path.join(ROOT, "assets", "icon.ico"),
             sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("assets/icon.png, assets/icon.ico")
