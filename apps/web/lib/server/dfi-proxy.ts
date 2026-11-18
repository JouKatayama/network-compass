import { NextResponse } from "next/server";

import { proxyNetworkCompassApi } from "./api-proxy";

// Demo-grade role claim (ADR-016 is not decided). It is forwarded, never trusted here.
const FORWARDED = ["x-dfi-role", "x-dfi-actor"] as const;

export function dfiHeaders(request: Request): Record<string, string> {
  const headers: Record<string, string> = {};
  for (const name of FORWARDED) {
    const value = request.headers.get(name);
    if (value) headers[name] = value;
  }
  return headers;
}

export function proxyDfi(
  request: Request,
  path: string,
  init?: RequestInit,
): Promise<NextResponse> {
  return proxyNetworkCompassApi(path, {
    ...init,
    headers: {
      ...dfiHeaders(request),
      ...(init?.headers as Record<string, string>),
    },
  });
}
