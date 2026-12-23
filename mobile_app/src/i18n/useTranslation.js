import React, { useContext, createContext } from 'react';
import en from './en';
import hi from './hi';
import ta from './ta';
import bn from './bn';
import te from './te';
import kn from './kn';
import or from './or';

export const LangContext = createContext({ lang: 'en', setLang: () => {} });

const TRANSLATIONS = { en, hi, ta, bn, te, kn, or };

// Non-hook lookup for code that renders outside LangContext.Provider (e.g. App.js).
export function getStrings(lang) {
  return TRANSLATIONS[lang] || TRANSLATIONS.en;
}

export function useTranslation() {
  const { lang } = useContext(LangContext);
  const strings = getStrings(lang);

  function t(key) {
    return strings[key] ?? key;
  }

  return { t, lang };
}

/**
 * Fill `{name}` placeholders in a translated string:
 *   formatString(t('readingsCount'), { count: 12 }) -> "12 readings"
 * Unknown placeholders are left as they are so a missing value is visible.
 */
export function formatString(template, values = {}) {
  if (typeof template !== 'string') return template;
  return template.replace(/\{(\w+)\}/g, (match, name) =>
    Object.prototype.hasOwnProperty.call(values, name) ? String(values[name]) : match
  );
}
