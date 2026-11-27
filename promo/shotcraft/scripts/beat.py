"""节拍分析：求 BPM / 相位 / 能量结构，输出可用于分镜的拍号网格。
用法: python scripts/beat.py <audio> [start] [dur]
"""
import subprocess, sys, json, math
import numpy as np

FF = "E:/项目区域/workerbuddy2api/promo/node_modules/ffmpeg-static/ffmpeg.exe"
SR = 22050

def load(path, start=None, dur=None):
    cmd = [FF, "-hide_banner", "-loglevel", "error"]
    if start is not None:
        cmd += ["-ss", str(start)]
    if dur is not None:
        cmd += ["-t", str(dur)]
    cmd += ["-i", path, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0

def envelope(x, hop=256, win=1024):
    n = 1 + max(0, (len(x) - win) // hop)
    frames = np.lib.stride_tricks.as_strided(
        x, shape=(n, win), strides=(hop * 4, 4), writeable=False)
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)
    return rms

def onset_strength(env):
    d = np.diff(env)
    return np.maximum(d, 0)

def tempo(env, fps):
    o = onset_strength(env)
    o = o - o.mean()
    ac = np.correlate(o, o, mode="full")[len(o) - 1:]
    lo, hi = int(fps * 60 / 200), int(fps * 60 / 70)  # 70-200 BPM
    seg = ac[lo:hi]
    best = int(np.argmax(seg)) + lo
    bpm = 60.0 * fps / best
    # 相位：在候选拍网格上最大化 kick 能量
    return bpm, o

def phase(o, bpm, fps):
    period = 60.0 / bpm * fps
    best, bestscore = 0.0, -1
    for ph in np.arange(0, period, 0.25):
        grid = np.arange(ph, len(o) - 1, period)
        idx = np.round(grid).astype(int)
        s = float(o[idx].mean())
        if s > bestscore:
            bestscore, best = s, ph
    return best

def main():
    path = sys.argv[1]
    start = float(sys.argv[2]) if len(sys.argv) > 2 else None
    dur = float(sys.argv[3]) if len(sys.argv) > 3 else None
    x = load(path, start, dur)
    fps = SR / 256
    env = envelope(x)
    bpm, o = tempo(env, fps)
    ph = phase(o, bpm, fps)
    period = 60.0 / bpm * fps
    # 能量分段（每 2 秒）
    step = int(fps * 2)
    seg = [round(float(env[i:i + step].mean()), 4) for i in range(0, len(env) - step, step)]
    print(json.dumps({
        "duration_sec": round(len(x) / SR, 2),
        "fps_env": round(fps, 2),
        "bpm": round(bpm, 2),
        "beat_sec": round(60.0 / bpm, 4),
        "phase_frames_30fps": round(ph / fps * 30, 2),
        "energy_2s": seg,
    }, ensure_ascii=False))

main()
