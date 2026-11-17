import { useQuery } from "@tanstack/react-query";

import { fetchTsteFeatures, type TsteFeatures } from "../../lib/api/tste";

/** Which optional features this deployment turned on. Until it is known, nothing extra shows. */
export function useFeatures(): TsteFeatures {
  const features = useQuery({
    queryFn: ({ signal }) => fetchTsteFeatures(signal),
    queryKey: ["tste-features"],
    staleTime: Infinity,
  });
  return features.data ?? { capabilityGraph: false };
}
