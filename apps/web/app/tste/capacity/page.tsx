import { Suspense } from "react";

import { CapacityView } from "../../../features/tste/capacity-view";

export default function TsteCapacityPage() {
  return (
    <Suspense fallback={null}>
      <CapacityView />
    </Suspense>
  );
}
