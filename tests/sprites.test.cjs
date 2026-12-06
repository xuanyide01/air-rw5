const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const ROOT = path.resolve(__dirname, '..');

test('sprite state machine is slot-keyed idempotent and never exceeds 1 instance per slot', async () => {
  const { createSpriteMachine } = await import(
    pathToFileURL(path.join(ROOT, 'src/common/sprite-machine.js')).href
  );
  const codec = await import(pathToFileURL(path.join(ROOT, 'src/common/chunk-codec.js')).href);

  const sm = createSpriteMachine();

  // Repeated SHOW on slot 2 ('0') without HIDE keeps exactly 1 instance
  sm.apply({ op: 'IMAGELOAD', slot: 2, src: '/common/images/sp/00/00.png', width: 170, height: 230, left: 131, top: 48 });
  sm.apply({ op: 'IMAGELOAD', slot: 2, src: '/common/images/sp/00/01.png', width: 170, height: 230, left: 131, top: 48 });
  let list = sm.list();
  assert.equal(list.length, 1);
  assert.equal(list[0].slot, '0');
  assert.equal(list[0].src, '/common/images/sp/00/01.png');

  // Second character on slot 258 ('1') produces 2 distinct slots
  sm.apply({ op: 'IMAGELOAD', slot: 258, src: '/common/images/sp/01/00.png', width: 165, height: 225, left: 220, top: 52 });
  list = sm.list();
  assert.equal(list.length, 2);
  assert.deepEqual(
    list.map((s) => s.slot),
    ['0', '1'],
  );

  // INIT 02ff & CHAPTER_JUMP clear all slots
  sm.apply({ op: 'INIT', mode: 0x02ff });
  assert.equal(sm.list().length, 0);

  sm.apply({ op: 'IMAGELOAD', slot: 2, src: '/common/images/sp/00/00.png', width: 170, height: 230, left: 131, top: 48 });
  sm.apply({ op: 'CHAPTER_JUMP' });
  assert.equal(sm.list().length, 0);

  // Replay real AIR script chunks across Dream/Summer/Air/初空之章
  const storyFiles = [];
  for (const dir of fs.readdirSync(path.join(ROOT, 'src/common/story'))) {
    const fullDir = path.join(ROOT, 'src/common/story', dir);
    for (const fn of fs.readdirSync(fullDir)) {
      if (fn.endsWith('.txt')) storyFiles.push(path.join(fullDir, fn));
    }
  }
  assert.ok(storyFiles.length >= 100);

  for (const fp of storyFiles.slice(0, 80)) {
    const frames = codec.decodeChunk(JSON.parse(fs.readFileSync(fp, 'utf8')));
    for (const fr of frames) {
      const sprites = sm.setFrameSprites(fr.art.sprites);
      const seenSlots = new Set();
      for (const sp of sprites) {
        assert.ok(!seenSlots.has(sp.slot), `Duplicate slot ${sp.slot} in ${fp}`);
        seenSlots.add(sp.slot);
      }
      assert.ok(seenSlots.size <= 2, `Unexpected slot count ${seenSlots.size} in ${fp}`);
    }
  }
});

test('sprite scale aligns exact 16:9 ratio (0.3375 = 243/720) with no top-offset shift', () => {
  const boxes = JSON.parse(fs.readFileSync(path.join(ROOT, 'probe/charcg_boxes_v2.json'), 'utf8'));
  assert.equal(boxes.cgyk10.watchH, 243);
  assert.equal(boxes.cgyk10.watchW, 170);

  // Verify packed frames include exact top=0 placement for full-height portraits
  const storyFiles = fs.readdirSync(path.join(ROOT, 'src/common/story/00')).filter((f) => f.endsWith('.txt'));
  let foundTopZero = false;
  for (const fn of storyFiles) {
    const raw = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/common/story/00', fn), 'utf8'));
    for (const fr of raw) {
      for (const sp of fr.p || []) {
        if (sp[2] === 243 && sp[4] === 0) foundTopZero = true;
      }
    }
  }
  assert.ok(foundTopZero, 'Expected full-height 243px portraits placed at top=0 without +26 shift');
});
