import { NextResponse } from "next/server";

import { originRefusal } from "./identity-forward";

const DEFAULT_API_URL = "http://127.0.0.1:8000";

export async function proxyNetworkCompassApi(
  path: string,
  init?: RequestInit,
): Promise<NextResponse> {
  const apiUrl = (
    process.env.NETWORK_COMPASS_API_INTERNAL_URL ?? DEFAULT_API_URL
  ).replace(/\/$/, "");
  try {
    const response = await fetch(`${apiUrl}${path}`, {
      ...init,
      cache: "no-store",
      headers: {
        Accept: "application/json",
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...init?.headers,
      },
    });
    const text = await response.text();
    // A response with one of these statuses must not carry a body, not even an empty one.
    const bodyless = [204, 205, 304].includes(response.status);
    return new NextResponse(bodyless ? null : text, {
      headers: { "content-type": "application/json" },
      status: response.status,
    });
  } catch {
    return NextResponse.json(
      {
        error: {
          code: "NETWORK_UNAVAILABLE",
          message: "Network service is temporarily unavailable.",
          requestId: `req_${crypto.randomUUID().replaceAll("-", "")}`,
        },
      },
      { status: 502 },
    );
  }
}

/**
 * A change made on behalf of the signed-in person. It is forwarded only when the browser says it
 * comes from this site; a missing or foreign Origin is refused before anything is sent.
 */
export async function proxyWrite(
  request: Request,
  path: string,
): Promise<NextResponse> {
  const refused = originRefusal(request);
  if (refused) return refused;
  const hasBody = !["GET", "HEAD", "DELETE"].includes(
    request.method.toUpperCase(),
  );
  return proxyNetworkCompassApi(path, {
    method: request.method,
    ...(hasBody ? { body: await request.text() } : {}),
  });
}
