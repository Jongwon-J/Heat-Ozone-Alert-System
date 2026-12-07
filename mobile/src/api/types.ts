/** 서버 응답 타입 (server/app/main.py와 맞춤) */
import type { StateKey } from '../theme/colors';

export type GuStatus = {
  gu: string;
  state: StateKey;
  state_label: string;
  headline: string;
  subline: string;
  // date: 측정 날짜(오늘 값이 없으면 마지막 측정 날), stale: 측정 후 2시간이 넘은 값(화면 표시만, 발령·해제 판정에 안 씀)
  ozone: { ppm: number | null; grade: string | null; label_hour: number | null; station: string; date?: string | null; stale?: boolean };
  alert_active: boolean;
  alerts_today: number;
  provisional: boolean;
};

export type StatusResponse = {
  as_of: string;
  mode: 'demo' | 'live';
  demo_label: string | null;
  heat_warning: { active: boolean; method: string; known: boolean; level?: string | null };   // level: 주의보·경보(재현값은 '특보')
  /** 공식 오존주의보(서울 전체 하나). 데모 B는 에어코리아로 확인한 실제 발령 시각(14~16시). 실서비스는 아직 없음(null) */
  ozone_advisory?: { active: boolean; area: string; source: string; from: number; to: number; issue_ppm?: number | null; method?: string } | null;
  weather: { feels_like_c: number | null; temp_c: number | null; humidity: number | null; label_hour: number | null; station: string };
  provisional: boolean;
  notice: string;
  items: GuStatus[];
};

export type Tomorrow = {
  status: 'possible' | 'heat_possible' | 'not_expected' | 'no_forecast' | 'weather_missing';
  ozone_grade: string | null;
  at_max: number | null;
  message: string;
  source: string;
  notes: string[];
  for_date: string;
  approximate: boolean;
  label: string;
  example?: boolean;               // 데모: 실제 예보 기록이 아닌 '예시'(전날 19시 예시와 같은 자료)
};

export type TravelMode = 'walk' | 'car';
export type TravelCfg = { m_per_min: number | null; provisional: boolean; source: string };

export type Shelter = {
  id: number;
  name: string;
  kind: 'heat_shelter' | 'mobile_worker';
  kind_label: string;
  category: string;
  indoor: '실내' | '야외' | null;
  hours: { days: string | null; start: string | null; end: string | null } | null;
  address: string | null;
  lat: number;
  lon: number;
  gu: string | null;
  distance_m?: number;
  minutes?: number | null;
  provisional?: boolean;
  open_now?: boolean | null;
  straight?: boolean;               // 보행망으로 닿지 않아 직선거리
};

/** 구 쉼터 목록: 거리 기준점(내 위치 또는 구청) */
export type ByGuResponse = {
  gu: string; mode?: TravelMode; items: Shelter[]; note: string; basis?: string;
  origin: { kind: 'me' | 'office'; name: string; address?: string; lat?: number; lon?: number } | null;
};

export type Place = { in_seoul: boolean; gu: string | null; dong: string | null; cell: string | null; approximate?: boolean };

export type RouteResponse = {
  available: boolean;
  shelter: { id: number; lat: number; lon: number };
  mode?: 'walk' | 'car';
  coords?: [number, number][];      // [위도, 경도]
  distance_m?: number;
  minutes?: number | null;
  provisional?: boolean;
  source?: string;
};

export type NearestResponse = {
  mode: TravelMode;
  travel: TravelCfg;
  approximate_cell: boolean;
  items: Shelter[];
  fallback_straight: boolean;
  pending_kinds: string[];
  out_of_seoul?: boolean;
};

export type AppEvent = {
  source?: string;                 // 미리보기: 숫자를 가져온 자료
  id: string;
  kind: 'issue' | 'release' | 'close' | 'forecast';
  gu: string;
  title: string;
  body: string;
  at: string;
  label?: number;
  state?: StateKey;
  prev?: StateKey | null;          // 해제 전 상태
  example?: boolean;               // 실제 기록이 아닌 '예시'(데모 전날 19시 알림·미리보기)
  nearest?: { id?: number; name: string; minutes: number | null; distance_m: number; indoor: string; mode: TravelMode; lat?: number; lon?: number } | null;
};

export type Meta = {
  mode: 'demo' | 'live';
  now: string;
  demo: {
    date: string; running: boolean; paused?: boolean; phase: 'idle' | 'prev_evening' | 'playing' | 'ended'; session: string;
    seconds_per_hour: number; label: string; scenario?: DemoScenario | null; dates: DemoScenario[];
    /** 발표 데모: 서버가 데모 모드면 앱이 켜지자마자 이 날짜·시각부터 재생('처음부터'도 이 시각) */
    presentation?: { date: string; start_time: string } | null;
  } | null;
  travel: Record<TravelMode, TravelCfg>;
  notes: string[];
};

/** 데모 시나리오(A 사각지대 · B 복합 위험). place: GPS 대신 쓰는 예시 위치 */
export type DemoScenario = {
  date: string; title: string; key?: string; gu?: string; hidden?: boolean; prev_evening_example?: boolean;
  place?: { name: string; lat: number; lon: number; note?: string };
};

export type ScheduledEvent = AppEvent & { fire_in: number };
export type PreviewKind = 'ozone' | 'heat' | 'blind' | 'compound' | 'release' | 'forecast';
