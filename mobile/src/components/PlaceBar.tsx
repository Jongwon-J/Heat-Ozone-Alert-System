import React, { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { usePlace } from '../state/place';
import { useSettings } from '../state/settings';
import { space, touch, useTheme } from '../theme';
import { Button } from './Button';
import { GuPicker } from './GuPicker';
import { Icon } from './Icon';
import { Txt } from './Txt';

/**
 * 홈 맨 위: 현재 위치 구(GPS 자동) + 오른쪽 갱신 시각. 누르면 구를 직접 고르고, '현재 위치로'로 자동에 돌아간다.
 * open/onOpenChange를 주면 바깥(예: 서울 밖 안내 카드)에서도 고르기 창을 열 수 있다.
 */
export function PlaceBar({ right, open, onOpenChange }: { right?: React.ReactNode; open?: boolean; onOpenChange?: (v: boolean) => void }) {
  const { s, update } = useSettings();
  const place = usePlace();
  const { c } = useTheme();
  const [own, setOwn] = useState(false);
  const shown = open ?? own;
  const setShown = onOpenChange ?? setOwn;
  const auto = s.guSource === 'gps' && place.status === 'ok' && place.gu === s.gu;
  const outside = place.status === 'outside' && s.guSource === 'gps';
  const label = outside ? '서울 밖' : s.gu ?? '구 고르기';
  return (
    <View style={styles.row}>
      <Pressable accessibilityRole="button" accessibilityLabel={`${auto ? '현재 위치' : '고른 구'} ${label}, 구 바꾸기`} onPress={() => setShown(true)} style={styles.btn}>
        <Icon name={auto ? 'MapPin' : 'Map'} color={c.accent} size={20} />
        <Txt v="heading">{label}</Txt>
        {auto && place.dong ? <Txt tone="sub">{place.dong}</Txt> : null}
        <Icon name="ChevronDown" color={c.textSub} size={18} />
      </Pressable>
      {right}
      <GuPicker
        visible={shown}
        value={s.gu}
        onClose={() => setShown(false)}
        onPick={(g) => update({ gu: g, guSource: 'manual' })}
        top={place.status === 'ok' && place.gu && (s.guSource === 'manual' || s.gu !== place.gu) ? (
          <Button kind="primary" icon="LocateFixed" label={`현재 위치로 · ${place.gu}`} onPress={() => { update({ gu: place.gu, guSource: 'gps' }); setShown(false); }} />
        ) : place.status === 'outside' ? (
          <Txt tone="sub">현재 위치가 서울 밖이에요. 볼 구를 골라 주세요.</Txt>
        ) : null}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', minHeight: touch },
  btn: { flexDirection: 'row', alignItems: 'center', gap: space.xs + 2, minHeight: touch, flexShrink: 1 },
});
