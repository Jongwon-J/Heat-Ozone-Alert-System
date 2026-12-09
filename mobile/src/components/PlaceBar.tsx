import React from 'react';
import { StyleSheet, View } from 'react-native';
import { useLive } from '../state/live';
import { usePlace } from '../state/place';
import { useSettings } from '../state/settings';
import { iconSize, space, touch, useTheme } from '../theme';
import { Button } from './Button';
import { GuPicker } from './GuPicker';
import { Icon } from './Icon';
import { Txt } from './Txt';

/**
 * 홈 맨 위: 내 위치(데모 중엔 데모 예시 위치)에서 자동으로 정해진 구·동을 글자로만 + 오른쪽 갱신 시각.
 * 구 고르기 드롭다운은 없다(다른 구는 지도 탭에서 본다). 고르기 창은 실사용 모드에서 위치를 못 쓰거나 서울 밖일 때만,
 * 바깥 안내 카드의 '구 고르기' 버튼으로 연다(open/onOpenChange).
 */
export function PlaceBar({ right, open, onOpenChange }: { right?: React.ReactNode; open?: boolean; onOpenChange?: (v: boolean) => void }) {
  const { s, update } = useSettings();
  const place = usePlace();
  const { meta } = useLive();
  const { c } = useTheme();
  const demo = meta?.mode === 'demo';
  const auto = place.status === 'ok' && place.gu === s.gu;
  const outside = !demo && place.status === 'outside' && s.guSource === 'gps';
  const gu = outside ? '서울 밖' : s.gu ?? (place.status === 'locating' ? '위치 확인 중' : '위치 모름');
  const dong = auto && place.dong ? place.dong : null;
  const example = demo && !!meta?.demo?.running && !!meta.demo.scenario?.place;
  const label = `${gu}${dong ? ` ${dong}` : ''}${example ? ', 예시 위치' : ''}`;
  return (
    <View style={styles.row}>
      <View accessible accessibilityRole="text" accessibilityLabel={`${auto ? '현재 위치' : ''} ${label}`} style={styles.place}>
        <Icon name={auto ? 'MapPin' : 'Map'} color={c.accent} size={iconSize.md} />
        <Txt v="heading">{gu}</Txt>
        {dong ? <Txt tone="sub" numberOfLines={1} style={{ flexShrink: 1 }}>{`${dong}${example ? ' · 예시 위치' : ''}`}</Txt> : null}
      </View>
      {right}
      {!demo ? (
        <GuPicker
          visible={!!open}
          value={s.gu}
          onClose={() => onOpenChange?.(false)}
          onPick={(g) => update({ gu: g, guSource: 'manual' })}
          top={place.status === 'outside' ? <Txt tone="sub">현재 위치가 서울 밖이에요. 볼 구를 골라 주세요.</Txt>
            : place.status === 'ok' && place.gu ? (
              <Button kind="primary" icon="LocateFixed" label={`현재 위치로 · ${place.gu}`} onPress={() => { update({ gu: place.gu, guSource: 'gps' }); onOpenChange?.(false); }} />
            ) : null}
        />
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', minHeight: touch, gap: space.sm },
  place: { flexDirection: 'row', alignItems: 'center', gap: space.sm, minHeight: touch, flexShrink: 1 },
});
