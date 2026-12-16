"use client";

import Link from "next/link";
import { useState, useSyncExternalStore } from "react";

import {
  ROLE_LABEL,
  getTsteActor,
  getTsteRole,
  setTsteIdentity,
  subscribeTsteIdentity,
  type TsteRole,
} from "../../lib/api/tste";

const ITEMS = [
  { href: "/tste/scenarios", key: "scenarios", label: "シナリオ比較" },
  { href: "/tste/replanning", key: "replanning", label: "再計画（What-if）" },
  { href: "/tste/capacity", key: "capacity", label: "稼働の見通し" },
  { href: "/tste/decisions", key: "decisions", label: "決裁（Decision Log）" },
  { href: "/tste/projects", key: "projects", label: "Project & Role" },
  { href: "/tste/overview", key: "overview", label: "Executive Overview" },
  { href: "/tste/me", key: "me", label: "自分の希望" },
  { href: "/tste/audit", key: "audit", label: "監査ログ" },
] as const;

type ScreenKey = (typeof ITEMS)[number]["key"];

/** Which screens each role can actually use. Mirrors the server's permissions (least privilege). */
export const SCREENS_BY_ROLE: Record<TsteRole, readonly ScreenKey[]> = {
  admin: ["audit"],
  member: ["me"],
  pl: [
    "scenarios",
    "replanning",
    "capacity",
    "decisions",
    "projects",
    "overview",
  ],
  staffing: [
    "scenarios",
    "replanning",
    "capacity",
    "decisions",
    "projects",
    "overview",
  ],
  tno_hr: ["projects", "overview"],
};

/** False when the signed-in role may not use this screen, so it should not ask the server. */
export function useCanUse(screen: ScreenKey): boolean {
  const role = useSyncExternalStore(
    subscribeTsteIdentity,
    getTsteRole,
    () => "pl" as TsteRole,
  );
  return SCREENS_BY_ROLE[role].includes(screen);
}

export function homeFor(role: TsteRole): string {
  const first = SCREENS_BY_ROLE[role][0] ?? "scenarios";
  return ITEMS.find((i) => i.key === first)?.href ?? "/tste/scenarios";
}

const ROLES = Object.keys(ROLE_LABEL) as TsteRole[];

function RoleSwitch() {
  const role = useSyncExternalStore(
    subscribeTsteIdentity,
    getTsteRole,
    () => "pl" as TsteRole,
  );
  const storedActor = useSyncExternalStore(
    subscribeTsteIdentity,
    getTsteActor,
    () => "",
  );
  const [actor, setActor] = useState<string | null>(null);
  const actorValue = actor ?? storedActor;

  // Every screen holds role-dependent data, so a switch reloads to start from a clean state.
  const apply = (nextRole: TsteRole, nextActor: string) => {
    setTsteIdentity(nextRole, nextActor);
    window.location.reload();
  };

  return (
    <div
      className="tste-role-switch"
      role="group"
      aria-label="ロールの切替（デモ用）"
    >
      <label className="tste-field tste-field--inline">
        <span>表示ロール</span>
        <select
          aria-label="表示ロール"
          onChange={(e) => apply(e.target.value as TsteRole, actorValue)}
          value={role}
        >
          {ROLES.map((r) => (
            <option key={r} value={r}>
              {ROLE_LABEL[r]}
            </option>
          ))}
        </select>
      </label>
      <label className="tste-field tste-field--inline">
        <span>操作者ID</span>
        <input
          aria-label="操作者ID"
          maxLength={64}
          onBlur={() => {
            if (actor !== null && actor.trim() !== storedActor)
              apply(role, actor);
          }}
          onChange={(e) => setActor(e.target.value)}
          pattern="[A-Za-z0-9_.:@\-]*"
          placeholder="例: p-c（任意・仮名）"
          value={actorValue}
        />
      </label>
      <span className="tste-muted">
        デモ用の切替です。実運用では SSO のロールを使います（MVP2）。
      </span>
    </div>
  );
}

export function TsteNav({ current }: { current: ScreenKey }) {
  const role = useSyncExternalStore(
    subscribeTsteIdentity,
    getTsteRole,
    () => "pl" as TsteRole,
  );
  const allowed = SCREENS_BY_ROLE[role];
  const here = ITEMS.find((i) => i.key === current);
  return (
    <>
      <nav aria-label="チーム設計の画面" className="tste-subnav">
        {ITEMS.filter((item) => allowed.includes(item.key)).map((item) => (
          <Link
            aria-current={item.key === current ? "page" : undefined}
            href={item.href}
            key={item.key}
          >
            {item.label}
          </Link>
        ))}
      </nav>
      <RoleSwitch />
      {allowed.includes(current) ? null : (
        <p className="tste-muted tste-note" role="note">
          「{here?.label}」は、いまのロール（{ROLE_LABEL[role]}
          ）では使えません。
          <Link href={homeFor(role)}>このロールで使える画面へ</Link>
        </p>
      )}
    </>
  );
}
