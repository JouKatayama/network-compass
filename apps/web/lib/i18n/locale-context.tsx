"use client";

import { createContext, useContext, useState, type ReactNode } from "react";

import { useStorageItem } from "../browser-storage";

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
  // Japanese on the server and while hydrating; the saved choice applies right after.
  // A choice made in this tab wins even if storage is blocked.
  const saved = useStorageItem("local", "nc-locale");
  const [chosen, setChosen] = useState<Locale | null>(null);
  const locale: Locale = chosen ?? (saved === "en" ? "en" : "ja");

  const toggle = () => {
    const next: Locale = locale === "ja" ? "en" : "ja";
    setChosen(next);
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
