// Auto-read timing helpers.
export const autoSpeeds = ['慢速', '标准', '快速'];
export function autoWait(speedIndex, textLength) {
  const base = speedIndex === 2 ? 800 : speedIndex === 0 ? 2600 : 1500;
  const len = Math.max(0, textLength || 0);
  const extra = len > 60 ? Math.min(5000, (len - 60) * 55) : 0;
  return base + extra;
}
