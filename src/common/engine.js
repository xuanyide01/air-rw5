// Bounded AIR reader state machine: graph nodes, chunk offsets, script variables, route clears & migrations.
function normalizeProgress(progress) {
  const out = Object.assign({}, progress || {});
  out.dreamClear = hasAllDreamHeroines(out);
  return out;
}

function hasAllDreamHeroines(progress) {
  const p = progress || {};
  return Boolean(p.misuzuClear && p.kanoClear && p.minagiClear);
}

function missingDreamHeroines(progress) {
  const p = progress || {};
  const missing = [];
  if (!p.misuzuClear) missing.push('观铃');
  if (!p.kanoClear) missing.push('佳乃');
  if (!p.minagiClear) missing.push('美凪');
  return missing;
}

function isRouteUnlocked(progress, routeId) {
  const p = progress || {};
  if (routeId === 'Dream') return true;
  const all3 = hasAllDreamHeroines(p);
  if (routeId === 'Summer') return all3;
  if (routeId === 'Air') return all3 && Boolean(p.summerClear);
  if (routeId === '初空之章') return all3 && Boolean(p.summerClear && p.airClear);
  return true;
}

function routeUnlockHint(progress, routeId) {
  if (!hasAllDreamHeroines(progress) && routeId !== 'Dream') {
    return '需先完成 3 条角色线（未完成：' + missingDreamHeroines(progress).join('、') + '）';
  }
  if (routeId === 'Air') return '需先通关 Summer 篇';
  if (routeId === '初空之章') return '需先通关 Air 篇真结局';
  return '尚未解锁';
}

function resolveTitleStage(progress) {
  const p = progress || {};
  if (!hasAllDreamHeroines(p)) return 0;
  if (!p.summerClear) return 1;
  if (!p.airClear) return 2;
  return 3;
}

function copyState(s) {
  const out = {
    format: s.format,
    node: s.node,
    index: s.index,
    flag: Object.assign({}, s.flag),
    progress: normalizeProgress(s.progress),
  };
  if (s.progression !== undefined) out.progression = s.progression;
  if (s.preview !== undefined) out.preview = s.preview;
  return out;
}

function create(graph, progress) {
  return {
    format: 1,
    node: graph.initial,
    index: 0,
    flag: {},
    progress: normalizeProgress(progress),
    history: [],
    appliedNodeSets: '',
  };
}

function checkpoint(state) {
  return copyState(state);
}

function migrateSaved(graph, saved) {
  if (!saved || typeof saved !== 'object') return null;
  const s = Object.assign({}, saved);
  const migs = graph.migrations || {};
  let guard = 0;
  while (s.format !== graph.version && migs[String(s.format)] && guard++ < 8) {
    const m = migs[String(s.format)];
    if (m.nodeMap && m.nodeMap[s.node]) s.node = m.nodeMap[s.node];
    s.format = m.targetVersion;
  }
  return s;
}

function restore(graph, saved) {
  const migrated = migrateSaved(graph, saved);
  if (!migrated || migrated.format !== 1 || !migrated.flag || typeof migrated.flag !== 'object') {
    throw Error('存档数据不匹配');
  }
  const node = migrated.node;
  if (!graph.nodes[node] || !Number.isInteger(migrated.index) || migrated.index < 0 || migrated.index > graph.nodes[node].count) {
    throw Error('存档数据不匹配');
  }
  const out = copyState(migrated);
  out.history = [];
  out.appliedNodeSets = '';
  return out;
}

function remember(state) {
  state.history.push(checkpoint(state));
  if (state.history.length > 24) state.history.shift();
}

function applyNodeSets(n, state) {
  if (!n || !n.sets || !n.sets.length) return;
  const tag = state.node;
  if (state.appliedNodeSets === tag) return;
  state.appliedNodeSets = tag;
  for (let i = 0; i < n.sets.length; i++) {
    const pair = n.sets[i];
    const key = pair[0];
    const val = pair[1];
    if (typeof val === 'string' && val[0] === '@') {
      const refKey = val.slice(1);
      state.flag[key] = state.flag[refKey] || 0;
    } else {
      state.flag[key] = val;
    }
  }
}

function flags(graph, state) {
  const out = Object.assign({}, state.flag);
  const p = state.progress || {};
  out.dreamClear = p.dreamClear ? 1 : 0;
  out.summerClear = p.summerClear ? 1 : 0;
  out.airClear = p.airClear ? 1 : 0;
  return out;
}

function matches(test, graph, state) {
  if (!test) return true;
  const f = flags(graph, state);
  const result = test[0].split('&&').every((part) => {
    part = part.trim();
    const m = /^(\w+)\s*(==|!=)\s*(\d+)$/.exec(part);
    if (!m) throw Error('未知分支条件: ' + part);
    const equal = (f[m[1]] || 0) === +m[3];
    return m[2] === '==' ? equal : !equal;
  });
  return test[1] ? !result : result;
}

function locate(graph, state) {
  for (let steps = 0; steps < 1000; steps++) {
    if (state.node === '@end') return { type: 'end' };
    const n = graph.nodes[state.node];
    if (!n) throw Error('剧情连接缺失: ' + state.node);
    applyNodeSets(n, state);
    if (state.index < n.count) {
      if (n.ops && n.ops.indexOf(state.index) >= 0) return { type: 'op' };
      let offset = state.index;
      const chunks = n.chunks || [];
      for (let i = 0; i < chunks.length; i++) {
        const c = chunks[i];
        if (offset < c.count) {
          return {
            type: 'text',
            file: c.file,
            index: offset,
            title: n.title,
            chapter: n.chapter,
            route: n.route,
          };
        }
        offset -= c.count;
      }
      throw Error('剧情块下标错误');
    }
    if (state.progression !== 'chapter' && n.complete) {
      for (let i = 0; i < n.complete.length; i++) state.progress[n.complete[i]] = true;
      state.progress.dreamClear = hasAllDreamHeroines(state.progress);
    }
    if (n.choices && n.choices.length) {
      const visible = n.choices.filter((c) => matches(c.when, graph, state));
      return { type: 'choice', items: visible };
    }
    const next = (n.next || []).find((x) => matches(x.when, graph, state));
    if (!next) throw Error('剧情意外中断');
    state.node = next.to;
    state.index = 0;
    state.appliedNodeSets = '';
  }
  throw Error('剧情连接超出范围');
}

function advance(graph, state) {
  const p = locate(graph, state);
  if (p.type !== 'text' && p.type !== 'op') return p;
  remember(state);
  state.index++;
  return locate(graph, state);
}

function choose(graph, state, index) {
  const p = locate(graph, state);
  if (p.type !== 'choice') throw Error('当前位置没有选项');
  const o = p.items[index];
  if (!o) throw Error('选项不存在');
  remember(state);
  state.flag[o.effect[0]] = o.effect[1];
  state.node = o.to;
  state.index = 0;
  state.appliedNodeSets = '';
  return locate(graph, state);
}

function skipChapter(graph, state) {
  const initial = locate(graph, state);
  if (initial.type !== 'text' && initial.type !== 'op') return initial;
  remember(state);
  for (let steps = 0; steps < 1000; steps++) {
    const n = graph.nodes[state.node];
    const stop = (n.ops || []).find((x) => x > state.index);
    state.index = stop === undefined ? n.count : stop;
    const p = locate(graph, state);
    if ((p.type !== 'text' && p.type !== 'op') || p.chapter !== initial.chapter) return p;
  }
  throw Error('章节跳转超出范围');
}

function previous(graph, state) {
  if (!state.history.length) return locate(graph, state);
  const h = state.history;
  const s = h.pop();
  Object.assign(state, s, { history: h, appliedNodeSets: '' });
  return locate(graph, state);
}

export {
  create,
  checkpoint,
  restore,
  migrateSaved,
  locate,
  advance,
  choose,
  skipChapter,
  previous,
  flags,
  matches,
  hasAllDreamHeroines,
  missingDreamHeroines,
  isRouteUnlocked,
  routeUnlockHint,
  resolveTitleStage,
};
