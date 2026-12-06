/** 개인정보 처리방침: 위치·알림의 내부 규칙(100m 칸, 3시간, 하루 2번)은 여기에만 적는다. */
import { Stack } from 'expo-router';
import { View } from 'react-native';
import { Card } from '../components/Card';
import { Screen } from '../components/Screen';
import { Section } from '../components/Section';
import { Txt } from '../components/Txt';
import { space } from '../theme';

const ITEMS: { t: string; b: string[] }[] = [
  {
    t: '위치',
    b: [
      '앱을 열 때, 쉼터 화면에서 위치를 새로 고칠 때만 한 번 확인해요. 백그라운드에서 위치를 추적하지 않아요.',
      '위치는 서버에서 서울 100m 칸 번호와 구·동 이름으로 바뀐 뒤 버려져요. 좌표는 저장하지 않고 서버 기록(로그)에도 남기지 않아요.',
      '지도의 길찾기 경로는 내 좌표 대신 100m 칸 번호로 계산해요.',
    ],
  },
  {
    t: '알림에 가까운 쉼터 표시',
    b: [
      '켜 두면 100m 칸 번호를 서버에 최대 3시간 보관해 알림에 가장 가까운 실내 쉼터를 넣어요. 3시간이 지나면 지워요.',
      '끄면 칸 번호를 바로 지우고, 알림에서 쉼터 문장이 빠져요.',
    ],
  },
  {
    t: '알림',
    b: [
      '오존 \'나쁨\' 발령 알림은 하루 최대 2번, 해제 알림은 발령마다 1번이에요.',
      '발령 알림은 오전 11시~오후 6시 측정값일 때만 보내요.',
      '오늘 측정값이 없을 때 화면에 보여 주는 \'지난 값\'은 알림에 쓰지 않아요.',
      '내일 예보 알림은 매일 오후 7시, 에어코리아 예보가 \'나쁨\'이고 폭염 특보 수준의 더위는 예보되지 않을 때 와요.',
    ],
  },
  {
    t: '서버에 보관하는 것',
    b: [
      '임의로 만든 기기 번호, 알림 토큰, 보고 있는 구와 주로 일하는 구, 알림 설정, 이동 수단.',
      '이름·전화번호·이메일 같은 정보는 받지 않아요.',
    ],
  },
  {
    t: '다른 회사로 가는 정보',
    b: [
      '카카오: 지도를 그릴 때 지도 화면 범위가 카카오 지도 서버로 가요.',
      '카카오모빌리티: 차 경로를 볼 때 내 100m 칸 가운데 좌표와 쉼터 좌표가 가요.',
      'Expo: 휴대폰 알림을 보낼 때 알림 토큰과 알림 문구가 가요.',
    ],
  },
];

export default function Privacy() {
  return (
    <Screen>
      <Stack.Screen options={{ title: '개인정보 처리방침', headerShown: true }} />
      {ITEMS.map((it, i) => (
        <Section key={it.t} title={it.t} first={i === 0}>
          <Card style={{ gap: space.sm }}>
            {it.b.map((x) => (
              <View key={x} style={{ flexDirection: 'row', gap: space.sm }}>
                <Txt tone="sub">·</Txt>
                <Txt style={{ flex: 1 }}>{x}</Txt>
              </View>
            ))}
          </Card>
        </Section>
      ))}
    </Screen>
  );
}
