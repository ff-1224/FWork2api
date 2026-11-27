import React from 'react';
import { AbsoluteFill, Easing, useCurrentFrame } from 'remotion';
import { GridLines, Stage } from '../components/Stage';
import { Odometer } from '../components/Odometer';
import { C, F, clamp } from '../theme';

const out = Easing.bezier(0.16, 1, 0.3, 1);

const STATS = [
  { v: '17', unit: '个', label: '在架模型全部可调用', sub: '逐个发真实请求验证' },
  { v: '1.40', unit: 's', label: '最快一次端到端', sub: '首字返回实测' },
  { v: '40', unit: '+', label: '条上游通道', sub: '单一模型可热切换' },
  { v: '12299', unit: '分', label: '号池积分合计', sub: '6 个账号汇总 · 3 个可用' },
];

export const Numbers: React.FC = () => {
  const f = useCurrentFrame();
  const head = out(clamp(f / 20));

  return (
    <Stage dark>
      <GridLines color="rgba(255,255,255,0.055)" size={96} />
      <AbsoluteFill
        style={{
          background:
            'radial-gradient(760px 520px at 12% 86%, rgba(244,86,30,0.18), transparent 62%)',
        }}
      />

      <div style={{ position: 'absolute', left: 130, top: 118, opacity: head }}>
        <div style={{ fontFamily: F.mono, fontSize: 19, letterSpacing: 4, color: C.accent2 }}>
          MEASURED TODAY
        </div>
        <div style={{ fontFamily: F.serif, fontSize: 62, fontWeight: 600, color: C.darkInk, marginTop: 14 }}>
          不是宣传语，是今天的实测
        </div>
      </div>

      <div
        style={{
          position: 'absolute',
          left: 130,
          right: 130,
          top: 372,
          display: 'flex',
          gap: 0,
        }}
      >
        {STATS.map((s, i) => {
          const p = out(clamp((f - 8 - i * 4) / 18));
          return (
            <div
              key={s.label}
              style={{
                flex: 1,
                paddingRight: 34,
                borderLeft: i === 0 ? 'none' : '1px solid rgba(255,255,255,0.10)',
                paddingLeft: i === 0 ? 0 : 40,
                opacity: p,
                transform: `translateY(${(1 - p) * 26}px)`,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'flex-end', gap: 6, height: 190 }}>
                <Odometer value={s.v} start={8 + i * 4} duration={26} size={132} color={C.darkInk} />
                <span
                  style={{
                    fontFamily: F.mono,
                    fontSize: 40,
                    color: C.accent,
                    fontWeight: 600,
                    lineHeight: '150px',
                  }}
                >
                  {s.unit}
                </span>
              </div>
              <div
                style={{
                  width: 56,
                  height: 3,
                  background: C.accent,
                  margin: '18px 0 20px',
                  transform: `scaleX(${p})`,
                  transformOrigin: 'left',
                }}
              />
              <div style={{ fontSize: 30, fontWeight: 600, color: 'rgba(242,240,232,0.94)' }}>{s.label}</div>
              <div style={{ fontFamily: F.mono, fontSize: 19, color: C.darkMuted, marginTop: 8 }}>{s.sub}</div>
            </div>
          );
        })}
      </div>

      <div
        style={{
          position: 'absolute',
          left: 130,
          right: 130,
          bottom: 96,
          display: 'flex',
          justifyContent: 'space-between',
          fontFamily: F.mono,
          fontSize: 19,
          color: 'rgba(242,240,232,0.50)',
          opacity: clamp((f - 70) / 24),
        }}
      >
        <span>测试时间 2026-11-25 · max_tokens=24 最小请求</span>
        <span>经本站 /v1/chat/completions 转发</span>
      </div>
    </Stage>
  );
};
