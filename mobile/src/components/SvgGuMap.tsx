/** 카카오 지도를 못 쓸 때의 대체: 25개 구 SVG. 색 + 구 가운데 상태 아이콘(빗금 대신), 범례 다섯 칸. */
import { Platform, StyleSheet, useWindowDimensions, View } from 'react-native';
import Svg, { Circle, G, Path } from 'react-native-svg';
import type { GuStatus } from '../api/types';
import seoul from '../assets/seoul_gu.json';
import { ICON_D } from '../logic/mapHtml';
import { layerKey, polyStyle, type Layer } from '../logic/mapLayer';
import { mapFillOpacity, screenPad, useTheme } from '../theme';

/** react-native-svg 웹은 onPress를 DOM에 넘겨 경고가 나므로 웹에서는 onClick */
const pressProps = (fn: () => void) => (Platform.OS === 'web' ? { onClick: fn } : { onPress: fn }) as { onPress?: () => void };

const ICON = 30;   // 지도 좌표 기준 아이콘 크기

export function SvgGuMap({ byGu, layer, warn, warnKnown = true, sel, onPick }: {
  byGu: Record<string, GuStatus>; layer: Layer; warn: boolean; warnKnown?: boolean; sel: string | null; onPick: (g: string) => void;
}) {
  const { c, s: pal } = useTheme();
  const { width } = useWindowDimensions();
  const w = Math.min(width - screenPad * 2, 520);
  const h = (w * seoul.height) / seoul.width;
  return (
    <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={styles.box}>
      <Svg width={w} height={h} viewBox={`0 0 ${seoul.width} ${seoul.height}`}>
        {/* 안전 구는 채우지 않고 회색 선만, 정보 없음은 점선, 위험한 구만 채움 + 큰 아이콘(카카오 지도와 같은 규칙) */}
        {seoul.items.map((it) => {
          const ps = polyStyle(layerKey(byGu[it.gu], layer, warn, warnKnown));
          return (
            <G key={it.gu} {...pressProps(() => onPick(it.gu))}>
              <Path d={it.d} fill={ps.fill ?? c.card} fillOpacity={ps.fill ? mapFillOpacity + 0.3 : 1} stroke={ps.stroke}
                strokeWidth={ps.fill ? 3 : 2} strokeDasharray={ps.dashed ? '10 8' : undefined} />
            </G>
          );
        })}
        {seoul.items.map((it) => {
          const k = layerKey(byGu[it.gu], layer, warn, warnKnown);
          if (!polyStyle(k).icon) return null;
          return (
            <G key={`i-${it.gu}`} pointerEvents="none">
              <Circle cx={it.cx} cy={it.cy} r={ICON * 0.85} fill={c.card} stroke={pal[k].fg} strokeWidth={4} />
              <G transform={`translate(${it.cx - ICON / 2} ${it.cy - ICON / 2}) scale(${ICON / 24})`}>
                {ICON_D[k].map((d, i) => <Path key={i} d={d} fill="none" stroke={pal[k].fg} strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round" />)}
              </G>
            </G>
          );
        })}
        {seoul.items.filter((it) => it.gu === sel).map((it) => (
          <G key="sel">
            <Path d={it.d} fill="none" stroke={c.card} strokeWidth={12} />
            <Path d={it.d} fill="none" stroke={c.text} strokeWidth={6} />
          </G>
        ))}
      </Svg>
    </View>
  );
}

const styles = StyleSheet.create({ box: { alignItems: 'center' } });
