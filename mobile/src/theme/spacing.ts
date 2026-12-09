/** 간격 4 단위(xxs 2는 제목-부제처럼 붙어 있는 두 줄 사이만). 터치 최소 48dp. */
export const space = { xxs: 2, xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32, xxxl: 48 } as const;
/** 모서리: 카드 22, 누르는 것 14, 칩·배지 999(알약) */
export const radii = { card: 22, control: 14, pill: 999 } as const;
export const radius = radii.control;
export const touch = 48;
export const screenPad = 20;
export const cardPad = 20;
/** 선 아이콘 크기. xs 12는 지도 범례 색칸(18) 안 아이콘만. */
export const iconSize = { xs: 12, sm: 18, md: 22, lg: 28, xl: 36 } as const;
/** 색 원 안 아이콘(IconCircle)의 원 지름: sm 목록·카드 머리, md 홈 상태 카드, lg 온보딩. 안 아이콘은 md·lg·xl. */
export const circleSize = { sm: 44, md: 52, lg: 64 } as const;
/** 선 아이콘 두께(얇게) */
export const iconStroke = 1.75;
/** 선 두께: 구분선 1, 입력 테두리 1, 선택 테두리 1.5 */
export const stroke = { divider: 1, control: 1, focus: 1.5 } as const;
/** 섹션 간격: 카드 사이 16, 섹션 제목과 내용 8 */
export const section = { gap: space.sm, marginTop: space.xl } as const;
/** 그림자: 아주 옅게 한 단계 */
export const shadow = {
  shadowColor: '#1B2A41',
  shadowOpacity: 0.06,
  shadowRadius: 16,
  shadowOffset: { width: 0, height: 4 },
  elevation: 2,
} as const;
