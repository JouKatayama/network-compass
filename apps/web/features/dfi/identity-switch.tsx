"use client";

import { useState, useSyncExternalStore } from "react";

import {
  DFI_ROLES,
  DFI_ROLE_LABEL,
  getDfiActor,
  getDfiRole,
  setDfiIdentity,
  subscribeDfiIdentity,
  type DfiRole,
} from "../../lib/api/dfi";

export function useDfiRole(): DfiRole {
  return useSyncExternalStore(
    subscribeDfiIdentity,
    getDfiRole,
    () => "member" as DfiRole,
  );
}

export function IdentitySwitch() {
  const role = useDfiRole();
  const storedActor = useSyncExternalStore(
    subscribeDfiIdentity,
    getDfiActor,
    () => "",
  );
  const [actor, setActor] = useState<string | null>(null);
  const actorValue = actor ?? storedActor;

  // Every list holds role-dependent data, so a switch reloads to start from a clean state.
  const apply = (nextRole: DfiRole, nextActor: string) => {
    setDfiIdentity(nextRole, nextActor);
    window.location.reload();
  };

  return (
    <div
      aria-label="ロールの切替（デモ用）"
      className="tste-role-switch"
      role="group"
    >
      <label className="tste-field tste-field--inline">
        <span>表示ロール</span>
        <select
          aria-label="表示ロール"
          onChange={(e) => apply(e.target.value as DfiRole, "")}
          value={role}
        >
          {DFI_ROLES.map((r) => (
            <option key={r} value={r}>
              {DFI_ROLE_LABEL[r]}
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
          placeholder="例: member-a（仮名）"
          value={actorValue}
        />
      </label>
      <span className="tste-muted">
        デモ用の自己申告です。本人確認は未決定（ADR-016）のため、実データでは使えません。
      </span>
    </div>
  );
}
