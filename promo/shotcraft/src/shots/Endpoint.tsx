import React from 'react';
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from 'remotion';
import { Stage, CornerMark, Caption } from '../components/Stage';
import { C, F, clamp } from '../theme';

const out = Easing.bezier(0.16, 1, 0.3, 1);
const pop = Easing.bezier(0.34, 1.56, 0.64, 1);

const CLIENTS = [
  { name: 'Cursor', note: 'IDE 内联对话' },
  { name: 'Claude Code', note: '终端 Agent' },
  { name: 'Codex CLI', note: '命令行' },
  { name: 'Cherry Studio', note: '桌面客户端' },
];

const MODELS = [
  ['wb-ultra', '1.00x'],
  ['Kimi K3', '1.62x'],
  ['DeepSeek V4 Pro', '0.51x'],
  ['GLM-5.3', '0.69x'],
  ['wb-balanced', '0.50x'],
  ['Kimi K3.1 Pro', '0.97x'],
  ['GLM-5.2 夜间', '0.79x'],
  ['Kimi K2.8 预览', '0.77x'],
  ['Step-5 预览', '0.33x'],
  ['Hy4', '0.29x'],
  ['wb-fast', '0.15x'],
  ['Xiaomi MiMo-V2.6', '0.13x'],
  ['DeepSeek 4.1 Flash', '0.11x'],
  ['GLM-5.3-Flash', '0.08x'],
  ['MiniMax M3.1 Flash', '0.08x'],
  ['Space-Bunny', '0.08x'],
  ['Hy4 Flash', '免费'],
];

const Flow: React.FC<{ f: number; show: number }> = ({ f, show }) => {
  if (show <= 0) return null;
  const chipsY = CLIENTS.map((_, i) => 332 + i * 88);
  const busX = 500;
  const cardX = 566;
  const cardMidY = 500;
  const gridX = 1112;
  const gridY = [366, 520, 674];

  return (
    <svg width={1920} height={1080} style={{ position: 'absolute', inset: 0, overflow: 'visible' }}>
      <defs>
        <linearGradient id="flowGrad" x1="0" x2="1">
          <stop offset="0%" stopColor={C.accent} stopOpacity="0.16" />
          <stop offset="100%" stopColor={C.accent} stopOpacity="0.75" />
        </linearGradient>
      </defs>
      {chipsY.map((y, i) => {
        const p = clamp((show - i * 3) / 18);
        const x1 = 430;
        const len = (busX - x1) * p;
        const t = ((f * 0.045 + i * 0.19) % 1);
        return (
          <g key={i}>
            <line x1={x1} y1={y} x2={x1 + len} y2={y} stroke="rgba(23,22,15,.22)" strokeWidth={1.6} strokeDasharray="5 7" />
            {p > 0.9 && <circle cx={x1 + len * t} cy={y} r={4.2} fill={C.accent} />}
          </g>
        );
      })}
      <line
        x1={busX}
        y1={chipsY[0]}
        x2={busX}
        y2={chipsY[0] + (chipsY[3] - chipsY[0]) * clamp((show - 10) / 16)}
        stroke="rgba(244,86,30,.55)"
        strokeWidth={2}
      />
      {clamp((show - 26) / 14) > 0 && (
        <>
          <line x1={busX} y1={cardMidY} x2={busX + (cardX - busX) * clamp((show - 26) / 14)} y2={cardMidY} stroke={C.accent} strokeWidth={2.4} />
          {gridY.map((y, i) => {
            const p = clamp((show - 54 - i * 4) / 16);
            const t = ((f * 0.05 + i * 0.27) % 1) * p;
            return (
              <g key={y}>
                <line x1={1018} y1={cardMidY} x2={1018 + (gridX - 1018) * p} y2={cardMidY + (y - cardMidY) * p} stroke="url(#flowGrad)" strokeWidth={2} />
                {p > 0.5 && (
                  <circle cx={1018 + (gridX - 1018) * t} cy={cardMidY + (y - cardMidY) * t} r={5} fill={C.accent} />
                )}
              </g>
            );
          })}
        </>
      )}
    </svg>
  );
};

export const Endpoint: React.FC = () => {
  const f = useCurrentFrame();
  const headIn = out(clamp(f / 18));

  return (
    <Stage>
      <div
        style={{
          position: 'absolute',
          left: 96,
          top: 84,
          opacity: headIn,
          transform: `translateY(${(1 - headIn) * 18}px)`,
        }}
      >
        <div style={{ fontFamily: F.mono, fontSize: 19, letterSpacing: 4, color: C.accent, marginBottom: 14 }}>
          ONE ENDPOINT
        </div>
        <div style={{ fontFamily: F.serif, fontSize: 62, fontWeight: 600, color: C.ink, letterSpacing: 0 }}>
          一个 base_url，接住全部模型
        </div>
      </div>

      <Flow f={f} show={f} />

      {/* 左：客户端 */}
      <div style={{ position: 'absolute', left: 96, top: 282, fontFamily: F.mono, fontSize: 18, letterSpacing: 2, color: C.faint }}>
        你的客户端
      </div>
      {CLIENTS.map((c, i) => {
        const p = out(clamp((f - 6 - i * 4) / 18));
        return (
          <div
            key={c.name}
            style={{
              position: 'absolute',
              left: 96,
              top: 312 + i * 88,
              width: 334,
              height: 76,
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'center',
              padding: '0 22px',
              gap: 3,
              background: C.card,
              border: `1px solid ${C.line}`,
              borderRadius: 14,
              boxShadow: '0 12px 26px -18px rgba(23,22,15,.45)',
              opacity: p,
              transform: `translateX(${(1 - p) * -26}px)`,
            }}
          >
            <div style={{ fontSize: 25, fontWeight: 650, color: C.ink }}>{c.name}</div>
            <div style={{ fontSize: 17, color: C.faint }}>{c.note}</div>
          </div>
        );
      })}

      {/* 中：中转核心 */}
      {(() => {
        const p = pop(clamp((f - 20) / 22));
        return (
          <div
            style={{
              position: 'absolute',
              left: 566,
              top: 320,
              width: 452,
              height: 360,
              borderRadius: 26,
              background: `linear-gradient(150deg, ${C.accent} 0%, #ff7a35 52%, ${C.accent2} 100%)`,
              boxShadow: '0 40px 80px -34px rgba(244,86,30,.62)',
              transform: `scale(${0.9 + 0.1 * p})`,
              opacity: clamp((f - 20) / 12),
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'center',
              padding: '0 40px',
              color: '#fff',
              overflow: 'hidden',
            }}
          >
            <div
              style={{
                position: 'absolute',
                right: -70,
                top: -70,
                width: 260,
                height: 260,
                borderRadius: '50%',
                border: '1px solid rgba(255,255,255,.34)',
                opacity: 0.7,
              }}
            />
            <div style={{ position: 'absolute', right: -110, top: -110, width: 340, height: 340, borderRadius: '50%', border: '1px solid rgba(255,255,255,.18)' }} />
            <div style={{ fontFamily: F.mono, fontSize: 17, letterSpacing: 5, opacity: 0.82 }}>WORKBUDDY RELAY</div>
            <div style={{ fontFamily: F.serif, fontSize: 46, fontWeight: 600, marginTop: 10, letterSpacing: 1 }}>中转核心</div>
            <div style={{ fontFamily: F.mono, fontSize: 24, marginTop: 22, opacity: 0.95, letterSpacing: 0.4 }}>
              your-relay.example.com
            </div>
            <div style={{ fontSize: 18, marginTop: 8, opacity: 0.7 }}>OpenAI 兼容 · 秒级切换</div>
          </div>
        );
      })()}

      {/* 中：两条入口 */}
      {[
        { k: '/v1', v: '标准分组' },
        { k: '/work/v1', v: 'Work 分组' },
      ].map((it, i) => {
        const p = out(clamp((f - 42 - i * 5) / 16));
        return (
          <div
            key={it.k}
            style={{
              position: 'absolute',
              left: 566 + i * 232,
              top: 706,
              width: 220,
              height: 62,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 9,
              background: C.card,
              border: `1px solid ${C.line}`,
              borderRadius: 999,
              opacity: p,
              transform: `translateY(${(1 - p) * 12}px)`,
            }}
          >
            <span style={{ fontFamily: F.mono, fontSize: 21, color: C.accent, fontWeight: 600 }}>{it.k}</span>
            <span style={{ fontSize: 17, color: C.muted }}>{it.v}</span>
          </div>
        );
      })}

      {/* 右：模型网格 */}
      <div style={{ position: 'absolute', left: 1112, top: 282, fontFamily: F.mono, fontSize: 18, letterSpacing: 2, color: C.faint }}>
        17 个在架模型 · 40+ 上游
      </div>
      {MODELS.map(([name, mult], i) => {
        const col = i % 3;
        const row = Math.floor(i / 3);
        // 发牌式加速：越往后间隔越小
        const start = 50 + row * 5 + col * 1.6 + i * 0.5;
        const p = out(clamp((f - start) / 16));
        return (
          <div
            key={name}
            style={{
              position: 'absolute',
              left: 1112 + col * 228,
              top: 306 + row * 78,
              width: 216,
              height: 66,
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'center',
              padding: '0 14px',
              gap: 2,
              background: C.card,
              border: `1px solid ${C.line}`,
              borderRadius: 12,
              opacity: p,
              transform: `translateY(${(1 - p) * 18}px) scale(${0.96 + 0.04 * p})`,
            }}
          >
            <div style={{ fontSize: 19, fontWeight: 600, color: C.ink, whiteSpace: 'nowrap' }}>{name}</div>
            <div style={{ fontFamily: F.mono, fontSize: 15, color: C.accent }}>{mult}</div>
          </div>
        );
      })}

      <CornerMark />
      <Caption text="客户端不用改，换个地址就能用" opacity={clamp((f - 70) / 20)} />
    </Stage>
  );
};
