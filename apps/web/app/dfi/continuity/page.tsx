import type { Metadata } from "next";

import { ContinuityView } from "../../../features/dfi/continuity-view";

export const metadata: Metadata = {
  title: "判断待ちの間の業務 — Network Compass",
};

export default function DfiContinuityPage() {
  return <ContinuityView />;
}
