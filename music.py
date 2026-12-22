"""
A small love song for the bouquet, made only from sine waves.
80 beats a minute, so one bar lasts 3 seconds and one eighth note 0.375 seconds:
the same grid on which the sunflowers open. Writes music.wav.
"""
import wave
from pathlib import Path

import numpy as np

RATE, LENGTH, BEAT = 44100, 27.0, 0.75
N = int(RATE * LENGTH)
rng = np.random.default_rng(3)
mix = np.zeros((N + RATE * 4, 2))                 # what you hear directly
send = np.zeros_like(mix)                         # what goes to the reverb

NOTES = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def freq(name):
    """'F#4' -> 369.99"""
    semis = NOTES[name[0]] + ("#" in name) + 12 * (int(name[-1]) + 1)
    return 440 * 2 ** ((semis - 69) / 12)


def place(sound, start, gain, pan=0.0, wet=0.3):
    i = int(start * RATE)
    sound = sound[:len(mix) - i]
    stereo = np.stack([sound * np.sqrt((1 - pan) / 2), sound * np.sqrt((1 + pan) / 2)], 1) * gain
    mix[i:i + len(sound)] += stereo
    send[i:i + len(sound)] += stereo * wet


def piano(name, length=2.6, soft=1.0):
    f, t = freq(name), np.arange(int(RATE * length)) / RATE
    out = np.zeros_like(t)
    for k in range(1, 9):
        fk = f * k * np.sqrt(1 + 0.0003 * k * k)
        if fk < 9000:
            out += np.sin(2 * np.pi * fk * t) * np.exp(-t * (1.1 + .55 * k) * (f / 300) ** .35) / k ** (1.5 + soft * .5)
    return out * np.minimum(t / .006, 1) * np.minimum((length - t) / .15, 1)


def music_box(name, length=2.4):
    f, t = freq(name), np.arange(int(RATE * length)) / RATE
    out = np.sin(2 * np.pi * f * t) * np.exp(-t * 2.4)
    out += .30 * np.sin(2 * np.pi * f * 3.01 * t) * np.exp(-t * 6)
    out += .10 * np.sin(2 * np.pi * f * 6.2 * t) * np.exp(-t * 14)
    return out * np.minimum(t / .003, 1) * np.minimum((length - t) / .1, 1)


def strings(name, length):
    f, t = freq(name), np.arange(int(RATE * length)) / RATE
    out = np.zeros_like(t)
    for detune in (-.0035, 0, .0032):
        wobble = .0018 * np.sin(2 * np.pi * 4.8 * t + rng.uniform(0, 6)) / 4.8
        for k in range(1, 6):
            out += np.sin(2 * np.pi * f * k * (1 + detune) * (t + wobble) + rng.uniform(0, 6)) / k ** 2
    shape = np.sin(np.pi / 2 * np.minimum(t / 1.1, 1)) * np.sin(np.pi / 2 * np.minimum((length - t) / 1.2, 1))
    return out * shape / 3


# one chord per bar: bass note, then the notes of the broken chord
BARS = [("G2", "D4 G4 B4"), ("E2", "B3 E4 G4"), ("C3", "C4 E4 G4"), ("D3", "D4 F#4 A4"),
        ("E2", "B3 E4 G4"), ("C3", "C4 E4 G4"), ("G2", "D4 G4 B4"), ("C3", "C4 E4 G4"), ("G2", "D4 G4 B4")]
for b, (bass, chord) in enumerate(BARS):
    at, tones, last = b * 3.0, chord.split(), b == len(BARS) - 1
    loud = [.45, .6, .8, .9, .85, .95, 1.1, .95, .8][b]
    for n in [bass] + tones:
        place(strings(n, 4.0), at - (.3 if b else 0), .085 * loud, rng.uniform(-.5, .5), .5)
    place(piano(bass, 3.4), at, .34 * loud, -.15)
    if last:                                      # the last chord is rolled and left to ring
        for i, n in enumerate(tones + ["G5"]):
            place(piano(n, 3.0), at + i * .09, .26, i * .15 - .2, .5)
    else:
        for i, k in enumerate([0, 1, 2, 1, 0, 1, 2, 1]):
            if b or i % 2 == 0:
                place(piano(tones[k], 2.0), at + i * BEAT / 2 + rng.uniform(0, .008),
                      (.17 if i % 4 else .21) * loud, .1 * k)

# melody: (seconds, note)
TUNE = [(1.5, "B5"), (2.25, "D6"), (3.0, "B5"), (4.5, "G5"), (5.25, "A5")]
# one bell for each of the 17 sunflowers, from 6.0 s
for i, n in enumerate("G5 E5 G5 C6 B5 G5 E5 G5 A5 F#5 A5 D6 C6 A5 F#5 A5 B5".split()):
    TUNE.append((6 + i * BEAT / 2, n))
# "I - love - you - Ma - ya", played while the words are written
TUNE += [(13.5, "B5"), (14.25, "D6"), (15.0, "E6"), (15.75, "D6"), (16.5, "C6"), (17.25, "D6"),
         (18.0, "G6"), (19.5, "F#6"), (20.25, "D6"), (21.0, "E6"), (22.125, "D6"), (22.5, "C6"),
         (23.25, "A5"), (24.0, "B5"), (24.75, "D6"), (25.5, "G6")]
for at, n in TUNE:
    place(music_box(n), at, .17, .25 * np.sin(at * 2), .55)
    if at >= 13.5:
        place(piano(n[:-1] + str(int(n[-1]) - 1), 2.2), at, .20, -.1, .4)

# two soft heartbeats under the opening heart
for at in (1.5, 1.83, 3.0):
    t = np.arange(int(RATE * .35)) / RATE
    place(np.sin(2 * np.pi * (48 * t + 1.6 * (1 - np.exp(-t * 30)))) * np.exp(-t * 14) * np.minimum(t / .004, 1), at, .42, 0, .1)
# a breath of air rising into the big chord at 18 s
t = np.arange(int(RATE * 2.0)) / RATE
air = np.convolve(rng.normal(0, 1, len(t)), np.ones(14) / 14, "same") * (t / 2) ** 3 * np.minimum((2 - t) / .05, 1)
place(air, 16.0, .09, 0, .5)

# reverb: the sound of a warm room, as fading noise
t = np.arange(int(RATE * 2.6)) / RATE
size = 2 ** int(np.ceil(np.log2(len(mix) + len(t))))
for ch in range(2):
    room = np.convolve(rng.normal(0, 1, len(t)), np.ones(7) / 7, "same") * np.exp(-t * 2.6) * np.minimum(t / .02, 1)
    room /= np.sqrt((room ** 2).sum())
    mix[:, ch] += 1.0 * np.fft.irfft(np.fft.rfft(send[:, ch], size) * np.fft.rfft(room, size), size)[:len(mix)]

out = mix[:N]
out *= np.minimum(1, (LENGTH - np.arange(N) / RATE) / 1.6)[:, None] ** 1.2
out = np.tanh(out / np.abs(out).max() * 1.05)
out *= .84 / np.abs(out).max()
with wave.open(str(Path(__file__).resolve().parent / "music.wav"), "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(RATE)
    w.writeframes((out * 32767).astype("<i2").tobytes())
print("wrote music.wav")
