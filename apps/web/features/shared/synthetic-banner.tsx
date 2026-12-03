"use client";

import { useT } from "../../lib/i18n/locale-context";
import { shell } from "../../lib/i18n/translations";

/** On every screen: this build runs on synthetic data, shows proposals only, and is not connected. */
export function SyntheticModeBanner() {
  const t = useT();
  return (
    <div className="synthetic-banner" role="note">
      {t(shell.banner)}
    </div>
  );
}
