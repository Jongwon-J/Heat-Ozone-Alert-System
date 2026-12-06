/** 홈: 첫 줄에 내 구 상태(3초 규칙), 경보 시 어두운 화면 + 상태색 띠, 가장 큰 버튼은 '가까운 쉼터'(화면 아래). */
import { router } from 'expo-router';
import React, { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { api } from '../../api/endpoints';
import type { StatusResponse, Tomorrow } from '../../api/types';
import { Button } from '../../components/Button';
import { GuPicker } from '../../components/GuPicker';
import { Icon } from '../../components/Icon';
import { ErrorBox, StaleNote } from '../../components/Notice';
import { Screen } from '../../components/Screen';
import { Txt } from '../../components/Txt';
import { feelsLike, isAlertState, measuredAt, ozoneWord, STATE_ICON } from '../../logic/status';
import { useCachedFetch } from '../../state/cache';
import { useLive } from '../../state/live';
import { useSettings } from '../../state/settings';
import { radius, space, ThemeScope, touch, useTheme } from '../../theme';

export default function Home() {
  const { s, update } = useSettings();
  const { tick, meta } = useLive();
  const demoRunning = !!meta?.demo?.running;
  const st = useCachedFetch<StatusResponse>(s.gu ? `status:${s.gu}` : null, () => api.status(s.gu!), demoRunning ? tick : Math.floor(tick / 5));
  const tm = useCachedFetch<Tomorrow>('tomorrow', () => api.tomorrow(), demoRunning ? tick : Math.floor(tick / 30));
  const [picker, setPicker] = useState(false);
  const item = st.data?.items[0];
  const alert = !!item && isAlertState(item.state);
  return (
    <ThemeScope alert={alert}>
      <HomeBody st={st} tm={tm} gu={s.gu} onPickGu={() => setPicker(true)} />
      <GuPicker visible={picker} value={s.gu} onClose={() => setPicker(false)} onPick={(g) => update({ gu: g })} />
    </ThemeScope>
  );
}

function HomeBody({ st, tm, gu, onPickGu }: { st: ReturnType<typeof useCachedFetch<StatusResponse>>; tm: ReturnType<typeof useCachedFetch<Tomorrow>>; gu: string | null; onPickGu: () => void }) {
  const { c, s: pal, alert } = useTheme();
  const data = st.data;
  const item = data?.items[0];
  const tone = item ? pal[item.state] : pal.unknown;

  const footer = (
    <Button
      big
      icon="MapPin"
      label={alert ? '가까운 실내 쉼터 보기' : '가까운 쉼터'}
      bg={alert ? tone.solid : undefined}
      fg={alert ? tone.onSolid : undefined}
      onPress={() => router.push({ pathname: '/shelters', params: alert ? { from: 'alert' } : {} })}
    />
  );

  return (
    <Screen footer={footer}>
      <View style={styles.guRow}>
        <Pressable accessibilityRole="button" accessibilityLabel={`내 구 ${gu ?? '선택 안 됨'}, 바꾸기`} onPress={onPickGu} style={styles.guBtn}>
          <Txt v="heading">{gu ?? '구를 골라 주세요'}</Txt>
          <Icon name="ChevronDown" color={c.text} />
        </Pressable>
        {item ? <Txt tone="sub">{measuredAt(item.ozone.label_hour)}</Txt> : null}
      </View>

      {!data && st.loading ? <Txt v="title" tone="sub">불러오는 중…</Txt> : null}
      {!data && st.error ? <ErrorBox title="상태를 불러오지 못했어요" body="인터넷 연결을 확인한 뒤 다시 시도해 주세요." onRetry={st.reload} /> : null}

      {item && data ? (
        <>
          <View
            accessible
            accessibilityRole="summary"
            accessibilityLabel={`${gu} ${item.state_label}. ${item.headline}. ${item.subline}`}
            style={[styles.hero, alert ? { backgroundColor: tone.solid } : { borderLeftWidth: 6, borderLeftColor: tone.solid, paddingLeft: space.lg }]}
          >
            <View style={styles.heroTop}>
              <Icon name={STATE_ICON[item.state]} color={alert ? tone.onSolid : tone.fg} size={40} />
              <Txt v="label" color={alert ? tone.onSolid : tone.fg}>{item.state_label}</Txt>
            </View>
            <Txt v="display" color={alert ? tone.onSolid : c.text}>{item.headline}</Txt>
            <Txt v="bodyLg" color={alert ? tone.onSolid : c.text}>{item.subline}</Txt>
          </View>

          <View style={[styles.facts, { borderColor: c.line }]}>
            <Fact label="오존" value={ozoneWord(item.ozone.grade).replace('오존 ', '')} />
            <Fact label="체감온도" value={feelsLike(data.weather.feels_like_c).replace('체감 ', '')} />
            <Fact label="폭염 특보" value={data.heat_warning.known ? (data.heat_warning.active ? '발령 중' : '없음') : '확인 불가'} />
          </View>

          <View style={[styles.tomorrow, { borderColor: c.line }]}>
            <Txt v="label" tone="sub">{tm.data?.label ?? '내일'}</Txt>
            {tm.data ? (
              <>
                <Txt v="bodyLg">{tm.data.message}</Txt>
                {tm.data.at_max != null && tm.data.status !== 'no_forecast' ? <Txt tone="sub">{`낮 최고 체감 ${Math.round(tm.data.at_max)}℃`}</Txt> : null}
                <Txt tone="sub">{`출처: ${tm.data.source}`}</Txt>
              </>
            ) : (
              <Txt tone="sub">{tm.error ? '예보를 받지 못했어요' : '불러오는 중…'}</Txt>
            )}
          </View>

          <Txt tone="sub">
            {`${data.notice}. 참고: ${item.ozone.station} 오존 ${item.ozone.ppm?.toFixed(3) ?? '-'}ppm · 특보는 ${data.heat_warning.method}`}
          </Txt>
          {st.stale ? <StaleNote savedAt={st.savedAt} onRetry={st.reload} /> : null}
        </>
      ) : null}
    </Screen>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.fact} accessible accessibilityLabel={`${label} ${value}`}>
      <Txt tone="sub">{label}</Txt>
      <Txt v="heading">{value}</Txt>
    </View>
  );
}

const styles = StyleSheet.create({
  guRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  guBtn: { flexDirection: 'row', alignItems: 'center', gap: space.xs, minHeight: touch },
  hero: { gap: space.sm, padding: space.lg, borderRadius: radius },
  heroTop: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  facts: { flexDirection: 'row', borderTopWidth: 1, borderBottomWidth: 1, paddingVertical: space.md },
  fact: { flex: 1, gap: space.xs },
  tomorrow: { gap: space.xs, borderBottomWidth: 1, paddingBottom: space.lg },
});
