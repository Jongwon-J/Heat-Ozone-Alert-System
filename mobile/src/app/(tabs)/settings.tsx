/** 설정: 내 구, 이동 수단, 알림(휴대폰 권한 상태 포함), 위치 공유, 자료 출처. 데모·서버 주소는 '발표·개발용'에 접어 둠. */
import { router } from 'expo-router';
import React, { useState } from 'react';
import { Alert, Linking, Pressable, StyleSheet, TextInput, View } from 'react-native';
import { apiBase } from '../../api/client';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { GuPicker } from '../../components/GuPicker';
import { Icon } from '../../components/Icon';
import { Screen } from '../../components/Screen';
import { ScreenTitle, Section } from '../../components/Section';
import { Segmented } from '../../components/Segmented';
import { Switch } from '../../components/Switch';
import { Txt } from '../../components/Txt';
import { useLive } from '../../state/live';
import { locateOnce } from '../../state/location';
import { askNotification, supported } from '../../state/notifications';
import { useSettings } from '../../state/settings';
import { radius, space, stroke, touch, type as T, useTheme } from '../../theme';
import { demoDateText } from '../../logic/status';
import { TRAVEL_ITEMS } from '../../logic/travel';

export default function SettingsScreen() {
  const { s, update } = useSettings();
  const { meta, startDemo, stopDemo, online, reRegister, notifPerm, refreshNotifPerm, remotePush } = useLive();
  const { c } = useTheme();
  const [picker, setPicker] = useState(false);
  const [url, setUrl] = useState(s.apiUrl ?? '');
  const [busy, setBusy] = useState(false);
  const [dev, setDev] = useState(false);
  const demo = meta?.demo;

  const setShare = async (v: boolean) => {
    update({ shareLocation: v });
    if (v) {
      const r = await locateOnce(true);
      if (!r.ok) {
        update({ shareLocation: false });
        Alert.alert('위치를 확인하지 못해 켜지 못했어요', r.reason === 'denied' ? '휴대폰 설정에서 위치 권한을 허용해 주세요.' : '잠시 뒤 다시 시도해 주세요.');
      }
      else reRegister();
    }
  };
  const setAlerts = async (k: 'alerts' | 'forecast', v: boolean) => {
    if (v && supported) await askNotification();
    update({ [k]: v });
    refreshNotifPerm();
  };

  return (
    <Screen>
      <ScreenTitle title="설정" />

      <Section title="위치" first>
        <Card pad={0}>
          <Pressable accessibilityRole="button" accessibilityLabel={`주로 일하는 구 ${s.workGu ?? '정하지 않음'}, 바꾸기`} onPress={() => setPicker(true)} style={[styles.row, styles.last]}>
            <View style={{ flex: 1, gap: 2 }}>
              <Txt v="bodyLg">주로 일하는 구</Txt>
              <Txt tone="sub">{s.workGu ? '전날 저녁 예보 알림에 써요' : `선택 · 정하지 않으면 마지막 위치 구${s.lastGpsGu ? `(${s.lastGpsGu})` : ''}`}</Txt>
            </View>
            <Txt v="label" color={s.workGu ? c.text : c.textSub}>{s.workGu ?? '정하지 않음'}</Txt>
            <Icon name="ChevronRight" color={c.textSub} />
          </Pressable>
        </Card>
      </Section>

      <Section title="주로 쓰는 이동 수단">
        <Segmented label="주로 쓰는 이동 수단" value={s.travelMode} onChange={(m) => update({ travelMode: m })} items={TRAVEL_ITEMS} />
      </Section>

      <Section title="알림">
        {supported && notifPerm === 'denied' ? (
          <View style={[styles.warn, { borderColor: c.lineStrong }]}>
            <Txt>휴대폰 설정에서 이 앱 알림이 꺼져 있어 경보가 오지 않아요</Txt>
            <Button kind="secondary" label="휴대폰 설정 열기" onPress={() => Linking.openSettings()} />
          </View>
        ) : null}
        {supported && notifPerm === 'granted' && !remotePush ? (
          <Txt tone="sub">이 기기에선 앱이 열려 있을 때만 알림이 와요(Expo Go 제한)</Txt>
        ) : null}
        <Card pad={0}>
        <SwitchRow label="오존 나쁨 알림" sub="내 구 오존이 나빠지면 하루 2번까지, 다시 괜찮아지면 한 번 알림이 와요" value={s.alerts} onChange={(v) => setAlerts('alerts', v)} />
        <SwitchRow label="내일 예보 알림" sub="매일 저녁 7시, 내일 오존이 나쁠 것 같으면 알림이 와요" value={s.forecast} onChange={(v) => setAlerts('forecast', v)} />
        <SwitchRow label="알림에 가까운 쉼터 넣기" sub="알림에 가장 가까운 쉼터가 같이 와요, 위치는 100m 단위로 3시간만 써요" value={s.shareLocation} onChange={setShare} last />
        </Card>
        {!supported ? <Txt tone="sub">웹에서는 알림이 앱 화면 위에 떠요</Txt> : null}
      </Section>

      <Section title="자료와 한계">
        <Txt tone="sub">오존: 에어코리아 구별 측정소 1시간값. 실시간 값은 확정 전이라 나중에 바뀔 수 있어요.</Txt>
        <Txt tone="sub">폭염 특보·예보: 기상청. 폭염 특보가 없는 날에도 오존은 나쁠 수 있어요.</Txt>
        <Txt tone="sub">내일 예보: 에어코리아 대기질 예보와 기상청 단기예보만 써요(자체 예측 없음).</Txt>
        <Txt tone="sub">쉼터: 서울시 무더위 쉼터·이동노동자 쉼터 1,045곳. 편의점 동행쉼터·이륜차 정비센터는 준비 중이에요. 운영시간은 공휴일을 반영하지 못해요.</Txt>
        <Txt tone="sub">이동 시간: 도보는 분당 80m, 자동차는 서울 평균 통행속도로 잰 대략값이에요. 오토바이는 공식 속도 자료가 없어 거리만 나오고, 길찾기는 자동차 경로로 열려요.</Txt>
        <Txt tone="sub">위치: 쉼터를 찾을 때만 쓰고 저장하지 않아요.</Txt>
        <Button kind="secondary" label="처음 안내 다시 보기" onPress={() => { update({ onboarded: false }); router.replace('/onboarding'); }} />
      </Section>

      <Pressable accessibilityRole="button" accessibilityState={{ expanded: dev }} onPress={() => setDev(!dev)} style={[styles.row, styles.last]}>
        <Txt v="label" tone="sub" style={{ flex: 1 }}>발표·개발용</Txt>
        <Icon name={dev ? 'ChevronUp' : 'ChevronDown'} color={c.textSub} />
      </Pressable>
      {dev || demo?.running ? (
        <>
      <Section title="데모(과거 자료 재생)">
        <Txt tone="sub">{demo ? '과거 하루를 전날 저녁 7시부터 다음날 저녁까지 빠르게 재생해요. 재생 중엔 화면 맨 위에 표시돼요.' : '서버가 실제 자료 모드라 데모를 쓸 수 없어요'}</Txt>
        {demo ? (
          <>
            {(demo.dates ?? []).length > 1 ? (
              <View style={{ gap: space.xs }}>
                {demo.dates.map((d) => {
                  const on = (s.demoDate ?? demo.date) === d.date;
                  return (
                    <Pressable key={d.date} accessibilityRole="radio" accessibilityState={{ checked: on }} onPress={() => update({ demoDate: d.date })}
                      style={[styles.dateRow, on ? { borderColor: c.accent, backgroundColor: c.accentSoft } : { borderColor: c.line, backgroundColor: c.card }]}>
                      <Icon name={on ? 'CircleCheck' : 'Circle'} color={on ? c.accent : c.textSub} size={20} />
                      <View style={{ flex: 1 }}>
                        <Txt v="label">{demoDateText(d.date)}</Txt>
                        <Txt tone="sub">{d.title}</Txt>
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

        </>
      ) : null}

      <GuPicker visible={picker} value={s.workGu} title="주로 일하는 구" onClose={() => setPicker(false)} onPick={(g) => update({ workGu: g })}
        top={s.workGu ? <Button label="정하지 않음(마지막 위치 구 쓰기)" onPress={() => { update({ workGu: null }); setPicker(false); }} /> : null} />
    </Screen>
  );
}


function SwitchRow({ label, sub, value, onChange, last }: { label: string; sub: string; value: boolean; onChange: (v: boolean) => void; last?: boolean }) {
  const { c } = useTheme();
  return (
    <Pressable accessibilityRole="switch" accessibilityState={{ checked: value }} accessibilityLabel={label} accessibilityHint={sub} onPress={() => onChange(!value)} style={[styles.row, { borderBottomColor: c.line }, last && styles.last]}>
      <View style={{ flex: 1, gap: 2 }}>
        <Txt v="bodyLg">{label}</Txt>
        <Txt tone="sub">{sub}</Txt>
      </View>
      <Switch value={value} onChange={onChange} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md, minHeight: 56, paddingVertical: space.md, paddingHorizontal: space.lg + 2, borderBottomWidth: stroke.divider },
  last: { borderBottomWidth: 0 },
  warn: { borderWidth: stroke.control, borderRadius: radius, padding: space.md, gap: space.sm },
  dateRow: { flexDirection: 'row', alignItems: 'center', gap: space.sm, borderRadius: radius, padding: space.md, minHeight: touch, borderWidth: stroke.focus },
  input: { minHeight: touch, borderWidth: stroke.control, borderRadius: radius, paddingHorizontal: space.md, ...T.body },
});
