import React from 'react';
import Svg, { Path, Circle } from 'react-native-svg';

/**
 * Small offline line-icon set drawn with react-native-svg (already a
 * dependency), so no icon font has to load before the decision is readable.
 * Icons are decorative: the word next to them carries the meaning, so they
 * are hidden from screen readers.
 */
const PATHS = {
  check: ['M5 12.5l4.5 4.5L19 7.5'],
  alert: ['M12 6.5v7'],
  close: ['M7 7l10 10', 'M17 7L7 17'],
  plus: ['M12 5v14', 'M5 12h14'],
  scan: ['M4 9V5h4', 'M16 5h4v4', 'M20 15v4h-4', 'M8 19H4v-4', 'M7 12h10'],
  arrowLeft: ['M19 12H5', 'M11 6l-6 6 6 6'],
  refresh: ['M19.5 12a7.5 7.5 0 1 1-2.2-5.3', 'M19.5 4.5v4h-4'],
};

// Icons that need a filled dot (e.g. the point of the exclamation mark)
const DOTS = {
  alert: [{ cx: 12, cy: 17.5, r: 1.4 }],
};

export const ICON_NAMES = Object.keys(PATHS);

export default function Icon({ name, size = 24, color = '#000', strokeWidth = 2.25 }) {
  const paths = PATHS[name];
  if (!paths) return null;
  return (
    <Svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      accessible={false}
      importantForAccessibility="no-hide-descendants"
    >
      {paths.map(d => (
        <Path
          key={d}
          d={d}
          stroke={color}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeLinejoin="round"
          fill="none"
        />
      ))}
      {(DOTS[name] || []).map(dot => (
        <Circle key={`${dot.cx}-${dot.cy}`} {...dot} fill={color} />
      ))}
    </Svg>
  );
}
