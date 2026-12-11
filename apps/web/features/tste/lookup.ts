import type {
  OfferLabel,
  PersonLabel,
  RoleLabel,
  StoredRun,
} from "../../lib/api/tste";

export interface RunLookup {
  person(personId: string | null | undefined): PersonLabel | undefined;
  role(roleId: string): RoleLabel | undefined;
  offer(offerId: string): OfferLabel | undefined;
  roleTitle(roleId: string): string;
  personName(personId: string | null | undefined): string;
}

export function buildLookup(stored: StoredRun): RunLookup {
  const people = new Map(stored.people.map((p) => [p.personId, p]));
  const roles = new Map(stored.roles.map((r) => [r.roleId, r]));
  const offers = new Map(stored.offers.map((o) => [o.offerId, o]));
  return {
    offer: (id) => offers.get(id),
    person: (id) => (id ? people.get(id) : undefined),
    personName: (id) => (id ? (people.get(id)?.pseudonym ?? id) : "—"),
    role: (id) => roles.get(id),
    roleTitle: (id) => roles.get(id)?.title ?? id,
  };
}
