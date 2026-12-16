"""Helpers for extracting genuine Page-1 title/cover images from PDF files
and generating crisp academic textbook covers when a PDF cover is unavailable."""

import io
import textwrap
from pathlib import Path

try:
    import pymupdf
except ImportError:
    pymupdf = None

from PIL import Image, ImageDraw, ImageFont

_FONTS_DIR = Path(__file__).resolve().parent / 'data' / 'fonts'
_LOGO_PATH = Path(__file__).resolve().parent / 'static' / 'catalog' / 'images' / 'litsey_logo.png'
_FONT_CACHE = {}
_LOGO_CACHE = None


def _get_font(name: str, size: int):
    key = (name, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    fp = _FONTS_DIR / name
    try:
        font = ImageFont.truetype(str(fp), size) if fp.exists() else ImageFont.load_default()
    except Exception:
        font = ImageFont.load_default()
    _FONT_CACHE[key] = font
    return font


def _get_logo_thumb(size: int = 44):
    global _LOGO_CACHE
    if _LOGO_CACHE is not None and _LOGO_CACHE.size == (size, size):
        return _LOGO_CACHE
    try:
        if _LOGO_PATH.exists():
            _LOGO_CACHE = Image.open(_LOGO_PATH).convert('RGBA').resize((size, size), Image.Resampling.LANCZOS)
            return _LOGO_CACHE
    except Exception:
        pass
    return None


def _palette_for_subject(subject: str):
    low = (subject or '').lower()
    if any(k in low for k in ('tibbiyot', 'anatom', 'fiziolog', 'farmakolog', 'stomatolog', 'xirurg', 'pediatr', 'kasallik', 'immun', 'gigiyen', 'lotin')):
        return ((11, 59, 140), (22, 92, 198), (217, 179, 86))   # Medical Royal Blue + Gold
    if any(k in low for k in ('biolog', 'botan', 'zool', 'genetik', 'mikrobiolog', 'tabiiy', 'ekolog')):
        return ((14, 96, 78), (20, 138, 110), (217, 184, 96))   # Deep Emerald + Gold
    if any(k in low for k in ('kimyo', 'ximiya', 'biokimyo')):
        return ((45, 52, 136), (72, 84, 192), (234, 186, 86))   # Indigo + Gold
    if any(k in low for k in ('matemat', 'fizik', 'aniq', 'informat', 'texnik')):
        return ((24, 58, 96), (37, 99, 168), (214, 174, 84))    # Navy Slate
    if any(k in low for k in ('til', 'lug', 'ingliz', 'rus')):
        return ((112, 34, 62), (156, 48, 86), (229, 190, 96))   # Academic Burgundy
    if any(k in low for k in ('tarix', 'meros', 'arxeolog', 'navoiy', 'mumtoz')):
        return ((108, 63, 28), (150, 92, 42), (235, 196, 102))  # Classical Bronze
    return ((20, 68, 116), (34, 104, 168), (218, 182, 92))      # Default Academic Blue


def generate_academic_cover_bytes(title: str, author: str = '', subject: str = '') -> bytes:
    """Render a crisp, print-style academic textbook cover JPEG using Pillow."""
    W, H = 360, 504
    primary, secondary, gold = _palette_for_subject(subject)

    img = Image.new('RGB', (W, H), (249, 250, 252))
    draw = ImageDraw.Draw(img)

    # Top header banner (deep academic gradient)
    header_h = 114
    for y in range(header_h):
        t = y / max(1, header_h - 1)
        r = int(primary[0] * (1 - t) + secondary[0] * t)
        g = int(primary[1] * (1 - t) + secondary[1] * t)
        b = int(primary[2] * (1 - t) + secondary[2] * t)
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    # Left book spine accent + subtle shadow
    spine_w = 18
    draw.rectangle([0, 0, spine_w, H], fill=primary)
    draw.line([(spine_w, 0), (spine_w, H)], fill=(210, 218, 228), width=2)
    draw.line([(spine_w + 2, 0), (spine_w + 2, H)], fill=(235, 240, 246), width=2)

    # Gold separator strip under header
    draw.rectangle([spine_w, header_h, W, header_h + 4], fill=gold)

    # Decorative classic inner page border
    draw.rectangle([spine_w + 16, header_h + 20, W - 16, H - 18], outline=(218, 225, 236), width=1)
    draw.rectangle([spine_w + 20, header_h + 24, W - 20, H - 22], outline=(232, 237, 245), width=1)

    # Emblem + Institution label in header
    logo = _get_logo_thumb(46)
    hx = spine_w + 18
    if logo is not None:
        # White circular backing behind logo
        draw.ellipse([hx - 2, 32, hx + 48, 82], fill=(255, 255, 255))
        img.paste(logo, (hx, 34), logo)
        tx = hx + 58
    else:
        tx = hx + 4

    f_inst_top = _get_font('DejaVuSans-Bold.ttf', 11)
    f_inst_sub = _get_font('DejaVuSans.ttf', 10)
    draw.text((tx, 39), 'UrDTI AKADEMIK LITSEYI', fill=(255, 255, 255), font=f_inst_top)
    draw.text((tx, 58), 'RAQAMLI KUTUBXONA FONDI', fill=(205, 224, 252), font=f_inst_sub)

    # Subject pill badge
    subj_clean = (subject or 'Elektron darslik').strip()[:34].upper()
    f_subj = _get_font('DejaVuSans-Bold.ttf', 10)
    sb = draw.textbbox((0, 0), subj_clean, font=f_subj)
    sw = sb[2] - sb[0]
    cx = spine_w + (W - spine_w) // 2
    pill_w = min(W - spine_w - 56, sw + 28)
    pill_y = header_h + 42
    draw.rounded_rectangle(
        [cx - pill_w // 2, pill_y, cx + pill_w // 2, pill_y + 24],
        radius=12,
        fill=(238, 244, 255),
        outline=secondary,
        width=1,
    )
    draw.text((cx - sw // 2, pill_y + 6), subj_clean, fill=primary, font=f_subj)

    # Full wrapped book title (centered serif bold)
    clean_title = (title or 'Elektron kitob').strip()
    if len(clean_title) <= 28:
        title_size, wrap_w = 22, 17
    elif len(clean_title) <= 55:
        title_size, wrap_w = 19, 20
    else:
        title_size, wrap_w = 16, 24

    f_title = _get_font('DejaVuSerif-Bold.ttf', title_size)
    lines = textwrap.wrap(clean_title, width=wrap_w)[:6]
    line_h = title_size + 7
    total_th = len(lines) * line_h
    ty = pill_y + 46 + max(0, (170 - total_th) // 2)

    for ln in lines:
        lb = draw.textbbox((0, 0), ln, font=f_title)
        lw = lb[2] - lb[0]
        draw.text((cx - lw // 2, ty), ln, fill=(17, 27, 45), font=f_title)
        ty += line_h

    # Gold horizontal divider
    div_y = max(ty + 18, 368)
    div_y = min(div_y, 405)
    draw.rectangle([cx - 42, div_y, cx + 42, div_y + 3], fill=gold)

    # Author line (wrapped up to 2 lines)
    clean_author = (author or '').strip()
    if clean_author.lower() == 'ziyouz kutubxonasi':
        clean_author = 'O‘quv-uslubiy nashr'
    if clean_author:
        f_author = _get_font('DejaVuSans-Bold.ttf', 12)
        alines = textwrap.wrap(clean_author, width=30)[:2]
        ay = div_y + 14
        for al in alines:
            ab = draw.textbbox((0, 0), al, font=f_author)
            aw = ab[2] - ab[0]
            draw.text((cx - aw // 2, ay), al, fill=(65, 82, 108), font=f_author)
            ay += 17

    # Bottom footer strip
    f_foot = _get_font('DejaVuSans.ttf', 9)
    foot_txt = 'ELEKTRON DARSLIK  •  PDF'
    fb = draw.textbbox((0, 0), foot_txt, font=f_foot)
    fw = fb[2] - fb[0]
    draw.text((cx - fw // 2, H - 40), foot_txt, fill=(130, 145, 168), font=f_foot)

    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=84, optimize=True)
    return buf.getvalue()


def _page_has_ink(pix) -> bool:
    """Return True if rendered pixmap has visible non-white content."""
    if pix.width == 0 or pix.height == 0:
        return False
    mode = 'RGBA' if pix.alpha else 'RGB'
    img = Image.frombytes(mode, (pix.width, pix.height), pix.samples).convert('L')
    thumb = img.resize((64, 64))
    non_white = sum(1 for v in thumb.tobytes() if v < 242)
    return non_white >= 18


def render_pdf_cover_bytes(pdf_source, max_width: int = 520, quality: int = 88) -> bytes | None:
    """Render the first non-blank page (title page / cover) of a PDF to JPEG bytes."""
    if pymupdf is None:
        return None
    doc = None
    try:
        if isinstance(pdf_source, (bytes, bytearray)):
            doc = pymupdf.open(stream=pdf_source, filetype='pdf')
        else:
            doc = pymupdf.open(str(pdf_source))
        if len(doc) == 0:
            return None

        chosen_pix = None
        for idx in range(min(3, len(doc))):
            page = doc[idx]
            rect = page.rect
            if rect.width <= 0 or rect.height <= 0:
                continue
            scale = max(1.0, min(2.5, max_width / rect.width))
            pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
            if _page_has_ink(pix) or idx == min(2, len(doc) - 1):
                chosen_pix = pix
                break

        if chosen_pix is None:
            return None

        img = Image.frombytes('RGB', (chosen_pix.width, chosen_pix.height), chosen_pix.samples)
        if img.width > max_width:
            ratio = max_width / img.width
            img = img.resize((max_width, max(1, int(img.height * ratio))), Image.Resampling.LANCZOS)

        buf = io.BytesIO()
        img.save(buf, format='JPEG', quality=quality, optimize=True)
        return buf.getvalue()
    except Exception:
        return None
    finally:
        if doc is not None:
            doc.close()
