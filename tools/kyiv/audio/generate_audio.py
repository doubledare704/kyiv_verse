"""Generate compact static `.m4a` (AAC) SFX and seamless loop assets for Kyiv Verse.

Uses Python + NumPy for deterministic procedural foley/music synthesis and
macOS `afconvert` (AAC in `.m4a` container) for universal browser playback.
All files are written to `public/audio/` with peak normalization below 0 dBFS.

Run:
  python3 tools/kyiv/audio/generate_audio.py
"""

from __future__ import annotations

import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

SR = 44100
REPO_ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = REPO_ROOT / "public" / "audio"


def _rng(seed: int) -> np.random.Generator:
    return np.random.default_rng(seed)


def _normalize(x: np.ndarray, peak_db: float = -1.5) -> np.ndarray:
    peak = float(np.max(np.abs(x)))
    if peak < 1e-8:
        return x
    target = 10.0 ** (peak_db / 20.0)
    return (x * (target / peak)).astype(np.float32)


def _bandpass_fft(x: np.ndarray, f_low: float, f_high: float) -> np.ndarray:
    n = x.shape[0]
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    mask = np.ones_like(freqs)
    if f_low > 0:
        w = max(20.0, f_low * 0.25)
        mask *= np.clip((freqs - (f_low - w)) / (2.0 * w), 0.0, 1.0)
    if f_high < SR * 0.5:
        w = max(40.0, f_high * 0.22)
        mask *= np.clip(((f_high + w) - freqs) / (2.0 * w), 0.0, 1.0)
    spec = np.fft.rfft(x, axis=0)
    if x.ndim == 2:
        spec *= mask[:, None]
    else:
        spec *= mask
    return np.fft.irfft(spec, n=n, axis=0).astype(np.float32)


def _lowpass_fft(x: np.ndarray, cutoff: float) -> np.ndarray:
    return _bandpass_fft(x, 0.0, cutoff)


def _highpass_fft(x: np.ndarray, cutoff: float) -> np.ndarray:
    return _bandpass_fft(x, cutoff, SR * 0.5)


def _pink_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    white = rng.standard_normal(n).astype(np.float32)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    scale = 1.0 / np.maximum(freqs, 25.0) ** 0.5
    scale[0] = 0.0
    out = np.fft.irfft(spec * scale, n=n).astype(np.float32)
    return _normalize(out, -3.0)


def _brown_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    white = rng.standard_normal(n).astype(np.float32)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    scale = 1.0 / np.maximum(freqs, 20.0) ** 0.95
    scale[0] = 0.0
    out = np.fft.irfft(spec * scale, n=n).astype(np.float32)
    return _normalize(out, -3.0)


def _seamless_loop(x: np.ndarray, crossfade_sec: float = 0.35) -> np.ndarray:
    fade_n = min(int(crossfade_sec * SR), x.shape[0] // 4)
    if fade_n <= 0:
        return x
    t = np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
    fade_in = np.sin(0.5 * np.pi * t)
    fade_out = np.cos(0.5 * np.pi * t)
    if x.ndim == 2:
        fade_in = fade_in[:, None]
        fade_out = fade_out[:, None]
    head = x[:fade_n] * fade_in + x[-fade_n:] * fade_out
    body = x[fade_n:-fade_n]
    return np.concatenate([head, body], axis=0)


def _fade_edges(x: np.ndarray, fade_in_ms: float = 2.0, fade_out_ms: float = 12.0) -> np.ndarray:
    out = x.copy()
    fi = min(int(SR * fade_in_ms / 1000.0), out.shape[0] // 4)
    fo = min(int(SR * fade_out_ms / 1000.0), out.shape[0] // 3)
    if fi > 0:
        w = np.linspace(0.0, 1.0, fi, dtype=np.float32)
        out[:fi] *= w[:, None] if out.ndim == 2 else w
    if fo > 0:
        w = np.linspace(1.0, 0.0, fo, dtype=np.float32)
        out[-fo:] *= w[:, None] if out.ndim == 2 else w
    return out


def _sweep_sine(f0: float, f1: float, t: np.ndarray, curve: float = 1.0) -> np.ndarray:
    dur = float(t[-1]) if len(t) else 1.0
    u = np.clip(t / max(dur, 1e-6), 0.0, 1.0) ** curve
    freqs = f0 + (f1 - f0) * u
    phase = 2.0 * np.pi * np.cumsum(freqs) / SR
    return np.sin(phase).astype(np.float32)


def _encode_m4a(samples: np.ndarray, out_path: Path, bitrate: int = 96000) -> None:
    if samples.ndim == 1:
        pcm = np.clip(samples, -1.0, 1.0)
        channels = 1
    else:
        pcm = np.clip(samples, -1.0, 1.0)
        channels = pcm.shape[1]
    int16 = (pcm * 32767.0).astype("<i2")

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        wav_path = Path(tf.name)
    try:
        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(channels)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(int16.tobytes())

        cmd = [
            "afconvert",
            "-f", "m4af",
            "-d", "aac",
            "-b", str(bitrate),
            str(wav_path),
            str(out_path),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    finally:
        wav_path.unlink(missing_ok=True)


# --- One-shot SFX generators ---

def gen_web_shoot() -> np.ndarray:
    rng = _rng(101)
    n = int(0.24 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    # Mechanical wrist-shooter click
    click = np.exp(-t / 0.0055) * _highpass_fft(rng.standard_normal(n).astype(np.float32), 2600.0) * 0.65
    # Crisp Spider-Man "thwip" bandpassed noise burst
    burst_env = np.exp(-((t - 0.022) ** 2) / (2 * 0.018**2)) + 0.55 * np.exp(-t / 0.055)
    burst = _bandpass_fft(rng.standard_normal(n).astype(np.float32), 1100.0, 5200.0) * burst_env
    # Rapid elastic pitch snap
    snap = _sweep_sine(2100.0, 290.0, t, curve=0.45) * np.exp(-t / 0.048) * 0.7
    # Tail zip
    tail = _bandpass_fft(rng.standard_normal(n).astype(np.float32), 2400.0, 6800.0) * np.exp(-t / 0.08) * 0.25
    return _normalize(_fade_edges(click + burst * 0.95 + snap + tail, 1.0, 20.0), -1.5)


def gen_web_release() -> np.ndarray:
    rng = _rng(102)
    n = int(0.28 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    env = np.sin(np.pi * np.clip(t / 0.28, 0.0, 1.0) ** 0.7) * np.exp(-t / 0.16)
    whoosh = _bandpass_fft(rng.standard_normal(n).astype(np.float32), 450.0, 2800.0) * env
    whip = _sweep_sine(520.0, 145.0, t, curve=0.6) * np.exp(-t / 0.065) * 0.42
    return _normalize(_fade_edges(whoosh * 0.9 + whip, 2.0, 25.0), -2.0)


def gen_upswing_boost() -> np.ndarray:
    rng = _rng(103)
    n = int(0.42 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    env = np.sin(np.pi * np.clip(t / 0.42, 0.0, 1.0) ** 0.65)
    rush = _bandpass_fft(_pink_noise(n, rng), 350.0, 4600.0) * env * 0.9
    rise = _sweep_sine(260.0, 920.0, t, curve=0.8) * np.exp(-((t - 0.16) ** 2) / (2 * 0.10**2)) * 0.38
    chime = _sweep_sine(523.25, 1046.5, t, curve=1.2) * np.exp(-t / 0.22) * 0.18
    return _normalize(_fade_edges(rush + rise + chime, 4.0, 40.0), -1.8)


def gen_jump() -> np.ndarray:
    rng = _rng(104)
    n = int(0.22 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    whoosh_env = np.sin(np.pi * np.clip(t / 0.22, 0.0, 1.0) ** 0.55)
    whoosh = _bandpass_fft(_pink_noise(n, rng), 280.0, 2200.0) * whoosh_env * 0.85
    thump = _sweep_sine(135.0, 62.0, t, curve=0.7) * np.exp(-t / 0.055) * 0.48
    return _normalize(_fade_edges(whoosh + thump, 2.0, 20.0), -2.0)


def gen_land_soft() -> np.ndarray:
    rng = _rng(105)
    n = int(0.18 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    thud = _sweep_sine(125.0, 48.0, t, curve=0.5) * np.exp(-t / 0.042) * 0.95
    scuff = _bandpass_fft(rng.standard_normal(n).astype(np.float32), 500.0, 2600.0) * np.exp(-t / 0.025) * 0.35
    return _normalize(_fade_edges(thud + scuff, 1.0, 16.0), -2.5)


def gen_land_heavy() -> np.ndarray:
    rng = _rng(106)
    n = int(0.45 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    sub = _sweep_sine(118.0, 34.0, t, curve=0.4) * np.exp(-t / 0.14) * 1.1
    body = _lowpass_fft(rng.standard_normal(n).astype(np.float32), 420.0) * np.exp(-t / 0.085) * 0.75
    gravel = _bandpass_fft(rng.standard_normal(n).astype(np.float32), 1400.0, 6200.0) * np.exp(-t / 0.055) * 0.32
    return _normalize(_fade_edges(sub + body + gravel, 1.0, 35.0), -1.2)


def gen_footstep() -> np.ndarray:
    rng = _rng(107)
    n = int(0.11 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    tap = _sweep_sine(165.0, 68.0, t, curve=0.55) * np.exp(-t / 0.022) * 0.75
    grit = _bandpass_fft(rng.standard_normal(n).astype(np.float32), 900.0, 4200.0) * np.exp(-t / 0.016) * 0.55
    return _normalize(_fade_edges(tap + grit, 1.0, 12.0), -3.5)


def gen_wall_step() -> np.ndarray:
    rng = _rng(108)
    n = int(0.10 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    grip = _sweep_sine(240.0, 95.0, t, curve=0.5) * np.exp(-t / 0.018) * 0.7
    scrape = _bandpass_fft(rng.standard_normal(n).astype(np.float32), 1600.0, 5600.0) * np.exp(-t / 0.015) * 0.5
    return _normalize(_fade_edges(grip + scrape, 1.0, 10.0), -3.5)


def gen_skid() -> np.ndarray:
    rng = _rng(109)
    n = int(0.32 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    env = np.clip(t / 0.03, 0.0, 1.0) * np.exp(-t / 0.14)
    screech = _bandpass_fft(rng.standard_normal(n).astype(np.float32), 750.0, 3400.0) * env
    body = _lowpass_fft(_pink_noise(n, rng), 500.0) * env * 0.4
    return _normalize(_fade_edges(screech + body, 2.0, 28.0), -2.5)


def gen_metro_chime() -> np.ndarray:
    n = int(0.95 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    # Warm 3-note ascending Kyiv Metro-inspired bell chime (F4 -> A4 -> C5)
    notes = [(0.0, 349.23, 0.42), (0.16, 440.00, 0.45), (0.34, 523.25, 0.65)]
    out = np.zeros(n, dtype=np.float32)
    for start, freq, decay in notes:
        dt = np.maximum(0.0, t - start)
        active = (t >= start).astype(np.float32)
        env = active * (1.0 - np.exp(-dt / 0.008)) * np.exp(-dt / decay)
        tone = (
            np.sin(2.0 * np.pi * freq * dt) * 0.72
            + np.sin(2.0 * np.pi * freq * 2.0 * dt) * 0.22
            + np.sin(2.0 * np.pi * freq * 3.0 * dt) * 0.06
        )
        out += tone * env
    return _normalize(_fade_edges(out, 2.0, 60.0), -2.0)


def gen_ui_click() -> np.ndarray:
    n = int(0.07 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    tone = np.sin(2.0 * np.pi * 880.0 * t) * np.exp(-t / 0.012) * 0.65
    harm = np.sin(2.0 * np.pi * 1760.0 * t) * np.exp(-t / 0.006) * 0.35
    return _normalize(_fade_edges(tone + harm, 0.5, 8.0), -4.0)


# --- Seamless loop generators (stereo) ---

def gen_wind_rush() -> np.ndarray:
    rng_l, rng_r = _rng(201), _rng(202)
    raw_n = int(4.4 * SR)
    t = np.arange(raw_n, dtype=np.float32) / SR
    # Gentle slow stereo gust modulation
    lfo_l = 0.72 + 0.28 * np.sin(2.0 * np.pi * 0.45 * t)
    lfo_r = 0.72 + 0.28 * np.sin(2.0 * np.pi * 0.45 * t + 1.1)
    ch_l = _bandpass_fft(_pink_noise(raw_n, rng_l), 220.0, 2600.0) * lfo_l
    ch_r = _bandpass_fft(_pink_noise(raw_n, rng_r), 240.0, 2750.0) * lfo_r
    stereo = np.stack([ch_l, ch_r], axis=1)
    return _normalize(_seamless_loop(stereo, 0.4), -3.0)


def gen_web_tension() -> np.ndarray:
    rng = _rng(203)
    raw_n = int(2.9 * SR)
    t = np.arange(raw_n, dtype=np.float32) / SR
    fibers = _bandpass_fft(rng.standard_normal(raw_n).astype(np.float32), 680.0, 3200.0)
    mod = 0.65 + 0.35 * np.sin(2.0 * np.pi * 3.1 * t)
    hum = (
        np.sin(2.0 * np.pi * 112.0 * t + 0.3 * np.sin(2.0 * np.pi * 5.0 * t)) * 0.38
        + np.sin(2.0 * np.pi * 168.0 * t) * 0.22
    )
    mono = fibers * mod * 0.45 + hum
    stereo = np.stack([mono, np.roll(mono, 37)], axis=1)
    return _normalize(_seamless_loop(stereo, 0.4), -3.5)


def gen_city_ambience() -> np.ndarray:
    rng_l, rng_r = _rng(204), _rng(205)
    raw_n = int(6.5 * SR)
    t = np.arange(raw_n, dtype=np.float32) / SR
    # Warm distant Kyiv avenue murmur + subtle high breeze
    rumble_l = _lowpass_fft(_brown_noise(raw_n, rng_l), 320.0) * 0.85
    rumble_r = _lowpass_fft(_brown_noise(raw_n, rng_r), 340.0) * 0.85
    breeze_l = _bandpass_fft(_pink_noise(raw_n, rng_l), 350.0, 1400.0) * (0.28 + 0.1 * np.sin(2 * np.pi * 0.22 * t))
    breeze_r = _bandpass_fft(_pink_noise(raw_n, rng_r), 380.0, 1500.0) * (0.28 + 0.1 * np.sin(2 * np.pi * 0.22 * t + 0.9))
    stereo = np.stack([rumble_l + breeze_l, rumble_r + breeze_r], axis=1)
    return _normalize(_seamless_loop(stereo, 0.5), -3.5)


def gen_music_bed() -> np.ndarray:
    """8-second seamless 110 BPM atmospheric Spider-Verse-style traversal groove."""
    rng = _rng(206)
    bpm = 110.0
    beat_sec = 60.0 / bpm
    total_beats = 16  # 4 bars
    n = int(round(total_beats * beat_sec * SR))
    t = np.arange(n, dtype=np.float32) / SR

    out_l = np.zeros(n, dtype=np.float32)
    out_r = np.zeros(n, dtype=np.float32)

    # Chord progression: Dm9 -> Bbmaj7 -> Gm9 -> A7sus4
    chords = [
        [146.83, 220.00, 261.63, 329.63],  # Dm7/9 flavor
        [116.54, 174.61, 220.00, 293.66],  # Bbmaj7
        [196.00, 233.08, 293.66, 349.23],  # Gm7
        [110.00, 164.81, 196.00, 293.66],  # A7sus4
    ]
    bar_sec = 4.0 * beat_sec

    for bar_idx, freqs in enumerate(chords):
        s0 = int(bar_idx * bar_sec * SR)
        s1 = int(min(n, (bar_idx + 1) * bar_sec * SR))
        lt = np.arange(s1 - s0, dtype=np.float32) / SR
        dur = float(bar_sec)
        env = np.sin(np.pi * np.clip(lt / dur, 0.0, 1.0) ** 0.45) * 0.22
        pad_l = np.zeros_like(lt)
        pad_r = np.zeros_like(lt)
        for fi, f in enumerate(freqs):
            detune = 1.0 + (fi - 1.5) * 0.0018
            pad_l += np.sin(2.0 * np.pi * f * lt) + 0.22 * np.sin(2.0 * np.pi * f * 2.0 * lt)
            pad_r += np.sin(2.0 * np.pi * (f * detune) * lt + 0.4) + 0.22 * np.sin(2.0 * np.pi * f * 2.0 * lt)
        out_l[s0:s1] += pad_l * env * 0.26
        out_r[s0:s1] += pad_r * env * 0.26

        # Warm sub-bass pulse on beats 1 and 3
        bass_f = freqs[0] * 0.5
        for sub_beat in (0.0, 2.0):
            b0 = int((bar_idx * 4.0 + sub_beat) * beat_sec * SR)
            b_len = int(0.55 * beat_sec * SR)
            b1 = min(n, b0 + b_len)
            bt = np.arange(b1 - b0, dtype=np.float32) / SR
            b_env = (1.0 - np.exp(-bt / 0.012)) * np.exp(-bt / 0.28)
            sub = np.sin(2.0 * np.pi * bass_f * bt) * b_env * 0.46
            out_l[b0:b1] += sub
            out_r[b0:b1] += sub

    # Soft lo-fi kick on beats 0, 2.5, 3 and crisp hat on eighth notes
    for beat in range(total_beats):
        pos_in_bar = beat % 4
        for offset, strength in (
            [(0.0, 0.42)] if pos_in_bar in (0, 2) else []
        ) + ([(0.5, 0.28)] if pos_in_bar == 1 else []):
            k0 = int((beat + offset) * beat_sec * SR)
            k_len = min(int(0.18 * SR), n - k0)
            if k_len <= 0:
                continue
            kt = np.arange(k_len, dtype=np.float32) / SR
            kick = _sweep_sine(112.0, 42.0, kt, curve=0.35) * np.exp(-kt / 0.055) * strength
            out_l[k0:k0 + k_len] += kick
            out_r[k0:k0 + k_len] += kick

        for sub in (0.0, 0.5):
            h0 = int((beat + sub) * beat_sec * SR)
            h_len = min(int(0.045 * SR), n - h0)
            if h_len <= 0:
                continue
            ht = np.arange(h_len, dtype=np.float32) / SR
            gain = 0.075 if sub == 0.0 else 0.11
            hat = _highpass_fft(rng.standard_normal(h_len).astype(np.float32), 6500.0) * np.exp(-ht / 0.012) * gain
            pan = 0.65 if sub == 0.0 else 0.35
            out_l[h0:h0 + h_len] += hat * pan
            out_r[h0:h0 + h_len] += hat * (1.0 - pan)

    # Subtle gentle master lowpass for warm Spider-Verse vibe
    stereo = np.stack([out_l, out_r], axis=1)
    stereo = _lowpass_fft(stereo, 8500.0)
    return _normalize(stereo, -3.0)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    jobs: list[tuple[str, object, int]] = [
        ("web_shoot", gen_web_shoot, 64000),
        ("web_release", gen_web_release, 64000),
        ("upswing_boost", gen_upswing_boost, 64000),
        ("jump", gen_jump, 64000),
        ("land_soft", gen_land_soft, 64000),
        ("land_heavy", gen_land_heavy, 64000),
        ("footstep", gen_footstep, 48000),
        ("wall_step", gen_wall_step, 48000),
        ("skid", gen_skid, 64000),
        ("metro_chime", gen_metro_chime, 64000),
        ("ui_click", gen_ui_click, 48000),
        ("wind_rush", gen_wind_rush, 96000),
        ("web_tension", gen_web_tension, 96000),
        ("city_ambience", gen_city_ambience, 96000),
        ("music_bed", gen_music_bed, 112000),
    ]
    total_bytes = 0
    for name, fn, bitrate in jobs:
        samples = fn()  # type: ignore[operator]
        out_path = OUT_DIR / f"{name}.m4a"
        _encode_m4a(samples, out_path, bitrate=bitrate)
        sz = out_path.stat().st_size
        total_bytes += sz
        print(f"  {out_path.name:20s} {sz / 1024:6.1f} kB")
    print(f"Total audio size: {total_bytes / 1024:.1f} kB ({len(jobs)} files)")


if __name__ == "__main__":
    main()
