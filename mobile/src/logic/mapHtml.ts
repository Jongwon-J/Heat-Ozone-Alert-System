/**
 * 카카오 지도 JS SDK를 띄우는 HTML 한 장. 폰(WebView)과 웹(iframe)이 같은 HTML을 쓴다.
 * 앱 → 지도: window.__set(MapData)   지도 → 앱: {type:'ready'|'fail'|'gu'|'pin'|'map'|'log', ...}
 */
import { neutral as C, withAlpha, type StateKey } from '../theme/colors';
import { iconSize, touch } from '../theme/spacing';

/** 그림자 색: 글자색을 옅게(토큰 색에서 만든다) */
const SH = (a: number) => withAlpha(C.text, a);
/** 보이는 크기는 그대로 두고 누르는 영역만 touch(48)×touch 로 넓히는 투명 층(장갑·이동 중에도 누르기 쉽게) */
const HIT = `content:'';position:absolute;left:50%;top:50%;width:max(100%,${touch}px);height:max(100%,${touch}px);transform:translate(-50%,-50%)`;
/** 쉼터 묶음 원: 보이는 원 34px + 투명 테두리로 누르는 영역 48px */
const CL_IN = 34;
const CL_RING = (touch - CL_IN) / 2;

export type LatLon = [number, number];
/** fill이 null이면 채우지 않고 선만(안전·정보 없음). icon이 null이면 아이콘 없음(위험한 구만 아이콘). */
export type MapPoly = {
  gu: string; rings: LatLon[][]; c: LatLon; fill: string | null; stroke: string; strokeWeight: number; dashed?: boolean;
  icon: StateKey | null; iconColor: string; selected?: boolean;
  iconBig?: boolean;     // 내 구·고른 구: 흰 원 안 아이콘. 아니면 원 없이 작은 기호(위험한 구마다 하나)
};
export type MapPin = { id: number; lat: number; lon: number; label?: string; hi?: boolean; closed?: boolean; selected?: boolean; z?: number };
export type MapData = {
  viewKey: string;                       // 바뀔 때만 화면 위치를 다시 맞춘다(핀만 바뀔 때는 그대로)
  center?: LatLon;
  level?: number;
  fit?: LatLon[];
  polys?: MapPoly[];
  pins?: MapPin[];
  me?: LatLon | null;
  // lead: 실제 내 위치 점 → 경로 시작점(내 100m 칸 가운데) 짧은 점선. 서버에는 칸 번호만 보내므로 경로는 칸 가운데에서 시작한다
  route?: { coords: LatLon[]; dashed?: boolean; note?: string; lead?: LatLon[] } | null;
  cluster?: boolean;                     // 쉼터 핀을 묶음(확대하면 펼쳐짐)
  interactive?: boolean;
  pad?: [number, number, number, number];   // 위·오른쪽·아래·왼쪽 여백(px): 아래 시트가 가리는 만큼
  fill?: boolean;                        // fit 범위가 지도를 채우게(지도 확대가 2배 단위라 한 단계씩 더 확대해 70% 이상 차게)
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

/** 상태 아이콘(lucide와 같은 선, 24칸 기준 path): 색만으로 구분하지 않도록 구 가운데에 작은 아이콘. SVG 대체 지도도 같이 쓴다. */
const RING = 'M2 12a10 10 0 1 0 20 0a10 10 0 1 0 -20 0';
export const ICON_D: Record<StateKey, string[]> = {
  safe: [RING, 'm9 12 2 2 4-4'],
  heat: ['M14 4v10.54a4 4 0 1 1-4 0V4a2 2 0 0 1 4 0Z'],
  blind: ['m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3', 'M12 9v4', 'M12 17h.01'],
  compound: ['M12 16h.01', 'M12 8v4', 'M15.31 2a2 2 0 0 1 1.42.59l4.68 4.68A2 2 0 0 1 22 8.69v6.62a2 2 0 0 1-.59 1.42l-4.68 4.68a2 2 0 0 1-1.42.59H8.69a2 2 0 0 1-1.42-.59l-4.68-4.68A2 2 0 0 1 2 15.31V8.69a2 2 0 0 1 .59-1.42l4.68-4.68A2 2 0 0 1 8.69 2z'],
  unknown: [RING, 'M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3', 'M12 17h.01'],
};
const ICON_PATHS = Object.fromEntries(Object.entries(ICON_D).map(([k, ds]) => [k, ds.map((d) => `<path d="${d}"/>`).join('')]));

export function mapHtml(key: string): string {
  return `<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<style>
html,body,#m{margin:0;padding:0;width:100%;height:100%;background:${C.surface};font-family:Pretendard,-apple-system,'Apple SD Gothic Neo',sans-serif}
.me{width:16px;height:16px;border-radius:50%;background:${C.accent};border:3px solid ${C.card};box-shadow:0 0 0 6px ${withAlpha(C.accent, 0.18)}}
.pin{position:relative;width:14px;height:14px;border-radius:50%;background:${C.card};border:2.5px solid ${C.accent};box-shadow:0 1px 3px ${SH(0.25)};cursor:pointer}
.pin:before,.tag:before,.ic:before{${HIT}}
.pin.closed{border-color:${C.disabled};background:${C.surface}}
.pin.sel{width:20px;height:20px;background:${C.accent}}
.tag{position:relative;padding:4px 9px;border-radius:999px;background:${C.accent};color:${C.onAccent};font-size:12px;border:1.5px solid ${C.card};font-weight:700;white-space:nowrap;box-shadow:0 2px 6px ${SH(0.25)};cursor:pointer;margin-bottom:8px}
.tag:after{content:'';position:absolute;left:50%;bottom:-5px;margin-left:-5px;border:5px solid transparent;border-bottom:0;border-top-color:${C.accent}}
.tag.sel{background:${C.text}}.tag.sel:after{border-top-color:${C.text}}
.tag.min{font-size:0;padding:0;width:12px;height:12px}
.ic{position:relative;width:30px;height:30px;border-radius:50%;background:${C.card};display:flex;align-items:center;justify-content:center;box-shadow:0 1px 4px ${SH(0.3)};cursor:pointer;box-sizing:border-box;border:2.5px solid currentColor}
.ic.sm{width:24px;height:24px;background:transparent;border:0;box-shadow:none;filter:drop-shadow(0 0 1.5px ${C.card}) drop-shadow(0 0 1px ${C.card})}
.note{padding:4px 8px;border-radius:8px;background:${C.card};color:${C.textSub};font-size:12px;border:1px solid ${C.lineStrong};white-space:nowrap}
</style></head><body><div id="m"></div><script>
var RN=window.ReactNativeWebView;
function send(o){var s=JSON.stringify(o);if(RN)RN.postMessage(s);else if(parent!==window)parent.postMessage(s,'*');}
window.onerror=function(m){send({type:'log',msg:String(m)});};
var _e=console.error;console.error=function(){send({type:'log',msg:Array.prototype.slice.call(arguments).join(' ')});_e.apply(console,arguments);};
var ICONS=${JSON.stringify(ICON_PATHS)};
var map=null,K=null,objs=[],lastView=null,lastFit=null,pending=null,ok=false,clusterer=null;
/* 화면 크기가 정해진 뒤 맞춘다(처음엔 iframe·WebView 크기가 0일 수 있음) */
function fitView(d){if(!map||!d)return;map.relayout();
 var P=d.pad||[36,24,12,24];
 if(d.fit&&d.fit.length>1){var b=new K.LatLngBounds();d.fit.forEach(function(p){b.extend(LL(p));});map.setBounds(b,P[0],P[1],P[2],P[3]);
   /* setBounds가 한 단계 덜 확대할 때가 있어, 모든 점이 화면 안에 남는 데까지 한 단계씩 더 확대해 본다 */
   var sw=b.getSouthWest(),ne=b.getNorthEast(),W=innerWidth,H=innerHeight;
   function fits(){var pr=map.getProjection(),a=pr.containerPointFromCoords(sw),c=pr.containerPointFromCoords(ne);
     return a.x>=P[3]-1&&c.x<=W-P[1]+1&&c.y>=P[0]-1&&a.y<=H-P[2]+1;}
   function place(){/* 여백을 뺀 영역의 가운데에 오게 */var pr=map.getProjection(),a=pr.containerPointFromCoords(sw),c=pr.containerPointFromCoords(ne);
     var mx=(a.x+c.x)/2,my=(a.y+c.y)/2,tx=(P[3]+W-P[1])/2,ty=(P[0]+H-P[2])/2;
     map.setCenter(pr.coordsFromContainerPoint(new K.Point(W/2+(mx-tx),H/2+(my-ty))));}
   place();
   for(var i=0;i<3;i++){var lv=map.getLevel();if(lv<=1)break;map.setLevel(lv-1);place();if(!fits()){map.setLevel(lv);place();break;}}
   /* fill: 범위가 지도 가로·세로 어느 쪽으로도 70%를 못 채우면 한 단계 더(가장자리는 조금 잘려도 내 구가 화면을 채움) */
   if(d.fill)for(var k=0;k<2;k++){var pr2=map.getProjection(),a2=pr2.containerPointFromCoords(sw),c2=pr2.containerPointFromCoords(ne);
     if((c2.x-a2.x)>=(W-P[1]-P[3])*0.7||(a2.y-c2.y)>=(H-P[0]-P[2])*0.7||map.getLevel()<=1)break;map.setLevel(map.getLevel()-1);place();}}
 else if(d.center){map.setLevel(d.level||5);map.setCenter(LL(d.center));}}
window.addEventListener('resize',function(){fitView(lastFit);setTimeout(declutter,60);});
function LL(p){return new K.LatLng(p[0],p[1]);}
function clear(){objs.forEach(function(o){o.setMap(null);});objs=[];if(clusterer)clusterer.clear();}
function overlay(pos,html,click,z,yAnchor,later){var el=document.createElement('div');el.innerHTML=html;var node=el.firstChild;
 if(click){node.addEventListener('click',function(e){e.stopPropagation();click();});}
 var o=new K.CustomOverlay({position:LL(pos),content:node,yAnchor:yAnchor==null?0.5:yAnchor,zIndex:z||1,clickable:!!click});
 if(later)return o;o.setMap(map);objs.push(o);return o;}
/* 쉼터 핀 묶음: 구를 확대했을 때 핀 수십 개가 겹치지 않게. 더 확대하면(레벨 4 이하) 펼쳐진다. 묶음을 누르면 그만큼 확대 */
function getClusterer(){if(!clusterer&&K.MarkerClusterer)clusterer=new K.MarkerClusterer({map:map,averageCenter:true,minLevel:5,gridSize:40,minClusterSize:3,
 calculator:[10,30],styles:[{},{},{}].map(function(){return {minWidth:'${touch}px',height:'${touch}px',padding:'0 6px',boxSizing:'border-box',borderRadius:'${touch / 2}px',background:'${C.accent}',backgroundClip:'padding-box',color:'${C.onAccent}',border:'${CL_RING}px solid transparent',boxShadow:'inset 0 0 0 2.5px ${C.card}',filter:'drop-shadow(0 1px 2px ${SH(0.35)})',fontSize:'13px',fontWeight:'700',lineHeight:'${CL_IN}px',textAlign:'center'};})});
 return clusterer;}
function draw(d){
 if(!map){pending=d;return;}
 clear();
 map.setDraggable(d.interactive!==false);map.setZoomable(d.interactive!==false);
 (d.polys||[]).forEach(function(p){p.rings.forEach(function(r){
   /* 채우지 않는 구(안전·정보 없음)도 누를 수 있게 거의 투명한 채움을 둔다 */
   var g=new K.Polygon({map:map,path:r.map(LL),strokeWeight:p.selected?3:p.strokeWeight,strokeColor:p.selected?'${C.text}':p.stroke,strokeOpacity:p.fill?0.9:0.8,
     strokeStyle:p.dashed&&!p.selected?'shortdash':'solid',fillColor:p.fill||'${C.card}',fillOpacity:p.fill?d.polyOpacity:0.01});
   objs.push(g);K.event.addListener(g,'click',function(){send({type:'gu',gu:p.gu});});});
   if(p.icon)overlay(p.c,'<div class="ic'+(p.iconBig?'':' sm')+'" style="color:'+p.iconColor+'"><svg width="${iconSize.sm}" height="${iconSize.sm}" viewBox="0 0 24 24" fill="none" stroke="'+p.iconColor+'" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'+ICONS[p.icon]+'</svg></div>',function(){send({type:'gu',gu:p.gu});},2);});
 if(d.route&&d.route.coords.length>1){var line=new K.Polyline({map:map,path:d.route.coords.map(LL),strokeWeight:6,strokeColor:d.accent,strokeOpacity:.9,strokeStyle:d.route.dashed?'shortdash':'solid'});objs.push(line);
   if(d.route.lead&&d.route.lead.length>1){var ld=new K.Polyline({map:map,path:d.route.lead.map(LL),strokeWeight:4,strokeColor:d.accent,strokeOpacity:.75,strokeStyle:'shortdot'});objs.push(ld);}
   if(d.route.note){var c=d.route.coords,mid=[(c[0][0]+c[c.length-1][0])/2,(c[0][1]+c[c.length-1][1])/2];overlay(mid,'<div class="note">'+d.route.note+'</div>',null,5);}}
 var clustered=[];
 (d.pins||[]).forEach(function(p){var cls=(p.closed?' closed':'')+(p.selected?' sel':'');
   if(p.hi&&p.label)overlay([p.lat,p.lon],'<div class="tag'+(p.selected?' sel':'')+'" data-z="'+(p.selected?99:(p.z||8))+'">'+p.label+'</div>',function(){send({type:'pin',id:p.id});},p.selected?30:(p.z||8),1);
   else if(d.cluster&&!p.selected&&getClusterer())clustered.push(overlay([p.lat,p.lon],'<div class="pin'+cls+'"></div>',function(){send({type:'pin',id:p.id});},4,null,true));
   else overlay([p.lat,p.lon],'<div class="pin'+cls+'"></div>',function(){send({type:'pin',id:p.id});},p.selected?9:4);});
 if(clustered.length)getClusterer().addMarkers(clustered);
 if(d.me)overlay(d.me,'<div class="me"></div>',null,10);
 if(d.viewKey!==lastView){lastView=d.viewKey;lastFit=d;fitView(d);}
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
var s=document.createElement('script');s.src='https://dapi.kakao.com/v2/maps/sdk.js?autoload=false&libraries=clusterer&appkey=${encodeURIComponent(key)}';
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
