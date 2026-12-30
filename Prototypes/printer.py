import os
from pathlib import Path
from uuid import uuid4
import win32print
import win32ui
import win32con
import win32gui
from PIL import Image, ImageWin


# ============================================================
# PRINTER SETTINGS
# ============================================================

PRINTER_NAME = "DP-DS620"

STRIP_HOT_FOLDER = Path(r"C:\DNP\HotFolderPrint\Prints\s6x2_2")


def queue_strip_pair(image_path):
    if not STRIP_HOT_FOLDER.is_dir():
        raise RuntimeError("Open DNP Hot Folder Print and connect the DS620 to enable strip printing.")
    job = STRIP_HOT_FOLDER / f"PhotoBean-{uuid4().hex}.jpg"
    # Publish the finished JPEG in one rename so HFP never reads a partial image.
    staging = job.with_suffix(".tmp")
    try:
        with Image.open(image_path) as source:
            if source.size != (600, 1800):
                raise ValueError("Expected a 600 x 1800 Photo Bean strip.")
            strip = source.convert("RGB").transpose(Image.Transpose.ROTATE_90)
        sheet = Image.new("RGB", (1800, 1200))
        sheet.paste(strip, (0, 0))
        sheet.paste(strip, (0, 600))
        sheet.save(staging, "JPEG", quality=95, dpi=(300, 300))
        staging.rename(job)
    finally:
        staging.unlink(missing_ok=True)



# ============================================================
# PRINT POSITION ADJUSTMENT
# ============================================================
#
# Positive X = move image RIGHT
# Negative X = move image LEFT
#
# Positive Y = move image DOWN
# Negative Y = move image UP
#
# Start with these values and adjust if necessary.
#

PRINT_OFFSET_X = 0
PRINT_OFFSET_Y = 0


# ============================================================
# LIST PRINTERS
# ============================================================

def list_printers():
    printers = win32print.EnumPrinters(
        win32print.PRINTER_ENUM_LOCAL |
        win32print.PRINTER_ENUM_CONNECTIONS
    )

    print("Installed printers:")

    for printer in printers:
        print(f"  - {printer[2]}")

    print()


# ============================================================
# CHECK PRINTER
# ============================================================

def printer_exists(printer_name=None):
    printer_name = printer_name or PRINTER_NAME
    printers = win32print.EnumPrinters(
        win32print.PRINTER_ENUM_LOCAL |
        win32print.PRINTER_ENUM_CONNECTIONS
    )

    printer_names = [printer[2] for printer in printers]

    return printer_name in printer_names


# ============================================================
# PRINT IMAGE
# ============================================================

def ds620_style_e_sheet(image):
    """Keep the 300 dpi collage intact and extend only its outer artwork into the trim."""
    sheet = Image.new("RGB", (1844, 1240))
    left, top = 32, 20  # Center plus the calibrated 10 px horizontal correction.
    right, bottom = left + image.width, top + image.height
    sheet.paste(image, (left, top))
    # Sample a narrow band so the extension never duplicates photo content.
    for box, x, width in (
        ((0, 0, 8, image.height), 0, left),
        ((image.width - 8, 0, image.width, image.height), right, sheet.width - right),
    ):
        band = image.crop(box).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        sheet.paste(band.resize((width, image.height)), (x, top))
    for box, y in (
        ((0, top, sheet.width, top + 8), 0),
        ((0, bottom - 8, sheet.width, bottom), bottom),
    ):
        band = sheet.crop(box).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        sheet.paste(band.resize((sheet.width, top)), (0, y))
    return sheet


def print_file(image_path, printer_name=None, *, layout=None):
    printer_name = printer_name or PRINTER_NAME

    image_path = os.path.abspath(str(image_path))

    print()
    print("===================================")
    print("         PRINTING PHOTO")
    print("===================================")
    print()

    print(f"Printer: {printer_name}")
    print(f"Image:   {image_path}")

    # --------------------------------------------------------
    # Check image
    # --------------------------------------------------------

    if not os.path.exists(image_path):
        raise FileNotFoundError(
            f"Image file does not exist: {image_path}"
        )

    # --------------------------------------------------------
    # Check printer
    # --------------------------------------------------------

    if not printer_exists(printer_name):
        raise RuntimeError(
            f"Printer '{printer_name}' was not found."
        )

    # --------------------------------------------------------
    # Open image
    # --------------------------------------------------------

    image = Image.open(image_path)

    print(f"Image size: {image.size}")
    print(f"Image DPI:  {image.info.get('dpi')}")

    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGB")

    # --------------------------------------------------------
    # Open printer
    # --------------------------------------------------------

    printer_handle = win32print.OpenPrinter(printer_name)
    dc = None

    try:

        # ----------------------------------------------------
        # Get printer DEVMODE
        # ----------------------------------------------------

        printer_info = win32print.GetPrinter(
            printer_handle,
            2
        )

        devmode = printer_info["pDevMode"]

        # ----------------------------------------------------
        # Apply this queue's saved DEVMODE, including its DNP cutter profile.
        dc = win32ui.CreateDCFromHandle(
            win32gui.CreateDC("WINSPOOL", printer_name, devmode)
        )

        # ----------------------------------------------------
        # Get printer dimensions
        # ----------------------------------------------------

        printable_width = dc.GetDeviceCaps(
            win32con.HORZRES
        )

        printable_height = dc.GetDeviceCaps(
            win32con.VERTRES
        )

        physical_width = dc.GetDeviceCaps(
            win32con.PHYSICALWIDTH
        )

        physical_height = dc.GetDeviceCaps(
            win32con.PHYSICALHEIGHT
        )

        offset_x = dc.GetDeviceCaps(
            win32con.PHYSICALOFFSETX
        )

        offset_y = dc.GetDeviceCaps(
            win32con.PHYSICALOFFSETY
        )

        print()
        print("Printer dimensions:")
        print(
            f"  Printable area: "
            f"{printable_width} x {printable_height}"
        )

        print(
            f"  Physical size: "
            f"{physical_width} x {physical_height}"
        )

        print(
            f"  Printer offset: "
            f"{offset_x} x {offset_y}"
        )

        # ----------------------------------------------------
        # Determine orientation
        # ----------------------------------------------------

        if (image.width > image.height) != (printable_width > printable_height):

            print("Printer reports PORTRAIT.")
            print("Rotating image 90 degrees.")

            image_to_print = image.rotate(
                90,
                expand=True
            )

        else:

            print("Printer reports LANDSCAPE.")

            image_to_print = image

        # ----------------------------------------------------
        # Image dimensions
        # ----------------------------------------------------

        image_width, image_height = image_to_print.size

        # ----------------------------------------------------
        # Scale image to fit printable area
        # ----------------------------------------------------

        scale_x = printable_width / image_width
        scale_y = printable_height / image_height

        scale = min(scale_x, scale_y)

        new_width = int(image_width * scale)
        new_height = int(image_height * scale)

        # ----------------------------------------------------
        # Center image
        # ----------------------------------------------------

        x = (
            printable_width - new_width
        ) // 2

        y = (
            printable_height - new_height
        ) // 2

        # ----------------------------------------------------
        # MANUAL POSITION ADJUSTMENT
        # ----------------------------------------------------

        x += PRINT_OFFSET_X
        y += PRINT_OFFSET_Y

        # DS620 landscape 6x4 proof had a thinner left border.
        if (layout == "style-e" and printer_name == "DP-DS620"
                and (printable_width, printable_height) == (1844, 1240)
                and image.size == (1800, 1200)):
            if image.info.get("comment") == b"PhotoBean-Star-ng-Pasko-full-bleed":
                image_to_print = ds620_style_e_sheet(image)
                new_width, new_height = image_to_print.size
                x = y = 0
            else:
                x += 10
            print("Style E DS620 horizontal correction +10 px")

        # ----------------------------------------------------
        # Display final position
        # ----------------------------------------------------

        print()
        print("Final print position:")
        print(f"  X:      {x}")
        print(f"  Y:      {y}")
        print(f"  Width:  {new_width}")
        print(f"  Height: {new_height}")

        print()
        print(
            f"Manual adjustment: "
            f"X={PRINT_OFFSET_X}, "
            f"Y={PRINT_OFFSET_Y}"
        )

        # ----------------------------------------------------
        # Start print
        # ----------------------------------------------------

        dc.StartDoc(
            os.path.basename(image_path)
        )

        dc.StartPage()

        # ----------------------------------------------------
        # Draw image
        # ----------------------------------------------------

        dib = ImageWin.Dib(image_to_print)

        dib.draw(
            dc.GetHandleOutput(),
            (
                x,
                y,
                x + new_width,
                y + new_height
            )
        )

        # ----------------------------------------------------
        # Finish
        # ----------------------------------------------------

        dc.EndPage()
        dc.EndDoc()

        print()
        print("Print job sent successfully.")
        print()

    finally:
        if dc is not None:
            dc.DeleteDC()
        win32print.ClosePrinter(printer_handle)


# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":

    print("===================================")
    print(f"      {PRINTER_NAME}")
    print("          PRINTER TEST")
    print("===================================")
    print()

    list_printers()

    if printer_exists():

        print(f"Printer found: {PRINTER_NAME}")
        print()

        test_image = (
            r"C:\Photobooth\Photos\photobooth_collage.jpg"
        )

        if os.path.exists(test_image):

            print_file(test_image)

        else:

            print("Test image not found:")
            print(test_image)

    else:

        print(f"Printer NOT found: {PRINTER_NAME}")
