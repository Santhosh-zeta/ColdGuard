/**
 * ColdGuard colour tokens.
 *
 * Two layers:
 *   1. `palette`  – raw, named colours. Never use these directly in a screen.
 *   2. `lightColors` – semantic roles (background, textPrimary, decision.USE…)
 *      built from the palette. Screens and components only read roles.
 *
 * A dark theme (issue #32) can be added later by writing a `darkColors`
 * object with the same shape and registering it in `palettes` below; nothing
 * in the screens has to change. Dark mode is intentionally NOT implemented
 * here.
 *
 * Every text/background pair used by the app is checked against WCAG 2.1 AA
 * (4.5:1 for text) in src/__tests__/theme.test.js. If you change a colour,
 * run `npx jest theme` before committing.
 */

export const palette = {
  white: '#FFFFFF',

  // Brand blue (header, primary actions)
  blue50: '#E8F1FB',
  blue100: '#C9DDF5',
  blue600: '#1565C0',
  blue800: '#0D47A1',

  // Cool neutrals
  grey50: '#F4F7FA',
  grey100: '#EBF0F5',
  grey200: '#D5DDE5',
  grey400: '#7B8794',
  grey600: '#55616D',
  grey700: '#3E4A56',
  grey900: '#14202B',

  // Decision hues
  green50: '#E7F5EA',
  green700: '#1E7B34',
  green900: '#145A26',

  amber50: '#FFF4E0',
  amber700: '#A35400',
  amber900: '#6E3900',

  red50: '#FDECEC',
  red700: '#C62828',
  red900: '#8E1B1B',
};

/**
 * Decision colours. Each decision is ALWAYS shown with its icon and its word,
 * never by colour alone, so colour-blind users and grey-scale screens still
 * get the message.
 *
 *   solid / onSolid – icon disc and strong accents (onSolid text on solid)
 *   bg / fg         – tinted banner background and the text drawn on it
 *   border          – banner outline
 */
const decision = {
  USE: {
    solid: palette.green700,
    onSolid: palette.white,
    bg: palette.green50,
    fg: palette.green900,
    border: palette.green700,
  },
  INVESTIGATE: {
    solid: palette.amber700,
    onSolid: palette.white,
    bg: palette.amber50,
    fg: palette.amber900,
    border: palette.amber700,
  },
  DISCARD: {
    solid: palette.red700,
    onSolid: palette.white,
    bg: palette.red50,
    fg: palette.red900,
    border: palette.red700,
  },
};

export const lightColors = {
  // Surfaces
  background: palette.grey50,
  surface: palette.white,
  surfaceMuted: palette.grey100,
  border: palette.grey200,
  // Input outlines need 3:1 against the surface (WCAG 1.4.11)
  borderStrong: palette.grey400,

  // Text
  textPrimary: palette.grey900,
  textSecondary: palette.grey700,
  textMuted: palette.grey600,
  placeholder: palette.grey600,

  // Brand / actions
  primary: palette.blue600,
  primaryPressed: palette.blue800,
  primarySoft: palette.blue50,
  onPrimary: palette.white,
  focus: palette.blue600,

  // Feedback
  danger: palette.red700,
  dangerText: palette.red900,
  dangerSoft: palette.red50,

  // Charts
  chartTrack: palette.grey100,
  chartBand: palette.blue100,
  chartLine: palette.blue600,
  chartGrid: palette.grey200,
  chartThreshold: palette.grey900,
  chartExcursion: palette.red700,

  decision,
};

/** Registered palettes. Add `dark` here when issue #32 is picked up. */
export const palettes = {
  light: lightColors,
};

/** The active palette. Static for now; a theme provider can replace this. */
export const colors = palettes.light;
