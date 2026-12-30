"""Saved Style E print design, separate from collage and strip settings."""
import base64
import io
import json
from tempfile import NamedTemporaryFile
from pathlib import Path
from PIL import Image
import design_config
import strip_layout

SETTINGS_FILE = design_config.DESIGN_FOLDER / "style_e_settings.json"


def settings():
    if SETTINGS_FILE.exists():
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    return dict(event_name=design_config.EVENT_NAME or "PhotoBean",
                subtitle=design_config.EVENT_SUBTITLE, bottom_text=design_config.BOTTOM_TEXT,
                event_size=78, subtitle_size=38, bottom_size=28,
                text_color="#ffffff", background_color="#101010",
                background_style="solid", gradient_start="#152133", gradient_end="#82536b",
                gradient_direction="diagonal", artwork_fit="contain", artwork="")


def artwork(data):
    if not isinstance(data, str) or len(data) > 5000000 or not data.startswith("data:image/png;base64,"):
        raise ValueError("Choose a smaller PNG or JPG image.")
    with Image.open(io.BytesIO(base64.b64decode(data.split(",", 1)[1], validate=True))) as im:
        if im.format != "PNG" or max(im.size) > 1800:
            raise ValueError("Artwork exceeds the panel resolution.")
        return im.convert("RGBA")


def validate(data):
    if isinstance(data, dict) and data.get("background_style") in ("star-ng-pasko", "star-ng-pasko-bleed"):
        clean = strip_layout.validate(dict(data, background_style="solid"))
        clean["background_style"] = data["background_style"]
    else:
        clean = strip_layout.validate(data)
    if clean.get("background_style") not in ("solid", "gradient", "star-ng-pasko", "star-ng-pasko-bleed"):
        raise ValueError("Choose a solid or gradient background.")
    for key in ("event_name", "subtitle", "bottom_text"):
        if key in clean:
            clean[key] = " ".join(clean[key].splitlines()).strip()
    clean["artwork"] = data.get("artwork", "")
    if clean["artwork"] != "":
        artwork(clean["artwork"])
    if clean.keys() != settings().keys():
        raise ValueError("Incomplete Style E design.")
    return clean


def background(cfg):
    if cfg["background_style"] == "star-ng-pasko":
        with Image.open(Path(__file__).with_name("star_ng_pasko_6x4.png")) as source:
            return source.crop((120, 120, 5505, 3630)).convert("RGB").resize(
                (1800, 1200), Image.Resampling.LANCZOS
            )
    if cfg["background_style"] == "solid":
        return Image.new("RGB", (1800, 1200), cfg["background_color"])
    return strip_layout.create_strip_background(cfg).resize((1800, 1200), Image.Resampling.BILINEAR)


def save(cfg):
    with NamedTemporaryFile("w", dir=SETTINGS_FILE.parent, delete=False, encoding="utf-8") as tmp:
        json.dump(cfg, tmp)
    Path(tmp.name).replace(SETTINGS_FILE)
