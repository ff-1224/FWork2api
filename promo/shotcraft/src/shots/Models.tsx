import React from 'react';
import { AbsoluteFill, Easing, useCurrentFrame } from 'remotion';
import { Caption, CornerMark, Stage } from '../components/Stage';
import { C, F, clamp, hash } from '../theme';

const out = Easing.bezier(0.16, 1, 0.3, 1);

type M = { name: string; mult: string; fam: string; hot?: boolean };
const MODELS: M[] = [
  { name: 'wb-ultra', mult: '1.00x', fam: '自研 · 复杂推理', hot: true },
  { name: 'Kimi K3', mult: '1.62x', fam: '月之暗面' },
  { name: 'DeepSeek V4 Pro', mult: '0.51x', fam: '深度求索' },
  { name: 'GLM-5.3', mult: '0.69x', fam: '智谱' },
  { name: 'wb-balanced', mult: '0.50x', fam: '自研 · 日常主力', hot: true },
  { name: 'Kimi K3.1 Pro', mult: '0.97x', fam: '月之暗面' },
  { name: 'GLM-5.2 夜间', mult: '0.79x', fam: '智谱' },
  { name: 'Kimi K2.8 预览', mult: '0.77x', fam: '月之暗面' },
  { name: 'Step-5 预览', mult: '0.33x', fam: '阶跃星辰' },
  { name: 'Hy4', mult: '0.29x', fam: '腾讯混元' },
  { name: 'wb-fast', mult: '0.15x', fam: '自研 · 高并发', hot: true },
  { name: 'Xiaomi MiMo-V2.6', mult: '0.13x', fam: '小米' },
  { name: 'DeepSeek 4.1 Flash', mult: '0.11x', fam: '深度求索' },
  { name: 'GLM-5.3-Flash', mult: '0.08x', fam: '智谱' },
  { name: 'MiniMax M3.1 Flash', mult: '0.08x', fam: 'MiniMax' },
  { name: 'Space-Bunny', mult: '0.08x', fam: '轻量对话' },
  { name: 'Hy4 Flash', mult: '免费', fam: '腾讯混元 · 免费档' },
];

// 发牌顺序：确定性打散，越往后越密（硬加速）
const order = MODELS.map((m, i) => ({ i, r: hash(m.name) % 1000 }))
  .sort((a, b) => a.r - b.r)
  .map((x) => x.i);
const dealRank: Record<number, number> = {};
order.forEach((idx, rank) => {
  dealRank[idx] = rank;
});

const COLS = 3;
const CW = 520;
const CH = 96;
const GX = 18;
const GY = 14;
const X0 = 162;
const Y0 = 300;

/** 第 rank 张牌开始下落的帧（发牌式硬加速：间隔 4.6f → 2.4f） */
export const dealStartAt = (rank: number) => 18 + 4.6 * rank - 0.055 * rank * rank;
export const DEAL_COUNT = MODELS.length;

export const Models: React.FC = () => {
  const f = useCurrentFrame();

  return (
    <Stage>
      <div style={{ position: 'absolute', left: 130, top: 92 }}>
        <div style={{ fontFamily: F.mono, fontSize: 19, letterSpacing: 4, color: C.accent, marginBottom: 12 }}>
          17 MODELS READY
        </div>
        <div style={{ fontFamily: F.serif, fontSize: 60, fontWeight: 600, color: C.ink }}>
          17 个模型，一个 key 全打通
        </div>
      </div>

      <div
        style={{
          position: 'absolute',
          right: 130,
          top: 128,
          fontFamily: F.mono,
          fontSize: 20,
          color: C.faint,
          letterSpacing: 1.6,
        }}
      >
        倍率公开 · 按量扣费
      </div>

      {/* 空槽：注明元素落进真实格位 */}
      {MODELS.map((m, i) => {
        const col = i % COLS;
        const row = Math.floor(i / COLS);
        return (
          <div
            key={`slot-${m.name}`}
            style={{
              position: 'absolute',
              left: X0 + col * (CW + GX),
              top: Y0 + row * (CH + GY),
              width: CW,
              height: CH,
              borderRadius: 16,
              border: `1px dashed rgba(23,22,15,.13)`,
            }}
          />
        );
      })}

      {MODELS.map((m, i) => {
        const col = i % COLS;
        const row = Math.floor(i / COLS);
        const rank = dealRank[i];
        const start = dealStartAt(rank);
        const p = out(clamp((f - start) / 17));
        const tx = X0 + col * (CW + GX);
        const ty = Y0 + row * (CH + GY);
        const fromX = 1560 + rank * 5;
        const fromY = 1180 + rank * 3;
        const x = fromX + (tx - fromX) * p;
        const y = fromY + (ty - fromY) * p;
        const rot = (1 - p) * (8 + (rank % 5) * 2);
        return (
          <div
            key={m.name}
            style={{
              position: 'absolute',
              left: 0,
              top: 0,
              width: CW,
              height: CH,
              transform: `translate(${x}px, ${y}px) rotate(${rot}deg) scale(${0.92 + 0.08 * p})`,
              opacity: clamp(p * 1.6),
              background: m.hot ? C.card : '#fffdf8',
              border: `1px solid ${m.hot ? 'rgba(244,86,30,.34)' : C.line}`,
              borderRadius: 16,
              boxShadow: `0 ${12 + 12 * (1 - p)}px ${22 + 16 * (1 - p)}px -16px rgba(23,22,15,${0.30 * p})`,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: '0 24px',
              overflow: 'hidden',
            }}
          >
            <div>
              <div style={{ fontSize: 30, fontWeight: 650, color: C.ink, letterSpacing: -0.2 }}>{m.name}</div>
              <div style={{ fontSize: 17, color: C.faint, marginTop: 5 }}>{m.fam}</div>
            </div>
            <div
              style={{
                fontFamily: F.mono,
                fontSize: 27,
                fontWeight: 600,
                color: m.mult === '免费' ? C.teal : C.accent,
              }}
            >
              {m.mult}
            </div>
          </div>
        );
      })}

      <Caption text="倍率写在卡片上，没有隐藏加价" opacity={clamp((f - 108) / 20)} />
      <CornerMark />
    </Stage>
  );
};
