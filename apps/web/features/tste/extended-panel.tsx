import type { Scenario } from "../../lib/api/tste";
import type { RunLookup } from "./lookup";

/** What S4 (outside help) and S5 (stand-ins) add. Counts and names by pseudonym, never a ranking. */
export function ExtendedPanel({
  lookup,
  scenario,
}: {
  lookup: RunLookup;
  scenario: Scenario;
}) {
  const { opportunity, resilience } = scenario;
  const backups = scenario.proposal.backups ?? [];
  if (!opportunity && !resilience) return null;
  return (
    <section aria-labelledby="tste-extended-heading" className="tste-card">
      <h3 id="tste-extended-heading">
        {opportunity && resilience
          ? "チーム外の支援と副担当"
          : opportunity
            ? "チーム外の支援"
            : "副担当（欠員時の引継ぎ）"}
      </h3>
      {opportunity ? (
        <p>
          チーム外の Expert の支援 {opportunity.externalSupportCount}{" "}
          件・再利用できる資産 {opportunity.assetReuseCount} 件
          <span className="tste-muted">
            （承諾や承認を得るまでは、確定した支援には数えません）
          </span>
        </p>
      ) : null}
      {resilience ? (
        <>
          <p>
            副担当を置ける Role: {Math.round(resilience.backupCoverage * 100)}
            %・ 副担当のいない必須 Role: {resilience.singlePointsOfFailure} 件・
            1人が担う Role の最大数: {resilience.maxRolesPerPerson}
          </p>
          {backups.length === 0 ? (
            <p className="tste-muted">副担当を置ける Role はありません。</p>
          ) : (
            <ul className="tste-plain-list">
              {backups.map((b) => (
                <li key={b.roleId}>
                  {lookup.roleTitle(b.roleId)}: 副担当{" "}
                  {lookup.personName(b.personId)}
                </li>
              ))}
            </ul>
          )}
          <p className="tste-muted tste-note">
            副担当は平常時の稼働には数えません。本人と関係者の合意が取れるまでは案にすぎず、決裁の確認の対象にもなっていません。
          </p>
        </>
      ) : null}
    </section>
  );
}
