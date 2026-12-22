import React, { useRef, useState } from 'react';
import {
  View, Text, StyleSheet, ScrollView, TextInput, Alert,
} from 'react-native';
import { CameraView, useCameraPermissions } from 'expo-camera';
import { Picker } from '@react-native-picker/picker';
import { useTranslation, formatString } from '../i18n/useTranslation';
import { VACCINE_DB } from '../engine/arrhenius';
import {
  parseLoggerQr, readingsToRows, QrPayloadError, MIN_TEMP_C, MAX_TEMP_C,
} from '../engine/qrPayload';
import Card from '../components/ui/Card';
import Button from '../components/ui/Button';
import StepHeader from '../components/ui/StepHeader';
import Icon from '../components/ui/Icon';
import { colors, radii, spacing, typography, touchTarget } from '../theme';

const VACCINES = Object.keys(VACCINE_DB);

// QR error code -> translated message key (codes come from engine/qrPayload.js)
const QR_ERROR_MESSAGES = {
  empty: 'qrUnrecognisedMessage',
  unrecognised: 'qrUnrecognisedMessage',
  tooFewReadings: 'needTwoReadings',
  temperatureOutOfRange: 'invalidTempError',
};

export default function InputScreen({ navigation }) {
  const { t } = useTranslation();

  const [vaccine, setVaccine] = useState('DPT');
  const [rows, setRows] = useState([
    { time: '', temp: '' },
    { time: '', temp: '' },
  ]);
  const [formError, setFormError] = useState(null);

  const [loggerId, setLoggerId] = useState('');
  const [scannerVisible, setScannerVisible] = useState(false);
  const [permission, requestPermission] = useCameraPermissions();
  const lastScanRef = useRef(0);

  const addRow = () => {
    setRows(r => [...r, { time: '', temp: '' }]);
  };

  const openScanner = async () => {
    if (!permission?.granted) {
      const result = await requestPermission();

      if (!result.granted) {
        Alert.alert(t('cameraPermissionTitle'), t('cameraPermissionMessage'));
        return;
      }
    }

    setScannerVisible(true);
  };

  const handleBarcodeScanned = ({ data }) => {
    // The camera fires continuously while a code is in view: ignore repeats
    // for a moment so an invalid code shows one alert, not dozens.
    const now = Date.now();
    if (now - lastScanRef.current < 2000) return;
    lastScanRef.current = now;

    let parsed;
    try {
      parsed = parseLoggerQr(data);
    } catch (e) {
      if (e instanceof QrPayloadError) {
        const unrecognised = e.code === 'unrecognised' || e.code === 'empty';
        Alert.alert(
          t(unrecognised ? 'qrUnrecognisedTitle' : 'qrInvalidTitle'),
          t(QR_ERROR_MESSAGES[e.code] || 'qrInvalidMessage')
        );
        return;
      }
      throw e;
    }

    if (parsed.loggerId) setLoggerId(parsed.loggerId);
    if (parsed.readings) {
      setRows(readingsToRows(parsed.readings));
      setFormError(null);
      Alert.alert(
        t('qrImportedTitle'),
        formatString(t('qrImportedMessage'), { count: parsed.readings.length })
      );
    }
    setScannerVisible(false);
  };

  const updateRow = (idx, field, value) => {
    setFormError(null);
    setRows(prev => {
      const next = [...prev];
      next[idx] = { ...next[idx], [field]: value };
      return next;
    });
  };

  const analyze = async () => {
    const valid = rows.filter(r => r.time.trim() && r.temp.trim());

    if (valid.length < 2) {
      setFormError(t('needTwoReadings'));
      return;
    }

    const timestamps = valid.map(
      r => new Date(r.time).getTime() / 1000
    );

    // Number() rejects trailing junk such as "5abc" that parseFloat accepts;
    // a decimal comma ("5,2") is accepted.
    const temperatures = valid.map(
      r => Number(r.temp.trim().replace(',', '.'))
    );

    if (timestamps.some(isNaN) || temperatures.some(isNaN)) {
      setFormError(t('invalidData'));
      return;
    }
    if (temperatures.some(v => v < MIN_TEMP_C || v > MAX_TEMP_C)) {
      setFormError(t('invalidTempError'));
      return;
    }
    if (timestamps.some((v, i) => i > 0 && v <= timestamps[i - 1])) {
      setFormError(t('invalidData'));
      return;
    }

    setFormError(null);
    navigation.navigate('Processing', {
      vaccine,
      timestamps,
      temperatures,
    });
  };

  return (
    <ScrollView
      style={styles.screen}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
    >
      <Text style={styles.title} accessibilityRole="header">
        {t('inputTitle')}
      </Text>
      <Text style={styles.subtitle}>{t('appTagline')}</Text>

      {/* Step 1 – Logger */}
      <Card>
        <StepHeader step={1} title={t('stepLogger')} hint={t('scanHint')} />

        <Text style={styles.label} nativeID="loggerIdLabel">
          {t('loggerId')}
        </Text>
        <TextInput
          style={styles.input}
          placeholder={t('loggerIdPlaceholder')}
          placeholderTextColor={colors.placeholder}
          value={loggerId}
          onChangeText={setLoggerId}
          autoCapitalize="none"
          autoCorrect={false}
          accessibilityLabel={t('loggerId')}
          accessibilityLabelledBy="loggerIdLabel"
        />

        {scannerVisible ? (
          <View style={styles.scannerContainer}>
            <CameraView
              style={styles.camera}
              facing="back"
              barcodeScannerSettings={{
                barcodeTypes: ['qr', 'dataMatrix'],
              }}
              onBarcodeScanned={handleBarcodeScanned}
            />
            <Button
              label={t('cancel')}
              variant="secondary"
              icon="close"
              onPress={() => setScannerVisible(false)}
              style={styles.scannerCancel}
            />
          </View>
        ) : (
          <Button
            label={t('scanLogger')}
            variant="secondary"
            icon="scan"
            onPress={openScanner}
            style={styles.scanBtn}
          />
        )}
      </Card>

      {/* Step 2 – Vaccine */}
      <Card>
        <StepHeader step={2} title={t('vaccineType')} />
        <View style={styles.pickerWrapper}>
          <Picker
            selectedValue={vaccine}
            onValueChange={setVaccine}
            style={styles.picker}
            accessibilityLabel={t('vaccineType')}
          >
            {VACCINES.map(v => (
              <Picker.Item
                key={v}
                label={t('vaccines')?.[v] || VACCINE_DB[v].name}
                value={v}
              />
            ))}
          </Picker>
        </View>
      </Card>

      {/* Step 3 – Temperature log */}
      <Card>
        <StepHeader step={3} title={t('temperatureLog')} hint={t('formatHint')} />

        <View style={styles.columnHeaders} importantForAccessibility="no-hide-descendants">
          <Text style={[styles.columnHeader, styles.indexCol]}>#</Text>
          <Text style={[styles.columnHeader, styles.timeCol]}>{t('timestampLabel')}</Text>
          <Text style={[styles.columnHeader, styles.tempCol]}>°C</Text>
        </View>

        {rows.map((row, idx) => (
          <View key={idx} style={styles.row}>
            <Text style={[styles.rowIndex, styles.indexCol]}>{idx + 1}</Text>
            <TextInput
              style={[styles.input, styles.timeCol]}
              placeholder="2024-09-01T08:00:00"
              placeholderTextColor={colors.placeholder}
              value={row.time}
              autoCapitalize="none"
              autoCorrect={false}
              accessibilityLabel={`${t('timestampLabel')} ${idx + 1}`}
              onChangeText={v => updateRow(idx, 'time', v)}
            />
            <TextInput
              style={[styles.input, styles.tempCol]}
              placeholder="°C"
              placeholderTextColor={colors.placeholder}
              value={row.temp}
              keyboardType="decimal-pad"
              accessibilityLabel={`${t('temperatureC')} ${idx + 1}`}
              onChangeText={v => updateRow(idx, 'temp', v)}
            />
          </View>
        ))}

        <Button
          label={t('addRow')}
          variant="ghost"
          icon="plus"
          onPress={addRow}
          style={styles.addBtn}
        />
      </Card>

      {formError ? (
        <View
          style={styles.errorBox}
          accessibilityRole="alert"
          accessibilityLiveRegion="assertive"
        >
          <Icon name="alert" size={22} color={colors.dangerText} />
          <View style={styles.errorTextWrap}>
            <Text style={styles.errorTitle}>{t('error')}</Text>
            <Text style={styles.errorText}>{formError}</Text>
          </View>
        </View>
      ) : null}

      <Button label={t('analyze')} onPress={analyze} style={styles.analyzeBtn} />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: colors.background,
  },
  content: {
    padding: spacing.lg,
    paddingBottom: spacing.xxl,
  },
  title: {
    ...typography.title,
    color: colors.textPrimary,
  },
  subtitle: {
    ...typography.body,
    color: colors.textSecondary,
    marginTop: spacing.xxs,
    marginBottom: spacing.lg,
  },
  label: {
    ...typography.label,
    color: colors.textSecondary,
    marginBottom: spacing.xs,
  },
  input: {
    minHeight: touchTarget,
    backgroundColor: colors.surface,
    borderRadius: radii.sm,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    color: colors.textPrimary,
    ...typography.body,
  },
  scanBtn: {
    marginTop: spacing.md,
  },
  scannerContainer: {
    marginTop: spacing.md,
    borderRadius: radii.md,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: colors.border,
  },
  camera: {
    height: 320,
  },
  scannerCancel: {
    borderRadius: 0,
    borderWidth: 0,
    borderTopWidth: 1,
  },
  pickerWrapper: {
    minHeight: touchTarget + 4,
    justifyContent: 'center',
    backgroundColor: colors.surface,
    borderRadius: radii.sm,
    borderWidth: 1,
    borderColor: colors.borderStrong,
  },
  picker: {
    minHeight: touchTarget + 4,
    color: colors.textPrimary,
  },
  columnHeaders: {
    flexDirection: 'row',
    gap: spacing.sm,
    marginBottom: spacing.xs,
  },
  columnHeader: {
    ...typography.caption,
    fontWeight: '600',
    color: colors.textMuted,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    marginBottom: spacing.sm,
  },
  rowIndex: {
    ...typography.label,
    color: colors.textMuted,
    textAlign: 'center',
  },
  indexCol: {
    width: 24,
    textAlign: 'center',
  },
  timeCol: {
    flex: 3,
  },
  tempCol: {
    flex: 1.4,
  },
  addBtn: {
    marginTop: spacing.xs,
    alignSelf: 'flex-start',
  },
  errorBox: {
    flexDirection: 'row',
    gap: spacing.md,
    alignItems: 'flex-start',
    backgroundColor: colors.dangerSoft,
    borderColor: colors.danger,
    borderWidth: 1,
    borderRadius: radii.md,
    padding: spacing.md,
    marginBottom: spacing.md,
  },
  errorTextWrap: {
    flex: 1,
  },
  errorTitle: {
    ...typography.bodyStrong,
    color: colors.dangerText,
  },
  errorText: {
    ...typography.body,
    color: colors.dangerText,
    marginTop: spacing.xxs,
  },
  analyzeBtn: {
    marginTop: spacing.xs,
    minHeight: 56,
  },
});
