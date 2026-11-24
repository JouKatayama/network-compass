import { NextResponse } from "next/server";

import { proxyNetworkCompassApi } from "./api-proxy";
import {
  identityHeaders,
  originRefusal,
  refusedInProduction,
} from "./identity-forward";

export function dfiHeaders(request: Request): Record<string, string> {
  return identityHeaders(request, "dfi") ?? {};
}

export function proxyDfi(
  request: Request,
  path: string,
  init?: RequestInit,
): Promise<NextResponse> {
  const refused = originRefusal(request);
  if (refused) return Promise.resolve(refused);
  const identity = identityHeaders(request, "dfi");
  if (identity === null) return Promise.resolve(refusedInProduction());
  return proxyNetworkCompassApi(path, {
    ...init,
    headers: { ...identity, ...(init?.headers as Record<string, string>) },
  });
}
