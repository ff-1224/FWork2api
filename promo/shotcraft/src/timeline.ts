// 时间线单一事实源：镜头表 / 转场 / 字幕 / 音效全部从这里派生
export const FPS = 30;
export const W = 1920;
export const H = 1080;

// BGM: bgm-tech-house.mp3 @123.05 BPM，实测 beat=14.628f，clip 内相位 8.19f
export const BEAT = 14.628;
export const b = (n: number) => Math.round(n * BEAT); // 拍号 → 帧
export const BGM_START_SEC = 16.27; // 让首个重拍正好落在第 0 帧

export type TransitionKind =
  | 'push-up'
  | 'push-left'
  | 'zoom'
  | 'paper'
  | 'iris'
  | 'cut';

export type Shot = {
  id: string;
  fromBeat: number;
  caption: string;
};

// 镜头起点全部锚在 8 拍 / 12 拍网格上
export const SHOTS = [
  { id: 'open', fromBeat: 0, caption: '' },
  { id: 'endpoint', fromBeat: 8, caption: '一个 base_url，两条入口' },
  { id: 'dashboard', fromBeat: 16, caption: '真实控制台 · 余额与调用实时可查' },
  { id: 'models', fromBeat: 24, caption: '17 个模型，倍率写在明面上' },
  { id: 'work', fromBeat: 36, caption: '账号池 · 每天 08:10 自动签到' },
  { id: 'numbers', fromBeat: 44, caption: '今天的实测数据' },
  { id: 'code', fromBeat: 52, caption: '改一行 base_url，别的都不动' },
  { id: 'cta', fromBeat: 60, caption: '' },
] as const;

export const TOTAL_BEATS = 68;
export const TRANSITION_FRAMES = 14;

// 每处转场：类型 + 是否配转场音
export const TRANSITIONS: { kind: TransitionKind; sfx?: string }[] = [
  { kind: 'push-up', sfx: 'whoosh-big' },
  { kind: 'zoom' },
  { kind: 'push-left', sfx: 'whoosh-fast' },
  { kind: 'paper', sfx: 'transition-soft' },
  { kind: 'iris', sfx: 'impact-cine' },
  { kind: 'push-up', sfx: 'whoosh-fast' },
  { kind: 'cut', sfx: 'transition-snap' },
];

/** 计算每个镜头的 [start, duration]，相邻镜头共享 TRANSITION_FRAMES 帧重叠 */
export function buildTimeline() {
  const starts = SHOTS.map((s) => b(s.fromBeat));
  const total = b(TOTAL_BEATS);
  return SHOTS.map((s, i) => {
    const start = starts[i];
    const next = i + 1 < starts.length ? starts[i + 1] : total;
    const dur = next - start + (i + 1 < starts.length ? TRANSITION_FRAMES : 0);
    return { ...s, index: i, start, dur };
  });
}

export const TIMELINE = buildTimeline();
export const TOTAL_FRAMES = b(TOTAL_BEATS);

export const shotStart = (id: string) => {
  const s = TIMELINE.find((x) => x.id === id);
  return s ? s.start : 0;
};
