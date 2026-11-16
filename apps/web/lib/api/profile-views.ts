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
}

class ProfileViewsError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ProfileViewsError";
  }
}

export async function fetchProfileViews(signal?: AbortSignal): Promise<ProfileViewsResponse> {
  const res = await fetch("/api/me/profile-views", {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) throw new ProfileViewsError("Failed to fetch profile views");
  return (await res.json()) as ProfileViewsResponse;
}
