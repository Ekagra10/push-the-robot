// The browser robot must move like the Python robot. Run: node --test tests/
import test from 'node:test';
import assert from 'node:assert';
import fs from 'node:fs';
import loadMujoco from '../web/vendor/mujoco.js';
import { Pip, Policy } from '../web/pip.js';

const read = f => fs.readFileSync(new URL(f, import.meta.url), 'utf8');
const mj = await loadMujoco();
const cases = JSON.parse(read('./parity.json'));

for (const c of cases) {
  test(`${c.brain} brain, ${c.world.load_kg} kg, delay ${c.world.delay_steps}`, () => {
    const pip = new Pip(mj, read('../web/assets/robot.xml'));
    const brain = new Policy(JSON.parse(read(`../web/assets/${c.brain}.json`)));
    pip.setWorld(c.world); pip.reset(0.05);
    let worst = 0;
    c.path.forEach(([x, pitch], t) => {
      if (t === 50) pip.push(...c.push);
      pip.step(brain);
      worst = Math.max(worst, Math.abs(pip.data.qpos[0] - x), Math.abs(pip.pitchYaw()[0] - pitch));
    });
    console.log(`  largest difference over ${c.path.length} steps: ${worst.toExponential(1)}`);
    assert.ok(worst < 0.01, `moved apart by ${worst}`);
  });
}
