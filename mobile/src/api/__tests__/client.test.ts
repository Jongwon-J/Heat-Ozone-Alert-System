import { describe, expect, it } from '@jest/globals';
import { baseFromHostUri } from '../client';

describe('Metro 주소 → API 주소(:8000을 붙이지 않음)', () => {
  it('같은 와이파이(LAN): http + Metro 포트', () => {
    expect(baseFromHostUri('192.168.0.10:8081')).toBe('http://192.168.0.10:8081');
  });
  it('IPv6 주소도 그대로', () => {
    expect(baseFromHostUri('[2001:db8::1]:8081')).toBe('http://[2001:db8::1]:8081');
  });
  it('터널(on.expo.app, exp.direct, ngrok): https, 포트 없음', () => {
    expect(baseFromHostUri('c-abc-mxd8yq8snpzgests.on.expo.app')).toBe('https://c-abc-mxd8yq8snpzgests.on.expo.app');
    expect(baseFromHostUri('abcd-anonymous-8081.exp.direct')).toBe('https://abcd-anonymous-8081.exp.direct');
    expect(baseFromHostUri('abcd-anonymous-8081.exp.direct:80')).toBe('https://abcd-anonymous-8081.exp.direct');
    expect(baseFromHostUri('xyz.ngrok-free.app')).toBe('https://xyz.ngrok-free.app');
  });
  it('포트 없는 IP는 http', () => {
    expect(baseFromHostUri('192.168.0.10')).toBe('http://192.168.0.10');
  });
  it('없으면 null(→ localhost:8000)', () => {
    expect(baseFromHostUri(undefined)).toBeNull();
    expect(baseFromHostUri('')).toBeNull();
  });
});
