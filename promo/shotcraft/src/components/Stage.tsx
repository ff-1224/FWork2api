import React from 'react';
import { AbsoluteFill } from 'remotion';
import { C, F } from '../theme';

const GRAIN =
  "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='3' stitchTiles='stitch'/><feColorMatrix type='saturate' values='0'/></filter><rect width='240' height='240' filter='url(%23n)' opacity='0.5'/></svg>\")";

export const Grain: React.FC<{ opacity?: number }> = ({ opacity = 0.16 }) => (
  <AbsoluteFill
    style={{
      backgroundImage: GRAIN,
      backgroundSize: '240px 240px',
      opacity,
      mixBlendMode: 'multiply',
      pointerEvents: 'none',
    }}
  />
);

/** 纸感舞台：底色 + 顶部柔光 + 暗角 + 颗粒 */
export const Stage: React.FC<{
  dark?: boolean;
  glow?: boolean;
  children?: React.ReactNode;
}> = ({ dark, glow = true, children }) => {
  return (
    <AbsoluteFill
      style={{
        background: dark ? C.dark : C.paper,
        overflow: 'hidden',
      }}
    >
      {glow && (
        <AbsoluteFill
          style={{
            background: dark
              ? `radial-gradient(900px 620px at 18% 8%, rgba(244,86,30,0.16), transparent 62%),
                 radial-gradient(800px 600px at 88% 92%, rgba(46,91,255,0.10), transparent 62%)`
              : `radial-gradient(1000px 700px at 16% 4%, rgba(255,255,255,0.85), transparent 60%),
                 radial-gradient(900px 700px at 86% 96%, rgba(234,229,217,0.9), transparent 62%)`,
          }}
        />
      )}
      {children}
      <AbsoluteFill
        style={{
          boxShadow: dark
            ? 'inset 0 0 260px 60px rgba(0,0,0,0.55)'
            : 'inset 0 0 240px 50px rgba(23,22,15,0.07)',
          pointerEvents: 'none',
        }}
      />
      <Grain opacity={dark ? 0.12 : 0.15} />
    </AbsoluteFill>
  );
};

/** 细网格（数据段/暗场用） */
export const GridLines: React.FC<{
  color?: string;
  size?: number;
  opacity?: number;
}> = ({ color = C.darkLine, size = 80, opacity = 1 }) => (
  <AbsoluteFill
    style={{
      opacity,
      backgroundImage: `linear-gradient(to right, ${color} 1px, transparent 1px),
        linear-gradient(to bottom, ${color} 1px, transparent 1px)`,
      backgroundSize: `${size}px ${size}px`,
      maskImage: 'radial-gradient(circle at 50% 50%, black 30%, transparent 78%)',
      WebkitMaskImage: 'radial-gradient(circle at 50% 50%, black 30%, transparent 78%)',
    }}
  />
);

/** 角标：全片一致的品牌小标 */
export const CornerMark: React.FC<{ dark?: boolean; label?: string }> = ({
  dark,
  label = 'WORKBUDDY RELAY',
}) => (
  <div
    style={{
      position: 'absolute',
      top: 54,
      right: 64,
      fontFamily: F.mono,
      fontSize: 17,
      letterSpacing: 3.4,
      color: dark ? 'rgba(242,240,232,0.42)' : 'rgba(23,22,15,0.32)',
    }}
  >
    {label}
  </div>
);

/** 镜头内字幕：底部左侧，实底胶囊保证压在内容上也读得清 */
export const Caption: React.FC<{
  text: string;
  dark?: boolean;
  opacity?: number;
}> = ({ text, dark, opacity = 1 }) => {
  if (!text) return null;
  return (
    <div
      style={{
        position: 'absolute',
        left: 96,
        bottom: 58,
        display: 'inline-flex',
        alignItems: 'center',
        gap: 12,
        opacity,
        padding: '12px 26px 13px 22px',
        borderRadius: 999,
        background: dark ? 'rgba(13,15,18,0.78)' : 'rgba(255,253,248,0.94)',
        border: `1px solid ${dark ? 'rgba(255,255,255,0.10)' : 'rgba(23,22,15,0.08)'}`,
        boxShadow: dark
          ? '0 18px 40px -22px rgba(0,0,0,0.8)'
          : '0 18px 40px -24px rgba(23,22,15,0.45)',
        fontFamily: F.sans,
        fontSize: 33,
        fontWeight: 550,
        letterSpacing: 0.3,
        color: dark ? 'rgba(242,240,232,0.92)' : 'rgba(23,22,15,0.82)',
      }}
    >
      <span
        style={{
          width: 9,
          height: 9,
          borderRadius: 99,
          background: C.accent,
          display: 'inline-block',
        }}
      />
      {text}
    </div>
  );
};
