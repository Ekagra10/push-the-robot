import * as THREE from './vendor/three.module.js';
import loadMujoco from './vendor/mujoco.js';
import { Pip, Policy } from './pip.js';

const $ = s => document.querySelector(s);
const HOME_WAIT = 2.2, IDLE_SECONDS = 45;

const DAYS = {
  calm: { load: 0, grip: 100, motor: 100, delay: 0, push: 3 },
  wet: { load: 0, grip: 25, motor: 100, delay: 0, push: 3 },
  worst: { load: 3, grip: 30, motor: 70, delay: 2, push: 3 },
};
const SAY = {
  start: 'Two robots, same training time. One trained in a perfect simulation, one in a messy simulation. Push them.',
  calm: 'Lab day: everything matches the perfect simulation, so both robots should cope.',
  wet: 'Wet floor: one thing changed. The floor has a quarter of its normal grip.',
  worst: 'Worst day: heavy parcel, wet floor, tired motors and late commands, all at once.',
  perfectFell: 'The left robot has only ever known one world. This one is different.',
  messyFell: 'Even messy training has limits. This is harder than what it trained for.',
  bothFell: 'Both down. Messy training helps, but it is not magic.',
};

// ---- picture ------------------------------------------------------------
const canvas = $('#view');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.setScissorTest(true);
const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 50);
camera.up.set(0, 0, 1);

const metal = (color, rough = 0.55) => new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: 0.15 });

function buildLane(shell) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xdfe4e8);
  scene.fog = new THREE.Fog(0xdfe4e8, 5, 11);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x9aa4ad, 2.1));
  const sun = new THREE.DirectionalLight(0xffffff, 2.4);
  sun.position.set(1.4, -2.2, 3.6); sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024); sun.shadow.radius = 6;
  Object.assign(sun.shadow.camera, { left: -2.2, right: 2.2, top: 2.2, bottom: -2.2 });
  scene.add(sun);

  const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.MeshStandardMaterial({ color: 0xc9d0d6, roughness: 0.95 }));
  floor.receiveShadow = true; scene.add(floor);
  const tape = new THREE.Mesh(new THREE.RingGeometry(0.30, 0.33, 48), new THREE.MeshBasicMaterial({ color: 0xffffff }));
  tape.position.z = 0.002; scene.add(tape);
  for (let i = -6; i <= 6; i++) {
    const tick = new THREE.Mesh(new THREE.PlaneGeometry(0.02, i % 2 ? 0.12 : 0.22), new THREE.MeshBasicMaterial({ color: 0xffffff }));
    tick.position.set(i * 0.25, -0.5, 0.002); scene.add(tick);
  }

  const body = new THREE.Group(), skin = metal(shell), dark = metal(0x23272c), steel = metal(0x8d979f, 0.35);
  const add = (geo, mat, x, y, z, parent = body) => {
    const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; parent.add(m); return m;
  };
  add(new THREE.BoxGeometry(0.15, 0.22, 0.10), skin, 0, 0, 0.02);
  add(new THREE.BoxGeometry(0.152, 0.10, 0.03), dark, 0, 0, 0.03);
  add(new THREE.CylinderGeometry(0.02, 0.026, 0.46, 20), steel, 0, 0, 0.29).rotation.x = Math.PI / 2;
  add(new THREE.BoxGeometry(0.10, 0.15, 0.10), skin, 0, 0, 0.36);
  add(new THREE.BoxGeometry(0.012, 0.12, 0.06), dark, 0.05, 0, 0.365);
  const eyes = [-0.03, 0.03].map(y => {
    const e = add(new THREE.CapsuleGeometry(0.008, 0.016, 4, 10), new THREE.MeshBasicMaterial({ color: 0xffffff }), 0.058, y, 0.366);
    e.rotation.x = Math.PI / 2; e.castShadow = false; return e;
  });
  add(new THREE.CylinderGeometry(0.12, 0.11, 0.022, 40), dark, 0, 0, 0.55).rotation.x = Math.PI / 2;
  const parcel = new THREE.Group(); body.add(parcel);
  add(new THREE.BoxGeometry(1, 1, 1), metal(0xc98d4e, 0.9), 0, 0, 0.5, parcel);
  add(new THREE.BoxGeometry(0.2, 1.01, 1.01), metal(0xe9d9b8, 0.8), 0, 0, 0.5, parcel);
  scene.add(body);

  const wheels = [0, 1].map(() => {
    const g = new THREE.Group();
    const tyre = add(new THREE.CylinderGeometry(0.10, 0.10, 0.04, 40), dark, 0, 0, 0, g);
    const hub = add(new THREE.CylinderGeometry(0.055, 0.055, 0.044, 6), skin, 0, 0, 0, g);
    tyre.castShadow = hub.castShadow = true; scene.add(g); return g;
  });

  const arrow = new THREE.Group(), hot = new THREE.MeshBasicMaterial({ color: 0xe2560c });
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 1, 16), hot);
  const tip = new THREE.Mesh(new THREE.ConeGeometry(0.05, 0.11, 24), hot);
  shaft.rotation.z = tip.rotation.z = -Math.PI / 2; arrow.add(shaft, tip); arrow.visible = false; scene.add(arrow);
  return { scene, floor, body, wheels, parcel, arrow, shaft, eyes };
}

function pose(object, data, id) {
  const p = data.xpos, q = data.xquat, a = 3 * id, b = 4 * id;
  object.position.set(p[a], p[a + 1], p[a + 2]);
  object.quaternion.set(q[b + 1], q[b + 2], q[b + 3], q[b]);
}

// ---- the show -----------------------------------------------------------
const json = u => fetch(u).then(r => { if (!r.ok) throw new Error(u); return r.json(); });
const lanes = [];
let idle = 0, idleTimer = 0, auto = false, dayName = 'calm';

const read = () => ({ load_kg: +$('#load').value, grip: $('#grip').value / 100, motor: $('#motor').value / 100, delay_steps: +$('#delay').value, noise: dayName === 'calm' && !+$('#delay').value ? 0 : 0.5 });
const say = key => { $('#line').textContent = SAY[key]; };

function showDials() {
  $('#o-load').textContent = `${$('#load').value} kg`;
  $('#o-grip').textContent = `${$('#grip').value}%`;
  $('#o-motor').textContent = `${$('#motor').value}%`;
  $('#o-delay').textContent = `${$('#delay').value * 20} ms`;
  $('#o-push').textContent = $('#push').value;
}

function applyWorld() {
  showDials();
  const w = read();
  for (const l of lanes) {
    l.pip.setWorld(w);
    const s = w.load_kg ? 0.085 + 0.022 * w.load_kg : 0;
    l.art.parcel.visible = s > 0; l.art.parcel.scale.setScalar(s || 1); l.art.parcel.position.z = 0.561;
    l.art.floor.material.roughness = 0.25 + 0.7 * w.grip;
    l.art.floor.material.color.set(w.grip < 0.45 ? 0xb4cbdc : 0xc9d0d6);
  }
}

function stand(l) { l.pip.reset((Math.random() - 0.5) * 0.06); l.down = 0; l.pending = false; }

function setDay(name) {
  dayName = name;
  for (const [k, v] of Object.entries(DAYS[name])) $('#' + k).value = v;
  document.querySelectorAll('[data-day]').forEach(b => b.setAttribute('aria-pressed', b.dataset.day === name));
  applyWorld(); lanes.forEach(stand); say(name);
}

function score(l) {
  l.el.querySelector('.ups').textContent = l.ups;
  l.el.querySelector('.downs').textContent = l.downs;
}

function shove() {
  const size = +$('#push').value, angle = (Math.random() < 0.5 ? 0 : Math.PI) + (Math.random() - 0.5);
  for (const l of lanes) {
    if (l.pip.fallen) continue;
    if (l.pending) { l.ups++; score(l); }
    l.pip.push(size, angle); l.pending = true; l.since = 0;
    l.hit = { t: 0.45, angle, size };
  }
}

function startOver() { lanes.forEach(l => { l.ups = l.downs = 0; score(l); stand(l); }); say(dayName === 'calm' ? 'start' : dayName); }

function control(dt) {
  for (const l of lanes) {
    const was = l.pip.fallen;
    l.pip.step(l.policy);
    if (l.pip.fallen && !was) { l.downs++; l.pending = false; score(l); l.down = 0; l.justFell = true; }
    if (l.pip.fallen) { l.down += dt; if (l.down > HOME_WAIT) stand(l); }
    else if (l.pending && (l.since += dt) > 2.5) { l.ups++; l.pending = false; score(l); }
  }
  if (lanes.some(l => l.justFell)) {
    const [a, b] = lanes.map(l => l.pip.fallen);
    say(a && b ? 'bothFell' : a ? 'perfectFell' : 'messyFell');
    lanes.forEach(l => { l.justFell = false; });
  }
}

function draw(dt) {
  const w = canvas.clientWidth, h = canvas.clientHeight, size = renderer.getSize(new THREE.Vector2());
  if (size.x !== w || size.y !== h) renderer.setSize(w, h, false);
  const half = w / 2; camera.aspect = half / h;
  const back = Math.max(1, 0.95 / camera.aspect);
  lanes.forEach((l, i) => {
    const { art, pip } = l;
    pose(art.body, pip.data, pip.chassis);
    pose(art.wheels[0], pip.data, 3); pose(art.wheels[1], pip.data, 4);
    if (l.hit && (l.hit.t -= dt) > 0) {
      const u = pip.up(), len = 0.10 + 0.05 * l.hit.size, gap = 0.12;
      art.arrow.visible = true; art.arrow.rotation.z = l.hit.angle;
      const c = Math.cos(l.hit.angle), s = Math.sin(l.hit.angle), base = art.body.position;
      art.arrow.position.set(base.x + 0.42 * u[0] - c * gap, base.y + 0.42 * u[1] - s * gap, base.z + 0.42 * u[2]);
      art.shaft.scale.y = len; art.shaft.position.x = -0.05 - len / 2;
    } else art.arrow.visible = false;
    art.eyes.forEach(e => { e.scale.y = pip.fallen ? 0.35 : 1; });
    // Let the robot move a little on screen, then follow it so it never leaves the picture.
    const [x, y] = pip.data.qpos, keep = v => v - THREE.MathUtils.clamp(v, -0.3, 0.3);
    l.camX = THREE.MathUtils.damp(l.camX ?? 0, keep(x), 6, dt);
    l.camY = THREE.MathUtils.damp(l.camY ?? 0, keep(y), 6, dt);
    camera.position.set(l.camX + 0.95 * back, l.camY - 2.35 * back, 0.95 * back);
    camera.lookAt(l.camX, l.camY, 0.36); camera.updateProjectionMatrix();
    renderer.setViewport(i * half, 0, half, h); renderer.setScissor(i * half, 0, half, h);
    renderer.render(art.scene, camera);
  });
}

// ---- nobody touching it: run the show alone, so the screen is never dead --
function idleShow(dt) {
  idle += dt;
  if (idle < IDLE_SECONDS) return;
  auto = true; idleTimer += dt;
  if (idleTimer > 3.4) {
    idleTimer = 0; idleShow.n = (idleShow.n ?? 0) + 1;
    if (idleShow.n % 5 === 1) setDay(['wet', 'worst', 'calm'][Math.floor(idleShow.n / 5) % 3]); else shove();
  }
}
function awake() { idle = 0; if (auto) { auto = false; setDay('calm'); startOver(); } }

async function main() {
  const [mj, xml, a, b] = await Promise.all([loadMujoco(), fetch('assets/robot.xml').then(r => r.text()), json('assets/perfect.json'), json('assets/messy.json')]);
  for (const [name, policy, shell] of [['perfect', a, 0xf3f5f6], ['messy', b, 0xf08a24]]) {
    lanes.push({ name, pip: new Pip(mj, xml), policy: new Policy(policy), art: buildLane(shell), el: $(`[data-lane=${name}]`), ups: 0, downs: 0, down: 0 });
  }
  $('#loading').remove();
  setDay('calm'); say('start');

  document.querySelectorAll('[data-day]').forEach(b => { b.onclick = () => setDay(b.dataset.day); });
  document.querySelectorAll('input').forEach(i => { i.oninput = () => { document.querySelectorAll('[data-day]').forEach(b => b.setAttribute('aria-pressed', false)); dayName = 'own'; SAY.own = 'Your own mix. Change one thing, push, then change two.'; say('own'); applyWorld(); }; });
  $('#shove').onclick = shove; canvas.onclick = shove; $('#reset').onclick = startOver;
  addEventListener('pointerdown', awake, true);
  addEventListener('keydown', e => {
    awake();
    if (e.target.tagName === 'INPUT') return;
    const k = e.key.toLowerCase();
    if (k === ' ') { e.preventDefault(); shove(); }
    if (k === 'r') startOver();
    if (k === 'f') document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen();
    if ('123'.includes(k)) setDay(['calm', 'wet', 'worst'][k - 1]);
  });

  let before = performance.now(), bank = 0;
  const advance = dt => {
    bank += dt;
    while (bank >= 0.02 - 1e-9) { control(0.02); bank -= 0.02; }
    draw(dt);
  };
  // demo.paused and demo.advance let docs/record.py film the demo frame by frame.
  window.demo = { lanes, shove, setDay, advance, paused: false, ready: true };
  (function loop(now) {
    const dt = Math.min(0.1, (now - before) / 1000); before = now;
    if (!window.demo.paused) { idleShow(dt); advance(dt); }
    requestAnimationFrame(loop);
  })(before);
}
main().catch(err => { console.error(err); $('#loading').textContent = 'The demo could not load. Start it with: python demo.py'; });
