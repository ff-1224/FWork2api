import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { PageCam, PagePin, useCam } from '../components/PageCam';
import { Caption, CornerMark } from '../components/Stage';
import { C, F, clamp } from '../theme';

const KEYS = [
  { f: 0, cam: { x: 960, y: 505, z: 1.02 } },
  { f: 46, cam: { x: 1055, y: 380, z: 1.20 } },
  { f: 96, cam: { x: 1055, y: 645, z: 1.26 } },
  { f: 131, cam: { x: 1055, y: 700, z: 1.22 } },
];

export const Dashboard: React.FC = () => {
  const f = useCurrentFrame();
  const cam = useCam(KEYS);

  return (
    <AbsoluteFill style={{ background: C.paper2 }}>
      <PageCam src="textures/live/dash@2x.png" pageW={1920} pageH={2317} cam={cam}>
        <PagePin cam={cam} at={{ x: 700, y: 620 }} title="消费趋势" sub="近 14 天逐日结算" appear={34} side="left" />
      </PageCam>

      {/* 顶部渐隐，压住截图里滚动出来的边缘 */}
      <AbsoluteFill
        style={{
          background: `linear-gradient(180deg, rgba(244,241,233,0.90) 0%, rgba(244,241,233,0) 16%, rgba(244,241,233,0) 82%, rgba(244,241,233,0.9) 100%)`,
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
      <Caption text="真实控制台 · 余额、趋势、接入" dark={false} opacity={clamp((f - 30) / 20)} />
      <CornerMark />
    </AbsoluteFill>
  );
};
