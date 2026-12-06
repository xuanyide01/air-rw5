// Screen-state driven audio machine for AIR RW5:
// Title BGM (trk07: 夏影 -summer lights-) plays ONLY in TITLE and TITLE_SUB; GAME immediately stops it and keeps BGM empty.
export const SCREEN_STATE = {
  TITLE: 'TITLE',
  TITLE_SUB: 'TITLE_SUB',
  GAME: 'GAME',
  OP: 'OP',
};

export const TRACKS = {
  title: { src: '/common/title-bgm.opus', contentMs: 174000, durationSec: 175.01 },
  opening: { src: '/common/opening-bgm.opus', contentMs: 188000, durationSec: 188.58 },
};
export const RESTART_GAP_MS = 1200;
export const SWITCH_GAP_MS = 350;
export const PLAY_WATCHDOG_MS = 1800;

export function resolveScreenState(mode, subOrigin) {
  if (mode === 'title') return SCREEN_STATE.TITLE;
  if (mode === 'op') return SCREEN_STATE.OP;
  if (mode === 'scenario' || mode === 'directory' || mode === 'galleryMenu' || mode === 'gallery' || mode === 'cg' || mode === 'endings') {
    return SCREEN_STATE.TITLE_SUB;
  }
  if (mode === 'config' || mode === 'slots' || mode === 'overwrite') {
    return subOrigin === 'title' ? SCREEN_STATE.TITLE_SUB : SCREEN_STATE.GAME;
  }
  return SCREEN_STATE.GAME;
}

export function makeTitleMusic(audio, changed) {
  let owned = false;
  let failed = false;
  let track = '';
  let lastTrack = '';
  let source = '';
  let duration = 0;
  let seek = 0;
  let wantedTrack = '';
  let screenState = SCREEN_STATE.TITLE;
  let timer = null;
  let watchdog = null;
  let destroyed = false;
  let generation = 0;
  let busy = false;
  let announced = false;
  let playRetries = 0;

  function cancel() {
    if (timer !== null) clearTimeout(timer);
    timer = null;
  }
  function cancelWatchdog() {
    if (watchdog !== null) clearTimeout(watchdog);
    watchdog = null;
  }
  function notify(value) {
    if (busy === value) return;
    busy = value;
    if (changed) changed(!failed, busy);
  }
  function state(event) {
    console.log('AIR_RW5 audio ' + event, JSON.stringify({ screenState, track, source, currentTime: seek, duration }));
  }
  function close() {
    if (!owned) return;
    owned = false;
    try {
      audio.stop();
    } catch (e) {}
  }
  function stop() {
    if (track) lastTrack = track;
    wantedTrack = '';
    generation++;
    cancel();
    cancelWatchdog();
    close();
    track = '';
    source = '';
    playRetries = 0;
    notify(false);
  }
  function fail(data, code) {
    failed = true;
    console.error('AIR_RW5 audio error', JSON.stringify(data), code);
    stop();
    if (changed) changed(false, false);
  }
  function later(fn, ms, token) {
    cancel();
    timer = setTimeout(() => {
      timer = null;
      if (token !== generation || destroyed) return;
      fn();
    }, ms);
  }
  function arm(token) {
    const info = TRACKS[track];
    if (!wantedTrack || !owned || failed || !info) return;
    if (track === 'opening') {
      const remaining = Math.max(200, info.contentMs - 600 - Math.round(seek * 1000));
      later(() => {
        close();
        lastTrack = 'opening';
        track = '';
        source = '';
        wantedTrack = '';
        notify(false);
      }, remaining, token);
      return;
    }
    later(() => {
      notify(true);
      later(() => {
        close();
        later(() => {
          if (wantedTrack === track && !failed) playTrack(track, 0, 0);
        }, RESTART_GAP_MS, token);
      }, 500, token);
    }, info.contentMs - 500, token);
  }
  function armWatchdog(nextTrack, token) {
    cancelWatchdog();
    if (nextTrack === 'opening') return;
    watchdog = setTimeout(() => {
      watchdog = null;
      if (token !== generation || destroyed || announced || wantedTrack !== nextTrack || failed) return;
      if (playRetries >= 2) return;
      playRetries++;
      close();
      later(() => {
        if (wantedTrack === nextTrack && !destroyed) playTrack(nextTrack, 0, playRetries);
      }, 450, token);
    }, PLAY_WATCHDOG_MS);
  }
  function playTrack(nextTrack, offset = 0, retryCount = 0) {
    if (destroyed || failed || !audio) return;
    const info = TRACKS[nextTrack];
    if (!info) return;
    const token = ++generation;
    announced = false;
    playRetries = retryCount;
    source = info.src;
    track = nextTrack;
    lastTrack = nextTrack;
    duration = info.durationSec;
    seek = offset;
    try {
      audio.autoplay = false;
      audio.loop = false;
      audio.src = source;
      owned = true;
      audio.play();
      if (seek > 0) audio.currentTime = seek;
      if (!announced) {
        arm(token);
        armWatchdog(nextTrack, token);
      }
    } catch (e) {
      fail(String(e));
    }
  }

  if (audio) {
    audio.onerror = fail;
    audio.onstop = () => {
      if (!owned) state('stopped');
    };
    audio.onplay = () => {
      if (!owned) return;
      state('playing');
      if (wantedTrack && !announced) {
        announced = true;
        playRetries = 0;
        cancelWatchdog();
        notify(false);
        arm(generation);
      }
    };
    audio.onloadeddata = () => {
      if (!owned) return;
      if (seek > 0) {
        try {
          audio.currentTime = seek;
        } catch (e) {}
      }
      state('loaded');
    };
    audio.onended = () => {
      if (!owned) return;
      state('ended');
      if (track === 'opening') {
        owned = false;
        lastTrack = 'opening';
        track = '';
        source = '';
        wantedTrack = '';
        cancel();
        cancelWatchdog();
        notify(false);
        return;
      }
      if (wantedTrack) {
        fail('Unexpected BGM EOF; automatic replay disabled');
      }
    };
  }

  function update(nextTrack) {
    const target = typeof nextTrack === 'string' ? nextTrack : nextTrack ? 'title' : '';
    if (!target) {
      stop();
      return;
    }
    if (wantedTrack === target && (owned || busy || timer !== null)) return;
    if (!audio || destroyed) return;
    const fromOpening = track === 'opening' || lastTrack === 'opening';
    if (failed) {
      if (!fromOpening) return;
      failed = false;
    }
    wantedTrack = target;
    const token = ++generation;
    cancel();
    cancelWatchdog();
    close();
    if (fromOpening && target !== 'opening') {
      lastTrack = target;
      later(() => {
        if (wantedTrack === target && !destroyed && !failed) playTrack(target, 0, 0);
      }, SWITCH_GAP_MS, token);
      return;
    }
    playTrack(target, 0, 0);
  }

  function setScreenState(nextState, soundEnabled = true) {
    screenState = nextState || SCREEN_STATE.GAME;
    if (screenState === SCREEN_STATE.GAME || !soundEnabled) {
      stop();
      return;
    }
    if (screenState === SCREEN_STATE.TITLE || screenState === SCREEN_STATE.TITLE_SUB) {
      update('title');
    }
  }

  return {
    setScreenState,
    update,
    playOpening(offset) {
      screenState = SCREEN_STATE.OP;
      stop();
      if (!audio || destroyed) return;
      failed = false;
      wantedTrack = 'opening';
      playTrack('opening', Math.max(0, offset || 0) / 1000, 0);
    },
    stop,
    retry() {
      failed = false;
    },
    getCurrentTrack() {
      return track;
    },
    getScreenState() {
      return screenState;
    },
    destroy() {
      stop();
      destroyed = true;
      if (audio) {
        audio.onerror = null;
        audio.onstop = null;
        audio.onplay = null;
        audio.onloadeddata = null;
        audio.onended = null;
      }
    },
  };
}
