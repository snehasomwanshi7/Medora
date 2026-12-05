import React, { createContext, useContext, useState, useCallback } from 'react';
import en from './locales/en.json';
import de from './locales/de.json';
import es from './locales/es.json';

const translations = { en, de, es };

const I18nContext = createContext(null);

export function I18nProvider({ children }) {
  const [language, setLanguage] = useState(() => {
    return localStorage.getItem('i18nextLng') || 'en';
  });

  const changeLanguage = useCallback((lang) => {
    if (translations[lang]) {
      setLanguage(lang);
      localStorage.setItem('i18nextLng', lang);
    }
  }, []);

  const t = useCallback((key, params) => {
    const dict = translations[language] || translations['en'];
    let result = dict[key] || translations['en'][key] || key;

    // Simple interpolation: replace {{varName}} with params.varName
    if (params && typeof result === 'string') {
      Object.keys(params).forEach((k) => {
        result = result.replace(new RegExp(`\\{\\{${k}\\}\\}`, 'g'), params[k]);
      });
    }

    return result;
  }, [language]);

  const value = {
    t,
    i18n: {
      language,
      changeLanguage,
    },
  };

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useTranslation() {
  const context = useContext(I18nContext);
  if (!context) {
    // Fallback for components rendered outside the provider
    const language = localStorage.getItem('i18nextLng') || 'en';
    const dict = translations[language] || translations['en'];
    return {
      t: (key, params) => {
        let result = dict[key] || translations['en'][key] || key;
        if (params && typeof result === 'string') {
          Object.keys(params).forEach((k) => {
            result = result.replace(new RegExp(`\\{\\{${k}\\}\\}`, 'g'), params[k]);
          });
        }
        return result;
      },
      i18n: {
        language,
        changeLanguage: (lang) => localStorage.setItem('i18nextLng', lang),
      },
    };
  }
  return context;
}

export default {
  I18nProvider,
  useTranslation,
};
