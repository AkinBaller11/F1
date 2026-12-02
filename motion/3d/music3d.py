"""Synthesises the soundtrack for 3d/edit3d.html (same arrangement as ../music.py, cuts moved to the 3D edit): 120 BPM, 26 s, stereo 44.1 kHz WAV.
Intro pad + heartbeat, start-light beeps over an engine rev, drop at LIGHTS OUT,
breakdown under the spotlight, second drop on the onboard shot, hit on the end card.
Usage: python3 music.py out.wav"""
import sys
import wave
import numpy as np

SR, DUR, BPM = 44100, 26.0, 120
BEAT = 60 / BPM
N = int(SR * DUR)
rng = np.random.default_rng(4)
L = np.zeros(N)
R = np.zeros(N)
t_all = np.arange(N) / SR


def note(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def add(sig, at, gain=1.0, pan=0.0):
    i = int(at * SR)
    if i >= N:
        return
    sig = sig[: N - i] * gain
    L[i:i + len(sig)] += sig * np.sqrt(0.5 * (1 - pan))
    R[i:i + len(sig)] += sig * np.sqrt(0.5 * (1 + pan))


def env(n, a=0.005, d=0.2, s=0.0, sl=None, r=0.05):
    """attack / exponential decay towards sustain over n samples, release at the end"""
    tt = np.arange(n) / SR
    e = np.where(tt < a, tt / max(a, 1e-6), s + (1 - s) * np.exp(-(tt - a) / max(d, 1e-6)))
    rl = int(r * SR)
    if rl > 0 and rl < n:
        e[-rl:] *= np.linspace(1, 0, rl)
    return e


def fft_filter(x, lo=None, hi=None):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(f)
    if hi:
        g *= 1 / np.sqrt(1 + (f / hi) ** 4)
    if lo:
        g *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** 4)
    return np.fft.irfft(X * g, len(x))


def onepole(x, cutoff):
    """time-varying one-pole lowpass; cutoff may be an array"""
    cutoff = np.broadcast_to(cutoff, x.shape)
    a = 1 - np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    z = 0.0
    for i in range(len(x)):
        z += a[i] * (x[i] - z)
        y[i] = z
    return y


def saw(freq, n, detune=0.0):
    ph = np.cumsum(np.broadcast_to(freq, (n,)) * (1 + detune) / SR)
    return 2 * (ph % 1) - 1


# ---------------------------------------------------------------- instruments
def kick(gain=1.0, length=0.45):
    n = int(length * SR)
    tt = np.arange(n) / SR
    f = 45 + 120 * np.exp(-tt * 30)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 7)
    s += 0.3 * rng.standard_normal(n) * np.exp(-tt * 200)
    return np.tanh(s * 1.6) * gain


def clap():
    n = int(0.3 * SR)
    tt = np.arange(n) / SR
    noise = fft_filter(rng.standard_normal(n), lo=900, hi=6000)
    e = np.exp(-tt * 18) + sum(np.exp(-np.maximum(tt - d, 0) * 120) * (tt >= d) for d in (0.0, 0.011, 0.022))
    return noise * e * 0.35


def hat(open_=False):
    n = int((0.25 if open_ else 0.06) * SR)
    tt = np.arange(n) / SR
    return fft_filter(rng.standard_normal(n), lo=7000) * np.exp(-tt * (12 if open_ else 70)) * 0.22


def pluck(m, length=0.35, bright=4000):
    n = int(length * SR)
    s = saw(note(m), n) + 0.5 * saw(note(m), n, 0.006)
    tt = np.arange(n) / SR
    s = onepole(s, bright * np.exp(-tt * 10) + 300)
    return s * env(n, 0.002, 0.18) * 0.3


def pad(ms, length, cutoff=1400):
    n = int(length * SR)
    s = sum(saw(note(m), n, d) for m in ms for d in (-0.004, 0.0, 0.005)) / (3 * len(ms))
    s = fft_filter(s, hi=cutoff)
    e = np.minimum(1, np.arange(n) / (0.4 * SR)) * np.minimum(1, (n - np.arange(n)) / (0.5 * SR))
    return s * e


def bass(m, length):
    n = int(length * SR)
    tt = np.arange(n) / SR
    s = np.sin(2 * np.pi * note(m) * tt) + 0.35 * saw(note(m), n)
    s = onepole(s, 900 * np.exp(-tt * 6) + 120)
    return np.tanh(s * 1.4) * env(n, 0.004, 0.25, 0.6, r=0.03) * 0.55


def whoosh(length=0.55, rise=True, lo=300, hi=6000):
    n = int(length * SR)
    k = np.linspace(0, 1, n)
    cutoff = (lo + (hi - lo) * (k ** 2 if rise else (1 - k) ** 2))
    s = onepole(rng.standard_normal(n), cutoff)
    shape = np.sin(np.pi * k) ** (1.5 if rise else 0.7)
    if rise:
        shape = k ** 2.5
    return s * shape * 0.9


def impact():
    n = int(1.6 * SR)
    tt = np.arange(n) / SR
    sub = np.sin(2 * np.pi * np.cumsum(38 + 60 * np.exp(-tt * 9)) / SR) * np.exp(-tt * 2.2)
    crash = fft_filter(rng.standard_normal(n), lo=2500) * np.exp(-tt * 3.5) * 0.35
    return np.tanh((sub + crash) * 1.5)


def beep(f=880, length=0.18):
    n = int(length * SR)
    tt = np.arange(n) / SR
    return np.sin(2 * np.pi * f * tt) * env(n, 0.003, 0.5, 0.8, r=0.03) * 0.25


def engine(t0, t1, f0, f1, gain=0.5):
    n = int((t1 - t0) * SR)
    k = np.linspace(0, 1, n)
    f = f0 + (f1 - f0) * (k ** 1.6)
    # small gear-shift dips
    f *= 1 - 0.12 * ((k * 3) % 1 > 0.92)
    ph = np.cumsum(f) / SR
    s = sum(np.sin(2 * np.pi * ph * h + h) / h ** 0.8 for h in (1, 2, 3, 4, 6, 8))
    s += 0.5 * (2 * (ph % 1) - 1)
    s = np.tanh(s * 2.2)
    s = fft_filter(s, hi=5000)
    return s * np.minimum(1, k * 6) * gain


def tick():
    n = int(0.025 * SR)
    return fft_filter(rng.standard_normal(n), lo=2000) * np.exp(-np.arange(n) / SR * 260) * 0.25


def radio(t0, t1):
    n = int((t1 - t0) * SR)
    tt = np.arange(n) / SR
    syll = 0.5 + 0.5 * np.sin(2 * np.pi * 5.5 * tt) * np.sin(2 * np.pi * 1.3 * tt + 1)
    s = fft_filter(rng.standard_normal(n), lo=500, hi=2600) * np.maximum(syll, 0) ** 2
    s += 0.25 * np.sign(np.sin(2 * np.pi * 180 * tt)) * np.maximum(syll, 0) ** 3
    return fft_filter(s, lo=400, hi=3000) * 0.35


# ---------------------------------------------------------------- arrangement
# chord progression for the drops (Am – F – C – G), one bar (2 s) each
PROG = [(57, [57, 60, 64, 67, 71]), (53, [53, 57, 60, 64, 67]), (48, [55, 60, 64, 67, 71]), (55, [55, 59, 62, 66, 69])]

# intro: soft pad, heartbeat
add(pad([57, 64, 67, 71, 72], 4.6, cutoff=700), 0.0, 0.9)
for b, g in ((1.0, 0.8), (1.22, 0.55), (1.5, 0.8), (1.72, 0.55)):
    add(kick(g, 0.35), b, 0.8)
add(whoosh(0.55, rise=False, lo=400, hi=7000), 1.95, 0.6)
add(whoosh(1.4, rise=True, lo=200, hi=9000), 3.1, 0.5)
# start lights
for i in range(5):
    add(beep(880), 3.0 + i * 0.25, 1.0)
add(engine(3.0, 4.5, 60, 230, 0.32), 3.0, 1.0, -0.1)
# LIGHTS OUT
add(impact(), 4.5, 0.9)
add(engine(4.5, 6.2, 260, 330, 0.18), 4.5, 1.0, 0.2)


def groove(t0, t1, full=True):
    b = t0
    while b < t1 - 1e-6:
        beat_i = round((b - 4.5) / BEAT)
        bar = int(((b - 4.5) // 2) % 4)
        root, chord = PROG[bar]
        add(kick(1.0), b, 0.9)
        if beat_i % 2 == 1:
            add(clap(), b, 1.0, 0.05)
        add(hat(), b + BEAT / 2, 0.9, 0.3)
        if full:
            add(hat(), b + BEAT / 4, 0.35, -0.3)
            add(hat(), b + 3 * BEAT / 4, 0.35, -0.3)
        # bass: root on the offbeats
        add(bass(root - 12, BEAT / 2 * 0.9), b + BEAT / 2, 1.0)
        # arp
        for k in range(4):
            m = chord[(beat_i * 4 + k) % len(chord)] + 12
            add(pluck(m, 0.3), b + k * BEAT / 4, 0.55, 0.4 if k % 2 else -0.4)
        b += BEAT


def pads(t0, t1, cutoff=1600, gain=0.6):
    t = t0
    while t < t1 - 1e-6:
        bar = int(((t - 4.5) // 2) % 4)
        length = min(2.0, t1 - t)
        add(pad(PROG[bar][1], length + 0.3, cutoff), t, gain)
        t += 2.0


groove(4.5, 17.0)
pads(4.5, 17.0, 1800, 0.45)
# breakdown 17–19
pads(17.0, 19.0, 900, 0.8)
for k in range(16):
    add(pluck(PROG[k // 8 % 4][1][k % 5] + 12, 0.5, 1500), 17.0 + k * BEAT / 4, 0.4, 0.5 if k % 2 else -0.5)
for k in range(8):
    add(clap(), 18.5 + k * BEAT / 8, 0.25 + k * 0.08)
add(whoosh(1.6, rise=True, lo=200, hi=10000), 17.4, 0.55)
# second drop 19–22.5 with a passing engine
add(impact(), 19.0, 0.6)
groove(19.0, 22.5)
pads(19.0, 22.5, 2000, 0.45)
pas = engine(19.0, 20.5, 340, 300, 0.3)
pas *= np.linspace(1, 0.2, len(pas))
import os
_clip = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'clip', 'onboard.wav')
if os.path.exists(_clip):
    # the onboard clip's own sound (sped up like the picture), under the music
    with wave.open(_clip) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()).astype(float) / 32768
    a = a.mean(1)
    a = a / (np.max(np.abs(a)) + 1e-9)
    n = len(a)
    a *= np.minimum(1, np.arange(n) / (0.03 * SR)) * np.minimum(1, (n - np.arange(n)) / (0.12 * SR))
    add(a, 19.0, 0.55)
    add(pas, 19.0, 0.35, 0.3)
else:
    add(pas, 19.0, 1.0, 0.3)
# end card
add(impact(), 22.5, 0.7)
add(pad([57, 64, 67, 71, 76], 3.6, cutoff=2200), 22.9, 0.8)
for k, m in enumerate([69, 72, 76, 79, 81]):
    add(pluck(m + 12, 0.9, 6000), 23.0 + k * 0.06, 0.6, (k - 2) * 0.25)
for k in range(20):
    add(tick(), 24.0 + k * 0.035, 0.6)

# transition sweeps
for at, ln, rise in ((6.55, 0.45, True), (8.45, 0.55, True), (6.95, 0.12, False), (7.45, 0.12, False), (7.95, 0.12, False), (11.75, 0.35, True), (12.55, 0.45, False), (14.45, 0.55, True),
                     (16.55, 0.5, False), (18.7, 0.3, True), (20.45, 0.5, False), (22.15, 0.35, True)):
    add(whoosh(ln, rise=rise, lo=300, hi=8000), at, 0.45)
# radio blips, typing
add(beep(1200, 0.07), 11.0, 0.8)
add(beep(1200, 0.07), 11.1, 0.8)
add(radio(11.15, 12.05), 11.15, 1.0, -0.2)
line = 'Nächster Halt: Monza.'
for i in range(len(line)):
    k = 1 - (1 - i / len(line)) ** (1 / 3)  # inverse of the ease used for the reveal
    add(tick(), 13.05 + 1.05 * k, 0.5, 0.2)
for i in range(36):
    add(tick(), 21.0 + i * 0.033, 0.35, -0.2)

# ---------------------------------------------------------------- reverb + master
ir_n = int(1.8 * SR)
ir = rng.standard_normal(ir_n) * np.exp(-np.arange(ir_n) / SR * 3.2)
ir = fft_filter(ir, hi=5000)
ir /= np.sqrt(np.sum(ir ** 2))


def conv(x, h):
    m = len(x) + len(h)
    sz = 1 << (m - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, sz) * np.fft.rfft(h, sz), sz)[: len(x)]


wetL, wetR = conv(L, ir), conv(R, np.roll(ir, 331))
L2, R2 = L + 0.22 * wetL, R + 0.22 * wetR
fade = np.minimum(1, (DUR - t_all) / 0.6)
L2 *= fade
R2 *= fade
mix = np.stack([L2, R2], 1)
mix = np.tanh(mix / np.max(np.abs(mix)) * 1.8) * 0.89
pcm = (mix * 32767).astype(np.int16)
with wave.open(sys.argv[1] if len(sys.argv) > 1 else 'music.wav', 'wb') as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print('wrote', len(pcm) / SR, 's')
