// Pip's body and brain in the browser. This file mirrors train/env.py line by
// line, and tests/parity.test.mjs checks that both give the same motion.
export const SUBSTEPS = 4, MAX_TORQUE = 3.0, FRAMES = 4, PUSH_STEPS = 5;
const NOISE_SCALE = [0.01, 0.08, 0.03, 0.01, 0.01, 0.08, 0, 0];
const LOAD_SIDE = 0.11, FALL_ANGLE = 0.9;
export const PERFECT = { load_kg: 0, grip: 1, motor: 1, delay_steps: 0, noise: 0 };
const clip = (x, a, b) => Math.min(b, Math.max(a, x));

function gauss() {
  return Math.sqrt(-2 * Math.log(1 - Math.random())) * Math.cos(2 * Math.PI * Math.random());
}

export class Policy {
  constructor(json) { this.layers = json.layers; }
  act(obs) {
    let x = obs;
    this.layers.forEach(({ w, b }, i) => {
      const y = new Array(b.length);
      for (let r = 0; r < b.length; r++) {
        let s = b[r]; const row = w[r];
        for (let c = 0; c < row.length; c++) s += row[c] * x[c];
        y[r] = i < this.layers.length - 1 ? Math.tanh(s) : s;
      }
      x = y;
    });
    return x.map(v => clip(v, -1, 1));
  }
}

export class Pip {
  constructor(mj, xml) {
    this.mj = mj;
    this.model = mj.MjModel.from_xml_string(xml);
    this.data = new mj.MjData(this.model);
    const id = (type, name) => mj.mj_name2id(this.model, type.value ?? type, name);
    const { mjOBJ_GEOM: G, mjOBJ_BODY: B } = mj.mjtObj;
    this.gripGeoms = ['floor', 'left_wheel', 'right_wheel'].map(n => id(G, n));
    this.loadBody = id(B, 'load'); this.loadGeom = id(G, 'load'); this.chassis = id(B, 'chassis');
    this.setWorld(PERFECT); this.reset();
  }

  setWorld(world) {
    this.world = { ...world };
    const mass = Math.max(world.load_kg, 0.001), I = mass * LOAD_SIDE ** 2 / 6;
    this.model.body_mass[this.loadBody] = mass;
    for (let k = 0; k < 3; k++) this.model.body_inertia[3 * this.loadBody + k] = I;
    for (const g of this.gripGeoms) this.model.geom_friction[3 * g] = world.grip;
    const { qpos, qvel } = this.data, keepQ = Array.from(qpos), keepV = Array.from(qvel);
    this.mj.mj_setConst(this.model, this.data);
    this.data.qpos.set(keepQ); this.data.qvel.set(keepV);
    this.mj.mj_forward(this.model, this.data);
    if (this.queue) {
      while (this.queue.length > world.delay_steps) this.queue.shift();
      while (this.queue.length < world.delay_steps) this.queue.push(this.last ?? [0, 0]);
    }
  }

  reset(tilt = 0) {
    this.mj.mj_resetData(this.model, this.data);
    this.data.qpos.set([Math.cos(tilt / 2), 0, Math.sin(tilt / 2), 0], 3);
    this.mj.mj_forward(this.model, this.data);
    this.last = [0, 0];
    this.queue = Array.from({ length: this.world.delay_steps }, () => [0, 0]);
    this.pushLeft = 0; this.fallen = false;
    const f = this.frame(); this.frames = Array(FRAMES).fill(f);
  }

  push(newtonSeconds, angle = 0) {
    const f = newtonSeconds / (PUSH_STEPS * SUBSTEPS * 0.005);
    this.force = [f * Math.cos(angle), f * Math.sin(angle), 0];
    this.pushLeft = PUSH_STEPS;
  }

  applyPush() {
    const o = 6 * this.chassis, x = this.data.xfrc_applied;
    for (let k = 0; k < 6; k++) x[o + k] = 0;
    if (this.pushLeft > 0) {
      const up = this.up(), p = this.data.xpos, c = this.data.xipos, b = 3 * this.chassis, F = this.force;
      const a = [0, 1, 2].map(k => p[b + k] + 0.35 * up[k] - c[b + k]);
      x[o] = F[0]; x[o + 1] = F[1]; x[o + 2] = F[2];
      x[o + 3] = a[1] * F[2] - a[2] * F[1]; x[o + 4] = a[2] * F[0] - a[0] * F[2]; x[o + 5] = a[0] * F[1] - a[1] * F[0];
      this.pushLeft--;
    }
  }

  rot() { const o = 9 * this.chassis; return this.data.xmat.slice(o, o + 9); }
  up() { const r = this.rot(); return [r[2], r[5], r[8]]; }
  pitchYaw() {
    const r = this.rot(), yaw = Math.atan2(r[3], r[0]);
    return [Math.atan2(r[2] * Math.cos(yaw) + r[5] * Math.sin(yaw), r[8]), yaw];
  }

  frame() {
    const [pitch, yaw] = this.pitchYaw(), q = this.data.qpos, v = this.data.qvel, c = Math.cos(yaw), s = Math.sin(yaw);
    const f = [pitch, v[4] * 0.2, c * v[0] + s * v[1], clip(c * q[0] + s * q[1], -1.5, 1.5), clip(yaw, -1.5, 1.5), v[5] * 0.2, this.last[0], this.last[1]];
    return this.world.noise ? f.map((x, i) => x + this.world.noise * NOISE_SCALE[i] * gauss()) : f;
  }

  step(policy) {
    const action = this.fallen ? [0, 0] : policy.act(this.frames.flat());
    this.queue.push(action);
    const late = this.queue.shift(), g = this.world.motor * MAX_TORQUE;
    this.data.ctrl[0] = late[0] * g; this.data.ctrl[1] = late[1] * g;
    this.applyPush();
    for (let i = 0; i < SUBSTEPS; i++) this.mj.mj_step(this.model, this.data);
    this.last = action;
    this.frames = [...this.frames.slice(1), this.frame()];
    if (Math.abs(this.pitchYaw()[0]) > FALL_ANGLE || this.up()[2] < Math.cos(FALL_ANGLE)) this.fallen = true;
  }
}
