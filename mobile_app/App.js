import React, { useState } from 'react';
import { NavigationContainer, DefaultTheme } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { Pressable, Text, StyleSheet } from 'react-native';
import { StatusBar } from 'expo-status-bar';

import InputScreen from './src/screens/InputScreen';
import ProcessingScreen from './src/screens/ProcessingScreen';
import ResultsScreen from './src/screens/ResultsScreen';
import { LangContext, getStrings } from './src/i18n/useTranslation';
import { colors, radii, spacing, touchTarget } from './src/theme';

const Stack = createNativeStackNavigator();

const LANGUAGES = ['en', 'hi', 'ta', 'bn', 'te', 'kn', 'or'];
const NEXT_LANG_LABELS = { en: 'हिं', hi: 'தமி', ta: 'বাং', bn: 'తె', te: 'ಕನ್ನ', kn: 'ଓଡ଼ି', or: 'EN' };

// Navigation colours come from the same tokens as the screens.
const navTheme = {
  ...DefaultTheme,
  colors: {
    ...DefaultTheme.colors,
    primary: colors.primary,
    background: colors.background,
    card: colors.primary,
    text: colors.onPrimary,
    border: colors.primaryPressed,
  },
};

export default function App() {
  const [lang, setLang] = useState('en');
  const strings = getStrings(lang);

  const toggleLang = () => {
    setLang(current => {
      const idx = LANGUAGES.indexOf(current);
      return LANGUAGES[(idx + 1) % LANGUAGES.length];
    });
  };

  return (
    <LangContext.Provider value={{ lang, setLang }}>
      <StatusBar style="light" />
      <NavigationContainer theme={navTheme}>
        <Stack.Navigator
          initialRouteName="Input"
          screenOptions={{
            headerStyle: { backgroundColor: colors.primary },
            headerTintColor: colors.onPrimary,
            headerTitleStyle: { fontWeight: '700' },
            contentStyle: { backgroundColor: colors.background },
            headerRight: () => (
              <Pressable
                onPress={toggleLang}
                accessibilityRole="button"
                accessibilityLabel={strings.changeLanguage}
                hitSlop={4}
                style={({ pressed }) => [styles.langBtn, pressed && styles.langBtnPressed]}
              >
                <Text style={styles.langText} maxFontSizeMultiplier={1.4}>
                  {NEXT_LANG_LABELS[lang] || 'EN'}
                </Text>
              </Pressable>
            ),
          }}
        >
          <Stack.Screen name="Input" component={InputScreen} options={{ title: strings.appName }} />
          <Stack.Screen name="Processing" component={ProcessingScreen} options={{ title: strings.processingTitle, headerBackVisible: false }} />
          <Stack.Screen name="Results" component={ResultsScreen} options={{ title: strings.resultsTitle }} />
        </Stack.Navigator>
      </NavigationContainer>
    </LangContext.Provider>
  );
}

const styles = StyleSheet.create({
  langBtn: {
    minWidth: touchTarget,
    minHeight: touchTarget - 8,
    paddingHorizontal: spacing.md,
    borderRadius: radii.pill,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.6)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  langBtnPressed: {
    backgroundColor: colors.primaryPressed,
  },
  langText: {
    color: colors.onPrimary,
    fontWeight: '700',
    fontSize: 15,
  },
});
