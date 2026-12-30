from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

import design_config


PHOTO_FOLDER = design_config.PHOTO_FOLDER
OUTPUT_FILE = design_config.OUTPUT_FILE
CANVAS_WIDTH = design_config.CANVAS_WIDTH
CANVAS_HEIGHT = design_config.CANVAS_HEIGHT
MARGIN = design_config.MARGIN
GAP = design_config.GAP


def get_font(font_path, size):
    font_path = Path(font_path)

    if font_path.exists():
        try:
            return ImageFont.truetype(str(font_path), max(1, int(size)))
        except Exception:
            pass

    return ImageFont.load_default()


def fit_image(image, size):
    return ImageOps.fit(
        image,
        size,
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.5)
    )


def fit_photo(photo, size, orient=False):
    if isinstance(photo, Image.Image):
        return fit_image(photo.convert("RGB"), size)
    with Image.open(photo) as source:
        # Request extra pixels for the final high-quality crop. JPEG draft
        # downsamples during decoding; other image formats use their normal path.
        decode_size = size
        if orient and source.getexif().get(274) in (5, 6, 7, 8):
            decode_size = size[::-1]
        source.draft("RGB", tuple(2 * length for length in decode_size))
        if orient:
            ImageOps.exif_transpose(source, in_place=True)
        return fit_image(source if source.mode == "RGB" else source.convert("RGB"), size)


def create_collage_background(width, height):
    style = str(design_config.COLLAGE_BACKGROUND_STYLE).lower()

    if style == "solid":
        return Image.new(
            "RGB",
            (width, height),
            design_config.COLLAGE_BACKGROUND_COLOR
        )

    if style == "image":
        image_path = Path(design_config.BACKGROUND_IMAGE)
        if image_path.exists():
            with Image.open(image_path) as source:
                image = source.convert("RGB")
            return ImageOps.fit(
                image,
                (width, height),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5)
            )
        return Image.new(
            "RGB",
            (width, height),
            design_config.COLLAGE_BACKGROUND_COLOR
        )

    if style != "gradient":
        return Image.new(
            "RGB",
            (width, height),
            design_config.COLLAGE_BACKGROUND_COLOR
        )

    start_color = design_config.COLLAGE_GRADIENT_START
    end_color = design_config.COLLAGE_GRADIENT_END
    direction = str(design_config.COLLAGE_GRADIENT_DIRECTION).lower()

    background = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(background)

    if direction == "horizontal":
        for x in range(width):
            position = x / max(width - 1, 1)
            color = tuple(
                int(start_color[i] + (end_color[i] - start_color[i]) * position)
                for i in range(3)
            )
            draw.line([(x, 0), (x, height)], fill=color)

    elif direction == "vertical":
        for y in range(height):
            position = y / max(height - 1, 1)
            color = tuple(
                int(start_color[i] + (end_color[i] - start_color[i]) * position)
                for i in range(3)
            )
            draw.line([(0, y), (width, y)], fill=color)

    elif direction == "diagonal":
        # Faster diagonal gradient: draw horizontal lines whose midpoint
        # approximates the same diagonal interpolation used by the editor.
        for y in range(height):
            y_pos = y / max(height - 1, 1)
            left_pos = y_pos / 2
            right_pos = (1 + y_pos) / 2

            left_color = tuple(
                int(start_color[i] + (end_color[i] - start_color[i]) * left_pos)
                for i in range(3)
            )
            right_color = tuple(
                int(start_color[i] + (end_color[i] - start_color[i]) * right_pos)
                for i in range(3)
            )

            # Build one scanline with interpolation.
            line = Image.new("RGB", (width, 1))
            pixels = line.load()
            for x in range(width):
                t = x / max(width - 1, 1)
                pixels[x, 0] = tuple(
                    int(left_color[i] + (right_color[i] - left_color[i]) * t)
                    for i in range(3)
                )
            background.paste(line, (0, y))

    else:
        return Image.new("RGB", (width, height), start_color)

    return background


def create_graphic_panel(width, height):
    # The top-left area is part of the same full collage canvas.
    # Gradient and image backgrounds therefore show through it.
    if design_config.COLLAGE_BACKGROUND_STYLE.lower() in ("gradient", "image"):
        panel = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    else:
        panel = Image.new(
            "RGBA",
            (width, height),
            (*design_config.GRAPHIC_BACKGROUND, 255)
        )
    draw = ImageDraw.Draw(panel)

    event_name = design_config.EVENT_NAME
    if event_name:
        font_size = int(width * design_config.EVENT_FONT_SIZE_PERCENT)
        font = get_font(design_config.EVENT_FONT, font_size)
        bbox = draw.textbbox((0, 0), event_name, font=font)
        text_width = bbox[2] - bbox[0]
        text_x = (width - text_width) // 2
        text_y = int(height * design_config.EVENT_NAME_TOP_PERCENT)
        draw.text(
            (text_x, text_y),
            event_name,
            fill=design_config.EVENT_TEXT_COLOR,
            font=font
        )

    subtitle = design_config.EVENT_SUBTITLE
    if subtitle:
        font_size = int(width * design_config.SUBTITLE_FONT_SIZE_PERCENT)
        font = get_font(design_config.SUBTITLE_FONT, font_size)
        bbox = draw.textbbox((0, 0), subtitle, font=font)
        text_width = bbox[2] - bbox[0]
        text_x = (width - text_width) // 2
        text_y = int(height * design_config.SUBTITLE_TOP_PERCENT)
        draw.text(
            (text_x, text_y),
            subtitle,
            fill=design_config.SUBTITLE_TEXT_COLOR,
            font=font
        )

    bottom_text = design_config.BOTTOM_TEXT
    if bottom_text:
        font_size = int(width * design_config.BOTTOM_FONT_SIZE_PERCENT)
        font = get_font(design_config.BOTTOM_FONT, font_size)
        bbox = draw.textbbox((0, 0), bottom_text, font=font)
        text_width = bbox[2] - bbox[0]
        text_x = (width - text_width) // 2
        text_y = int(height * design_config.BOTTOM_TEXT_TOP_PERCENT)
        draw.text(
            (text_x, text_y),
            bottom_text,
            fill=design_config.BOTTOM_TEXT_COLOR,
            font=font
        )

    return panel


def place_design_elements(canvas):
    elements = sorted(
        design_config.DESIGN_ELEMENTS,
        key=lambda item: int(item.get("z_index", 0))
    )

    for element in elements:
        try:
            filename = Path(str(element.get("filename", ""))).name
            if not filename:
                continue

            image_path = design_config.DESIGN_FOLDER / filename
            if not image_path.exists():
                print(f"Design image not found: {image_path}")
                continue

            image = Image.open(image_path).convert("RGBA")

            x = float(element.get("x", 0.05))
            y = float(element.get("y", 0.05))
            width = float(element.get("width", 0.20))
            height = float(element.get("height", 0.20))
            rotation = float(element.get("rotation", 0))

            pixel_width = max(1, int(CANVAS_WIDTH * width))
            pixel_height = max(1, int(CANVAS_HEIGHT * height))
            pixel_x = int(CANVAS_WIDTH * x)
            pixel_y = int(CANVAS_HEIGHT * y)

            # Match the editor's rectangular design box exactly.
            image = image.resize(
                (pixel_width, pixel_height),
                Image.Resampling.LANCZOS
            )

            if rotation:
                image = image.rotate(
                    -rotation,
                    resample=Image.Resampling.BICUBIC,
                    expand=True
                )

                # Keep rotation centered around the unrotated design box.
                pixel_x -= (image.width - pixel_width) // 2
                pixel_y -= (image.height - pixel_height) // 2

            canvas_rgba = canvas.convert("RGBA")
            canvas_rgba.alpha_composite(image, (pixel_x, pixel_y))
            canvas.paste(canvas_rgba.convert("RGB"))

        except Exception as error:
            print(f"Could not place design element: {error}")


def render_collage(photo_paths):
    if len(photo_paths) != 3:
        raise ValueError(
            "A 3-photo collage requires exactly 3 photos."
        )

    canvas = create_collage_background(
        CANVAS_WIDTH,
        CANVAS_HEIGHT
    )

    available_width = (
        CANVAS_WIDTH
        - design_config.LEFT_MARGIN
        - MARGIN
        - GAP
    )

    available_height = (
        CANVAS_HEIGHT
        - (MARGIN * 2)
        - GAP
    )

    cell_width = available_width // 2
    cell_height = available_height // 2

    graphic_panel = create_graphic_panel(
        cell_width,
        cell_height
    )

    photos = []

    for photo_path in photo_paths:
        if not isinstance(photo_path, Image.Image):
            photo_path = Path(photo_path)

        if not isinstance(photo_path, Image.Image) and not photo_path.exists():
            raise FileNotFoundError(
                f"Photo not found: {photo_path}"
            )

        photos.append(fit_photo(photo_path, (cell_width, cell_height)))

    # These are the same fixed positions as your original collage.py.
    x_left = design_config.LEFT_MARGIN
    x_right = x_left + cell_width + GAP
    y_top = MARGIN
    y_bottom = MARGIN + cell_height + GAP

    # Top-left design/text panel.
    canvas.paste(
        graphic_panel,
        (x_left, y_top),
        graphic_panel
    )

    # Photo 1: fixed top-right.
    canvas.paste(
        photos[0],
        (x_right, y_top)
    )

    # Photo 2: fixed bottom-left.
    canvas.paste(
        photos[1],
        (x_left, y_bottom)
    )

    # Photo 3: fixed bottom-right.
    canvas.paste(
        photos[2],
        (x_right, y_bottom)
    )

    # Movable design images are overlays. Photos themselves never move.
    place_design_elements(canvas)

    return canvas


def render_pasko(photos):
    # Coordinates use the artwork's 3888 x 2592 design grid. Sample directly
    # from the full-resolution source so the enlarged sponsor mark stays sharp.
    path = Path(__file__).with_name("star_ng_pasko_6x4.png")
    with Image.open(path) as source:
        art = source.convert("RGB")

    def region(box, size):
        scale = art.width / 3888
        return art.resize(size, Image.Resampling.LANCZOS,
                          box=tuple(v * scale for v in box))

    from PIL import ImageChops, ImageFilter
    with Image.open(path.with_name("pasko_feast.png")) as feast:
        canvas = feast.convert("RGB").resize((1800, 1200), Image.Resampling.LANCZOS)

    # Blend the original festival art into one continuous full-bleed base.
    panel = region((2252, 85, 3803, 1638), (716, 770))
    fade = Image.new("L", panel.size, 255)
    draw = ImageDraw.Draw(fade)
    draw.rectangle((0, 0, 715, 178), fill=0)
    draw.rectangle((0, 0, 6, 769), fill=0)
    fade = fade.filter(ImageFilter.GaussianBlur(5))
    for i in range(6):
        fade.paste(round(255*i/6), (0, 769-i, 716, 770-i))
    canvas.paste(panel, (1084, 0), fade)

    # Keep all four parols inside the printer trim area.
    lanterns = region((3020, 85, 3802, 455), (326, 155))
    lantern_mask = Image.new("L", lanterns.size, 255)
    ImageDraw.Draw(lantern_mask).rectangle((0, 0, 325, 154), outline=0, width=3)
    canvas.paste(lanterns, (1433, 30), lantern_mask.filter(ImageFilter.GaussianBlur(3)))

    mark = region((2558, 203, 3005, 318), (526, 135)).transpose(Image.Transpose.ROTATE_90)
    red, green, blue = mark.split()
    ink = ImageChops.lighter(red.point(lambda v: (218-v)*4),
                             green.point(lambda v: (184-v)*5))
    canvas.paste(mark, (50, 129), ink)
    left, top, width, height = 206, 48, 1546, 1104
    badge = region((2308, 134, 2555, 381), (124, 124))
    circle = Image.new("L", (372, 372))
    ImageDraw.Draw(circle).ellipse((1, 1, 370, 370), fill=255)
    canvas.paste(badge, (1224, 42), circle.resize(badge.size, Image.Resampling.LANCZOS))
    frames = [(129, 118, 2254, 1605, 14), (135, 1641, 1312, 2467, 8),
              (1364, 1641, 2537, 2464, 8), (2591, 1641, 3764, 2464, 8)]
    for photo, (x0, y0, x1, y1, radius) in zip(photos, frames):
        x = left + round((x0 - 83) * width / 3722)
        y = top + round((y0 - 83) * height / 2426)
        w = round((x1 - x0) * width / 3722)
        h = round((y1 - y0) * height / 2426)
        mask = Image.new("L", (w*3, h*3))
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, w*3-1, h*3-1), radius*3, fill=255)
        canvas.paste(fit_photo(photo, (w, h), orient=True), (x, y),
                     mask.resize((w, h), Image.Resampling.LANCZOS))
    canvas.info["comment"] = b"PhotoBean-Star-ng-Pasko-full-bleed"
    return canvas




def render_style_e(photos, title="", subtitle="", design=None):
    from style_e import settings, background, artwork
    if len(photos) != 4:
        raise ValueError("Style E requires four photos.")
    cfg = settings() if design is None else design
    if cfg["background_style"] == "star-ng-pasko-bleed":
        return render_pasko(photos)
    canvas = background(cfg)
    if cfg["background_style"] == "star-ng-pasko":
        # The template has baked-in photo placeholders. Restore the continuous
        # festival artwork beneath them before placing the smaller photos.
        with Image.open(Path(__file__).with_name("pasko_feast.png")) as source:
            base = source.convert("RGB").resize(canvas.size, Image.Resampling.LANCZOS)
        base.paste(base.crop((230, 100, 420, 675)), (0, 100))
        panel = canvas.crop((1050, 0, 1800, 769))
        from PIL import ImageFilter
        blend = Image.new("L", panel.size, 255)
        draw = ImageDraw.Draw(blend)
        draw.rectangle((0, 0, 10, 768), fill=0)
        draw.rectangle((0, 742, 749, 768), fill=0)
        base.paste(panel, (1050, 0), blend.filter(ImageFilter.GaussianBlur(7)))
        canvas = base
        slots = [(51, 51, 978, 698, 16)] + [
            (51 + i * 574, 773, 550, 376, 10) for i in range(3)
        ]
        for photo, (x, y, w, h, radius) in zip(photos, slots):
            mask = Image.new("L", (w*3, h*3))
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, w*3-1, h*3-1), radius*3, fill=255)
            canvas.paste(fit_photo(photo, (w, h), orient=True), (x, y),
                         mask.resize((w, h), Image.Resampling.LANCZOS))
        canvas.info["comment"] = b"PhotoBean-Star-ng-Pasko-full-bleed"
        return canvas
    boxes = [(48, 48, 930, 660)] + [(48 + i * 576, 732, 552, 420) for i in range(3)]
    for photo, (x, y, w, h) in zip(photos, boxes):
        canvas.paste(fit_photo(photo, (w, h), orient=True), (x, y))

    panel = canvas.crop((1002, 48, 1752, 708))
    if cfg["artwork"]:
        art = artwork(cfg["artwork"])
        fit = ImageOps.fit if cfg["artwork_fit"] == "cover" else ImageOps.contain
        art = fit(art, panel.size, method=Image.Resampling.LANCZOS)
        panel.paste(art, ((750-art.width)//2, (660-art.height)//2), art)
    draw = ImageDraw.Draw(panel)
    def line(text, y, face, size):
        if not text:
            return
        for pt in range(size, 5, -1):
            font = get_font(face, pt)
            if draw.textlength(text, font=font) <= 680:
                break
        while draw.textlength(text, font=font) > 680:
            text = text[:-1]
        draw.text((375, y), text, font=font, fill=cfg["text_color"], anchor="mm")
    title = title.strip() or cfg["event_name"]
    subtitle = subtitle.strip() or cfg["subtitle"]
    line(title, 270 if subtitle else 318, design_config.EVENT_FONT, cfg["event_size"])
    line(subtitle, 382 if title else 318, design_config.SUBTITLE_FONT, cfg["subtitle_size"])
    line(cfg["bottom_text"], 590, design_config.BOTTOM_FONT, cfg["bottom_size"])
    canvas.paste(panel, (1002, 48))
    return canvas


def make_collage(photo_paths, layout="4x6", title="", subtitle=""):
    if layout == "2x6":
        from strip_layout import make_strip
        return make_strip(photo_paths)
    if layout == "style-e":
        canvas = render_style_e(photo_paths, title, subtitle)
    elif layout == "4x6":
        canvas = render_collage(photo_paths)
    else:
        raise ValueError("Unknown collage layout.")
    canvas.save(
        OUTPUT_FILE,
        "JPEG",
        quality=95,
        **({"comment": canvas.info["comment"]} if layout == "style-e" and "comment" in canvas.info else {}),
        dpi=(
            design_config.PRINT_DPI,
            design_config.PRINT_DPI
        )
    )

    print(
        f"{len(photo_paths)}-photo collage created: {OUTPUT_FILE}"
    )

    return OUTPUT_FILE
