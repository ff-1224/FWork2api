"""渲后回测：切点是否落在拍上 / SFX 峰值是否对帧。
用法: python scripts/check_beats.py <video.mp4> [beatF]
"""
import json, subprocess, sys
import numpy as np

FF = "E:/项目区域/workerbuddy2api/promo/node_modules/ffmpeg-static/ffmpeg.exe"
SR = 22050
HOP = 256

def load(video):
    raw = subprocess.run(
        [FF, "-hide_banner", "-loglevel", "error", "-i", video, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
        capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0

def env(x):
    n = 1 + max(0, (len(x) - 1024) // HOP)
    fr = np.lib.stride_tricks.as_strided(x, shape=(n, 1024), strides=(HOP * 4, 4), writeable=False)
    return np.sqrt((fr ** 2).mean(axis=1) + 1e-12)

def main():
    video = sys.argv[1]
    beatF = float(sys.argv[2]) if len(sys.argv) > 2 else 14.628
    x = load(video)
    e = env(x)
    fps = SR / HOP           # 86.13 env fps
    step = fps / 30.0        # env frames per video frame
    cuts = [0, 117, 234, 351, 527, 644, 761, 878]
    out = []
    for c in cuts:
        i = int(c * step)
        lo, hi = max(0, i - int(3 * step)), min(len(e), i + int(3 * step))
        if hi <= lo:
            continue
        local = e[lo:hi]
        peak = lo + int(np.argmax(local))
        peak_frame = peak / step
        out.append({"cut": c, "peak_frame": round(peak_frame, 1), "offset_f": round(peak_frame - c, 1)})
    # 拍网格覆盖率：把包络峰值与 beatF 网格比对
    d = np.diff(e)
    o = np.maximum(d, 0)
    o = o - o.mean()
    ac = np.correlate(o, o, mode="full")[len(o) - 1:]
    lo_b, hi_b = int(fps * 60 / 200), int(fps * 60 / 70)
    lag = int(np.argmax(ac[lo_b:hi_b])) + lo_b
    bpm = 60.0 * fps / lag
    print(json.dumps({
        "duration_sec": round(len(x) / SR, 2),
        "detected_bpm": round(bpm, 2),
        "beat_frames_30fps": round(60 / bpm * 30, 2),
        "cuts": out,
    }, ensure_ascii=False, indent=2))

main()
