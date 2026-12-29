import { Suspense } from "react";

import { NetworkScreen } from "../../features/network/network-screen";

export default function NetworkPage() {
  return (
    <Suspense fallback={null}>
      <NetworkScreen />
    </Suspense>
  );
}
