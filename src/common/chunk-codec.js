// Compact story chunk decoder with slot-keyed idempotent sprite deduplication.
const EMPTY_SPRITES = [];

function expandSprite(s, i) {
  if (!Array.isArray(s)) {
    const slot = String(s.slot === 2 ? 0 : s.slot === 258 ? 1 : s.slot || i);
    return Object.assign({}, s, {
      id: 'slot-' + slot + ':' + (s.src || '') + ':' + (s.left || 0) + ',' + (s.top || 0),
      slot,
      opacity: s.opacity == null ? 1 : s.opacity,
    });
  }
  const src = s[0];
  const width = s[1];
  const height = s[2];
  const left = s[3];
  const top = s[4];
  const slot = String(s[5] == null ? i : s[5]);
  const opacity = s[6] == null ? 1 : s[6];
  return {
    id: 'slot-' + slot + ':' + src + ':' + left + ',' + top,
    slot,
    src,
    width,
    height,
    left,
    top,
    opacity,
  };
}

function dedupeBySlot(spRaw) {
  if (!spRaw || !spRaw.length) return EMPTY_SPRITES;
  const bySlot = {};
  const order = [];
  for (let i = 0; i < spRaw.length; i++) {
    const sp = expandSprite(spRaw[i], i);
    if (!bySlot[sp.slot]) order.push(sp.slot);
    bySlot[sp.slot] = sp;
  }
  return order.map((k) => bySlot[k]);
}

export function decodeChunk(raw) {
  if (!Array.isArray(raw)) throw Error('剧情数据格式错误');
  const out = new Array(raw.length);
  let curBg = '';
  let curSprites = EMPTY_SPRITES;
  let curArt = { background: '', sprites: EMPTY_SPRITES };
  for (let idx = 0; idx < raw.length; idx++) {
    const f = raw[idx];
    if (!f) {
      out[idx] = f;
      continue;
    }
    let changed = false;
    if (f.b !== undefined && f.b !== curBg) {
      curBg = f.b;
      changed = true;
    }
    if (f.p !== undefined) {
      curSprites = dedupeBySlot(f.p);
      changed = true;
    }
    if (changed) {
      curArt = { background: curBg, sprites: curSprites };
    }
    out[idx] = {
      speaker: f.s || '',
      text: f.t || '',
      date: f.d || '',
      art: curArt,
    };
  }
  return out;
}
