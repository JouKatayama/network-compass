"use client";

import { useMemo, useSyncExternalStore } from "react";

type Area = "local" | "session";

function subscribe(onChange: () => void): () => void {
  window.addEventListener("storage", onChange);
  return () => window.removeEventListener("storage", onChange);
}

function read(area: Area, key: string): string | null {
  try {
    const storage = area === "local" ? localStorage : sessionStorage;
    return storage.getItem(key);
  } catch {
    return null; // privacy mode
  }
}

/** The stored string, or null on the server, before it exists, or when storage is blocked. */
export function useStorageItem(area: Area, key: string): string | null {
  return useSyncExternalStore(
    subscribe,
    () => read(area, key),
    () => null,
  );
}

export const PROJECT_SKILL_NAMES_KEY = "nc_project_skill_names";

export function useProjectSkillNames(): string[] {
  const raw = useStorageItem("session", PROJECT_SKILL_NAMES_KEY);
  return useMemo(() => {
    if (!raw) return [];
    try {
      const parsed: unknown = JSON.parse(raw);
      return Array.isArray(parsed) ? (parsed as string[]) : [];
    } catch {
      return [];
    }
  }, [raw]);
}
