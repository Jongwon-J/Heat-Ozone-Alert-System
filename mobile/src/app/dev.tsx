/** 숨은 개발자 메뉴(설정 > 앱 정보 > 버전 7번 누르기): 데모 시나리오(과거 자료 재생), 알림 미리보기, 서버 주소. */
import { router, Stack } from 'expo-router';
import { useState } from 'react';
import { Alert, Pressable, StyleSheet, TextInput, View } from 'react-native';
import { apiBase } from '../api/client';
import { Button } from '../components/Button';
import { Icon } from '../components/Icon';
import { Screen } from '../components/Screen';
import { Section } from '../components/Section';
import { Segmented } from '../components/Segmented';
import { Txt } from '../components/Txt';
import { demoDateText } from '../logic/status';
import { useLive } from '../state/live';
import { useSettings } from '../state/settings';
import type { PreviewKind } from '../api/types';
import { radius, space, stroke, touch, type as T, useTheme } from '../theme';

export default function Dev() {
  const { s, update } = useSettings();
  const { meta, startDemo, stopDemo, online, previewNotify } = useLive();
  const { c } = useTheme();
  const [url, setUrl] = useState(s.apiUrl ?? '');
  const [busy, setBusy] = useState(false);
  const demo = meta?.demo;
  return (
    <Screen>
      <Stack.Screen options={{ title: '개발자 메뉴', headerShown: true }} />
      <Section title="데모 시나리오" first>
        <Txt tone="sub">{demo ? '과거 하루를 전날 저녁 7시부터 빠르게 재생해요. 재생 중에는 GPS 대신 시나리오의 예시 위치를 써요' : '서버가 실제 자료 모드예요'}</Txt>
        {demo ? (
          <>
            {(demo.dates ?? []).filter((d) => !d.hidden).length > 1 ? (
              <View style={{ gap: space.xs }}>
                {demo.dates.filter((d) => !d.hidden).map((d) => {
                  const on = (s.demoDate ?? demo.date) === d.date;
                  return (
                    <Pressable key={d.date} accessibilityRole="radio" accessibilityState={{ checked: on }} onPress={() => update({ demoDate: d.date })}
                      style={[styles.dateRow, on ? { borderColor: c.accent, backgroundColor: c.accentSoft } : { borderColor: c.line, backgroundColor: c.card }]}>
                      <Icon name={on ? 'CircleCheck' : 'Circle'} color={on ? c.accent : c.textSub} size={20} />
                      <View style={{ flex: 1 }}>
                        <Txt v="label">{d.key ? `${d.key} · ` : ''}{d.title}</Txt>
                        <Txt tone="sub">{demoDateText(d.date)}{d.place ? ` · ${d.place.name}` : ''}</Txt>
                      </View>
                    </Pressable>
                  );
                })}
              </View>
            ) : null}
            <Segmented label="재생 속도(1시간당)" value={String(s.demoSecondsPerHour) as '10' | '20' | '40'} onChange={(v) => update({ demoSecondsPerHour: Number(v) })}
              items={[{ key: '10', label: '10초' }, { key: '20', label: '20초' }, { key: '40', label: '40초' }]} />
            <Button
              kind="primary"
              icon={demo.running ? 'Square' : 'Play'}
              label={demo.running ? '재생 멈추기' : '재생 시작'}
              disabled={busy}
              onPress={async () => {
                setBusy(true);
                try {
                  if (demo.running) await stopDemo();
                  else {
                    await startDemo(s.demoDate ?? demo.date);
                    router.push('/');
                  }
                } catch (e) {
                  Alert.alert(demo.running ? '데모를 멈추지 못했어요' : '데모를 시작하지 못했어요', e instanceof Error ? e.message : undefined);
                } finally {
                  setBusy(false);
                }
              }}
            />
          </>
        ) : null}
      </Section>

      <Section title="알림 미리보기">
        <Txt tone="sub">데모 A·B 날짜의 실제 측정값으로 만든 예시 알림을 바로 띄워요(폰은 알림, 웹은 화면 위 배너)</Txt>
        <View style={styles.grid}>
          {PREVIEWS.map(([k, label]) => (
            <View key={k} style={styles.cell}>
              <Button kind="secondary" label={label} onPress={async () => {
                try {
                  await previewNotify(k);
                } catch (e) {
                  Alert.alert('미리보기를 만들지 못했어요', e instanceof Error ? e.message : undefined);
                }
              }} />
            </View>
          ))}
        </View>
      </Section>

      <Section title="서버 연결">
        <Txt tone="sub">{online ? `연결됨 · ${apiBase()}` : `연결 안 됨 · ${apiBase()}`}</Txt>
        <TextInput
          value={url}
          onChangeText={setUrl}
          placeholder="예: http://192.168.0.10:8000 (비우면 자동)"
          placeholderTextColor={c.textSub}
          autoCapitalize="none"
          autoCorrect={false}
          accessibilityLabel="서버 주소"
          style={[styles.input, { borderColor: c.lineStrong, color: c.text, backgroundColor: c.card }]}
        />
        <Button kind="secondary" label="서버 주소 저장" onPress={() => update({ apiUrl: url.trim() || null })} />
      </Section>

    </Screen>
  );
}

const PREVIEWS: [PreviewKind, string][] = [
  ['ozone', '오존 나쁨'], ['heat', '폭염 단독'], ['blind', '사각지대'], ['compound', '복합 위험'], ['release', '해제'], ['forecast', '전날 19시'],
];

const styles = StyleSheet.create({
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  cell: { flexBasis: '47%', flexGrow: 1 },
  dateRow: { flexDirection: 'row', alignItems: 'center', gap: space.sm, borderRadius: radius, padding: space.md, minHeight: touch, borderWidth: stroke.focus },
  input: { minHeight: touch, borderWidth: stroke.control, borderRadius: radius, paddingHorizontal: space.md, ...T.body },
});
