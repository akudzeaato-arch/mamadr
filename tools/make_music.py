# -*- coding: utf-8 -*-
"""Генерация инструментальной темы (лёгкий джаз) для поздравления «Цветочный сад»."""
import numpy as np, wave, os

SR = 44100
BPM = 76.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT
DUR = 52.0
N = int(SR * DUR)
rng = np.random.default_rng(20260512)

def midi(n):  # midi -> Hz
    return 440.0 * 2 ** ((n - 69) / 12.0)

NOTE = {'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}
def n(name, octv):
    """'Bb3' -> midi"""
    semi = NOTE[name[0]]
    rest = name[1:]
    if rest.startswith('b'): semi -= 1; rest = rest[1:]
    elif rest.startswith('#'): semi += 1; rest = rest[1:]
    return 12 * (int(rest) + 1) + semi if rest else 12 * (octv + 1) + semi

def env_ad(n_samp, attack, decay, curve=4.0):
    a = max(1, int(attack * SR)); d = max(1, n_samp - a)
    e = np.ones(n_samp)
    e[:a] = np.linspace(0, 1, a) ** 1.5
    e[a:] = np.exp(-np.linspace(0, curve, d))
    return e

def add(buf, sig, t, pan=0.0, gain=1.0):
    i = int(t * SR)
    if i >= buf.shape[1] or i < 0: return
    m = min(len(sig), buf.shape[1] - i)
    l = np.sqrt(0.5 * (1 - pan)); r = np.sqrt(0.5 * (1 + pan))
    buf[0, i:i+m] += sig[:m] * gain * l
    buf[1, i:i+m] += sig[:m] * gain * r

def epiano(freq, dur, vel=0.5):
    """FM «электропиано» — тёплый, с колокольчиковым призвуком."""
    n = int(dur * SR); t = np.arange(n) / SR
    idx = (2.4 * vel) * np.exp(-t * 5.5)
    mod = np.sin(2 * np.pi * freq * 2.01 * t) * idx
    body = np.sin(2 * np.pi * freq * t + mod)
    body += 0.18 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-t * 6)
    body += 0.08 * np.sin(2 * np.pi * freq * 3.99 * t) * np.exp(-t * 9)
    e = np.minimum(1, t / 0.006) * np.exp(-t * 2.2)
    return body * e * vel * 0.5

def bass(freq, dur, vel=0.6):
    n = int(dur * SR); t = np.arange(n) / SR
    s = np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(2 * np.pi * freq * 2 * t)
    e = np.minimum(1, t / 0.02) * np.exp(-t * 1.5)
    return s * e * vel * 0.55

def pad(freqs, dur, vel=0.18):
    n = int(dur * SR); t = np.arange(n) / SR
    s = np.zeros(n)
    for k, f in enumerate(freqs):
        det = 1.0 + (k - len(freqs) / 2) * 0.0009
        s += np.sin(2 * np.pi * f * det * t + k)
        s += 0.3 * np.sin(2 * np.pi * f * 2 * det * t + k * 0.7)
    s /= max(1, len(freqs))
    a = np.minimum(1, t / 1.6) ** 2
    rel = np.minimum(1, (dur - t) / 1.2).clip(0, 1) ** 1.5
    return s * a * rel * vel

def shaker(vel=0.1):
    n = int(0.055 * SR)
    s = rng.normal(0, 1, n) * np.exp(-np.linspace(0, 9, n))
    # грубый high-pass
    s = np.diff(np.concatenate([[0], s]))
    s /= (np.abs(s).max() + 1e-9)
    return s * vel

buf = np.zeros((2, N))

# --- гармония: 8 тактов, мягкий джаз в F ---
prog = [
    ('Fmaj9',  ['F3','A3','C4','E4','G4'], 'F2'),
    ('Dm9',    ['D3','F3','A3','C4','E4'], 'D2'),
    ('Bbmaj7', ['Bb3','D4','F4','A4'],     'Bb2'),
    ('C13',    ['C4','E4','G4','Bb4','D5'],'C2'),
    ('Am9',    ['A3','C4','E4','G4','B4'], 'A2'),
    ('Dm9',    ['D3','F3','A3','C4','E4'], 'D2'),
    ('Gm9',    ['G3','Bb3','D4','F4','A4'],'G2'),
    ('C7sus',  ['C4','F4','G4','Bb4'],     'C2'),
]
bar_i = 0
t = 0.0
while t < DUR - 0.2:
    name, chord, root = prog[bar_i % len(prog)]
    outer = (bar_i // len(prog)) % 2       # лёгкая вариация на втором круге
    freqs = [midi(n(x, 0)) for x in chord]
    # пэд на весь такт
    add(buf, pad(freqs, BAR * 1.05, 0.16), t, pan=0.0, gain=1.0)
    # бас: 1-я и 3-я доля
    add(buf, bass(midi(n(root, 0)), BEAT * 1.9, 0.55), t, 0.0)
    add(buf, bass(midi(n(root, 0)), BEAT * 1.4, 0.35), t + 2 * BEAT, 0.0)
    # арпеджио электропиано (восьмые, со свингом)
    pattern = [0, 2, 1, 3, 2, 4 % len(freqs), 3, 1]
    for k, idx in enumerate(pattern):
        tt = t + k * BEAT / 2 + (0.055 * BEAT if k % 2 else 0.0)
        f = freqs[idx % len(freqs)] * (2 if (k in (5,) and outer) else 1)
        vel = 0.30 + 0.10 * ((k + bar_i) % 3) / 2
        add(buf, epiano(f, BEAT * 1.6, vel), tt, pan=(-0.45 if k % 2 else 0.45))
    # шейкер на слабых долях
    for k in range(8):
        if k % 2 == 1:
            add(buf, shaker(0.055 + 0.02 * (k % 3)), t + k * BEAT / 2 + 0.02, 0.55)
    # редкая мелодическая нота сверху
    if bar_i % 2 == 1:
        mel = ['A4','C5','E5','D5','G4','Bb4','F5','A4']
        f = midi(n(mel[(bar_i // 2) % len(mel)], 0))
        add(buf, epiano(f, BEAT * 3.0, 0.26), t + 1.5 * BEAT, pan=-0.25)
    t += BAR
    bar_i += 1

# финальный аккорд-«вздох» + fade out
tail = DUR - 4.0
add(buf, pad([midi(n(x, 0)) for x in ['F3','A3','C4','E4','G4','F4']], 4.0, 0.22), tail)
add(buf, epiano(midi(n('F4', 0)), 3.5, 0.3), tail, 0.0)
add(buf, bass(midi(n('F2', 0)), 4.0, 0.5), tail)
fade = np.ones(N); fl = int(3.0 * SR)
fade[-fl:] = np.linspace(1, 0, fl) ** 1.5
buf *= fade

# --- реверб (свёртка с затухающим шумом) ---
def reverb(x, wet=0.30, rt=1.6):
    ln = int(rt * SR)
    ir = rng.normal(0, 1, ln) * np.exp(-np.linspace(0, 6.0, ln))
    ir[:int(0.02 * SR)] *= np.linspace(0, 1, int(0.02 * SR))
    ir /= np.abs(ir).sum() / 8
    L = len(x) + ln
    nfft = 1 << (L - 1).bit_length()
    X = np.fft.rfft(x, nfft); I = np.fft.rfft(ir, nfft)
    y = np.fft.irfft(X * I, nfft)[:len(x)]
    return x + wet * y * 2.2

for ch in range(2):
    buf[ch] = reverb(buf[ch])

# мягкий лимитер + нормализация
buf = np.tanh(buf * 1.1) * 0.92
buf /= max(1e-9, np.abs(buf).max())
buf *= 0.88

out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets')
os.makedirs(out, exist_ok=True)
p = os.path.join(out, 'music.wav')
pcm = (buf.T * 32767).astype('<i2')
with wave.open(p, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print('OK', p, round(DUR, 1), 's')
