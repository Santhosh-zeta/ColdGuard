/**
 * ColdGuard design system entry point.
 *
 *   import { colors, spacing, radii, typography, touchTarget } from '../theme';
 */
import { colors, palettes, lightColors, palette } from './colors';

export { colors, palettes, lightColors, palette };
export { spacing, radii, typography, touchTarget, elevation } from './tokens';

export const DECISIONS = ['USE', 'INVESTIGATE', 'DISCARD'];

/**
 * Colour tokens for a decision key. Unknown or missing keys fall back to
 * INVESTIGATE, the cautious middle state.
 */
export function decisionColors(key, scheme = colors) {
  const normalized = String(key || 'INVESTIGATE').toUpperCase();
  return scheme.decision[normalized] || scheme.decision.INVESTIGATE;
}
