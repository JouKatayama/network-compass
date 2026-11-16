import type { Metadata } from "next";

import { SettingsView } from "../../features/settings/settings-view";

export const metadata: Metadata = {
  title: "設定 — Network Compass",
};

export default function SettingsPage() {
  return <SettingsView />;
}
