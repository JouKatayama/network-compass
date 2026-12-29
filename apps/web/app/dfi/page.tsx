import { Suspense } from "react";

import { DfiWorkspace } from "../../features/dfi/dfi-workspace";

export default function DfiPage() {
  return (
    <Suspense fallback={null}>
      <DfiWorkspace />
    </Suspense>
  );
}
