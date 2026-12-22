"use client";

// UI-08 Collaboration: where the ways of working together are. It only points to the tools that
// exist; it collects no chat or conversation, shows no team score, and keeps nothing itself.
// Re:Align lives in Team Design and is shown as a link only where this deployment has it on.

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";

import { AppRail } from "../shared/app-rail";

interface Tool {
  id: string;
  title: string;
  what: string;
  href: string;
}

const TOOLS: readonly Tool[] = [
  {
    href: "/collaboration/communication",
    id: "communication",
    title: "伝え方の下書き",
    what: "目的・事実・期限を分けて書き、決まった型の連絡文にする",
  },
  {
    href: "/collaboration/leadership",
    id: "leadership",
    title: "リーダーの準備",
    what: "1on1・仕事の任せ方・フィードバック・支援の約束を、型に沿って準備する",
  },
  {
    href: "/team-improvement/rules",
    id: "rules",
    title: "ルールの見直し",
    what: "今のルールの横に案を書き、限られた範囲で試す提案にする",
  },
];

async function fetchRealign(signal?: AbortSignal): Promise<boolean> {
  try {
    const res = await fetch("/api/tste/features", { signal });
    if (!res.ok) return false;
    const body = (await res.json()) as { v3Scenarios?: unknown };
    return body.v3Scenarios === true;
  } catch {
    return false;
  }
}

export function CollaborationHub() {
  const realign = useQuery({
    queryFn: ({ signal }) => fetchRealign(signal),
    queryKey: ["collaboration-realign"],
    staleTime: Infinity,
  });
  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">COLLABORATION · 協働</p>
            <h1>協働の進め方</h1>
            <p className="tste-muted tste-lede">
              役割の合意、連絡の型、レビューの進め方を整えるための道具です。チャットや会話の内容は集めません。チームや人の点数も出しません。
            </p>
          </div>
        </header>

        <div className="collab-tools">
          {TOOLS.map((tool) => (
            <section
              className="tste-card"
              data-testid={`collab-${tool.id}`}
              key={tool.id}
            >
              <h2>
                <Link href={tool.href}>{tool.title}</Link>
              </h2>
              <p>{tool.what}</p>
              <p className="tste-muted">
                ブラウザの中だけで使います。保存も送信もしません。
              </p>
            </section>
          ))}

          <section className="tste-card" data-testid="collab-realign">
            <h2>
              {realign.data === true ? (
                <Link href="/tste/scenarios">働き方の見直し（Re:Align）</Link>
              ) : (
                "働き方の見直し（Re:Align）"
              )}
            </h2>
            <p>
              人員は今のまま、役割・完了条件・レビュー・決定の記録を見直す案を、チーム設計の中で作る
            </p>
            <p className="tste-muted">
              {realign.isLoading
                ? "確かめています…"
                : realign.data === true
                  ? "チーム設計の案の比較から使えます。"
                  : "この環境では有効になっていません。"}
            </p>
          </section>

          <section className="tste-card" data-testid="collab-agreement">
            <h2>チームの取り決め（Team Agreement）</h2>
            <p>役割・レビュー・連絡のルールを、チームで合意して残す</p>
            <p className="tste-muted">
              まだありません。チームで共有して残す仕組みが要るため、承認を待っています。
            </p>
          </section>
        </div>
      </main>
    </div>
  );
}
