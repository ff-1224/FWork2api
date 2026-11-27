// 视觉 tokens：全部取自站点真实设计系统（web/assets/app.css 浅色主题）
export const C = {
  paper: '#f4f1e9',
  paper2: '#eae5d9',
  card: '#fffdf8',
  card2: '#f8f5ec',
  ink: '#17160f',
  ink2: '#3b3931',
  muted: '#78746a',
  faint: '#a6a19a',
  line: 'rgba(23,22,15,0.10)',
  line2: 'rgba(23,22,15,0.06)',
  accent: '#f4561e',
  accent2: '#ffb224',
  accentSoft: '#ffe7d9',
  teal: '#0d7f6b',
  blue: '#2e5bff',
  violet: '#7a4dff',
  ok: '#0c8a58',
  dark: '#0d0f12',
  dark2: '#15181d',
  darkCard: '#181b21',
  darkLine: 'rgba(255,255,255,0.10)',
  darkInk: '#f2f0e8',
  darkMuted: '#9a978e',
} as const;

export const F = {
  sans: '"Inter","PingFang SC","Microsoft YaHei",system-ui,-apple-system,"Segoe UI",sans-serif',
  serif: '"Songti SC","STSong","Noto Serif SC","SimSun",Georgia,serif',
  mono: '"JetBrains Mono","SFMono-Regular",Consolas,"Liberation Mono",monospace',
} as const;

// 动效性格 tokens：活力大胆（tech / startup）→ 18f 主时长、y1 过冲、硬加速
export const MOTION = {
  enter: 18,
  overshoot: 1.12,
  squash: 0.25,
} as const;

export const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));

// 确定性伪随机（禁 Math.random）
export function mulberry32(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const hash = (s: string) => {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
};
