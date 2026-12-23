import React, { useEffect, useState } from 'react';
import { View, Text, StyleSheet, ActivityIndicator } from 'react-native';
import { VACCINE_DB, monteCarloSamples, computePosteriorSummary, makeDecision } from '../engine/arrhenius';
import { useTranslation, formatString } from '../i18n/useTranslation';
import Card from '../components/ui/Card';
import Button from '../components/ui/Button';
import Icon from '../components/ui/Icon';
import { colors, radii, spacing, typography } from '../theme';

const STEPS = ['stepArrhenius', 'stepMonteCarlo', 'stepDecision'];

export default function ProcessingScreen({ route, navigation }) {
  const { vaccine, timestamps, temperatures } = route.params;
  const { t } = useTranslation();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    // Defer the work so the loading state renders first
    const timer = setTimeout(() => {
      try {
        const samples = monteCarloSamples(timestamps, temperatures, vaccine, 1000);
        const posterior = computePosteriorSummary(samples, VACCINE_DB[vaccine].minPotencyThreshold);
        const decision = makeDecision(posterior, vaccine);
        navigation.replace('Results', { vaccine, timestamps, temperatures, posterior, decision, samples });
      } catch (e) {
        setFailed(true);
      }
    }, 50);
    return () => clearTimeout(timer);
  }, []);

  const vaccineName = t('vaccines')?.[vaccine] || VACCINE_DB[vaccine]?.name || vaccine;
  const context = `${vaccineName} · ${formatString(t('readingsCount'), { count: temperatures.length })}`;

  if (failed) {
    return (
      <View style={styles.screen}>
        <Card style={styles.card}>
          <View
            style={styles.center}
            accessible
            accessibilityRole="alert"
            accessibilityLiveRegion="assertive"
            accessibilityLabel={`${t('error')}. ${t('errorGeneric')}`}
          >
            <View style={[styles.iconDisc, { backgroundColor: colors.dangerSoft }]}>
              <Icon name="alert" size={32} color={colors.dangerText} strokeWidth={2.75} />
            </View>
            <Text style={styles.title}>{t('error')}</Text>
            <Text style={styles.subtitle}>{t('errorGeneric')}</Text>
            <Text style={styles.context}>{context}</Text>
          </View>
          <Button
            label={t('backToReadings')}
            icon="arrowLeft"
            onPress={() => navigation.goBack()}
            style={styles.backBtn}
          />
        </Card>
      </View>
    );
  }

  return (
    <View style={styles.screen}>
      <Card style={styles.card}>
        <View
          style={styles.center}
          accessible
          accessibilityRole="progressbar"
          accessibilityState={{ busy: true }}
          accessibilityLabel={`${t('analyzing')} ${context}`}
        >
          <ActivityIndicator size="large" color={colors.primary} style={styles.spinner} />
          <Text style={styles.title}>{t('analyzing')}</Text>
          <Text style={styles.context}>{context}</Text>
          <Text style={styles.subtitle}>{t('runningMonteCarlo')}</Text>
        </View>

        <View style={styles.steps} importantForAccessibility="no-hide-descendants">
          {STEPS.map((key, i) => (
            <View key={key} style={styles.stepRow}>
              <View style={styles.stepBadge}>
                <Text style={styles.stepBadgeText} maxFontSizeMultiplier={1.6}>{i + 1}</Text>
              </View>
              <Text style={styles.stepText}>{t(key)}</Text>
            </View>
          ))}
        </View>
      </Card>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    justifyContent: 'center',
    padding: spacing.lg,
    backgroundColor: colors.background,
  },
  card: {
    paddingVertical: spacing.xl,
  },
  center: {
    alignItems: 'center',
  },
  spinner: {
    marginBottom: spacing.lg,
  },
  iconDisc: {
    width: 64,
    height: 64,
    borderRadius: radii.pill,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.lg,
  },
  title: {
    ...typography.title,
    color: colors.textPrimary,
    textAlign: 'center',
  },
  context: {
    ...typography.label,
    color: colors.primary,
    textAlign: 'center',
    marginTop: spacing.xs,
  },
  subtitle: {
    ...typography.body,
    color: colors.textSecondary,
    textAlign: 'center',
    marginTop: spacing.sm,
  },
  steps: {
    marginTop: spacing.xl,
    paddingTop: spacing.lg,
    borderTopWidth: 1,
    borderTopColor: colors.border,
    gap: spacing.md,
  },
  stepRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
  },
  stepBadge: {
    minWidth: 28,
    minHeight: 28,
    borderRadius: radii.pill,
    backgroundColor: colors.primarySoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepBadgeText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.primary,
  },
  stepText: {
    ...typography.body,
    color: colors.textSecondary,
    flex: 1,
  },
  backBtn: {
    marginTop: spacing.xl,
  },
});
