/**
 * Spacing, radius, typography and sizing tokens.
 *
 * Font sizes are the size at the system's default font scale. React Native
 * scales them with the user's accessibility setting, so layouts built from
 * these tokens must never fix the height of a text container: use minHeight
 * and padding instead.
 */

/** 4-point spacing scale. */
export const spacing = {
  xxs: 2,
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 24,
  xxl: 32,
};

export const radii = {
  sm: 8,
  md: 12,
  lg: 16,
  pill: 999,
};

/** Minimum size of anything a finger has to hit (Material: 48dp). */
export const touchTarget = 48;

export const typography = {
  display: { fontSize: 30, lineHeight: 36, fontWeight: '800', letterSpacing: 0.5 },
  title: { fontSize: 22, lineHeight: 28, fontWeight: '700' },
  heading: { fontSize: 18, lineHeight: 24, fontWeight: '700' },
  body: { fontSize: 16, lineHeight: 22, fontWeight: '400' },
  bodyStrong: { fontSize: 16, lineHeight: 22, fontWeight: '600' },
  label: { fontSize: 15, lineHeight: 20, fontWeight: '600' },
  caption: { fontSize: 13, lineHeight: 18, fontWeight: '400' },
};

/** Soft card shadow (iOS shadow* props + Android elevation). */
export const elevation = {
  card: {
    shadowColor: '#14202B',
    shadowOpacity: 0.06,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 2 },
    elevation: 1,
  },
};
