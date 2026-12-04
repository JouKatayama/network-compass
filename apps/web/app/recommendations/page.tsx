import type { Metadata } from "next";

import { RecommendationStudio } from "../../features/recommendations/recommendation-studio";

export const metadata: Metadata = {
  title: "おすすめ — Network Compass",
};

export default function RecommendationsPage() {
  return <RecommendationStudio />;
}
