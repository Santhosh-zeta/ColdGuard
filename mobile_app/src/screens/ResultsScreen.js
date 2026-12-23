import React from 'react';
import { View, Text, StyleSheet, ScrollView } from 'react-native';
import DecisionBanner from '../components/DecisionBanner';
import PotencyChart from '../components/PotencyChart';
import TemperatureTimeline from '../components/TemperatureTimeline';
import Card from '../components/ui/Card';
import Button from '../components/ui/Button';
import { useTranslation } from '../i18n/useTranslation';
import { VACCINE_DB } from '../engine/arrhenius';
import { colors, spacing, typography } from '../theme';

export default function ResultsScreen({ route, navigation }) {
  const { vaccine, timestamps, temperatures, posterior, decision } = route.params;
  const { t } = useTranslation();
  const params = VACCINE_DB[vaccine];
  const threshPct = (params.minPotencyThreshold * 100).toFixed(0);
  const probAboveThreshold = posterior.probAboveThreshold ?? decision.confidence;
  const vaccineName = t('vaccines')?.[vaccine] || params.name;

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.content}>
      <DecisionBanner decision={decision} posterior={posterior} vaccineName={vaccineName} />

      <Card title={t('potencyEstimate')}>
        <PotencyChart posterior={posterior} threshold={params.minPotencyThreshold} />
        <Text style={styles.explanation}>{decision.explanation}</Text>
      </Card>

      <Card title={t('temperatureHistory')}>
        <TemperatureTimeline timestamps={timestamps} temperatures={temperatures} />
      </Card>

      <Card title={t('details')}>
        <DetailRow label={t('vaccine')} value={vaccineName} />
        <DetailRow label={t('mean')} value={`${(posterior.mean * 100).toFixed(1)}%`} />
        <DetailRow label={t('ci90')} value={`${(posterior.ci90Lower * 100).toFixed(1)}% – ${(posterior.ci90Upper * 100).toFixed(1)}%`} />
        <DetailRow
          label={`${t('probAboveThreshold')} (≥${threshPct}%)`}
          value={`${(probAboveThreshold * 100).toFixed(0)}%`}
          last
        />
      </Card>

      <Button
        label={t('analyzeAnother')}
        icon="refresh"
        onPress={() => navigation.navigate('Input')}
        style={styles.retryBtn}
      />
    </ScrollView>
  );
}

function DetailRow({ label, value, last = false }) {
  return (
    <View
      style={[styles.detailRow, last && styles.detailRowLast]}
      accessible
      accessibilityLabel={`${label}: ${value}`}
    >
      <Text style={styles.detailLabel}>{label}</Text>
      <Text style={styles.detailValue}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.background },
  content: { padding: spacing.lg, paddingBottom: spacing.xxl },
  explanation: {
    ...typography.body,
    color: colors.textSecondary,
    marginTop: spacing.lg,
    paddingTop: spacing.md,
    borderTopWidth: 1,
    borderTopColor: colors.border,
  },
  // Wraps to two lines at large font sizes instead of squeezing the value
  detailRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    alignItems: 'baseline',
    columnGap: spacing.md,
    rowGap: spacing.xxs,
    paddingVertical: spacing.md,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
  },
  detailRowLast: { borderBottomWidth: 0, paddingBottom: 0 },
  detailLabel: { ...typography.body, color: colors.textSecondary, flexShrink: 1 },
  detailValue: { ...typography.bodyStrong, color: colors.textPrimary, marginLeft: 'auto', textAlign: 'right' },
  retryBtn: { marginTop: spacing.xs },
});
