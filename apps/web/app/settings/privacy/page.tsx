import type { Metadata } from "next";

import { PrivacyView } from "../../../features/settings/privacy-view";

export const metadata: Metadata = {
  title: "公開範囲と同意 — Network Compass",
};

export default function PrivacyPage() {
  return <PrivacyView />;
}
