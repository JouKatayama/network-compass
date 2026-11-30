import { NextResponse } from "next/server";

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
