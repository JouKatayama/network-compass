"use client";

import {
  createContext,
  useContext,
  useState,
  useEffect,
  type ReactNode,
} from "react";

export type Locale = "ja" | "en";
export type T = { ja: string; en: string };

interface LocaleCtx {
  locale: Locale;
  toggle: () => void;
}

const LocaleContext = createContext<LocaleCtx>({
  locale: "ja",
  toggle: () => {},
});

export function LocaleProvider({ children }: { children: ReactNode }) {
  const [locale, setLocale] = useState<Locale>("ja");

  useEffect(() => {
    try {
      const saved = localStorage.getItem("nc-locale");
      if (saved === "en") setLocale("en");
    } catch {
      // ignore — SSR or privacy mode
    }
  }, []);

  const toggle = () => {
    const next: Locale = locale === "ja" ? "en" : "ja";
    setLocale(next);
    try {
      localStorage.setItem("nc-locale", next);
    } catch {
      // ignore
    }
  };

  return (
    <LocaleContext.Provider value={{ locale, toggle }}>
      {children}
    </LocaleContext.Provider>
  );
}

export function useLocale(): LocaleCtx {
  return useContext(LocaleContext);
}

/** Translate a bilingual string pair to the current locale. */
export function useT(): (t: T) => string {
  const { locale } = useLocale();
  return (t: T) => t[locale];
}
