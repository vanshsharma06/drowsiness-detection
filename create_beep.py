import numpy as np
from scipy.io.wavfile import write

sample_rate = 44100  # Hz
duration = 0.5       # seconds
frequency = 1000     # Hz (beep sound)

t = np.linspace(0, duration, int(sample_rate * duration), False)
tone = np.sin(frequency * t * 2 * np.pi)

audio = tone * (2**15 - 1) / np.max(np.abs(tone))
audio = audio.astype(np.int16)

write("beep.wav", sample_rate, audio)
