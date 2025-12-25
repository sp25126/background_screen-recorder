# Background Screen Recorder (v2.0)

A powerful, modern background screen recorder that captures specific application windows using WGC and PrintWindow fallbacks.

## New Features
- **Modern GUI**: Sleek, dark-themed interface for easy window selection.
- **System Audio**: Records internal application audio alongside video.
- **Global Hotkeys**: Use `Ctrl+Shift+R` to start/stop recording globally.
- **Quality Settings**: Configurable FPS (15, 24, 30, 60).
- **Auto-Muxing**: Automatically combines audio and video using FFmpeg.

## Requirements
- Windows 10/11
- Python 3.8+
- [FFmpeg](https://ffmpeg.org/) (installed and in PATH for audio support)
- Requirements: `pip install -r requirements.txt`

## Usage
Run the main script to launch the GUI:
```bash
python main.py
```
Or use command line arguments:
```bash
python main.py --hwnd <HWND> --output my_vid.mp4 --gui
```

## Shortcuts
- `Ctrl + Shift + R`: Start or Stop recording.

## Status
Optimized for background recording. Supports both WGC (high performance) and legacy PrintWindow (high compatibility) methods.
