import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { useTranslation } from '../i18n/useTranslation';
import { colors, decisionColors, radii, spacing, typography } from '../theme';

const pct = v => `${(v * 100).toFixed(1)}%`;
const clamp01 = v => Math.min(1, Math.max(0, Number.isFinite(v) ? v : 0));

/**
 * Horizontal bar showing the mean potency estimate, its 90% credible
 * interval and the vaccine's minimum potency threshold.
 * Built from plain Views (no charting library) so it works offline and
 * stretches to the card width.
 */
export default function PotencyChart({ posterior, threshold }) {
  const { t } = useTranslation();
  const mean = posterior.mean;
  const lo = posterior.ci90Lower;
  const hi = posterior.ci90Upper;

  // Same colour rule as before: green at/above threshold, amber within 10%.
  const barColor = mean >= threshold
    ? decisionColors('USE').solid
    : mean >= threshold * 0.9
      ? decisionColors('INVESTIGATE').solid
      : decisionColors('DISCARD').solid;

  const meanW = `${clamp01(mean) * 100}%`;
  const loL = `${clamp01(lo) * 100}%`;
  const ciW = `${Math.max(0, clamp01(hi) - clamp01(lo)) * 100}%`;
  const threshL = `${clamp01(threshold) * 100}%`;
  const threshPct = `${(threshold * 100).toFixed(0)}%`;

  const ciText = `${t('ci90')}: ${(lo * 100).toFixed(1)}–${pct(hi)}`;
  const a11yLabel = `${t('mean')}: ${pct(mean)}. ${ciText}. ${t('minPotencyLine')}: ${threshPct}`;

  return (
    <View style={styles.container} accessible accessibilityLabel={a11yLabel}>
      <View style={styles.headline}>
        <Text style={styles.value}>{pct(mean)}</Text>
        <Text style={styles.valueLabel}>{t('mean')}</Text>
      </View>
      <Text style={styles.ciText}>{ciText}</Text>

      <View style={styles.chart}>
        <View style={styles.track}>
          <View style={[styles.meanBar, { width: meanW, backgroundColor: barColor }]} />
        </View>
        {/* Threshold marker sits outside the track so it is not clipped */}
        <View style={[styles.threshLine, { left: threshL }]} />
        {/* 90% interval drawn as a bracket under the bar */}
        <View style={styles.ciRow}>
          <View style={[styles.ciBracket, { left: loL, width: ciW }]} />
        </View>
      </View>

      <View style={styles.scale}>
        <Text style={styles.scaleText}>0%</Text>
        <Text style={styles.scaleText}>100%</Text>
      </View>

      <View style={styles.legend}>
        <LegendItem swatch={[styles.swatchBar, { backgroundColor: barColor }]} label={t('mean')} />
        <LegendItem swatch={styles.swatchCi} label={t('ci90')} />
        <LegendItem swatch={styles.swatchThresh} label={`${t('minPotencyLine')} ${threshPct}`} />
      </View>
    </View>
  );
}

function LegendItem({ swatch, label }) {
  return (
    <View style={styles.legendItem}>
      <View style={swatch} />
      <Text style={styles.legendText}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { paddingVertical: spacing.xs },
  headline: { flexDirection: 'row', alignItems: 'baseline', flexWrap: 'wrap', gap: spacing.sm },
  value: { ...typography.title, fontSize: 28, lineHeight: 34, color: colors.textPrimary },
  valueLabel: { ...typography.label, color: colors.textSecondary },
  ciText: { ...typography.caption, color: colors.textMuted, marginTop: spacing.xxs },
  chart: { marginTop: spacing.lg, position: 'relative' },
  track: {
    height: 24,
    backgroundColor: colors.chartTrack,
    borderRadius: radii.pill,
    overflow: 'hidden',
  },
  meanBar: { position: 'absolute', top: 0, bottom: 0, left: 0, borderRadius: radii.pill },
  threshLine: {
    position: 'absolute',
    top: -4,
    height: 32,
    width: 3,
    marginLeft: -1.5,
    borderRadius: 2,
    backgroundColor: colors.chartThreshold,
  },
  ciRow: { height: 14, marginTop: spacing.xs, position: 'relative' },
  ciBracket: {
    position: 'absolute',
    top: 0,
    height: 8,
    borderLeftWidth: 2,
    borderRightWidth: 2,
    borderBottomWidth: 2,
    borderColor: colors.textSecondary,
  },
  scale: { flexDirection: 'row', justifyContent: 'space-between' },
  scaleText: { ...typography.caption, color: colors.textMuted },
  legend: { flexDirection: 'row', flexWrap: 'wrap', columnGap: spacing.lg, rowGap: spacing.xs, marginTop: spacing.md },
  legendItem: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs },
  legendText: { ...typography.caption, color: colors.textSecondary },
  swatchBar: { width: 14, height: 10, borderRadius: 3 },
  swatchCi: {
    width: 14,
    height: 7,
    borderLeftWidth: 2,
    borderRightWidth: 2,
    borderBottomWidth: 2,
    borderColor: colors.textSecondary,
  },
  swatchThresh: { width: 3, height: 14, borderRadius: 2, backgroundColor: colors.chartThreshold },
});
