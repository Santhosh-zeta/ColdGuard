import React from "react";
import { View, Text, StyleSheet } from "react-native";
import { useTranslation } from "../i18n/useTranslation";
import Icon from "./ui/Icon";
import { decisionColors, radii, spacing, typography } from "../theme";

// The decision is never shown by colour alone: icon + word + colour.
const ICONS = {
  USE: "check",
  INVESTIGATE: "alert",
  DISCARD: "close",
};

/**
 * DecisionBanner
 *
 * Props:
 *   decision    {string|object} "USE" | "INVESTIGATE" | "DISCARD" or { decision, confidence, explanation }
 *   message     {string}        Short explanation text
 *   confidence  {number}        0–1
 *   posterior   {object}        Optional posterior summary
 *   vaccineName {string}        Optional vaccine name shown under the decision
 */
export default function DecisionBanner({ decision, message, confidence, posterior, vaccineName }) {
  const { t } = useTranslation();

  const decKey = (typeof decision === "object" && decision !== null)
    ? decision.decision
    : decision;
  const normalizedKey = ICONS[(decKey || "").toUpperCase()]
    ? decKey.toUpperCase()
    : "INVESTIGATE";
  const palette = decisionColors(normalizedKey);

  const confVal = confidence !== undefined
    ? confidence
    : (typeof decision === "object" && decision !== null
        ? decision.confidence
        : (posterior
            ? (posterior.probAboveThreshold ?? posterior.prob_above_threshold
                ?? posterior.probAbove80 ?? posterior.prob_above_80pct)
            : undefined));

  const displayDecision = t(normalizedKey.toLowerCase()) || normalizedKey;
  const displayMsg = message || (typeof decision === "object" && decision !== null
    ? decision.explanation
    : t(`${normalizedKey.toLowerCase()}Message`));
  const confText = confVal !== undefined
    ? `${t("confidence")}: ${(confVal * 100).toFixed(0)}%`
    : null;

  const a11yLabel = [displayDecision, vaccineName, confText, displayMsg]
    .filter(Boolean)
    .join(". ");

  return (
    <View
      style={[styles.container, { backgroundColor: palette.bg, borderColor: palette.border }]}
      accessible
      accessibilityRole="summary"
      accessibilityLabel={a11yLabel}
      accessibilityLiveRegion="polite"
      testID="decision-banner"
    >
      <View style={styles.header}>
        <View style={[styles.iconDisc, { backgroundColor: palette.solid }]}>
          <Icon name={ICONS[normalizedKey]} size={32} color={palette.onSolid} strokeWidth={2.75} />
        </View>
        <View style={styles.headerText}>
          <Text style={[styles.decision, { color: palette.fg }]}>{displayDecision}</Text>
          {vaccineName ? (
            <Text style={[styles.vaccine, { color: palette.fg }]}>{vaccineName}</Text>
          ) : null}
        </View>
      </View>

      {confText ? (
        <View style={[styles.confidencePill, { borderColor: palette.border }]}>
          <Text style={[styles.confidence, { color: palette.fg }]}>{confText}</Text>
        </View>
      ) : null}

      {displayMsg ? (
        <Text style={[styles.message, { color: palette.fg }]}>{displayMsg}</Text>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    borderWidth: 2,
    borderRadius: radii.lg,
    padding: spacing.lg,
    marginBottom: spacing.md,
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.md,
  },
  iconDisc: {
    width: 56,
    height: 56,
    borderRadius: radii.pill,
    alignItems: "center",
    justifyContent: "center",
  },
  headerText: {
    flex: 1,
  },
  decision: {
    ...typography.display,
  },
  vaccine: {
    ...typography.label,
    marginTop: spacing.xxs,
  },
  confidencePill: {
    alignSelf: "flex-start",
    borderWidth: 1,
    borderRadius: radii.pill,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.xs,
    marginTop: spacing.md,
  },
  confidence: {
    ...typography.bodyStrong,
  },
  message: {
    ...typography.body,
    marginTop: spacing.md,
  },
});
