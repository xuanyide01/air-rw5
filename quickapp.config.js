// Keep production JS optimization, and forbid aiot-toolkit's extra lossy PNG/JPEG recompression pass.
const fs = require('fs');
const path = require('path');

class PreserveWatchAssets {
  apply(compiler) {
    compiler.hooks.emit.tap({ name: 'PreserveWatchAssets', stage: 1000 }, () => {
      const source = path.join(__dirname, 'src/common');
      const dest = path.join(__dirname, 'build/common');
      function copy(dir) {
        for (const item of fs.readdirSync(dir, { withFileTypes: true })) {
          const full = path.join(dir, item.name);
          if (item.isDirectory()) {
            copy(full);
          } else if (item.name.endsWith('.png') || item.name.endsWith('.jpg') || item.name.endsWith('.jpeg')) {
            const target = path.join(dest, path.relative(source, full));
            fs.mkdirSync(path.dirname(target), { recursive: true });
            fs.copyFileSync(full, target);
          }
        }
      }
      copy(source);
    });
  }
}

module.exports = {
  postHook(config) {
    config.plugins.push(new PreserveWatchAssets());
  },
};
