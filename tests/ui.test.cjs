const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');

test('index.ux has 4-stage title start button, scenario select flow, borderless blue active buttons, galleryMenu hub, and valid gallery', () => {
  const ux = fs.readFileSync(path.join(ROOT, 'src/pages/index/index.ux'), 'utf8');
  assert.ok(ux.includes("title1a.jpg") && ux.includes("title2a.jpg") && ux.includes("title3a.jpg") && ux.includes("title4a.jpg"));
  assert.ok(ux.includes('resolveTitleStartBtn') && ux.includes('titleStartBtnSrc') && ux.includes('openScenarioSelect'));
  assert.ok(ux.includes('/common/ui/btn/newgame_active.png') && ux.includes('/common/ui/btn/selectstory_active.png') && ux.includes('/common/ui/btn/startair_active.png'));
  assert.ok(ux.includes('/common/ui/btn/load_active.png') && ux.includes('/common/ui/btn/gallery_active.png') && ux.includes('/common/ui/btn/options_active.png'));
  assert.ok(ux.includes("mode === 'scenario'") && ux.includes('pickScenario') && ux.includes('refreshScenarioSelect'));
  assert.ok(ux.includes('resolveTitleStage') && ux.includes('hasAllDreamHeroines') && ux.includes('routeUnlockHint'));
  const pickDirStart = ux.indexOf('pickDirectory(index)');
  const pickDirEnd = ux.indexOf('previousDirectoryPage()');
  assert.ok(ux.slice(pickDirStart, pickDirEnd).includes('!item.unlocked'), 'Directory picker must enforce route unlock gate');
  assert.ok(ux.includes("'/common/ui/btn/story_'") && ux.includes("? 'active' : 'disabled'"));
  assert.ok(!ux.includes('<text class="title-status">'), 'Title must not show status/music subtitle');
  assert.ok(!ux.includes('music_active.png') && !ux.includes('btnSelectStorySrc'), 'Title must not show MUSIC or old btnSelectStorySrc');
  assert.ok(ux.includes('border-width: 0px;') && ux.includes('background-color: transparent;'));
  assert.ok(ux.includes("mode === 'galleryMenu'") && ux.includes('CG 鉴赏') && ux.includes('OP 动画') && ux.includes('章节选择'));
  const cfgSection = ux.slice(ux.indexOf("mode === 'config'"), ux.indexOf("mode === 'directory'"));
  assert.ok(!cfgSection.includes('playExtraOpening'), 'OPTIONS/config must not contain OP option');
  assert.ok(!ux.includes('BGM 静音') && !ux.includes('BGM静音'), 'Reading menu must not mention BGM静音');
  assert.ok(ux.includes('formatDateLabel(frame.date)'), 'Top-right header must strictly follow formatDateLabel(frame.date)');
  assert.ok(ux.includes('TEXT_SPEEDS = [0, 18, 35, 60]'));
  assert.ok(!ux.includes("{{autoEnabled ? '自动中' : '自动'}}"), 'Toolbar must not contain auto toggle button');
  assert.ok(ux.includes('auto-badge') && ux.includes('>AUTO<'), 'Dialogue panel must display AUTO badge below text box when autoEnabled');
  assert.ok(ux.includes('toggleAutoPlay') && ux.includes('cycleAutoSpeed'));
  assert.ok(ux.includes('width: 432px;') && ux.includes('height: 243px;'));
  assert.ok(ux.includes('FONT_SIZES = [24, 26, 28]'));
  assert.ok(ux.includes('padding: 26px 32px 24px 32px'));
  assert.ok(ux.includes('/common/air-text.ttf'));

  const titleRep = JSON.parse(fs.readFileSync(path.join(ROOT, 'reports/title.json'), 'utf8'));
  assert.ok(JSON.stringify(titleRep).includes('trk07') || JSON.stringify(titleRep).includes('夏影'));

  const manifest = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/manifest.json'), 'utf8'));
  assert.equal(manifest.package, 'com.antigravity.air.rw5');
  assert.equal(manifest.name, 'AIR');
  assert.equal(manifest.config.designWidth, 432);

  const gallery = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/common/gallery.txt'), 'utf8'));
  assert.deepEqual(
    gallery.tabs.map((t) => t.id),
    ['misuzu', 'kano', 'minagi', 'air', 'bg'],
  );
  const totalVariants = gallery.tabs.reduce((acc, t) => acc + t.groups.reduce((a, g) => a + g.variants.length, 0), 0);
  assert.ok(totalVariants >= 290, `Expected >= 290 gallery variants, got ${totalVariants}`);
});
