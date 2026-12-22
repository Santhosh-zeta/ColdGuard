import React, { useState } from 'react';
import { View, Text, StyleSheet } from 'react-native';
import Svg, { Polyline, Line, Circle, Rect } from 'react-native-svg';
import { useTranslation, formatString } from '../i18n/useTranslation';
import { colors, radii, spacing, typography } from '../theme';

const EXCURSION_THRESHOLD = 8.0;
const CHART_HEIGHT = 140;
const PAD = 6; // keeps dots on the edge inside the drawing area
// Above this many readings only excursion dots are drawn, so long logs stay fast.
const MAX_DOTS = 60;

function formatLocal(tsSeconds) {
  const d = new Date(tsSeconds * 1000);
  if (Number.isNaN(d.getTime())) return '';
  const p = n => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

export default function TemperatureTimeline({ timestamps, temperatures }) {
  const { t } = useTranslation();
  const [width, setWidth] = useState(300);

  if (!timestamps || timestamps.length < 2) return null;

  const dataMin = Math.min(...temperatures);
  const dataMax = Math.max(...temperatures);
  const minT = dataMin - 2;
  const maxT = dataMax + 2;
  const tRange = maxT - minT || 1;
  const t0 = timestamps[0];
  const span = timestamps[timestamps.length - 1] - t0 || 1;

  const innerW = Math.max(1, width - PAD * 2);
  const innerH = CHART_HEIGHT - PAD * 2;
  const x = ts => PAD + ((ts - t0) / span) * innerW;
  const y = temp => PAD + innerH - ((temp - minT) / tRange) * innerH;

  const points = timestamps.map((ts, i) => ({
    x: x(ts),
    y: y(temperatures[i]),
    excursion: temperatures[i] > EXCURSION_THRESHOLD,
  }));
  const excursions = points.filter(p => p.excursion).length;
  const dots = points.length <= MAX_DOTS ? points : points.filter(p => p.excursion);
  const threshY = y(EXCURSION_THRESHOLD);
  // Frozen-stored vaccines (e.g. OPV at -20 °C) may never come near 8 °C.
  const showThreshold = EXCURSION_THRESHOLD > minT && EXCURSION_THRESHOLD < maxT;
  const zoneHeight = EXCURSION_THRESHOLD >= maxT ? 0 : Math.max(0, threshY);

  const readingsText = formatString(t('readingsCount'), { count: temperatures.length });
  const rangeText = `${dataMin.toFixed(1)}–${dataMax.toFixed(1)}°C`;
  const a11yLabel = `${t('temperatureHistory')}: ${readingsText}, ${rangeText}. ${t('timelineExcursion')}: ${excursions}`;

  return (
    <View style={styles.container} accessible accessibilityLabel={a11yLabel}>
      <View
        style={styles.chart}
        onLayout={e => setWidth(Math.round(e.nativeEvent.layout.width))}
      >
        <Svg width={width} height={CHART_HEIGHT}>
          {/* Excursion zone above 8 °C */}
          {zoneHeight > 0 ? (
            <Rect x={0} y={0} width={width} height={zoneHeight} fill={colors.dangerSoft} />
          ) : null}
          {showThreshold ? (
            <Line
              x1={0}
              x2={width}
              y1={threshY}
              y2={threshY}
              stroke={colors.chartExcursion}
              strokeWidth={1.5}
              strokeDasharray="6 4"
            />
          ) : null}
          <Polyline
            points={points.map(p => `${p.x},${p.y}`).join(' ')}
            fill="none"
            stroke={colors.chartLine}
            strokeWidth={2}
            strokeLinejoin="round"
            strokeLinecap="round"
          />
          {dots.map((p, i) => (
            <Circle
              key={i}
              cx={p.x}
              cy={p.y}
              r={p.excursion ? 4 : 3}
              fill={p.excursion ? colors.chartExcursion : colors.chartLine}
              stroke={colors.surface}
              strokeWidth={1}
            />
          ))}
        </Svg>
      </View>

      <View style={styles.axis}>
        <Text style={styles.axisText}>{formatLocal(t0)}</Text>
        <Text style={styles.axisText}>{formatLocal(timestamps[timestamps.length - 1])}</Text>
      </View>

      <View style={styles.legend}>
        <View style={styles.legendItem}>
          <View style={[styles.legendDot, { backgroundColor: colors.chartLine }]} />
          <Text style={styles.legendText}>{t('timelineNormal')}</Text>
        </View>
        <View style={styles.legendItem}>
          <View style={[styles.legendDot, { backgroundColor: colors.chartExcursion }]} />
          <Text style={styles.legendText}>{t('timelineExcursion')}</Text>
        </View>
      </View>

      <Text style={styles.range}>
        {readingsText} · {rangeText}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { paddingVertical: spacing.xs },
  chart: {
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.md,
    overflow: 'hidden',
  },
  axis: { flexDirection: 'row', justifyContent: 'space-between', flexWrap: 'wrap', marginTop: spacing.xs },
  axisText: { ...typography.caption, color: colors.textMuted },
  legend: { flexDirection: 'row', flexWrap: 'wrap', columnGap: spacing.lg, rowGap: spacing.xs, marginTop: spacing.sm },
  legendItem: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs },
  legendDot: { width: 10, height: 10, borderRadius: 5 },
  legendText: { ...typography.caption, color: colors.textSecondary },
  range: { ...typography.caption, color: colors.textMuted, marginTop: spacing.xs },
});
