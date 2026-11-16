import type { Metadata } from "next";

import { ScoutView } from "../../features/scout/scout-view";

export const metadata: Metadata = {
  title: "スカウト — Network Compass",
};

export default function ScoutPage() {
  return <ScoutView />;
}
