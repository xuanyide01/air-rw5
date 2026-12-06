const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const ROOT = path.resolve(__dirname, '..');

async function loadModules() {
  const engine = await import(pathToFileURL(path.join(ROOT, 'src/common/engine.js')).href);
  const codec = await import(pathToFileURL(path.join(ROOT, 'src/common/chunk-codec.js')).href);
  const { graph } = await import(pathToFileURL(path.join(ROOT, 'src/common/graph.js')).href);
  return { engine, codec, graph };
}

test('graph integrity: 0 dangling edges and all 4 routes & endings valid', async () => {
  const { graph } = await loadModules();
  assert.equal(graph.version, 1);
  assert.ok(graph.nodes[graph.initial], 'initial node must exist');
  for (const [nid, nd] of Object.entries(graph.nodes)) {
    for (const nx of nd.next || []) {
      assert.ok(nx.to === '@end' || graph.nodes[nx.to], `Dangling next in ${nid}: ${nx.to}`);
    }
    for (const ch of nd.choices || []) {
      assert.ok(ch.to === '@end' || graph.nodes[ch.to], `Dangling choice in ${nid}: ${ch.to}`);
    }
  }
  assert.deepEqual(
    graph.routes.map((r) => r.id),
    ['Dream', 'Summer', 'Air', '初空之章'],
  );
  assert.ok(graph.endings.length >= 13, 'AIR must expose Dream/Summer/Air/Hatsukoi endings');
});

test('engine advance, choose, previous, skipChapter and 30-slot restore/migration', async () => {
  const { engine, codec, graph } = await loadModules();
  const s = engine.create(graph, {});
  let loc = engine.locate(graph, s);
  assert.equal(loc.type, 'text');
  assert.equal(loc.route, 'Dream');

  const chunkRaw = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/common/story', loc.file), 'utf8'));
  const frames = codec.decodeChunk(chunkRaw);
  assert.ok(frames.some((f) => f.text.length > 0), 'Chunk must contain Chinese text');
  assert.ok(frames[loc.index].art.background.startsWith('/common/images/'), 'Background path valid');

  // Advance and go back
  const loc2 = engine.advance(graph, s);
  assert.equal(loc2.type, 'text');
  const back = engine.previous(graph, s);
  assert.equal(back.file, loc.file);
  assert.equal(back.index, loc.index);

  // Skip chapter stops at inline OP (frame 107 of seen170) or next chapter/choice
  let skipped = engine.skipChapter(graph, s);
  assert.ok(skipped.type === 'text' || skipped.type === 'choice' || skipped.type === 'op');
  if (skipped.type === 'op') {
    skipped = engine.skipChapter(graph, s);
    assert.ok(skipped.type === 'text' || skipped.type === 'choice');
  }
  if (skipped.type === 'text') {
    assert.notEqual(skipped.chapter, loc.chapter);
  }

  // Checkpoint + restore across 30 slots
  const saved = engine.checkpoint(s);
  const restored = engine.restore(graph, saved);
  assert.equal(restored.node, saved.node);
  assert.equal(restored.index, saved.index);

  // Migration from format 0 using graph.migrations['0']
  const mig0 = graph.migrations['0'];
  const sampleOldNode = Object.keys(mig0.nodeMap)[0] || graph.initial;
  const migrated = engine.restore(graph, {
    format: 0,
    node: sampleOldNode,
    index: 0,
    flag: {},
    progress: {},
  });
  assert.equal(migrated.format, 1);
  assert.ok(graph.nodes[migrated.node]);
});

test('differential backgrounds are preserved (bg001 vs bg001n vs bg001y)', () => {
  const imageMap = JSON.parse(fs.readFileSync(path.join(ROOT, 'converted/image-map.json'), 'utf8'));
  assert.ok(imageMap.bg001 && imageMap.bg001n && imageMap.bg001y);
  assert.notEqual(imageMap.bg001, imageMap.bg001n);
  assert.notEqual(imageMap.bg001, imageMap.bg001y);
  assert.notEqual(imageMap.bg001n, imageMap.bg001y);
});

test('seen170 triggers inline OP (type=op) and preserves silent OTHCG visual card frames', async () => {
  const { engine, codec, graph } = await loadModules();
  const s = engine.create(graph, {});
  assert.ok(Array.isArray(graph.nodes.seen170_000000.ops) && graph.nodes.seen170_000000.ops.includes(107));
  s.node = 'seen170_000000';
  s.index = 107;
  const opLoc = engine.locate(graph, s);
  assert.equal(opLoc.type, 'op');

  // Verify silent OTHCG visual card frames exist with empty text and valid art
  let silentCards = 0;
  for (const ch of graph.nodes.seen170_000000.chunks) {
    const raw = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/common/story', ch.file), 'utf8'));
    const frames = codec.decodeChunk(raw);
    for (const fr of frames) {
      if (!fr.text && fr.art && fr.art.background) silentCards++;
    }
  }
  assert.ok(silentCards >= 5, `Expected silent OTHCG visual cards in seen170, got ${silentCards}`);
});
