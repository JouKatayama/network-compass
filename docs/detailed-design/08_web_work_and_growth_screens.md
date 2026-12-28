# 08 Web 画面（業務・成長・統制・下書き系）の詳細設計

この章は、`apps/web` のうち、判断の流れ（Decision Flow, DFI）、チームの文脈（Team Context, TCI）、学びのジャーナル、成長のスタジオ、監査と機能の状態（Governance）、環境と設定（Administration）、そしてブラウザの中だけで動く v7 の下書き画面（協働・伝え方・リーダーの準備・ルールの見直し・AI の出力の見直し・仕事の分け方）について、**コードが実際に何をしているか**を書いたものです。

- 引用は `apps/web/` からの相対パスと行番号（`path:line`）で示します。`tests/e2e/` はリポジトリ直下からのパスです。
- 画面 ID は `docs/redesign-v7/02_screen_map.md` の UI-xx に合わせています。
- 値（文言・上限・キー名）はコードからそのまま写しています。コードから読み取れないことは「不明」「推測」と書きます。
- 設計の是非は評価しません。気づいた不整合は最後の節に並べるだけで、直していません。

---

## 0. 全体像

### 0.1 対象画面とルート

| UI ID | 画面 | URL | ページ | 本体コンポーネント | サーバー呼び出し | 機能フラグ |
|---|---|---|---|---|---|---|
| UI-03 | 判断の依頼と記録（受信箱＋Decision Brief） | `/dfi` | `app/dfi/page.tsx:3-5` | `DfiWorkspace`（`features/dfi/dfi-workspace.tsx:254`） | あり（`/api/dfi/*`） | `NETWORK_COMPASS_DFI` |
| UI-21 | 判断の規則と委任 | `/dfi/policies` | `app/dfi/policies/page.tsx:5-11` | `PoliciesView`（`features/dfi/policies-view.tsx:269`） | あり | `NETWORK_COMPASS_DFI` |
| UI-22 | 判断待ちの間の業務 | `/dfi/continuity` | `app/dfi/continuity/page.tsx:5-11` | `ContinuityView`（`features/dfi/continuity-view.tsx:290`） | あり | `NETWORK_COMPASS_DFI` |
| UI-23 | 判断の流れの集計 | `/dfi/analytics` | `app/dfi/analytics/page.tsx:5-11` | `AnalyticsView`（`features/dfi/analytics-view.tsx:116`） | あり | `NETWORK_COMPASS_DFI` かつ `NETWORK_COMPASS_DFI_ANALYTICS` |
| UI-02（＋UI-12） | 案件の文脈と、役立つ資料（＋最初の 30 日） | `/tci` | `app/tci/page.tsx:3-5` | `TciWorkspace`（`features/tci/tci-workspace.tsx:578`） | あり（`/api/tci/*`） | `NETWORK_COMPASS_TCI` |
| UI-26 | 自分の案件で使える資産 | `/tci/assets` | `app/tci/assets/page.tsx:3-5` | `AssetLibraryView`（`features/tci/asset-library.tsx:161`） | あり | `NETWORK_COMPASS_TCI` |
| UI-33 | 学びのジャーナル | `/growth/journal` | `app/growth/journal/page.tsx:3-5` | `JournalView`（`features/journal/journal-view.tsx:305`） | あり（`/api/journal/*`） | `NETWORK_COMPASS_JOURNAL` |
| UI-07 | 成長のスタジオ | `/growth` | `app/growth/page.tsx:3-5` | `GrowthView`（`features/growth/growth-view.tsx:301`） | あり（`/api/growth/*`） | `NETWORK_COMPASS_GROWTH` |
| UI-35 | 監査と機能の状態 | `/governance` | `app/governance/page.tsx:3-5` | `GovernanceView`（`features/governance/governance-view.tsx:134`） | あり（各 `/api/<ctx>/audit`・`/features`） | なし（各機能のフラグを読む） |
| UI-36 | 環境と設定 | `/admin` | `app/admin/page.tsx:3-5` | `AdminView`（`features/admin/admin-view.tsx:205`） | あり（各 `/features` だけ） | なし |
| UI-08 | 協働の進め方 | `/collaboration` | `app/collaboration/page.tsx:3-5` | `CollaborationHub`（`features/collaboration/collaboration-hub.tsx:51`） | `/api/tste/features` だけ | なし（Re:Align のリンクだけ `v3Scenarios`） |
| UI-24 | 伝え方の下書き | `/collaboration/communication` | `app/collaboration/communication/page.tsx:3-5` | `CommunicationBridge`（`features/collaboration/communication-bridge.tsx:33`） | なし | なし |
| UI-19 | リーダーの準備 | `/collaboration/leadership` | `app/collaboration/leadership/page.tsx:3-5` | `LeadershipStudio`（`features/leadership/leadership-studio.tsx:20`） | なし | なし |
| UI-28 | ルールの見直しの下書き | `/team-improvement/rules` | `app/team-improvement/rules/page.tsx:3-5` | `RuleEvolution`（`features/rule-evolution/rule-evolution.tsx:40`） | なし | なし |
| UI-18 | AI の出力の見直し | `/growth/review` | `app/growth/review/page.tsx:3-5` | `AiOutputReview`（`features/review/ai-output-review.tsx:29`） | なし | なし |
| UI-32 | 仕事の分け方の下書き | `/team-design/work` | `app/team-design/work/page.tsx:1-5` | `WorkDesign`（`features/work-design/work-design.tsx:29`） | なし | なし |

- `app/team-improvement/` の直下には `rules/` しかありません（`page.tsx` は無い）。`/team-improvement` そのもの（UI-09 Sustainability）は画面対応表でも planned で、ルートは存在しません。
- UI-32 は指示どおりの `features/work-design` ですが、ページは `app/team-design/work/page.tsx` にあります（`app/team-improvement` ではない）。
- ページファイルはすべて本体コンポーネントを返すだけの薄いラッパーです。DFI の 3 つの子ページだけが `metadata.title` を持ちます（`app/dfi/analytics/page.tsx:5-7` は「判断の流れの集計 — Network Compass」、`app/dfi/continuity/page.tsx:5-7` は「判断待ちの間の業務 — Network Compass」、`app/dfi/policies/page.tsx:5-7` は「判断の規則と委任 — Network Compass」）。

### 0.2 共通の画面骨格

API を読む画面（DFI・TCI・Journal・Growth・Governance・Admin）と下書き画面のすべてが同じ骨格です。

```
<div className="app-shell">
  <AppRail />                 … 左のナビ（features/shared/app-rail.tsx）
  <main className="tste-page">
    <header className="tste-header">
      <div> kicker（p.page-kicker） / h1 / （ロール・利用者の切替 or 説明文） </div>
      <div className="tste-header-badges"> Shadow Mode / 合成データ などのタグ </div>
    </header>
    …本文
  </main>
</div>
```

- ヘッダーのタグ: DFI・TCI は「Shadow Mode」と「合成データ」の 2 つ（例 `features/dfi/dfi-workspace.tsx:273-276`, `features/tci/tci-workspace.tsx:594-597`）。Journal・Growth・Governance・Admin は「合成データ」のみ。下書き画面は「テンプレートによる下書き（AI は使っていません）」「テンプレート（AI は使っていません）」「合成のサンプル」のいずれか。
- 読み込み中は `<p className="tste-muted" role="status">読み込み中…</p>`、エラーは `<p className="tste-error" role="alert">…</p>`、お知らせは `role="note"` という書き分けが全画面で共通です。

### 0.3 ナビゲーションでの出し分け

`features/shared/nav-model.ts:193-216` の `navGroups(features)` が左ナビの項目を決めます。

| 項目 | 表示条件 | 参照 |
|---|---|---|
| Team Context `/tci`（子: `/tci/assets`） | `features.tci` | `nav-model.ts:58-63`, `:199` |
| Decision Flow `/dfi`（子: `/dfi/policies`, `/dfi/continuity`, `/dfi/analytics`） | `features.dfi`。`/dfi/analytics` は `features.dfiAnalytics === true` のときだけ子に入る | `nav-model.ts:64-87`, `:200` |
| 協働 `/collaboration`（子: 伝え方・リーダーの準備・ルールの見直し） | 常に | `nav-model.ts:160-173`, `:201` |
| チーム設計 `/tste/scenarios`（子: `/team-design/work`） | 常に | `nav-model.ts:113-125` |
| 成長のスタジオ `/growth` | `features.growth` | `nav-model.ts:127-131`, `:209` |
| 学びのジャーナル `/growth/journal` | `features.journal` | `nav-model.ts:133-137`, `:210` |
| AI の出力の見直し `/growth/review` | 常に | `nav-model.ts:139-144`, `:211` |
| 監査 `/governance`（子: `/admin`） | 常に | `nav-model.ts:175-181`, `:214` |

`AppRail` はフラグを `queryKey: ["features", "tci" | "dfi" | "journal" | "growth"]` で読みます（`features/shared/app-rail.tsx:127-143`）。画面本体は別のキー（`["dfi-features"]` など）で同じ URL を読むため、同じフラグの問い合わせが 1 画面で 2 回走ります（後述の不整合 1）。

### 0.4 Next.js 側の中継（BFF）

ブラウザは API（`/api/v1/...`）を直接呼ばず、Next.js の Route Handler を経由します。

#### 0.4.1 機能フラグのルート

| ルート | 返す JSON | 参照 |
|---|---|---|
| `GET /api/dfi/features` | `{ analytics: DFI && DFI_ANALYTICS, dfi: DFI }` | `app/api/dfi/features/route.ts:7-19` |
| `GET /api/tci/features` | `{ tci }` | `app/api/tci/features/route.ts:7-14` |
| `GET /api/journal/features` | `{ journal }` | `app/api/journal/features/route.ts:7-14` |
| `GET /api/growth/features` | `{ growth }` | `app/api/growth/features/route.ts:7-14` |

- 環境変数の値を `trim().toLowerCase()` し、`"1" | "true" | "yes" | "on"` のどれかなら真（例 `app/api/dfi/features/route.ts:7-10`）。
- すべて `export const dynamic = "force-dynamic"` で、ビルド時に固定されません。
- コメント上、API 側にも同名のスイッチがあり「両方を同時に設定する」前提です（ADR-017/018/021/022）。Web 側のフラグだけが真で API 側が偽の場合の画面の挙動は、API の応答次第で、コードからは読み取れません。

#### 0.4.2 中継ルートの許可リスト

各コンテキストの `[...path]` ルートは、**メソッドと正規表現の組の許可リスト**に当たらないものを `404 { error: { code: "NOT_FOUND" } }` で返します。

| コンテキスト | 許可（メソッド: パス） | 参照 |
|---|---|---|
| DFI | GET: `requests`, `sources`, `tasks`, `analytics`, `policies`, `delegations`, `requests/{id}`, `requests/{id}/history`, `audit` / POST: `requests`, `requests/{id}/(submit\|withdraw\|cancel\|resubmit\|request-info\|record-agreement\|record-decline\|escalate)`, `tasks/{id}/plan`, `tasks/{id}/plan/clear` | `app/api/dfi/[...path]/route.ts:8-25` |
| TCI | GET: `me/projects`, `me/assets`, `projects/{id}/brief`, `projects/{id}/recommendations`, `recommendations/{id}/explanation`, `projects/{id}/feedback`, `me/settings`, `projects/{id}/onboarding` / PUT: `recommendations/{id}/feedback`, `me/settings`, `projects/{id}/onboarding/items/{id}`, `projects/{id}/onboarding/own-items/own-[0-9a-f]{16}` / DELETE: `recommendations/{id}/feedback`, `me/feedback`, `projects/{id}/onboarding/own-items/own-[0-9a-f]{16}`, `projects/{id}/onboarding` | `app/api/tci/[...path]/route.ts:11-30` |
| Journal | GET: `me/entries`, `me/export` / POST: `me/entries` / PUT・DELETE: `me/entries/jr-[0-9a-f]{16}` / DELETE: `me/entries` | `app/api/journal/[...path]/route.ts:9-18` |
| Growth | GET・PUT・DELETE: `me/profile` / GET: `me/export` | `app/api/growth/[...path]/route.ts:9-14` |

- 中継先は `/api/v1/<ctx>/<encodeURIComponent したパス>` に元のクエリ文字列をそのまま付けたものです（例 `app/api/dfi/[...path]/route.ts:38`）。
- DFI ルートは GET と POST だけ、TCI は GET・PUT・DELETE、Journal は GET・POST・PUT・DELETE、Growth は GET・PUT・DELETE を export します（それ以外のメソッドは Next.js が 405 を返すと推測）。
- 監査は TCI・Journal・Growth では専用ルート `app/api/<ctx>/audit/route.ts` を持ち、`lib/server/audit-route.ts:5-11` が `limit` を 1〜200 の整数（1〜3 桁）に限ります。外れたら `400 { error: { code: "INVALID_LIMIT" } }`（`lib/server/audit-route.ts:13-18`）。DFI の監査は `[...path]` の `GET audit$` で通るため、この上限チェックを通りません。TSTE の監査ルート（`app/api/tste/audit/route.ts:5-11`）も `limit` をそのまま渡します。

#### 0.4.3 本人の扱い（ヘッダー）

`lib/server/identity-forward.ts` が全コンテキスト共通の規則です。

| 条件 | 動作 | 参照 |
|---|---|---|
| `NETWORK_COMPASS_<CTX>_AUTH` が `oidc` | `nc_session` クッキー（3 つの base64url 区切り）を `Authorization: Bearer` にし、ブラウザの `x-<ctx>-role` だけ渡す。`x-<ctx>-actor` は捨てる | `identity-forward.ts:13-21`, `:23-34`, `:70-76` |
| それ以外（demo）かつ `NODE_ENV !== "production"` | ブラウザの `x-<ctx>-role` と `x-<ctx>-actor` をそのまま渡す | `identity-forward.ts:77-82` |
| demo かつ production | `401 { error: { code: "AUTH_NOT_CONFIGURED" } }` | `identity-forward.ts:77`, `:85-90` |
| GET/HEAD/OPTIONS 以外で、`Origin` が無い、または自サイトと `NETWORK_COMPASS_ALLOWED_ORIGINS` のどれとも違う | `403 { error: { code: "ORIGIN_NOT_ALLOWED" } }` | `identity-forward.ts:44-56` |

各画面が demo モードで送るヘッダーは次のとおりです（HTTP ヘッダー名は大小文字を区別しないため、`X-DFI-Role` と `x-dfi-role` は同じもの）。

| 画面 | ロール | 操作者 | 保存場所（sessionStorage のキー） | 参照 |
|---|---|---|---|---|
| DFI（/dfi 系 4 画面） | `X-DFI-Role`: `member` / `pl` / `peer_reviewer` / `sponsor` / `admin`（既定 `member`） | `X-DFI-Actor`: 入力値。空なら `demo-<role の最初の _ を - にしたもの>`（例 `demo-peer-reviewer`） | `dfi-role`, `dfi-actor` | `lib/api/dfi.ts:165-232` |
| TCI（/tci, /tci/assets） | `X-TCI-Role`: 常に `member` | `X-TCI-Actor`: `member-demo-01`〜`04`（既定 `member-demo-01`） | `tci-actor` | `lib/api/tci.ts:143-184` |
| Journal | `X-Journal-Role`: 常に `member` | `X-Journal-Actor`: `member-demo-01` / `02`（既定 `01`） | `journal-actor` | `lib/api/journal.ts:22-50` |
| Growth | `X-Growth-Role`: 常に `member` | `X-Growth-Actor`: 同上 | **`journal-actor`（Journal と共有）** | `lib/api/growth.ts:22-51` |
| Governance | `X-<TSTE\|DFI\|TCI\|Journal\|Growth>-Role`: 常に `admin` | `X-…-Actor`: 常に `admin-demo` | なし（定数） | `lib/api/governance.ts:59-60`, `:117-124` |

- 機能フラグの問い合わせ（`/api/*/features`）には本人のヘッダーを付けません（例 `lib/api/dfi.ts:321`）。
- どのコメントも「ADR-016 は未決定。これは自己申告で、ログインではない」と書いています（例 `lib/api/dfi.ts:163`）。

### 0.5 状態管理の共通方針

- サーバー状態は TanStack Query。**ほぼすべての読み込みが `staleTime: 0`**、機能フラグだけ `staleTime: Infinity`。
- 書き込みは `useMutation`。成功時は `invalidateQueries`（再取得）か `setQueryData`（応答で置換）のどちらか。楽観的更新はどこにもありません。
- ブラウザの保存は sessionStorage の「デモの利用者・ロール」だけです。本文・下書きを localStorage / sessionStorage に置く画面はありません（下書き画面はテストで確認、§13）。
- 失敗の文言は各 `lib/api/*.ts` の `xxxErrorText(error, fallback)` が、HTTP 状態とエラーコードから決まった日本語を選び、**サーバーの詳細文はそのまま出しません**（例 `lib/api/dfi.ts:256-273`）。

---

## 1. UI-03 判断の依頼と記録 `/dfi`

### 1.1 画面 ID・URL・目的

- 画面 ID: UI-03（NC03 Decision Flow）。画面対応表では implemented（D27, D29）。
- URL: `/dfi`
- 目的: 誰が何を判断するかを「記録」として残す。依頼者は下書き→提出→（差し戻しへの）再提出→取下げ・エスカレーション、審査者は合意の記録・見送りの記録・情報の依頼を行う。管理者は監査の記録だけを読む。画面上の注記は「ここでの『合意』や『見送り』は判断の記録であり、正式な承認ではありません。通知やほかのシステムへの書込みはありません。」（`features/dfi/dfi-workspace.tsx:293-295`）。

### 1.2 構成部品

```
DfiWorkspace                                   features/dfi/dfi-workspace.tsx:254
├─ AppRail                                     features/shared/app-rail.tsx
├─ header
│   └─ IdentitySwitch                          features/dfi/identity-switch.tsx:23
├─ [role === "admin"]
│   └─ AuditPanel                              dfi-workspace.tsx:30
└─ [role !== "admin"]
    ├─ NewRequestForm  props: onCreated(view)  features/dfi/new-request-form.tsx:229
    │   └─ JudgmentFields props: 下記           new-request-form.tsx:49
    ├─ div.dfi-bench
    │   ├─ div.dfi-bench-inbox
    │   │   ├─ RequestList props: selected, onSelect   dfi-workspace.tsx:151
    │   │   └─ TaskPanel   props: onSelect             dfi-workspace.tsx:80
    │   └─ div.dfi-bench-brief
    │       └─ RequestDetail props: id (key=id)        features/dfi/request-detail.tsx:235
    │           ├─ DecisionBrief props: view           request-detail.tsx:46
    │           ├─ JudgmentFields（再提出のとき）       new-request-form.tsx:49
    │           └─ History props: id（自分の依頼のみ）  request-detail.tsx:174
    └─ 集計へのリンク（条件付き）                         dfi-workspace.tsx:319-326
```

- `JudgmentFields` の props（`new-request-form.tsx:49-82`）: `question`, `decisionType`, `riskFlags: RiskFlag[]`, `dueAt`（`datetime-local` の文字列）, `optionsText`（改行区切り）, `sourceRefs: string[]`, `purpose`, `impactIfUndecided`, `idPrefix`, `onChange(partial)`。作成フォームと「情報を足して再提出」の両方で使う共通部品です。
- `StatusBadge`（`features/tste/status-badge.tsx:4`）は `presentation: { glyph, label, tone }` を受け、記号を `aria-hidden` にして文言を読ませます。
- 受信箱と Brief は CSS で幅 1100px 以上なら横並び（`app/dfi.css:20` の `@media (min-width: 1100px)`）。それ未満は縦積み（e2e `dfi-screens.spec.ts:177` で確認）。

### 1.3 表示項目

#### 1.3.1 受信箱（RequestList）

| 列 | 出どころ | 整形 | 空・不明のとき |
|---|---|---|---|
| 判断してほしいこと | `request.question` | 41 文字以上は先頭 40 文字＋「…」（`dfi-workspace.tsx:209-211`）。ボタンで、選択中は `aria-pressed=true` | —（必須項目） |
| （その下）判断の種類 | `request.decisionType` | `decisionTypeLabel()`（`labels.ts:105-107`）。未知の値はそのまま | — |
| 状態 | `request.status` | `STATUS_PRESENTATION`（`labels.ts:13-30`）のバッジ | — |
| 段階 | `classification` | `needs_policy_review` なら「要確認」、`proposedLevel` があれば大文字（`L1` など）、それ以外「—」（`dfi-workspace.tsx:222-228`。`data-testid="dfi-inbox-level"`） | 「—」（未提出で `classification` が null） |
| 担当 | `classification.ownerRole` | `OWNER_LABEL`（`labels.ts:89-94`）。未知はそのまま | 「—」 |
| 期限 | `request.dueAt`, `view.overdue` | `formatDateTime`（`features/tste/labels.ts:253-258`。ローカル時刻 `YYYY-MM-DD HH:mm`、日付として読めなければ元の文字列）。`overdue` なら「⏰ 期限超過」バッジ | — |
| あなたの立場 | `isMine`, `canReview` | 「自分の依頼」/「審査できる」/「—」 | 「—」 |

- 並び順はサーバーが返した順のまま。画面の注記は「期限の近い順です」（`dfi-workspace.tsx:166-168`）なので、並べ替えはサーバー側と読めます。

#### 1.3.2 作業パネル（TaskPanel）

| 列 | 出どころ | 整形 | 空 |
|---|---|---|---|
| 作業 | `task.title`＋`task.taskId`（薄字） | — | — |
| 種類 | `task.workKind` | `WORK_KIND_LABEL`（`labels.ts:51-54`）: `dependent`→「判断の結果に依存する作業」、`preparation`→「準備作業（PL が指定）」 | 「未指定（PL の指定待ち）」 |
| いまの扱い | `continuation` | `CONTINUATION_PRESENTATION`（`labels.ts:33-49`） | — |
| 待っている判断 | `pendingRequestId` | 「依頼を開く」ボタン（押すと `onSelect(id)` で右の Brief に出す） | 「—」 |

#### 1.3.3 Decision Brief（DecisionBrief, `request-detail.tsx:46-172`）

4 つのまとまりに分けて、この順に出します（`h4` 見出し）。

| まとまり | 項目 | 出どころ | 空・不明 |
|---|---|---|---|
| 何を判断するか | 判断してほしいこと | `question` | — |
| | 目的 | `purpose` | null/未定義なら「情報未確認」（`UNCONFIRMED`, `request-detail.tsx:34`, `:58`） |
| | 判断の種類 | `decisionTypeLabel(decisionType)` | — |
| | 案件 / タスク | `projectRef` と `taskRef`（あれば ` / taskRef`） | タスクが無ければ案件だけ |
| 選択肢と根拠 | 選択肢 | `options` を箇条書き＋「同格に並べています。このツールは、どれが推奨かを決めません。」 | 「登録なし」 |
| | 出典 | `view.sources`（閲覧者が読めるものだけ）の `title` | 「添付なし」（何も付けていない場合と、付けたが読めない場合を区別しない。テスト `dfi-sources.test.tsx:181`） |
| リスクと期限 | 条件 | `riskFlags` を `RISK_LABEL`（`labels.ts:69-75`）で「・」区切り | 「なし」 |
| | 期限 | `formatDateTime(dueAt)`＋期限超過バッジ | — |
| | 判断しない場合の影響 | `impactIfUndecided` | 「情報未確認」 |
| 段階と権限 | 分類（ポリシー版 `policyVersion`） | `classification` | `classification` が null なら「提出すると分類されます。」、`needs_policy_review` なら「未確定（ポリシーの確認が必要）」、`proposedLevel` があれば `LEVEL_LABEL`（`labels.ts:62-67`）、無ければ「未確定」。版が無ければ「—」 |
| | （担当） | `ownerRole` / `escalationOwnerRole` | 「（担当: X / 次の担当: Y）」。`ownerRole` が無ければ何も付けない |
| | 理由 | `reasonCodes` を `REASON_LABEL`（`labels.ts:77-87`）で「・」区切り | 空なら行ごと出さない |
| | まだ確認が必要なこと | `unresolvedConditions` を「・」区切り | 「登録された条件はありません」 |
| | 版 | 「第 `revision` 版」 | — |
| | 審査者からの一言 | `reviewNote` | null なら行ごと出さない |

Brief の上のカード（`request-detail.tsx:297-307`）には、状態バッジ、「あなたの依頼」または「依頼者: `requesterRef`」、サーバーが返す `view.disclaimer`（`role="note"`）を出します。

#### 1.3.4 状態の履歴（History, `request-detail.tsx:174-233`）

自分の依頼のときだけ出ます（`request-detail.tsx:520`）。列は 日時（`formatDateTime`）/ 操作（`EVENT_LABEL`, `labels.ts:109-118`。未知はそのまま）/ 操作者（`actorRef`。`delegationId` があれば「代理（委任 `delegationId`）」を添える）/ 状態の変化（`旧ラベル → 新ラベル`）/ 版。空なら「まだ提出されていません。」。注記「履歴には、いつ・誰が・どの状態に変えたかだけを残します。書かれた問いや理由の本文は残しません。」

#### 1.3.5 監査（AuditPanel, 管理者のみ, `dfi-workspace.tsx:30-78`）

列: 日時 / ロール（`DFI_ROLE_LABEL`）/ 操作者（`actorId`）/ 操作（`AUDIT_ACTION_LABEL`, `labels.ts:120-128`。未知はコードのまま）/ 結果（「✓ 許可」「✕ 拒否」）/ 対象（`targetId` か「—」）。`detail` は表示しません。

### 1.4 操作

| 操作 | 表示条件 | ハンドラ | API（ブラウザ→BFF） | 本文 | キャッシュ | 画面の結果 |
|---|---|---|---|---|---|---|
| ロールの切替 | 常に | `apply(nextRole, "")`（`identity-switch.tsx:34-37`, `:49`） | なし | — | ページ再読み込み（`window.location.reload()`） | 新しいロールで全体を読み直し。操作者 ID は空（＝既定の `demo-<role>`）に戻る |
| 操作者 ID の変更 | 常に | 入力中はローカル state、`onBlur` で値が変わっていれば `apply(role, actor)`（`identity-switch.tsx:64-67`） | なし | — | 再読み込み | 同上 |
| 下書きとして作る | 管理者以外 | `create.mutate()`（`new-request-form.tsx:248-277`, `:320-326`） | `POST /api/dfi/requests` | `{ decisionType, dueAt: new Date(dueAt).toISOString(), options, sourceRefs, projectRef(trim), question(trim), riskFlags, [purpose], [impactIfUndecided], [taskRef] }`。任意の 3 つは trim して空なら**キーごと送らない** | 成功で `["dfi-requests"]` を invalidate | 入力欄（案件・タスク・期限・判断の種類以外）を空に戻し、作った依頼を右に開く（`onCreated` → `setSelected`） |
| 依頼を選ぶ | 受信箱の行・作業パネルの「依頼を開く」 | `setSelected(id)` | — | — | — | `RequestDetail key={id}` を作り直す |
| 提出する | 自分の依頼 かつ `draft` | `run({kind:"submit"})` | `POST /api/dfi/requests/{id}/submit` | なし | 下記「操作の後」 | — |
| 取り消す | 自分 かつ `draft` | `run({kind:"cancel"})` | `POST …/cancel` | なし | 同 | — |
| 情報を足して再提出する | 自分 かつ `needs_information` | `setAnswer({...現在の内容})`（`request-detail.tsx:392-403`）。期限は `localInput(new Date(dueAt))` でローカル時刻の入力値に戻す | なし | — | — | `JudgmentFields`（`idPrefix="dfi-answer"`）を開く |
| 修正して再提出する | 上の欄を開いた後 | `run({kind:"resubmit", content})`（`request-detail.tsx:360-381`） | `POST …/resubmit` | `RevisionContent`（`projectRef`・`taskRef` を除いた NewJudgment。任意 2 項目は空ならキーなし） | 同 | — |
| 取り下げる | 自分 かつ `pending_review` / `needs_information` / `escalation_requested` | `run({kind:"withdraw"})` | `POST …/withdraw` | なし | 同 | — |
| 期限超過のため、次の担当に依頼する | 自分 かつ `pending_review`。押せるのは `view.overdue` のときだけ | `run({kind:"escalate", reason:"due_date_passed"})` | `POST …/escalate` | `{ reason: "due_date_passed" }` | 同 | 期限前は「期限を過ぎると、次の担当に依頼できます。待つだけでは合意にはなりません。」 |
| 合意を記録する | `view.canReview` | `run({kind:"record-agreement", expectedRevision: r.revision})` | `POST …/record-agreement` | `{ expectedRevision }` | 同 | — |
| 見送りを記録する | `canReview`。理由が空なら押せない | `run({kind:"record-decline", expectedRevision, reason})` | `POST …/record-decline` | `{ expectedRevision, reason }` | 同 | — |
| 情報を依頼する | `canReview`。理由が空なら押せない | `run({kind:"request-info", reason})` | `POST …/request-info` | `{ reason }` | 同 | — |

**操作の後**（`request-detail.tsx:258-271`）:

1. 理由欄と再提出欄を空に戻す。
2. `["dfi-requests"]` を invalidate（受信箱を読み直す）。
3. 応答の `updated.isMine` が真なら `["dfi-request", id]` と `["dfi-history", id]` を invalidate（自分の依頼は読み直す）。
4. 偽（審査者）なら、応答を `finished` に保存し、詳細の問い合わせを止める（`enabled: finished === null`, `:241`）。審査が終わった依頼は審査者の一覧・閲覧範囲から外れるため、再取得すると 404 になる前提です。画面には「操作を記録しました。状態が変わったため、この画面はここで固定されます。…審査が終わった依頼は、依頼者だけが見られます。」（`:309-313`）。

全操作は 1 つの `act` mutation を共有し、実行中（`busy`）は全ボタンが押せません。

### 1.5 状態管理

| 種類 | キー・名前 | 中身 | 参照 |
|---|---|---|---|
| Query | `["dfi-features"]` | `{ dfi, analytics }`、`staleTime: Infinity` | `dfi-workspace.tsx:256-260` |
| Query | `["dfi-requests"]` | `RequestView[]` | `dfi-workspace.tsx:158-162` |
| Query | `["dfi-tasks"]` | `TaskView[]`（UI-22 と共有） | `dfi-workspace.tsx:81-85` |
| Query | `["dfi-request", id]` | `RequestView` | `request-detail.tsx:240-245` |
| Query | `["dfi-history", id]` | `JudgmentEvent[]` | `request-detail.tsx:175-179` |
| Query | `["dfi-sources"]` | `SourceView[]`（作成・再提出の両方） | `new-request-form.tsx:83-87` |
| Query | `["dfi-audit"]` | `DfiAuditEvent[]`（`limit=100`） | `dfi-workspace.tsx:31-35`, `lib/api/dfi.ts:427-435` |
| Local | `selected` | 開いている依頼 ID | `dfi-workspace.tsx:261` |
| Local | `projectRef`（既定 `"project-demo-a"`）, `taskRef`（既定 `""`）, `fields` | 作成フォーム | `new-request-form.tsx:235-246` |
| Local | `finished`, `reason`, `answer` | 詳細の操作 | `request-detail.tsx:239`, `:246-256` |
| Local | `actor`（編集中の操作者 ID） | | `identity-switch.tsx:30` |
| External store | sessionStorage `dfi-role` / `dfi-actor`、イベント `dfi-identity-change` と `storage` | `useSyncExternalStore` で購読。SSR 時は `"member"` / `""` | `identity-switch.tsx:15-29`, `lib/api/dfi.ts:181-228` |

作成フォームの初期値: 期限は今から 48 時間後のローカル時刻（`inTwoDays()`, `new-request-form.tsx:44-46`）、判断の種類は `DECISION_TYPES[2]`＝`verification_scope_change`（検証対象の範囲の変更, `:239`）。

### 1.6 状態ごとの表示

| 状態 | 表示 | 参照 |
|---|---|---|
| フラグ読み込み中 | 「読み込み中…」（`role=status`） | `dfi-workspace.tsx:279-283` |
| フラグ OFF（`dfi: false`、または features ルートの失敗・例外） | カード「この環境では、判断フローはまだ有効になっていません。」（`role=note`）のみ。ほかの API は呼ばない（テスト `dfi-workspace.test.tsx:100`） | `dfi-workspace.tsx:285-289`, `lib/api/dfi.ts:317-328` |
| 受信箱 読み込み中 | 「読み込み中…」 | `:174-178` |
| 受信箱 空 | 「いま見られる依頼はありません。」 | `:179-181` |
| 何も選んでいない | 「左の受信箱から依頼を選ぶと、ここに Decision Brief（…）が出ます。」 | `:312-315` |
| 詳細 読み込み中 | 「読み込み中…」 | `request-detail.tsx:280-285` |
| 各種エラー | `dfiErrorText(error, 既定文)` を `role=alert` で | 下表 |

`dfiErrorText` の対応（`lib/api/dfi.ts:247-273`。上から順に判定）:

| 条件 | 文言 |
|---|---|
| code `DFI_ACTOR_NOT_PERMITTED` | この依頼は、あなたの立場では審査できません。 |
| code `DFI_AUTHORITY_NOT_FOUND` | 次の担当が登録されていないため、エスカレーションできません。依頼は審査待ちのままです。 |
| code `DFI_INVALID_TRANSITION` | いまの状態では、この操作はできません。 |
| code `DFI_REQUEST_REVISED` | 依頼が更新されました。最新の内容を見直してから、もう一度操作してください。 |
| code `DFI_SOURCE_NOT_AVAILABLE` | 選んだ出典は使えません。選び直してください。 |
| code `DFI_AUTH_NOT_CONFIGURED` | この環境では本人確認がまだ設定されていないため、判断フローは使えません。 |
| 404 | その依頼は見つかりませんでした。 |
| 403 | このロールには、この操作は許可されていません。 |
| 422 | 入力内容を確認してください。 |
| 401 | ロールと操作者IDを指定してください。 |
| それ以外 | 呼び出し側の既定文（「読み込みに失敗しました。」「依頼を作れませんでした。」「操作に失敗しました。」など） |

- BFF 自身の拒否（`ORIGIN_NOT_ALLOWED` 403、`AUTH_NOT_CONFIGURED` 401、`NOT_FOUND` 404）は、コードの表に無いため状態コードの行で訳されます（不整合 2）。
- `/dfi` の受信箱・作業パネル・監査には「再試行」ボタンがありません（UI-21・22 にはある）。

### 1.7 検証とガード

- 「下書きとして作る」は、問いが空白のみ・案件が空白のみ・期限が空・選択肢に問題がある、のどれかで押せません（`new-request-form.tsx:279-283`）。
- 選択肢の検証 `optionsProblem`（`new-request-form.tsx:33-42`）: 空行を除いて 5 つを超える→「選択肢は 5 つまでです。」、重複→「同じ選択肢が重複しています。」、1 つが 500 文字超→「1 つの選択肢は 500 文字までです。」。問題があれば欄の下に `role=alert` で出す。
- 文字数: 問い `maxLength=500`、目的・影響 `MAX_BRIEF_TEXT=500`、案件・タスク `maxLength=64`。選択肢の textarea には `maxLength` がありません（行ごとの 500 文字はロジックで判定）。
- 期限が過去かどうかは画面では確かめません（サーバー任せ。サーバーの規則は未確認）。
- 再提出ボタンも同じ条件（問い・期限・選択肢）で止めます（`request-detail.tsx:353-359`）。
- 見送り・情報の依頼は理由必須（`hasReason`, `:291`, `:480`, `:493`）。合意の記録は理由不要。
- 楽観ロック: 合意・見送りは `expectedRevision: r.revision` を送り、ずれたら `DFI_REQUEST_REVISED` の文言になる（テスト `dfi-workspace.test.tsx:278`）。
- 自分の依頼が審査できない理由の注記（`NOT_REVIEWABLE_NOTE`, `request-detail.tsx:36-44`）: `needs_policy_review` なら「該当するポリシーが無い（または衝突している）ため、この道具では審査できません。…」、`proposedLevel === "l4"` なら「正式な承認の導線に回す種類のため、この道具では記録できません。」。
- 審査ボタン群は `view.canReview`（サーバーの判定）だけで出し分けます。画面側でロールを見て隠すことはしません（管理者だけは受信箱ごと出さない）。
- `IdentitySwitch` の操作者 ID 入力には `pattern="[A-Za-z0-9_.:@\-]*"` がありますが、フォームの送信ではなく `onBlur` で反映するため、パターンは効きません（不整合 3）。

### 1.8 アクセシビリティ

- 各セクションは `aria-labelledby` で見出しに結び付け、表は `caption.sr-only` と `th scope="col"`。
- 受信箱の問いは `button` で、選択中を `aria-pressed` で示す。
- 状態は記号＋文言（`StatusBadge` で記号は `aria-hidden`）。色だけに頼らない。
- 依頼の詳細は `role="region" aria-label="依頼の詳細"`。
- 失敗は `role=alert`、完了・読み込みは `role=status`、注意書きは `role=note`。
- ロール切替は `role="group" aria-label="ロールの切替（デモ用）"`。

### 1.9 禁止事項の実装

- 「承認」という語を状態に使わない（`labels.ts:12` のコメント「No label here says "approved"」）。合意は「合意を記録済み」。
- リスクの条件（契約・予算・人事・個人情報・セキュリティ）を 1 つでも選ぶと「この道具では記録せず、正式な承認の導線に回します」（`new-request-form.tsx:193-195`）。L4 は「正式な承認の導線へ（ここでは記録しません）」。
- 選択肢は「同格に並べています。このツールは、どれが推奨かを決めません。」（`request-detail.tsx:81-83`）。
- 入力欄の注記で、健康・家庭・面談内容・性格や感情の推測・実名を書かないよう求める（`new-request-form.tsx:102-104`）。目的と影響は「依頼者と、依頼を読める審査者だけに見えます。履歴・監査・集計には写しません。」（`:127-131`）。
- 管理者は依頼の中身を見られず、監査の記録だけ（`dfi-workspace.tsx:39-41`, `:296-297`）。
- 点数・割合・バーは出さない（テスト `dfi-workbench.test.tsx:177`）。

---

## 2. UI-21 判断の規則と委任 `/dfi/policies`

### 2.1 画面 ID・URL・目的

UI-21 Decision Rights Matrix。読み取り専用。どの判断を、誰が、どの段階で行うか（規則）と、委任の台帳を、**正本の写し**として見せる。「規則や委任は、この画面から変えられません。AI は承認も委任もしません。」（`policies-view.tsx:302-305`）。

### 2.2 構成部品

```
PoliciesView                         features/dfi/policies-view.tsx:269
├─ AppRail
├─ header > IdentitySwitch            features/dfi/identity-switch.tsx:23
└─ [dfi]
    ├─ PolicySection                  policies-view.tsx:55
    │   ├─ section#dfi-rules  … SourceLine(id="dfi-policy-source", source)  :45
    │   ├─ section#dfi-formal … L4 正式な承認の導線
    │   └─ section#dfi-change … 無効ボタン「規則の変更を提案する」
    ├─ DelegationSection              policies-view.tsx:184
    │   └─ SourceLine(id="dfi-delegation-source", source)
    └─ 「判断の依頼と記録へ戻る」リンク（/dfi）
```

`SourceLine` の props は `id`（data-testid）と `source: CopySource`（`sourceLabel`, `sourceVersion`, `sourceUpdatedOn`, `copiedOn`）。

### 2.3 表示項目

規則の見出し: 「判断の規則（版 `policyVersion`・`asOf` 時点）」（`data-testid="dfi-policy-version"`）。続いて出どころの行（「出どころ: X（正本の版 Y・正本の更新 Z・写した日 W）。ここにあるのは 読み取り専用の写しで、正本ではありません。」, `:45-53`）とサーバーの `note`。

食い違い（`needsReview`）: 1 件以上なら `tste-error` で「要確認（有効な規則どうしが食い違っている判断の種類）: …」、0 件なら「有効な規則どうしの食い違いは、見つかっていません。」（`:94-103`）。

規則の表（`:104-144`, `data-testid="dfi-rule"`）:

| 列 | 出どころ | 整形 | 空 |
|---|---|---|---|
| 判断の種類（行見出し `th scope=row`） | `decisionType` | `decisionTypeLabel` | — |
| 段階 | `level` | `LEVEL_LABEL` | — |
| 判断する立場 | `ownerRole` | `owner()`: `OWNER_LABEL` か値そのもの | null なら「正式な承認の導線（この画面には記録しません）」（`:39-42`） |
| エスカレーション先 | `escalationOwnerRole` | `owner()` | null なら「情報未確認」 |
| 確認する条件 | `confirmConditions` | 「、」区切り | 「なし」 |
| 期間 | `validFrom`, `validUntil` | 「A から B」 | `validUntil` が null なら「期限なし」 |
| 状態 | `standing` | `RULE_STANDING`: in_force→有効, not_yet→開始前, ended→終了（`:26-30`） | — |
| 委任 | `delegable` | 真なら「できる（L3 まで）」、偽なら「できない」 | — |

L4 のカード（`:147-161`）: 「次の印が 1 つでも…L4 は、**委任できません**。このツールは、承認の記録をしません。」＋`formalRoute.triggers` を `RISK_LABEL` で列挙＋「規則の識別子: `formalRoute.ruleId`」。

委任の台帳（`:225-265`, `data-testid="dfi-delegation"`）: 委任する立場（`owner(delegatorRole)`）/ 代わりに審査する人（`delegateRef`）/ 案件 / 上限（`LEVEL_LABEL[maxLevel]`）/ 期間（`formatDateTime(validFrom)` から `formatDateTime(validUntil)`）/ 根拠（`basis`）/ 状態（`DELEGATION_STANDING`: active→いま有効、not_started→開始前、ended→期間が終了、revoked→取り消し済み, `:32-37`）。空なら「記録された委任は、ありません。」。

### 2.4 操作

| 操作 | ハンドラ | API | 結果 |
|---|---|---|---|
| ロール・操作者の切替 | `IdentitySwitch`（§1.4） | — | 再読み込み |
| 規則の再試行 | `policy.refetch()`（`:74`） | `GET /api/dfi/policies` | 403 以外のエラー時だけボタンが出る |
| 台帳の再試行 | `list.refetch()`（`:214`） | `GET /api/dfi/delegations` | 403 以外のエラー時 |
| 規則の変更を提案する | `disabled`（常に）。`title`「この画面からは、規則を変えられません」、`aria-describedby` で「提案の受け付けは、まだありません（別の承認が先です）。」 | なし | 押せない（`:168-178`） |

BFF の DFI ルートには PUT/PATCH/DELETE が無く、規則・委任をブラウザから変える経路はありません（テスト `dfi-proxy.test.ts:71`）。

### 2.5 状態管理

| キー | 内容 | 備考 |
|---|---|---|
| `["dfi-features"]` | フラグ | `staleTime: Infinity` |
| `["dfi-policy"]` | `PolicyView` | `staleTime: 0`。retry は既定（TanStack の既定回数。値はアプリの QueryClient 設定次第で、この章では未確認） |
| `["dfi-delegations", role]` | `DelegationList` | `retry: false`。ロールをキーに含めるのはこの画面だけ |

### 2.6 状態ごとの表示

| 状態 | 規則 | 台帳 |
|---|---|---|
| 読み込み中 | 「読み込み中…」 | 「読み込み中…」 |
| 403 | `dfiErrorText` →「このロールには、この操作は許可されていません。」再試行なし（「A refusal does not change by asking again.」, `:68-69`） | 見出しを残したまま「この立場では、委任の台帳は見られません。審査する立場（PL・同僚レビュー担当・スポンサー）だけが見られます。」（`role=note`、エラー扱いにしない, `:203-210`） |
| その他のエラー | 文言＋「再試行」 | 文言＋「再試行」 |
| フラグ OFF | 「この環境では、判断フローはまだ有効になっていません。」のみ。API を呼ばない | 同左 |

e2e では、メンバーは規則を読めるが台帳は読めず、管理者は両方読めない（規則は再試行なしの拒否）ことを確かめています（`tests/e2e/dfi-screens.spec.ts:68`, `:82`）。

### 2.7 検証とガード・アクセシビリティ・禁止事項

- 入力欄は IdentitySwitch 以外にありません。
- 表は `caption.sr-only`、行見出しは `th scope="row"`。L4 の印は `ul aria-label="L4 になる印"`。
- 写しであることを明示（`SourceLine`）。「承認」の語・点数・順位・割合を使わない（テスト `dfi-policies.test.tsx:284`）。エスカレーション先が無い規則は推測で埋めず「情報未確認」（テスト `:136`）。

---

## 3. UI-22 判断待ちの間の業務 `/dfi/continuity`

### 3.1 画面 ID・URL・目的

UI-22 Work Continuity Planner。判断を待つ間にどの作業を進められるかを、5 つの列に分けて見せる。PL は作業ごとの計画（依存・必要な権限・期限）を書ける。「作業の開始・割り当て・代わりの担当の決定は、ここからはできません。人についての見込みや点数は、出しません。」（`continuity-view.tsx:323-325`）。

### 3.2 構成部品

```
ContinuityView                       features/dfi/continuity-view.tsx:290
├─ AppRail
├─ header > IdentitySwitch
└─ [dfi]
    ├─ 説明（2 段落）
    ├─ Board                          continuity-view.tsx:221
    │   └─ section.continuity-column × 5（COLUMNS の順）
    │       └─ TaskCard props: item   continuity-view.tsx:162
    │           └─ [role === "pl"] PlanForm props: item   continuity-view.tsx:71
    └─ 「判断の依頼と記録へ戻る」
```

### 3.3 表示項目

列（`COLUMNS`, `continuity-view.tsx:35-65`。この順）:

| 列 ID | 見出し | 注記（要約） |
|---|---|---|
| `waits_for_judgment` | 判断を待つ | 判断の結果に依存する作業。判断が出るまで進めない |
| `safe_preparation` | 判断を待たずに進められる準備作業 | PL が「準備作業」と指定したものだけ |
| `unknown_dependency` | 依存が不明のため止める | 作業の種類を PL がまだ指定していない。推測せずに止める |
| `no_pending_judgment` | 判断待ちなし | 待っている判断は無い。進めてよいかはこの画面では確かめない |
| `ready` | 実行できる | 計画が揃い、先行作業に判断待ちが無く、期限内のものだけ |

列の振り分け `columnOf`（`:68-69`）: `readiness.state === "ready"` なら必ず `ready`、それ以外は `continuation` の値。1 つの作業は 1 列だけ。見出しの横に「（N 件）」（`data-testid="continuity-count"`）。この件数は作業の数で、人の数ではありません。空の列は「該当する作業は、ありません。」。

作業カード（`TaskCard`, `:162-219`）:

| 項目 | 出どころ | 空・不明 |
|---|---|---|
| タイトル / `taskId`・`projectRef` | `task` | — |
| 作業の種類 | `WORK_KIND_LABEL[workKind]` | 「未指定（PL の指定待ち）」 |
| 必要な権限 | `plan.requiredLevel` → `LEVEL_LABEL` | 計画が無ければ「情報未確認」 |
| 期限 | `plan.dueOn`（文字列のまま） | 「情報未確認」 |
| ほかの作業への依存 | `plan.dependsOn` を「、」区切り。空配列は「なし」 | 計画が無ければ「情報未確認」 |
| 実行できるか（`data-testid="continuity-readiness"`） | `readiness` | `ready` なら「実行できる」、`unknown` なら「不明のため止める：理由…」、`blocked` なら「止める：理由…」。理由は `REASON_LABEL`（`:24-32`）を「、」区切り |
| 待っている判断 | `pendingRequestId` があれば「判断の依頼と記録で見る」（`/dfi` へのリンク。依頼 ID は渡さない） | 無ければ行ごと出さない |

### 3.4 操作（PL だけ）

`PlanForm`（`:71-160`）は `<details>`「計画を書く・変える（PL）」の中のフォームです。

| 操作 | ハンドラ | API | 本文 | キャッシュ | 結果 |
|---|---|---|---|---|---|
| 計画を保存する（submit） | `save.mutate()` | `POST /api/dfi/tasks/{taskId}/plan` | `{ dependsOn: 入力を /[,、\s]+/ で分割し trim・空除去, dueOn, requiredLevel }` | 成功で `["dfi-tasks"]` を invalidate | 列が変わりうる |
| 計画を消す（不明に戻す） | `clear.mutate()` | `POST /api/dfi/tasks/{taskId}/plan/clear` | なし | 同 | 計画が無いときはボタン自体を出さない |

- 必要な権限は `l1`〜`l3` だけを選べ、L4 は選べない（注記「L4（正式な承認）は選べません。書かなければ『不明』で、止まったままです。」）。既定は `l2`、既存の計画があればその値。
- 期限は `type="date"` かつ `required`、空なら保存ボタンを押せない。
- PL かどうかは画面では `useDfiRole() === "pl"` で判定（`:164`, `:216`）。最終判断はサーバーです。
- 失敗は `save.error ?? clear.error` を `dfiErrorText(…, "保存できませんでした。")` で表示。

### 3.5 状態管理

| キー | 備考 |
|---|---|
| `["dfi-features"]` | |
| `["dfi-tasks"]` | `retry: false`, `staleTime: 0`。UI-03 の作業パネルと同じキー |
| Local（PlanForm） | `dependsOn`（文字列）, `level`, `dueOn` |

### 3.6 状態ごとの表示

| 状態 | 表示 |
|---|---|
| 読み込み中 | 「読み込み中…」 |
| 403（管理者など） | `dfiErrorText` の文言、再試行なし（`:234-246`） |
| その他のエラー | 文言＋「再試行」 |
| 作業 0 件 | 「表示できる作業は、ありません。」（`role=note`） |
| フラグ OFF | 「この環境では、判断フローはまだ有効になっていません。」。作業を読まない（テスト `dfi-continuity.test.tsx:325`） |

### 3.7 アクセシビリティ・禁止事項

- 列は `section aria-labelledby`、フォームは `label htmlFor` と `id`（`${taskId}-deps` など）で結ぶ。
- 止める理由を文言で示し、色だけに頼らない（テスト `dfi-continuity.test.tsx:118`）。
- 「準備作業」と明示された作業だけを「進められる」とし、未分類の作業は止める（`labels.ts:32` のコメント「Blocked is the default」）。
- 作業の開始・割当・代替要員の提案は無い。点数・割合・見積り・推奨も無い（テスト `:264`, `:279`）。

---

## 4. UI-23 判断の流れの集計 `/dfi/analytics`

### 4.1 画面 ID・URL・目的

UI-23 Decision Bottleneck Analytics。判断の種類ごとに、提出・審査中・記録済み・取下げ・期限超過・エスカレーション・差戻し・記録までの時間の中央値と「見直す場所」を出す。人・役割・審査者ごとの数字は作らない。読めるのは PL とスポンサー（画面側の判定）。

### 4.2 構成部品

```
AnalyticsView                    features/dfi/analytics-view.tsx:116
├─ AppRail
├─ header > IdentitySwitch
├─ [analytics && (pl|sponsor)] AnalyticsPanel   analytics-view.tsx:25
└─ 「判断の依頼と記録へ戻る」（フラグにかかわらず常に出る）  :162-164
```

`AnalyticsPanel` は export されていますが、この章の範囲では `AnalyticsView` からだけ使われています。

### 4.3 表示項目

- 注記: 「判断の種類ごとの集計だけです。…少数のセルは、人が特定されないよう非表示にします。全体の合計は、非表示のセルを逆算できてしまうため出しません。」（`:35-37`）。**小セル秘匿の注記**です。
- `report.notice` があれば `tste-warning role=note` で表示（しきい値が未決定のときの知らせなど。文言はサーバー由来）。
- 期間（`data-testid="dfi-analytics-period"`）: `periodStart` と `periodEnd` が両方あれば「対象期間（提出日）: A 〜 B」、無ければ「対象期間: 集計できる依頼がまだありません」。
- 表（`:59-110`）:

| 列 | 出どころ | 整形 |
|---|---|---|
| 判断の種類 | `decisionType` | `decisionTypeLabel` |
| 提出 / 審査中 / 記録済み / 取下げ / 期限超過 / エスカレーション / 差戻し（追加情報の依頼） | `submitted` / `open` / `recorded` / `withdrawn` / `overdue` / `escalated` / `returned` | `shown(n)`: null は「非表示」、それ以外は数字（`:31`）。**0 と非表示を区別する**（テスト `dfi-analytics.test.tsx:127`） |
| 記録までの時間の中央値（時間） | `medianHoursToRecord` | null は「—」、数はそのまま（丸めは画面ではしない） |
| 見直す場所 | `attention` | `ATTENTION_LABEL`（`:19-23`）を「／」区切り。空・null は「—」 |

- `suppressed: true` のセルは、種類名のあと 9 列を結合して「件数が少ないため、人が特定されないよう非表示にしています。」（`:78-84`）。
- `minCell` と `thresholdDecided` は型にありますが、画面には出しません（不整合 9）。
- 全体の合計行はありません。

### 4.4 操作・状態管理

操作は IdentitySwitch と戻るリンクだけ。Query は `["dfi-features"]` と `["dfi-analytics"]`（`staleTime: 0`）。

### 4.5 状態ごとの表示

| 状態 | 表示 |
|---|---|
| フラグ読み込み中 | 「読み込み中…」 |
| `analytics: false`（DFI 本体が OFF でも同じ。features ルートが `dfi && analytics` を返すため） | 「この環境では、判断の流れの集計はまだ有効になっていません。」 |
| 有効だがロールが PL/スポンサー以外 | 「この集計を見られるのは、PL とスポンサーのロールです。」（API を呼ばない） |
| 集計の取得エラー | `dfiErrorText(…, "読み込みに失敗しました。")` |
| セル 0 件 | 「集計できる依頼がまだありません。」 |

UI-03 からの導線: `analytics && (pl || sponsor)` のときだけ、受信箱の下に「判断の種類ごとの滞留・期限超過・差戻しの集計は 判断の流れの集計 にあります（人ごとの数字はありません）。」（`dfi-workspace.tsx:319-326`, `data-testid="dfi-analytics-link"`）。

### 4.6 禁止事項

人・審査者の列、順位、%、スコアを出さない（e2e `tests/e2e/v7-readonly.spec.ts:123-128` が列見出しに「担当者|審査者|氏名|順位|ランキング」、本文に「%|％|スコア」が無いことを確認）。

---

## 5. UI-02／UI-12 案件の文脈と、役立つ資料 `/tci`

### 5.1 画面 ID・URL・目的

- UI-02 Team Context（`/tci`）と、その中の UI-12 Project Onboarding（「最初の 30 日」, D19）。
- 自分が参加している案件の「目的・担当・決まっていること・必読資料・レビューの方法」を出典つきで読み、担当に役立つ資料の推薦を見て反応し、案件に入ってからの 30 日の自分用チェックリストを持つ。「ここでの表示は、評価や配置には使われません。」（`tci-workspace.tsx:614-616`）。

### 5.2 構成部品

```
TciWorkspace                                   features/tci/tci-workspace.tsx:578
├─ AppRail
├─ header > IdentitySwitch（TCI 版）            tci-workspace.tsx:52
└─ [tci]
    ├─ 説明 2 段落（tci-scope-note）
    ├─ Projects                                tci-workspace.tsx:522
    │   ├─ 案件の select（2 件以上のときだけ）
    │   ├─ BriefPanel   props: projectId  key=`b-${actor}-${current}`   :130
    │   │   └─ Block × blocks  props: block                              :92
    │   │       └─ Source props: evidence                                :81
    │   ├─ OnboardingPanel props: projectId key=`o-…`   features/tci/onboarding-panel.tsx:224
    │   │   ├─ Phase × 4  props: busy, onRemove, onTick, phase           :85
    │   │   │   └─ Item props: busy, item, onRemove, onTick              :36
    │   │   ├─ AddOwn props: disabled, left, onAdd                       :128
    │   │   └─ Reset  props: disabled, onReset                           :185
    │   └─ RecommendationsPanel props: projectId key=`r-…`              :337
    │       ├─ SettingsPanel props: projectId                            :283
    │       ├─ Card × items  props: item, given, saving, onGive          :218
    │       │   └─ Why props: id（開いたときだけ）                         :169
    │       └─ 隠した資料（details）
    └─ /tci/assets へのリンク（data-testid="tci-assets-link"）
```

`key` に `actor` と案件 ID を含めるため、利用者や案件を変えると 3 つのパネルが作り直されます。

### 5.3 表示項目

#### 5.3.1 これまでの経緯（BriefPanel）

- 見出し「`projectName`：これまでの経緯」。
- ブロック（サーバーの `blocks` の順）。記号は `BLOCK_GLYPH`（`:40-46`）: goal_and_context ●, my_assignments ○, decisions ◆, must_read ▲, review_method ■（`aria-hidden`）。
- ブロックの状態（見出しの外, `data-testid="tci-block-status"`）: 項目が 1 件以上なら「出典あり N 件」、0 件なら「情報未確認」（`:105-112`）。
- 項目: `item.text` と、その下に「出典: `title`・版 `version`・更新 `updatedAt`」（`Source`, `:81-90`）。
- 項目 0 件のブロックは `block.note ?? "情報未確認"`。出典のない文を代わりに書かない。
- 末尾: 「`disclaimer` 方針 `policyVersion`・`asOf` 時点」。
- `accessScope`、`unknownFields` は表示しません。

#### 5.3.2 役立つ資料（RecommendationsPanel・Card）

| 項目 | 出どころ | 整形 |
|---|---|---|
| 見出し | `itemLabel`（種類のタグ）＋`title` | |
| 理由タグ | `reasonCodes` | `REASON_LABEL`（`:34-38`）: KNOWLEDGE_REUSE→再利用できる資料、PROJECT_ONBOARDING→参画したばかり、TASK_SKILL_RELEVANCE→担当スキルに関連 |
| 理由の文 | `reasonText` | そのまま |
| 再利用の承認 | `reuseStatus === "permitted"` のときだけ「再利用が承認済みの資料です。」 | それ以外は何も出さない |
| 出典 | `evidence[]` | `Source`。`expiresAt` があれば「・X まで」 |
| なぜこれが出ていますか | `GET …/recommendations/{id}/explanation` の `why[]`（箇条書き）と `unknownFields[]`（薄字の段落） | 開いたときだけ読む |
| 反応ボタン | `FEEDBACK_ORDER`: 役に立った / 不要 / 誤情報 | 押した反応は `aria-pressed=true` |

- 0 件なら「いま、出せる資料はありません。」。`hasMore` なら「ほかにも候補があります。表示は 5 件までです。」（5 は画面の固定文。不整合 10）。
- `hidden` が 1 件以上なら `<details>`「隠した資料（N 件）」に、`itemLabel`・`title` と「一覧に戻す」ボタン（`data-testid="tci-hidden"`）。
- `permissionScope` と `taskId` / `taskTitle` は表示しません。

#### 5.3.3 一覧に出す種類（SettingsPanel）

`fieldset`「一覧に出す種類」にチェックボックス 2 つ: `knowledge`→「資料・テンプレート」、`work`→「参画時の必読資料」（`KIND_LABEL`, `:213-216`）。注記「あなたの一覧にだけ効きます。…通知は送りません（通知の仕組みは、まだありません）。」

#### 5.3.4 最初の 30 日（OnboardingPanel）

| 項目 | 出どころ | 整形・空 |
|---|---|---|
| 見出し | `dayNumber` | 数があれば「（参画 N 日目）」、null なら「（参画日は、これからです）」 |
| 件数（`data-testid="tci-onb-count"`） | 全フェーズの `items` | 「チェック済み 済 / 全」（`summary`, `:219-222`）。割合やバーにはしない |
| 本人だけの注記（`data-testid="tci-onb-private"`） | `plan.note`（サーバー文。e2e では「PL・管理者を含め、ほかの人には見えず」を含む） | |
| 30 日経過 | `dayNumber !== null && !withinWindow` | 「参画から 30 日を過ぎています。計画は、見返すためにそのまま残っています。」 |
| フェーズ（4 つ, サーバーの順） | `phase.phase` | `PHASE_LABEL`（`:23-28`）: 1〜3 日目 / 4〜7 日目 / 8〜14 日目 / 15〜30 日目。`current` なら見出しに「いま」と付け、クラス `tci-onb-phase--now` |
| 項目 | `label`＋`detail`（あれば「：detail」） | チェックボックス。`origin === "own"` なら「自分の項目」タグと「消す」ボタン。`evidence[]` があれば出典 |
| 項目 0 件のフェーズ | `phase.note` | |
| 自分の項目を足す | `ownItemsLeft` | 「あと N 個まで足せます。」、0 以下なら「これ以上は足せません（1 案件に 10 個まで）。」 |

### 5.4 操作

| 操作 | ハンドラ | API | 本文 | キャッシュ | 結果 |
|---|---|---|---|---|---|
| 表示する人の切替 | `setTciActor(value)`（`tci-workspace.tsx:64`） | なし | — | 再読み込みはしない。`tci-identity-change` イベントで `useActor()` が変わり、キーに actor を含む全クエリが新しいキーで読み直される | 別のメンバーの画面になる |
| 案件の切替 | `setChosen(id)`（`:560`） | — | — | パネルの key が変わり作り直し | |
| 反応する | `give.mutate({id, label, title})`（`:360-364`, `:475-481`） | `PUT /api/tci/recommendations/{id}/feedback` | `{ label }` | 成功で `["tci-feedback", actor, projectId]` と `["tci-recommendations", actor, projectId]` を invalidate（`:351-359`） | 「誤情報」なら一覧から外れて「隠した資料」へ。状態文「『title』を、あなたの一覧から隠しました。…」 |
| 一覧に戻す | `restore.mutate(id)` | `DELETE /api/tci/recommendations/{id}/feedback` | なし | 同上 | 隠した資料から一覧に戻る |
| 自分の反応をすべて消す | 1 回目で確認表示（`setConfirming(true)`）、「消す」で `clearAll.mutate()` | `DELETE /api/tci/me/feedback` | なし | 成功で確認を閉じ、`give`・`restore` の状態をリセットし、同上を invalidate | 「これまでの反応を、すべて消しました。」 |
| なぜこれが出ていますか | `setOpen(!open)`（`:254-259`） | 開いたとき `GET …/explanation` | — | `["tci-why", actor, id]` | 理由の表示 |
| 種類のチェック | `toggle(kind)` → `save.mutate(新しい配列)`（`:308-311`） | `PUT /api/tci/me/settings` | `{ shownKinds }` | 成功で `["tci-settings", actor]` → `["tci-recommendations", actor, projectId]` の順に invalidate | 一覧が新しい設定に従う。保存中は fieldset ごと `disabled` |
| チェックを付ける・外す | `tick.mutate({done, itemId})` | `PUT /api/tci/projects/{pid}/onboarding/items/{itemId}` | `{ done }` | 応答の `OnboardingPlan` で `setQueryData`（再取得しない） | 件数が変わる |
| 自分の項目を足す | フォーム送信 → `onAdd(phase, trimmed)` → `add.mutate` | `PUT …/onboarding/own-items/{own-xxxxxxxxxxxxxxxx}`（ID は `crypto.getRandomValues` で 8 バイト→16 桁 16 進, `lib/api/tci.ts:448-452`） | `{ phase, text }` | 応答で `setQueryData` | 入力欄は送信直後に空にする（成功を待たない） |
| 自分の項目を消す | `remove.mutate(itemId)` | `DELETE …/onboarding/own-items/{id}` | なし | invalidate（応答本文が無いため） | |
| 最初からやり直す | 1 回目で確認（`Reset`, `:185-217`）、「消す」で `reset.mutate()` | `DELETE /api/tci/projects/{pid}/onboarding` | なし | invalidate | チェックと自分の項目がすべて消える |

- 追加先フェーズの既定は `days_4_7`（`onboarding-panel.tsx:137`）。
- オンボーディングの 4 つの mutation のどれかが実行中（`busy`）なら、チェック・消す・足す・やり直しが押せません。失敗は最初に見つかった mutation のエラーを `tciErrorText(…, "保存できませんでした。")` で出します（`:278`, `:324-328`）。

### 5.5 状態管理

| キー | 内容 | 参照 |
|---|---|---|
| `["tci-features"]` | `{ tci }`、`staleTime: Infinity` | `tci-workspace.tsx:579-583` |
| `["tci-projects", actor]` | `ProjectList` | `:524-528` |
| `["tci-brief", actor, projectId]` | `BriefView` | `:132-136` |
| `["tci-recommendations", actor, projectId]` | `RecommendationList` | `:340-344` |
| `["tci-feedback", actor, projectId]` | `FeedbackList`（押した反応の復元に使う） | `:345-349` |
| `["tci-settings", actor]` | `TciSettings` | `:286-290` |
| `["tci-why", actor, id]` | `Explanation` | `:171-175` |
| `["tci-onboarding", actor, projectId]` | `OnboardingPlan` | `onboarding-panel.tsx:227-232` |
| Local | `chosen`（案件）, `open`（理由）, `confirming`（全消去の確認）, `phase`/`text`（追加）, `asking`（やり直しの確認） | |
| sessionStorage | `tci-actor`、イベント `tci-identity-change` | `lib/api/tci.ts:150-180` |

`useActor` は `features/tci/tci-workspace.tsx:48-50` と `features/tci/onboarding-panel.tsx:32-34` に同じ実装が 2 つあります。

### 5.6 状態ごとの表示

| 状態 | 表示 |
|---|---|
| フラグ読み込み中 | 「読み込み中…」 |
| フラグ OFF | 「この環境では、チームの文脈は、まだ有効になっていません。」のみ。何も読まない（テスト `tci-workspace.test.tsx:72`） |
| 案件 0 件 | 「あなたが参加している案件は、見つかりませんでした。」 |
| 各パネル読み込み中 | 「読み込み中…」（オンボーディングは「最初の 30 日を読み込み中…」） |
| エラー | `tciErrorText`（下表）。オンボーディングだけ見出しを残して「再試行」ボタン付き（`onboarding-panel.tsx:263-274`） |

`tciErrorText`（`lib/api/tci.ts:200-214`）: `TCI_AUTH_NOT_CONFIGURED`→「この環境では本人確認がまだ設定されていないため、チームの文脈は使えません。」、`TCI_ONBOARDING_LIMIT`→「自分で足せる項目は、1 つの案件に 10 個までです。」、404→「見つかりませんでした。」、403→「このロールには、この操作は許可されていません。」、401→「操作者IDを指定してください。」、それ以外は既定文。

### 5.7 検証とガード

- 自分の項目: `maxLength = ONBOARDING_OWN_TEXT_MAX = 80`。trim 後が空、または `ownItemsLeft < 1` なら「足す」を押せず、送信もしない（`onboarding-panel.tsx:146`, `:173`）。上限の最終判断はサーバー（`TCI_ONBOARDING_LIMIT`）。
- 自分の項目の ID は `own-` ＋ 16 桁 16 進で、BFF の正規表現（`app/api/tci/[...path]/route.ts:11`）もこの形以外を通しません。
- 反応ボタンは、その推薦への反応を保存中のときだけ押せない（`saving`, `tci-workspace.tsx:482-484`）。

### 5.8 アクセシビリティ

- ブロックの見出しにはブロック名だけを置き、状態は見出しの外（テスト `tci-workspace.test.tsx:161`）。出典は項目の下の別要素（`small.tci-source`）。
- 反応ボタン群は `role="group" aria-label="「title」への反応"`、押した状態は `aria-pressed`。理由ボタンは `aria-expanded`。
- 「一覧に戻す」「消す」は `aria-label` で対象名を含める（`tci-workspace.tsx:506`, `onboarding-panel.tsx:67`）。
- やり直しの確認は `role="group" aria-label="やり直しの確認"`。

### 5.9 禁止事項の実装

- 「人どうしを比べたり、並べたりはしません。見つかったことは、承認の代わりになりません。」（`tci-workspace.tsx:385-387`）。
- 反応は「あなただけに保存します。資料についての反応で、人の評価や配置には使いません。」（`:389-391`）。保持は「最後に更新してから 90 日を過ぎたものを、運用者が消します（期間は仮置きです）」（`:392-395`。90 は画面の固定文）。
- 30 日の進み具合は件数だけ。百分率・バー・スコアを出さない（テスト `tci-onboarding.test.tsx:92`）。
- 本人の 30 日計画は他人に見えない（e2e `tests/e2e/v7-screens.spec.ts:92`: 別のメンバーに切り替えると「0 /」になる）。
- ロールは `member` 固定で、PL・管理者の切替はこの画面にありません。

---

## 6. UI-26 自分の案件で使える資産 `/tci/assets`

### 6.1 画面 ID・URL・目的

UI-26 Enterprise Asset Library（仕様のルートは `/discovery/assets`。D38 で `/tci/assets`）。参加している案件で、再利用が認められ、期限内で、出典が確かな資産だけを並べる。「使えないものは、ここには出ず、数にも入りません。並びは案件・種類・名前の順で、よく使われている順ではありません。」（`asset-library.tsx:197-199`）。

### 6.2 構成部品

```
AssetLibraryView                 features/tci/asset-library.tsx:161
├─ AppRail
├─ header > IdentitySwitch（tci-workspace から import）
└─ [tci] 説明（tci-asset-scope）
    └─ Library                    asset-library.tsx:95
        ├─ 種類の絞り込み（ボタン 4 つ, role=group）
        └─ AssetCard × shown  props: asset     asset-library.tsx:47
```

### 6.3 表示項目

| 項目 | 出どころ | 整形・空 |
|---|---|---|
| 名前・種類タグ | `name`, `itemLabel` | |
| 案件 | `projectName` | |
| 利用条件 | 固定文「この案件の参加者が、案件の中で再利用できます」 | `permissionScope` は使わない |
| 管理者（`data-testid="tci-asset-owner"`） | 固定「情報未確認」 | 常にこの文。名前は出さない |
| 版・更新 | `evidence.version`, `evidence.updatedAt` | 「版 X・更新 Y」 |
| 期限（`tci-asset-expiry`） | `expiresAt` | 「X まで」、null は「期限の定めなし」 |
| 出典 | `evidence.title` | |
| Agent の注記 | `kind === "agent"` のときだけ `AGENT_NOTE`「Agent は作業の下書きを助けるものです。人の資格や判断の代わりではありません。」 | |
| ダウンロード | 常に `disabled`、`aria-describedby` で `NO_FILE_REASON`「合成環境のため実ファイルはありません」 | |
| 末尾 | 「`asOf` 時点・規則 `policyVersion`。`disclaimer`」 | |

絞り込みボタン: 「すべて（N）」「資料（N）」「テンプレート（N）」「Agent（N）」（`KIND_LABEL`, `:23-27`、順は `KIND_ORDER = document, template, agent`）。件数は `kindCounts()`（`:34-45`）で**この人に返された項目だけ**を数えます。並び順はサーバーの順をそのまま使います（テスト `tci-asset-library.test.tsx:92`）。

### 6.4 操作・状態管理

| 操作 | ハンドラ | 結果 |
|---|---|---|
| 種類の絞り込み | `setFilter(f)`（ローカル） | 一覧を絞る。`aria-pressed` |
| 表示する人の切替 | `setTciActor` | `["tci-assets", actor]` が新しいキーで読み直される |

Query: `["tci-features"]`、`["tci-assets", actor]`（`GET /api/tci/me/assets`）。

### 6.5 状態ごとの表示

| 状態 | 表示 |
|---|---|
| フラグ OFF | 「この環境では、チームの文脈は、まだ有効になっていません。」。資産を読まない |
| 読み込み中 | 「読み込み中…」 |
| エラー | `tciErrorText(…, "使える資産を読み込めませんでした。")` |
| 0 件 | 「いま参加している案件で、再利用できる資産はありません。」（`tci-asset-empty`） |
| 絞り込みで 0 件 | 「この種類の資産はありません。」（`tci-asset-empty-kind`） |

### 6.6 禁止事項

使用回数・お気に入り・人気・順位を出さない（テスト `tci-asset-library.test.tsx:136`、e2e `tests/e2e/v7-flagged.spec.ts:85` が本文に「%|％|人気|よく使われている順に|閲覧数」が無いことを確認）。管理者名を出さない（e2e `:79`）。ダウンロードできない（e2e `:80-82`）。

---

## 7. UI-33 学びのジャーナル `/growth/journal`

### 7.1 画面 ID・URL・目的

UI-33 Learning Journal（ADR-021 S-4b, D32）。本人だけの学びの記録を書き、直し、削除し、まとめて JSON で書き出す。記録は共有しない。

### 7.2 構成部品

```
JournalView                         features/journal/journal-view.tsx:305
├─ AppRail
├─ header > ActorSwitch             journal-view.tsx:280
└─ [journal] Yours                  journal-view.tsx:159
    ├─ サーバーの note（journal-note）
    ├─ EntryForm props: editing, onDone  key=editing?.entryId ?? "new"   :26
    ├─ ul[journal-entries] > Entry × entries props: entry, onEdit       :108
    └─ section「あなたのデータ」（書き出し・すべて削除）
```

### 7.3 表示項目

| 項目 | 出どころ | 整形・空 |
|---|---|---|
| 注記 | `JournalList.note`（サーバー文） | |
| 記録 | `entryOn`（文字列のまま）, `learned`, `nextStep` | `nextStep` があれば「次にやってみること: …」 |
| 並び | サーバーの順（テスト名は「newest first」） | |
| 0 件 | 「まだ記録はありません。書かなくても、何も不利にはなりません。」 | |
| 保持と上限 | `retentionDays`, `maxEntries` | 「記録は、最後に更新してから N 日たつと、運用の手順で削除されます（暫定。人事・プライバシーの決定待ち）。保存できるのは M 件までです。」 |

`createdAt` / `updatedAt` は表示しません。

### 7.4 操作

| 操作 | ハンドラ | API | 本文 | キャッシュ | 結果 |
|---|---|---|---|---|---|
| 利用者の切替 | `setJournalActor` → `window.location.reload()`（`:286-292`） | — | — | 再読み込み | |
| 記録する | フォーム送信 → `save.mutate()`（`:37-52`） | `POST /api/journal/me/entries` | `{ entryOn, learned(trim), [nextStep(trim)] }`。nextStep が空ならキーなし | 成功で `["journal-entries"]` を invalidate（await） | 学んだこと・次の一歩を空に戻す（日付は残す） |
| 直す | `onEdit` → `setEditing(entry)` | — | — | — | フォームが `key=entryId` で作り直され、その記録の値が入る。見出し「記録を直す」 |
| 変更を保存する | 同 | `PUT /api/journal/me/entries/{entryId}` | 同上 | 同 | `onDone()` で新規フォームに戻る |
| やめる（直すの中止） | `onDone` | — | — | — | |
| 削除 → 削除する | 1 回目で確認（`setConfirming(true)`）、2 回目で `remove.mutate()` | `DELETE /api/journal/me/entries/{entryId}` | なし | invalidate | 「この記録を削除します。元に戻せません。」 |
| すべてを書き出す（JSON） | `exportAll.mutate()`（`:169-182`） | `GET /api/journal/me/export` | — | なし | `JSON.stringify(doc, null, 2)` の Blob を `learning-journal-<exportedAt の先頭 10 文字>.json` としてダウンロード |
| すべて削除 → すべて削除する | 2 段階（`confirmAll`） | `DELETE /api/journal/me/entries` | なし | 確認を閉じて invalidate | |

### 7.5 状態管理

- Query: `["journal-features"]`（`staleTime: Infinity`）、`["journal-entries"]`（`retry: false`, `staleTime: 0`）。**キーに利用者を含めない**（切替時に再読み込みするため）。
- Local: `entryOn`（既定 `today()` = `new Date().toISOString().slice(0, 10)`、つまり **UTC の日付**, `:24`）、`learned`、`nextStep`、`editing`、`confirming`、`confirmAll`、`actor`。
- sessionStorage: `journal-actor`（Growth と共有）。

### 7.6 状態ごとの表示

| 状態 | 表示 |
|---|---|
| フラグ OFF | 「この環境では、学びのジャーナルはまだ有効になっていません。」。記録を読まない |
| 読み込み中 | 「読み込み中…」 |
| 403 | 文言のみ（再試行なし） |
| その他のエラー | 文言＋「再試行」 |

`journalErrorText`（`lib/api/journal.ts:99-113`）: `JOURNAL_AUTH_NOT_CONFIGURED`→「この環境では本人確認がまだ設定されていないため、ジャーナルは使えません。」、`JOURNAL_LIMIT_REACHED`→「保存できるのは 500 件までです。不要な記録を削除してから書いてください。」（500 は文言に固定。不整合 10）、404→「その記録は見つかりませんでした。」、403→「この操作は許可されていません。」、422→「入力内容を確認してください。」、401→「操作者IDを指定してください。」。書き出しとすべて削除の失敗は 1 つの段落にまとめて「操作できませんでした。」を既定文にします。

### 7.7 検証とガード

- 日付は `type="date" required`、学んだことは `required` かつ `maxLength = MAX_LEARNED = 1000`、次にやってみることは `maxLength = MAX_NEXT_STEP = 500`。
- 学んだことが trim 後に空なら保存ボタンを押せない（`:91`）。
- 記録 ID は BFF で `jr-[0-9a-f]{16}` の形以外を通さない（`app/api/journal/[...path]/route.ts:9`）。

### 7.8 アクセシビリティ

`label htmlFor`（`journal-on`, `journal-learned`, `journal-next`, `journal-actor`）。削除の確認は `role="group" aria-label="削除の確認"` / 「すべて削除の確認」。

### 7.9 禁止事項

- 注記「自分のための記録です。ほかの人の評価や、健康・家庭の事情、面談や相談の内容は書かないでください。」（`:88-90`）。
- 件数・点数・共有・比較の要素を出さない（テスト `journal-view.test.tsx:93`）。
- 他の利用者からは見えない（e2e `tests/e2e/journal.spec.ts:34`）。
- 監査（UI-35）でも、このコンテキストは操作者を表示しない（§9）。

---

## 8. UI-07 成長のスタジオ `/growth`

### 8.1 画面 ID・URL・目的

UI-07 Growth Studio（ADR-022 P-1, D34）。本人だけの成長の記録（いまの進め方・取り組みたいこと・これまでの経験・自分で選んだ学習機会）を 1 件のプロファイルとして書く。「ここから学習機会をおすすめすることはありません。」（`growth-view.tsx:133-136`）。

### 8.2 構成部品

```
GrowthView                              features/growth/growth-view.tsx:301
├─ AppRail
├─ header > ActorSwitch                 growth-view.tsx:276
└─ [growth] Yours                       growth-view.tsx:156
    ├─ サーバーの note（growth-note）
    ├─ 空のときの note
    ├─ ProfileForm props: onSaved, profile  key=profile?.updatedAt ?? "new"  :39
    ├─ 「保存しました。」（role=status）
    └─ section「あなたのデータ」
```

### 8.3 表示項目

| 項目 | 出どころ | 整形 |
|---|---|---|
| いまの進め方（ラジオ 3 つ, `MODES`, `:25-37`） | `supportMode` | 「いまは選ばない」（値 `""`）/「挑戦を中心に進める（Challenge）」/「支えを受けながら進める（Structured Support）」。それぞれに一言の説明 |
| いま取り組みたいこと | `focus[]` | 改行で連結して textarea に |
| これまでの経験 | `experiences[]` | 同 |
| 自分で選んだ学習機会 | `chosenOpportunities[]` | 同 |
| 未作成 | `profile === null` | 「まだ何も書かれていません。書かなくても、何も不利にはなりません。」 |
| 保持 | `retentionDays` | 「記録は、最後に更新してから N 日たつと、運用の手順で削除されます（暫定。人事・プライバシーの決定待ち）。」 |

### 8.4 操作

| 操作 | ハンドラ | API | 本文 | キャッシュ | 結果 |
|---|---|---|---|---|---|
| 保存する | `save.mutate()`（`:64-76`） | `PUT /api/growth/me/profile` | `{ chosenOpportunities, experiences, focus, supportMode }`。各配列は `toLines()`（空行除去・trim・重複は 1 つに, `lib/api/growth.ts:171-178`）、`supportMode` は未選択なら `null` | `onSaved()`（`saved=true`）の後に `["growth-profile"]` を invalidate | フォームは `key=updatedAt` が変わって作り直され、サーバーの値が入る。「保存しました。」 |
| すべてを書き出す（JSON） | `exportAll.mutate()` | `GET /api/growth/me/export` | — | — | `growth-studio-<日付>.json` をダウンロード |
| すべて削除 → すべて削除する | 2 段階 | `DELETE /api/growth/me/profile` | — | 確認を閉じ、`saved=false`、invalidate | |
| 利用者の切替 | `setGrowthActor` → 再読み込み | — | — | — | Journal と同じキー `journal-actor` を書く |

### 8.5 状態管理

- Query: `["growth-features"]`、`["growth-profile"]`（`retry: false`）。キーに利用者なし。
- Local: `mode`, `focus`, `experiences`, `opportunities`（ProfileForm）、`confirmAll`, `saved`（Yours）、`actor`。
- sessionStorage: `journal-actor`（`lib/api/growth.ts:27-28` のコメント「The same demo claim as the Learning Journal, so one switch covers both screens.」）。

### 8.6 状態ごとの表示

フラグ OFF は「この環境では、成長のスタジオはまだ有効になっていません。」。読み込み・403（再試行なし）・その他エラー（再試行あり）は Journal と同じ形。`growthErrorText`（`lib/api/growth.ts:100-110`）: `GROWTH_AUTH_NOT_CONFIGURED`→「この環境では本人確認がまだ設定されていないため、成長の記録は使えません。」、403→「この操作は許可されていません。」、422→「入力内容を確認してください。」、401→「操作者IDを指定してください。」。404 の行はありません。

### 8.7 検証とガード

- 件数の上限: `MAX_FOCUS = 5`、`MAX_EXPERIENCES = 10`、`MAX_OPPORTUNITIES = 10`（`lib/api/growth.ts:56-58`）。どれかを超えると「件数が上限を超えています。減らしてから保存してください。」を出し、保存ボタンを止める（`growth-view.tsx:60-63`, `:137-145`）。
- 1 行 200 字（`MAX_LINE = 200`, `lib/api/growth.ts:55`）は注記に書くだけで、textarea に `maxLength` も行ごとの判定もありません（超えればサーバーの 422 →「入力内容を確認してください。」と推測。不整合 6）。

### 8.8 アクセシビリティ・禁止事項

- `label htmlFor`（`growth-focus` など）、ラジオは `fieldset`/`legend`「いまの進め方（いつでも変えられます）」。
- 「これは人の分類ではなく、いまの状況に合わせた選択です。どれを選んでも、選ばなくても、評価や配置には使いません。」（`:102-104`）。
- 書かない内容の注記: ほかの人の評価・健康・家庭・面談・相談・実名（`:133-136`）。
- 点数・おすすめ・共有・比較の要素なし（テスト `growth-view.test.tsx:94`）。

---

## 9. UI-35 監査と機能の状態 `/governance`

### 9.1 画面 ID・URL・目的

UI-35 Governance & Audit（D36）。管理者が、各コンテキスト（TSTE・DFI・TCI・Journal・Growth）の監査の記録と、任意機能が有効かどうかを読む。読むだけで、切替も変更もない。

### 9.2 構成部品

```
GovernanceView                         features/governance/governance-view.tsx:134
├─ AppRail
├─ header（説明文 tste-lede）
├─ FeatureStates                       governance-view.tsx:103
└─ ContextAudit × CONTEXTS(5) props: info   governance-view.tsx:24
```

`CONTEXTS`（`lib/api/governance.ts:20-57`）:

| id | label | header（ヘッダー名の接頭辞） | personal | features |
|---|---|---|---|---|
| tste | チーム設計 | TSTE | false | null（常に有効扱い） |
| dfi | 判断・業務継続 | DFI | false | `/api/dfi/features` の `dfi` |
| tci | チーム・案件 | TCI | **true** | `/api/tci/features` の `tci` |
| journal | 学びのジャーナル | Journal | **true** | `/api/journal/features` の `journal` |
| growth | 成長のスタジオ | Growth | **true** | `/api/growth/features` の `growth` |

### 9.3 表示項目

機能の状態: CONTEXTS の各項目について「`label` 有効」または「無効（既定）」（`data-testid="governance-feature-<id>"`）。注記「切り替えは、運用の設定（環境変数）で行います。この画面からは変えられません。」

監査の表（コンテキストごと）:

| 列 | 出どころ | 整形 |
|---|---|---|
| 日時 | `occurredAt` | `when()`（ローカル `YYYY-MM-DD HH:mm`、読めなければ元の文字列, `:17-22`） |
| ロール | `actorRole` | コードのまま |
| 操作者 | `actorId` | **personal のコンテキストでは列ごと出さない**。`toRow()`（`lib/api/governance.ts:101-110`）で `actor` を null にする |
| 操作 | `action` | `<code>` でコードのまま |
| 結果 | `outcome` | 許可 / 拒否 |
| 詳細コード | `detail` | `<code>` か「—」 |

personal のコンテキストには「本人だけの記録を含む機能です。誰の操作かは表示しません（中身はもともと記録されていません）。」を出します。

### 9.4 操作

ありません。ボタン・入力欄・選択欄が 0 個であることを e2e が確認しています（`tests/e2e/v7-readonly.spec.ts:68`）。

### 9.5 データの取り方（`fetchAudit`, `lib/api/governance.ts:112-138`）

1. `isOn(info)`: `features` が null なら真。そうでなければフラグの URL を読み、キーが `true` のときだけ真。失敗・例外は偽（`:86-99`）。
2. 偽なら `{ state: "off" }` を返し、監査は読まない。
3. 真なら `GET /api/<id>/audit?limit=50`（`AUDIT_LIMIT = 50`）を、`X-<header>-Actor: admin-demo` と `X-<header>-Role: admin` を付けて呼ぶ。
4. 失敗なら `{ state: "error", status, code }`、成功なら `events` を `toRow` で変換。

| Query | キー | 備考 |
|---|---|---|
| 監査 | `["governance-audit", id]` | `retry: false`, `staleTime: 0` |
| 機能の状態 | `["governance-features"]` | 5 つの `isOn` を並列に |

DFI の監査は `/api/dfi/audit?limit=50` で、`[...path]` の許可リスト `GET audit$` を通ります。TSTE は `app/api/tste/audit/route.ts`。TCI・Journal・Growth は `lib/server/audit-route.ts` の上限チェックつきの専用ルートです。

### 9.6 状態ごとの表示

| 状態 | 表示 |
|---|---|
| 読み込み中 | 「読み込み中…」 |
| off | 「この環境では有効になっていません。」 |
| error | `auditErrorText`（`lib/api/governance.ts:140-146`）: code が `AUTH_NOT_CONFIGURED` で終わる→「この環境では本人確認がまだ設定されていないため、読めません。」、403→「管理者のロールでないため、読めません。」、401→「本人確認ができないため、読めません。」、それ以外「読み込みに失敗しました。」 |
| 例外（ネットワークなど） | 「読み込みに失敗しました。」 |
| 0 件 | 「記録はまだありません。」 |

### 9.7 アクセシビリティ・禁止事項

- 各セクションは `aria-labelledby`、表は `caption.sr-only`「X の監査（新しい順、最大 50 件）」。各行のセル数は列見出しと同じ（テスト `governance-view.test.tsx:67`）。
- 本人の記録を持つ 3 つのコンテキストでは「誰の操作か」を出さず、画面から個人の利用を追えないようにしている（`lib/api/governance.ts:3-5` のコメント）。
- 監査には書かれた内容・判断の理由・本文が無い（ヘッダーの説明文, `governance-view.tsx:143-145`）。

---

## 10. UI-36 環境と設定 `/admin`

### 10.1 画面 ID・URL・目的

UI-36 Administration（D43）。この環境が何を使い、何を有効にし、どのロールに何を許しているかを読むだけの一覧。切替・保存・ロールの付与は無い。

### 10.2 構成部品

```
AdminView                       features/admin/admin-view.tsx:205
├─ AppRail
├─ header
├─ Environment                  :41   （固定の 4 行）
├─ Features                     :65   （FEATURES 7 行の表）
├─ Scenarios                    :108  （S1〜S6）
├─ Roles                        :142  （ROLES 5 コンテキスト）
├─ Connections                  :172  （NOT_CONNECTED 4 件）
└─ ChangeRequests               :190  （/governance への Link）
```

### 10.3 表示項目

- この環境（`ENVIRONMENT`, `:20-39`）: データ / 配置・人事への書き込み / 本人確認 / 言語・表示 の 4 行（固定文）。
- 機能の状態（`FEATURES`, `lib/api/admin.ts:27-77`）:

| id | 表示名 | 環境変数 | 読むURL | キー |
|---|---|---|---|---|
| tci | チーム・案件（Team Context） | NETWORK_COMPASS_TCI | /api/tci/features | tci |
| dfi | 判断・業務継続（Decision Flow） | NETWORK_COMPASS_DFI | /api/dfi/features | dfi |
| dfiAnalytics | 判断の流れの集計（Decision Flow が有効なときだけ） | NETWORK_COMPASS_DFI_ANALYTICS | /api/dfi/features | analytics |
| journal | 学びのジャーナル | NETWORK_COMPASS_JOURNAL | /api/journal/features | journal |
| growth | 成長のスタジオ | NETWORK_COMPASS_GROWTH | /api/growth/features | growth |
| capabilityGraph | チーム設計の根拠ネットワーク | NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH | /api/tste/features | capabilityGraph |
| tsteExtended | チーム設計の S4〜S6（Opportunity・Resilience・Re:Align） | NETWORK_COMPASS_TSTE_V3_SCENARIOS | /api/tste/features | v3Scenarios |

  `fetchFeatureStates`（`lib/api/admin.ts:82-101`）は URL ごとに 1 回だけ読み（重複を Set で除く）、読めなかったものは「無効（既定）」。

- チーム設計の目的: `PURPOSE_ORDER`（`features/tste/scenario-status-strip` から import）の順に「S{n} 目的名」と `PURPOSE_HINT`。S1〜S3 は「いつも有効」、S4〜S6 は `tsteExtended` が真なら「有効（S4〜S6 の設定）」、偽なら「無効（既定。S4〜S6 の設定）」（`admin-view.tsx:115-133`）。
- ロールとできること（`ROLES`, `lib/api/admin.ts:173-193`）: TSTE 5 ロール、DFI 5 ロール、TCI・Journal・Growth はメンバーと管理者。ラベル、`<code>` のロール名、できることの文。**人数は出さない**。
- 外部の仕組み（`NOT_CONNECTED`, `:196-201`）: 人事・配置の仕組み / Teams・メール・カレンダー / 学習の記録の仕組み / 通知の配信。各行の先頭に「未接続」。
- 変更の申請: 「この画面には、申請の仕組みはありません。…」と `/governance` へのリンク。

### 10.4 操作・状態

操作は `/governance` へのリンクだけ。Query は `["admin-features"]`（`staleTime: 0`）を `Features` と `Scenarios` の 2 か所で使う（同じキーなので問い合わせは 1 回）。`fetchFeatureStates` は例外を投げないため、エラー表示の分岐はありません。読み込み中だけ「読み込み中…」。

### 10.5 禁止事項

切替・チェックボックス・ボタンが 0 個（e2e `tests/e2e/v7-drafts.spec.ts:189-190`、テスト `admin-view.test.tsx:136`）。ロールの人数を出さない（`:147`）。外部の仕組みは全部「未接続」（e2e `:191-195`）。

---

## 11. UI-08 協働の進め方 `/collaboration`

### 11.1 画面 ID・URL・目的

UI-08 Collaboration（D48）。協働のための道具への入口。チャットや会話の内容を集めず、チームや人の点数を出さない。

### 11.2 構成部品と表示

```
CollaborationHub                  features/collaboration/collaboration-hub.tsx:51
├─ AppRail
├─ header（説明 tste-lede）
└─ div.collab-tools
    ├─ section × TOOLS(3)（data-testid="collab-<id>"）  :72-86
    ├─ section[collab-realign]                           :88-106
    └─ section[collab-agreement]                         :108-114
```

| カード | 内容 |
|---|---|
| 伝え方の下書き → `/collaboration/communication` | 「目的・事実・期限を分けて書き、決まった型の連絡文にする」＋「ブラウザの中だけで使います。保存も送信もしません。」 |
| リーダーの準備 → `/collaboration/leadership` | 「1on1・仕事の任せ方・フィードバック・支援の約束を、型に沿って準備する」＋同上 |
| ルールの見直し → `/team-improvement/rules` | 「今のルールの横に案を書き、限られた範囲で試す提案にする」＋同上 |
| 働き方の見直し（Re:Align） | `GET /api/tste/features` の `v3Scenarios === true` のときだけ見出しを `/tste/scenarios` へのリンクにし、「チーム設計の案の比較から使えます。」。偽・読めない・例外なら文字だけで「この環境では有効になっていません。」。確認中は「確かめています…」 |
| チームの取り決め（Team Agreement） | リンクなし。「まだありません。チームで共有して残す仕組みが要るため、承認を待っています。」 |

Query: `["collaboration-realign"]`（`staleTime: Infinity`）。TSTE のフラグ問い合わせに本人のヘッダーは付けません。

---

## 12. 下書き画面の共通パターン（UI-24・19・28・18・32）

### 12.1 「純粋なモデル＋ビュー、確認のチェック後にだけコピー」

5 つの画面はすべて同じ作りです。

1. **純粋なモデル（`*-model.ts` / `compose.ts`）**: React を import しない TypeScript。固定の型（テンプレート・サンプル）、上限の定数、「下書きを作れるか」の判定関数、入力から下書き文字列を作る関数を持つ。同じ入力からは必ず同じ文字列になる（例 `compose.ts:123-126` のコメント、テスト `communication-bridge.test.tsx:65`）。AI もサーバーも使わない。
2. **ビュー（`*.tsx`）**: `useState` だけで入力を持つ。TanStack Query も fetch も使わない。毎回の描画で、モデルの判定関数（`ready`）と下書き関数を呼び、`ready` のときだけ `<pre className="comm-draft">` に下書きを出す。
3. **確認のチェックボックス**: `ready` でないときは `disabled`。文言は画面ごと（下表）。
4. **コピーボタン**: `disabled={!ready || !checked}`。押すと `navigator.clipboard.writeText(draft)`。成功で `copy = "copied"` →「コピーしました。…」（`role=status`）、例外で `copy = "failed"` →「コピーできませんでした。下書きを選んで、手でコピーしてください。」（`role=alert`）。
5. **何かを変えたら確認をやり直す**: 入力・選択を変える関数がすべて `touched()`（`setChecked(false); setCopy("idle")`）を呼ぶ。確認後に内容を変えると、コピーボタンは再び押せなくなる。
6. **送らない・残さない**: 送信ボタンは無い。保存（localStorage / sessionStorage / サーバー）も無い。コピー後の文言は「送るのは、ご自身のメールやチャットからです」などで、送る行為は利用者に残す。テストは `fetch` の呼び出しと Storage への書き込みが無いことを確かめる（各 `*.test.tsx` の「sends nothing to a server and keeps nothing in the browser」）。e2e は GET/HEAD 以外の要求が 0 件であることを確かめる（`tests/e2e/v7-drafts.spec.ts:14-21`）。
7. **文字数の上限**: `maxLength` に加え、`value.slice(0, MAX)` でも切る（貼り付け対策と推測）。多くの欄に「現在/上限」の文字数を出す。

| 画面 | 確認の文言 | コピーボタン | コピー後の文言 |
|---|---|---|---|
| UI-24 伝え方 | 宛先と内容を自分で確かめました | 下書きをコピー | コピーしました。送るのは、ご自身のメールやチャットからです。 |
| UI-19 リーダー | 相手の私的な事情や評価を書いていないことを確かめました | 下書きをコピー | コピーしました。残す場所は、ご自身で選んでください。 |
| UI-28 ルール | 内容を自分で確かめました | 下書きをコピー | コピーしました。提案は、正式な手続きで出してください。 |
| UI-18 AI レビュー | 宛先と内容を自分で確かめました | 依頼をコピー | コピーしました。送るのは、ご自身のメールやチャットからです。 |
| UI-32 仕事の分け方 | 内容を自分で確かめました | 下書きをコピー | コピーしました。試すかどうかの相談は、正式な手続き（判断の依頼など）で行ってください。 |

共通の状態ごとの表示: サーバーを呼ばないため、loading / error / 401 / 403 / 404 / フラグ OFF の状態はありません（左ナビには常に出る）。状態は「下書きが出ない（足りないものの案内）」「下書きが出る」「コピー済み」「コピー失敗」の 4 つです。

---

## 13. UI-24 伝え方の下書き `/collaboration/communication`

### 13.1 目的

目的・事実・期限などを分けて書くと、決まった型で連絡文の下書きにする（D42）。「送信はしません。書いた内容は保存せず、サーバーにも送りません（このタブを閉じると消えます）。」（`communication-bridge.tsx:71-73`）。

### 13.2 構成部品

```
CommunicationBridge                    features/collaboration/communication-bridge.tsx:33
├─ AppRail
├─ header（comm-scope, タグ「テンプレートによる下書き（AI は使っていません）」）
├─ fieldset 型を選ぶ（ラジオ 4 つ）       :82-99
└─ div.comm-grid
    ├─ section 書くこと                    :102-156
    ├─ section 下書き（コピー用）           :158-197
    └─ section この型のポイント             :199-206
```

### 13.3 モデル（`features/collaboration/compose.ts`）

| 型 | 見出し（opening） | 使う欄（この順） | ポイント |
|---|---|---|---|
| share 情報の共有 | 共有です。 | purpose, facts, unknowns, outcome, deadline | 事実と、まだ確かでないことを分けて書く / 読んだ人に何をしてほしいかを書く |
| request 依頼 | お願いがあります。 | purpose, facts, outcome, deadline, questions | 何を・いつまでに、を 1 つずつ書く / 断ってよいことが伝わるようにする |
| consult 判断の相談 | 判断について相談させてください。 | purpose, facts, alternatives, questions, deadline, unknowns | 選べる案を並べ、どれを選ぶかは相手に委ねる / 決めてほしい期限を書く |
| clarify 指示の確認 | いただいた指示について、確認させてください。 | purpose, outcome, questions, unknowns, deadline | 自分の理解を書いてから質問する / わからない点を 1 つずつ挙げる |

- 欄の名前（`FIELD_LABEL`, `:99-107`）: 目的・事実・期待する結果・期限・質問・選べる案・まだ確かでないこと。
- 宛先の種類（`AUDIENCE_LABEL`, `:35-39`）: チームのメンバー / 上司 / 関係者。人の名前は選ばない。挨拶（`GREETING`, `:109-113`）はメンバー・上司が「お疲れさまです。」、関係者が「お世話になっております。」。
- `composeDraft`（`:127-147`）: 挨拶 → 見出し → 使う欄を順に。空の欄は飛ばす。期限は「【期限】値」を 1 行。1 行の欄は「【名前】」の次の行に本文、複数行は「・」付きの箇条書き（空行は除く）。最後に「よろしくお願いします。」。各段落の間に空行。
- `hasContent`（`:150-152`）: 型が使う欄のどれかが空白以外なら真。

### 13.4 操作と状態

| 操作 | ハンドラ | 結果 |
|---|---|---|
| 型を選ぶ | `setTemplateId`, `setChecked(false)`, `setCopy("idle")`（`:89-93`） | 欄の並びとポイントが変わる。**入力済みの値は消さない**（使わない欄は下書きに出ないだけ） |
| 宛先の種類 | `setAudience`, `setChecked(false)`（`:108-111`） | 挨拶が変わる。`copy` は戻さない（不整合 7） |
| 欄の入力 | `change(id, value)`（`:44-48`）: `slice(0, FIELD_MAX=400)`、確認と copy を戻す | 期限は `type="date"`、ほかは textarea（facts・questions・alternatives・unknowns は 3 行、ほかは 2 行） |
| 消す | `clear()`（`:49-53`）: 全欄を空、確認と copy を戻す | |
| 確認・コピー | §12 のとおり | |

State: `templateId`（既定 `share`）、`audience`（既定 `member`）、`fields`（`EMPTY_FIELDS`）、`checked`、`copy`。

### 13.5 表示・禁止事項

- 下書きが出る前は「左の欄を 1 つ以上書くと、ここに下書きが出ます。」（`comm-empty`）。
- 機微な内容の注記: 「健康・家族・人事評価など、機微な内容は書かないでください。ハラスメントなどの相談は、会社の公式窓口へ。この画面は内容を判定しません。」（`comm-sensitive`, `:121-123`）。
- 「AI」「トーン調整」「送信」を出さない（テスト `communication-bridge.test.tsx:211`）。宛先は種類だけで人名を出さない（`:176`）。

---

## 14. UI-19 リーダーの準備 `/collaboration/leadership`

### 14.1 目的

リーダーが、1on1・仕事の任せ方・フィードバック・支援の約束を、決まった型で**自分の準備として**書く（D47）。「チームやメンバーの点数・気持ちの推定は出しません。メンバーの記録やつながりは読みません。」（`leadership-studio.tsx:60-63`）。

### 14.2 構成部品

```
LeadershipStudio                      features/leadership/leadership-studio.tsx:20
├─ AppRail
├─ header（lead-scope, タグ「テンプレート（AI は使っていません）」）
├─ fieldset 型を選ぶ（ラジオ 4 つ）     :72-85
└─ div.comm-grid
    ├─ section 書くこと（lead-sensitive の注記＋欄）   :88-133
    ├─ section 下書き（コピー用）                        :135-174
    └─ section この型のポイント（lead-points）           :176-183
```

### 14.3 モデル（`features/leadership/leadership-model.ts`）

| 型 id / 表示 | 見出し（heading） | 欄（id: 種類: 表示名） |
|---|---|---|
| one_on_one / 1on1 の準備 | 1on1 の準備（自分用） | agenda: lines: 自分から話したいこと / ask: lines: 相手に聞きたいこと / share: lines: 共有したい情報 / last: lines: 前回に決めたこと / mine: lines: 次までに自分がすること |
| delegation / 目的と任せる範囲 | 任せる仕事の目的と範囲 | purpose: line: 目的（なぜ必要か）/ scope: lines: 任せる範囲 / border: lines: 相談してほしい境目 / checkpoint: line: 途中で確かめる時点 / deadline: date: 期限 |
| feedback / 具体的なフィードバック | フィードバックの下書き | situation: line: 場面（いつ・どこで）/ action: lines: 見えた行動 / effect: lines: その影響 / next: lines: これから期待すること |
| support / 支援の約束 | 支援の約束 | help: lines: 自分がする支援 / when: date: いつまでに / review: line: うまくいったかを一緒に見直す時点 |

- ポイント（例 feedback）: 「人柄ではなく、見えた行動とその影響を書く」「推測した気持ちや性格は書かない」「これは人事評価の記録ではない」。
- `composeNote`（`:105-117`）: 見出し → 欄を順に。空欄は飛ばす。`lines` 型で 2 行以上なら「【名前】」＋箇条書き、それ以外（1 行・`line`・`date`）は「【名前】本文」を 1 行（複数行の `line` は空白で連結）。行の分割は `/\r?\n/`。
- `hasContent`（`:100-102`）, `FIELD_MAX = 400`。

### 14.4 操作と状態

- 型の切替 `choose(id)`（`:38-42`）は**値をすべて空に戻す**（伝え方の画面と違う点）。
- 欄の入力 `change` は `slice(0, 400)` と `touched()`。日付欄には文字数を出さない。`line` 型の textarea は 1 行、`lines` 型は 3 行。
- 「消す」で `setValues({})` と `touched()`。
- State: `templateId`（既定 `one_on_one`）、`values: Record<string,string>`、`checked`、`copy`。

### 14.5 禁止事項

- 注記: 「相手の健康・家族・私的な事情、人事評価は書かないでください。健康やハラスメントの相談は、会社の公式窓口へ。」（`lead-sensitive`）。
- 確認のチェックの文言自体が「私的な事情や評価を書いていない」ことの確認。
- 点数・気持ち・メンバー一覧・AI の要約が無い（テスト `leadership-studio.test.tsx:184`）。

---

## 15. UI-28 ルールの見直しの下書き `/team-improvement/rules`

### 15.1 目的

合成のチームルール（3 件）の、今の文の横に案を書き、理由と限定した試し方を添えて、提案の下書きにする（D46）。「ルールはここでは変わりません。」（`rule-evolution.tsx:91-93`）。

### 15.2 構成部品

```
RuleEvolution                         features/rule-evolution/rule-evolution.tsx:40
├─ AppRail
├─ header（rule-scope、タグ「合成のサンプル」「テンプレート（AI は使っていません）」）
├─ fieldset 見直すルール（ラジオ 3 つ）          :103-116
├─ section 今のルールと案（表＋変わる項目）       :118-165
└─ div.comm-grid.work-grid
    ├─ section 理由と試し方（TEXT_FIELDS, 試す範囲, 期間, 進め方） :168-232
    └─ section 提案の下書き（コピー用）                            :234-273
```

### 15.3 モデル（`features/rule-evolution/rule-model.ts`）

- `SAMPLES`（`:17-78`）: rule-01「サンプルルール 01: 備品の購入の承認」（承認の流れ・必要な資料・対象・確認の頻度）、rule-02「サンプルルール 02: 週次の進捗の共有」（進捗の共有の仕方・定例の長さ・記録）、rule-03「サンプルルール 03: 設計の変更のレビュー」（レビューの人数・レビューの期限・軽い変更の扱い）。
- `TRIAL_SCOPES`（`:81-84`）: `sample-a`「サンプル案件 A のみ」、`sample-b`「サンプル案件 B のみ」。組織全体は選べない。
- `STAGES`（`:89-96`）: 提案の下書き（この画面）→ 関係者のレビュー → 正式な承認（権限を持つ人が、正式な手続きで）→ 限定した試行 → 結果の確認（母数と期間をつけて）→ 標準にするかの提案。読むだけ。
- `changes()`（`:108-115`）: 案が空白でなく、今の文と違う項目だけを変更として数える。
- `missing()`（`:138-150`）: 「変える項目」「変えたい理由」「試す範囲」、および始まりと終わりが両方あって終わり < 始まりなら「正しい期間（終わりが始まりより前）」。空配列なら下書きを作れる。
- `composeDraft()`（`:153-189`）: 「ルールの見直しの提案（下書き）です。」→【対象のルール】（合成のサンプル）→【変える項目】（・項目 / 今: / 案:）→【変えたい理由】→【見込み】（未記入なら「未記入」）＋「（効果は未計測。数字は試行の後に、母数と期間をつけて書く）」→【試し方】範囲・期間（無ければ「未定」）・確かめること・止める条件（空なら行ごと省く）→「承認されるまで、今のルールのままです。この下書きは何も変えていません。」
- `TEXT_MAX = 400`。

### 15.4 表示・操作・状態

- 表（`data-testid="rule-item-<id>"`）: 項目 / 今（施行中）/ 案（変えないなら空のまま）。案は textarea（`aria-label="<項目>の案"`）。
- 変わる項目（`rule-diff`）: 「**項目**: 今「…」→ 案「…」」の箇条書き、無ければ「まだありません（今と同じ文は、変更に数えません）。」
- 下書きが出ないときは「まだ足りないもの: …」（`rule-missing`）を「・」区切りで。
- 操作: ルールの切替 `choose`（案・詳細・確認をすべて初期化, `:57-62`）、案の入力 `propose`、理由など `set`（文字列は `slice(0, 400)`）、試す範囲のラジオ、期間の date 2 つ、確認、コピー。
- State: `sampleId`（既定 `rule-01`）、`proposal: Record<itemId, string>`、`details: Details`（`EMPTY_DETAILS`）、`checked`、`copy`。

### 15.5 禁止事項

- 見込みは「数字は書かず、方向だけ」とプレースホルダーで促す（`:32-34`）。ただし数字の入力を止める判定は無い（不整合 8）。
- 効果の数値・承認ボタン・組織全体の範囲が無い（テスト `rule-evolution.test.tsx:256`）。

---

## 16. UI-18 AI の出力の見直し `/growth/review`

### 16.1 目的

AI が作った下書き（合成のサンプル 3 件）を、6 つの観点ごとに自分で確かめ、自分の言葉で説明してから、人へのレビュー依頼の下書きにする（D44）。「正しいかどうかは、この画面もAIも判定しません。」（`ai-output-review.tsx:81-84`）。

### 16.2 構成部品

```
AiOutputReview                       features/review/ai-output-review.tsx:29
├─ AppRail
├─ header（review-scope、タグ「合成のサンプル」）
├─ fieldset 見直す下書き（ラジオ 3 つ）        :91-107
└─ div.comm-grid.review-grid
    ├─ section 対象（本文・付いていた参照）      :110-133
    ├─ section 観点ごとに確かめる              :135-220
    │   └─ fieldset × VIEWPOINTS(6)（review-point-<id>）: ラジオ 3 つ＋メモ
    └─ section レビューの依頼（コピー用）         :222-270
```

### 16.3 モデル（`features/review/review-model.ts`）

- `VIEWPOINTS`（`:21-52`）: 目的・根拠・前提・制約・反証・代替案。それぞれに問い（例: 根拠「言い切っている所に、確かめられる出典があるか」）。
- 印（`STATE_LABEL`, `:60-64`）: 未確認 / 確認済み / 未解決。初期はすべて未確認（`INITIAL_STATES`）。
- `SAMPLES`（`:74-105`）: sample-01「確認の手順を見直す案」、sample-02「会議の要約」、sample-03「窓口の案」（参照なし）。本文は意図的に言い切りや根拠の弱い文を含む合成文。
- `tally()`（`:131-139`）: 自分で付けた印の数（評価ではない、とコメント）。
- `canDraft()`（`:150-152`）: 「私の説明」が空白以外なら真。
- `composeRequest()`（`:167-187`）: 「レビューのお願いです。」→【対象】（AI が作った下書き・合成のサンプル）→【私の説明】→【まだ解決していない点】→【まだ確かめていない点】→【確かめた点】（各観点を「・観点: メモ」。メモの空白は 1 つにまとめる。該当なしの節は省く）→【見てほしいこと】（空なら省く）→「採否の判断は、権限を持つ人が正式な手続きで行います。よろしくお願いします。」
- `NOTE_MAX = 400`。

### 16.4 表示・操作・状態

- 集計の行（`review-tally`）: 「未確認 N・確認済み N・未解決 N（全 6 観点。自分で付けた印の数です）」。
- 下書きが出ないときは「『私の説明』を書くと、ここに依頼の下書きが出ます。」（`review-empty`）。
- 操作: サンプルの切替（`setSampleId` と `reset()`, `:98-101`）、観点の印 `mark`、メモ `note`、私の説明・見てほしいこと（`slice(0, 400)`）、「最初からやり直す」（`reset`）、確認、コピー（「依頼をコピー」）。
- State: `sampleId`（既定 `sample-01`）、`states`、`notes`、`explanation`、`ask`、`checked`、`copy`。
- 注記: 「ファイルの取り込みと持ち出しはできません。実際の資料や、社外秘の内容はここに貼らないでください。」（`:130-132`）。「この画面に承認はありません。…見直しの内容は、評価や配置には使われません（そもそも記録されません）。」（`:267-269`）。

### 16.5 禁止事項

点数・判定（verdict）・承認が無い（テスト `ai-output-review.test.tsx:249`、e2e で「%|スコア|信頼度」が無いことを確認, `tests/e2e/v7-drafts.spec.ts:91`）。印の数は本人の印の数で、出力や人の評価ではない。

---

## 17. UI-32 仕事の分け方の下書き `/team-design/work`

### 17.1 目的

決まった手順の合成の仕事を作業に分け、作業ごとに「人が主導 / AI が支援 / 自動化の候補 / 人の最終判断」を選んで下書きにする（D45）。正式な判断と個人の連絡先を扱う作業は、**画面で**自動化の候補に選べない。

### 17.2 構成部品

```
WorkDesign                           features/work-design/work-design.tsx:29
├─ AppRail
├─ header（work-scope、タグ 2 つ）
├─ fieldset 題材の仕事（ラジオ 3 つ）     :102-115
├─ section 作業ごとの分け方（表）         :117-180
├─ section 分けた結果（4 列のマトリクス）  :182-213
└─ div.comm-grid.work-grid
    ├─ section 試し方（任意）＋この画面で守っていること   :216-272
    └─ section 下書き（コピー用）                         :274-315
```

### 17.3 モデル（`features/work-design/work-model.ts`）

- `ALLOCATIONS`（`:9-14`）と表示名（`:16-21`）・説明（`:23-28`）: human_led 人が主導（人が考えて行う）/ ai_assisted AI が支援（人が行い、下書きや確認に道具を使う）/ automation 自動化の候補（決まった手順を道具に任せる候補。試す前に承認が要る）/ human_final 人の最終判断（道具の出力を使っても、決めるのは権限を持つ人）。
- `SAMPLES`（`:51-157`）: work-01 社内の問い合わせ対応（5 作業）、work-02 設計書のレビュー（4 作業）、work-03 案件の資料の整理（3 作業）。作業は `phase`, `name`, `data`（扱うもの）, `noAutomation`（自動化できない理由 or null）。
- 自動化できない理由: `DECISION`「正式な判断を含むため、自動化の候補にはできません」（w1-4, w2-4, w3-3）、`CONTACT`「問い合わせた人の連絡先を扱うため、データの承認までは自動化の候補にできません」（w1-2）。
- `allowed(task, a)`（`:166-168`）: `automation` かつ `noAutomation` が非 null なら偽。
- `complete()`（`:196-198`）: 全作業に分け方があれば真。
- `trialError()`（`:189-193`）: 始まりと終わりが両方あり、終わり < 始まりなら「終わりの日が、始まりの日より前です。」
- `composeDraft()`（`:201-237`）: 【対象】【目的】→「【今】すべての作業を人が行っている」→ ALLOCATIONS の順に、該当作業がある列だけ「【列名】・作業（段階。扱うもの: …）」→【自分で続けたい作業】（あれば）→【試し方】（期間・確かめること・止める条件、無ければ「未定」）→「試すかどうかは、正式な承認者が判断します。この下書きは提案で、何も始めていません。」
- `TEXT_MAX = 400`。

### 17.4 表示・操作・状態

- 表の各行（`work-task-<id>`）: 段階 / 作業 / 扱うもの / 分け方（select。先頭「未定」、`allowed` が偽の選択肢は `disabled`、理由があれば下に小さく表示）/ 自分で続けたい（チェックボックス）。
- 分けた結果: 4 列（`work-column-<allocation>`）に作業名を並べ、空なら「なし」。未定が残れば「分け方が未定の作業: N 件」（`work-left`）。
- 下書きが出ないとき: 全作業が決まっていなければ「すべての作業の分け方を決めると、ここに下書きが出ます。」、期間が逆なら「試す期間を直すと、ここに下書きが出ます。」（`work-empty`）。期間の誤りは `role=alert` でも出す。
- 「この画面で守っていること」（`work-guards`）: 正式な判断を含む作業は自動化の候補に選べない / 個人の連絡先を扱う作業は、データの承認まで自動化の候補に選べない / 題材は人の評価・配置・採用を含まない仕事だけ / 保存・送信・自動の開始をしない。
- 操作: 題材の切替 `choose`（計画・続けたい印・試し方・確認をすべて初期化, `:48-55`）、分け方 `place`、続けたい `toggleKeep`、試し方 `setField`（`slice(0, 400)`）、確認、コピー。
- State: `sampleId`（既定 `work-01`）、`plan: Record<taskId, Allocation|null>`（遅延初期化 `emptyPlan`）、`keep: Set<taskId>`、`trial`、`checked`、`copy`。

### 17.5 禁止事項

- 題材に人の評価・配置・採用を含めない（テスト `work-design.test.tsx:59`）。
- 開始ボタン・順位・点数が無い（`:279`）。「自分で続けたい」は「付けなくても不利になりません」（`work-design.tsx:177-179`）。

---

## 18. 画面遷移図

```mermaid
flowchart LR
  subgraph Rail[左ナビ AppRail]
    N_TCI[Team Context]:::flag
    N_DFI[Decision Flow]:::flag
    N_COL[協働]
    N_TD[チーム設計]
    N_GRO[成長のスタジオ]:::flag
    N_JOU[学びのジャーナル]:::flag
    N_REV[AI の出力の見直し]
    N_GOV[監査]
  end

  N_TCI --> TCI["/tci UI-02 + UI-12"]
  TCI -- tci-assets-link --> ASSETS["/tci/assets UI-26"]
  N_TCI -. 子 .-> ASSETS

  N_DFI --> DFI["/dfi UI-03"]
  N_DFI -. 子 .-> POL["/dfi/policies UI-21"]
  N_DFI -. 子 .-> CONT["/dfi/continuity UI-22"]
  N_DFI -. 子（analytics が有効なとき） .-> ANA["/dfi/analytics UI-23"]
  DFI -- "analytics かつ PL/スポンサー" --> ANA
  POL -- 戻る --> DFI
  CONT -- 戻る / 待っている判断 --> DFI
  ANA -- 戻る --> DFI

  N_COL --> COL["/collaboration UI-08"]
  COL --> COMM["/collaboration/communication UI-24"]
  COL --> LEAD["/collaboration/leadership UI-19"]
  COL --> RULE["/team-improvement/rules UI-28"]
  COL -- "v3Scenarios が真のとき" --> TSTE["/tste/scenarios"]
  N_COL -. 子 .-> COMM
  N_COL -. 子 .-> LEAD
  N_COL -. 子 .-> RULE

  N_TD --> TSTE
  N_TD -. 子 .-> WORK["/team-design/work UI-32"]

  N_GRO --> GRO["/growth UI-07"]
  N_JOU --> JOU["/growth/journal UI-33"]
  N_REV --> REV["/growth/review UI-18"]

  N_GOV --> GOV["/governance UI-35"]
  N_GOV -. 子 .-> ADM["/admin UI-36"]
  ADM -- Link --> GOV

  classDef flag stroke-dasharray: 4 2
```

点線の枠のナビ項目は、機能フラグが真の環境でだけ出ます。フラグが偽でも URL を直接開けば画面は開き、「まだ有効になっていません」の注記だけを出します。

---

## 19. シーケンス

### 19.1 DFI: 作成 → 提出 → 審査（合意の記録）

```mermaid
sequenceDiagram
  autonumber
  actor M as メンバー（dfi-role=member）
  participant W as /dfi（ブラウザ）
  participant B as Next BFF /api/dfi/[...path]
  participant A as API /api/v1/dfi
  actor P as PL（dfi-role=pl）

  M->>W: 入力して「下書きとして作る」
  W->>B: POST /api/dfi/requests（X-DFI-Role/Actor, JSON）
  B->>B: 許可リスト・Origin・identityHeaders
  B->>A: POST /api/v1/dfi/requests
  A-->>B: 201 RequestView(status=draft, classification=null)
  B-->>W: 201
  W->>W: invalidate ["dfi-requests"] / setSelected(id)
  W->>B: GET requests/{id} と requests/{id}/history
  M->>W: 「提出する」
  W->>B: POST requests/{id}/submit
  B->>A: POST …/submit
  A-->>W: 200 RequestView(status=pending_review, classification 付き)
  W->>W: invalidate ["dfi-requests"], ["dfi-request",id], ["dfi-history",id]

  Note over P,W: PL はロールを切り替え（sessionStorage 更新→再読み込み）
  P->>W: 受信箱で「審査できる」依頼を選ぶ
  W->>B: GET requests/{id}
  B-->>W: RequestView(canReview=true, viaDelegation?)
  P->>W: 「合意を記録する」
  W->>B: POST requests/{id}/record-agreement {expectedRevision}
  B->>A: POST …/record-agreement
  alt 版が一致
    A-->>W: 200 RequestView(status=agreed_on_record, isMine=false)
    W->>W: finished に保存し詳細の問い合わせを停止、受信箱を invalidate
    W-->>P: 「操作を記録しました。…この画面はここで固定されます」
  else 依頼が更新されていた
    A-->>W: 409 等 {code: DFI_REQUEST_REVISED}
    W-->>P: 「依頼が更新されました。最新の内容を見直してから…」
  end
```

409 という状態コードはこの章のコードからは確定できません（画面はコードだけで判定）。

### 19.2 TCI: 最初の 30 日のチェック

```mermaid
sequenceDiagram
  autonumber
  actor U as メンバー（tci-actor）
  participant O as OnboardingPanel
  participant Q as QueryClient
  participant B as /api/tci/[...path]
  participant A as API /api/v1/tci

  O->>B: GET projects/{pid}/onboarding（X-TCI-Actor, X-TCI-Role=member）
  B->>A: GET …/onboarding
  A-->>O: OnboardingPlan
  O->>Q: ["tci-onboarding", actor, pid] に保存
  U->>O: チェックボックスを付ける
  O->>O: busy=true（全操作を一時停止）
  O->>B: PUT projects/{pid}/onboarding/items/{itemId} {done:true}
  B->>B: Origin を確認（PUT）
  B->>A: PUT …/items/{itemId}
  A-->>O: 新しい OnboardingPlan
  O->>Q: setQueryData（再取得しない）
  O-->>U: 「チェック済み 済 / 全」が増える
  opt 失敗
    A-->>O: エラー
    O-->>U: tciErrorText(…,"保存できませんでした。")
  end
```

### 19.3 学びのジャーナル: 書く → 書き出す → 削除

```mermaid
sequenceDiagram
  autonumber
  actor U as メンバー（journal-actor）
  participant J as JournalView
  participant B as /api/journal/[...path]
  participant A as API /api/v1/journal

  U->>J: 日付・学んだこと・（次の一歩）を書いて「記録する」
  J->>B: POST me/entries {entryOn, learned, nextStep?}
  B->>A: POST /api/v1/journal/me/entries
  A-->>J: JournalEntry
  J->>J: invalidate ["journal-entries"]、欄を空に
  J->>B: GET me/entries
  B-->>J: JournalList

  U->>J: 「すべてを書き出す（JSON）」
  J->>B: GET me/export
  B-->>J: {format:"journal-export-v1", exportedAt, entries}
  J->>J: Blob → a[download=learning-journal-YYYY-MM-DD.json].click()

  U->>J: 記録の「削除」
  J-->>U: 「この記録を削除します。元に戻せません。」
  U->>J: 「削除する」
  J->>B: DELETE me/entries/jr-xxxxxxxxxxxxxxxx
  B->>A: DELETE …
  A-->>J: 2xx（本文なし）
  J->>J: invalidate ["journal-entries"]
```

### 19.4 下書き画面: 確認の後にだけコピー（UI-24 の例）

```mermaid
sequenceDiagram
  autonumber
  actor U as 利用者
  participant V as CommunicationBridge（useState のみ）
  participant M as compose.ts（純粋関数）
  participant C as navigator.clipboard

  U->>V: 「目的」に入力
  V->>V: change(): slice(0,400), checked=false, copy=idle
  V->>M: hasContent(template, fields)
  M-->>V: true
  V->>M: composeDraft(template, audience, fields)
  M-->>V: 下書きの文字列
  V-->>U: 下書きを表示。確認のチェックが押せる。コピーは押せない
  U->>V: 「宛先と内容を自分で確かめました」にチェック
  V-->>U: 「下書きをコピー」が押せる
  U->>V: 「下書きをコピー」
  V->>C: writeText(draft)
  alt 成功
    C-->>V: resolve
    V-->>U: 「コピーしました。送るのは、ご自身のメールやチャットからです。」
  else 失敗
    C-->>V: reject
    V-->>U: 「コピーできませんでした。…手でコピーしてください。」
  end
  U->>V: 本文をもう一度変える
  V->>V: checked=false, copy=idle（コピーは再び押せない）
  Note over V: サーバー呼び出し・Storage 書き込みは一切ない
```

---

## 20. 定数一覧

| 定数 | 値 | 定義 | 用途 |
|---|---|---|---|
| `DFI_ROLES` | member, pl, peer_reviewer, sponsor, admin | `lib/api/dfi.ts:165-171` | ロールの選択肢 |
| `DFI_ROLE_LABEL` | 管理者（監査のみ）/ メンバー / 同僚レビュー担当 / PL / スポンサー | `lib/api/dfi.ts:173-179` | |
| DFI の sessionStorage キー | `dfi-role`, `dfi-actor`、イベント `dfi-identity-change`、既定ロール `member` | `lib/api/dfi.ts:181-184` | |
| `MAX_OPTIONS` | 5 | `features/dfi/new-request-form.tsx:22` | 選択肢の数 |
| `MAX_BRIEF_TEXT` | 500 | `new-request-form.tsx:23` | 目的・影響の文字数 |
| 問いの `maxLength` | 500 | `new-request-form.tsx:96` | |
| 1 選択肢の上限 | 500 文字 | `new-request-form.tsx:39` | |
| 案件・タスク・操作者 ID の `maxLength` | 64 | `new-request-form.tsx:293`, `:303`, `identity-switch.tsx:63` | |
| 期限の既定 | 現在 + 2 日 | `new-request-form.tsx:44-46` | |
| 案件の既定 | `project-demo-a` | `new-request-form.tsx:235` | |
| 判断の種類 | internal_doc_structure, peer_design_review, verification_scope_change（既定）, priority_change, other_unregistered | `features/dfi/labels.ts:97-103` | |
| DFI 監査の件数 | `limit=100` | `lib/api/dfi.ts:431` | |
| 受信箱の問いの切り詰め | 40 文字 | `dfi-workspace.tsx:209` | |
| `UNCONFIRMED` | 情報未確認 | `request-detail.tsx:34`, `policies-view.tsx:24`, `continuity-view.tsx:20` | |
| `DEMO_MEMBERS`（TCI） | member-demo-01〜04 | `lib/api/tci.ts:143-148` | |
| TCI の sessionStorage | `tci-actor`、イベント `tci-identity-change`、既定 `member-demo-01` | `lib/api/tci.ts:150-152` | |
| `ONBOARDING_OWN_TEXT_MAX` | 80 | `lib/api/tci.ts:445` | 自分の項目の文字数 |
| 自分の項目の ID | `own-` + 16 桁 16 進 | `lib/api/tci.ts:448-452` | |
| 追加の既定フェーズ | days_4_7 | `onboarding-panel.tsx:137` | |
| 推薦の表示件数（文言） | 5 件 | `tci-workspace.tsx:491` | 固定文 |
| 反応の保持（文言） | 90 日 | `tci-workspace.tsx:393-394` | 固定文 |
| 自分の項目の上限（文言） | 10 個 | `onboarding-panel.tsx:178`, `lib/api/tci.ts:206` | 固定文 |
| `NO_FILE_REASON` | 合成環境のため実ファイルはありません | `asset-library.tsx:29` | |
| `AGENT_NOTE` | Agent は作業の下書きを助けるものです。人の資格や判断の代わりではありません。 | `asset-library.tsx:30-31` | |
| Journal の `DEMO_MEMBERS` | member-demo-01, 02 | `lib/api/journal.ts:22-25` | |
| `journal-actor` | Journal と Growth が共有する sessionStorage キー | `lib/api/journal.ts:27`, `lib/api/growth.ts:28` | |
| `MAX_LEARNED` / `MAX_NEXT_STEP` | 1000 / 500 | `lib/api/journal.ts:54-55` | |
| Journal の件数上限（文言） | 500 件 | `lib/api/journal.ts:105` | 固定文 |
| 書き出しのファイル名 | `learning-journal-YYYY-MM-DD.json` / `growth-studio-YYYY-MM-DD.json` | `journal-view.tsx:178`, `growth-view.tsx:175` | |
| `MAX_LINE` | 200 | `lib/api/growth.ts:55` | 注記のみ |
| `MAX_FOCUS` / `MAX_EXPERIENCES` / `MAX_OPPORTUNITIES` | 5 / 10 / 10 | `lib/api/growth.ts:56-58` | |
| `AUDIT_LIMIT` | 50 | `lib/api/governance.ts:59` | |
| `ADMIN_ACTOR` | admin-demo | `lib/api/governance.ts:60` | |
| 監査ルートの limit | 1〜200（既定 100） | `lib/server/audit-route.ts:6-9` | TCI・Journal・Growth |
| `SESSION_COOKIE` | nc_session | `lib/server/identity-forward.ts:10` | |
| `FIELD_MAX`（伝え方） | 400 | `features/collaboration/compose.ts:17` | |
| `FIELD_MAX`（リーダー） | 400 | `features/leadership/leadership-model.ts:89` | |
| `TEXT_MAX`（ルール） | 400 | `features/rule-evolution/rule-model.ts:98` | |
| `NOTE_MAX`（AI レビュー） | 400 | `features/review/review-model.ts:107` | |
| `TEXT_MAX`（仕事の分け方） | 400 | `features/work-design/work-model.ts:178` | |
| 機能フラグの真値 | "1", "true", "yes", "on"（trim・小文字化） | `app/api/*/features/route.ts:7-10` | |

---

## 21. 試験との対応

### 21.1 単体試験（`apps/web/tests/`, Vitest + React Testing Library）

| 画面・部品 | 試験ファイル | 主な確認（describe / it の要約） |
|---|---|---|
| UI-03 | `dfi-workspace.test.tsx` | フラグ OFF で注記だけ（:100）、Shadow Mode・合成データで承認を出さない（:114）、ISO の期限で下書きを作る（:127）、全要求にロールと操作者を付ける（:162）、審査者は版つきで合意（:180）、一覧から外れても結果を見られる（:207）、理由なしで見送り・情報依頼不可（:247）、版ずれの説明（:278）、依頼者の操作は審査者に見えない（:296）、提出（:307）、自分の依頼は審査できない（:327）、期限後だけエスカレーション（:339）、再提出（:375）、L4・未登録の説明（:419）、管理者は監査だけ（:457） |
| UI-03 | `dfi-workbench.test.tsx` | 受信箱と Brief の 2 領域（:87）、段階と「要確認」（:107）、Brief の 4 まとまりの順（:130）、情報未確認（:144）、選択肢を同格に（:153）、点数・割合・バーが無い（:177） |
| UI-03 | `dfi-brief-fields.test.tsx` | 目的・影響の表示と送信（:99, :115, :144, :159） |
| UI-03 | `dfi-sources.test.tsx` | 読める出典だけ、5 つ超・重複の拒否、出典の不可（:84〜:190） |
| UI-03 | `dfi-tasks.test.tsx` | 作業パネル（:68〜:115。管理者には無い） |
| UI-03 | `dfi-delegation.test.tsx` | 代理審査の注記と履歴の印（:84〜:105） |
| UI-21 | `dfi-policies.test.tsx` | 規則の列（:115）、情報未確認（:136）、L4（:143）、食い違い（:153）、変更不可（:174）、台帳（:196）、メンバーには台帳を見せない（:207）、再試行（:228）、管理者は再試行なし（:239）、フラグ OFF（:258）、写しの出どころ（:269）、点数・順位・「承認」が無い（:284） |
| UI-21 | `dfi-proxy.test.ts` | BFF に PUT/PATCH/DELETE が無い（:71） |
| UI-22 | `dfi-continuity.test.tsx` | 実行できる（:99）、止める理由（:118）、PL だけにフォーム（:134）、計画の送信先（:159）、拒否（:193）、列と件数（:218）、safe の条件（:246）、情報未確認（:255）、開始・割当なし（:264）、点数なし（:279）、空（:287）、エラーと再試行（:300）、フラグ OFF（:325） |
| UI-23 | `dfi-analytics.test.tsx` | 表と notice（:66）、人の数字・合計なし（:78）、秘匿セル（:93）、非表示は 0 ではない（:127）、差戻し・期間・見直す場所（:144）、期間なし（:173）、PL への導線（:184）、フラグ（:198） |
| UI-02/12 | `tci-workspace.test.tsx` | フラグ OFF（:72）、5 ブロック（:93）、出典（:110）、情報未確認（:121）、件数の表示（:138）、見出しの外（:161）、人の評価なし（:180）、推薦と理由（:202〜:270）、利用者の切替（:280）、案件なし（:303）、エラー（:315, :330） |
| UI-02 | `tci-feedback.test.tsx` | 反応 3 種（:136〜:238）、誤情報で隠す・戻す（:254〜:326）、全消去（:338〜:407）、表示の種類（:425〜:479）、点数・順位の語なし（:489） |
| UI-12 | `tci-onboarding.test.tsx` | 4 期間と「いま」（:62）、出典（:83）、割合なし（:92）、チェック（:106）、自分の項目の追加・削除（:139）、空は送らない（:189）、上限（:204）、やり直しの確認（:215）、30 日後（:247）、参画前（:263）、エラー（:279）、上限エラー（:288） |
| UI-02/12 | `tci-proxy.test.ts` | 許可リスト、メソッド、DELETE、Origin、クエリ、oidc（:49〜:353） |
| UI-26 | `tci-asset-library.test.tsx` | フラグ OFF（:82）、並び（:92）、版・期限・管理者（:100）、ダウンロード不可（:116）、Agent 注記（:126）、人気なし（:136）、空（:152）、エラー（:161）、絞り込み（:177〜:219） |
| UI-33 | `journal-view.test.tsx` | 一覧と保持（:80）、数・共有なし（:93）、空（:104）、送信（:112）、空は送らない（:140）、直す（:151）、2 段階の削除（:173）、書き出し（:204）、フラグ OFF（:226）、エラーと再試行（:237）、上限（:258） |
| UI-33 | `journal-proxy.test.ts` | 許可リスト、Origin（:78）、本人のヘッダーだけ（:92） |
| UI-07 | `growth-view.test.tsx` | `toLines`（:66）、表示（:73）、点数・おすすめなし（:94）、モードの説明（:106）、空（:119）、送信（:129〜:175）、上限（:205）、削除（:243）、書き出し（:265）、フラグ OFF（:282）、拒否（:290）、利用者（:304） |
| UI-07 | `growth-proxy.test.ts` | 使わないメソッドなし（:69）、Origin（:77）、ヘッダー（:93） |
| UI-35 | `governance-view.test.tsx` | `toRow`（:55）、セル数（:67）、personal の操作者（:80）、admin と limit（:97）、OFF は読まない（:108）、管理者以外（:124）、変更要素なし（:138） |
| UI-35 | `governance-audit-route.test.ts` | TCI・Journal・Growth の監査ルートの limit と本人ヘッダー（:38, :74） |
| UI-36 | `admin-view.test.tsx` | `fetchFeatureStates`（:39, :59）、TSTE features ルート（:79）、表示（:96）、S1〜S6（:106）、切替なし（:136）、人数なし・未接続（:147）、ROLES（:172） |
| UI-08 | `collaboration-hub.test.tsx` | リンク（:25）、Re:Align（:38, :58）、Team Agreement（:67）、点数なし（:74） |
| UI-24 | `communication-bridge.test.tsx` | `composeDraft`（:30〜:72）、確認後のコピー（:96）、変更で確認をやり直し（:126）、失敗（:139）、型の切替と消去（:155）、上限（:167）、宛先は種類だけ（:176）、送らない・残さない（:191）、AI・トーン・送信なし（:211） |
| UI-19 | `leadership-studio.test.tsx` | `composeNote`（:35〜:77）、コピー（:100〜:131）、型の切替（:143, :159）、消去・上限（:167）、注記（:179）、点数なし（:184）、送らない（:194） |
| UI-28 | `rule-evolution.test.tsx` | モデル（:38〜:127）、画面（:165〜:274） |
| UI-18 | `ai-output-review.test.tsx` | モデル（:39〜:105）、画面（:133〜:249） |
| UI-32 | `work-design.test.tsx` | モデル（:50〜:124）、画面（:159〜:279） |
| ナビ | `nav-model.test.ts` | ナビの出し分け（本章では中身を未確認） |
| 共通 | `identity-forward.test.ts`, `api-proxy-writes.test.ts` | 本人ヘッダーと書き込みの中継（本章では中身を未確認） |

### 21.2 E2E（`tests/e2e/`, Playwright）

| ファイル | 対象 | 前提・スキップ条件 | 確認 |
|---|---|---|---|
| `dfi-screens.spec.ts` | UI-21・22・03 | `/api/dfi/features` の `dfi` が偽ならスキップ（:27-33）。`sessionStorage` に `dfi-role` と `dfi-actor=e2e-<role>` を入れる（:10-18） | 規則・L4・変更不可（:35）、メンバーは台帳不可・管理者は両方不可（:68）、管理者の再試行なし（:82）、5 列とメンバーに操作なし（:94）、PL の計画で「実行できる」へ移り、消すと戻る（:124）、1100px を境に横並び／縦積み（:177）、目的と影響が再読み込み後も Brief に出る（:256） |
| `v7-readonly.spec.ts` | UI-35・23 | 390px 幅 | 監査の 5 つの記録、personal は操作者列なし、入力要素 0、書き込み 0、横はみ出しなし（:41）。集計は analytics が偽ならスキップ。API で依頼を 1 件作って提出し、PL で表を確認、人の列・%・スコアなし、メンバーでは注記だけ（:73） |
| `v7-flagged.spec.ts` | UI-26（ほか UI-27・29） | `tci` が偽ならスキップ | `tci-actor=member-demo-03` で `/tci/assets`。資産 1 件以上、各カードの管理者が「情報未確認」、ダウンロードが disabled、本文に %・人気・閲覧数なし、390px で横はみ出しなし（:59-87） |
| `v7-drafts.spec.ts` | UI-24・18・32・28・19・08・36 | クリップボード権限、390px | 各画面で確認前はコピー不可、確認後にコピーしクリップボードの内容を確認、書き込み 0、横はみ出しなし（:59〜:198） |
| `journal.spec.ts` | UI-33 | `journal` が偽ならスキップ | 書く・再読み込み・書き出し・削除、別のメンバーには見えない（:34）、全削除（:101）、スマホ幅とナビのリンク（:122） |
| `growth.spec.ts` | UI-07 | `growth` が偽ならスキップ | 書く・再読み込み・書き出し・削除、別のメンバーには見えない（:34）、点数・おすすめなし、スマホ幅（:101） |
| `v7-screens.spec.ts` | UI-12 | `tci` が偽ならスキップ | 30 日のチェックが再読み込み後も残り、別のメンバーでは「0 /」（:92） |

UI-02 の推薦・反応、UI-08 の Re:Align リンクの有効時は E2E がありません（単体試験のみ）。

---

## 22. コードから読み取れない点・気づいた不整合

（直していません。番号は本文からの参照用です。）

1. **フラグの二重問い合わせ**: `AppRail` は `["features","dfi"]` などのキー（`features/shared/app-rail.tsx:127-143`）、各画面は `["dfi-features"]` などのキーで同じ `/api/*/features` を読むため、1 画面で同じ問い合わせが 2 回走ります。結果は同じなので表示上の害はありません。
2. **BFF 自身の 401 が各画面の文言表に無い**: production で oidc 未設定のとき BFF は `AUTH_NOT_CONFIGURED`（接頭辞なし, `lib/server/identity-forward.ts:85-90`）を返しますが、`dfiErrorText` などは `DFI_AUTH_NOT_CONFIGURED` のような接頭辞つきのコードしか見ません（`lib/api/dfi.ts:263`, `lib/api/tci.ts:202`, `lib/api/journal.ts:101`, `lib/api/growth.ts:102`）。このため production では「ロールと操作者IDを指定してください。」「操作者IDを指定してください。」と、操作者 ID の入力を促す誤った文言になります。Governance の `auditErrorText` だけは `endsWith("AUTH_NOT_CONFIGURED")` で両方を拾います。
3. **DFI の操作者 ID の `pattern` が効かない**: `identity-switch.tsx:69` の `pattern` は、入力がフォームの送信を経ないため検証に使われず、任意の文字列が `X-DFI-Actor` として送られます（最終的な検証は API 次第で不明）。
4. **Governance は常に管理者を名乗る**: `lib/api/governance.ts:117-124` は閲覧者が誰でも `X-<ctx>-Role: admin` と `X-<ctx>-Actor: admin-demo` を送ります。demo モードでは誰でも全コンテキストの監査を読めます。oidc モードではロールの主張だけが通り、API がセッションに対して判定すると読めますが、この章の範囲では確認していません。
5. **監査の limit の扱いがコンテキストで違う**: TCI・Journal・Growth は `lib/server/audit-route.ts` で 1〜200 に限りますが、DFI（`[...path]` 経由）と TSTE（`app/api/tste/audit/route.ts:6-9`）は `limit` を検証せずに API へ渡します。画面が送る値（DFI 100・Governance 50）は範囲内です。
6. **Growth の 1 行 200 字が画面で守られない**: `MAX_LINE = 200`（`lib/api/growth.ts:55`）は使われず、textarea に `maxLength` も行ごとの判定もありません。超えた場合はサーバーの 422 と推測され、文言は「入力内容を確認してください。」だけで、どの行が長いかは分かりません。
7. **UI-24 の宛先の変更で「コピーしました」が残る**: `communication-bridge.tsx:108-111` は `setChecked(false)` だけで `setCopy("idle")` を呼ばないため、宛先を変えた後もコピー済みの文言が残ります（ほかの変更はすべて `copy` を戻す）。
8. **UI-24 と UI-19 で型の切替の挙動が違う**: 伝え方は型を変えても入力を残し（`communication-bridge.tsx:89-93`）、リーダーの準備は消します（`leadership-studio.tsx:38-42`）。どちらもテストで意図どおりとされていますが、画面間で揃っていません。UI-28 の「見込み」は「数字は書かず」と案内するだけで、数字の入力を止めません（`rule-evolution.tsx:31-35`）。
9. **集計の `minCell` と `thresholdDecided` を表示しない**: 型（`lib/api/dfi.ts:346-353`）にあるのに `AnalyticsPanel` は使いません。しきい値が未決定であることは `notice`（サーバー文）に任されています。
10. **サーバーの上限を画面の固定文に重ねている**: 「表示は 5 件までです」（`tci-workspace.tsx:491`）、「90 日」（`:393`）、「1 案件に 10 個まで」（`onboarding-panel.tsx:178`, `lib/api/tci.ts:206`）、「500 件まで」（`lib/api/journal.ts:105`）、「できる（L3 まで）」（`policies-view.tsx:139`）。Journal の上限と保持日数は応答（`maxEntries`, `retentionDays`）でも表示しているため、サーバーの値が変わるとエラー文と本文が食い違います。
11. **Journal の日付の既定が UTC**: `today()` が `toISOString().slice(0,10)`（`journal-view.tsx:24`）のため、日本時間の 0:00〜8:59 は前日の日付が入ります。DFI の期限は `localInput()` でローカル時刻を使っており、方式が揃っていません。
12. **Journal・Growth の利用者切替が SSR と食い違いうる**: `ActorSwitch` は `useState(getJournalActor())`（`journal-view.tsx:281`, `growth-view.tsx:277`）で初期化します。サーバー描画では既定値、ブラウザでは sessionStorage の値になるため、`member-demo-02` を選んでいると水和（hydration）の不一致が起きうると推測します（DFI・TCI は `useSyncExternalStore` でサーバー値を別に渡している）。
13. **TCI の自分の項目は送信前に入力を消す**: `AddOwn` は `onAdd` の直後に `setText("")` します（`onboarding-panel.tsx:147-148`）。保存に失敗すると書いた文が残りません。
14. **DFI の一部の部品に読み込み中・空・再試行が無い**: `/dfi` の `AuditPanel` と `TaskPanel` は読み込み中も空も表示しません（`dfi-workspace.tsx:30-149`）。UI-21・22 は 403 以外に「再試行」を出しますが、`/dfi` の部品には再試行がありません。
15. **エスカレーション理由 `authority_not_found` の UI が無い**: `RequestAction` は `escalate` の理由に `"authority_not_found"` を許しますが（`lib/api/dfi.ts:449`）、画面は `due_date_passed` しか送りません（`request-detail.tsx:430`）。
16. **UI-23 の戻るリンクだけフラグに関係なく出る**: `analytics-view.tsx:162-164` は条件の外にあり、UI-21・22 は有効時だけ出します。
17. **作業カードの「待っている判断」は依頼を開かない**: `continuity-view.tsx:211-215` は `/dfi` へのリンクで、`pendingRequestId` を渡さないため、利用者は受信箱で探し直す必要があります（UI-03 の作業パネルは直接開ける）。
18. **TCI のロールが常に `member`**: `lib/api/tci.ts:183`。PL などのロールで見る手段は画面にありません。`permissionScope`、`accessScope`、`taskTitle`、`unknownFields`（ブリーフ）は受け取っても表示しません。
19. **Governance の機能一覧は 5 つ、Administration は 7 つ**: `/governance` は DFI の集計・根拠ネットワーク・S4〜S6 を出さず、TSTE を常に「有効」と出します（`lib/api/governance.ts:21-27`）。`/admin` は 7 つを環境変数名つきで出します。
20. **画面対応表の記述が古い所がある**: `docs/redesign-v7/02_screen_map.md` の UI-35 の「現行の中身」は「DFI・TCI の監査は API のみ」ですが、`/governance` は DFI・TCI・Journal・Growth の監査も読みます。UI-03 の行は分析を `/dfi` の中と書いていますが、現在は `/dfi/analytics` の別画面です（UI-23 の行は別画面と書いている）。
21. **Web と API のフラグがずれた場合の挙動**: Web の features ルートが真で API が偽（または逆）のとき、画面がどの文言を出すかはコードから読み取れません（API の応答コード次第）。
22. **TanStack Query の既定の retry 回数**: `retry` を指定していない読み込み（UI-03・UI-02 の大半）が失敗時に何回やり直すかは、アプリ共通の `QueryClient` 設定（`app/providers.tsx`）次第で、この章では確認していません。
23. **書き出しのダウンロード**: `URL.revokeObjectURL(url)` を `link.click()` の直後に同期で呼びます（`journal-view.tsx:179-180`, `growth-view.tsx:176-177`）。主要なブラウザでは動くとされますが、環境によってはダウンロードが始まる前に URL が無効になる可能性があります（未検証）。
