import { render, screen, within } from "@testing-library/react";

import { ExplanationPanel } from "../features/tste/explanation-panel";
import type { Scenario } from "../lib/api/tste";
import runFive from "./fixtures/tste-run-five.json";

const scenarios = (runFive as unknown as { run: { scenarios: Scenario[] } }).run
  .scenarios;

describe("ExplanationPanel", () => {
  it("folds the comparisons with the other plans away, counted, and names each plan", () => {
    const scenario = scenarios.find(
      (s) => s.explanation.differencesFromOtherScenarios.length > 0,
    )!;
    const other = scenarios.find((s) => s.scenarioId !== scenario.scenarioId)!;
    const lines = [
      `${other.scenarioId} と比べて検証済みスキル充足率が有利（0.8 / 0.6）`,
    ];
    render(
      <ExplanationPanel
        names={{ [other.scenarioId]: "Balanced" }}
        scenario={{
          ...scenario,
          explanation: {
            ...scenario.explanation,
            differencesFromOtherScenarios: lines,
          },
        }}
      />,
    );
    const summary = screen.getByText(/他の案との違い（見送り側の見方）・1 件/);
    const details = summary.closest("details")!;
    // Closed until asked, so the reasons this plan was chosen come first.
    expect(details).not.toHaveAttribute("open");
    expect(within(details).getByRole("listitem")).toHaveTextContent(
      `${other.scenarioId}（Balanced）と比べて`,
    );
  });
});
