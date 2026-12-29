const el = id => document.getElementById(id);
let game, state, options, busy=false, lastAudio, recording, runningMap, language;
const chats = new Map();

function notice(message="") {
  el("notice").textContent = message;
  el("notice").hidden = !message;
}

async function call(path, body) {
  const response = await fetch("/api/"+path,body ? {
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)
  } : {});
  const data = await response.json();
  if(!response.ok) throw new Error(typeof data.detail==="string" ? data.detail : "Check your settings and try again.");
  return data;
}

function fill(id, pairs) {
  el(id).replaceChildren(...pairs.map(([value,label])=>new Option(label,value)));
}

function controls() {
  const inactive = busy || !!recording;
  const noPerson = !el("locals").value;
  for(const id of ["start","shuffle","area","lang","seed","finish","deliver","locals","live"]) el(id).disabled=inactive;
  for(const id of ["locate","next","repeat","text","affirm","decline","hello"]) el(id).disabled=inactive || noPerson;
  el("question").querySelector("button").disabled=inactive || noPerson;
  el("mic").disabled=busy || noPerson || !el("live").checked;
  el("listen").disabled=inactive || !lastAudio;
  el("mode").textContent=busy?"Working…":(el("live").checked?"Sarvam":"Offline");
  el("hint").textContent=el("live").checked?
    "Speak in the selected language. Tap again to stop. Audio, recent dialogue and this local’s simulated map go to Sarvam.":
    "Offline · Use the quick questions or type a name. Enable Sarvam with your .env key for live voice.";
  el("live").disabled=inactive || !options?.live;
}

function renderLog() {
  const log = el("log");
  const local = state.people.find(p=>p.id===el("locals").value);
  el("responses").hidden=!local?.pending;
  el("affirm").textContent=local?.pending==="delivery"?"Yes, a parcel":"Yes, go on";
  el("decline").textContent=local?.pending==="delivery"?"No":"No, thanks";
  const lines = chats.get(el("locals").value) || [];
  log.replaceChildren();
  if(!lines.length) log.textContent=el("locals").value ?
    "Ask about "+state.recipient+". Follow up before you move to the next landmark." :
    "No one here. Travel to a nearby landmark to find someone.";
  for(const [question,answer,source] of lines) {
    const a=document.createElement("div"), b=document.createElement("div");
    a.className="me";
    a.textContent=question;
    b.textContent=answer;
    if(source && source!=="offline") {
      const tag=document.createElement("span");
      tag.className="replySource";
      tag.textContent=({model:"Sarvam",local:"Local wording",custom:"Custom",repeat:"Repeat"})[source] || source;
      b.append(tag);
    }
    log.append(a,b);
  }
  log.scrollTop=log.scrollHeight;
}

function review() {
  el("outcome").textContent=state.won?"Delivered!":"Delivery ended";
  const name=id=>state.places.find(p=>p.id===id).name;
  el("result").textContent=`Destination · ${name(state.goal)}. Best route ${(state.best.length-1)*80} m. SPL ${state.spl}. ${state.metrics.distinct_facts} unique facts shared.`;
  el("walk").textContent="Orange · your path   /   Blue · shortest   /   Green · known";
  fill("inspect",[[-1,"Routes only"],...state.knowledge.map((p,i)=>[i,(i+1)+". "+p.persona.name+" · "+p.role+" at "+name(p.at)])]);
  el("inspect").onchange=()=>{
    const i=Number(el("inspect").value), person=state.knowledge[i];
    drawMap(state,i);
    el("facts").textContent=person ?
      `${person.persona.name}, ${person.persona.age} · ${person.persona.tone}, ${person.persona.talkativeness}. `+
      (person.memories.order ? `Confidence ${Math.round(person.memories.order.confidence*100)}% (${person.memories.order.source}). ` : "")+
      `${person.known.length} landmarks, ${person.roads.length} directed roads. `+
      (person.address?"Knows the address.":person.hint?"Refers you to "+name(person.hint)+".":"No address information."):"";
  };
  el("inspect").onchange();
  el("history").replaceChildren();
  for(const t of state.log) {
    const line=document.createElement("p");
    line.textContent=`${name(t.at)} · ${t.name} (${t.role}) — ${t.answer}`;
    el("history").append(line);
  }
}

function render() {
  const current=state.places.find(p=>p.id===state.location);
  el("here").textContent=current.name;
  el("recipient").textContent=state.recipient;
  el("distance").textContent=(state.trail.length-1)*80+" m";
  el("turns").textContent=state.metrics.turns+" turns";
  el("mapTitle").textContent=runningMap.toUpperCase()+"  /  "+options.maps[runningMap].toUpperCase();
  el("condition").textContent=`Seed ${state.seed}  ·  ${options.languages[language]}`;
  for(const id of ["chat","finish","deliver"]) el(id).hidden=state.done;
  el("review").hidden=!state.done;
  if(state.done) return review();
  const old = el("locals").value;
  fill("locals",state.people.length?state.people.map((p,i)=>[p.id,`${p.name} · ${p.role} ${i+1}`]):[["","No locals here"]]);
  if(state.people.some(p=>p.id===old)) el("locals").value=old;
  renderLog();
  drawMap(state);
}

async function run(task) {
  if(busy || recording) return;
  busy=true;
  notice();
  controls();
  try {await task();}
  catch(error){notice(error.message);}
  finally {busy=false;controls();}
}

function start() {
  run(async()=>{
    const name=el("area").value,lang=el("lang").value;
    const fresh=await call("start",{map:name,language:lang,seed:Number(el("seed").value)});
    game=fresh.game;
    state=fresh;
    runningMap=name;
    language=lang;
    lastAudio?.pause();
    lastAudio=null;
    chats.clear();
    el("text").value="";
    el("walk").innerHTML="<kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd> or tap a nearby sign to walk";
    render();
  });
}

function play(action,target="",text="",audio="") {
  if(!game || state.done) return;
  run(async()=>{
    lastAudio?.pause();
    const live=el("live").checked && action==="ask";
    const result=await call("play/"+game,{action,target,text,audio,live,request_id:crypto.randomUUID?.() || String(Date.now())});
    state=result;
    lastAudio=null;
    if(result.notice) notice(result.notice);
    if(result.answer) {
      const lines=chats.get(target) || [];
      lines.push([result.transcript,result.spoken || result.answer,result.audio ? result.source : "offline"]);
      chats.set(target,lines);
      el("text").value="";
      if(result.audio) {
        lastAudio=new Audio("data:audio/wav;base64,"+result.audio);
        lastAudio.play().catch(()=>notice("Press Replay to hear the response."));
      }
    }
    render();
  });
}

const ask = text=>play("ask",el("locals").value,text);
el("question").onsubmit=e=>{e.preventDefault();ask(el("text").value);};
el("hello").onclick=()=>ask(language==="hi-IN"?"नमस्ते":"Hello");
el("affirm").onclick=()=>ask(language==="hi-IN"?"हाँ":"Yes");
el("decline").onclick=()=>ask(language==="hi-IN"?"नहीं":"No");
el("locate").onclick=()=>ask(language==="hi-IN"?state.recipient+" कहाँ है?":"Where is "+state.recipient+"?");
el("lang").onchange=()=>notice(el("lang").value===language?"":"Click New delivery to apply the selected language.");
el("next").onclick=()=>ask(language==="hi-IN"?"उसके बाद क्या?":"What next?");
el("repeat").onclick=()=>ask(language==="hi-IN"?"दोहराएँ":"Repeat");
el("listen").onclick=()=>{if(lastAudio){lastAudio.currentTime=0;lastAudio.play();}};
el("live").onchange=controls;
el("locals").onchange=()=>{lastAudio?.pause();lastAudio=null;renderLog();controls();};
el("deliver").onclick=()=>play("deliver");
el("finish").onclick=()=>play("finish");
el("help").onclick=()=>el("guide").showModal();
el("start").onclick=start;
el("shuffle").onclick=()=>{el("seed").value=Math.floor(Math.random()*1000000);start();};
el("map").onclick=e=>{
  const sign=e.target.closest("[data-node]");
  if(sign) play("move",sign.dataset.node);
};

document.addEventListener("keydown",event=>{
  if(!state || state.done || event.repeat || el("guide").open || /INPUT|SELECT/.test(event.target.tagName)) return;
  const key=event.key.toLowerCase();
  if(key==="f") return play("deliver");
  if(key==="e") return el("text").focus();
  const direction={w:[0,-1],arrowup:[0,-1],s:[0,1],arrowdown:[0,1],
                   a:[-1,0],arrowleft:[-1,0],d:[1,0],arrowright:[1,0]}[key];
  if(!direction) return;
  event.preventDefault();
  const at=state.places.find(p=>p.id===state.location);
  const exit=state.places.find(p=>state.exits.includes(p.id) &&
    p.x-at.x===direction[0] && p.y-at.y===direction[1]);
  if(exit) play("move",exit.id);
});

// Encode a mono recording as 16-bit PCM. No ffmpeg or browser-specific upload formats.
function encodeWav(samples) {
  const buffer=new ArrayBuffer(44+samples.length*2);
  const view=new DataView(buffer);
  const put=(offset,s)=>[...s].forEach((c,i)=>view.setUint8(offset+i,c.charCodeAt(0)));
  put(0,"RIFF");view.setUint32(4,buffer.byteLength-8,true);put(8,"WAVEfmt ");
  view.setUint32(16,16,true);view.setUint16(20,1,true);view.setUint16(22,1,true);
  view.setUint32(24,16000,true);view.setUint32(28,32000,true);
  view.setUint16(32,2,true);view.setUint16(34,16,true);
  put(36,"data");view.setUint32(40,samples.length*2,true);
  samples.forEach((n,i)=>view.setInt16(44+2*i,Math.max(-1,Math.min(1,n))*32767,true));
  let binary="";
  const bytes=new Uint8Array(buffer);
  for(let i=0;i<bytes.length;i+=8192) binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
  return btoa(binary);
}

async function beginRecording(){
  if(!navigator.mediaDevices || !window.MediaRecorder) throw new Error("Microphone needs localhost or HTTPS in a modern browser.");
  lastAudio?.pause();
  const stream=await navigator.mediaDevices.getUserMedia({audio:true});
  const chunks=[];
  try {
    const recorder=new MediaRecorder(stream);
    recorder.ondataavailable=e=>chunks.push(e.data);
    recorder.onstop=async()=>{
      clearTimeout(timer);
      stream.getTracks().forEach(t=>t.stop());
      el("mic").textContent="Speak";
      el("mic").classList.remove("recording");
      try {
        const blob=new Blob(chunks,{type:recorder.mimeType});
        const context=new OfflineAudioContext(1,1,16000);
        const sound=await context.decodeAudioData(await blob.arrayBuffer());
        const wav=encodeWav(sound.getChannelData(0).slice(0,320000));
        recording=null;
        play("ask",el("locals").value,"",wav);
      } catch(error) {
        recording=null;
        controls();
        notice("Recording failed. Try a longer clip in Edge or Chrome.");
      }
    };
    recorder.start();
    recording=recorder;
    el("mic").textContent="Stop & send";
    el("mic").classList.add("recording");
    const timer=setTimeout(()=>{if(recorder.state==="recording") recorder.stop();},19000);
  } catch(error) {
    stream.getTracks().forEach(t=>t.stop());
    throw error;
  }
}
el("mic").onclick=()=>{
  if(recording) { if(recording.state==="recording") recording.stop(); }
  else run(beginRecording);
};
async function init(){
  options=await call("options");
  fill("area",Object.entries(options.maps).map(([k,v])=>[k,k+" · "+v]));
  fill("lang",Object.entries(options.languages));
  el("live").checked=options.live;
  start();
}
init().catch(error=>notice(error.message));
