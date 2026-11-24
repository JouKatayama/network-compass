"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";

// NC-DEBUG: module-level ping (fires when this JS module is executed by the browser)
if (typeof window !== "undefined") {
  fetch(`/api/nc-ping?phase=module-loaded&nextR=${encodeURIComponent(String((self as unknown as Record<string, unknown>).__next_r ?? "UNDEFINED"))}`).catch(() => {});
}

import { LocaleProvider } from "../lib/i18n/locale-context";

export function AppProviders({ children }: { children: ReactNode }) {
  // NC-DEBUG: fires when React mounts this component (hydration happened)
  useEffect(() => {
    fetch("/api/nc-ping?phase=component-mounted").catch(() => {});
  }, []);

  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            networkMode: "always",
            refetchOnWindowFocus: false,
            retry: 1,
            staleTime: 60_000,
          },
        },
      }),
  );

  return (
    <LocaleProvider>
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    </LocaleProvider>
  );
}
