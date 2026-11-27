import React from 'react';
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from 'remotion';
import { TRANSITIONS, TRANSITION_FRAMES, TransitionKind } from '../timeline';
import { clamp } from '../theme';

const outExpo = Easing.bezier(0.16, 1, 0.3, 1);
const inOut = Easing.bezier(0.65, 0, 0.35, 1);

type Style = React.CSSProperties;

const enterStyle = (kind: TransitionKind, e: number, dur: number): Style => {
  const z = Easing.bezier(0.16, 1, 0.3, 1);
  const p = z(1 - e);
  switch (kind) {
    case 'push-up':
      return { transform: `translate3d(0,${(1 - p) * 100}%,0)` };
    case 'push-left':
      return {
        transform: `translate3d(${(1 - p) * 100}%,0,0) scale(${1 + 0.02 * (1 - p)})`,
        filter: `blur(${(1 - p) * 9}px)`,
      };
    case 'zoom':
      return {
        transform: `scale(${1.16 - 0.16 * p})`,
        opacity: p,
      };
    case 'paper':
      return {
        clipPath: `inset(0 0 0 ${(1 - p) * 100}%)`,
        transform: `translate3d(${(1 - p) * -3}%,0,0)`,
      };
    case 'iris': {
      const r = 152 * p;
      return { clipPath: `circle(${r}% at 50% 54%)` };
    }
    default:
      return {};
  }
};

const exitStyle = (kind: TransitionKind, q: number, dur: number): Style => {
  const p = inOut(clamp(q));
  switch (kind) {
    case 'push-up':
      return { transform: `translate3d(0,${-p * 100}%,0)` };
    case 'push-left':
      return {
        transform: `translate3d(${-p * 100}%,0,0) scale(${1 - 0.02 * p})`,
        filter: `blur(${p * 9}px)`,
      };
    case 'zoom':
      return { transform: `scale(${1 + 0.08 * p})`, opacity: 1 - p };
    case 'paper':
      return {
        clipPath: `inset(0 ${p * 100}% 0 0)`,
        transform: `translate3d(${p * 3}%,0,0)`,
      };
    case 'iris':
      return {};
    default:
      return {};
  }
};

/** 每个镜头的外壳：负责进场/出场转场，字幕与内容由镜头自己画 */
export const ShotShell: React.FC<{
  index: number;
  durationInFrames: number;
  children: React.ReactNode;
}> = ({ index, durationInFrames, children }) => {
  const f = useCurrentFrame();
  const incoming = index > 0 ? TRANSITIONS[index - 1].kind : null;
  const outgoing = index < TRANSITIONS.length ? TRANSITIONS[index].kind : null;

  const e =
    incoming && f < TRANSITION_FRAMES
      ? 1 - interpolate(f, [0, TRANSITION_FRAMES], [0, 1], {
          extrapolateRight: 'clamp',
        })
      : 0;
  const q =
    outgoing && f > durationInFrames - TRANSITION_FRAMES
      ? interpolate(f, [durationInFrames - TRANSITION_FRAMES, durationInFrames], [0, 1], {
          extrapolateRight: 'clamp',
        })
      : 0;

  const sIn: Style = incoming ? enterStyle(incoming, e, TRANSITION_FRAMES) : {};
  const sOut: Style = outgoing ? exitStyle(outgoing, q, TRANSITION_FRAMES) : {};

  // 合并：后出现的声明优先，transform 串联
  const merged: Style = { ...sIn, ...sOut };
  if (sIn.transform && sOut.transform) {
    merged.transform = `${sIn.transform} ${sOut.transform}`;
  }
  const clipIn = sIn.clipPath;
  const clipOut = sOut.clipPath;
  if (clipIn || clipOut) {
    // 同时存在时取交集：用两层 wrapper 更稳，这里优先出场裁剪
    merged.clipPath = clipOut ?? clipIn;
  }

  return (
    <AbsoluteFill style={{ ...merged, willChange: 'transform, opacity, clip-path' }}>
      {children}
    </AbsoluteFill>
  );
};

/** 转场冲击条：在切点瞬间横掠一道珊瑚色光带，只有 3 帧 */
export const TransitionStreak: React.FC<{ progress: number; color?: string }> = ({
  progress,
  color = '#f4561e',
}) => {
  if (progress <= 0 || progress >= 1) return null;
  const x = -30 + progress * 160;
  return (
    <AbsoluteFill style={{ pointerEvents: 'none', mixBlendMode: 'screen' }}>
      <div
        style={{
          position: 'absolute',
          top: 0,
          bottom: 0,
          left: `${x}%`,
          width: '18%',
          background: `linear-gradient(90deg, transparent, ${color}, transparent)`,
          opacity: 0.55 * Math.sin(progress * Math.PI),
          filter: 'blur(26px)',
        }}
      />
    </AbsoluteFill>
  );
};
