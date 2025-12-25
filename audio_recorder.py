import soundcard as sc
import soundfile as sf
import threading
import time

class AudioRecorder:
    def __init__(self, output_file="temp_audio.wav"):
        self.output_file = output_file
        self.recorder_thread = None
        self.running = False
        self.samplerate = 44100
        
    def start(self):
        self.running = True
        self.recorder_thread = threading.Thread(target=self._record)
        self.recorder_thread.start()
        
    def stop(self):
        self.running = False
        if self.recorder_thread:
            self.recorder_thread.join()
            
    def _record(self):
        try:
            # Multi-speaker setups might have multiple loopback mics.
            # Get the default speaker and its loopback microphone.
            with sc.get_microphone(id=str(sc.default_speaker().name), include_loopback=True).recorder(samplerate=self.samplerate) as mic:
                with sf.SoundFile(self.output_file, mode='w', samplerate=self.samplerate, channels=2) as file:
                    while self.running:
                        data = mic.record(numframes=1024)
                        file.write(data)
        except Exception as e:
            print(f"Audio Recording Error: {e}")
            self.running = False

if __name__ == "__main__":
    # Test
    rec = AudioRecorder("test_audio.wav")
    print("Recording audio for 5 seconds...")
    rec.start()
    time.sleep(5)
    rec.stop()
    print("Done.")
