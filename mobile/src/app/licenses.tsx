/** 오픈소스 라이선스: 앱과 서버가 쓰는 주요 패키지(버전·라이선스는 설치된 패키지 정보 기준, 2026-12-07). */
import { Stack } from 'expo-router';
import { View } from 'react-native';
import { Card } from '../components/Card';
import { Screen } from '../components/Screen';
import { Section } from '../components/Section';
import { Txt } from '../components/Txt';
import { space, useTheme } from '../theme';

const APP: [string, string][] = [
  ['React Native', 'MIT'], ['Expo · expo-router · expo-location · expo-notifications', 'MIT'], ['react-native-svg', 'MIT'],
  ['react-native-webview', 'MIT'], ['react-native-safe-area-context', 'MIT'], ['@react-native-async-storage/async-storage', 'MIT'],
  ['lucide-react-native (아이콘)', 'ISC'], ['Pretendard (글꼴)', 'SIL Open Font License 1.1'],
];
const SERVER: [string, string][] = [
  ['FastAPI', 'MIT'], ['Pydantic', 'MIT'], ['Uvicorn', 'BSD-3-Clause'], ['HTTPX', 'BSD-3-Clause'],
  ['NumPy', 'BSD-3-Clause 외'], ['SciPy', 'BSD-3-Clause'], ['pyproj', 'MIT'],
];

function List({ items }: { items: [string, string][] }) {
  const { c } = useTheme();
  return (
    <Card pad={0}>
      {items.map(([n, l], i) => (
        <View key={n} style={{ paddingHorizontal: space.lg + 2, paddingVertical: space.md, gap: space.xxs, borderBottomWidth: i < items.length - 1 ? 1 : 0, borderBottomColor: c.line }}>
          <Txt v="bodyStrong">{n}</Txt>
          <Txt v="caption" tone="sub">{l}</Txt>
        </View>
      ))}
    </Card>
  );
}

export default function Licenses() {
  return (
    <Screen>
      <Stack.Screen options={{ title: '오픈소스 라이선스', headerShown: true }} />
      <Section title="앱" first><List items={APP} /></Section>
      <Section title="서버"><List items={SERVER} /></Section>
      <Txt v="caption" tone="sub">지도는 카카오 지도 API 이용약관을 따라요.</Txt>
    </Screen>
  );
}
