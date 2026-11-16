import { Suspense } from "react";

import { ScenarioStudio } from "../../../features/tste/scenario-studio";

export default function TsteScenariosPage() {
  return (
    <Suspense fallback={null}>
      <ScenarioStudio />
    </Suspense>
  );
}
