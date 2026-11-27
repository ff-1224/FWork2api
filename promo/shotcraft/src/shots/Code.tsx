import React from 'react';
import { AbsoluteFill, Easing, useCurrentFrame } from 'remotion';
import { GridLines, Stage } from '../components/Stage';
import { C, F, clamp } from '../theme';

const out = Easing.bezier(0.16, 1, 0.3, 1);

const CMD = [
  { t: '$ curl your-relay.example.com/v1/chat/completions \\', c: '#f2f0e8' },
  { t: '    -H "Authorization: Bearer sk-••••" \\', c: '#9a978e' },
  { t: '    -d \'{"model":"deepseek-v4.1-flash","messages":[...]}\'', c: '#f2f0e8' },
];
const TOTAL_CHARS = CMD.reduce((a, l) => a + l.t.length, 0);
const TYPE_START = 10;
const RATE = 1.9;

const POINTS = ['SDK 不用换', '模型名照写', '余额自动扣'];

export const Code: React.FC = () => {
  const f = useCurrentFrame();
  const typed = Math.max(0, Math.floor((f - TYPE_START) * RATE));
  const respIn = out(clamp((f - 92) / 18));
  const caretOn = Math.floor(f / 8) % 2 === 0;

  let budget = typed;
  let acc = 0;
  const lines = CMD.map((l) => {
    const start = acc;
    acc += l.t.length;
    return { ...l, start };
  });
  const caretLine = lines.findIndex((l) => typed > l.start && typed < l.start + l.t.length);

  return (
    <Stage dark>
      <GridLines color="rgba(255,255,255,0.045)" size={110} />

      <div style={{ position: 'absolute', left: 96, top: 214, width: 520 }}>
        <div
          style={{
            fontFamily: F.serif,
            fontSize: 74,
            fontWeight: 600,
            color: C.darkInk,
            lineHeight: 1.18,
            opacity: out(clamp(f / 18)),
          }}
        >
          改一行
          <br />
          base_url
        </div>
        <div
          style={{
            fontSize: 29,
            color: 'rgba(242,240,232,0.62)',
            marginTop: 26,
            lineHeight: 1.5,
            opacity: clamp((f - 16) / 20),
          }}
        >
          其余代码、SDK、客户端全都不用动。
        </div>

        <div style={{ marginTop: 56, display: 'flex', flexDirection: 'column', gap: 18 }}>
          {POINTS.map((p, i) => {
            const o = clamp((f - 30 - i * 9) / 18);
            return (
              <div key={p} style={{ display: 'flex', alignItems: 'center', gap: 14, opacity: o }}>
                <span style={{ width: 26, height: 2, background: C.accent }} />
                <span style={{ fontSize: 27, color: 'rgba(242,240,232,0.86)' }}>{p}</span>
              </div>
            );
          })}
        </div>
      </div>

      <div
        style={{
          position: 'absolute',
          left: 700,
          top: 196,
          width: 1124,
          borderRadius: 20,
          background: '#101318',
          border: '1px solid rgba(255,255,255,0.09)',
          boxShadow: '0 60px 120px -60px rgba(0,0,0,0.9)',
          overflow: 'hidden',
          opacity: out(clamp(f / 14)),
          transform: `translateY(${(1 - out(clamp(f / 14))) * 16}px)`,
        }}
      >
        <div
          style={{
            height: 54,
            display: 'flex',
            alignItems: 'center',
            gap: 9,
            padding: '0 20px',
            borderBottom: '1px solid rgba(255,255,255,0.07)',
            background: 'rgba(255,255,255,0.02)',
          }}
        >
          {['#ff5f57', '#febc2e', '#28c840'].map((c) => (
            <span key={c} style={{ width: 12, height: 12, borderRadius: 99, background: c, opacity: 0.85 }} />
          ))}
          <span style={{ fontFamily: F.mono, fontSize: 17, color: 'rgba(242,240,232,0.34)', marginLeft: 12 }}>
            bash — workerbuddy-relay
          </span>
        </div>

        <div style={{ padding: '26px 30px 30px', fontFamily: F.mono, fontSize: 23, lineHeight: '40px', minHeight: 566 }}>
          {lines.map((l, i) => {
            const take = Math.max(0, Math.min(l.t.length, budget));
            budget -= l.t.length;
            if (take <= 0) return <div key={i} style={{ height: 40 }} />;
            return (
              <div key={i} style={{ color: l.c, whiteSpace: 'pre' }}>
                {l.t.slice(0, take)}
                {caretLine === i && caretOn && (
                  <span style={{ background: C.accent, color: 'transparent' }}>|</span>
                )}
              </div>
            );
          })}

          <div
            style={{
              marginTop: 18,
              paddingTop: 18,
              borderTop: '1px solid rgba(255,255,255,0.07)',
              opacity: respIn,
              transform: `translateY(${(1 - respIn) * 10}px)`,
            }}
          >
            <div style={{ color: 'rgba(242,240,232,0.40)', fontSize: 19 }}># 200 OK · 1.42s</div>
            <div style={{ color: '#f2f0e8', whiteSpace: 'pre', marginTop: 4 }}>
              {'{'}
              <span style={{ color: C.accent2 }}>"choices"</span>
              {': [{' }
              <span style={{ color: C.accent2 }}>"message"</span>
              {': {'}
              <span style={{ color: C.accent2 }}>"content"</span>
              {': '}
              <span style={{ color: '#7fd6b8' }}>"你好，这里是WorkBuddy 中转站。"</span>
              {'}}],'}
            </div>
            <div style={{ color: '#f2f0e8', whiteSpace: 'pre' }}>
              {'  '}
              <span style={{ color: C.accent2 }}>"usage"</span>
              {': { '}
              <span style={{ color: C.accent2 }}>"total_tokens"</span>
              {': 28 }}'}
            </div>
          </div>
        </div>
      </div>
    </Stage>
  );
};
