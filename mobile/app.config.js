/**
 * app.json + 카카오 지도 JavaScript 키. 키는 저장소 맨 위 .env(git 제외)의 EXPO_PUBLIC_KAKAO_JS_KEY에서 읽는다.
 * (JS 키는 앱·웹 화면에 실려 나가는 공개용 키이고, 등록한 도메인에서만 동작한다. 값은 출력하지 않는다.)
 */
const fs = require('fs');
const path = require('path');

function fromEnvFile(name) {
  try {
    const txt = fs.readFileSync(path.join(__dirname, '..', '.env'), 'utf8');
    const m = txt.match(new RegExp(`^${name}=(.*)$`, 'm'));
    return m ? m[1].trim().replace(/^["']|["']$/g, '') : '';
  } catch {
    return '';
  }
}

module.exports = ({ config }) => ({
  ...config,
  // KAKAO_MAP_OFF=1이면 키를 넣지 않는다(대체 SVG 지도 확인용)
  extra: { ...(config.extra || {}), kakaoJsKey: process.env.KAKAO_MAP_OFF === '1' ? '' : process.env.EXPO_PUBLIC_KAKAO_JS_KEY || fromEnvFile('EXPO_PUBLIC_KAKAO_JS_KEY') },
});
