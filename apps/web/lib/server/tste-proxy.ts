import { NextResponse } from "next/server";

import { proxyNetworkCompassApi } from "./api-proxy";

// Demo-grade role switch (MVP0). SSO replaces this in MVP2.
const FORWARDED = ["x-tste-role", "x-tste-actor"] as const;

export function tsteHeaders(request: Request): Record<string, string> {
  const headers: Record<string, string> = {};
  for (const name of FORWARDED) {
    const value = request.headers.get(name);
    if (value) headers[name] = value;
  }
  return headers;
}

export function proxyTste(
  request: Request,
  path: string,
  init?: RequestInit,
): Promise<NextResponse> {
  return proxyNetworkCompassApi(path, {
    ...init,
    headers: { ...tsteHeaders(request), ...(init?.headers as Record<string, string>) },
  });
}
