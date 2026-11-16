"use client";

import { useRouter } from "next/navigation";
import { useEffect, useSyncExternalStore } from "react";

import {
  getTsteRole,
  subscribeTsteIdentity,
  type TsteRole,
} from "../../lib/api/tste";
import { homeFor } from "../../features/tste/tste-nav";

/** Each role lands on the first screen it can use. */
export default function TsteIndexPage() {
  const router = useRouter();
  const role = useSyncExternalStore(
    subscribeTsteIdentity,
    getTsteRole,
    () => "pl" as TsteRole,
  );
  useEffect(() => {
    router.replace(homeFor(role));
  }, [role, router]);
  return null;
}
