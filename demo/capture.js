const $=id=>document.getElementById(id);
const evidence=JSON.parse($("evidence").textContent), failure=evidence.find(x=>x.mode==="kill");
const pairs=evidence.filter(x=>x.mode==="shared").map(x=>[x,evidence.find(y=>y.mode==="isolated"&&y.run===x.run)]);
let run=1, scene="compare", token=0, live=false, queue=Promise.resolve();
const ms=t=>(t/1000).toFixed(1);
function svg(parent,name,attrs){
  const e=document.createElementNS("http://www.w3.org/2000/svg",name);
  for(const [key,value] of Object.entries(attrs))e.setAttribute(key,value);
  parent.append(e);return e;
}
function page(s){
  scene=s;$("stage").hidden=s==="stats";$("table").hidden=s!=="stats";
  for(const id of ["compare","failure","stats"])$(id).setAttribute("aria-pressed",String(id===s));
  $("run").textContent="Run "+run+" of "+pairs.length;
  $("prev").disabled=live||run===1;$("next").disabled=live||run===pairs.length;
  for(const id of ["play","compare","failure","stats"])$(id).disabled=live;
}
function consoleText(s){$("serial").textContent=s}
function result(g){return "PB_RESULT "+[g.mode,g.run,g.count,g.late,g.gap].join(" ")}
function panel(g){
  const e=document.createElement("article");e.className="card";
  const title={shared:"Shared loop",isolated:"Isolated loop",kill:"Isolated loop · Display killed"}[g.mode];
  e.innerHTML='<h2>'+title+'</h2><div class="figures"><div><div class="big count">0<span> / 50</span></div><label>Late updates</label></div><div><div class="big gap">0<span> ms</span></div><label>Longest gap</label></div></div><div><div class="plot"><svg viewBox="0 0 1000 150" preserveAspectRatio="none" aria-label="Update timeline"></svg><div class="axis"><span>0 ms</span><span>250</span><span>500</span><span>750</span><span>1000 ms</span></div></div><div class="state"></div></div>';
  $("cards").append(e);
  const plot=e.querySelector("svg"), state=e.querySelector(".state"), late=e.querySelector(".count"), gap=e.querySelector(".gap");
  const [start,end]=g.display||[201000,501000], x=t=>20+t*.00096;
  const band=svg(plot,"rect",{x:x(start),y:28,width:0,height:112,fill:"#ffbf00",opacity:".18"});
  const bandLabel=svg(plot,"text",{x:x(start)+8,y:40,fill:"#ffe097","font-size":15,"font-weight":700});
  bandLabel.textContent=g.display?"DISPLAY DOWN":"DISPLAY LOAD";
  const markers=g.display?[["SIGKILL",start,"#ff8b8b"],["RESPAWNED",end,"#85bdff"]].map(([name,tint,color])=>{
    const group=svg(plot,"g",{visibility:"hidden"});
    svg(group,"line",{x1:x(tint),x2:x(tint),y1:23,y2:140,stroke:color,"stroke-width":2,"stroke-dasharray":"4 4"});
    const label=svg(group,"text",{x:x(tint)+7,y:19,fill:color,"font-size":16,"font-weight":750});
    label.textContent=name;return [tint,group];
  }):[];
  for(let t=0;t<=1000000;t+=250000)svg(plot,"path",{d:"M"+x(t)+" 10v130",stroke:"#304467","stroke-width":2});
  let i=0,n=0,max=0;
  return t=>{
    band.setAttribute("width",Math.max(0,x(Math.min(t,end))-x(start)));
    bandLabel.setAttribute("visibility",t>=start?"visible":"hidden");
    for(const [at,marker] of markers)marker.setAttribute("visibility",t>=at?"visible":"hidden");
    while(i<g.ticks.length&&g.ticks[i][1]<=t){
      const [due,at,ok]=g.ticks[i];
      if(i)max=Math.max(max,at-g.ticks[i-1][1]);
      if(!ok)n++;
      svg(plot,"line",{x1:x(due),x2:x(due),y1:108,y2:126,stroke:"#627c9d","stroke-width":2});
      if(!ok)svg(plot,"path",{d:"M"+x(due)+" 105L"+x(at)+" 65",fill:"none",stroke:"#ff8b8b",opacity:".5","stroke-width":2});
      svg(plot,"rect",{x:x(at)-3,y:ok?53:19+(i%4)*12,width:6,height:38,rx:3,fill:ok?"#85bdff":"#ff8b8b"});
      i++;
    }
    late.firstChild.nodeValue=String(n);late.className="big count "+(n?"late":"on");gap.firstChild.nodeValue=ms(i===g.count?g.gap:max);
    state.textContent=g.display?(t<start?"Display online":t<end?"Display down · restarting":"Display respawned in "+ms(end-start)+" ms"):(t<start?"Before overload":t<end?"Display CPU load active":"Display load cleared");
    state.className="state "+(t>=start&&t<end?"amber":"");
  };
}
function animate(gs,s,play){
  const id=++token;page(s);$("cards").replaceChildren();$("cards").classList.toggle("single",gs.length===1);
  const drawPanels=gs.map(panel);
  return new Promise(resolve=>{
    let start;
    const query=new URLSearchParams(location.search);
    const frame=query.has("frame")?Math.max(0,Math.min(1100000,Number(query.get("frame"))||0)):null;
    const draw=now=>{
      if(id!==token)return resolve();
      if(start===undefined)start=now;
      const t=frame!==null?frame:play?(now-start)*1000:1100000;
      drawPanels.forEach(drawPanel=>drawPanel(t));
      if(!live){
        const lines=["QNX 8.0.0 x86pc"], display=gs[0].display;
        const ticks=gs.flatMap(g=>g.ticks.map(([due,at,ok],i)=>[at,"PB_TICK "+[g.mode,g.run,i,due,at,ok].join(" ")]))
          .filter(([at])=>at<=t).sort((a,b)=>a[0]-b[0]).slice(-12).map(([,row])=>row);
        if(display&&t>=display[1])lines.push("PB_DISPLAY "+[gs[0].run,...display].join(" "));
        if(t>=1000000)lines.push(...gs.map(result));
        lines.push("",...ticks);
        consoleText(lines.join("\n"));
      }
      if(frame===null&&t<1100000)requestAnimationFrame(draw);else resolve();
    };
    requestAnimationFrame(draw);
  });
}
function stats(){
  ++token;page("stats");
  const describe=(values,d)=>{
    const v=values.slice().sort((a,b)=>a-b), a=v[0],b=v[v.length-1], mid=(v[Math.floor(v.length/2)]+v[Math.floor((v.length-1)/2)])/2;
    return [mid,b,a].map(x=>x.toFixed(d)).join(" / ").replace(/$/, "–"+b.toFixed(d));
  };
  $("table").innerHTML='<h2>Recorded measurements · '+pairs.length+' matched pairs</h2><table><caption>Median / maximum / min–max across runs</caption><tr><th>Layout</th><th>Late updates / 50</th><th>Worst lateness (ms)</th><th>Longest gap (ms)</th></tr>'+[0,1].map(j=>{
    const gs=pairs.map(p=>p[j]);return '<tr><th>'+gs[0].mode+'</th><td>'+describe(gs.map(g=>g.late),0)+'</td><td>'+describe(gs.map(g=>Math.max(...g.ticks.map(([d,t])=>(t-d)/1000))),2)+'</td><td>'+describe(gs.map(g=>g.gap/1000),2)+'</td></tr>';
  }).join("")+'</table><table><caption>Per pair: late count and longest gap</caption><tr><th>Run</th><th>Shared</th><th>Isolated</th></tr>'+pairs.map(([a,b])=>'<tr><th>'+a.run+'</th>'+[a,b].map(g=>'<td>'+g.late+'/50 · '+ms(g.gap)+' ms</td>').join("")+'</tr>').join("")+'</table>';
}
function show(play=false){return scene==="stats"?stats():scene==="failure"?animate([failure],"failure",play):animate(pairs[run-1],"compare",play)}
$("prev").onclick=()=>{if(run>1){run--;show()}};
$("next").onclick=()=>{if(run<pairs.length){run++;show()}};
$("compare").onclick=()=>animate(pairs[run-1],"compare",true);
$("failure").onclick=()=>animate([failure],"failure",true);
$("stats").onclick=stats;
$("play").onclick=async()=>{const id=token+1;await animate(pairs[run-1],"compare",true);if(id===token)await animate([failure],"failure",true)};
if(location.protocol==="http:"&&new URLSearchParams(location.search).has("live")){
  live=true;$("badge").textContent="QNX · starting guest";$("serialTitle").textContent="QNX serial · live";page("compare");
  consoleText("Waiting for QNX guest…");
  const buffer=new Map(),history=[];let display=null;
  const feed=new EventSource("/events");
  feed.onmessage=({data})=>{
    const line=JSON.parse(data),[type,m,a,b,c,d,e]=line.split(" ");
    if(type==="PB_TICK"){
      if(+a===1){const v=buffer.get(m)||[];v.push([+c,+d,+e]);buffer.set(m,v)}
      if(+b%8===0){history.push(line);consoleText(history.slice(-14).join("\n"))}
      return;
    }
    if(type==="PB_CAPTURE_FAILED"){$("badge").textContent="Capture failed";feed.close()}
    if(type==="PB_DISPLAY")display=[+a,+b];
    history.push(line);consoleText(history.slice(-10).join("\n"));
    if(type==="PB_RESULT"&&+a===1){
      const g={mode:m,run:+a,count:+b,late:+c,gap:+d,ticks:buffer.get(m),display:m==="kill"?display:null};
      if(g.ticks?.length===g.count&&(m!=="kill"||display))queue=queue.then(()=>animate([g],m==="kill"?"failure":"compare",true));
    }
    if(type==="PB_BOOT_END"){
      feed.close();queue.then(()=>{live=false;$("badge").textContent="QNX · capture complete";$("serialTitle").textContent="QNX serial · last capture";page(scene)});
    }
  };
}else {
  const preset=new URLSearchParams(location.search).get("scene");
  if(preset==="failure"||preset==="stats")scene=preset;
  if(preset==="shared"||preset==="isolated")animate([pairs[run-1][preset==="shared"?0:1]],"compare",false);
  else show();
}
