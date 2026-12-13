import os
import shutil
import string
import sys
import time
from pathlib import Path

import cv2
from mcp.server.mcpserver import MCPServer

__version__ = "0.1.0"

mcp = MCPServer("microscope", version=__version__)

CAMERA_INDEX = 0


def _output_dir(env_var: str, default_name: str) -> Path:
    """Output folder from an environment variable, else a folder next to server.py."""
    value = os.environ.get(env_var, "").strip()
    path = Path(value).expanduser() if value else Path(__file__).parent / default_name
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


SNAPSHOT_DIR = _output_dir("MICROSCOPE_SNAPSHOT_DIR", "snapshots")
SD_IMPORT_DIR = _output_dir("MICROSCOPE_SD_IMPORT_DIR", "sd_imports")

MAX_RES_CANDIDATES = [(3264, 2448), (2592, 1944), (1920, 1080), (1600, 1200), (1280, 720)]

# The VMS800S has a physical button that toggles it between two USB personalities:
# - UVC camera (what the capture_*/camera_status tools below use, live but capped
#   at 1920x1080 for this unit)
# - USB mass storage, exposing an internal SD card with VMS_JPG/VMS_VIDEO folders
#   holding full-sensor-resolution stills (9600x5400 on this unit) taken by
#   pressing the same button. Neither personality is software-switchable here.


def _find_sd_card() -> Path | None:
    # Windows: the SD card shows up as a drive letter (e.g. E:\VMS_JPG).
    if sys.platform == "win32":
        for letter in string.ascii_uppercase:
            candidate = Path(f"{letter}:/VMS_JPG")
            if candidate.is_dir():
                return candidate.parent
        return None
    # Linux/macOS: removable media mounts under one of these roots, usually one
    # or two levels deep (e.g. /media/<user>/<label>/VMS_JPG, /Volumes/<label>/VMS_JPG).
    for base in ("/media", "/run/media", "/mnt", "/Volumes"):
        root = Path(base)
        if not root.is_dir():
            continue
        for pattern in ("VMS_JPG", "*/VMS_JPG", "*/*/VMS_JPG"):
            for match in root.glob(pattern):
                if match.is_dir():
                    return match.parent
    return None


def _camera_backend() -> int:
    if sys.platform == "win32":
        return cv2.CAP_DSHOW          # DirectShow
    if sys.platform.startswith("linux"):
        return cv2.CAP_V4L2           # Video4Linux2
    return cv2.CAP_ANY                # macOS / other: let OpenCV choose


def _open_camera(width: int | None = None, height: int | None = None):
    cap = cv2.VideoCapture(CAMERA_INDEX, _camera_backend())
    if not cap.isOpened():
        # fall back to OpenCV's default backend before giving up
        cap.release()
        cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_ANY)
    if not cap.isOpened():
        raise RuntimeError(
            f"Could not open camera index {CAMERA_INDEX}. If the VMS800S's on-device "
            "button was pressed, it may have switched to USB mass-storage mode "
            "(SD card) instead of UVC camera mode -- try list_sd_captures/"
            "read_latest_capture instead, or ask the user to toggle the device's "
            "mode button back to camera mode."
        )
    if width and height:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    else:
        for w, h in MAX_RES_CANDIDATES:
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
            aw = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
            ah = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
            if aw > 0 and ah > 0:
                break
    return cap


@mcp.tool()
def capture_snapshot(label: str = "snapshot", settle_frames: int = 8, jpeg_quality: int = 98) -> str:
    """Capture a still frame from the USB microscope (VMS800S) at its maximum
    supported resolution. The scope must already be physically aimed/focused by the
    user; this tool cannot pan, zoom or move it. Discards a few frames first to let
    auto-exposure/focus settle. Saves a timestamped JPEG in the snapshot folder
    and returns its path -- read that file to view it.
    """
    cap = _open_camera()
    try:
        for _ in range(settle_frames):
            cap.read()
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError("Frame capture failed")
        ts = time.strftime("%Y%m%d-%H%M%S")
        safe_label = "".join(c if c.isalnum() or c in "-_" else "_" for c in label)
        path = SNAPSHOT_DIR / f"{ts}_{safe_label}.jpg"
        cv2.imwrite(str(path), frame, [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality])
        h, w = frame.shape[:2]
        return f"{path} ({w}x{h})"
    finally:
        cap.release()


@mcp.tool()
def capture_crop(x: int, y: int, w: int, h: int, zoom: float = 1.0, label: str = "crop") -> str:
    """Capture a frame from the microscope, then crop to the pixel box
    (x, y, w, h) measured in the camera's native resolution (check with
    capture_snapshot first to know the frame size), and optionally upscale
    the crop by `zoom` (e.g. 2.0) using Lanczos resampling for a closer look
    at a detail already within the current field of view. Does not move the
    physical microscope. Saves a PNG in the snapshot folder and returns
    the path -- read that file to view it.
    """
    cap = _open_camera()
    try:
        for _ in range(8):
            cap.read()
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError("Frame capture failed")
        fh, fw = frame.shape[:2]
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(fw, x + w), min(fh, y + h)
        if x1 <= x0 or y1 <= y0:
            raise ValueError(f"Empty crop box after clamping to frame {fw}x{fh}")
        crop = frame[y0:y1, x0:x1]
        if zoom and zoom != 1.0:
            crop = cv2.resize(crop, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_LANCZOS4)
        ts = time.strftime("%Y%m%d-%H%M%S")
        safe_label = "".join(c if c.isalnum() or c in "-_" else "_" for c in label)
        path = SNAPSHOT_DIR / f"{ts}_{safe_label}.png"
        cv2.imwrite(str(path), crop)
        ch, cw = crop.shape[:2]
        return f"{path} ({cw}x{ch})"
    finally:
        cap.release()


@mcp.tool()
def camera_status() -> str:
    """Check which USB personality the VMS800S currently presents: live UVC
    camera (reports resolution) or USB mass storage / SD card (reports the
    drive and suggests list_sd_captures instead).
    """
    try:
        cap = _open_camera()
    except RuntimeError:
        sd = _find_sd_card()
        if sd:
            return (
                f"Camera not available: the VMS800S is currently in USB "
                f"mass-storage mode, SD card mounted at {sd}. Use "
                f"list_sd_captures / read_latest_capture to get full-resolution "
                f"stills, or ask the user to press the device's mode button to "
                f"switch back to camera mode for live framing."
            )
        return "Camera not available and no VMS_JPG folder found on any drive -- check the USB connection."
    try:
        w = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
        h = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
        ok, frame = cap.read()
        return (
            f"UVC camera mode: index {CAMERA_INDEX}, live resolution {int(w)}x{int(h)}, "
            f"read_ok={ok}. Note: standalone captures on the SD card (read_latest_capture) "
            f"are much higher resolution than this live feed."
        )
    finally:
        cap.release()


@mcp.tool()
def list_sd_captures(limit: int = 10) -> str:
    """List the most recent photos (and videos) stored on the VMS800S's
    internal SD card, newest first, with timestamp and file size. Requires
    the device to currently be in USB mass-storage mode (see camera_status).
    These are full-sensor-resolution stills taken by pressing the physical
    button on the microscope -- far sharper than the live UVC feed.
    """
    sd = _find_sd_card()
    if sd is None:
        return "No SD card found -- device is probably in UVC camera mode right now, not mass storage. Check camera_status."
    files = []
    for sub in ("VMS_JPG", "VMS_VIDEO"):
        d = sd / sub
        if d.is_dir():
            files.extend(d.iterdir())
    files = [f for f in files if f.is_file()]
    files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    if not files:
        return f"SD card found at {sd} but no files in VMS_JPG/VMS_VIDEO."
    lines = [f"SD card: {sd}"]
    for f in files[:limit]:
        ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(f.stat().st_mtime))
        lines.append(f"  {f.name}  ({f.stat().st_size/1e6:.1f} MB, {ts})")
    return "\n".join(lines)


@mcp.tool()
def read_latest_capture(index_from_newest: int = 0) -> str:
    """Fetch a full-resolution still from the VMS800S's internal SD card
    (typically ~9600x5400 on this unit, vs 1920x1080 for the live UVC feed).
    Requires the device to be in USB mass-storage mode (see camera_status) and
    a photo to already have been taken using the physical button on the scope
    -- this tool cannot trigger a capture itself, only retrieve one already on
    the card. index_from_newest=0 is the most recent photo, 1 the one before
    that, etc. Copies the file into the SD import folder and returns its
    path -- read that file to view it. Files are 10-15 MB -- prefer this only
    when the extra resolution actually matters, e.g. to check a detail too
    fine for the live feed.
    """
    sd = _find_sd_card()
    if sd is None:
        raise RuntimeError("No SD card found -- device is probably in UVC camera mode right now. Check camera_status.")
    jpgs = sorted((sd / "VMS_JPG").glob("*.JPG"), key=lambda f: f.stat().st_mtime, reverse=True)
    if not jpgs:
        raise RuntimeError(f"No JPGs found in {sd / 'VMS_JPG'}")
    if index_from_newest >= len(jpgs):
        raise ValueError(f"Only {len(jpgs)} photos on the card, index_from_newest={index_from_newest} is out of range")
    src = jpgs[index_from_newest]
    dst = SD_IMPORT_DIR / src.name
    shutil.copy2(src, dst)
    return str(dst)


if __name__ == "__main__":
    mcp.run()
