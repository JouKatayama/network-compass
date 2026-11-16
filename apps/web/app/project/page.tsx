import { redirect } from "next/navigation";

// "チーム探し" scored people with relationship strength (HC-R1). It was replaced by the
// team-design module (ADR-011), which never reads relationship data.
export default function ProjectPage() {
  redirect("/tste/scenarios");
}
