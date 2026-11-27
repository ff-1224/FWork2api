import React from 'react';
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame } from 'remotion';

export type Cam = { x: number; y: number; z: number };

/** 相机关键帧求值（确定性，无随机） */
export function useCam(
  keys: { f: number; cam: Cam }[],
  ease: [number, number, number, number] = [0.33, 0, 0.16, 1],
): Cam {
  const f = useCurrentFrame();
  const e = Easing.bezier(ease[0], ease[1], ease[2], ease[3]);
  let cam = keys[0].cam;
  for (let i = 0; i < keys.length - 1; i++) {
    const a = keys[i];
    const b = keys[i + 1];
    if (f >= a.f && f <= b.f) {
      const p = e(interpolate(f, [a.f, b.f], [0, 1], { extrapolateRight: 'clamp' }));
      cam = {
        x: a.cam.x + (b.cam.x - a.cam.x) * p,
        y: a.cam.y + (b.cam.y - a.cam.y) * p,
        z: a.cam.z + (b.cam.z - a.cam.z) * p,
      };
      break;
    }
    if (f > b.f) cam = b.cam;
  }
  return cam;
}

/**
 * 整页 2x 纹理 + 2.5D 相机。
 * 放大走 CSS zoom（布局级缩放），坐标换算 tx = 960/z − cx（zoom 会同时缩放 transform 值）。
 */
export const PageCam: React.FC<{
  src: string;
  pageW: number;
  pageH: number;
  cam: Cam;
  children?: React.ReactNode;
}> = ({ src, pageW, pageH, cam, children }) => {
  const { z } = cam;
  const tx = 960 / z - cam.x;
  const ty = 540 / z - cam.y;
  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      <div
        style={{
          position: 'absolute',
          left: 0,
          top: 0,
          width: pageW,
          height: pageH,
          zoom: z,
          transform: `translate(${tx}px, ${ty}px)`,
          transformOrigin: '0 0',
        }}
      >
        {/* 必须用 Remotion 的 Img：它会 delayRender 等大图解码完，plain img 会渲成空白 */}
        <Img
          src={staticFile(src)}
          style={{ width: pageW, height: pageH, display: 'block' }}
        />
      </div>
      {children}
    </AbsoluteFill>
  );
};

const clamp01 = (v: number) => Math.min(1, Math.max(0, v));

/** 3D 页面空间里的注记：跟着相机一起动，带引线 */
export const PagePin: React.FC<{
  cam: Cam;
  at: { x: number; y: number };
  title: string;
  sub?: string;
  side?: 'left' | 'right';
  appear?: number;
  length?: number;
}> = ({ cam, at, title, sub, side = 'right', appear = 0, length = 120 }) => {
  const f = useCurrentFrame();
  const p = clamp01((f - appear) / 16);
  if (p <= 0) return null;
  const z = cam.z;
  const sx = (at.x - cam.x) * z + 960;
  const sy = (at.y - cam.y) * z + 540;
  const dir = side === 'right' ? 1 : -1;
  const lead = 46 * p;

  return (
    <>
      <div
        style={{
          position: 'absolute',
          left: sx,
          top: sy,
          width: lead,
          height: 2,
          background: 'linear-gradient(90deg, #f4561e, rgba(244,86,30,0.25))',
          transform: `scaleX(${dir > 0 ? 1 : -1})`,
          transformOrigin: dir > 0 ? 'left center' : 'right center',
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: sx,
          top: sy - 7,
          width: 14,
          height: 14,
          borderRadius: 99,
          background: '#f4561e',
          boxShadow: '0 0 0 6px rgba(244,86,30,0.18)',
          transform: 'translate(-50%,0)',
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: sx + dir * (lead + 8),
          top: sy - 26,
          transform: `translateX(${dir > 0 ? 0 : -100}%) translateY(${(1 - p) * 10}px)`,
          opacity: p,
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          padding: '11px 18px',
          background: '#17160f',
          color: '#f4f1e9',
          borderRadius: 12,
          boxShadow: '0 20px 44px -20px rgba(23,22,15,.65)',
          whiteSpace: 'nowrap',
        }}
      >
        <span style={{ fontSize: 25, fontWeight: 600 }}>{title}</span>
        {sub && (
          <span style={{ fontSize: 21, color: 'rgba(244,241,233,.60)', fontFamily: 'var(--mono)' }}>
            {sub}
          </span>
        )}
      </div>
    </>
  );
};
