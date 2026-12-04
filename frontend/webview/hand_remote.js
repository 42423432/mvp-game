// Semantic hand input: move between targets rather than aim at screen coordinates.
import { measureHand } from './hand_pointer.js';

const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
const dist = (a,b) => Math.hypot(...a.map((v,i) => v-b[i]));
const vector = (a,b) => a.map((v,i) => v-b[i]);
const dot = (a,b) => a.reduce((sum,v,i) => sum+v*b[i],0);
function angle(a,b,c) {
  const u=vector(a,b), v=vector(c,b), length=Math.hypot(...u)*Math.hypot(...v);
  return length > 1e-7 ? Math.acos(clamp(dot(u,v)/length,-1,1))*180/Math.PI : 0;
}
function pointsOf(points) {
  if (!Array.isArray(points) || points.length !== 21) return null;
  const result=points.map(p => Array.isArray(p) ? p.slice(0,3) : [p?.x,p?.y,p?.z]);
  return result.every(p => p.length===3 && p.every(Number.isFinite)) ? result : null;
}

export function countFingers(hand, worldHand = null) {
  const image=pointsOf(hand);
  if (!image) return 0;
  // Image z has different units to x/y; use planar geometry when world points are absent.
  const points=pointsOf(worldHand) || image.map(([x,y]) => [x,y,0]);
  const width=dist(points[5],points[17]);
  if (width < 1e-5) return 0;
  let count=0;
  for (const mcp of [5,9,13,17]) {
    const reach=dist(points[mcp+3],points[0])/Math.max(1e-5,dist(points[mcp+1],points[0]));
    const bend=angle(points[mcp],points[mcp+1],points[mcp+2]);
    const tipBend=angle(points[mcp+1],points[mcp+2],points[mcp+3]);
    if (bend >= 150 && tipBend >= 145 && reach >= 1.12) count++;
    else if (!(bend <= 130 || tipBend <= 125 || reach <= 1.04)) return 0;
  }
  const side=vector(points[5],points[17]);
  const thumbOutside=dot(vector(points[4],points[5]),side)/(width*width);
  if (thumbOutside > .12 && angle(points[2],points[3],points[4]) >= 145) count++;
  return count;
}

export class HandRemote {
  constructor({style='remote',center=null,close_ratio=.25,release_ratio=.42,debounce_ms=80}={}) {
    if (!['remote','numbers'].includes(style) || !(close_ratio>0 && release_ratio>close_ratio) ||
        !Number.isFinite(release_ratio) || !Number.isFinite(debounce_ms) || debounce_ms<0)
      throw new RangeError('Invalid remote style or pinch thresholds');
    Object.assign(this,{style,close_ratio,release_ratio,debounce_ms});
    this.reset({center});
  }
  reset({center=this.center,style=this.style,preserveRelease=false}={}) {
    // Context changes cancel actions, but must not turn post-confirmation rest into a digit.
    const pendingRelease=preserveRelease && this.digitReleasePending;
    this.center=Array.isArray(center) && center.length===2 && center.every(Number.isFinite) ? [...center] : null;
    this.style=style;
    this.lastTime=null;
    this.metric=null;
    this.armed=this.pinched=false;
    this.pinchCandidate=null;
    this.pinchSince=null;
    this.clearNavigation();
    this.digitCandidate=null;
    this.digitSince=null;
    this.lastDigit=null;
    this.digitReleasePending=Boolean(pendingRelease);
    // Keep the median center from readiness instead of replacing it with one raw frame.
    this.recenterOnOpen=!this.center;
    this.needsNeutral=preserveRelease;
    this.positions=[];
    this.filteredCenter=this.center?.slice() || null;
    this.positionTime=null;
    this.referenceScale=null;
    this.navigation={phase:'waiting',direction:null,progress:0,offset:[0,0],threshold:.07};
  }
  clearNavigation() {
    this.direction=this.directionCandidate=null;
    this.directionSince=this.neutralSince=null;
    this.directionFrames=this.neutralFrames=0;
    this.needsNeutral=false;
  }
  cancelCandidate() {
    this.directionCandidate=this.directionSince=null;
    this.directionFrames=0;
  }
  navigationState(phase,progress=0,direction=this.direction || this.directionCandidate) {
    this.navigation={...this.navigation,phase,direction,progress:clamp(progress,0,1)};
  }
  filterPosition(observed,timestamp) {
    const dt=this.positionTime===null ? 50 : timestamp-this.positionTime;
    this.positionTime=timestamp;
    this.positions.push(observed.center.slice());
    if (this.positions.length>3) this.positions.shift();
    const median=[0,1].map(axis=>this.positions.map(point=>point[axis]).sort((a,b)=>a-b)[Math.floor(this.positions.length/2)]);
    const previous=this.filteredCenter || median;
    const alpha=1-Math.exp(-Math.max(1,dt)/85);
    this.filteredCenter=previous.map((value,axis)=>value+(median[axis]-value)*alpha);
    this.referenceScale ??= observed.scale;
    this.navigation.threshold=clamp(this.referenceScale*.36,.055,.10);
  }
  collectDigit(number,timestamp,events) {
    if (this.style==='numbers' && number>=1 && number<=5) {
      if (this.digitCandidate!==number) {this.digitCandidate=number;this.digitSince=timestamp;}
      if (timestamp-this.digitSince>=350) {
        if (this.digitReleasePending) {
          this.lastDigit=number;
          this.digitReleasePending=false;
        } else if (number!==this.lastDigit) {
          this.lastDigit=number;
          events.push({type:'digit',number});
        }
      }
    } else this.digitCandidate=null;
  }
  step({hand=null,worldHand=null,observation=null,timestamp,blocked=false}={}) {
    const events=[];
    const output=(status,number=0) => ({events,status,number,pinched:this.pinched,
      navigation:{...this.navigation,offset:this.navigation.offset.slice()}});
    const observed=hand && (observation || measureHand(hand,{worldHand}));
    if (!Number.isFinite(timestamp) || (this.lastTime!==null && timestamp<=this.lastTime))
      return output('等待新的手部画面');
    const interrupted=this.lastTime!==null && timestamp-this.lastTime>250;
    if (blocked || !observed || !pointsOf(hand) || interrupted ||
        (this.metric!==null && observed.ratio_source!==this.metric)) {
      this.reset({preserveRelease:true});
      this.lastTime=timestamp;
      return output(blocked ? '等待游戏就绪，请松开手指' : '请张开手掌，恢复后再捏合');
    }
    this.lastTime=timestamp;
    this.metric=observed.ratio_source;
    this.filterPosition(observed,timestamp);
    const geometry=pointsOf(worldHand) || hand.map(([x,y])=>[x,y,0]);
    const axis=vector(geometry[9],geometry[0]);
    const reach=dot(vector(geometry[8],geometry[0]),axis)/Math.max(1e-9,dot(axis,axis));
    const number=countFingers(hand,worldHand);
    const fist=observed.open_fingers===0 && reach<1.10;
    if (fist) {
      this.center=[...observed.center];
      this.armed=this.pinched=false;
      this.pinchCandidate=this.digitCandidate=null;
      this.clearNavigation();
      this.lastDigit=null;
      this.digitReleasePending=false;
      this.recenterOnOpen=true;
      this.positions=[];
      this.filteredCenter=null;
      this.referenceScale=null;
      this.navigationState('waiting');
      return output('握拳休息；张掌后从当前位置继续');
    }
    if (observed.ratio>=this.release_ratio) {
      if (this.pinchCandidate!=='open') {this.pinchCandidate='open';this.pinchSince=timestamp;}
      if (timestamp-this.pinchSince>=this.debounce_ms) {
        this.armed=true;
        this.pinched=false;
        if (this.recenterOnOpen || !this.center) {
          this.center=this.filteredCenter.slice();
          this.recenterOnOpen=false;
        }
      }
    } else if (observed.ratio<=this.close_ratio && reach>1.10) {
      if (this.pinchCandidate!=='closed') {this.pinchCandidate='closed';this.pinchSince=timestamp;}
      if (this.armed && !this.pinched && timestamp-this.pinchSince>=this.debounce_ms) {
        this.pinched=true;
        this.armed=false;
        if (this.style==='numbers') this.digitReleasePending=true;
        events.push({type:'confirm'});
      }
    } else {this.pinchCandidate=null;}
    // Freeze navigation for the entire pinch, including the candidate and release interval.
    if (this.pinched || observed.ratio<this.release_ratio || !this.armed || !this.center) {
      this.cancelCandidate();
      if (this.pinched || observed.ratio<this.release_ratio) this.needsNeutral=true;
      this.neutralSince=null;
      this.neutralFrames=0;
      this.digitCandidate=null;
      if (this.pinched || observed.ratio<this.release_ratio) this.lastDigit=number || this.lastDigit;
      this.navigationState('waiting');
      return output(this.pinched ? '已确认；松开并回中后继续' : '张开拇指和食指后继续',number);
    }
    const dx=this.filteredCenter[0]-this.center[0], dy=this.filteredCenter[1]-this.center[1];
    const rawDx=observed.center[0]-this.center[0], rawDy=observed.center[1]-this.center[1];
    const threshold=this.navigation.threshold;
    this.navigation.offset=[clamp(dx/threshold,-1.5,1.5),clamp(dy/threshold,-1.5,1.5)];
    const neutral=Math.max(Math.abs(dx),Math.abs(dy),Math.abs(rawDx),Math.abs(rawDy))<threshold*.55;
    if (this.style==='remote' && observed.open_fingers<2) {
      this.cancelCandidate();
      this.needsNeutral=true;
      this.neutralSince=null;
      this.neutralFrames=0;
      this.navigationState('waiting');
      return output('移动时自然张开手掌；捏合只负责确认',number);
    }
    // A committed movement stays locked through held offsets, diagonal motion and pinches.
    // One accidental center frame cannot re-arm it.
    if (this.needsNeutral) {
      this.cancelCandidate();
      if (neutral) {
        this.neutralSince ??= timestamp;
        this.neutralFrames++;
        this.collectDigit(number,timestamp,events);
        if (timestamp-this.neutralSince>=220 && this.neutralFrames>=4) this.clearNavigation();
      } else {
        this.neutralSince=null;
        this.neutralFrames=0;
        this.digitCandidate=null;
      }
      if (this.needsNeutral) {
        this.navigationState('return',this.neutralSince===null?0:(timestamp-this.neutralSince)/220);
        return output(neutral ? '正在回中，停稳后可再次移动' : '已锁定选择；移回中间后再移动，可直接捏合确认',number);
      }
    }
    // Require one unambiguous axis. Vertical area changes need a larger excursion and dwell.
    const directionOf=(x,y)=>Math.abs(x)>threshold && Math.abs(x)>=Math.abs(y)*1.4 ? (x<0?'left':'right') :
      Math.abs(y)>threshold*1.2 && Math.abs(y)>=Math.abs(x)*1.4 ? (y<0?'up':'down') : null;
    const filteredDirection=directionOf(dx,dy), rawDirection=directionOf(rawDx,rawDy);
    const direction=this.positions.length>=3 && filteredDirection===rawDirection ? filteredDirection : null;
    if (direction) {
      this.digitCandidate=null;
      this.lastDigit=number || this.lastDigit;
      if (direction!==this.directionCandidate) {
        this.directionCandidate=direction;
        this.directionSince=timestamp;
        this.directionFrames=0;
      }
      this.directionFrames++;
      const dwell=['up','down'].includes(direction)?340:220;
      this.navigationState('candidate',(timestamp-this.directionSince)/dwell,direction);
      if (timestamp-this.directionSince>=dwell && this.directionFrames>=3) {
        this.direction=direction;
        events.push({type:'navigate',direction});
        this.needsNeutral=true;
        this.neutralSince=null;
        this.neutralFrames=0;
        this.cancelCandidate();
        this.navigationState('return',0,direction);
      }
      return output(this.needsNeutral ? '已切换一项；回中后才能再次移动' : '方向明确后停稳一下，只切换一项',number);
    }
    this.cancelCandidate();
    this.navigationState('ready',0,null);
    if (neutral) this.collectDigit(number,timestamp,events);
    else this.digitCandidate=null;
    if (this.style==='numbers' && this.digitReleasePending)
      return output('松开手指，停稳即可继续选牌',number);
    return output(this.style==='numbers' ? '1–5指选牌；捏合确认；上下切换区域' :
      neutral ? '已回中；偏移只走一步，捏合确认' : '请沿一个方向移动；斜向和小幅晃动不切换',number);
  }
}
