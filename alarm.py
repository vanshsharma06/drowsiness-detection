import winsound
import threading
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sound_path = os.path.join(BASE_DIR, "beep.wav")

def play_alarm():
    def sound():
        winsound.PlaySound(sound_path, winsound.SND_FILENAME)
    
    threading.Thread(target=sound, daemon=True).start()