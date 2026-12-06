const fs = require('node:fs');
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const ROOT = path.resolve(__dirname, '..');

function makeMockAudio() {
  const events = [];
  const audio = {
    src: '',
    autoplay: false,
    loop: false,
    currentTime: 0,
    playing: false,
    play() {
      this.playing = true;
      events.push(['play', this.src]);
      if (this.onplay) this.onplay();
    },
    stop() {
      this.playing = false;
      events.push(['stop', this.src]);
      this.src = '';
    },
  };
  return { audio, events };
}

test('screenState audio policy: TITLE/TITLE_SUB play 夏影 trk07, GAME strictly stops & stays silent', async () => {
  const { SCREEN_STATE, TRACKS, resolveScreenState, makeTitleMusic } = await import(
    pathToFileURL(path.join(ROOT, 'src/common/title-music.js')).href
  );

  assert.equal(TRACKS.title.contentMs, 174000);
  assert.ok(TRACKS.title.durationSec >= 174 && TRACKS.title.durationSec <= 176);
  assert.equal(TRACKS.opening.contentMs, 188000);

  const audioRep = JSON.parse(fs.readFileSync(path.join(ROOT, 'reports/stop1/audio.json'), 'utf8'));
  assert.ok(JSON.stringify(audioRep).includes('夏影') || JSON.stringify(audioRep).includes('trk07'), 'Title audio report must reference trk07 夏影');

  assert.equal(resolveScreenState('title', 'title'), SCREEN_STATE.TITLE);
  assert.equal(resolveScreenState('scenario', 'title'), SCREEN_STATE.TITLE_SUB);
  assert.equal(resolveScreenState('galleryMenu', 'title'), SCREEN_STATE.TITLE_SUB);
  assert.equal(resolveScreenState('directory', 'title'), SCREEN_STATE.TITLE_SUB);
  assert.equal(resolveScreenState('gallery', 'title'), SCREEN_STATE.TITLE_SUB);
  assert.equal(resolveScreenState('config', 'title'), SCREEN_STATE.TITLE_SUB);
  assert.equal(resolveScreenState('slots', 'title'), SCREEN_STATE.TITLE_SUB);
  assert.equal(resolveScreenState('play', 'game'), SCREEN_STATE.GAME);
  assert.equal(resolveScreenState('menu', 'game'), SCREEN_STATE.GAME);
  assert.equal(resolveScreenState('config', 'game'), SCREEN_STATE.GAME);
  assert.equal(resolveScreenState('slots', 'game'), SCREEN_STATE.GAME);
  assert.equal(resolveScreenState('op', 'title'), SCREEN_STATE.OP);

  const { audio } = makeMockAudio();
  const mgr = makeTitleMusic(audio);

  // TITLE plays title-bgm.opus
  mgr.setScreenState(SCREEN_STATE.TITLE, true);
  assert.equal(mgr.getCurrentTrack(), 'title');
  assert.equal(audio.src, '/common/title-bgm.opus');

  // TITLE_SUB keeps title-bgm.opus
  mgr.setScreenState(SCREEN_STATE.TITLE_SUB, true);
  assert.equal(mgr.getCurrentTrack(), 'title');

  // GAME (story or in-game menu) MUST have empty BGM
  mgr.setScreenState(SCREEN_STATE.GAME, true);
  assert.equal(mgr.getCurrentTrack(), '');
  assert.equal(audio.src, '');
  assert.equal(audio.playing, false);

  // OP plays opening-bgm.opus, then entering GAME stops it
  mgr.playOpening(0);
  assert.equal(mgr.getCurrentTrack(), 'opening');
  assert.equal(audio.src, '/common/opening-bgm.opus');

  mgr.setScreenState(SCREEN_STATE.GAME, true);
  assert.equal(mgr.getCurrentTrack(), '');
  assert.equal(audio.src, '');

  mgr.destroy();
});

test('OP cue clock uses deduplicated 432x243 keyframes synced to elapsed ms without redundant draws', async () => {
  const { OPENING_DURATION, OPENING_FRAMES, OPENING_CUES, cueIndexAt, makeOpeningClock } = await import(
    pathToFileURL(path.join(ROOT, 'src/common/opening.js')).href
  );
  assert.equal(OPENING_FRAMES, OPENING_CUES.length);
  assert.ok(OPENING_FRAMES > 500 && OPENING_FRAMES < 900);
  assert.ok(OPENING_DURATION >= 188000);
  assert.equal(cueIndexAt(0), 0);
  assert.equal(cueIndexAt(2000), 0);
  assert.ok(cueIndexAt(3000) >= 2);

  let fakeNow = 0;
  let scheduledFn = null;
  const draws = [];
  let finished = false;
  const clock = makeOpeningClock(
    (fn) => { scheduledFn = fn; return 1; },
    () => { scheduledFn = null; },
    () => fakeNow,
    (src, x, y, kf) => { draws.push([src, x, y, kf]); },
    () => { finished = true; }
  );
  clock.reset();
  clock.resume();
  assert.equal(draws.length, 1);
  assert.equal(draws[0][0], '/common/opening/00/00.jpg');
  // Static hold at 1500ms must not emit duplicate draw
  fakeNow = 1500;
  if (scheduledFn) scheduledFn();
  assert.equal(draws.length, 1);
  // Advance past first keyframe transition
  fakeNow = 3000;
  if (scheduledFn) scheduledFn();
  assert.ok(draws.length >= 2);
  assert.equal(finished, false);
  clock.stop();
});
