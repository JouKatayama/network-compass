import type { Metadata } from "next";

import { AnalyticsView } from "../../../features/dfi/analytics-view";

export const metadata: Metadata = {
  title: "判断の流れの集計 — Network Compass",
};

export default function DfiAnalyticsPage() {
  return <AnalyticsView />;
}
