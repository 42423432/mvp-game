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
    this.recenterOnOpen=true;
  }
  clearNavigation() {
    this.direction=this.directionCandidate=null;
    this.directionSince=this.nextRepeat=null;
  }
  step({hand=null,worldHand=null,observation=null,timestamp,blocked=false}={}) {
    const events=[];
    const output=(status,number=0) => ({events,status,number,pinched:this.pinched});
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
      return output('握拳休息；张掌后从当前位置继续');
    }
    if (observed.ratio>=this.release_ratio) {
      if (this.pinchCandidate!=='open') {this.pinchCandidate='open';this.pinchSince=timestamp;}
      if (timestamp-this.pinchSince>=this.debounce_ms) {
        this.armed=true;
        this.pinched=false;
        if (this.recenterOnOpen || !this.center) {
          this.center=[...observed.center];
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
      this.clearNavigation();
      this.digitCandidate=null;
      if (this.pinched || observed.ratio<this.release_ratio) this.lastDigit=number || this.lastDigit;
      return output(this.pinched ? '已确认，请松开再操作' : '张开拇指和食指后继续',number);
    }
    const dx=observed.center[0]-this.center[0], dy=observed.center[1]-this.center[1];
    const threshold=clamp(observed.scale*.30,.035,.075);
    const magnitude=Math.max(Math.abs(dx),Math.abs(dy));
    let direction=null;
    if (magnitude>threshold)
      direction=Math.abs(dx)>Math.abs(dy) ? (dx<0?'left':'right') : (dy<0?'up':'down');
    if (magnitude<threshold*.55) this.clearNavigation();
    if (this.direction) {
      this.digitCandidate=null;
      this.lastDigit=number || this.lastDigit;
      // Commit one direction per excursion; a different dominant axis cannot switch areas.
      const offset={left:-dx,right:dx,up:-dy,down:dy}[this.direction];
      if (offset>threshold) {
        if (this.nextRepeat===null) this.nextRepeat=timestamp+350;
        if (timestamp>=this.nextRepeat) {
          events.push({type:'navigate',direction:this.direction});
          this.nextRepeat=timestamp+350;
        }
      } else this.nextRepeat=null;
      return output('回中停住；保持偏移可连续切换',number);
    }
    if (direction) {
      this.digitCandidate=null;
      this.lastDigit=number || this.lastDigit;
      if (direction!==this.directionCandidate) {
        this.directionCandidate=direction;
        this.directionSince=timestamp;
      }
      if (timestamp-this.directionSince>=100) {
        this.direction=direction;
        events.push({type:'navigate',direction});
        this.nextRepeat=this.directionSince+650;
      }
      return output('回中停住；保持偏移可连续切换',number);
    }
    // An excursion that never settled must start its full debounce again after a boundary dip.
    this.directionCandidate=this.directionSince=null;
    if (this.style==='numbers' && number>=1 && number<=5) {
      if (this.digitCandidate!==number) {this.digitCandidate=number;this.digitSince=timestamp;}
      if (timestamp-this.digitSince>=350) {
        if (this.digitReleasePending) {
          // Wait for a whole stable pose, not just the shorter pinch-release debounce.
          this.lastDigit=number;
          this.digitReleasePending=false;
        } else if (number!==this.lastDigit) {
          this.lastDigit=number;
          events.push({type:'digit',number});
        }
      }
    } else this.digitCandidate=null;
    if (this.style==='numbers' && this.digitReleasePending)
      return output('松开手指，停稳即可继续选牌',number);
    return output(this.style==='numbers' ? '1–5指选牌；捏合确认；上下切换区域' : '左右换目标，上下换区域，捏合确认',number);
  }
}
