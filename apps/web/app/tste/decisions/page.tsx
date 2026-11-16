import { Suspense } from "react";

import { DecisionWorkspace } from "../../../features/tste/decision-workspace";

export default function TsteDecisionsPage() {
  return (
    <Suspense fallback={null}>
      <DecisionWorkspace />
    </Suspense>
  );
}
