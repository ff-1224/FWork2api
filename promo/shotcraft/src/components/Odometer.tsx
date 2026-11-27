import React from 'react';
import { Easing, useCurrentFrame } from 'remotion';
import { F } from '../theme';

const DigitStrip: React.FC<{ d: number; p: number; h: number; color: string; weight: number }> = ({
  d,
  p,
  h,
  color,
  weight,
}) => {
  const eased = Easing.bezier(0.16, 1, 0.3, 1)(p);
  const offset = Math.round((1 + d * eased) * h); // 取整，避免小数位透出相邻行
  return (
    <span
      style={{
        display: 'inline-block',
        height: h,
        overflow: 'hidden',
        contain: 'paint',
        verticalAlign: 'top',
        width: '0.585em',
        textAlign: 'center',
      }}
    >
      <span
        style={{
          display: 'block',
          transform: `translateY(${-offset}px)`,
          fontFamily: F.mono,
          fontWeight: weight,
          color,
          lineHeight: `${h}px`,
        }}
      >
        {[0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((n, i) => (
          <span key={i} style={{ display: 'block', height: h }}>
            {n}
          </span>
        ))}
      </span>
    </span>
  );
};

/** 里程表式数字：数字逐个滚位，符号/单位静态 */
export const Odometer: React.FC<{
  value: string;
  start?: number;
  duration?: number;
  size?: number;
  color?: string;
  weight?: number;
  stagger?: number;
}> = ({ value, start = 0, duration = 26, size = 148, color = '#f2f0e8', weight = 700, stagger = 3 }) => {
  const f = useCurrentFrame();
  const chars = value.split('');
  let digitIndex = 0;
  return (
    <span style={{ display: 'inline-flex', alignItems: 'flex-start', fontSize: size }}>
      {chars.map((ch, i) => {
        if (!/[0-9]/.test(ch)) {
          return (
            <span
              key={i}
              style={{
                display: 'inline-block',
                width: ch === '.' ? size * 0.30 : undefined,
                textAlign: 'center',
                height: size * 1.02,
                lineHeight: `${size * 1.02}px`,
                verticalAlign: 'top',
                fontFamily: F.mono,
                fontWeight: weight,
                color,
                opacity: 0.55,
              }}
            >
              {ch}
            </span>
          );
        }
        const idx = digitIndex++;
        const p = Math.max(
          0,
          Math.min(1, (f - start - idx * stagger) / duration),
        );
        return (
          <DigitStrip
            key={i}
            d={Number(ch)}
            p={p}
            h={size * 1.02}
            color={color}
            weight={weight}
          />
        );
      })}
    </span>
  );
};
