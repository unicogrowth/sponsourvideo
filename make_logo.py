#!/usr/bin/env python3
"""Generate a Unico Growth logo PNG that matches the brand mark."""
import math
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W = H = 800
C_ORANGE = (230, 74, 25)
C_ORANGE2 = (255, 120, 60)
FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"

def draw_logo():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d   = ImageDraw.Draw(img)

    # ── Ribbon / double-wave icon (approximated from brand mark) ──────
    # The icon is two overlapping ribbon shapes in orange, like a stylized "S"
    cx, cy = W // 2, int(H * 0.38)
    iw, ih = 380, 300

    # Draw two thick arc ribbons that form the brand mark shape
    def draw_ribbon(ox, oy, angle_start, angle_end, color, width=72):
        bbox = [cx - iw//2 + ox, cy - ih//2 + oy,
                cx + iw//2 + ox, cy + ih//2 + oy]
        d.arc(bbox, start=angle_start, end=angle_end, fill=color, width=width)

    # Bottom ribbon (darker orange, slightly lower)
    draw_ribbon(18, 30, 210, 360+30, C_ORANGE, 80)
    # Top ribbon (lighter orange, slightly upper)
    draw_ribbon(-18, -30, 30, 210, C_ORANGE2, 80)

    # Central connecting stroke
    d.ellipse([cx-38, cy-38, cx+38, cy+38], fill=(0,0,0,0))

    # ── Subtle glow ───────────────────────────────────────────────────
    glow = img.filter(ImageFilter.GaussianBlur(16))
    img  = Image.alpha_composite(glow, img)

    # ── "UNICO" text ──────────────────────────────────────────────────
    try:
        f_unico  = ImageFont.truetype(FONT, 110)
        f_growth = ImageFont.truetype(FONT, 80)
    except Exception:
        f_unico = f_growth = ImageFont.load_default()

    d2 = ImageDraw.Draw(img)
    text_y = cy + ih // 2 + 30
    d2.text((W//2, text_y),      "UNICO",  font=f_unico,  fill=(*C_ORANGE, 255), anchor="mt")
    d2.text((W//2, text_y + 115), "GROWTH", font=f_growth, fill=(*C_ORANGE, 255), anchor="mt")

    return img

if __name__ == "__main__":
    logo = draw_logo()
    logo.save("assets/logo.png")
    print("Logo saved → assets/logo.png")
