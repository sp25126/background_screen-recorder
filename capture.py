import cv2
import numpy as np
import time
import threading
import asyncio
import ctypes
from ctypes import wintypes
import sys
import os

try:
    import win32gui
    import win32ui
    import win32con
    import win32api
except ImportError:
    print("pywin32 not found.")

# Try imports for WGC
try:
    from winsdk.windows.graphics.capture import GraphicsCaptureItem, GraphicsCaptureSession, Direct3D11CaptureFramePool
    from winsdk.windows.graphics.directx.direct3d11 import CreateDirect3D11DeviceFromDXGIDevice
    from winsdk.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat, BitmapAlphaMode
    import winsdk.windows.graphics.directx.direct3d11 as win_d3d11
    winsdk_available = True
except ImportError:
    winsdk_available = False

import d3d11_interop

import speech_recognition as sr
import subprocess
from audio_recorder import AudioRecorder

class WindowRecorder:
    def __init__(self, hwnd, output_file="output.mp4", record_audio=True, fps=24, gen_subtitles=False):
        self.hwnd = hwnd
        self.output_file = output_file
        self.temp_video = "temp_video.mp4"
        self.temp_audio = "temp_audio.wav"
        self.record_audio = record_audio
        self.fps = fps
        self.gen_subtitles = gen_subtitles
        self.running = False
        self.thread = None
        self.wgc_failed = False
        self.loop = None
        self.audio_recorder = None
        
    def start(self):
        self.running = True
        if self.record_audio:
            self.audio_recorder = AudioRecorder(self.temp_audio)
            self.audio_recorder.start()
            
        self.thread = threading.Thread(target=self._run_loop_in_thread)
        self.thread.start()

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join()
        
        if self.audio_recorder:
            self.audio_recorder.stop()
            self._mux_audio_video()
            
            if self.gen_subtitles and self.record_audio:
                self._generate_subtitles()

    def _generate_subtitles(self):
        if not os.path.exists(self.output_file):
            return
            
        print("Generating subtitles...")
        recognizer = sr.Recognizer()
        
        # We need a wav file for speech_recognition. 
        # temp_audio.wav might still exist or we might need to extract it if muxing deleted it.
        # WindowRecorder._mux_audio_video deletes temp_audio. Let's fix that or re-extract.
        # Actually, let's just modify _mux_audio_video to NOT delete if we need it, 
        # OR just re-convert from the final output (more robust).
        
        wav_for_transcription = "temp_transcribe.wav"
        try:
             # Extract audio for transcription
            cmd = ['ffmpeg', '-y', '-i', self.output_file, '-ac', '1', '-ar', '16000', wav_for_transcription]
            subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            
            with sr.AudioFile(wav_for_transcription) as source:
                audio = recognizer.record(source)
            
            # Use Google Web Speech API (Free, decent quality)
            text = recognizer.recognize_google(audio)
            
            # Simple SRT formatting (Just one big chunk for now as this is basic)
            # For real subtitles we'd need timestamps, which simple recognize_google doesn't give easily per word.
            # But this is a "subtitle option", providing a transcript is better than nothing.
            
            srt_content = f"1\n00:00:00,000 --> 00:05:00,000\n{text}\n"
            
            srt_file = os.path.splitext(self.output_file)[0] + ".srt"
            with open(srt_file, "w") as f:
                f.write(srt_content)
                
            print(f"Subtitles saved to {srt_file}")
            
        except sr.UnknownValueError:
            print("Speech Recognition could not understand audio")
        except sr.RequestError as e:
            print(f"Could not request results from Google Speech Recognition service; {e}")
        except Exception as e:
            print(f"Subtitle generation failed: {e}")
        finally:
            if os.path.exists(wav_for_transcription):
                os.remove(wav_for_transcription)

    def _mux_audio_video(self):
        if not self.record_audio or not os.path.exists(self.temp_audio):
            # If video was recorded to self.output_file directly, renaming might be needed
            # but currently video is saved to self.output_file in _fallback_loop.
            # I should change WindowRecorder to save video to temp_video if audio is enabled.
            return

        print("Muxing audio and video...")
        try:
            # Re-wrap with ffmpeg to combine
            cmd = [
                'ffmpeg', '-y',
                '-i', self.temp_video,
                '-i', self.temp_audio,
                '-c:v', 'copy',
                '-c:a', 'aac',
                '-strict', 'experimental',
                self.output_file
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            
            # Cleanup temp files
            if os.path.exists(self.temp_video): os.remove(self.temp_video)
            if os.path.exists(self.temp_audio): os.remove(self.temp_audio)
            print(f"Successfully saved to {self.output_file}")
        except Exception as e:
            print(f"Muxing failed: {e}")
            # Fallback: rename temp video to output if muxing fails
            if os.path.exists(self.temp_video):
                if os.path.exists(self.output_file): os.remove(self.output_file)
                os.rename(self.temp_video, self.output_file)

    def _run_loop_in_thread(self):
        # Initialize COM for this thread (Required for WGC/WinRT)
        try:
            ctypes.windll.ole32.CoInitializeEx(0, 2) # COINIT_APARTMENTTHREADED = 2
        except Exception:
            pass 

        # Optimized strategy: Try WGC first. If it fails, degrade to PrintWindow.
        if winsdk_available:
            try:
                self.loop = asyncio.new_event_loop()
                asyncio.set_event_loop(self.loop)
                self.loop.run_until_complete(self._capture_loop())
                self.loop.close()
            except Exception as e:
                print(f"WGC Capture failed/crashed: {e}")
                self.wgc_failed = True
        else:
            self.wgc_failed = True
            
        if self.wgc_failed and self.running:
            print("Falling back to PrintWindow capture method...")
            self._fallback_loop()
        
        # Uninitialize COM
        try:
             ctypes.windll.ole32.CoUninitialize()
        except:
             pass

    async def _capture_loop(self):
        try:
            # Create Native Device
            native_device, context = d3d11_interop.create_d3d11_device()
            
            # Attempt to create WinRT device (this is the fragile part)
            create_device_func = ctypes.windll.d3d11.CreateDirect3D11DeviceFromDXGIDevice
            create_device_func.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
            create_device_func.restype = ctypes.c_long
            
            inspectable_ptr = ctypes.c_void_p()
            hr = create_device_func(native_device, ctypes.byref(inspectable_ptr))
            
            if hr != 0:
                print(f"Failed to create WinRT device. HR: {hex(hr)}")
                # Potentially native_device isn't IDXGIDevice.
                self.wgc_failed = True
                return

            print("WGC Device creation via Interop not fully supported in pure Python script.")
            raise RuntimeError("WGC Interop incomplete")

        except Exception as e:
            print(f"WGC Setup Error: {e}")
            self.wgc_failed = True
            return

    def _fallback_loop(self):
        # PrintWindow based capture (Works for occluded windows often!)
        print("Starting legacy capture loop (High Quality Mode).")
        
        frame_width = 0
        frame_height = 0
        writer = None
        
        start_time = time.time()
        frames = 0
        target_fps = self.fps
        frame_duration = 1.0 / target_fps
        
        while self.running:
            loop_start = time.time()
            try:
                # Get Window Dimensions
                rect = win32gui.GetWindowRect(self.hwnd)
                w = rect[2] - rect[0]
                h = rect[3] - rect[1]
                
                if w <= 0 or h <= 0:
                    time.sleep(0.1)
                    continue

                if frame_width == 0:
                    frame_width = w
                    frame_height = h
                    # Initialize writer with 30 FPS
                    # Try H.264 (avc1) for better quality/size, fallback to mp4v
                    video_output = self.temp_video if self.record_audio else self.output_file
                    fourcc = cv2.VideoWriter_fourcc(*'avc1')
                    writer = cv2.VideoWriter(video_output, fourcc, target_fps, (w, h))
                    if not writer.isOpened():
                         print("avc1 codec failed, falling back to mp4v")
                         fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                         writer = cv2.VideoWriter(video_output, fourcc, target_fps, (w, h))
                    print(f"Recording at {w}x{h} @ {target_fps} FPS to {video_output}")

                # Re-check dimensions. If changed significantly, we might need to handle it.
                # VideoWriter cannot change resolution. We resize incoming frame to match initial match.
                
                # Create DC
                hwndDC = win32gui.GetWindowDC(self.hwnd)
                mfcDC  = win32ui.CreateDCFromHandle(hwndDC)
                saveDC = mfcDC.CreateCompatibleDC()
                
                # Create Bitmap
                saveBitMap = win32ui.CreateBitmap()
                saveBitMap.CreateCompatibleBitmap(mfcDC, w, h)
                saveDC.SelectObject(saveBitMap)
                
                # PrintWindow (PW_RENDERFULLCONTENT = 2)
                result = ctypes.windll.user32.PrintWindow(self.hwnd, saveDC.GetSafeHdc(), 2)
                if result == 0:
                     result = ctypes.windll.user32.PrintWindow(self.hwnd, saveDC.GetSafeHdc(), 0)

                # Convert to numpy
                bmpinfo = saveBitMap.GetInfo()
                bmpstr = saveBitMap.GetBitmapBits(True)
                
                img = np.frombuffer(bmpstr, dtype=np.uint8).reshape((bmpinfo['bmHeight'], bmpinfo['bmWidth'], 4))
                
                # Cleanup DC (Important to do this every frame to avoid leaks)
                win32gui.DeleteObject(saveBitMap.GetHandle())
                saveDC.DeleteDC()
                mfcDC.DeleteDC()
                win32gui.ReleaseDC(self.hwnd, hwndDC)
                
                # Image processing
                img_bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
                
                # Resize if needed (Maintain recording resolution)
                if img_bgr.shape[0] != frame_height or img_bgr.shape[1] != frame_width:
                    img_bgr = cv2.resize(img_bgr, (frame_width, frame_height), interpolation=cv2.INTER_LINEAR)
                
                if writer:
                    writer.write(img_bgr)
                
                frames += 1
                if frames % 30 == 0:
                     # print(f"Recorded {frames} frames")
                     pass
                     
                # FPS Control
                process_time = time.time() - loop_start
                sleep_time = frame_duration - process_time
                if sleep_time > 0:
                    time.sleep(sleep_time)
                    
            except Exception as e:
                # print(f"Frame Error: {e}")
                time.sleep(0.1)
                
        if writer:
            writer.release()
        print(f"Fallback recording finished. Saved {frames} frames.")
