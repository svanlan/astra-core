"""Render Jensen's World original pulse, triangle and noise score. Standard library only."""
import struct
import random
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "astra_core/kids_web"
RATE = 22050
# Two 8-bar phrases per loop. Notes are semitone offsets from each chord root.
SONGS = [
    (.135, [48, 53, 45, 43, 48, 53, 50, 43],
     [12, 16, 19, -1, 21, 19, 16, 14, 12, -1, 7, 9, 12, -1, 16, 19]),
    (.119, [40, 40, 45, 43, 40, 47, 45, 47],
     [12, -1, 12, 15, 19, 17, -1, 15, 12, 7, 10, 12, -1, 19, 22, 19]),
    (.168, [45, 41, 38, 40, 45, 48, 41, 40],
     [24, -1, 19, 15, 14, -1, 12, -1, 7, 12, 15, 19, 14, -1, 10, -1]),
]


def render(name, duration, events):
    mix = [0.0] * round(RATE * duration)
    rng = random.Random(12)
    for start, length, note, voice, volume in events:
        hz = 440 * 2 ** ((note - 69) / 12)
        for i in range(int(length * RATE)):
            t = i / RATE
            phase = (hz * t) % 1
            if voice == "noise":
                value = rng.uniform(-1, 1)
            elif voice == "pulse":
                value = 0.75 if phase < .25 else -.25
            else:
                value = 1 - 4 * abs(phase - .5)
            envelope = min(t * 400, 1) * (1 - t / length)
            mix[(round(start * RATE) + i) % len(mix)] += value * volume * envelope
    with wave.open(str(ROOT / ("jw_" + name + ".wav")), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "NONE"))
        out.writeframes(b''.join(struct.pack('<h', max(-32768, min(32767, round(v * 32767)))) for v in mix))


for world, (beat, roots, melody) in enumerate(SONGS):
    score = []
    for i in range(128):
        root = roots[i // 16]
        pitch = melody[i % 16]
        if pitch >= 0:
            note = root + pitch + (12 if i >= 64 and i % 4 == 0 else 0)
            score.append((beat*i, beat*1.5, note, "pulse", .25))
            score.append((beat*(i+1.5), beat*1.7, note, "triangle", .065))
        if i % 2 == 0:
            score.append((beat*i, beat*2, root-12+(7 if i%8 == 6 else 0), "triangle", .29))
        score.append((beat*i, .055 if i%4 == 2 else .018, 0, "noise", .13 if i%4 == 2 else .045))
    render(str(world), beat*128, score)

for name, notes, beat in [
    ("jump", [54, 61, 67, 72], .033), ("gem", [84, 91], .054),
    ("flag", [64, 71, 76, 80], .089), ("bounce", [41, 52, 59], .043),
    ("hurt", [57, 54, 49, 42], .068), ("win", [60, 64, 67, 72, 71, 74, 79, 84], .108)
]:
    render(name, beat*(len(notes)+1), [
        (i*beat, beat*1.9, n, "triangle", .54) for i, n in enumerate(notes)
    ])
