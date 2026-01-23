from playsound import playsound
import threading

def play_alarm():
    threading.Thread(target=playsound, args=("beep.wav",), daemon=True).start()
