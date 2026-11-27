import React from 'react';
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from 'remotion';
import { Stage, CornerMark } from '../components/Stage';
import { EggOrb } from '../components/Egg';
import { C, F, clamp } from '../theme';

const out = Easing.bezier(0.16, 1, 0.3, 1);
const TITLE = 'WorkBuddy 中转站';

export const Open: React.FC = () => {
  const f = useCurrentFrame();

  const orbIn = out(clamp(f / 30));
  const spin = f * 0.55;

  return (
    <Stage>
      <AbsoluteFill style={{ alignItems: 'center' }}>
        <div
          style={{
            position: 'absolute',
            top: 236,
            transform: `translateY(${(1 - orbIn) * 26}px) scale(${0.9 + 0.1 * orbIn})`,
            opacity: orbIn,
          }}
        >
          <EggOrb size={286} spin={spin} glow={orbIn} />
        </div>

        <div
          style={{
            position: 'absolute',
            top: 664,
            width: '100%',
            display: 'flex',
            justifyContent: 'center',
            gap: 4,
          }}
        >
          {TITLE.split('').map((ch, i) => {
            const start = 10 + i * 3.2;
            const p = out(clamp((f - start) / 24));
            return (
              <span
                key={i}
                style={{
                  fontFamily: F.serif,
                  fontSize: 138,
                  fontWeight: 600,
                  letterSpacing: 2,
                  color: C.ink,
                  display: 'inline-block',
                  transform: `translateY(${(1 - p) * 54}px)`,
                  opacity: p,
                  filter: `blur(${(1 - p) * 12}px)`,
                }}
              >
                {ch}
              </span>
            );
          })}
        </div>

        <div
          style={{
            position: 'absolute',
            top: 862,
            width: 560,
            height: 2,
            background: `linear-gradient(90deg, transparent, ${C.accent}, transparent)`,
            transform: `scaleX(${out(clamp((f - 40) / 22))})`,
          }}
        />

        <div
          style={{
            position: 'absolute',
            top: 882,
            fontFamily: F.mono,
            fontSize: 23,
            letterSpacing: 8,
            color: C.muted,
            opacity: clamp((f - 50) / 16),
          }}
        >
          WORKBUDDY RELAY · AI 模型中转
        </div>

        <div
          style={{
            position: 'absolute',
            top: 946,
            fontFamily: F.sans,
            fontSize: 40,
            fontWeight: 500,
            color: C.ink2,
            letterSpacing: 1,
            opacity: clamp((f - 72) / 16),
            transform: `translateY(${(1 - clamp((f - 72) / 18)) * 14}px)`,
          }}
        >
          把账号池和本地模型缝在一起
        </div>
      </AbsoluteFill>
      <CornerMark />
    </Stage>
  );
};
