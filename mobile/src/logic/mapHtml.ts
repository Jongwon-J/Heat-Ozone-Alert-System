/**
 * 카카오 지도 JS SDK를 띄우는 HTML 한 장. 폰(WebView)과 웹(iframe)이 같은 HTML을 쓴다.
 * 앱 → 지도: window.__set(MapData)   지도 → 앱: {type:'ready'|'fail'|'gu'|'pin'|'map'|'log', ...}
 */
import type { StateKey } from '../theme/colors';

export type LatLon = [number, number];
export type MapPoly = { gu: string; rings: LatLon[][]; c: LatLon; fill: string; icon: StateKey; iconColor: string; selected?: boolean };
export type MapPin = { id: number; lat: number; lon: number; label?: string; hi?: boolean; closed?: boolean; selected?: boolean; z?: number };
export type MapData = {
  viewKey: string;                       // 바뀔 때만 화면 위치를 다시 맞춘다(핀만 바뀔 때는 그대로)
  center?: LatLon;
  level?: number;
  fit?: LatLon[];
  polys?: MapPoly[];
  pins?: MapPin[];
  me?: LatLon | null;
  route?: { coords: LatLon[]; dashed?: boolean; note?: string } | null;
  interactive?: boolean;
  accent: string;
  polyOpacity: number;
};
export type MapMsg =
  | { type: 'ready' }
  | { type: 'fail'; reason: string }
  | { type: 'gu'; gu: string }
  | { type: 'pin'; id: number }
  | { type: 'map' }
  | { type: 'log'; msg: string };

/** 상태 아이콘(lucide와 같은 선): 색만으로 구분하지 않도록 구 가운데에 작은 아이콘 */
const ICON_PATHS: Record<StateKey, string> = {
  safe: '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
  heat: '<path d="M14 4v10.54a4 4 0 1 1-4 0V4a2 2 0 0 1 4 0Z"/>',
  blind: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
  compound: '<path d="M12 16h.01"/><path d="M12 8v4"/><path d="M15.31 2a2 2 0 0 1 1.42.59l4.68 4.68A2 2 0 0 1 22 8.69v6.62a2 2 0 0 1-.59 1.42l-4.68 4.68a2 2 0 0 1-1.42.59H8.69a2 2 0 0 1-1.42-.59l-4.68-4.68A2 2 0 0 1 2 15.31V8.69a2 2 0 0 1 .59-1.42l4.68-4.68A2 2 0 0 1 8.69 2z"/>',
  unknown: '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>',
};

export function mapHtml(key: string): string {
  return `<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<style>
html,body,#m{margin:0;padding:0;width:100%;height:100%;background:#EDF1F6;font-family:Pretendard,-apple-system,'Apple SD Gothic Neo',sans-serif}
.me{width:16px;height:16px;border-radius:50%;background:#1F5FD6;border:3px solid #fff;box-shadow:0 0 0 6px rgba(31,95,214,.18)}
.pin{width:14px;height:14px;border-radius:50%;background:#fff;border:2.5px solid #1F5FD6;box-shadow:0 1px 3px rgba(20,26,36,.25);cursor:pointer}
.pin.closed{border-color:#8A94A3;background:#EDF1F6}
.pin.sel{width:20px;height:20px;background:#1F5FD6}
.tag{position:relative;padding:4px 9px;border-radius:999px;background:#1F5FD6;color:#fff;font-size:12px;border:1.5px solid #fff;font-weight:700;white-space:nowrap;box-shadow:0 2px 6px rgba(20,26,36,.25);cursor:pointer;margin-bottom:8px}
.tag:after{content:'';position:absolute;left:50%;bottom:-5px;margin-left:-5px;border:5px solid transparent;border-bottom:0;border-top-color:#1F5FD6}
.tag.sel{background:#141A24}.tag.sel:after{border-top-color:#141A24}
.tag.min{font-size:0;padding:0;width:12px;height:12px}
.ic{width:24px;height:24px;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center;box-shadow:0 1px 3px rgba(20,26,36,.25);pointer-events:none}
.note{padding:4px 8px;border-radius:8px;background:#fff;color:#556170;font-size:12px;border:1px solid #C3CCD7;white-space:nowrap}
</style></head><body><div id="m"></div><script>
var RN=window.ReactNativeWebView;
function send(o){var s=JSON.stringify(o);if(RN)RN.postMessage(s);else if(parent!==window)parent.postMessage(s,'*');}
window.onerror=function(m){send({type:'log',msg:String(m)});};
var _e=console.error;console.error=function(){send({type:'log',msg:Array.prototype.slice.call(arguments).join(' ')});_e.apply(console,arguments);};
var ICONS=${JSON.stringify(ICON_PATHS)};
var map=null,K=null,objs=[],lastView=null,pending=null,ok=false;
function LL(p){return new K.LatLng(p[0],p[1]);}
function clear(){objs.forEach(function(o){o.setMap(null);});objs=[];}
function overlay(pos,html,click,z,yAnchor){var el=document.createElement('div');el.innerHTML=html;var node=el.firstChild;
 if(click){node.addEventListener('click',function(e){e.stopPropagation();click();});}
 var o=new K.CustomOverlay({position:LL(pos),content:node,yAnchor:yAnchor==null?0.5:yAnchor,zIndex:z||1,clickable:!!click});o.setMap(map);objs.push(o);}
function draw(d){
 if(!map){pending=d;return;}
 clear();
 map.setDraggable(d.interactive!==false);map.setZoomable(d.interactive!==false);
 (d.polys||[]).forEach(function(p){p.rings.forEach(function(r){
   var g=new K.Polygon({map:map,path:r.map(LL),strokeWeight:p.selected?3:1.5,strokeColor:p.selected?'#141A24':'#ffffff',strokeOpacity:1,fillColor:p.fill,fillOpacity:d.polyOpacity});
   objs.push(g);K.event.addListener(g,'click',function(){send({type:'gu',gu:p.gu});});});
   overlay(p.c,'<div class="ic"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="'+p.iconColor+'" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'+ICONS[p.icon]+'</svg></div>',null,2);});
 if(d.route&&d.route.coords.length>1){var line=new K.Polyline({map:map,path:d.route.coords.map(LL),strokeWeight:6,strokeColor:d.accent,strokeOpacity:.9,strokeStyle:d.route.dashed?'shortdash':'solid'});objs.push(line);
   if(d.route.note){var c=d.route.coords,mid=[(c[0][0]+c[c.length-1][0])/2,(c[0][1]+c[c.length-1][1])/2];overlay(mid,'<div class="note">'+d.route.note+'</div>',null,5);}}
 (d.pins||[]).forEach(function(p){var cls=(p.closed?' closed':'')+(p.selected?' sel':'');
   if(p.hi&&p.label)overlay([p.lat,p.lon],'<div class="tag'+(p.selected?' sel':'')+'" data-z="'+(p.selected?99:(p.z||8))+'">'+p.label+'</div>',function(){send({type:'pin',id:p.id});},p.selected?30:(p.z||8),1);
   else overlay([p.lat,p.lon],'<div class="pin'+cls+'"></div>',function(){send({type:'pin',id:p.id});},p.selected?9:4);});
 if(d.me)overlay(d.me,'<div class="me"></div>',null,10);
 if(d.viewKey!==lastView){lastView=d.viewKey;
   if(d.fit&&d.fit.length>1){var b=new K.LatLngBounds();d.fit.forEach(function(p){b.extend(LL(p));});map.setBounds(b,36,24,12,24);}
   else if(d.center){map.setLevel(d.level||5);map.setCenter(LL(d.center));}}
 setTimeout(declutter,60);
}
/* 이름표가 겹치면 순위가 낮은 쪽을 작은 점으로 줄인다(가까운 곳이 몰려 있을 때) */
function declutter(){var t=Array.prototype.slice.call(document.querySelectorAll('.tag'));
 t.forEach(function(e){e.classList.remove('min');});
 t.sort(function(a,b){return (+b.getAttribute('data-z'))-(+a.getAttribute('data-z'));});
 var kept=[];t.forEach(function(e){var r=e.getBoundingClientRect(),hit=kept.some(function(k){return !(r.right<k.left-4||r.left>k.right+4||r.bottom<k.top-2||r.top>k.bottom+2);});
   if(hit)e.classList.add('min');else kept.push(r);});}
window.__set=function(d){try{draw(d);}catch(e){send({type:'log',msg:'draw '+e});}};
window.addEventListener('message',function(e){try{var d=typeof e.data==='string'?JSON.parse(e.data):e.data;if(d&&d.__map)window.__set(d.__map);}catch(_){}});
document.addEventListener('message',function(e){try{var d=JSON.parse(e.data);if(d&&d.__map)window.__set(d.__map);}catch(_){}});
var s=document.createElement('script');s.src='https://dapi.kakao.com/v2/maps/sdk.js?autoload=false&appkey=${encodeURIComponent(key)}';
s.onerror=function(){send({type:'fail',reason:'sdk'});};
s.onload=function(){if(!window.kakao||!kakao.maps){send({type:'fail',reason:'sdk'});return;}kakao.maps.load(function(){K=kakao.maps;
 map=new K.Map(document.getElementById('m'),{center:new K.LatLng(37.5665,126.978),level:8});
 K.event.addListener(map,'click',function(){send({type:'map'});});
 K.event.addListener(map,'idle',declutter);
 ok=true;send({type:'ready'});if(pending){var p=pending;pending=null;draw(p);}});};
document.head.appendChild(s);
setTimeout(function(){if(!ok)send({type:'fail',reason:'timeout'});},10000);
</script></body></html>`;
}
