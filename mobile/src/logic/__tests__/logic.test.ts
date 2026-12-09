import { describe, expect, it } from '@jest/globals';
import { routeLinks } from '../deeplink';
import { takeNew } from '../events';
import { ago, alertShelterValid, clockOf, demoDateText, escalatedToAlert, feelsLike, isAlertState, measuredAt } from '../status';
import { distanceText, hoursText, shelterName, travelMain, travelNote } from '../travel';
import type { AppEvent } from '../../api/types';

const ev = (id: string): AppEvent => ({ id, kind: 'issue', gu: '강서구', title: 't', body: 'b', at: '' });

describe('상태 문구', () => {
  it('경보 상태는 사각지대·복합만', () => {
    expect(['safe', 'heat', 'blind', 'compound', 'unknown'].map((s) => isAlertState(s as never))).toEqual([false, false, true, true, false]);
  });
  it('햅틱은 같은 구에서 경보로 올라갈 때만', () => {
    const g = (state: string, gu = '강남구') => ({ gu, state: state as never });
    expect(escalatedToAlert(g('safe'), g('compound'))).toBe(true);
    expect(escalatedToAlert(g('heat'), g('compound'))).toBe(true);
    expect(escalatedToAlert(g('safe'), g('blind'))).toBe(true);
    expect(escalatedToAlert(null, g('compound'))).toBe(false);            // 처음 불러옴
    expect(escalatedToAlert(g('safe', '강서구'), g('compound'))).toBe(false); // 구가 바뀜
    expect(escalatedToAlert(g('blind'), g('compound'))).toBe(false);      // 경보끼리
    expect(escalatedToAlert(g('compound'), g('safe'))).toBe(false);       // 내려감
    expect(escalatedToAlert(g('safe'), g('heat'))).toBe(false);           // 폭염 특보만은 경보 아님
  });
  it('측정 시각·경과·체감', () => {
    expect(measuredAt(13)).toBe('13시 측정');
    expect(measuredAt(null)).toBe('측정값 없음');
    expect(ago(0, 30_000)).toBe('방금');
    expect(ago(0, 5 * 60_000)).toBe('5분 전');
    expect(ago(0, 125 * 60_000)).toBe('2시간 전');
    expect(feelsLike(30.6)).toBe('체감 31℃');
    expect(clockOf('2024-06-14T13:20:00.1+09:00')).toBe('13:20');
  });
});

describe('이동 시간', () => {
  it('도보는 분, 오토바이는 거리만, 자동차는 임시값', () => {
    expect(travelMain({ minutes: 6, distance_m: 480, provisional: false }, 'walk')).toEqual({ main: '도보 6분', provisional: false, distanceOnly: false });
    expect(travelMain({ minutes: null, distance_m: 1234, provisional: true }, 'car')).toEqual({ main: '도로 1.2km', provisional: false, distanceOnly: true });
    expect(travelMain({ minutes: 4, distance_m: 1300, provisional: true }, 'car').main).toBe('차 약 4분');
    expect(travelMain({ minutes: 3, distance_m: 900, provisional: true }, 'car').provisional).toBe(true);
    expect(travelMain({ minutes: null, distance_m: 300 }, 'walk', true).main).toBe('직선 300m');
  });
  it('거리·운영시간 표기', () => {
    expect(distanceText(487)).toBe('490m');
    expect(distanceText(2500)).toBe('2.5km');
    expect(hoursText({ days: '월,화,수,목,금', start: '09:00', end: '18:00' })).toBe('평일 09:00~18:00');
    expect(hoursText({ days: '월,화,수,목,금,토,일', start: '00:00', end: '24:00' })).toBe('매일 24시간');
    expect(hoursText(null)).toBe('운영시간 준비 중');
  });
  it('속도 출처 안내', () => {
    expect(travelNote('car', { m_per_min: 366.7, provisional: true, source: '서울시 2024 평일 평균 22.0km/h (보도 기준, 임시값)' })).toContain('22km/h');
  });
  it('밤을 넘는 운영시간·쉼터 이름 띄어쓰기', () => {
    expect(hoursText({ days: '월,화,수,목,금,토,일', start: '08:00', end: '03:00' })).toBe('매일 08:00~다음날 03:00');
    expect(hoursText({ days: '월,화,수,목,금', start: '09:00', end: '18:00' })).toBe('평일 09:00~18:00');
    expect(shelterName('강서구플랫폼노동자쉼터1호점')).toBe('강서구플랫폼노동자쉼터 1호점');
  });
});

describe('데모 날짜 표기', () => {
  it('요일 포함', () => {
    expect(demoDateText('2024-06-14')).toBe('2024년 6월 14일(금)');
    expect(demoDateText('2024-09-10')).toBe('2024년 9월 10일(화)');
  });
});

describe('길찾기 링크', () => {
  it('도보는 FOOT, 오토바이·자동차는 CAR, 출발지 없으면 생략', () => {
    const d = { lat: 37.5, lon: 127.0, name: '강서구청' };
    expect(routeLinks(d, { lat: 37.4, lon: 126.9 }, 'walk').kakaoApp).toBe('kakaomap://route?sp=37.4,126.9&ep=37.5,127&by=FOOT');
    expect(routeLinks(d, null, 'car').kakaoApp).toBe('kakaomap://route?ep=37.5,127&by=CAR');
    expect(routeLinks(d, null, 'walk').kakaoWeb).toBe(`https://map.kakao.com/link/to/${encodeURIComponent('강서구청')},37.5,127`);
    expect(routeLinks(d, null, 'car').naverApp).toContain('nmap://route/car?');
  });
});

describe('알림 중복 방지', () => {
  it('본 이벤트는 다시 보이지 않음', () => {
    const a = takeNew([ev('1'), ev('2')], []);
    expect(a.fresh.map((e) => e.id)).toEqual(['1', '2']);
    const b = takeNew([ev('1'), ev('2'), ev('3')], a.seen);
    expect(b.fresh.map((e) => e.id)).toEqual(['3']);
  });
  it('본 목록은 300개까지만', () => {
    const many = Array.from({ length: 400 }, (_, i) => ev(String(i)));
    expect(takeNew(many, []).seen.length).toBe(300);
  });
});

describe('홈 버튼 알림 속 쉼터가 유효한지', () => {
  const sh = { gu: '강남구', lat: 37.4995, lon: 127.0331 };
  const here = { lat: 37.5006, lon: 127.0364 };
  it('같은 구·경보 중·가까움·열림이면 유효', () => {
    expect(alertShelterValid(sh, { gu: '강남구', danger: true, pos: here, openNow: true })).toBe(true);
    expect(alertShelterValid(sh, { gu: '강남구', danger: true, pos: null })).toBe(true);
  });
  it('해제(안전)·다른 구·2km 밖·지금 닫힘·없음이면 가장 가까운 쉼터로', () => {
    expect(alertShelterValid(sh, { gu: '강남구', danger: false, pos: here })).toBe(false);
    expect(alertShelterValid(sh, { gu: '서초구', danger: true, pos: here })).toBe(false);
    expect(alertShelterValid(sh, { gu: '강남구', danger: true, pos: { lat: 37.55, lon: 126.85 } })).toBe(false);
    expect(alertShelterValid(sh, { gu: '강남구', danger: true, pos: here, openNow: false })).toBe(false);
    expect(alertShelterValid(null, { gu: '강남구', danger: true, pos: here })).toBe(false);
  });
});
