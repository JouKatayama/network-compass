export interface ProfileViewer {
  viewer: {
    personId: string;
    displayName: string;
    role: string | null;
    organization: { id: string; name: string } | null;
    location: string | null;
    avatarUrl: string | null;
  };
  viewedAt: string;
}

export interface ProfileViewsResponse {
  viewers: ProfileViewer[];
  windowDays: number;
  sharingEnabled: boolean;
}

class ProfileViewsError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ProfileViewsError";
  }
}

export async function fetchProfileViews(
  signal?: AbortSignal,
): Promise<ProfileViewsResponse> {
  const res = await fetch("/api/me/profile-views", {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) throw new ProfileViewsError("Failed to fetch profile views");
  return (await res.json()) as ProfileViewsResponse;
}

/** Agree, or stop agreeing, to see and be seen. Stopping erases the views on both sides. */
export async function setProfileViewSharing(
  enabled: boolean,
): Promise<boolean> {
  const res = await fetch("/api/me/profile-view-sharing", {
    method: "PUT",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ enabled }),
  });
  if (!res.ok)
    throw new ProfileViewsError("Failed to change profile view sharing");
  return ((await res.json()) as { enabled: boolean }).enabled;
}
