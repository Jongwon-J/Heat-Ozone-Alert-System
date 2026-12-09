/**
 * Metro 개발 서버 설정 + 우리 API 서버로 넘기는 프록시(대리 전달).
 *
 * 왜: `npx expo start --tunnel`의 터널은 Metro(앱 화면 묶음)만 밖으로 열어 준다. 앱이 서버를 '터널 주소:8000'에서
 * 찾으면 폰에서 닿지 않는다. 그래서 Metro가 API 경로(/v1/…, /route/…) 요청을 같은 컴퓨터의 API 서버로 넘긴다.
 * 터널 하나로 앱 화면과 API가 함께 간다(웹 `expo start --web`도 같은 주소로 API를 부른다).
 *
 * - 넘길 곳: 환경변수 API_PROXY_TARGET(기본 http://127.0.0.1:8000)
 * - API 서버가 꺼져 있으면 502 + {"proxy":"server_unreachable"}로 답한다(앱이 '서버에 연결할 수 없어요'로 구분)
 * - 요청 본문(좌표 등)은 그대로 흘려보내기만 하고 기록하지 않는다
 */
const http = require('http');
const { getDefaultConfig } = require('expo/metro-config');

const config = getDefaultConfig(__dirname);

const TARGET = new URL(process.env.API_PROXY_TARGET || 'http://127.0.0.1:8000');
const API_PATH = /^\/(v1\/|route\/(walk|car)(\?|$))/;

function proxy(req, res) {
  const headers = { ...req.headers, host: TARGET.host };
  delete headers.connection;
  const up = http.request(
    { protocol: TARGET.protocol, hostname: TARGET.hostname, port: TARGET.port || 80, method: req.method, path: req.url, headers, timeout: 15000 },
    (r) => {
      res.writeHead(r.statusCode || 502, r.headers);
      r.pipe(res);
    },
  );
  const fail = () => {
    if (res.headersSent) return res.end();
    res.writeHead(502, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' });
    res.end(JSON.stringify({ proxy: 'server_unreachable', detail: 'API 서버에 연결할 수 없어요' }));
  };
  up.on('timeout', () => up.destroy());
  up.on('error', fail);
  req.pipe(up);
}

const prev = config.server && config.server.enhanceMiddleware;
config.server = {
  ...config.server,
  enhanceMiddleware: (middleware, server) => {
    const inner = prev ? prev(middleware, server) : middleware;
    return (req, res, next) => (req.url && API_PATH.test(req.url) ? proxy(req, res) : inner(req, res, next));
  },
};

module.exports = config;
