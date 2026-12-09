/** 설정: 위치(주로 일하는 구), 이동 수단, 알림, 앱 정보(버전·개인정보 처리방침·데이터 제공·오픈소스 라이선스). 버전을 7번 누르면 개발자 메뉴. */
import Constants from 'expo-constants';
import { router } from 'expo-router';
import { useRef, useState } from 'react';
import { Alert, Linking, Pressable, StyleSheet, View } from 'react-native';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { GuPicker } from '../../components/GuPicker';
import { Icon } from '../../components/Icon';
import { kakaoKey } from '../../components/KakaoMap';
import { Screen } from '../../components/Screen';
import { ScreenTitle, Section } from '../../components/Section';
import { Segmented } from '../../components/Segmented';
import { Switch } from '../../components/Switch';
import { Txt } from '../../components/Txt';
import { TRAVEL_ITEMS } from '../../logic/travel';
import { useLive } from '../../state/live';
import { locateOnce } from '../../state/location';
import { askNotification, supported } from '../../state/notifications';
import { useSettings } from '../../state/settings';
import { iconSize, space, stroke, useTheme } from '../../theme';

const DEV_TAPS = 7;

export default function SettingsScreen() {
  const { s, update } = useSettings();
  const { reRegister, notifPerm, refreshNotifPerm, remotePush, meta, shelterInAlerts } = useLive();
  const demoMode = meta?.mode === 'demo';
  const { c } = useTheme();
  const [picker, setPicker] = useState(false);
  const taps = useRef({ n: 0, t: 0 });
  const version = Constants.expoConfig?.version ?? '1.0.0';

  const setShare = async (v: boolean) => {
    update({ shareLocation: v });
    if (v) {
      const r = await locateOnce(true);
      if (!r.ok) {
        update({ shareLocation: false });
        Alert.alert('위치를 확인하지 못했어요', r.reason === 'denied' ? '휴대폰 설정에서 위치를 허용해 주세요.' : '잠시 뒤 다시 해 주세요.');
      } else reRegister();
    } else reRegister();
  };
  const setAlerts = async (k: 'alerts' | 'forecast', v: boolean) => {
    if (v && supported) await askNotification();
    update({ [k]: v });
    refreshNotifPerm();
  };
  const tapVersion = () => {
    const now = Date.now();
    const t = taps.current;
    t.n = now - t.t < 1500 ? t.n + 1 : 1;     // 1.5초 안에 이어서 누를 때만 센다
    t.t = now;
    if (t.n >= DEV_TAPS) {
      t.n = 0;
      router.push('/dev');
    }
  };

  return (
    <Screen>
      <ScreenTitle title="설정" />

      <Section title="위치" first>
        <Card pad={0}>
          <Row label="주로 일하는 구" sub={s.workGu ? '내일 예보 알림에 써요' : `선택 · 없으면 마지막 위치 구${s.lastGpsGu ? `(${s.lastGpsGu})` : ''}`}
            value={s.workGu ?? '정하지 않음'} onPress={() => setPicker(true)} last />
        </Card>
      </Section>

      <Section title="이동 수단">
        <Segmented label="이동 수단" value={s.travelMode} onChange={(m) => update({ travelMode: m })} items={TRAVEL_ITEMS} />
      </Section>

      <Section title="알림">
        {supported && notifPerm === 'denied' ? (
          <Card style={{ gap: space.sm }}>
            <Txt>휴대폰에서 이 앱 알림이 꺼져 있어요</Txt>
            <Button label="휴대폰 설정 열기" onPress={() => Linking.openSettings()} />
          </Card>
        ) : null}
        {supported && notifPerm === 'granted' && !remotePush ? <Txt v="caption" tone="sub">이 기기는 앱이 열려 있을 때만 알림이 와요(Expo Go)</Txt> : null}
        <Card pad={0}>
          <SwitchRow label="실시간 경보" sub="오존 '나쁨'·폭염특보 발령, 해제 시 알림" value={s.alerts} onChange={(v) => setAlerts('alerts', v)} />
          <SwitchRow label="내일 예보" sub="매일 오후 7시" value={s.forecast} onChange={(v) => setAlerts('forecast', v)} />
          {/* 실사용은 기본 꺼짐(온보딩에서 고름). 데모는 예시 위치를 쓰므로 자동으로 켜지고 여기서 바꿀 수 없다 */}
          <SwitchRow label="알림에 가까운 쉼터 표시" sub={demoMode ? '데모 중에는 예시 위치로 자동으로 켜져요' : '켜면 가장 가까운 쉼터와 도보 시간이 같이 와요. 위치는 저장되지 않아요'}
            value={shelterInAlerts} onChange={setShare} disabled={demoMode} last />
        </Card>
      </Section>

      <Section title="앱 정보">
        <Card pad={0}>
          <Pressable accessibilityRole="text" accessibilityLabel={`버전 ${version}`} onPress={tapVersion} style={[styles.row, { borderBottomColor: c.line }]}>
            <Txt v="bodyLg" style={{ flex: 1 }}>버전</Txt>
            <Txt tone="sub">{version}</Txt>
          </Pressable>
          <Row label="앱 사용법" onPress={() => { update({ onboarded: false }); router.replace('/onboarding'); }} />
          <Row label="개인정보 처리방침" onPress={() => router.push('/privacy')} />
          <Row label="오픈소스 라이선스" onPress={() => router.push('/licenses')} last />
        </Card>
        <Txt v="caption" tone="sub" style={styles.credit}>
          {`데이터 제공: 에어코리아(한국환경공단), 기상청, 서울시${kakaoKey() ? '\n지도: 카카오맵' : ''}`}
        </Txt>
      </Section>

      <GuPicker visible={picker} value={s.workGu} title="주로 일하는 구" onClose={() => setPicker(false)} onPick={(g) => update({ workGu: g })}
        top={s.workGu ? <Button label="정하지 않음(마지막 위치 구)" onPress={() => { update({ workGu: null }); setPicker(false); }} /> : null} />
    </Screen>
  );
}

function Row({ label, sub, value, onPress, last }: { label: string; sub?: string; value?: string; onPress: () => void; last?: boolean }) {
  const { c } = useTheme();
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={[label, value].filter(Boolean).join(', ')} onPress={onPress}
      style={[styles.row, { borderBottomColor: c.line }, last && styles.last]}>
      <View style={{ flex: 1, gap: space.xxs }}>
        <Txt v="bodyLg">{label}</Txt>
        {sub ? <Txt v="caption" tone="sub">{sub}</Txt> : null}
      </View>
      {value ? <Txt tone="sub">{value}</Txt> : null}
      <Icon name="ChevronRight" color={c.textSub} size={iconSize.md} />
    </Pressable>
  );
}

function SwitchRow({ label, sub, value, onChange, last, disabled }: { label: string; sub: string; value: boolean; onChange: (v: boolean) => void; last?: boolean; disabled?: boolean }) {
  const { c } = useTheme();
  return (
    <Pressable accessibilityRole="switch" accessibilityState={{ checked: value, disabled }} accessibilityLabel={label} accessibilityHint={sub} disabled={disabled} onPress={() => onChange(!value)}
      style={[styles.row, { borderBottomColor: c.line }, last && styles.last]}>
      <View style={{ flex: 1, gap: space.xxs }}>
        <Txt v="bodyLg">{label}</Txt>
        <Txt v="caption" tone="sub">{sub}</Txt>
      </View>
      <Switch value={value} onChange={onChange} disabled={disabled} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md, minHeight: 56, paddingVertical: space.md, paddingHorizontal: space.lg + 2, borderBottomWidth: stroke.divider },
  last: { borderBottomWidth: 0 },
  credit: { paddingHorizontal: space.xs, marginTop: space.xs },
});
