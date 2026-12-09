/** 카카오 지도(웹): 폰과 같은 HTML을 iframe(srcDoc)으로. 메시지는 postMessage. */
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { View } from 'react-native';
import { mapHtml, type MapMsg } from '../logic/mapHtml';
import { kakaoKey, type KakaoMapProps } from './KakaoMap.shared';

export { kakaoKey };

export function KakaoMap({ data, style, onMsg, onFail, a11yLabel }: KakaoMapProps) {
  const key = kakaoKey();
  const ref = useRef<HTMLIFrameElement | null>(null);
  const [ready, setReady] = useState(false);
  const html = useMemo(() => mapHtml(key), [key]);
  const cb = useRef({ onMsg, onFail });
  cb.current = { onMsg, onFail };
  useEffect(() => {
    if (!key) {
      cb.current.onFail?.();
      return;
    }
    const h = (e: MessageEvent) => {
      if (e.source !== ref.current?.contentWindow || typeof e.data !== 'string') return;
      let m: MapMsg;
      try {
        m = JSON.parse(e.data);
      } catch {
        return;
      }
      if (m.type === 'ready') setReady(true);
      if (m.type === 'fail') cb.current.onFail?.();
      if (m.type === 'log') console.warn('[지도]', m.msg);
      cb.current.onMsg?.(m);
    };
    window.addEventListener('message', h);
    return () => window.removeEventListener('message', h);
  }, [key]);
  useEffect(() => {
    if (ready) ref.current?.contentWindow?.postMessage(JSON.stringify({ __map: data }), '*');
  }, [ready, data]);
  if (!key) return null;
  return (
    <View style={style} accessible={!!a11yLabel} accessibilityLabel={a11yLabel}>
      {React.createElement('iframe', { ref, srcDoc: html, title: a11yLabel ?? '지도', style: { border: 0, width: '100%', height: '100%', display: 'block' } })}
    </View>
  );
}
