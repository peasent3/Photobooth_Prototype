"""Preview and design endpoints which never capture, upload galleries or print."""
import io
import json
from pathlib import Path
from flask import Blueprint, jsonify, render_template, request, send_file, redirect
from PIL import Image
import design_config
import strip_layout
from collage import render_collage, render_style_e
import printer

layouts = Blueprint("layouts", __name__)
PRINTER_SETTINGS = design_config.DESIGN_FOLDER / "printer_layouts.json"


def printer_settings():
    result = {"4x6": printer.PRINTER_NAME, "2x6": ""}
    if PRINTER_SETTINGS.exists():
        result.update(json.loads(PRINTER_SETTINGS.read_text(encoding="utf-8")))
    return result


def image_response(image):
    image.thumbnail((900, 900))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    buffer.seek(0)
    response = send_file(buffer, mimetype="image/png")
    response.headers["Cache-Control"] = "no-store"
    return response


@layouts.get("/style-e-caption-mode")
def style_e_caption_mode():
    import style_e
    return jsonify(editable=style_e.settings()["background_style"] not in ("star-ng-pasko", "star-ng-pasko-bleed"))


@layouts.get("/layout-preview/<layout>")
def layout_preview(layout):
    if layout == "style-e":
        return image_response(render_style_e(
            strip_layout.sample_photos(4), request.args.get("title", "")[:48],
            request.args.get("subtitle", "")[:64]))
    if layout not in ("4x6", "2x6"):
        return jsonify(success=False, message="Unknown layout."), 404
    photos = strip_layout.sample_photos()
    image = strip_layout.render_strip(photos) if layout == "2x6" else render_collage(photos)
    return image_response(image)


@layouts.get("/design-strip")
def design_strip():
    return redirect("/design?layout=2x6")


@layouts.route("/strip-design", methods=["GET", "POST"])
def strip_design():
    try:
        if request.method == "GET":
            return jsonify(settings=strip_layout.settings(), artwork_exists=strip_layout.ARTWORK_FILE.exists())
        clean = strip_layout.validate(request.get_json())
        cfg = strip_layout.settings()
        cfg.update(clean)
        strip_layout.SETTINGS_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        return jsonify(success=True, message="Strip design saved.")
    except (ValueError, TypeError) as error:
        return jsonify(success=False, message=str(error)), 400


@layouts.post("/strip-preview")
def strip_preview():
    try:
        draft = strip_layout.validate(request.get_json())
        return image_response(strip_layout.render_strip(strip_layout.sample_photos(), draft))
    except (ValueError, TypeError) as error:
        return jsonify(success=False, message=str(error)), 400


@layouts.route("/strip-artwork", methods=["POST", "DELETE"])
def strip_artwork():
    if request.method == "DELETE":
        strip_layout.ARTWORK_FILE.unlink(missing_ok=True)
        return jsonify(success=True)
    try:
        upload = request.files.get("image")
        if not upload or Path(upload.filename).suffix.lower() not in (".png", ".jpg", ".jpeg"):
            raise ValueError("Choose a PNG or JPG artwork image.")
        with Image.open(upload.stream) as source:
            image = source.convert("RGBA")
            image.thumbnail((2400, 1800))
            image.save(strip_layout.ARTWORK_FILE, "PNG")
        return jsonify(success=True)
    except (ValueError, OSError) as error:
        return jsonify(success=False, message=str(error)), 400


@layouts.route("/layout-printers", methods=["GET", "POST"])
def layout_printers():
    import win32print
    names = [item[2] for item in win32print.EnumPrinters(6)]
    if request.method == "GET":
        return jsonify(printers=names, selected=printer_settings())
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or data.get("4x6") not in names + [""]:
        return jsonify(success=False, message="Choose an installed 4x6 printer queue."), 400
    PRINTER_SETTINGS.write_text(json.dumps({"4x6": data["4x6"]}, indent=2), encoding="utf-8")
    return jsonify(success=True)

@layouts.route("/style-e-design", methods=["GET", "POST"])
@layouts.post("/style-e-preview")
def style_e_design():
    import style_e
    if request.method == "GET":
        response = jsonify(settings=style_e.settings())
        response.headers["Cache-Control"] = "no-store"
        return response
    try:
        cfg = style_e.validate(request.get_json())
        if request.path == "/style-e-preview":
            return image_response(render_style_e(strip_layout.sample_photos(4), design=cfg))
        style_e.save(cfg)
        return jsonify(success=True)
    except (ValueError, TypeError, OSError, Image.DecompressionBombError) as error:
        return jsonify(success=False, message=str(error)), 400
