/** 간격 4 단위. 모서리는 8 하나, 그림자 없음. 터치 최소 48dp. */
export const space = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32, xxxl: 48 } as const;
export const radius = 8;
export const touch = 48;
export const screenPad = 20;
export const iconSize = { sm: 20, md: 24, lg: 32, xl: 40 } as const;
export const iconStroke = 2;
/** 선 두께 세 가지: 구분선 1, 누를 수 있는 테두리 1.5, 강조 2 */
export const stroke = { divider: 1, control: 1.5, focus: 2 } as const;
/** 섹션 간격: 섹션 사이 32, 섹션 제목과 내용 사이 8 */
export const section = { gap: space.sm, marginTop: space.xxl } as const;
