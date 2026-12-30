"""Independent 2x6 design, previews and paired 4x6 print sheets."""
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
import design_config
from collage import get_font, fit_photo

WIDTH, HEIGHT, FOOTER_Y = 600, 1800, 1350
SETTINGS_FILE = design_config.DESIGN_FOLDER / "strip_settings.json"
ARTWORK_FILE = design_config.DESIGN_FOLDER / "strip_artwork.png"
STRIP_FILE = design_config.PHOTO_FOLDER / "latest_strip.jpg"
PRINT_FILE = design_config.PHOTO_FOLDER / "latest_strip_print.png"


def settings():
    result = dict(event_name=design_config.EVENT_NAME,
                  subtitle=design_config.EVENT_SUBTITLE,
                  bottom_text=design_config.BOTTOM_TEXT,
                  background_color="#ffffff", background_style="solid",
                  gradient_start="#ffffff", gradient_end="#dce0ff",
                  gradient_direction="vertical",
                  text_color="#141414", event_size=48, subtitle_size=26,
                  bottom_size=22, artwork_fit="contain")
    if SETTINGS_FILE.exists():
        result.update(validate(json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))))
    return result


def validate(data):
    if not isinstance(data, dict):
        raise ValueError("Design settings must be an object.")
    clean = {}
    for key in ("event_name", "subtitle", "bottom_text"):
        if key in data:
            if not isinstance(data[key], str) or len(data[key]) > 160:
                raise ValueError("Text must be at most 160 characters.")
            clean[key] = data[key]
    for key in ("background_color", "text_color", "gradient_start", "gradient_end"):
        if key in data:
            value = str(data[key])
            if len(value) != 7 or value[0] != "#":
                raise ValueError("Choose a valid color.")
            int(value[1:], 16)
            clean[key] = value
    for key, choices in (("background_style", ("solid", "gradient", "festive", "pasko", "image")),
                         ("gradient_direction", ("horizontal", "vertical", "diagonal"))):
        if key in data:
            if data[key] not in choices:
                raise ValueError("Choose a valid background style or gradient direction.")
            clean[key] = data[key]
    for key in ("event_size", "subtitle_size", "bottom_size"):
        if key in data:
            size = float(data[key])
            if not math.isfinite(size) or not 12 <= size <= 90:
                raise ValueError("Font size must be between 12 and 90.")
            clean[key] = int(size)
    if "artwork_fit" in data:
        if data["artwork_fit"] not in ("contain", "cover"):
            raise ValueError("Invalid artwork fit.")
        clean["artwork_fit"] = data["artwork_fit"]
    return clean


def sample_photos(count=3):
    """Illustrative placeholders; never use previous guests' photos in previews."""
    photos = []
    for number, color in enumerate(("#b9d4d5", "#d9c6b0", "#bfc8df", "#dcb9bb")[:count], 1):
        image = Image.new("RGB", (900, 600), color)
        draw = ImageDraw.Draw(image)
        for x, shift in ((300, 0), (590, 30)):
            draw.ellipse((x-95, 95+shift, x+95, 285+shift), fill="#fff6e9")
            draw.rounded_rectangle((x-140, 310+shift, x+140, 650), radius=110, fill="#526879")
            draw.arc((x-35, 195+shift, x+35, 245+shift), 0, 180, fill="#526879", width=8)
        draw.text((80 if count == 4 else 32, 24), f"SAMPLE PHOTO {number}", font=get_font(design_config.EVENT_FONT, 32), fill="#243c4a")
        photos.append(image)
    return photos


def draw_text(draw, text, y, font_path, size, color, max_lines=1, max_height=100):
    """Wrap and shrink event text to stay inside the trim-safe footer."""
    for font_size in range(int(size), 9, -1):
        font = get_font(font_path, font_size)
        lines, line = [], ""
        for word in text.split():
            candidate = (line + " " + word).strip()
            if draw.textlength(candidate, font=font) > WIDTH-64 and line:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
        if len(lines) <= max_lines and len(lines) * (font_size + 8) <= max_height and all(draw.textlength(t, font=font) <= WIDTH-64 for t in lines):
            break
    # Unbroken oversized text is truncated, rather than printed into the cut edge.
    for line in lines[:max_lines]:
        while draw.textlength(line, font=font) > WIDTH-64:
            line = line[:-1]
        draw.text((WIDTH/2, y), line, font=font, fill=color, anchor="mt")
        y += font_size + 8


def create_strip_background(cfg):
    if cfg["background_style"] == "image":
        with Image.open(design_config.DESIGN_FOLDER / "strip_background.png") as image:
            return image.convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    if cfg["background_style"] in ("festive", "pasko"):
        asset = "pasko_2x6.png" if cfg["background_style"] == "pasko" else "festive_holiday_2x6.png"
        with Image.open(Path(__file__).with_name(asset)) as image:
            return image.convert("RGB")
    if cfg["background_style"] == "solid":
        return Image.new("RGB", (WIDTH, HEIGHT), cfg["background_color"])
    # Build one full-strip gradient so the footer continues the same colors.
    ramp = Image.linear_gradient("L")
    direction = cfg["gradient_direction"]
    if direction == "horizontal":
        ramp = ramp.transpose(Image.Transpose.ROTATE_90)
    elif direction == "diagonal":
        ramp = Image.new("L", (200, 600))
        ramp.putdata([round(255 * (x / 199 + y / 599) / 2)
                      for y in range(600) for x in range(200)])
    ramp = ramp.resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)
    return ImageOps.colorize(ramp, cfg["gradient_start"], cfg["gradient_end"])


def render_strip(photos, design=None):
    if len(photos) != 3:
        raise ValueError("A strip requires exactly 3 photos.")
    cfg = settings()
    if design is not None:
        cfg.update(validate(design))
    canvas = create_strip_background(cfg)
    margin, gap = 36, 24
    top_margin = 54  # Allow for edge cropping on the borderless strip print.
    photo_height = (FOOTER_Y - top_margin - margin - gap * 2) // 3
    for index, photo in enumerate(photos):
        image = fit_photo(photo, (WIDTH - margin * 2, photo_height), orient=True)
        canvas.paste(image, (margin, top_margin + index * (photo_height + gap)))
    # The footer shares the strip's background; only its artwork and text are separate.
    footer = canvas.crop((0, FOOTER_Y, WIDTH, HEIGHT))
    if ARTWORK_FILE.exists():
        with Image.open(ARTWORK_FILE) as source:
            artwork = source.convert("RGBA")
        if cfg["artwork_fit"] == "cover":
            artwork = ImageOps.fit(artwork, footer.size, method=Image.Resampling.LANCZOS)
        else:
            artwork = ImageOps.contain(artwork, (WIDTH-48, 402), method=Image.Resampling.LANCZOS)
        footer.paste(artwork, ((WIDTH-artwork.width)//2, (footer.height-artwork.height)//2), artwork)
    draw = ImageDraw.Draw(footer)
    draw_text(draw, cfg["event_name"], 36, design_config.EVENT_FONT, cfg["event_size"], cfg["text_color"], 2, 130)
    draw_text(draw, cfg["subtitle"], 182, design_config.SUBTITLE_FONT, cfg["subtitle_size"], cfg["text_color"], 2, 140)
    draw_text(draw, cfg["bottom_text"], 354, design_config.BOTTOM_FONT, cfg["bottom_size"], cfg["text_color"], 2, 72)
    canvas.paste(footer, (0, FOOTER_Y))
    return canvas


def make_strip(photo_paths):
    strip = render_strip(photo_paths)
    strip.save(STRIP_FILE, "JPEG", quality=95, dpi=(300, 300))
    # The printer receives two full 2x6 strips on a portrait 4x6 sheet.
    sheet = Image.new("RGB", (1200, 1800))
    sheet.paste(strip, (0, 0))
    sheet.paste(strip, (600, 0))
    sheet.save(PRINT_FILE, "PNG", dpi=(300, 300))
    return STRIP_FILE
