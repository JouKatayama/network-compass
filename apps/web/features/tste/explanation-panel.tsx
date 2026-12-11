import type { Scenario } from "../../lib/api/tste";

function Block({ title, items }: { title: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div className="tste-explain-block">
      <h4>{title}</h4>
      <ul className="tste-plain-list">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

export function ExplanationPanel({ scenario }: { scenario: Scenario }) {
  const e = scenario.explanation;
  return (
    <section aria-labelledby="tste-explain-heading" className="tste-card">
      <h3 id="tste-explain-heading">この案が選ばれた理由と前提</h3>
      <Block items={e.whySelected} title="選ばれた理由" />
      <Block items={e.benefits} title="得られること" />
      <Block items={e.tradeoffs} title="トレードオフ" />
      <Block
        items={e.differencesFromOtherScenarios}
        title="他の案との違い（見送り側の見方）"
      />
      <Block items={e.uncertainties} title="未確認・不確実な点" />
      <p className="tste-muted tste-note">
        根拠: {e.evidenceRefs.length > 0 ? e.evidenceRefs.join("、") : "—"}
        ／データ時点 {e.dataAsOf}
      </p>
    </section>
  );
}
