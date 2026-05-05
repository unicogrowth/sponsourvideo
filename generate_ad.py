#!/usr/bin/env python3
"""
Unico Growth – Sponsored Ad Generator
Output : output/unico_growth_ad.mp4
Format : 1080 × 1920  (9:16 vertical), 30 fps, ~40 s
"""

import os, math, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from moviepy import VideoClip, AudioFileClip, CompositeVideoClip, concatenate_videoclips
from moviepy.audio.AudioClip import AudioArrayClip

# ── Constants ──────────────────────────────────────────────────────────────────
W, H  = 1080, 1920
FPS   = 30
FONT_BOLD   = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FONT_REGULAR= "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"

# Brand palette
C_ORANGE  = (230,  74,  25)
C_ORANGE2 = (255, 140,  60)
C_DARK    = ( 10,  10,  16)
C_DARKER  = (  6,   6,  12)
C_WHITE   = (255, 255, 255)
C_GRAY    = (170, 170, 185)
C_ACCENT  = (255, 200, 100)

LOGO_PATH = os.path.join(os.path.dirname(__file__), "assets", "logo.png")

# ── Easing ─────────────────────────────────────────────────────────────────────
def ease_out(t): return 1 - (1 - t) ** 3
def ease_in(t):  return t ** 3
def ease_io(t):  return 3*t*t - 2*t*t*t   # smoothstep


# ══════════════════════════════════════════════════════════════════════════════
#  LOW-LEVEL DRAW HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def pil_to_np(img: Image.Image) -> np.ndarray:
    return np.array(img.convert("RGB"))

def np_frame(w=W, h=H, color=C_DARK) -> np.ndarray:
    arr = np.full((h, w, 3), color, dtype=np.uint8)
    return arr


def draw_gradient_bg(t: float) -> np.ndarray:
    """Animated dark gradient that slowly shifts hue."""
    arr = np.zeros((H, W, 3), dtype=np.float32)
    shift = math.sin(t * 0.4) * 0.3 + 0.5          # 0.2 – 0.8
    for y in range(0, H, 4):                         # every 4 rows (speed)
        row_t = y / H
        r = C_DARKER[0] + (C_DARK[0] - C_DARKER[0]) * row_t
        g = C_DARKER[1] + (C_DARK[1] - C_DARKER[1]) * row_t
        b = C_DARKER[2] + 20 * math.sin(row_t * math.pi + t * 0.5)
        arr[y:y+4, :] = [r, g, b]
    # orange vignette glow at top
    cx = W // 2
    for x in range(0, W, 4):
        dist = abs(x - cx) / cx
        glow = max(0, 1 - dist * 1.5) * shift * 60
        arr[:120, x:x+4, 0] = np.clip(arr[:120, x:x+4, 0] + glow, 0, 255)
    return np.clip(arr, 0, 255).astype(np.uint8)


def draw_grid_lines(arr: np.ndarray, alpha: float = 0.06) -> np.ndarray:
    """Subtle perspective grid – techy feel."""
    out = arr.astype(np.float32)
    color = np.array([230, 74, 25], dtype=np.float32)
    # horizontal lines every 120px
    for y in range(0, H, 120):
        out[y:y+1, :] = out[y:y+1, :] * (1 - alpha) + color * alpha
    # vertical lines every 108px
    for x in range(0, W, 108):
        out[:, x:x+1] = out[:, x:x+1] * (1 - alpha) + color * alpha
    return np.clip(out, 0, 255).astype(np.uint8)


def draw_particles(arr: np.ndarray, t: float, count: int = 60,
                   seed: int = 42) -> np.ndarray:
    """Floating orange particle dots."""
    rng = np.random.default_rng(seed)
    xs   = rng.integers(0, W, count)
    ys   = rng.integers(0, H, count)
    speeds = rng.uniform(20, 80, count)
    sizes  = rng.integers(2, 6, count)
    out  = arr.astype(np.float32)
    for i in range(count):
        px = int(xs[i]) % W
        py = int((ys[i] - speeds[i] * t) % H)
        s  = sizes[i]
        bri = 0.5 + 0.5 * math.sin(t * 2 + i)
        col = np.array(C_ORANGE2, dtype=np.float32) * bri
        out[max(0,py-s):py+s, max(0,px-s):px+s] = col
    return np.clip(out, 0, 255).astype(np.uint8)


def glow_text(img: Image.Image, text: str, xy, font,
              color=C_WHITE, glow_color=C_ORANGE, radius=18) -> Image.Image:
    """Draw text with an orange bloom glow."""
    glow_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_layer)
    gd.text(xy, text, font=font, fill=(*glow_color, 200), anchor="mm")
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius))
    img = img.convert("RGBA")
    img = Image.alpha_composite(img, glow_layer)
    d = ImageDraw.Draw(img)
    d.text(xy, text, font=font, fill=(*color, 255), anchor="mm")
    return img.convert("RGB")


def load_logo(size=(420, 420)) -> Image.Image | None:
    if os.path.exists(LOGO_PATH):
        logo = Image.open(LOGO_PATH).convert("RGBA")
        logo.thumbnail(size, Image.LANCZOS)
        # white background for transparent logo
        bg = Image.new("RGBA", logo.size, (0, 0, 0, 0))
        bg.paste(logo, mask=logo.split()[3])
        return bg
    return None


# ══════════════════════════════════════════════════════════════════════════════
#  SCENE FRAME MAKERS
# ══════════════════════════════════════════════════════════════════════════════

def scene_hook(t: float, dur: float) -> np.ndarray:
    """0-4 s  – Big glitch hook text."""
    prog = t / dur
    arr  = draw_gradient_bg(t)
    arr  = draw_grid_lines(arr, 0.08)
    arr  = draw_particles(arr, t, count=30)

    img = Image.fromarray(arr)

    # glitch offset
    glitch = int(math.sin(t * 18) * 6 * max(0, 1 - prog * 2))

    try:
        f_big  = ImageFont.truetype(FONT_BOLD,    160)
        f_sub  = ImageFont.truetype(FONT_BOLD,     88)
        f_tiny = ImageFont.truetype(FONT_REGULAR,  56)
    except Exception:
        f_big = f_sub = f_tiny = ImageFont.load_default()

    slide_in = ease_out(min(1, t / 0.6))
    y_base   = H // 2 - 160

    # "Still doing" – slides from left
    off = int((1 - slide_in) * -W)
    img = glow_text(img, "Still doing", (W//2 + off + glitch, y_base),
                    f_sub, C_GRAY, C_ORANGE, 10)
    # "EVERYTHING" – big orange
    off2 = int((1 - ease_out(min(1, (t-0.1)/0.6))) * W)
    img = glow_text(img, "EVERYTHING", (W//2 + off2, y_base + 110),
                    f_big, C_ORANGE, C_ORANGE2, 24)
    # "manually?" – fades in
    alpha_m = ease_out(min(1, (t-0.25)/0.5))
    col_m   = tuple(int(c * alpha_m) for c in C_WHITE)
    img = glow_text(img, "manually?", (W//2 + glitch, y_base + 280),
                    f_sub, col_m, C_ORANGE, 8)

    # Bottom line
    if prog > 0.5:
        fade = ease_out((prog - 0.5) * 2)
        col_b = tuple(int(c * fade) for c in C_GRAY)
        img = glow_text(img, "There's a smarter way.", (W//2, H - 260),
                        f_tiny, col_b, C_ORANGE, 6)

    return pil_to_np(img)


def scene_intro(t: float, dur: float) -> np.ndarray:
    """4-10 s  – Brand intro with logo reveal."""
    prog = t / dur
    arr  = draw_gradient_bg(t + 4)
    arr  = draw_grid_lines(arr, 0.06)
    arr  = draw_particles(arr, t + 4, count=50)

    img  = Image.fromarray(arr)
    logo = load_logo((460, 460))

    try:
        f_huge = ImageFont.truetype(FONT_BOLD,    190)
        f_big  = ImageFont.truetype(FONT_BOLD,    120)
        f_sub  = ImageFont.truetype(FONT_BOLD,     68)
        f_tiny = ImageFont.truetype(FONT_REGULAR,  52)
    except Exception:
        f_huge = f_big = f_sub = f_tiny = ImageFont.load_default()

    # Logo slides + scales in
    logo_prog = ease_out(min(1, t / 0.8))
    logo_scale = 0.4 + 0.6 * logo_prog
    logo_y_off = int((1 - logo_prog) * -300)

    if logo:
        lw = int(logo.width * logo_scale)
        lh = int(logo.height * logo_scale)
        lx = (W - lw) // 2
        ly = int(H * 0.14) + logo_y_off
        logo_r = logo.resize((lw, lh), Image.LANCZOS)
        img = img.convert("RGBA")
        img.paste(logo_r, (lx, ly), mask=logo_r.split()[3] if logo_r.mode == "RGBA" else None)
        img = img.convert("RGB")

    center_y = int(H * 0.62)

    # "UNICO" with stagger
    unico_prog = ease_out(min(1, (t - 0.2) / 0.7))
    ux = int((1 - unico_prog) * -W)
    img = glow_text(img, "UNICO", (W//2 + ux, center_y),
                    f_huge, C_WHITE, C_ORANGE, 30)

    # "GROWTH" slides from right
    growth_prog = ease_out(min(1, (t - 0.4) / 0.7))
    gx = int((1 - growth_prog) * W)
    img = glow_text(img, "GROWTH", (W//2 + gx, center_y + 200),
                    f_huge, C_ORANGE, C_ORANGE2, 36)

    # Tagline
    if prog > 0.45:
        fade = ease_out((prog - 0.45) / 0.4)
        col  = tuple(int(c * fade) for c in C_GRAY)
        img  = glow_text(img, "AI-Powered Agency", (W//2, center_y + 360),
                         f_sub, col, C_ORANGE, 8)

    # Divider line
    if prog > 0.55:
        line_prog = ease_out((prog - 0.55) / 0.3)
        llen = int(500 * line_prog)
        d = ImageDraw.Draw(img)
        d.line([(W//2 - llen//2, center_y + 420), (W//2 + llen//2, center_y + 420)],
               fill=C_ORANGE, width=4)

    return pil_to_np(img)


def scene_features(t: float, dur: float) -> np.ndarray:
    """10-27 s – Feature cards: AI Systems / Websites / Apps."""
    prog = t / dur
    arr  = draw_gradient_bg(t + 10)
    arr  = draw_grid_lines(arr, 0.05)
    arr  = draw_particles(arr, t + 10, count=40)

    img = Image.fromarray(arr).convert("RGBA")

    try:
        f_head  = ImageFont.truetype(FONT_BOLD,    90)
        f_card  = ImageFont.truetype(FONT_BOLD,    72)
        f_desc  = ImageFont.truetype(FONT_REGULAR, 46)
        f_label = ImageFont.truetype(FONT_BOLD,    52)
    except Exception:
        f_head = f_card = f_desc = f_label = ImageFont.load_default()

    d = ImageDraw.Draw(img)

    # Header
    h_prog = ease_out(min(1, t / 0.5))
    h_off  = int((1 - h_prog) * -120)
    tmp = img.convert("RGB")
    tmp = glow_text(tmp, "What We Build", (W//2, 200 + h_off), f_head, C_WHITE, C_ORANGE, 12)
    img = tmp.convert("RGBA")
    d = ImageDraw.Draw(img)

    # Divider under header
    if t > 0.3:
        lp = ease_out(min(1, (t-0.3)/0.4))
        ll = int(400 * lp)
        d.line([(W//2 - ll//2, 275), (W//2 + ll//2, 275)], fill=(*C_ORANGE, 255), width=3)

    cards = [
        ("🤖", "AI Systems",  "Custom automation &\nintelligent workflows",  0.3),
        ("🌐", "Websites",    "High-converting\ndesign + SEO ready",         0.6),
        ("📱", "Apps",        "Mobile & web apps\nbuilt to scale",           0.9),
    ]

    card_w, card_h = 860, 360
    cx = W // 2
    start_y = 380

    for i, (icon, title, desc, delay) in enumerate(cards):
        card_prog = ease_out(min(1, max(0, (t - delay) / 0.55)))
        slide_x   = int((1 - card_prog) * W)
        cy        = start_y + i * (card_h + 40)
        cx0       = cx - card_w // 2 + slide_x
        cx1       = cx + card_w // 2 + slide_x

        # Card background with glow border
        card_bg = Image.new("RGBA", (card_w, card_h), (20, 20, 30, int(220 * card_prog)))
        cd = ImageDraw.Draw(card_bg)
        # orange left accent bar
        cd.rectangle([0, 0, 8, card_h], fill=(*C_ORANGE, 255))
        img.paste(card_bg, (cx0, cy), mask=card_bg.split()[3])

        if card_prog > 0.1:
            # Icon
            try:
                fi = ImageFont.truetype(FONT_BOLD, 90)
            except Exception:
                fi = ImageFont.load_default()
            d.text((cx0 + 70, cy + card_h//2 - 10), icon, font=fi, fill=(*C_ORANGE2, 255), anchor="lm")

            # Title
            d.text((cx0 + 175, cy + card_h//2 - 55), title,
                   font=f_card, fill=(*C_WHITE, 255), anchor="lm")
            # Desc
            for li, line in enumerate(desc.split("\n")):
                d.text((cx0 + 175, cy + card_h//2 + 20 + li * 50), line,
                       font=f_desc, fill=(*C_GRAY, 255), anchor="lm")

    # Bottom CTA hint
    if prog > 0.85:
        fade = ease_out((prog - 0.85) / 0.15)
        col  = tuple(int(c * fade) for c in C_ORANGE)
        img_rgb = img.convert("RGB")
        img_rgb = glow_text(img_rgb, "Automate. Scale. Dominate.", (W//2, H - 180),
                            f_label, col, C_ORANGE2, 10)
        img = img_rgb.convert("RGBA")

    return pil_to_np(img.convert("RGB"))


def scene_power(t: float, dur: float) -> np.ndarray:
    """27-34 s – Cinematic power statement."""
    prog = t / dur
    arr  = draw_gradient_bg(t + 27)
    arr  = draw_particles(arr, t + 27, count=80, seed=77)

    img = Image.fromarray(arr)

    try:
        f_big  = ImageFont.truetype(FONT_BOLD,    155)
        f_sub  = ImageFont.truetype(FONT_REGULAR,  56)
    except Exception:
        f_big = f_sub = ImageFont.load_default()

    words  = ["Automate.", "Scale.", "Dominate."]
    delays = [0.0,          0.28,    0.55]
    colors = [C_ORANGE,     C_WHITE, C_ORANGE2]
    glows  = [C_ORANGE2,    C_ORANGE, C_ACCENT]
    ys     = [H//2 - 240,   H//2,    H//2 + 240]

    for word, delay, color, glow, y in zip(words, delays, colors, glows, ys):
        wp = ease_out(min(1, max(0, (t - delay) / 0.45)))
        # zoom-in from large
        scale = 1.8 - 0.8 * wp
        try:
            fs = int(155 / scale)
            f  = ImageFont.truetype(FONT_BOLD, max(60, min(fs, 220)))
        except Exception:
            f = ImageFont.load_default()
        alpha_val = int(255 * wp)
        col_a = tuple(int(c * wp) for c in color)
        img = glow_text(img, word, (W//2, y), f, col_a, glow, int(20 * wp))

    # "Built for ambitious brands." subtitle
    if prog > 0.7:
        sp = ease_out((prog - 0.7) / 0.3)
        col = tuple(int(c * sp) for c in C_GRAY)
        img = glow_text(img, "Built for ambitious brands.", (W//2, H - 220),
                        f_sub, col, C_ORANGE, 6)

    return pil_to_np(img)


def scene_cta(t: float, dur: float) -> np.ndarray:
    """34-40 s – Call-to-action."""
    prog = t / dur
    pulse = 0.85 + 0.15 * math.sin(t * 5)
    arr   = draw_gradient_bg(t + 34)
    arr   = draw_particles(arr, t + 34, count=100, seed=99)

    img = Image.fromarray(arr)

    try:
        f_url   = ImageFont.truetype(FONT_BOLD,    108)
        f_cta   = ImageFont.truetype(FONT_BOLD,     72)
        f_sub   = ImageFont.truetype(FONT_REGULAR,  52)
    except Exception:
        f_url = f_cta = f_sub = ImageFont.load_default()

    # "Ready to grow?" slides in
    rp = ease_out(min(1, t / 0.5))
    img = glow_text(img, "Ready to grow?", (W//2, H//2 - 320),
                    f_cta, tuple(int(c * rp) for c in C_WHITE), C_ORANGE, 10)

    # URL – pulsing orange
    url_prog = ease_out(min(1, (t-0.2)/0.6))
    url_col  = tuple(int(c * url_prog * pulse) for c in C_ORANGE2)
    img = glow_text(img, "unicogrowth.com", (W//2, H//2 - 80),
                    f_url, url_col, C_ORANGE, int(28 * url_prog))

    # Underline
    if t > 0.5:
        lp = ease_out((t - 0.5) / 0.4)
        ll = int(680 * lp)
        d  = ImageDraw.Draw(img)
        d.line([(W//2 - ll//2, H//2 + 30), (W//2 + ll//2, H//2 + 30)],
               fill=C_ORANGE, width=5)

    # Sub-lines
    lines = ["AI Systems  ·  Websites  ·  Apps", "Start growing today →"]
    for i, line in enumerate(lines):
        lp2 = ease_out(min(1, max(0, (t - 0.5 - i*0.2) / 0.5)))
        col = tuple(int(c * lp2) for c in (C_GRAY if i == 0 else C_ORANGE))
        img = glow_text(img, line, (W//2, H//2 + 140 + i * 110),
                        f_sub, col, C_ORANGE, 6)

    # Logo bottom
    logo = load_logo((220, 220))
    if logo and prog > 0.6:
        lp3 = ease_out((prog - 0.6) / 0.4)
        lw, lh = logo.size
        lx = (W - lw) // 2
        ly = H - lh - 120
        fade_logo = logo.copy()
        alpha_ch  = fade_logo.split()[3] if fade_logo.mode == "RGBA" else None
        if alpha_ch:
            faded = alpha_ch.point(lambda p: int(p * lp3))
            fade_logo.putalpha(faded)
        img = img.convert("RGBA")
        img.paste(fade_logo, (lx, ly), mask=fade_logo.split()[3] if fade_logo.mode == "RGBA" else None)
        img = img.convert("RGB")

    return pil_to_np(img) if isinstance(img, Image.Image) else img


# ══════════════════════════════════════════════════════════════════════════════
#  SCENE TRANSITIONS
# ══════════════════════════════════════════════════════════════════════════════

def transition_wipe(frame_a: np.ndarray, frame_b: np.ndarray,
                    prog: float, direction: str = "left") -> np.ndarray:
    """Diagonal wipe transition."""
    out = frame_a.copy()
    p   = ease_io(prog)
    if direction == "left":
        split = int(W * p)
        out[:, :split] = frame_b[:, :split]
        # orange flash line at the edge
        lw = 6
        out[:, max(0,split-lw):split] = np.array(C_ORANGE, dtype=np.uint8)
    elif direction == "up":
        split = int(H * p)
        out[:split, :] = frame_b[:split, :]
        out[max(0,split-4):split, :] = np.array(C_ORANGE, dtype=np.uint8)
    return out


def transition_flash(frame_a: np.ndarray, frame_b: np.ndarray,
                     prog: float) -> np.ndarray:
    """White-orange flash then reveal."""
    if prog < 0.4:
        alpha = prog / 0.4
        flash = np.full((H, W, 3), C_ORANGE, dtype=np.uint8)
        return (frame_a * (1 - alpha) + flash * alpha).astype(np.uint8)
    else:
        alpha = (prog - 0.4) / 0.6
        flash = np.full((H, W, 3), C_ORANGE, dtype=np.uint8)
        return (flash * (1 - alpha) + frame_b * alpha).astype(np.uint8)


def transition_zoom_blur(frame_a: np.ndarray, frame_b: np.ndarray,
                         prog: float) -> np.ndarray:
    """Zoom + cross-fade."""
    alpha = ease_io(prog)
    return (frame_a * (1 - alpha) + frame_b * alpha).astype(np.uint8)


# ══════════════════════════════════════════════════════════════════════════════
#  FULL VIDEO MAKER
# ══════════════════════════════════════════════════════════════════════════════

SCENE_DEFS = [
    #  (maker_fn,       local_start, local_end, global_start)
    (scene_hook,       0,  4,   0),
    (scene_intro,      0,  6,   4),
    (scene_features,   0, 17,  10),
    (scene_power,      0,  7,  27),
    (scene_cta,        0,  6,  34),
]

TRANS_DUR = 0.45   # seconds of overlap for each transition
TRANS_FNS = [transition_flash, transition_wipe, transition_zoom_blur, transition_flash]

TOTAL_DUR = 40.0


def make_frame(t: float) -> np.ndarray:
    """Master frame-maker that routes t to the right scene + blends transitions."""
    # Identify which raw scene time maps to
    for i, (fn, ls, le, gs) in enumerate(SCENE_DEFS):
        scene_dur = le - ls
        g_start   = gs
        g_end     = g_start + scene_dur

        # Are we in a transition zone between scene i-1 → i?
        if i > 0:
            prev_end = SCENE_DEFS[i-1][2] + (SCENE_DEFS[i-1][2] - SCENE_DEFS[i-1][1])
            # Actually compute properly
            pass

        if g_start <= t < g_end:
            local_t = t - g_start
            frame   = fn(local_t, scene_dur)

            # Blend with next scene if near the end
            if i < len(SCENE_DEFS) - 1 and local_t > scene_dur - TRANS_DUR:
                trans_prog = (local_t - (scene_dur - TRANS_DUR)) / TRANS_DUR
                nfn, nls, nle, ngs = SCENE_DEFS[i + 1]
                n_local = max(0, t - ngs)
                n_dur   = nle - nls
                next_frame = nfn(n_local, n_dur)
                tfn = TRANS_FNS[i] if i < len(TRANS_FNS) else transition_zoom_blur
                frame = tfn(frame, next_frame, min(1.0, trans_prog))

            return frame

    # Fallback to last scene
    fn, ls, le, gs = SCENE_DEFS[-1]
    local_t = min(t - gs, le - ls - 0.001)
    return fn(local_t, le - ls)


# ══════════════════════════════════════════════════════════════════════════════
#  AUDIO
# ══════════════════════════════════════════════════════════════════════════════

VOICEOVER_TEXT = (
    "Still doing everything manually? There's a smarter way to grow. "
    "Introducing Unico Growth — the AI-powered agency that builds "
    "custom systems, websites, and apps that work for you twenty-four seven. "
    "Automate your business. Scale without limits. Dominate your market. "
    "AI Systems. Websites. Apps. Built for ambitious brands. "
    "Visit unicogrowth dot com and start growing today."
)


def generate_voiceover(path: str):
    """Generate voiceover using local espeak-ng (no internet required)."""
    import subprocess, shutil
    print("Generating voiceover with espeak-ng …")
    wav_path = path.replace(".mp3", ".wav") if path.endswith(".mp3") else path + ".wav"
    subprocess.run([
        "espeak-ng",
        "-v", "en-us+f3",   # female US voice
        "-s", "158",         # speed (words/min)
        "-p", "42",          # pitch
        "-a", "190",         # amplitude
        "-g", "6",           # word gap (ms)
        "-w", wav_path,
        VOICEOVER_TEXT,
    ], check=True)
    # Convert wav → mp3 via ffmpeg if path is .mp3
    ffmpeg = __import__("imageio_ffmpeg").get_ffmpeg_exe()
    final  = path if not path.endswith(".wav") else wav_path
    if path.endswith(".mp3"):
        subprocess.run([ffmpeg, "-y", "-i", wav_path, "-b:a", "192k", path],
                       check=True, capture_output=True)
        os.remove(wav_path)
        final = path
    print(f"  Saved → {final}")


def generate_music(duration: float, sample_rate: int = 44100) -> np.ndarray:
    """
    Programmatic cinematic background track.
    Deep bass pulse + hi-hat pattern + atmospheric pad.
    """
    print("Generating background music …")
    t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)

    # ── Bass kick (pulsing low sine) ──────────────────────────────────
    bpm    = 128
    beat   = sample_rate * 60 / bpm
    beats  = np.arange(int(duration * bpm / 60)) * beat
    kick   = np.zeros_like(t)
    for b in beats:
        idx  = int(b)
        env_len = int(0.18 * sample_rate)
        if idx + env_len < len(t):
            env = np.exp(-np.linspace(0, 8, env_len))
            freq = 60 * np.exp(-np.linspace(0, 3, env_len))
            kick[idx:idx+env_len] += 0.55 * env * np.sin(2*np.pi * freq * np.arange(env_len) / sample_rate)

    # ── Hi-hat (every 8th note) ───────────────────────────────────────
    hat   = np.zeros_like(t)
    hbeat = beat / 2
    for b in np.arange(int(duration * bpm / 30)) * hbeat:
        idx = int(b)
        hl  = int(0.025 * sample_rate)
        if idx + hl < len(t):
            noise = np.random.default_rng(idx).uniform(-1, 1, hl)
            env   = np.exp(-np.linspace(0, 12, hl))
            hat[idx:idx+hl] += 0.12 * env * noise

    # ── Atmospheric pad (slowly evolving chords) ──────────────────────
    pad_freqs = [130.81, 164.81, 196.00, 261.63]   # C3 chord
    pad       = np.zeros_like(t)
    for f in pad_freqs:
        lfo   = 0.5 + 0.5 * np.sin(2*np.pi * 0.15 * t)
        pad  += 0.08 * lfo * np.sin(2*np.pi * f * t)

    # ── Sub bass line ─────────────────────────────────────────────────
    bass_notes = [65.41, 73.42, 65.41, 55.00]   # C2 G2 riff
    sub        = np.zeros_like(t)
    note_dur   = beat * 2
    for ni, freq in enumerate(bass_notes * int(math.ceil(duration * bpm / 60 / len(bass_notes)))):
        start = int(ni * note_dur)
        end   = int(start + note_dur)
        if start >= len(t): break
        end   = min(end, len(t))
        seg   = np.sin(2*np.pi * freq * np.arange(end-start) / sample_rate)
        env   = np.ones(end-start)
        env[-int(0.1*sample_rate):] = np.linspace(1, 0, int(0.1*sample_rate))[:len(env[-int(0.1*sample_rate):])]
        sub[start:end] += 0.22 * env * seg

    # ── Mix + fade ────────────────────────────────────────────────────
    mix    = kick + hat + pad + sub
    fade_s = int(2.5 * sample_rate)
    mix[:fade_s]  *= np.linspace(0, 1, fade_s)
    mix[-fade_s:] *= np.linspace(1, 0, fade_s)
    peak   = np.max(np.abs(mix))
    mix    = (mix / peak * 0.72).astype(np.float32)

    stereo = np.stack([mix, mix], axis=1)
    return stereo, sample_rate


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    os.makedirs("output", exist_ok=True)
    out_path = "output/unico_growth_ad.mp4"

    # 1. Voiceover
    vo_path = tempfile.mktemp(suffix=".mp3")
    generate_voiceover(vo_path)

    # 2. Background music array
    music_arr, sr = generate_music(TOTAL_DUR + 1)

    # 3. Build video clip
    print("Rendering video frames …")
    video = VideoClip(make_frame, duration=TOTAL_DUR).with_fps(FPS)

    # 4. Voiceover audio
    vo_clip = AudioFileClip(vo_path)
    # Trim or pad voiceover to fit
    if vo_clip.duration > TOTAL_DUR:
        vo_clip = vo_clip.subclipped(0, TOTAL_DUR)

    # 5. Music audio clip
    music_clip = AudioArrayClip(music_arr[:int(sr * TOTAL_DUR)], fps=sr)

    # 6. Mix audio: music at 30% full duration, VO plays naturally then stops
    from moviepy.audio.AudioClip import CompositeAudioClip
    music_quiet = music_clip.with_volume_scaled(0.30).with_duration(TOTAL_DUR)
    # VO clip is not extended past its real duration — it just stops when done
    mixed_audio = CompositeAudioClip([music_quiet, vo_clip]).with_duration(TOTAL_DUR)

    # 7. Attach audio to video
    final = video.with_audio(mixed_audio)

    # 8. Export
    print(f"Exporting → {out_path}  (this takes ~1-2 min) …")
    final.write_videofile(
        out_path,
        fps=FPS,
        codec="libx264",
        audio_codec="aac",
        bitrate="6000k",
        audio_bitrate="192k",
        threads=4,
        preset="fast",
        logger="bar",
    )
    print(f"\n✅  Done!  →  {out_path}")

    # Cleanup
    try: os.remove(vo_path)
    except Exception: pass


if __name__ == "__main__":
    main()
