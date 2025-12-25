import win32gui

def enum_window_callback(hwnd, windows):
    if win32gui.IsWindowVisible(hwnd):
        length = win32gui.GetWindowTextLength(hwnd)
        if length > 0:
            title = win32gui.GetWindowText(hwnd)
            windows.append((hwnd, title))

def list_open_windows():
    windows = []
    win32gui.EnumWindows(enum_window_callback, windows)
    return windows

if __name__ == "__main__":
    wins = list_open_windows()
    print(f"Found {len(wins)} visible windows:")
    for hwnd, title in wins:
        print(f"[{hwnd}] {title}")
