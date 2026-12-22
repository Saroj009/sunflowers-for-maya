"""
"Two threads", the waltz for the Our story page. Made only from code.
A plucked string keeps time. A music box sings first, a soft flute answers,
and from the middle on they sing together.
90 beats a minute in 3/4: a bar is 2 seconds, and the page moves to
the next photo on every third bar, 16 photos to one turn of the song.
Writes music.wav, then: ffmpeg -i music.wav -c:a aac -b:a 160k music.m4a
"""
import wave
from pathlib import Path

import numpy as np

RATE, BEAT, BARS = 44100, 2 / 3, 48
BAR = 3 * BEAT
N = int(RATE * BAR * BARS)
rng = np.random.default_rng(12)
mix = np.zeros((N + RATE * 6, 2))
send = np.zeros_like(mix)
NOTES = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def freq(name):
    semis = NOTES[name[0]] + ("#" in name) + 12 * (int(name[-1]) + 1)
    return 440 * 2 ** ((semis - 69) / 12)


def place(sound, start, gain, pan=0.0, wet=0.3):
    i = int(start * RATE)
    sound = sound[:len(mix) - i]
    stereo = np.stack([sound * np.sqrt((1 - pan) / 2), sound * np.sqrt((1 + pan) / 2)], 1) * gain
    mix[i:i + len(sound)] += stereo
    send[i:i + len(sound)] += stereo * wet


def pluck(name, length=2.4):
    """A soft nylon string: partials of a string plucked near its middle."""
    f, t = freq(name), np.arange(int(RATE * length)) / RATE
    out = np.zeros_like(t)
    for k in range(1, 13):
        if f * k > 7000:
            break
        shape = np.sin(np.pi * k * 0.29) / k ** 1.7
        out += shape * np.sin(2 * np.pi * f * k * t * (1 + 0.00004 * k * k)) * np.exp(-t * (1.0 + 0.75 * k) * (f / 220) ** .3)
    return out * np.minimum(1, t / 0.004) * np.minimum(1, (length - t) / 0.1)


def box(name, length=3.0):
    f, t = freq(name) * 2, np.arange(int(RATE * length)) / RATE
    out = np.sin(2 * np.pi * f * t) * np.exp(-t * 2.1)
    out += .22 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 9)
    out += .30 * np.sin(np.pi * f * t) * np.exp(-t * 2.6)
    return out * np.minimum(1, t / 0.003) * np.minimum(1, (length - t) / 0.1)


def flute(name, length):
    f, t = freq(name), np.arange(int(RATE * (length + .25))) / RATE
    depth = 0.0035 * np.clip((t - .25) / .5, 0, 1)
    phase = 2 * np.pi * np.cumsum(f * (1 + depth * np.sin(2 * np.pi * 4.8 * t))) / RATE
    out = np.sin(phase) + .20 * np.sin(2 * phase) + .07 * np.sin(3 * phase)
    air = rng.normal(size=len(t))
    out += .02 * np.convolve(air, np.ones(12) / 12, "same")
    return out * np.minimum(1, t / .09) ** 1.5 * np.clip((length + .25 - t) / .3, 0, 1) ** 1.5


def pad(name, length):
    t = np.arange(int(RATE * (length + .8))) / RATE
    out = sum(np.sin(2 * np.pi * freq(name) * d * k * t + p) / k ** 2.2
              for d, p in ((.9975, 0), (1, 2), (1.0028, 4)) for k in range(1, 6))
    return out * np.minimum(1, t / .7) * np.clip((length + .8 - t) / .9, 0, 1)


# chord: bass, then the four strings the right hand walks over
CHORDS = {
    "G": "G2 D3 G3 B3 D4", "D/F#": "F#2 D3 A3 D4 F#4", "Em": "E2 B2 G3 B3 E4", "C": "C3 G3 C4 E4 G4",
    "G/B": "B2 G3 B3 D4 G4", "Am": "A2 E3 A3 C4 E4", "D": "D3 A3 D4 F#4 A4", "Bm": "B2 F#3 B3 D4 F#4",
    "Cm": "C3 G3 C4 D#4 G4",
}
A1, A2 = "G D/F# Em C", "G/B Am D G"
HARMONY = [A1, A1, A2, A1, A2, "Em Bm C G", "Em Bm Am D", A1, A2, "C D Bm Em", "Am D G G", "C Cm G G"]

# melodies: bars split by |, each note with its beats, "-" is a rest
BOX_A1 = "B4 2 D5 1 | A4 2 D5 1 | G4 1 B4 1 E5 1 | E5 2 D5 1"
BOX_A2 = "D5 2 B4 1 | C5 1 B4 1 A4 1 | A4 2 F#4 1 | G4 3"
FLUTE_A1 = "G5 3 | F#5 2 A5 1 | G5 3 | G5 3"
FLUTE_A2 = "G5 2 D5 1 | E5 3 | D5 2 C5 1 | B4 3"
BOX = [None, BOX_A1, BOX_A2, None, None,
       "- 1 E5 2 | - 1 D5 1 B4 1 | - 1 C5 2 | B4 3", "- 1 B4 2 | - 1 B4 2 | - 1 C5 1 A4 1 | A4 3",
       BOX_A1, BOX_A2,
       "- 1 E5 2 | - 1 D5 2 | - 1 D5 2 | B4 3", "- 1 C5 2 | A4 2 C5 1 | B4 3 | G4 3",
       "E5 2 G5 1 | D#5 2 G5 1 | D5 2 B4 1 | G4 3"]
FLUTE = [None, None, None, FLUTE_A1, FLUTE_A2,
         "B5 2 A5 1 | F#5 3 | G5 2 E5 1 | D5 3", "G5 2 B5 1 | F#5 2 D5 1 | E5 3 | F#5 2 A5 1",
         FLUTE_A1, FLUTE_A2,
         "G5 2 E5 1 | A5 2 F#5 1 | B5 2 F#5 1 | G5 3", "E5 2 C5 1 | F#5 2 D5 1 | G5 3 | - 3", None]

for p, chords in enumerate(HARMONY):
    for b, name in enumerate(chords.split()):
        start, notes = (p * 4 + b) * BAR, CHORDS[name].split()
        last = p == len(HARMONY) - 1 and b == 3
        for step, string in enumerate([0] if last else [0, 2, 3, 4, 3, 2]):
            late = rng.uniform(0, .012)
            place(pluck(notes[string], 2.6 if step == 0 else 1.9), start + step * BEAT / 2 + late,
                  (.36 if step == 0 else .20) * rng.uniform(.88, 1.06), -.18 + .09 * string, .28)
        if p >= 5 and not last:
            for i, note in enumerate(notes[1:4]):
                place(pad(note, BAR), start, .020, (-.5, 0, .5)[i], .5)
    for part, voice in ((BOX, "box"), (FLUTE, "flute")):
        if not part[p]:
            continue
        for b, bar in enumerate(part[p].split("|")):
            words, beat = bar.split(), 0
            for note, length in zip(words[::2], map(int, words[1::2])):
                at = (p * 4 + b) * BAR + beat * BEAT + rng.uniform(0, .015)
                if note != "-" and voice == "box":
                    place(box(note), at, .15, .28, .45)
                elif note != "-":
                    place(flute(note, length * BEAT), at, .105, -.28, .5)
                beat += length

# a small warm room: noise that fades, with the highs fading first
t = np.arange(int(RATE * 2.2)) / RATE
size = 1 << int(np.ceil(np.log2(len(send) + len(t))))
for c in range(2):
    noise = np.convolve(rng.normal(size=len(t)), np.ones(9) / 9, "same") * np.exp(-t * 2.7) * np.minimum(1, t / .015)
    noise /= np.sqrt((noise ** 2).sum())
    mix[:, c] += .75 * np.fft.irfft(np.fft.rfft(send[:, c], size) * np.fft.rfft(noise, size), size)[:len(mix)]

out = mix[:N]
out[-RATE // 2:] *= np.linspace(1, 0, RATE // 2)[:, None]
out = np.tanh(out / np.abs(out).max() * 1.15) / np.tanh(1.15) * .86
with wave.open(str(Path(__file__).with_name("music.wav")), "wb") as f:
    f.setnchannels(2), f.setsampwidth(2), f.setframerate(RATE)
    f.writeframes((out * 32767).astype("<i2").tobytes())
