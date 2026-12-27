import * as THREE from "three";
import { Puppet } from "./puppet.js";
const $ = selector => document.querySelector(selector);

async function start() {
  const {game, spec, glb} = JSON.parse($("#data").textContent);
  const puppet = await Puppet.load(Uint8Array.from(atob(glb), c => c.charCodeAt(0)).buffer, spec);
  const scene = new THREE.Scene(), [w,h] = spec.canvas, unit = 1 / spec.px_per_m;
  const camera = new THREE.OrthographicCamera(-w*unit/2,w*unit/2,h*unit/2,-h*unit/2,0.01,100);
  camera.position.z = 10;
  const renderer = new THREE.WebGLRenderer({canvas: $("canvas"), alpha:true});
  renderer.setPixelRatio(Math.min(2, devicePixelRatio));
  scene.add(puppet.group);
  const helper = new THREE.SkeletonHelper(puppet.group);
  helper.material.depthTest = false;
  helper.renderOrder = 1000;
  helper.visible = false;
  scene.add(helper);
  function resize() {
    const width = Math.min($("main").clientWidth, innerHeight*.65*w/h, $("#stage").clientWidth);
    $("#stage").style.height = width*h/w+"px";
    $("canvas").style.cssText = "position:relative;width:"+width+"px;height:"+width*h/w+"px";
    renderer.setSize(width,width*h/w,false);
  }
  window.addEventListener("resize",resize);
  resize();
  document.title = $("h1").textContent = game.title;
  const picker = $("#state"), timeline = $("#time"), pause = $("#pause");
  for (const [id,s] of Object.entries(game.states)) picker.add(new Option(s.label || id,id));
  let current, state, time, paused = false, action;
  const setPause = p => {paused = p; pause.textContent = p ? "Reproducir" : "Pausar";};
  function emit(a,b) {
    for (const event of state.events || []) if (event.at > a && event.at <= b) {
      $("small").textContent = event.id.replaceAll("_"," ");
      window.dispatchEvent(new CustomEvent("scene-event",{detail:{...event,state:current}}));
    }
  }
  function play(id, fade = game.states[id]?.fade ?? .22) {
    if (!Object.hasOwn(game.states,id)) throw Error("Unknown state "+id);
    state = game.states[id]; current = id; time = 0;
    picker.value = id;
    timeline.max = state.seconds;
    puppet.play(id,fade);
    action = puppet.actions[id];
    // Drive every action from one explicit clock, including one-shots, so scrubbing emits no cues.
    action.paused = true;
    action.time = 0;
    if (state.expression) puppet.expression(state.expression);
    $("p").textContent = state.text || "";
    $("nav").replaceChildren();
    for (const c of state.choices || []) {
      const button = document.createElement("button");
      button.textContent = c.text; button.onclick = () => play(c.to);
      $("nav").append(button);
    }
    setPause(false);
    emit(-1,0);
  }
  function draw(dt) {
    action.time = time;
    puppet.update(dt);
    renderer.render(scene,camera);
    timeline.value = time;
    $("output").textContent = time.toFixed(2)+" / "+state.seconds.toFixed(2)+" s";
  }
  function seek(t) {
    setPause(true);
    time = Math.max(0,Math.min(state.seconds,t));
    puppet.mixer.stopAllAction();
    action.reset().play();
    action.paused = true;
    draw(0);
  }
  function advance(dt) {
    const T = state.seconds;
    if (time+dt < T) {
      emit(time,time+dt); time += dt;
    } else {
      emit(time,T);
      if (state.loop) {
        time = (time+dt)%T; emit(-1,time);
      } else if (state.next) {
        play(state.next);
      } else {time = T; setPause(true);}
    }
    draw(dt);
  }
  picker.onchange = () => play(picker.value);
  pause.onclick = () => paused && time===state.seconds ? play(current,0) : setPause(!paused);
  timeline.oninput = () => seek(+timeline.value);
  $("#prev").onclick = () => seek(time-1/game.fps);
  $("#next").onclick = () => seek(time+1/game.fps);
  $("#bones").onchange = e => {helper.visible = e.target.checked; draw(0);};
  $("#springs").onchange = e => {puppet.springsOn = e.target.checked; draw(0);};
  $("#rate").oninput = e => {$("#rate + span").textContent = (+e.target.value).toFixed(1)+"×";};
  $("#zoom").oninput = e => {camera.zoom = +e.target.value; camera.updateProjectionMatrix(); draw(0);};
  window.interactiveScene = {puppet,play,seek,pause:setPause,get state(){return current;},get time(){return time;}};
  play(game.initial,0); draw(0);
  $("#loading").remove();
  let last = performance.now();
  renderer.setAnimationLoop(now => {
    const dt = Math.min(.1,Math.max(0,(now-last)/1000) * +$("#rate").value);
    last = now;
    if (!paused) advance(dt);
  });
  window.addEventListener("resize",()=>draw(0));
}
start().catch(e=>{console.error(e);$("#loading").textContent = String(e);});
