import argparse
import time
import sys
import threading
import ctypes
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1) # PROCESS_SYSTEM_DPI_AWARE
except Exception:
    ctypes.windll.user32.SetProcessDPIAware()

from window_enum import list_open_windows
from capture import WindowRecorder

def select_window():
    windows = list_open_windows()
    if not windows:
        print("No visible windows found.")
        return None, None
        
    print("\nSelect a window to record:")
    for i, (hwnd, title) in enumerate(windows):
        print(f"{i}: [{hwnd}] {title}")
        
    try:
        selection = input("\nEnter index or HWND: ")
        if selection.isdigit():
            idx = int(selection)
            # Check if it's an index
            if 0 <= idx < len(windows):
                return windows[idx]
            # Check if it's a HWND
            for h, t in windows:
                if h == idx:
                    return h, t
    except ValueError:
        pass
        
    print("Invalid selection.")
    return None, None

from gui import RecorderGUI

def main():
    parser = argparse.ArgumentParser(description="Background Screen Recorder")
    parser.add_argument("--hwnd", type=int, help="Window Handle ID to record")
    parser.add_argument("--output", type=str, default="output.mp4", help="Output file name")
    parser.add_argument("--list", action="store_true", help="List windows and exit")
    parser.add_argument("--gui", action="store_true", help="Launch Graphical User Interface")
    
    args = parser.parse_args()
    
    if args.list:
        windows = list_open_windows()
        for hwnd, title in windows:
            print(f"[{hwnd}] {title}")
        return

    # Default to GUI if no hwnd specified and not listing
    if args.gui or (args.hwnd is None and len(sys.argv) == 1):
        print("Launching GUI...")
        app = RecorderGUI()
        app.mainloop()
        return

    hwnd = args.hwnd
    title = "Unknown"
    
    if hwnd is None:
        hwnd, title = select_window()
        
    if hwnd is None:
        return

    print(f"Starting recording for window: {title} ({hwnd})")
    print("Press Ctrl+C to stop.")
    
    recorder = WindowRecorder(hwnd, args.output)
    
    try:
        recorder.start()
        while True:
            time.sleep(1)
            if not recorder.thread.is_alive():
                print("Recorder thread stopped unexpectedly.")
                break
    except KeyboardInterrupt:
        print("\nStopping recording...")
    finally:
        recorder.stop()
        print(f"Saved to {args.output}")

if __name__ == "__main__":
    main()
