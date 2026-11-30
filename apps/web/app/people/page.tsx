import { ExploreView } from "../../features/explore/explore-view";

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export default async function PeoplePage({
  searchParams,
}: {
  searchParams: Promise<{ organizationId?: string | string[] }>;
}) {
  const { organizationId } = await searchParams;
  const value = Array.isArray(organizationId)
    ? organizationId[0]
    : organizationId;
  // Only a well-formed id is used; anything else is ignored rather than passed on.
  const initialOrganizationId =
    value && UUID_PATTERN.test(value) ? value : null;
  return <ExploreView initialOrganizationId={initialOrganizationId} />;
}
