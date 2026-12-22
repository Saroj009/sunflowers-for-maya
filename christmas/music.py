"""
An original Christmas waltz for Maya, made only from sine waves and noise.
Three beats of half a second to a bar, so a bar lasts 1.5 seconds: the page's
animation runs on the same grid. Writes music.wav; turn it into music.m4a with
  ffmpeg -i music.wav -c:a aac -b:a 160k -movflags +faststart music.m4a
"""
import wave
from pathlib import Path

import numpy as np

RATE, LENGTH, BEAT, BAR = 44100, 40.0, 0.5, 1.5
N = int(RATE * LENGTH)
rng = np.random.default_rng(12)
mix = np.zeros((N + RATE * 5, 2))
send = np.zeros_like(mix)
NOTES = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def freq(name):
    semis = NOTES[name[0]] + ("#" in name) + 12 * (int(name[-1]) + 1)
    return 440 * 2 ** ((semis - 69) / 12)


def clock(length):
    return np.arange(int(RATE * length)) / RATE


def place(sound, start, gain, pan=0.0, wet=0.3):
    i = int(start * RATE)
    sound = sound[:len(mix) - i]
    stereo = np.stack([sound * np.sqrt((1 - pan) / 2), sound * np.sqrt((1 + pan) / 2)], 1) * gain
    mix[i:i + len(sound)] += stereo
    send[i:i + len(sound)] += stereo * wet


def piano(name, length=2.4):
    f, t = freq(name), clock(length)
    out = np.zeros_like(t)
    for k in range(1, 8):
        fk = f * k * np.sqrt(1 + .0003 * k * k)
        out += np.sin(2 * np.pi * fk * t) * np.exp(-t * (1.1 + .55 * k) * (f / 300) ** .35) / k ** 2
    return out * np.minimum(t / .008, 1) * np.minimum((length - t) / .15, 1)


def celesta(name, length=2.2):
    f, t = freq(name), clock(length)
    out = np.sin(2 * np.pi * f * t) * np.exp(-t * 2.6)
    out += .28 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 9)
    out += .12 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 4)
    return out * np.minimum(t / .003, 1) * np.minimum((length - t) / .1, 1)


def bell(name, length=4.5):
    f, t = freq(name), clock(length)
    parts = [(.5, .5, .7), (1, 1, 1.0), (1.19, .35, 1.6), (2, .5, 1.8), (2.74, .25, 3), (4.1, .12, 5)]
    out = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * d) for r, a, d in parts)
    return out * np.minimum(t / .004, 1) * np.minimum((length - t) / .3, 1)


def strings(name, length):
    f, t = freq(name), clock(length)
    out = np.zeros_like(t)
    for detune in (-.0035, 0, .0032):
        wobble = .0018 * np.sin(2 * np.pi * 4.8 * t + rng.uniform(0, 6)) / 4.8
        for k in range(1, 6):
            out += np.sin(2 * np.pi * f * k * (1 + detune) * (t + wobble) + rng.uniform(0, 6)) / k ** 2
    return out / 3 * np.sin(np.pi / 2 * np.minimum(t / .7, 1)) * np.sin(np.pi / 2 * np.minimum((length - t) / .8, 1))


def sleigh(length=.16):
    t = clock(length)
    out = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) for f in rng.uniform(5200, 9800, 9)) / 9
    return out * np.minimum(t / .004, 1) * np.exp(-t * 26)


# opening the gift: ribbon, lid, then a run of bells while the light climbs the tree
for i, n in enumerate("A5 D6 F#6".split()):
    place(celesta(n), i * .12, .15, -.2 + .2 * i, .6)
place(piano("D3"), 0.0, .28)
t = clock(1.4)
air = np.convolve(rng.normal(0, 1, len(t)), np.ones(12) / 12, "same") * (t / 1.4) ** 3 * np.minimum((1.4 - t) / .05, 1)
place(air, .1, .10, 0, .5)

# one chord per bar: bass, then the two notes the waltz answers with
CHORDS = {"D": ("D3", "F#4 A4", "D4"), "Bm": ("B2", "F#4 B4", "D4"), "G": ("G2", "G4 B4", "D4"),
          "A": ("A2", "E4 A4", "C#4"), "Em": ("E3", "G4 B4", "E4")}
BARS = ("D Bm G D  D Bm G A  Em A Bm G  D A D G  Em A D D D").split()
for b, name in enumerate(BARS):
    at, (bass, answer, inner) = 1.5 + b * BAR, CHORDS[name]
    loud = min(1, .5 + b * .045) if b < 16 else max(.45, 1 - (b - 15) * .11)
    for n in [bass, inner] + answer.split():
        place(strings(n, 2.2), at - .15, .042 * loud, rng.uniform(-.5, .5), .5)
    place(piano(bass, 2.6), at, .32 * loud, -.15)
    for beat in (1, 2):
        for n in answer.split():
            place(piano(n, 1.6), at + beat * BEAT + rng.uniform(0, .01), .12 * loud, .15)
    if 3 <= b < 18:
        for q, g in enumerate((1, .35, .6, .35, .6, .35)):
            place(sleigh(), at + q * BEAT / 2, .075 * g * loud, .35, .25)

# the climb, 1.5 s to 6 s: quicker and higher until the star lights
climb = "D5 F#5 A5 F#5 A5 D6 B4 D5 F#5 B5 F#5 B5 D5 G5 B5 G5 B5 D6".split()
for i, n in enumerate(climb):
    place(celesta(n), 1.5 + i * .25, .09 + .004 * i, .5 * np.sin(i * 1.1), .55)
for n, g in (("D5", .16), ("A5", .12), ("D6", .08)):
    place(bell(n), 6.0, g, 0, .6)

# the tune: (beats from 7.5 s, note)
TUNE = """0 A5  2 F#5  3 D6  5 B5  6 B5  7 A5  8 G5  9 E5  11 A5
12 G5  13 B5  14 D6  15 C#6  17 E6  18 D6  20 B5  21 D6  23 E6
24 F#6  26 D6  27 E6  29 C#6  30 D6  32 A5  33 B5  35 D6
36 B5  37 A5  38 G5  39 E5  41 A5  42 D6  45 F#5  46 A5  48 D6""".split()
for beat, n in zip(map(float, TUNE[::2]), TUNE[1::2]):
    at, big = 7.5 + beat * BEAT, 1.15 if 12 <= beat <= 35 else 1
    place(celesta(n), at, .19 * big, .2 * np.sin(beat), .5)
    place(piano(n[:-1] + str(int(n[-1]) - 1), 2.2), at, .17 * big, -.1, .4)
# far-off church bells as the words arrive
for at, n in ((13.5, "G5"), (19.5, "D5"), (28.5, "A4"), (31.5, "D5")):
    place(bell(n), at, .085, -.3, .8)

# reverb: a big soft room, as fading noise
t = clock(3.0)
size = 2 ** int(np.ceil(np.log2(len(mix) + len(t))))
for ch in range(2):
    room = np.convolve(rng.normal(0, 1, len(t)), np.ones(7) / 7, "same") * np.exp(-t * 2.2) * np.minimum(t / .02, 1)
    room /= np.sqrt((room ** 2).sum())
    mix[:, ch] += np.fft.irfft(np.fft.rfft(send[:, ch], size) * np.fft.rfft(room, size), size)[:len(mix)]

out = mix[:N]
out *= np.minimum(1, (LENGTH - np.arange(N) / RATE) / 4)[:, None] ** 1.2
out = np.tanh(out / np.abs(out).max() * .8)
out *= .8 / np.abs(out).max()
with wave.open(str(Path(__file__).resolve().parent / "music.wav"), "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(RATE)
    w.writeframes((out * 32767).astype("<i2").tobytes())
print("wrote music.wav")
