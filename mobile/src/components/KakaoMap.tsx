/** 카카오 지도(폰): react-native-webview 안에 지도 HTML. 키가 없거나 불러오지 못하면 onFail → 화면이 대체 그림을 쓴다. */
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { View } from 'react-native';
import { WebView } from 'react-native-webview';
import { mapHtml, type MapMsg } from '../logic/mapHtml';
import { kakaoKey, type KakaoMapProps } from './KakaoMap.shared';

export { kakaoKey };
// react-native-webview 14의 클래스 타입이 React 19 타입과 맞지 않아 필요한 것만 좁혀 쓴다
type WVHandle = { injectJavaScript: (js: string) => void };
const WV = WebView as unknown as React.ComponentType<Record<string, unknown> & { ref?: React.Ref<WVHandle> }>;
export type { KakaoMapProps };

export function KakaoMap({ data, style, onMsg, onFail, a11yLabel }: KakaoMapProps) {
  const key = kakaoKey();
  const ref = useRef<WVHandle>(null);
  const [ready, setReady] = useState(false);
  const html = useMemo(() => mapHtml(key), [key]);
  useEffect(() => {
    if (!key) onFail?.();
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (ready) ref.current?.injectJavaScript(`window.__set(${JSON.stringify(data)});true;`);
  }, [ready, data]);
  if (!key) return null;
  return (
    <View style={style} accessible={!!a11yLabel} accessibilityLabel={a11yLabel}>
      <WV
        ref={ref}
        originWhitelist={['*']}
        source={{ html, baseUrl: 'http://localhost' }}
        style={{ flex: 1, backgroundColor: 'transparent' }}
        scrollEnabled={false}
        onError={() => onFail?.()}
        onMessage={(e: { nativeEvent: { data: string } }) => {
          let m: MapMsg;
          try {
            m = JSON.parse(e.nativeEvent.data);
          } catch {
            return;
          }
          if (m.type === 'ready') setReady(true);
          if (m.type === 'fail') onFail?.();
          if (m.type === 'log') console.warn('[지도]', m.msg);     // 지도 안 콘솔 오류를 앱 로그로
          onMsg?.(m);
        }}
      />
    </View>
  );
}
