# microscope-mcp-server

An [MCP](https://modelcontextprotocol.io) server for USB microscopes. It lets an AI
assistant grab live frames, crop and enlarge a detail, and fetch
full-resolution stills from the microscope's SD card.

The server only captures what is in view. Aiming and focusing are done by hand.

## Quick start

Requires Python 3.11 or later. Runs on Windows, Linux and macOS (macOS not
tested).

1. Install the dependencies:

   ```bash
   pip install opencv-python "mcp>=2,<3"
   ```

   Use `opencv-python-headless` on a machine without a display. `mcp` must be
   2.x: version 1.x lacks `mcp.server.mcpserver` and the server will not start.

2. Register the server with your MCP client:

   ```json
   {
     "mcpServers": {
       "microscope": {
         "command": "python",
         "args": ["/path/to/microscope-mcp-server/server.py"],
         "env": {
           "MICROSCOPE_SNAPSHOT_DIR": "/path/to/project/photos",
           "MICROSCOPE_SD_IMPORT_DIR": "/path/to/project/photos/full-res"
         }
       }
     }
   }
   ```

   The `env` block is optional; see [Output folders](#output-folders).

3. Connect the microscope and switch it to camera mode (see
   [How it works](#how-it-works)). The client starts the server itself. To test
   it by hand, run `python server.py`.

## How it works

The microscope has two USB modes. You switch between them with a button on the
microscope; software cannot switch them.

| Mode | Source | Tools |
|------|--------|-------|
| Camera (UVC) | live video, at the highest resolution the camera offers | `camera_status`, `capture_snapshot`, `capture_crop` |
| Mass storage | stills and videos on the SD card (`VMS_JPG/`, `VMS_VIDEO/`) | `camera_status`, `list_sd_captures`, `read_latest_capture` |

SD-card stills are taken with the button on the microscope. The server can read
existing stills but cannot take new ones.

## Tools

| Tool | What it does |
|------|--------------|
| `camera_status` | Reports the active mode: the live resolution, or the SD-card location. |
| `capture_snapshot(label, settle_frames, jpeg_quality)` | Captures a live frame and saves it as JPEG in the snapshot folder. |
| `capture_crop(x, y, w, h, zoom, label)` | Captures a live frame, crops it to a box in native pixel coordinates, optionally enlarges it (Lanczos), and saves it as PNG in the snapshot folder. |
| `list_sd_captures(limit)` | Lists the most recent stills and videos on the SD card. |
| `read_latest_capture(index_from_newest)` | Copies a still from the SD card to the SD import folder. |

The capture tools return a file path. The MCP client opens that file to view the
image.

## Output folders

| Environment variable | Used for | Default |
|----------------------|----------|---------|
| `MICROSCOPE_SNAPSHOT_DIR` | `capture_snapshot`, `capture_crop` | `snapshots/` next to `server.py` |
| `MICROSCOPE_SD_IMPORT_DIR` | `read_latest_capture` | `sd_imports/` next to `server.py` |

Set the variables in the client config, as in the [Quick start](#quick-start).
The server creates the folders if they do not exist, and expands `~`. The default
folders are git-ignored, so captured images are never committed.

## Platforms

| | Camera backend | SD-card search |
|---|----------------|----------------|
| Windows | DirectShow | drive letters |
| Linux | V4L2 | `/media`, `/run/media`, `/mnt`, `/Volumes` |
| macOS | OpenCV default | `/media`, `/run/media`, `/mnt`, `/Volumes` |

If the preferred backend fails, the server falls back to OpenCV's default.

## Tested hardware

| Product | USB device name | USB ID | Tested on |
|---------|-----------------|--------|-----------|
| [TOMLOV TM4K-AF](TOMLOV-TM4K-AF.md) | `VMS800S` | `2aad:6373` (camera), `2aad:6371` (mass storage) | Windows, Linux |

## License

[MIT](LICENSE) © 2026 MarcelBooms
