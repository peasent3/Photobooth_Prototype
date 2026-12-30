from flask import (
    Flask,
    render_template,
    jsonify,
    Response,
    send_file,
    request
)

import atexit
import csv
import shutil
import subprocess
import tempfile
from threading import Lock
from concurrent.futures import ThreadPoolExecutor
import json
import time
import uuid
from pathlib import Path

from PIL import Image

from camera import A7CII
from collage import make_collage
from printer import print_file, queue_strip_pair
from cloud_storage import upload_session

import design_config
from tablet import Tablet


# ============================================================
# FLASK APPLICATION
# ============================================================

app = Flask(__name__)
tablet = Tablet(app)

# Allow large full-canvas background/design uploads (50 MB).
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024


# ============================================================
# CAMERA / SESSION STATE
# ============================================================

camera = A7CII()
atexit.register(camera.disconnect)

session_active = False

session_photos = []

latest_collage = None
DEFAULT_LAYOUT = "style-e"
session_layout = DEFAULT_LAYOUT
session_caption = ("", "")
session_qr_enabled = False
latest_layout = "4x6"
collage_lock = Lock()
MAX_PRINT_COPIES = 99

# Contains information returned by cloud_storage.py
# after a successful upload.
latest_cloud_session = None
gallery_job = None
gallery_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="gallery")


def upload_gallery(job, photos, snapshot):
    global latest_cloud_session, gallery_job
    gallery = None
    try:
        with snapshot:
            gallery = upload_session(photo_paths=photos, collage_path=Path(snapshot.name) / "collage.jpg")
    except Exception as error:
        app.logger.warning("Gallery upload failed: %s", error)
    with collage_lock:
        if gallery_job == job:
            latest_cloud_session = dict(gallery, job=job) if gallery else None
            gallery_job = None


def queue_gallery(photos, collage):
    snapshot = tempfile.TemporaryDirectory()
    job = uuid.uuid4().hex
    try:
        shutil.copyfile(collage, Path(snapshot.name) / "collage.jpg")
        gallery_worker.submit(upload_gallery, job, photos, snapshot)
    except Exception:
        snapshot.cleanup()
        raise
    return job


# ============================================================
# DESIGN STORAGE
# ============================================================

DESIGN_FOLDER = design_config.DESIGN_FOLDER

DESIGN_LAYOUT_FILE = (
    design_config.DESIGN_LAYOUT_FILE
)

DESIGN_FOLDER.mkdir(
    parents=True,
    exist_ok=True
)

ALLOWED_DESIGN_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png"
}

BACKGROUND_IMAGE_PATH = (
    DESIGN_FOLDER
    / "collage_background.png"
)

DESIGN_SETTINGS_FILE = (
    DESIGN_FOLDER
    / "design_settings.json"
)

design_config.BACKGROUND_IMAGE = (
    BACKGROUND_IMAGE_PATH
)


# ============================================================
# COLOR HELPERS
# ============================================================

def rgb_to_hex(rgb):

    return "#{:02x}{:02x}{:02x}".format(
        rgb[0],
        rgb[1],
        rgb[2]
    )


def hex_to_rgb(hex_color):

    hex_color = str(
        hex_color
    ).lstrip("#")

    if len(hex_color) != 6:

        raise ValueError(
            "Invalid color."
        )

    return (
        int(hex_color[0:2], 16),
        int(hex_color[2:4], 16),
        int(hex_color[4:6], 16)
    )


# ============================================================
# LOAD DESIGN LAYOUT
# ============================================================

def load_design_layout():

    if not DESIGN_LAYOUT_FILE.exists():

        design_config.DESIGN_ELEMENTS = []

        return

    try:

        with DESIGN_LAYOUT_FILE.open(
            "r",
            encoding="utf-8"
        ) as file:

            data = json.load(
                file
            )

        if isinstance(
            data,
            list
        ):

            design_config.DESIGN_ELEMENTS = (
                data
            )

        else:

            design_config.DESIGN_ELEMENTS = []

    except Exception as error:

        print(
            f"Could not load design layout: "
            f"{error}"
        )

        design_config.DESIGN_ELEMENTS = []


# ============================================================
# SAVE DESIGN LAYOUT
# ============================================================

def save_design_layout():

    with DESIGN_LAYOUT_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            design_config.DESIGN_ELEMENTS,
            file,
            indent=4
        )


# ============================================================
# LOAD SAVED DESIGN SETTINGS
# ============================================================

def load_saved_settings():

    if not DESIGN_SETTINGS_FILE.exists():
        return

    try:

        data = json.loads(
            DESIGN_SETTINGS_FILE.read_text(
                encoding="utf-8"
            )
        )

        if "event_name" in data:

            design_config.EVENT_NAME = str(
                data["event_name"]
            )

        if "event_subtitle" in data:

            design_config.EVENT_SUBTITLE = str(
                data["event_subtitle"]
            )

        if "bottom_text" in data:

            design_config.BOTTOM_TEXT = str(
                data["bottom_text"]
            )

        if "background_color" in data:

            design_config.GRAPHIC_BACKGROUND = (
                hex_to_rgb(
                    data[
                        "background_color"
                    ]
                )
            )

        if "event_text_color" in data:

            design_config.EVENT_TEXT_COLOR = (
                hex_to_rgb(
                    data[
                        "event_text_color"
                    ]
                )
            )

        if "subtitle_text_color" in data:

            design_config.SUBTITLE_TEXT_COLOR = (
                hex_to_rgb(
                    data[
                        "subtitle_text_color"
                    ]
                )
            )

        if "bottom_text_color" in data:

            design_config.BOTTOM_TEXT_COLOR = (
                hex_to_rgb(
                    data[
                        "bottom_text_color"
                    ]
                )
            )

        if "event_font_size" in data:

            design_config.EVENT_FONT_SIZE_PERCENT = (
                float(
                    data[
                        "event_font_size"
                    ]
                )
            )

        if "subtitle_font_size" in data:

            design_config.SUBTITLE_FONT_SIZE_PERCENT = (
                float(
                    data[
                        "subtitle_font_size"
                    ]
                )
            )

        if "bottom_font_size" in data:

            design_config.BOTTOM_FONT_SIZE_PERCENT = (
                float(
                    data[
                        "bottom_font_size"
                    ]
                )
            )

        if "collage_background_style" in data:

            design_config.COLLAGE_BACKGROUND_STYLE = (
                str(
                    data[
                        "collage_background_style"
                    ]
                )
            )

        if "collage_background_color" in data:

            design_config.COLLAGE_BACKGROUND_COLOR = (
                hex_to_rgb(
                    data[
                        "collage_background_color"
                    ]
                )
            )

        if "collage_gradient_start" in data:

            design_config.COLLAGE_GRADIENT_START = (
                hex_to_rgb(
                    data[
                        "collage_gradient_start"
                    ]
                )
            )

        if "collage_gradient_end" in data:

            design_config.COLLAGE_GRADIENT_END = (
                hex_to_rgb(
                    data[
                        "collage_gradient_end"
                    ]
                )
            )

        if "collage_gradient_direction" in data:

            design_config.COLLAGE_GRADIENT_DIRECTION = (
                str(
                    data[
                        "collage_gradient_direction"
                    ]
                )
            )

    except Exception as error:

        print(
            "Could not load saved "
            f"design settings: {error}"
        )


# ============================================================
# LOAD DESIGN FILES ON STARTUP
# ============================================================

load_design_layout()

load_saved_settings()

# Layout previews and the independent strip design studio.
from layout_routes import layouts
app.register_blueprint(layouts)


# ============================================================
# JSON ERROR FOR OVERSIZED UPLOADS
# ============================================================

@app.errorhandler(413)
def upload_too_large(error):

    return jsonify({

        "success": False,

        "message":
            "The image is too large. "
            "Please use an image smaller "
            "than 50 MB."

    }), 413


# ============================================================
# HOME PAGE
# ============================================================

@app.route("/")
def index():

    return render_template(
        "index.html", max_print_copies=MAX_PRINT_COPIES, is_tablet=not tablet.local()
    )


# ============================================================
# DESIGN STUDIO PAGE
# ============================================================

@app.route("/design")
def design():

    return render_template(
        "design.html", collage_margin=design_config.MARGIN,
        collage_left_margin=design_config.LEFT_MARGIN, collage_gap=design_config.GAP
    )


# ============================================================
# GET DESIGN CONFIGURATION
# ============================================================

@app.route("/design-config")
def get_design_config():

    return jsonify({

        "event_name":
            design_config.EVENT_NAME,

        "event_subtitle":
            design_config.EVENT_SUBTITLE,

        "bottom_text":
            design_config.BOTTOM_TEXT,

        "background_color":
            rgb_to_hex(
                design_config.GRAPHIC_BACKGROUND
            ),

        "event_text_color":
            rgb_to_hex(
                design_config.EVENT_TEXT_COLOR
            ),

        "subtitle_text_color":
            rgb_to_hex(
                design_config.SUBTITLE_TEXT_COLOR
            ),

        "bottom_text_color":
            rgb_to_hex(
                design_config.BOTTOM_TEXT_COLOR
            ),

        "event_font_size":
            design_config.EVENT_FONT_SIZE_PERCENT,

        "subtitle_font_size":
            design_config.SUBTITLE_FONT_SIZE_PERCENT,

        "bottom_font_size":
            design_config.BOTTOM_FONT_SIZE_PERCENT,

        "collage_background_style":
            design_config.COLLAGE_BACKGROUND_STYLE,

        "collage_background_color":
            rgb_to_hex(
                design_config.COLLAGE_BACKGROUND_COLOR
            ),

        "collage_gradient_start":
            rgb_to_hex(
                design_config.COLLAGE_GRADIENT_START
            ),

        "collage_gradient_end":
            rgb_to_hex(
                design_config.COLLAGE_GRADIENT_END
            ),

        "collage_gradient_direction":
            design_config.COLLAGE_GRADIENT_DIRECTION,

        "background_image_exists":
            BACKGROUND_IMAGE_PATH.exists(),

        "background_image_url":
            (
                "/background-image"
                if BACKGROUND_IMAGE_PATH.exists()
                else None
            ),

        "design_elements":
            design_config.DESIGN_ELEMENTS,

        "canvas_width":
            design_config.CANVAS_WIDTH,

        "canvas_height":
            design_config.CANVAS_HEIGHT,

        "margin":
            design_config.MARGIN,
        "left_margin": design_config.LEFT_MARGIN,

        "gap":
            design_config.GAP
    })


# ============================================================
# UPLOAD FULL-CANVAS BACKGROUND
# ============================================================

@app.route(
    "/upload-background",
    methods=["POST"]
)
@app.route(
    "/upload-background-image",
    methods=["POST"]
)
def upload_background():

    try:

        image_file = request.files.get(
            "background"
        )

        if (
            image_file is None
            or image_file.filename == ""
        ):

            return jsonify({

                "success": False,

                "message":
                    "Choose a background "
                    "image first."

            }), 400

        extension = Path(
            image_file.filename
        ).suffix.lower()

        if extension not in (
            ALLOWED_DESIGN_EXTENSIONS
        ):

            return jsonify({

                "success": False,

                "message":
                    "Only PNG, JPG and JPEG "
                    "images are allowed."

            }), 400

        # Normalize every background to PNG.

        image_file.stream.seek(
            0
        )

        with Image.open(
            image_file.stream
        ) as image:

            image.convert(
                "RGB"
            ).save(
                BACKGROUND_IMAGE_PATH,
                "PNG"
            )

        design_config.BACKGROUND_IMAGE = (
            BACKGROUND_IMAGE_PATH
        )

        design_config.COLLAGE_BACKGROUND_STYLE = (
            "image"
        )

        return jsonify({

            "success": True,

            "message":
                "Full-canvas background uploaded.",

            "url":
                "/background-image"
        })

    except Exception as error:

        print(
            f"Background upload error: "
            f"{error}"
        )

        return jsonify({

            "success": False,

            "message":
                str(error)

        }), 500


# ============================================================
# SERVE BACKGROUND IMAGE
# ============================================================

@app.route("/background-image")
def background_image():

    if not BACKGROUND_IMAGE_PATH.exists():

        return "", 404

    return send_file(
        BACKGROUND_IMAGE_PATH,
        mimetype="image/png"
    )


# ============================================================
# DELETE BACKGROUND IMAGE
# ============================================================

@app.route(
    "/delete-background",
    methods=["POST"]
)
def delete_background():

    try:

        if BACKGROUND_IMAGE_PATH.exists():

            BACKGROUND_IMAGE_PATH.unlink()

        if (
            design_config.COLLAGE_BACKGROUND_STYLE
            == "image"
        ):

            design_config.COLLAGE_BACKGROUND_STYLE = (
                "solid"
            )

        return jsonify({

            "success": True,

            "message":
                "Background image removed."
        })

    except Exception as error:

        return jsonify({

            "success": False,

            "message":
                str(error)

        }), 500


# ============================================================
# UPLOAD DESIGN IMAGE
# ============================================================

@app.route(
    "/upload-design",
    methods=["POST"]
)
def upload_design():

    try:

        if "image" not in request.files:

            return jsonify({

                "success": False,

                "message":
                    "No image was selected."

            }), 400

        image_file = request.files[
            "image"
        ]

        if image_file.filename == "":

            return jsonify({

                "success": False,

                "message":
                    "No image was selected."

            }), 400

        original_name = Path(
            image_file.filename
        ).name

        extension = Path(
            original_name
        ).suffix.lower()

        if extension not in (
            ALLOWED_DESIGN_EXTENSIONS
        ):

            return jsonify({

                "success": False,

                "message":
                    "Only JPG, JPEG and PNG "
                    "images are allowed."

            }), 400

        element_id = (
            uuid.uuid4().hex[:12]
        )

        filename = (
            f"design_{element_id}"
            f"{extension}"
        )

        save_path = (
            DESIGN_FOLDER
            / filename
        )

        image_file.save(
            save_path
        )

        next_z = 1

        if design_config.DESIGN_ELEMENTS:

            next_z = (
                max(
                    int(
                        item.get(
                            "z_index",
                            0
                        )
                    )
                    for item
                    in design_config.DESIGN_ELEMENTS
                )
                + 1
            )

        element = {

            "id":
                element_id,

            "filename":
                filename,

            "original_name":
                original_name,

            "x":
                0.08,

            "y":
                0.08,

            "width":
                0.20,

            "height":
                0.20,

            "rotation":
                0,

            "z_index":
                next_z
        }

        design_config.DESIGN_ELEMENTS.append(
            element
        )

        save_design_layout()

        print(
            "Design element uploaded: "
            f"{save_path}"
        )

        return jsonify({

            "success": True,

            "message":
                "Design image uploaded.",

            "element":
                element
        })

    except Exception as error:

        print(
            f"Design upload error: {error}"
        )

        return jsonify({

            "success": False,

            "message":
                str(error)

        }), 500


# ============================================================
# SERVE DESIGN IMAGE
# ============================================================

@app.route(
    "/design-image/<filename>"
)
def design_image(filename):

    safe_name = Path(
        filename
    ).name

    image_path = (
        DESIGN_FOLDER
        / safe_name
    )

    if not image_path.exists():

        return "", 404

    extension = (
        image_path.suffix.lower()
    )

    if extension == ".png":

        mimetype = (
            "image/png"
        )

    else:

        mimetype = (
            "image/jpeg"
        )

    return send_file(
        image_path,
        mimetype=mimetype
    )


# ============================================================
# DELETE DESIGN IMAGE
# ============================================================

@app.route(
    "/delete-design/<element_id>",
    methods=["POST"]
)
def delete_design(element_id):

    try:

        element = next(
            (
                item
                for item
                in design_config.DESIGN_ELEMENTS
                if item.get("id")
                == element_id
            ),
            None
        )

        if element is None:

            return jsonify({

                "success": False,

                "message":
                    "Design element not found."

            }), 404

        filename = Path(
            str(
                element.get(
                    "filename",
                    ""
                )
            )
        ).name

        design_config.DESIGN_ELEMENTS.remove(
            element
        )

        save_design_layout()

        if filename:

            image_path = (
                DESIGN_FOLDER
                / filename
            )

            if image_path.exists():

                image_path.unlink()

        return jsonify({

            "success": True,

            "message":
                "Design element deleted."
        })

    except Exception as error:

        print(
            f"Delete design error: {error}"
        )

        return jsonify({

            "success": False,

            "message":
                str(error)

        }), 500


# ============================================================
# SAVE DESIGN ELEMENTS
# ============================================================

@app.route(
    "/save-design-elements",
    methods=["POST"]
)
def save_design_elements():

    try:

        data = request.get_json(
            silent=True
        ) or {}

        elements = data.get(
            "design_elements"
        )

        if not isinstance(
            elements,
            list
        ):

            return jsonify({

                "success": False,

                "message":
                    "Invalid design element data."

            }), 400

        existing_files = {

            item.get("id"):
                Path(
                    str(
                        item.get(
                            "filename",
                            ""
                        )
                    )
                ).name

            for item
            in design_config.DESIGN_ELEMENTS
        }

        cleaned = []

        for index, element in enumerate(
            elements
        ):

            element_id = str(
                element.get(
                    "id",
                    ""
                )
            ).strip()

            if not element_id:
                continue

            filename = (
                existing_files.get(
                    element_id
                )
            )

            if not filename:
                continue

            x = float(
                element.get(
                    "x",
                    0
                )
            )

            y = float(
                element.get(
                    "y",
                    0
                )
            )

            width = float(
                element.get(
                    "width",
                    0.20
                )
            )

            height = float(
                element.get(
                    "height",
                    0.20
                )
            )

            rotation = float(
                element.get(
                    "rotation",
                    0
                )
            )

            width = max(
                0.02,
                min(
                    1.0,
                    width
                )
            )

            height = max(
                0.02,
                min(
                    1.0,
                    height
                )
            )

            x = max(
                0.0,
                min(
                    1.0 - width,
                    x
                )
            )

            y = max(
                0.0,
                min(
                    1.0 - height,
                    y
                )
            )

            original_name = str(
                element.get(
                    "original_name",
                    filename
                )
            )

            cleaned.append({

                "id":
                    element_id,

                "filename":
                    filename,

                "original_name":
                    original_name,

                "x":
                    x,

                "y":
                    y,

                "width":
                    width,

                "height":
                    height,

                "rotation":
                    rotation % 360,

                "z_index":
                    index
            })

        design_config.DESIGN_ELEMENTS = (
            cleaned
        )

        save_design_layout()

        return jsonify({

            "success": True,

            "message":
                "Design elements saved."
        })

    except Exception as error:

        print(
            "Design element save error: "
            f"{error}"
        )

        return jsonify({

            "success": False,

            "message":
                str(error)

        }), 500


# ============================================================
# SAVE DESIGN SETTINGS
# ============================================================

@app.route(
    "/save-design",
    methods=["POST"]
)
def save_design():

    try:

        data = request.get_json(
            silent=True
        )

        if not data:

            return jsonify({

                "success": False,

                "message":
                    "No design data received."

            }), 400

        # ----------------------------------------------------
        # EVENT TEXT
        # ----------------------------------------------------

        if "event_name" in data:

            design_config.EVENT_NAME = str(
                data["event_name"]
            )

        if "event_subtitle" in data:

            design_config.EVENT_SUBTITLE = str(
                data["event_subtitle"]
            )

        if "bottom_text" in data:

            design_config.BOTTOM_TEXT = str(
                data["bottom_text"]
            )

        # ----------------------------------------------------
        # COLORS
        # ----------------------------------------------------

        if "background_color" in data:

            design_config.GRAPHIC_BACKGROUND = (
                hex_to_rgb(
                    data[
                        "background_color"
                    ]
                )
            )

        if "event_text_color" in data:

            design_config.EVENT_TEXT_COLOR = (
                hex_to_rgb(
                    data[
                        "event_text_color"
                    ]
                )
            )

        if "subtitle_text_color" in data:

            design_config.SUBTITLE_TEXT_COLOR = (
                hex_to_rgb(
                    data[
                        "subtitle_text_color"
                    ]
                )
            )

        if "bottom_text_color" in data:

            design_config.BOTTOM_TEXT_COLOR = (
                hex_to_rgb(
                    data[
                        "bottom_text_color"
                    ]
                )
            )

        # ----------------------------------------------------
        # FONT SIZES
        # ----------------------------------------------------

        if "event_font_size" in data:

            design_config.EVENT_FONT_SIZE_PERCENT = (
                float(
                    data[
                        "event_font_size"
                    ]
                )
            )

        if "subtitle_font_size" in data:

            design_config.SUBTITLE_FONT_SIZE_PERCENT = (
                float(
                    data[
                        "subtitle_font_size"
                    ]
                )
            )

        if "bottom_font_size" in data:

            design_config.BOTTOM_FONT_SIZE_PERCENT = (
                float(
                    data[
                        "bottom_font_size"
                    ]
                )
            )

        # ----------------------------------------------------
        # BACKGROUND STYLE
        # ----------------------------------------------------

        if "collage_background_style" in data:

            style = str(
                data[
                    "collage_background_style"
                ]
            ).lower()

            if style not in (
                "solid",
                "gradient",
                "image"
            ):

                raise ValueError(
                    "Invalid collage "
                    "background style."
                )

            design_config.COLLAGE_BACKGROUND_STYLE = (
                style
            )

        # ----------------------------------------------------
        # SOLID BACKGROUND
        # ----------------------------------------------------

        if "collage_background_color" in data:

            design_config.COLLAGE_BACKGROUND_COLOR = (
                hex_to_rgb(
                    data[
                        "collage_background_color"
                    ]
                )
            )

        # ----------------------------------------------------
        # GRADIENT
        # ----------------------------------------------------

        if "collage_gradient_start" in data:

            design_config.COLLAGE_GRADIENT_START = (
                hex_to_rgb(
                    data[
                        "collage_gradient_start"
                    ]
                )
            )

        if "collage_gradient_end" in data:

            design_config.COLLAGE_GRADIENT_END = (
                hex_to_rgb(
                    data[
                        "collage_gradient_end"
                    ]
                )
            )

        if "collage_gradient_direction" in data:

            direction = str(
                data[
                    "collage_gradient_direction"
                ]
            ).lower()

            if direction not in (
                "horizontal",
                "vertical",
                "diagonal"
            ):

                raise ValueError(
                    "Invalid gradient direction."
                )

            design_config.COLLAGE_GRADIENT_DIRECTION = (
                direction
            )

        # ----------------------------------------------------
        # PERSIST SETTINGS
        # ----------------------------------------------------

        DESIGN_SETTINGS_FILE.write_text(
            json.dumps(
                data,
                indent=4
            ),
            encoding="utf-8"
        )

        return jsonify({

            "success": True,

            "message":
                "Design settings saved."
        })

    except Exception as error:

        print(
            f"Design save error: {error}"
        )

        return jsonify({

            "success": False,

            "message":
                str(error)

        }), 500


# ============================================================
# CAMERA - CONNECT
# ============================================================

@app.route(
    "/connect",
    methods=["POST"]
)
def connect_camera():

    try:

        camera.connect()

        camera.start_liveview()

        return jsonify({

            "success": True,

            "message":
                "Camera connected successfully."
        })

    except Exception as error:

        print(
            f"Camera connection error: "
            f"{error}"
        )

        return jsonify({

            "success": False,

            "message":
                str(error)

        }), 500


# ============================================================
# CAMERA - DISCONNECT
# ============================================================

@app.route(
    "/disconnect",
    methods=["POST"]
)
def disconnect_camera():

    try:

        camera.disconnect()

        return jsonify({

            "success": True,

            "message":
                "Camera disconnected."
        })

    except Exception as error:

        print(
            f"Camera disconnect error: "
            f"{error}"
        )

        return jsonify({

            "success": False,

            "message":
                str(error)

        }), 500


# ============================================================
# LIVE VIEW
# ============================================================

@app.route("/liveview/status")
def liveview_status():
    return jsonify(camera.preview_status())


@app.route("/liveview")
def liveview():
    active = request.args.get("mode") == "session"
    viewer = tablet.viewer()

    def generate():

        frame_number = 0
        last_sent = time.monotonic()
        while tablet.authorized(viewer):
            result = camera.wait_for_frame(frame_number, active)
            if not tablet.authorized(viewer):
                return
            if result is None:
                if not camera.liveview_running or time.monotonic() - last_sent >= 8:
                    return
                continue
            frame_number, frame = result
            last_sent = time.monotonic()
            yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                   + str(len(frame)).encode() + b"\r\n\r\n" + frame + b"\r\n")

    return Response(
        generate(),
        mimetype=(
            "multipart/x-mixed-replace; "
            "boundary=frame"
        )
    )


# ============================================================
# START PHOTO SESSION
# ============================================================

@app.route(
    "/start-session",
    methods=["POST"]
)
def start_session():
    global session_layout, session_qr_enabled, latest_collage, session_caption
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict) or data.get("layout", DEFAULT_LAYOUT) not in ("4x6", "2x6", "style-e"):
        return jsonify(success=False, message="Choose a valid layout."), 400
    qr_enabled = data.get("qr_enabled", False)
    if not isinstance(qr_enabled, bool):
        return jsonify(success=False, message="QR sharing must be true or false."), 400
    global session_active, session_photos, latest_cloud_session, gallery_job
    with collage_lock:
        session_caption = (str(data.get("title", ""))[:48], str(data.get("subtitle", ""))[:64])
        session_qr_enabled = qr_enabled
        session_layout = data.get("layout", DEFAULT_LAYOUT)
        latest_collage = None
        session_active = True
        session_photos = []
        latest_cloud_session = None
        gallery_job = None

    return jsonify({

        "success": True,

        "message":
            "Session started."
    })


# ============================================================
# TAKE PHOTO
# ============================================================

@app.route(
    "/take-photo",
    methods=["POST"]
)
def take_photo():

    global session_photos

    try:

        filepath = (
            camera.take_picture()
        )

        if session_active:

            session_photos.append(
                filepath
            )

        print(
            "Photo added to session: "
            f"{filepath}"
        )

        print(
            "Session photo count: "
            f"{len(session_photos)}"
        )

        return jsonify({

            "success": True,

            "message":
                "Photo taken successfully.",

            "filename":
                filepath.name,

            "photo_number":
                len(session_photos)
        })

    except Exception as error:

        print(
            f"Photo error: {error}"
        )

        return jsonify({

            "success": False,

            "message":
                str(error)

        }), 500


# ============================================================
# CREATE COLLAGE + DIGITAL GALLERY
# ============================================================

@app.route(
    "/make-collage",
    methods=["POST"]
)
def make_collage_route():

    global latest_collage, latest_layout
    global latest_cloud_session, gallery_job
    global session_active

    # --------------------------------------------------------
    # CHECK THE SELECTED LAYOUT
    # --------------------------------------------------------

    required = 4 if session_layout == "style-e" else 3
    if len(session_photos) != required:

        return jsonify({

            "success": False,

            "message":
                f"Need exactly {required} photos."

        }), 400

    try:

        # ----------------------------------------------------
        # CREATE LOCAL COLLAGE
        # ----------------------------------------------------

        with collage_lock:
            photos = list(session_photos)
            layout = session_layout
            latest_collage = Path(make_collage(photos, layout=layout, title=session_caption[0], subtitle=session_caption[1]))
            latest_layout = layout
            session_active = False
            latest_cloud_session = None
            gallery_job = None
            result = {
                "success": True,
                "layout": layout,
                "path": str(latest_collage),
                "qr_enabled": session_qr_enabled,
                "cloud_available": False,
            }
            if session_qr_enabled:
                try:
                    gallery_job = queue_gallery(photos, latest_collage)
                    result["gallery_job"] = gallery_job
                except Exception as error:
                    app.logger.warning("Could not queue gallery: %s", error)
        return jsonify(result)

    except Exception as error:

        session_active = False

        print()
        print(
            f"Collage error: {error}"
        )

        return jsonify({

            "success": False,

            "message":
                str(error)

        }), 500


# ============================================================
# DIGITAL GALLERY STATUS
# ============================================================

@app.route("/gallery-status")
def gallery_status():
    with collage_lock:
        gallery = latest_cloud_session or {}
        job = gallery_job
        if request.args.get("job") and request.args["job"] != (job or gallery.get("job")):
            return jsonify(available=False, pending=False, gallery_url=None, session_id=None)
        return jsonify(available=bool(gallery), pending=job is not None,
                       gallery_url=gallery.get("gallery_url"), session_id=gallery.get("session_id"))


# ============================================================
# COLLAGE STATUS
# ============================================================

@app.route("/collage-status")
def collage_status():

    ready = (

        latest_collage is not None

        and latest_collage.exists()
    )

    return jsonify({

        "ready":
            ready,

        "cloud_available":
            (
                latest_cloud_session
                is not None
            )
    })


# ============================================================
# COLLAGE IMAGE
# ============================================================

@app.route("/collage-image")
def collage_image():

    if latest_collage is None:

        return "", 404

    if not latest_collage.exists():

        return "", 404

    return send_file(
        latest_collage,
        mimetype="image/jpeg"
    )


# ============================================================
# PREVIEW LAST COLLAGE
# ============================================================

@app.route(
    "/preview-last-collage"
)
def preview_last_collage():

    if latest_collage is None:

        return jsonify({

            "success": False,

            "message":
                "No collage has been "
                "created yet."

        }), 404

    if not latest_collage.exists():

        return jsonify({

            "success": False,

            "message":
                "The last collage file "
                "no longer exists."

        }), 404

    gallery = latest_cloud_session
    response_data = {

        "success":
            True,

        "filename":
            latest_collage.name,

        "cloud_available":
            (
                gallery
                is not None
            )
    }

    if gallery:

        response_data[
            "gallery_url"
        ] = (
            gallery[
                "gallery_url"
            ]
        )

        response_data[
            "session_id"
        ] = (
            gallery[
                "session_id"
            ]
        )

    return jsonify(
        response_data
    )


# ============================================================
# PRINT COLLAGE
# ============================================================

@app.route(
    "/print-collage",
    methods=["POST"]
)
def print_collage():

    data = request.get_json(silent=True) if request.get_data() else {}
    if not isinstance(data, dict):
        return jsonify(success=False, message="Expected a JSON object."), 400
    copies = data.get("copies", 1)
    if type(copies) is not int or not 1 <= copies <= MAX_PRINT_COPIES:
        return jsonify(success=False, message=f"Enter a whole number from 1 to {MAX_PRINT_COPIES}."), 400

    queued = 0
    try:
        with tempfile.TemporaryDirectory() as folder:
            with collage_lock:
                if latest_collage is None:
                    return jsonify(success=False, message="There is no collage to print."), 400
                if not latest_collage.is_file():
                    return jsonify(success=False, message="The collage file could not be found."), 404
                layout = latest_layout
                image = Path(folder) / latest_collage.name
                shutil.copyfile(latest_collage, image)

            if layout == "2x6":
                for _ in range(copies):
                    queue_strip_pair(image)
                    queued += 1
                message = f"Queued {copies * 2} strips."
            else:
                from layout_routes import printer_settings
                printer_name = printer_settings()["4x6"]
                if not printer_name:
                    raise RuntimeError("Choose a 4x6 printer queue in the Strip Design Studio.")
                for _ in range(copies):
                    print_file(image, printer_name=printer_name, layout=layout)
                    queued += 1
                message = f"Queued {copies} collage print" + ("." if copies == 1 else "s.")
        return jsonify(success=True, queued=queued, message=message)
    except Exception as error:
        app.logger.warning("Print submission failed after %s copies: %s", queued, error)
        message = f"{queued} of {copies} copies confirmed queued. Check the queue before retrying. {error}"
        return jsonify(success=False, queued=queued, message=message), 500


# ============================================================
# START SERVER
# ============================================================

def open_hot_folder_print():
    executable = Path(r"C:\DNP\HotFolderPrint\HotFolderPrint.exe")
    try:
        processes = subprocess.run(
            ["tasklist.exe", "/FI", f"IMAGENAME eq {executable.name}", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, errors="replace", check=True,
            timeout=10, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if any(row and row[0].casefold() == executable.name.casefold()
               for row in csv.reader(processes.stdout.splitlines())):
            return
        subprocess.Popen([str(executable)], cwd=executable.parent)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"Could not start DNP Hot Folder Print automatically: {error}")


if __name__ == "__main__":
    open_hot_folder_print()

    print()

    print(
        "=========================================="
    )

    print(
        "          PHOTOBOOTH WEB SERVER"
    )

    print(
        "=========================================="
    )

    print()

    print(
        "Main Photobooth:"
    )

    print(
        "http://localhost:5000"
    )

    print()

    print(
        "Design Studio:"
    )

    print(
        "http://localhost:5000/design"
    )

    print()

    print(
        "Cloud Gallery:"
    )

    print(
        "https://photobean-gallery."
        "stillmotionarch.workers.dev"
    )

    print()

    print(
        "=========================================="
    )

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
        threaded=True
    )
