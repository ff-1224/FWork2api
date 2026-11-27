import React from 'react';
import { AbsoluteFill, Audio, Sequence, interpolate, staticFile, useCurrentFrame } from 'remotion';
import { ShotShell } from './components/Transition';
import { BGM_START_SEC, FPS, SHOTS, TIMELINE, TOTAL_FRAMES, shotStart } from './timeline';
import { C } from './theme';
import { Open } from './shots/Open';
import { Endpoint } from './shots/Endpoint';
import { Dashboard } from './shots/Dashboard';
import { Models, DEAL_COUNT, dealStartAt } from './shots/Models';
import { Work } from './shots/Work';
import { Numbers } from './shots/Numbers';
import { Code } from './shots/Code';
import { CTA } from './shots/CTA';

const SHOT_COMP: Record<string, React.FC> = {
  open: Open,
  endpoint: Endpoint,
  dashboard: Dashboard,
  models: Models,
  work: Work,
  numbers: Numbers,
  code: Code,
  cta: CTA,
};

type Cue = { from: number; src: string; vol: number; trim?: number; dur?: number };

// 音效钉帧表：全部相对镜头起点推导，不写裸绝对帧号
const SFX: Cue[] = [
  { from: shotStart('endpoint') - 4, src: 'audio/whoosh-big.mp3', vol: 0.55 },
  { from: shotStart('dashboard') - 9, src: 'audio/transition-soft.mp3', vol: 0.42 },
  { from: shotStart('models') - 4, src: 'audio/whoosh-fast.mp3', vol: 0.5 },
  { from: shotStart('work') - 4, src: 'audio/transition-snap.mp3', vol: 0.4 },
  { from: shotStart('numbers') - 46, src: 'audio/riser-cine.mp3', vol: 0.34, trim: 78, dur: 60 },
  { from: shotStart('numbers') - 2, src: 'audio/impact-cine.mp3', vol: 0.62 },
  { from: shotStart('code') - 4, src: 'audio/whoosh-fast.mp3', vol: 0.44 },
  { from: shotStart('code') + 10, src: 'audio/keyboard.mp3', vol: 0.30, dur: 84 },
  { from: shotStart('cta') - 2, src: 'audio/transition-snap.mp3', vol: 0.5 },
  { from: shotStart('cta') + 26, src: 'audio/sparkle.mp3', vol: 0.42 },
];

// 发牌拟音：双样本交替 + 音量阶梯递减
for (let r = 0; r < DEAL_COUNT; r++) {
  SFX.push({
    from: shotStart('models') + Math.round(dealStartAt(r)),
    src: r % 2 === 0 ? 'audio/pop.mp3' : 'audio/swoosh-quick.mp3',
    vol: Math.max(0.16, 0.44 - r * 0.014),
  });
}

const Flash: React.FC = () => {
  const f = useCurrentFrame();
  const hits = [shotStart('numbers'), shotStart('cta')];
  let o = 0;
  hits.forEach((h) => {
    const d = f - h;
    if (d >= -2 && d <= 4) o = Math.max(o, interpolate(d, [-2, 0, 4], [0, 0.42, 0]));
  });
  if (o <= 0) return null;
  return <AbsoluteFill style={{ background: '#fff', opacity: o, mixBlendMode: 'screen' }} />;
};

export const Main: React.FC = () => {
  return (
    <AbsoluteFill style={{ background: C.paper }}>
      {TIMELINE.map((t) => {
        const Comp = SHOT_COMP[t.id];
        if (!Comp) return null;
        return (
          <Sequence key={t.id} from={t.start} durationInFrames={t.dur} name={`${t.id}`}>
            <ShotShell index={t.index} durationInFrames={t.dur}>
              <Comp />
            </ShotShell>
          </Sequence>
        );
      })}

      <Flash />

      {/* BGM：实测 123.05 BPM，startFrom 让重拍落在第 0 帧 */}
      <Audio
        src={staticFile('audio/bgm.mp3')}
        startFrom={Math.round(BGM_START_SEC * FPS)}
        volume={(f) =>
          interpolate(
            f,
            [0, 18, TOTAL_FRAMES - 34, TOTAL_FRAMES - 4],
            [0, 0.42, 0.42, 0],
            { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
          ) *
          // 独白段（数据页）轻微下压，让 impact 透出来
          (f > shotStart('numbers') - 40 && f < shotStart('numbers') + 24 ? 0.78 : 1)
        }
      />

      {SFX.map((c, i) => (
        <Sequence key={`${c.src}-${i}`} from={Math.max(0, c.from)} durationInFrames={c.dur ?? 90} name={`sfx-${i}`}>
          <Audio src={staticFile(c.src)} volume={c.vol} startFrom={c.trim ?? 0} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};

export const TOTAL = TOTAL_FRAMES;
export const SHOT_IDS = SHOTS.map((s) => s.id);
