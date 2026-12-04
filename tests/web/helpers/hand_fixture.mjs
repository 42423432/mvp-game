// Deterministic landmarks for input tests, with complete finger joints.
export function handPose(number=5,{pinch=false,dx=0,dy=0}={}) {
  const hand=Array.from({length:21},()=>[.5,.6,0]);
  hand[0]=[.5,.78,0];
  hand[1]=[.42,.72,0];hand[2]=[.38,.67,0];
  hand[3]=number===5?[.31,.60,0]:[.43,.61,0];
  hand[4]=number===5?[.24,.53,0]:[.47,.60,0];
  for (const [i,x] of [[5,.43],[9,.49],[13,.55],[17,.61]]) {
    const extended=number===5 || (i-5)/4<number;
    hand[i]=[x,.56,0];hand[i+1]=[x,extended?.45:.50,0];
    hand[i+2]=[x,extended?.36:.58,0];hand[i+3]=[x,extended?.28:.64,0];
  }
  if (pinch) {hand[8]=[.40,.36,0];hand[4]=[.405,.365,0];}
  return hand.map(([x,y,z])=>[x+dx,y+dy,z]);
}
