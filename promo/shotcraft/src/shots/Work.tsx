import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { PageCam, PagePin, useCam } from '../components/PageCam';
import { Caption, CornerMark } from '../components/Stage';
import { C, F, clamp } from '../theme';

const KEYS = [
  { f: 0, cam: { x: 960, y: 480, z: 1.0 } },
  { f: 42, cam: { x: 1075, y: 560, z: 1.24 } },
  { f: 96, cam: { x: 1075, y: 730, z: 1.32 } },
  { f: 131, cam: { x: 1075, y: 795, z: 1.28 } },
];

export const Work: React.FC = () => {
  const f = useCurrentFrame();
  const cam = useCam(KEYS);

  return (
    <AbsoluteFill style={{ background: C.paper2 }}>
      <PageCam src="textures/live/work@2x.png" pageW={1920} pageH={2549} cam={cam}>
        <PagePin cam={cam} at={{ x: 1300, y: 496 }} title="全站账号汇总" sub="积分 / 可用 / 已签" appear={24} side="right" />
      </PageCam>

      <AbsoluteFill
        style={{
          background: `linear-gradient(180deg, rgba(244,241,233,0.92) 0%, rgba(244,241,233,0) 17%, rgba(244,241,233,0) 80%, rgba(244,241,233,0.92) 100%)`,
          pointerEvents: 'none',
        }}
      />

      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          bottom: 0,
          height: 150,
          background: 'linear-gradient(180deg, rgba(244,241,233,0) 0%, rgba(244,241,233,0.96) 74%)',
          pointerEvents: 'none',
        }}
      />
      <Caption text="账号池 · 添一次，之后它自己跑" opacity={clamp((f - 34) / 20)} />
      <CornerMark />
    </AbsoluteFill>
  );
};
