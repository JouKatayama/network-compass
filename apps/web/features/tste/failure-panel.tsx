import type { StoredRun } from "../../lib/api/tste";
import { reasonLabel } from "./labels";
import type { RunLookup } from "./lookup";

export function FailurePanel({
  stored,
  lookup,
}: {
  stored: StoredRun;
  lookup: RunLookup;
}) {
  const failure = stored.run.failure;
  if (!failure) return null;
  return (
    <section aria-labelledby="tste-failure-heading" className="tste-card tste-card--violation">
      <h3 id="tste-failure-heading">案を生成できませんでした</h3>
      <p>
        <strong>{reasonLabel(failure.reasonCode)}</strong>
        <span className="tste-muted">（{failure.reasonCode}）</span>
      </p>
      <p>{failure.detail}</p>
      {failure.blockingRoleIds.length > 0 ? (
        <p>
          条件を満たす候補がいない Role:{" "}
          {failure.blockingRoleIds.map((id) => lookup.roleTitle(id)).join("、")}
        </p>
      ) : null}
      <h4>安全な代替策</h4>
      <ul className="tste-plain-list">
        {failure.safeAlternatives.map((alt) => (
          <li key={alt}>{alt}</li>
        ))}
      </ul>
    </section>
  );
}
