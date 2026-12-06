// Idempotent slot-keyed sprite state machine for AIR (slots '0' and '1', matching LucaSystem IMAGELOAD slots 2 and 258).
export const SLOT_ORDER = { '0': 0, '1': 1 };

export function createSpriteMachine() {
  const slots = {};

  function clearAll() {
    for (const k of Object.keys(slots)) delete slots[k];
  }

  function normalizeSlot(rawSlot) {
    if (rawSlot === 2 || rawSlot === '2' || rawSlot === '0' || rawSlot === 0) return '0';
    if (rawSlot === 258 || rawSlot === '258' || rawSlot === '1' || rawSlot === 1) return '1';
    return String(rawSlot || '0');
  }

  function apply(cmd) {
    if (!cmd || !cmd.op) return list();
    const op = String(cmd.op).toUpperCase();
    if (op === 'INIT' || op === 'CLEAR' || op === 'CHAPTER_JUMP' || op === 'CG_LOAD') {
      if (op === 'INIT') {
        const mode = cmd.mode;
        if (mode === 0x02ff || mode === 0xff02 || mode === 0xff00 || mode === 0x00ff || mode === '02ff') {
          clearAll();
        }
      } else {
        clearAll();
      }
      return list();
    }
    if (op === 'HIDE') {
      const slot = normalizeSlot(cmd.slot);
      delete slots[slot];
      return list();
    }
    if (op === 'SHOW' || op === 'IMAGELOAD') {
      const slot = normalizeSlot(cmd.slot);
      const src = cmd.src || '';
      if (!src) return list();
      // Slot is primary key: repeated SHOW on the same slot overwrites in-place (<= 1 instance per slot).
      slots[slot] = {
        id: 'slot-' + slot + ':' + src + ':' + (cmd.left || 0) + ',' + (cmd.top || 0),
        slot,
        src,
        width: cmd.width || 0,
        height: cmd.height || 0,
        left: cmd.left || 0,
        top: cmd.top || 0,
        opacity: cmd.opacity == null ? 1 : cmd.opacity,
      };
      return list();
    }
    return list();
  }

  function setFrameSprites(arr) {
    clearAll();
    if (!arr || !arr.length) return [];
    for (let i = 0; i < arr.length; i++) {
      const s = arr[i];
      if (Array.isArray(s)) {
        const slot = normalizeSlot(s[5]);
        slots[slot] = {
          id: 'slot-' + slot + ':' + s[0] + ':' + s[3] + ',' + s[4],
          slot,
          src: s[0],
          width: s[1],
          height: s[2],
          left: s[3],
          top: s[4],
          opacity: s[6] == null ? 1 : s[6],
        };
      } else if (s && s.src) {
        const slot = normalizeSlot(s.slot);
        slots[slot] = Object.assign({}, s, {
          id: s.id || 'slot-' + slot + ':' + s.src + ':' + (s.left || 0) + ',' + (s.top || 0),
          slot,
        });
      }
    }
    return list();
  }

  function list() {
    return Object.keys(slots)
      .sort((a, b) => (SLOT_ORDER[a] ?? 99) - (SLOT_ORDER[b] ?? 99))
      .map((k) => slots[k]);
  }

  function getSlots() {
    return Object.assign({}, slots);
  }

  return { apply, setFrameSprites, clear: clearAll, list, getSlots };
}
