import customtkinter as ctk
from tkinter import filedialog
import threading
import time
import os
import keyboard
from window_enum import list_open_windows
from capture import WindowRecorder

class RecorderGUI(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Background Screen Recorder")
        self.geometry("800x600")
        self.minsize(500, 400)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.recorder = None
        self.recording_thread = None
        self.is_recording = False
        self.start_time = 0

        # Register Global Hotkeys
        try:
            keyboard.add_hotkey('ctrl+shift+r', self.toggle_recording)
        except Exception as e:
            print(f"Failed to register hotkeys: {e}")

        # --- Main Layout Configuration ---
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Create a main scrollable container to support small windows/scrolling
        self.main_scroll = ctk.CTkScrollableFrame(self)
        self.main_scroll.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        self.main_scroll.grid_columnconfigure(0, weight=1)
        
        # Header
        self.header_label = ctk.CTkLabel(self.main_scroll, text="Background Screen Recorder", font=ctk.CTkFont(size=24, weight="bold"))
        self.header_label.grid(row=0, column=0, padx=20, pady=(20, 10))

        # Window List Section
        self.list_frame = ctk.CTkFrame(self.main_scroll)
        self.list_frame.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        
        # Make list frame responsive
        self.list_frame.grid_columnconfigure(0, weight=1)
        self.list_frame.grid_rowconfigure(1, weight=1)

        self.list_label = ctk.CTkLabel(self.list_frame, text="Select a window to record:", font=ctk.CTkFont(size=14))
        self.list_label.grid(row=0, column=0, padx=10, pady=(10, 5), sticky="w")

        # Inner scrollable frame for the list itself (nested scrolling behavior)
        # Note: Nested scrollable frames in CTk can sometimes be tricky. 
        # Ideally, we want the window list to expand if there's space, but scroll if needed.
        self.window_listbox = ctk.CTkScrollableFrame(self.list_frame, height=200) 
        self.window_listbox.grid(row=1, column=0, padx=10, pady=5, sticky="nsew")
        self.window_listbox.grid_columnconfigure(0, weight=1) # Buttons inside expand

        self.refresh_button = ctk.CTkButton(self.list_frame, text="Refresh List", command=self.refresh_windows)
        self.refresh_button.grid(row=2, column=0, padx=10, pady=10, sticky="ew")

        # Controls Section (Responsive Grid)
        self.controls_frame = ctk.CTkFrame(self.main_scroll)
        self.controls_frame.grid(row=2, column=0, padx=20, pady=(10, 20), sticky="ew")
        
        # Configure Columns for controls to share width evenly or adapt
        self.controls_frame.grid_columnconfigure((0, 1, 2, 3), weight=1) # Status, Timer, Audio, Start

        self.status_label = ctk.CTkLabel(self.controls_frame, text="Status: Ready", font=ctk.CTkFont(size=12))
        self.status_label.grid(row=0, column=0, padx=10, pady=10, sticky="w")

        self.timer_label = ctk.CTkLabel(self.controls_frame, text="00:00:00", font=ctk.CTkFont(size=16, family="Courier"))
        self.timer_label.grid(row=0, column=1, padx=10, pady=10)

        self.start_button = ctk.CTkButton(self.controls_frame, text="Start Recording", command=self.toggle_recording, fg_color="green", hover_color="#006400")
        self.start_button.grid(row=0, column=2, columnspan=2, padx=10, pady=10, sticky="ew")

        # Detailed Settings Section (Row 2 of controls frame or separate frame?)
        # Let's use a separate container inside controls_frame for better flow
        self.settings_subframe = ctk.CTkFrame(self.controls_frame, fg_color="transparent")
        self.settings_subframe.grid(row=1, column=0, columnspan=4, sticky="ew", padx=5)
        self.settings_subframe.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.audio_var = ctk.BooleanVar(value=True)
        self.audio_checkbox = ctk.CTkCheckBox(self.settings_subframe, text="Audio", variable=self.audio_var)
        self.audio_checkbox.grid(row=0, column=0, padx=5, pady=5)
        
        self.fps_label = ctk.CTkLabel(self.settings_subframe, text="FPS:")
        self.fps_label.grid(row=0, column=1, padx=5, pady=5, sticky="e")
        
        self.fps_var = ctk.StringVar(value="30")
        self.fps_dropdown = ctk.CTkOptionMenu(self.settings_subframe, values=["15", "24", "30", "60"], variable=self.fps_var, width=70)
        self.fps_dropdown.grid(row=0, column=2, padx=5, pady=5, sticky="w")
        
        # Row 3: Advanced Options (Save/Subtitles)
        self.options_frame = ctk.CTkFrame(self.main_scroll)
        self.options_frame.grid(row=3, column=0, padx=20, pady=(0, 20), sticky="ew")
        self.options_frame.grid_columnconfigure(1, weight=1) # Path label expands

        self.save_label = ctk.CTkLabel(self.options_frame, text="Save Folder:")
        self.save_label.grid(row=0, column=0, padx=10, pady=10)
        
        self.save_path_var = ctk.StringVar(value=os.getcwd())
        self.path_entry = ctk.CTkEntry(self.options_frame, textvariable=self.save_path_var, placeholder_text="Paste folder path here...")
        self.path_entry.grid(row=0, column=1, padx=5, pady=10, sticky="ew")

        self.subtitle_var = ctk.BooleanVar(value=False)
        self.subtitle_checkbox = ctk.CTkCheckBox(self.options_frame, text="Gen Subtitles", variable=self.subtitle_var)
        self.subtitle_checkbox.grid(row=0, column=2, padx=10, pady=10)

        # Footer / Shortcuts
        self.hotkey_label = ctk.CTkLabel(self.main_scroll, text="Shortcut: Ctrl+Shift+R to Start/Stop", font=ctk.CTkFont(size=12, slant="italic"))
        self.hotkey_label.grid(row=4, column=0, padx=20, pady=(0, 20))

        self.windows_data = []
        self.selected_hwnd = None
        self.selected_button = None

        self.refresh_windows()

    def refresh_windows(self):
        # Clear current list
        for widget in self.window_listbox.winfo_children():
            widget.destroy()

        self.windows_data = list_open_windows()
        for i, (hwnd, title) in enumerate(self.windows_data):
            # Buttons now expand to fill width (sticky="ew")
            btn = ctk.CTkButton(self.window_listbox, text=f"[{hwnd}] {title}", 
                                anchor="w", fg_color="transparent", text_color=("gray10", "gray90"),
                                hover_color=("gray70", "gray30"),
                                command=lambda h=hwnd, t=title, b=i: self.select_window(h, t, b))
            btn.grid(row=i, column=0, sticky="ew", padx=5, pady=2)
            
    def select_window(self, hwnd, title, index):
        self.selected_hwnd = hwnd
        self.status_label.configure(text=f"Selected: {title[:15]}...")
        
        # Highlight selection
        for i, btn in enumerate(self.window_listbox.winfo_children()):
            if i == index:
                btn.configure(fg_color=("gray80", "gray25"))
            else:
                btn.configure(fg_color="transparent")

    def toggle_recording(self):
        if not self.is_recording:
            if not self.selected_hwnd:
                self.status_label.configure(text="Error: Select a window first!")
                return
            self.start_recording()
        else:
            self.stop_recording()

    def start_recording(self):
        self.is_recording = True
        self.start_button.configure(text="Stop Recording", fg_color="red", hover_color="#8B0000")
        self.refresh_button.configure(state="disabled")
        self.path_entry.configure(state="disabled")
        self.start_time = time.time()
        
        filename = f"recording_{int(self.start_time)}.mp4"
        output_path = os.path.join(self.save_path_var.get(), filename)
        
        self.recorder = WindowRecorder(
            self.selected_hwnd, 
            output_path, 
            record_audio=self.audio_var.get(),
            fps=int(self.fps_var.get()),
            gen_subtitles=self.subtitle_var.get()
        )
        
        # Start recorder in a separate thread
        self.recording_thread = threading.Thread(target=self.recorder.start, daemon=True)
        self.recorder.start() 
        
        self.status_label.configure(text="Status: Recording...")
        self.update_timer()

    def stop_recording(self):
        self.is_recording = False
        self.start_button.configure(text="Start Recording", fg_color="green", hover_color="#006400")
        self.refresh_button.configure(state="normal")
        self.path_entry.configure(state="normal")
        
        if self.recorder:
            self.status_label.configure(text="Status: Saving...")
            threading.Thread(target=self._stop_recorder_thread).start()

    def _stop_recorder_thread(self):
        self.recorder.stop()
        self.status_label.configure(text="Status: Saved!")
        # Schedule GUI update on main thread if needed, but CTk handles simple configures generally well.
        # Ideally, use .after for safety.
        # self.after(0, lambda: self.status_label.configure(text="Status: Saved!"))

    def update_timer(self):
        if self.is_recording:
            elapsed = int(time.time() - self.start_time)
            mins, secs = divmod(elapsed, 60)
            hours, mins = divmod(mins, 60)
            self.timer_label.configure(text=f"{hours:02d}:{mins:02d}:{secs:02d}")
            self.after(1000, self.update_timer)

if __name__ == "__main__":
    app = RecorderGUI()
    app.mainloop()
