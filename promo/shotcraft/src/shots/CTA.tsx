import React from 'react';
import { AbsoluteFill, Easing, useCurrentFrame } from 'remotion';
import { Stage } from '../components/Stage';
import { EggOrb } from '../components/Egg';
import { C, F, clamp, mulberry32 } from '../theme';

const out = Easing.bezier(0.16, 1, 0.3, 1);
const TITLE = 'WorkBuddy 中转站';

const rand = mulberry32(20261125);
const DOTS = Array.from({ length: 22 }, () => ({
  x: rand() * 1920,
  y: 1080 * rand() + 40,
  r: 1.6 + rand() * 3.4,
  sp: 0.18 + rand() * 0.5,
  o: 0.10 + rand() * 0.26,
}));

export const CTA: React.FC = () => {
  const f = useCurrentFrame();

  return (
    <Stage>
      <AbsoluteFill>
        {DOTS.map((d, i) => {
          const y = d.y - f * d.sp * 2.4;
          return (
            <span
              key={i}
              style={{
                position: 'absolute',
                left: d.x,
                top: ((y % 1200) + 1200) % 1200 - 60,
                width: d.r,
                height: d.r,
                borderRadius: 99,
                background: i % 3 === 0 ? C.accent : C.ink,
                opacity: d.o,
              }}
            />
          );
        })}
      </AbsoluteFill>

      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          top: 250,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 54,
        }}
      >
        <div style={{ opacity: out(clamp(f / 22)), transform: `scale(${0.92 + 0.08 * out(clamp(f / 22))})` }}>
          <EggOrb size={218} spin={f * 0.5} glow={0.8} />
        </div>
        <div>
          <div style={{ display: 'flex', gap: 2 }}>
            {TITLE.split('').map((ch, i) => {
              const p = out(clamp((f - 6 - i * 2.6) / 20));
              return (
                <span
                  key={i}
                  style={{
                    fontFamily: F.serif,
                    fontSize: 112,
                    fontWeight: 600,
                    color: C.ink,
                    opacity: p,
                    transform: `translateY(${(1 - p) * 34}px)`,
                    filter: `blur(${(1 - p) * 9}px)`,
                    display: 'inline-block',
                  }}
                >
                  {ch}
                </span>
              );
            })}
          </div>
          <div
            style={{
              fontFamily: F.mono,
              fontSize: 21,
              letterSpacing: 7,
              color: C.muted,
              marginTop: 10,
              opacity: clamp((f - 26) / 16),
            }}
          >
            WORKBUDDY RELAY · AI 模型中转
          </div>
        </div>
      </div>

      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          top: 690,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: 22,
        }}
      >
        <div style={{ fontSize: 40, color: C.ink2, opacity: clamp((f - 34) / 16) }}>
          把账号池和本地模型缝在一起
        </div>
        <div
          style={{
            width: 640,
            height: 2,
            background: `linear-gradient(90deg, transparent, rgba(23,22,15,.28), transparent)`,
            transform: `scaleX(${out(clamp((f - 26) / 22))})`,
          }}
        />
        <div
          style={{
            fontFamily: F.mono,
            fontSize: 64,
            fontWeight: 700,
            color: C.accent,
            letterSpacing: 1,
            opacity: clamp((f - 44) / 20),
            transform: `translateY(${(1 - clamp((f - 44) / 22)) * 16}px)`,
          }}
        >
          your-relay.example.com
        </div>
        <div
          style={{
            fontFamily: F.mono,
            fontSize: 22,
            color: C.faint,
            letterSpacing: 2,
            opacity: clamp((f - 58) / 18),
          }}
        >
          一个 base_url · 17 个模型 · 现在就能用
        </div>
      </div>
    </Stage>
  );
};
