import React from 'react';
import { Pressable, Text, View, StyleSheet } from 'react-native';
import Icon from './Icon';
import { colors, radii, spacing, typography, touchTarget } from '../../theme';

const VARIANTS = {
  primary: {
    container: { backgroundColor: colors.primary, borderColor: colors.primary },
    pressed: { backgroundColor: colors.primaryPressed, borderColor: colors.primaryPressed },
    text: colors.onPrimary,
  },
  secondary: {
    container: { backgroundColor: colors.surface, borderColor: colors.primary },
    pressed: { backgroundColor: colors.primarySoft },
    text: colors.primary,
  },
  ghost: {
    container: { backgroundColor: 'transparent', borderColor: 'transparent' },
    pressed: { backgroundColor: colors.primarySoft },
    text: colors.primary,
  },
};

/**
 * Full-width-friendly button with a 48dp minimum touch target. The label
 * wraps instead of being cut off at large system font sizes.
 */
export default function Button({
  label,
  onPress,
  variant = 'primary',
  icon,
  disabled = false,
  accessibilityHint,
  style,
  testID,
}) {
  const v = VARIANTS[variant] || VARIANTS.primary;
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled}
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityHint={accessibilityHint}
      accessibilityState={{ disabled }}
      testID={testID}
      style={({ pressed }) => [
        styles.base,
        v.container,
        pressed && v.pressed,
        disabled && styles.disabled,
        style,
      ]}
    >
      <View style={styles.content}>
        {icon ? <Icon name={icon} size={20} color={v.text} /> : null}
        <Text style={[styles.label, { color: v.text }]}>{label}</Text>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: touchTarget,
    borderRadius: radii.md,
    borderWidth: 1.5,
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.md,
    justifyContent: 'center',
  },
  content: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.sm,
  },
  label: {
    ...typography.bodyStrong,
    textAlign: 'center',
    flexShrink: 1,
  },
  disabled: {
    opacity: 0.5,
  },
});
