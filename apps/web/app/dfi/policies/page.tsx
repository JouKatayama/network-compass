import type { Metadata } from "next";

import { PoliciesView } from "../../../features/dfi/policies-view";

export const metadata: Metadata = {
  title: "判断の規則と委任 — Network Compass",
};

export default function DfiPoliciesPage() {
  return <PoliciesView />;
}
