import numpy as np
from scipy.io.wavfile import write

sample_rate = 44100
duration = 0.5
frequency = 1000

t = np.linspace(0, duration, int(sample_rate * duration), False)
tone = np.sin(frequency * t * 2 * np.pi)

# smooth edges
fade = np.linspace(0, 1, 1000)
tone[:1000] *= fade
tone[-1000:] *= fade[::-1]

audio = tone * 0.8 * (2**15 - 1) / np.max(np.abs(tone))
audio = audio.astype(np.int16)

write("beep.wav", sample_rate, audio)

print("beep.wav generated ✅")