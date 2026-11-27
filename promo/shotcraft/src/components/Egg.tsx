import React from 'react';
import { C, F } from '../theme';

/** 蛋壳核心：品牌主角。椭圆蛋体 + 三道轨道环 + 环绕光点 */
export const EggOrb: React.FC<{
  size?: number;
  spin?: number;
  glow?: number;
  rings?: boolean;
  labels?: string[];
}> = ({ size = 420, spin = 0, glow = 0.5, rings = true, labels = [] }) => {
  const w = size;
  const h = size * 1.22;
  const dots = [0, 1, 2, 3].map((i) => {
    const a = ((spin + i * 92) * Math.PI) / 180;
    const rx = w * 0.78;
    const ry = h * 0.135;
    const t = (-16 * Math.PI) / 180;
    const px = Math.cos(a) * rx;
    const py = Math.sin(a) * ry;
    return {
      x: px * Math.cos(t) - py * Math.sin(t),
      y: px * Math.sin(t) + py * Math.cos(t),
      scale: 0.72 + 0.28 * Math.sin(a),
      i,
    };
  });

  return (
    <div style={{ width: w, height: h, position: 'relative' }}>
      <div
        style={{
          position: 'absolute',
          inset: -w * 0.12,
          background: `radial-gradient(circle at 50% 52%, rgba(244,86,30,${0.13 * glow}), rgba(255,178,36,${
            0.06 * glow
          }), transparent 62%)`,
          filter: 'blur(2px)',
        }}
      />
      <svg width={w} height={h} viewBox={`${-w / 2} ${-h / 2} ${w} ${h}`}>
        <defs>
          <radialGradient id="eggFill" cx="42%" cy="34%" r="78%">
            <stop offset="0%" stopColor="#fffefb" />
            <stop offset="58%" stopColor="#fdf3e7" />
            <stop offset="100%" stopColor="#f3dcc9" />
          </radialGradient>
          <linearGradient id="eggRim" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor={C.accent} stopOpacity="0.55" />
            <stop offset="100%" stopColor={C.accent2} stopOpacity="0.18" />
          </linearGradient>
          <filter id="soft" x="-40%" y="-40%" width="180%" height="180%">
            <feGaussianBlur stdDeviation="10" />
          </filter>
        </defs>

        {/* 落影 */}
        <ellipse cx="0" cy={h * 0.5} rx={w * 0.34} ry={h * 0.05} fill="#17160f" opacity="0.13" filter="url(#soft)" />

        {rings &&
          [0, 1, 2].map((i) => (
            <ellipse
              key={i}
              cx="0"
              cy={i === 1 ? -h * 0.05 : h * 0.01}
              rx={w * (0.78 + i * 0.09)}
              ry={h * (0.135 + i * 0.025)}
              fill="none"
              stroke={i === 0 ? C.accent : C.ink}
              strokeOpacity={i === 0 ? 0.42 : 0.13}
              strokeWidth={i === 0 ? 1.8 : 1.1}
              strokeDasharray={i === 0 ? 'none' : '5 9'}
              transform={`rotate(${-16 + i * 14})`}
            />
          ))}

        {/* 蛋体 */}
        <path
          d={`M0 ${-h * 0.5}
              C ${w * 0.22} ${-h * 0.5} ${w * 0.5} ${-h * 0.16} ${w * 0.5} ${h * 0.10}
              C ${w * 0.5} ${h * 0.34} ${w * 0.30} ${h * 0.50} 0 ${h * 0.50}
              C ${-w * 0.30} ${h * 0.50} ${-w * 0.5} ${h * 0.34} ${-w * 0.5} ${h * 0.10}
              C ${-w * 0.5} ${-h * 0.16} ${-w * 0.22} ${-h * 0.5} 0 ${-h * 0.5} Z`}
          fill="url(#eggFill)"
          stroke="url(#eggRim)"
          strokeWidth={2}
        />
        {/* 高光 */}
        <ellipse
          cx={-w * 0.13}
          cy={-h * 0.22}
          rx={w * 0.13}
          ry={h * 0.1}
          fill="#fff"
          opacity="0.75"
          transform="rotate(-24)"
          filter="url(#soft)"
        />
        <ellipse cx={-w * 0.02} cy={h * 0.30} rx={w * 0.30} ry={h * 0.10} fill={C.accentSoft} opacity="0.5" />

        {dots.map((d) => (
          <g key={d.i} transform={`translate(${d.x},${d.y})`}>
            <circle r={9 * d.scale} fill={C.accent} opacity={0.9} />
            <circle r={20 * d.scale} fill={C.accent} opacity={0.14} />
          </g>
        ))}
      </svg>

      {labels.map((l, i) => {
        const a = ((spin * 0.6 + i * (360 / Math.max(1, labels.length))) * Math.PI) / 180;
        return (
          <div
            key={l}
            style={{
              position: 'absolute',
              left: w / 2 + Math.cos(a) * w * 0.86,
              top: h / 2 + Math.sin(a) * h * 0.44,
              transform: 'translate(-50%,-50%)',
              fontFamily: F.mono,
              fontSize: 18,
              letterSpacing: 1.2,
              color: C.muted,
              padding: '5px 12px',
              borderRadius: 99,
              background: 'rgba(255,253,248,0.86)',
              border: `1px solid ${C.line}`,
              whiteSpace: 'nowrap',
            }}
          >
            {l}
          </div>
        );
      })}
    </div>
  );
};
