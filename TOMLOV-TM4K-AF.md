# TOMLOV TM4K-AF

Notes on the TOMLOV TM4K-AF, the microscope this server was developed and tested
with. Everything here is specific to this device. For how the MCP server works,
see the [README](README.md).

Statements are marked **verified** (measured on the device) or **assumption**
(inferred, not proven).

## Identification

The scope does not report its retail name over USB.

| Mode | USB ID | Name reported |
|------|--------|---------------|
| UVC camera | `2aad:6373` | `VMS800S` (vendor "RaySmartTech") |
| Mass storage | `2aad:6371` | `VMS800S` |

Other microscopes that report the same USB name may work with this server, but
none have been tested.

## USB modes

- After connecting, the screen shows *"USB MSDC (Press OK switch to UVC)"*. The
  scope starts as mass storage. **OK** switches to UVC camera mode and back. Each
  switch re-enumerates the device. (verified)
- The mode cannot be switched from software. (verified)
- The manual says only Power and OK work while connected. In practice the focus
  buttons (P1, P2, MF, AF) still move the lens. (verified)
- The SD card contains `VMS_JPG/` and `VMS_VIDEO/`. Stills are 9600×5400 JPEG,
  about 15 MB each. (verified)
- On Linux, `vfat` reads FAT timestamps as UTC, so file times can be off by the
  local UTC offset. File names carry the correct time. Sorting is unaffected.
  (verified)

## Focus

- After power-up or connecting over USB, the lens goes to preset **P1**. This
  is normal and happens on every OS. (verified)
- **AF** is one-shot: it focuses once and then switches to MF. (verified)
- Focus cannot be read or set over USB. Focus is always done on the scope
  itself. (verified)

## Camera mode (UVC)

### Video formats

| Format | Resolution | Frame rate |
|--------|------------|------------|
| MJPEG | 1920×1080, 1280×720 | 30 / 15 fps |
| H.264 | 1920×1080, 3840×2160 | 30 / 15 fps |

- The server uses MJPEG 1920×1080. On Windows (DirectShow) this ran at about
  20 fps. (verified)
- H.264 3840×2160 works (Windows, Media Foundation), but is visibly softer than
  MJPEG 1080p and ran at about 6 fps. (verified) Probably upscaled or heavily
  compressed. (assumption)
- On Linux, libjpeg prints `Corrupt JPEG data: … extraneous bytes before marker`
  for every MJPEG frame. This is harmless; the frames decode correctly.
  (verified)

### Controls

The camera supports these UVC controls. (verified)

| Unit | Control | Range | Default |
|------|---------|-------|---------|
| Camera | Auto-exposure mode | manual, aperture priority | auto |
| Camera | Exposure time | 1–2500 (×100 µs) | 156 |
| Camera | Zoom (digital) | 100–400 (1.0–4.0×) | 100 |
| Camera | Pan / tilt (digital) | ±36000 arcsec, step 3600 | 0 |
| Processing | Brightness | 0–255 | 128 |
| Processing | Contrast | 0–255 | 32 |
| Processing | Gain | 2048–32767 | |
| Processing | Hue | ±18000 | |
| Processing | Saturation | 0–127 | 64 |
| Processing | Sharpness | 0–32767 | 0 |
| Processing | Power-line frequency | 50 / 60 Hz | 60 Hz |
| Processing | White balance | 2800–6500 K, auto | auto |

Focus, iris, gamma and backlight compensation are not supported.

### Still images

The UVC still-image function does not produce usable images: the result is
garbled. (verified) The server therefore does not use it. Full-resolution
stills are only available from the SD card.

### Audio

The scope also has a USB microphone (UAC1, 48 kHz mono, 16-bit). The server does
not use it.

## Tested on

- **Linux** (Debian 13, aarch64): all five tools, including over the MCP stdio
  protocol. (verified)
- **Windows 11**: live capture through OpenCV/DirectShow. (verified)
