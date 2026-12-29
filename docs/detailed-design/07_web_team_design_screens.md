# 07 Web: チーム設計（TSTE）画面の詳細設計

この章は、Web（Next.js）のチーム設計（Team Design / TSTE）画面を、**コードから逆に書き起こした**詳細設計である。コードが正で、この文書はコードが実際にしていることを書く。仕様・ADR と食い違う点は、最後の「コードから読み取れない点・気づいた不整合」に並べ、ここでは直さない。

- 引用は `path:line` で、**`apps/web/` からの相対パス**とする（例: `features/tste/scenario-studio.tsx:56`）。E2E だけはリポジトリ直下からのパス（`tests/e2e/...`）と明記する。
- v7 の画面 ID は `docs/redesign-v7/02_screen_map.md` に合わせる。
- 読んだ時点は 2026-12-28、ブランチ `feature/ui-redesign-v7` の作業ツリー（`tests/e2e/tste-demo.spec.ts`・`tests/e2e/v7-flagged.spec.ts` は未コミットの変更を含む）。

## 0. 対象範囲と画面一覧

### 0.1 対象のファイル

| 区分 | ファイル |
|---|---|
| ルート（App Router） | `app/tste/page.tsx`、`app/tste/{scenarios,replanning,capacity,decisions,projects,overview,me,audit}/page.tsx`、`app/project/page.tsx`、`app/team-design/work/page.tsx` |
| 画面本体 | `features/tste/*.tsx`（26 ファイル）、`features/work-design/work-design.tsx` |
| 表示用の純粋関数・定数 | `features/tste/labels.ts`、`kpi-labels.ts`、`lookup.ts`、`requirement-map.ts`、`use-features.ts`、`features/work-design/work-model.ts` |
| クライアント API | `lib/api/tste.ts` |
| 中継（BFF。参考） | `app/api/tste/**/route.ts`、`lib/server/tste-proxy.ts`、`lib/server/identity-forward.ts` |
| 見た目 | `app/team-design.css`（S1〜S6 の帯・ガードレール・UI-14 の絞り込み）、`app/globals.css`（`tste-*` の共通クラス） |

### 0.2 画面一覧と v7 UI ID の対応

| # | URL | ページ部品 | 本体 | v7 UI ID | 画面上の kicker |
|---|---|---|---|---|---|
| S-00 | `/tste` | `app/tste/page.tsx:14` | （ロール別の振り分けだけ） | UI-06 の入口 | — |
| S-01 | `/tste/scenarios` | `app/tste/scenarios/page.tsx:5`（`Suspense` で包む） | `ScenarioStudio` | **UI-06**（本体）、**UI-14**・**UI-15**（中のセクション）、**UI-27**（送信側） | `TEAM DESIGN · 05 TEAM SCENARIO STUDIO` |
| S-02 | `/tste/replanning` | `app/tste/replanning/page.tsx:3` | `ReplanningStudio` | UI-06 の一部（What-if） | `TEAM DESIGN · 06 DYNAMIC REPLANNING` |
| S-03 | `/tste/capacity` | `app/tste/capacity/page.tsx:5`（`Suspense`） | `CapacityView` | **UI-29** | `TEAM DESIGN · CAPACITY` |
| S-04 | `/tste/decisions` | `app/tste/decisions/page.tsx:5`（`Suspense`） | `DecisionWorkspace` | UI-06 の一部（Decision Log） | `TEAM DESIGN · 07 DECISION WORKSPACE` |
| S-05 | `/tste/projects` | `app/tste/projects/page.tsx:3` | `ProjectStudio` | UI-06 の一部（Role Card） | `TEAM DESIGN · 02 PROJECT & ROLE STUDIO` |
| S-06 | `/tste/overview` | `app/tste/overview/page.tsx:3` | `KpiOverview` | UI-06 の一部（Executive Overview。**UI-20 ではない**。画面対応表の UI-20 行に「TSTE Executive Overview の KPI は別」とある） | `TEAM DESIGN · 11 EXECUTIVE OVERVIEW` |
| S-07 | `/tste/me` | `app/tste/me/page.tsx:3` | `MyPage` | UI-06 の一部、**UI-27**（受信側） | `TEAM DESIGN · 08 MY CAREER / PREFERENCES` |
| S-08 | `/tste/audit` | `app/tste/audit/page.tsx:3` | `AuditView` | UI-35 から参照される TSTE の監査（UI-35 本体は `/governance` で別章） | `TEAM DESIGN · 10 GOVERNANCE / AUDIT` |
| S-09 | `/team-design/work` | `app/team-design/work/page.tsx:3` | `WorkDesign` | **UI-32** | `TEAM DESIGN · 仕事の分け方` |
| S-10 | `/project` | `app/project/page.tsx:5` | なし（`redirect("/tste/scenarios")`） | 旧「チーム探し」の置き換え | — |

- UI-16（Re:Align Workspace `/collaboration/realign`）は **planned** で、この章の範囲には専用画面がない。現行の S6 Re:Align は S-01 の中のタブ（API が S6 の案を返したときだけ）として描かれる（§1.3 の `InterventionsPanel`）。
- kicker の番号（02・05・06・07・08・10・11）は、v7 より前の TSTE の画面番号で、v7 の UI ID とは別物である。

### 0.3 共通の殻

- 各画面は `<div className="app-shell"><AppRail /><main className="tste-page">…` の形（例: `features/tste/scenario-studio.tsx:219-221`）。`AppRail` は全体のナビ（別章）。ナビのモデルでは「チーム設計」の項目が `href: "/tste/scenarios"`, `prefix: "/tste"` で、その子に `/team-design/work` がある（`features/shared/nav-model.ts:113-125`）。
- 合成データの帯は全画面共通で `app/layout.tsx:16` の `SyntheticModeBanner` が出す（別章）。
- `WorkDesign` 以外の TSTE 画面は、見出しの右に `Shadow Mode` のタグと（多くは）`架空データ` のタグを出す。
- `WorkDesign` 以外は、見出しの下に `TsteNav`（サブナビ＋デモ用ロール切替）を出す。

## 1. ロールと操作者の選び方（ブラウザ）

### 1.1 sessionStorage のキー

| キー | 値 | 既定 | 読み出し | 書き込み |
|---|---|---|---|---|
| `tste-role` | `"pl" \| "staffing" \| "member" \| "tno_hr" \| "admin"`（`lib/api/tste.ts:494`） | `"pl"`（`DEFAULT_ROLE`。`lib/api/tste.ts:507`） | `getTsteRole()`（`lib/api/tste.ts:513-521`）。SSR 中（`window` なし）・保存値が未知・storage 例外のときは `"pl"` | `setTsteIdentity(role, actor)`（`lib/api/tste.ts:532-540`） |
| `tste-actor` | 任意の文字列（仮名 ID。例 `p-c`） | `""` | `getTsteActor()`（`lib/api/tste.ts:523-530`） | 同上。保存前に `trim()` |

- 変更通知: `setTsteIdentity` は保存後に `window` へ `tste-role-change` イベント（`ROLE_EVENT`。`lib/api/tste.ts:506`）を投げる（`:539`）。`subscribeTsteIdentity`（`:542-549`）は `tste-role-change` と `storage` の両方を購読する。画面は `useSyncExternalStore(subscribeTsteIdentity, getTsteRole, () => "pl")` でロールを読む（例: `features/tste/tste-nav.tsx:53-57`）。サーバー描画時のスナップショットは常に `"pl"` / `""`。
- 保存できない環境（storage 例外）では既定ロールのまま動く（`lib/api/tste.ts:536-538`）。

### 1.2 リクエストへの載せ方

- `identityHeaders()`（`lib/api/tste.ts:551-556`）が `X-TSTE-Role: <role>` を常に付け、操作者 ID が空でなければ `X-TSTE-Actor: <actor>` を付ける。`get`（`:602-607`）・`post`（`:609-624`）・`send`（`:1383-1399`。PUT/POST）・`downloadTsteExport`（`:1250-1269`）のすべてが使う。
- 中継側（参考。別章）: `proxyTste`（`lib/server/tste-proxy.ts`）が `originRefusal`（状態を変える要求で Origin が自サイト以外なら 403 `ORIGIN_NOT_ALLOWED`）と `identityHeaders(request, "tste")`（`lib/server/identity-forward.ts`）を通す。`NETWORK_COMPASS_TSTE_AUTH=oidc` なら、ブラウザが送ったロールは「付与済みの中からの選択」としてだけ転送し、操作者ヘッダーは捨て、`nc_session` クッキーを Bearer にする。demo では両ヘッダーを転送するが、`NODE_ENV=production` では 401 `AUTH_NOT_CONFIGURED` を返す。
- 汎用中継 `app/api/tste/[...path]/route.ts:8-15` が通すのは本人系（`me/...`）、支援依頼の送信・一覧・取り消し、Role Card の保存だけ。ほかは 404 `NOT_FOUND`。

### 1.3 ロール切替 UI（`RoleSwitch`）

`features/tste/tste-nav.tsx:68-128`。`TsteNav` の中に常に出る。

| 部品 | 実装 | 動作 |
|---|---|---|
| グループ | `div role="group" aria-label="ロールの切替（デモ用）"`（`:89-93`） | — |
| 表示ロール | `select aria-label="表示ロール"`、選択肢は `ROLE_LABEL` の 5 つ（`:96-106`。表示名は `lib/api/tste.ts:496-502`: 管理者／メンバー本人／PL／Staffing／T&O / HR） | 変更で `apply(nextRole, actorValue)` → `setTsteIdentity` → **`window.location.reload()`**（`:83-86`）。理由はコメントのとおり「どの画面もロール依存のデータを持つので、きれいな状態から始め直す」 |
| 操作者ID | `input aria-label="操作者ID" maxLength=64 pattern="[A-Za-z0-9_.:@\-]*" placeholder="例: p-c（任意・仮名）"`（`:110-121`） | 入力中はローカル状態 `actor`（`:79`）。**blur 時**に、入力値の trim が保存値と違えば `apply(role, actor)` で保存して再読み込み（`:113-116`）。`pattern` はフォーム送信が無いので強制されない |
| 説明 | 「デモ用の切替です。実運用では SSO のロールを使います（MVP2）。」（`:123-125`） | — |

### 1.4 ロールごとに使える画面

`SCREENS_BY_ROLE`（`features/tste/tste-nav.tsx:29-49`）。コメントは「サーバーの権限を写したもの（最小権限）」。

| ロール | 使える画面（ナビの順） | `/tste` の行き先（`homeFor`。`:61-64`） |
|---|---|---|
| `pl` | scenarios, replanning, capacity, decisions, projects, overview | `/tste/scenarios` |
| `staffing` | 同上 | `/tste/scenarios` |
| `tno_hr` | projects, overview | `/tste/projects` |
| `member` | me | `/tste/me` |
| `admin` | audit | `/tste/audit` |

- `TsteNav`（`:130-161`）: 許可された画面だけをリンクで出し、今の画面に `aria-current="page"`（`:143`）。今の画面がロールに許されていなければ `role="note"` で「「{画面名}」は、いまのロール（{ロール名}）では使えません。」と「このロールで使える画面へ」リンクを出す（`:152-158`）。
- `useCanUse(screen)`（`:52-59`）: 許されない画面では API を呼ばないための判定。**使う画面と使わない画面がある**（§各画面の「状態管理」と §不整合を参照）。
- ナビ項目の表示名（`ITEMS`。`:15-24`）: シナリオ比較／再計画（What-if）／稼働の見通し／決裁（Decision Log）／Project & Role／Executive Overview／自分の希望／監査ログ。

### 1.5 エラー文言（`tsteErrorText`）

`lib/api/tste.ts:570-584`。サーバーの detail は決して出さない。判定順は次のとおり。

| 順 | 条件 | 文言 |
|---|---|---|
| 1 | `status === 403` | このロールには、この操作は許可されていません。 |
| 2 | `code === "TSTE_DECISION_BLOCKED"` | 必須条件を満たさない構成のため、推薦として記録できません。 |
| 3 | `status === 422` | 入力内容を確認してください。 |
| 4 | `code === "TSTE_AUTH_NOT_CONFIGURED"` | この環境では本人確認がまだ設定されていないため、チーム設計は使えません。 |
| 5 | `status === 401` | ロールが指定されていません。 |
| — | それ以外（404・500・ネットワーク例外など） | 呼び出し側が渡す fallback |

`TsteApiError`（`:558-567`）は `status` と `code`（応答 JSON の `error.code`。JSON でなければ `null`。`:586-595`）を持つ。メッセージは `Failed to <what>`（画面には出ない）。

## 2. クライアント API モジュール（`lib/api/tste.ts`）

すべて同一オリジンの `/api/tste/...`（BFF）を叩く。`signal` を受け取るものは TanStack Query の `AbortSignal` をそのまま渡す。失敗時は `TsteApiError` を投げる（`fetchTsteFeatures` だけは例外を投げない）。

### 2.1 関数一覧

| 関数 | 行 | メソッドと URL | 送る本文 | 返す型 | 使う画面 |
|---|---|---|---|---|---|
| `fetchTsteDatasets` | `:919-927` | GET `/api/tste/datasets` | — | `DatasetSummary[]`（`body.datasets`） | S-01, S-02, S-05, S-06, S-07 |
| `fetchTsteOverview` | `:929-940` | GET `/api/tste/datasets/{datasetId}/overview` | — | `ProjectOverview` | S-02（スキル・拠点の候補）, S-05 |
| `fetchTsteKpi` | `:942-953` | GET `/api/tste/datasets/{datasetId}/kpi` | — | `KpiOverview` | S-06 |
| `fetchTsteCapabilityGraph` | `:955-967` | GET `/api/tste/scenarios/{runId}/capability-graph?scenarioId=` | — | `GraphProjection` | S-01（UI-14） |
| `fetchTsteCapabilityPlan` | `:969-981` | GET `/api/tste/scenarios/{runId}/capability-graph/complements?scenarioId=` | — | `ComplementPlan` | S-01（UI-15） |
| `fetchTsteCapabilityDiff` | `:983-998` | GET `/api/tste/capability-graph/diff?fromRunId&fromScenarioId&toRunId&toScenarioId` | — | `ProjectionDiff` | S-01, S-02 |
| `fetchTsteFeatures` | `:1001-1012` | GET `/api/tste/features` | — | `{ capabilityGraph: boolean }`。失敗・例外・非 OK はすべて `false` | S-01, S-02, S-05 |
| `runTsteScenarios` | `:1014-1028` | **POST** `/api/tste/datasets/{datasetId}/scenarios` | `{ seed, ...settings }` | `StoredRun` | S-01, S-02 |
| `fetchTsteRun` | `:1030-1038` | GET `/api/tste/scenarios/{runId}` | — | `StoredRun` | S-01（`?run=`）, S-02（差分の変更前）, S-03, S-04 |
| `fetchCapacityPlan` | `:1081-1094` | GET `/api/tste/scenarios/{runId}/capacity?scenarioId=` | — | `CapacityPlan` | S-03 |
| `recomputeTste` | `:1096-1109` | POST `/api/tste/scenarios/{runId}/recompute` | `RecomputeRequest`（`seed?, events?, keepTeamFixed?, policy?, pins?, exclusions?`） | `RecomputeResult` | S-01（条件変更）, S-02（イベント） |
| `evaluateTsteTeam` | `:1111-1124` | POST `/api/tste/scenarios/{runId}/evaluate-team` | `{ assignments: {roleId, personId, isStretch}[] }` | `TeamEditResult` | S-01（手動編集） |
| `fetchTsteDecisions` | `:1193-1205` | GET `/api/tste/scenarios/{runId}/decisions` | — | `DecisionView[]` | S-04 |
| `recordTsteDecision` | `:1207-1220` | POST `/api/tste/scenarios/{runId}/decisions` | `DecisionInput` | `DecisionView` | S-04 |
| `confirmTsteDecision` | `:1222-1236` | POST `/api/tste/decisions/{decisionId}/confirmations` | `{ response: "confirm"\|"decline", slot }` | `DecisionView` | S-04, S-07 |
| `fetchTsteAudit` | `:1238-1247` | GET `/api/tste/audit?limit=100` | — | `AuditEvent[]` | S-08 |
| `downloadTsteExport` | `:1250-1269` | GET `/api/tste/datasets/{datasetId}/export?format=` | — | ファイル（Blob を `a[download]` で保存。名前は `content-disposition` の filename、無ければ `{datasetId}.{format}`） | S-05 |
| `fetchMyProfile` | `:1401-1412` | GET `/api/tste/me/profile?datasetId=` | — | `MyProfile` | S-07 |
| `saveMyPreference` | `:1414-1424` | **PUT** `/api/tste/me/preferences` | `{ datasetId, ...PreferenceForm }` | `MyProfile` | S-07 |
| `revokeMyPreference` | `:1426-1433` | POST `/api/tste/me/preferences/revoke` | `{ datasetId }` | `MyProfile` | S-07 |
| `createMyOffer` | `:1435-1445` | POST `/api/tste/me/support-offers` | `{ datasetId, ...OfferForm }` | `MyProfile` | S-07 |
| `revokeMyOffer` | `:1447-1457` | POST `/api/tste/me/support-offers/{offerId}/revoke` | `{ datasetId }` | `MyProfile` | S-07 |
| `fetchMyRequests` | `:1459-1471` | GET `/api/tste/me/support-requests?datasetId=` | — | `IncomingRequest[]` | S-07 |
| `answerMyRequest` | `:1473-1483` | POST `/api/tste/me/support-requests/{requestId}/answer` | `{ response: "accept"\|"decline" }` | `IncomingRequest` | S-07 |
| `fetchMyDecisions` | `:1485-1497` | GET `/api/tste/me/decisions?datasetId=` | — | `MyDecision[]` | S-07 |
| `fetchMyActivity` | `:1499-1507` | GET `/api/tste/me/activity?limit=30` | — | `AuditEvent[]` | S-07 |
| `sendSupportRequest` | `:1509-1525` | POST `/api/tste/scenarios/{runId}/support-requests` | `{ offerId, roleId, hoursPerWeek, purpose?, neededBy? }` | `RunSupportRequest` | S-01 |
| `withdrawSupportRequest` | `:1528-1538` | POST `/api/tste/scenarios/{runId}/support-requests/{requestId}/withdraw` | `{}` | `RunSupportRequest` | S-01 |
| `fetchRunSupportRequests` | `:1540-1552` | GET `/api/tste/scenarios/{runId}/support-requests` | — | `RunSupportRequest[]` | S-01 |
| `saveRoleCard` | `:1554-1565` | **PUT** `/api/tste/datasets/{datasetId}/roles/{roleId}` | `RoleCardForm` | `ProjectOverview`（保存後の全体） | S-05 |

パスの可変部はすべて `encodeURIComponent` を通す。

### 2.2 主な型（画面が読むフィールド）

| 型 | 行 | 画面が使う主なフィールド |
|---|---|---|
| `DatasetSummary` | `:32-41` | `datasetId`, `name`（選択肢）, `asOf`（データ時点・必要な日の下限）, `isFictitious`（S-01 の「架空データ」タグ） |
| `StoredRun` | `:388-407` | `runId`, `datasetId`, `project`（名前・期間・成果）, `people`（`PersonLabel`: `personId`, `pseudonym`, `currentRole`）, `roles`（`RoleLabel`）, `offers`（`OfferLabel`）, `assets?`, `run.{metadata, scenarios, unavailablePurposes, failure, operatingImprovement}`, `appliedEvents`, `config` |
| `Scenario` | `:240-255` | `scenarioId`, `purposes`, `proposal.assignments`, `proposal.backups?`, `supportPlan`, `evaluation`, `metrics`, `explanation`, `provisional`, `interventions?`, `expectedEffects?`, `blockedAssets?`, `opportunity?`, `resilience?`。`humanDecisionRequired` は**どの画面も読まない** |
| `Evaluation` | `:144-156` | `feasibility`, `counts.{passed,pendingConfirmation,requiresApproval,failed}`, `results[]`（`ConstraintResult`）, `coverage[]`。`unfilledCriticalRoleIds`・`confirmedSupportHoursByRole` は画面では未使用 |
| `ObjectiveMetrics` | `:158-171` | 目的別の 12 指標（§3.1.3 の表） |
| `SearchConfig` / `ObjectivePolicy` | `:347-386` | 条件変更パネルの初期値。`DEFAULT_POLICY`（`:357-365`）: 5 つの重みが 1、`verifiedOnly=false`、`maxPeakUtilization=null` |
| `RecomputeResult` | `:471-476` | `baseRunId`, `after`, `diff`（`RunDiff`）, `impact`（`ReplanImpact \| null`） |
| `TeamEditResult` | `:409-416` | `evaluation`, `canMarkExecutable`（`blocking`・`metrics` は画面未使用） |
| `DecisionView` / `DecisionRecord` | `:1134-1171` | `decision.{kind, rationale, decidedByRole, decidedById, createdAt, scenarioId, override, openConditions}`, `status`, `slots[].{slot,state}`, `hasOpenConditions`。`noExternalWrite`・`requiredSlots`・`snapshotHash`・`feasibilityAtDecision`・`finalAssignments` は画面未使用 |
| `CapacityPlan` | `:1072-1079` | `weeks[]`, `roles[]`, `candidates[]`, `peakWeeks`, `unknownWeeks`, `scenarioId` |
| `GraphProjection` | `:786-804` | `nodes`, `edges`, `roles[]`（`RoleCoverageView`）, `warnings`, `interventions`, `expectedEffects`, `blockedAssetRefs`, `opportunity`, `resilience`, 版の 3 つと `snapshotHash` |
| `ComplementPlan` | `:900-913` | `gaps[]`（`GapPlan`: `here`, `elsewhere`）, `gapsWithoutAnyComplement`, `warnings`, 版と `snapshotHash` |
| `ProjectionDiff` | `:857-871` | `feasibilityBefore/After`, `roles[]`（`RoleChange`）, `unchangedRoles`, `skillStatusCounts`, `pendingSupportBefore/After`, `interventionsBefore/After` |
| `KpiOverview` / `Indicator` | `:646-663` | `indicators[].{indicatorId, kind, value, minimum, maximum, sampleSize}`, `basedOnRunId`, `basedOnRunAt`, `runsRecorded` |
| `MyProfile` | `:1308-1317` | `preference`（`SharedPreference`）, `preferenceInEffect`, `offers[]`（`MyOffer`: `offer`, `inEffect`, `committedHours`）, `skillOptions`, `datasetId` |
| `IncomingRequest` | `:1339-1354` | `projectName`, `roleTitle`, `hoursPerWeek`, `createdAt`, `acceptanceStatus`, `purpose?`, `neededBy?`, `withdrawnAt?`（`requestedByRole` は画面に出さない） |
| `RunSupportRequest` | `:1356-1369` | `expertPseudonym`, `roleTitle`, `hoursPerWeek`, `createdAt`, `acceptanceStatus`, `purpose?`, `neededBy?`, `withdrawnAt?` |
| `MyDecision` | `:1371-1381` | `myRoles`, `myState`, `mySlot`, `status`, `createdAt`（`kind`・`hasOpenConditions`・`decidedByRole` は画面未使用） |
| `SupportPurpose` | `:1336-1337` | `review` / `design_advice` / `kickoff` / `knowledge_transfer`（固定。自由記述なし） |

### 2.3 共通の表示関数（`features/tste/labels.ts`・`lookup.ts`）

| 関数・定数 | 行 | 内容 |
|---|---|---|
| `buildLookup(stored)` | `lookup.ts:16-27` | `personName(id)`: id が無ければ `—`、見つからなければ **id そのもの**、見つかれば `pseudonym`。`roleTitle(id)`: 見つからなければ id |
| `FEASIBILITY_LABEL` | `labels.ts:37-42` | `feasible`=実行可能（全条件が確認済み）／`feasible_with_confirmations`=確認待ちあり（実行前に確認が必要）／`awaiting_approval`=承認待ち（実行不可）／`infeasible`=実行不可（必須条件の違反）。**「実行可能」と呼ぶのは全条件確認済みのときだけ** |
| `STATUS_PRESENTATION` | `:50-56` | failed ✕ 必須違反／passed ✓ 充足／pending_confirmation ◌ 確認待ち／requires_approval ⚑ 承認待ち |
| `SKILL_STATUS_PRESENTATION` | `:58-67` | below_required ✕ 水準未満／met ✓ 充足／not_assigned — 未配置／supported_stretch ✓ 支援付き Stretch／unconfirmed ◌ 未確認 |
| `EVIDENCE_LEVEL_LABEL` | `:69-76` | L1〜L5 はそのまま、`unknown`=未確認（低い水準として扱わない） |
| `reasonNote(status, code)` | `:113-120` | `INFEASIBLE_HARD_CONSTRAINT` を違反以外（確認待ち・承認待ち）では出さない |
| `formatPercent` | `:122-124` | `Math.round(v*100)%` |
| `formatMetricValue` | `:151-157` | `null` は `—`、比率の 3 指標は %、他は数のまま |
| `formatDateTime(iso)` | `:253-258` | ローカル時刻 `YYYY-MM-DD HH:mm`。解釈できなければ元の文字列 |
| `slotLabel(slot)` | `:199-206` | `pl`→PL、`staffing`→Staffing、`member:<id>`→`本人: <仮名>` |
| `activityLabel(event)` | `:242-251` | `detail` のコード → `ACTION_LABEL[action]` → `action` の順で言葉にする |
| `StatusBadge` | `status-badge.tsx:4-20` | 記号（`aria-hidden`）＋言葉＋色（`tste-badge--{tone}`）。**色だけで状態を伝えない**（NFR-10） |

## 3. 画面ごとの設計

### 3.0 S-00 `/tste`（入口）

- **目的**: ロールごとに、最初に使える画面へ送る。
- **実装**: `app/tste/page.tsx:14-25`。`useSyncExternalStore` でロールを読み、`useEffect` で `router.replace(homeFor(role))`。描画は `null`。
- **行き先**: §1.4 の表。サーバー描画では `"pl"` 扱いなので、ハイドレーション後に実ロールで置き換わる。
- **S-10 `/project`**: `app/project/page.tsx:5-7` でサーバー側 `redirect("/tste/scenarios")`。コメントは「チーム探しは関係の強さで人を採点していた（HC-R1）。関係データを読まないチーム設計（ADR-011）に置き換えた」。

---

### 3.1 S-01 `/tste/scenarios` シナリオ比較（UI-06・UI-14・UI-15・UI-27 送信側）

#### 3.1.1 画面 ID・URL・目的

- **UI-06 Team Design**（`02_screen_map.md` の状態: enhanced。S1〜S6 の状態の帯・ガードレール・趣旨の一文。D35）。
- URL: `/tste/scenarios`、クエリ `?run=<runId>`（保存済みの実行を開く。再計画画面から来るとき）。
- 目的（画面の一文。`features/tste/scenario-studio.tsx:226-229`）: 「複数のチーム案を同格に並べ、人が比べて選ぶための画面です。案は決まった手順の探索で作ります（AI が配置を決めることはありません）。」
- 使えるロール: `pl`, `staffing`（`useCanUse("scenarios")`。`:97`）。

#### 3.1.2 構成部品

```
ScenarioStudio (scenario-studio.tsx:76)
├─ AppRail (:220)
├─ header (:222-240)  kicker / h1「チーム設計シナリオ」/ 趣旨 / TsteNav current="scenarios" / Shadow Mode・架空データ タグ
├─ section「案件の条件」(:242-284) データセット select + 文脈 dl
├─ エラー p[role=alert] (:286-299) / 読み込み p[role=status] (:300-307)
├─ (stored && lookup のとき)
│  ├─ FailurePanel {stored, lookup}                (failure-panel.tsx:5)
│  ├─ ScenarioStatusStrip {stored}                 (scenario-status-strip.tsx:34)   ← UI-06 の帯
│  ├─ DiffPanel {diff, lookup}  (recomputed のとき) (diff-panel.tsx:10)
│  ├─ ConditionPanel {stored, busy, onApply} key=runId (showConditions のとき) (condition-panel.tsx:30)
│  ├─ div.tste-grid（案が 1 つ以上のとき）
│  │  ├─ aside 左: SupportPanel {lookup, scenario} (support-panel.tsx:6)
│  │  │           SentRequestsPanel {requests, runId} (sent-requests-panel.tsx:101) ← UI-27
│  │  │           「生成できなかった目的」(:333-361)
│  │  ├─ section 中央: tablist（案ごとの tab）(:368-388)
│  │  │           tabpanel: 目的の説明 / 統合の注記 / 暫定案 / TeamTable (team-table.tsx:10)
│  │  │           ConstraintPanel (constraint-panel.tsx:14)
│  │  │           ExplanationPanel (explanation-panel.tsx:17)
│  │  │           ExtendedPanel (extended-panel.tsx:5)        ← S4/S5
│  │  │           InterventionsPanel (interventions-panel.tsx:12) ← S6
│  │  │           EditPanel key=`${runId}-${scenarioId}` (showEdit のとき) (edit-panel.tsx:31)
│  │  └─ aside 右: TradeoffPanel {metrics} (tradeoff-panel.tsx:53)
│  │              「探索の範囲と再現性」(:432-469)
│  ├─ CapabilityGraphSection {runId, scenarioId} (capability-graph-panel.tsx:423) ← UI-14
│  ├─ CapabilityPlanSection {runId, scenarioId, scenarios} (capability-plan-panel.tsx:288) ← UI-15
│  ├─ ComparePanel {lookup, onRemove, scenarios=compared, stored} (compare-panel.tsx:6)
│  ├─ CompareDiffSection {runId, scenarios=compared} (capability-diff-panel.tsx:237)
│  └─ OperatingPanel (operatingImprovement があり、今の案に interventions が無いとき) (operating-panel.tsx:4)
├─ footer.tste-actions-bar (:506-610)
│  ├─ SupportRequestFields {minDate, onChange, value} (sent-requests-panel.tsx:42) ← UI-27
│  └─ ボタン列・リンク・結果メッセージ・注記
└─ GuardrailStrip (scenario-status-strip.tsx:78)  ← UI-06 のガードレール
```

#### 3.1.3 表示項目

**案件の条件**（`:242-284`）

| 表示 | API フィールド | 整形 | 無い・空のとき |
|---|---|---|---|
| データセット（select） | `DatasetSummary.name` / `datasetId` | そのまま | 一覧が空なら選択肢なし、`value=""` |
| 案件 | `stored.project.name` | そのまま | `stored` が無ければ dl ごと出さない |
| 期間 | `stored.project.period` | `formatPeriod` → `start 〜 end` | 同上 |
| 案件の成果 | `stored.project.outcome` | そのまま | 同上 |
| データ時点 | `summary.asOf` ?? `metadata.asOf` | そのまま | どちらも無ければ空 |
| 必須条件 | `active.evaluation.counts` | `充足 n／確認待ち n／承認待ち n／違反 n` | 案が無ければ `—` |

**S1〜S6 の状態の帯**（`scenario-status-strip.tsx:34-68`）

- 並びは固定の `PURPOSE_ORDER`（delivery, balanced, growth, opportunity, resilience, realign。`:7-14`）。見出し「設計シナリオ（S1〜S6）」。各チップは `S{n} {PURPOSE_LABEL}` と状態。
- 状態 `purposeState`（`:24-32`）: どれかの案の `purposes` に含まれる→`made`「この実行で作成」／`run.unavailablePurposes` にある→`not_made`「作れなかった」＋「（理由は「生成できなかった目的」に）」／それ以外→`not_in_run`「この実行の対象外」。
- `li data-state` と `data-testid="tste-status-{purpose}"`。CSS では `not_in_run`・`not_made` を破線にするだけ（`app/team-design.css:28-31`）。**どれも強調しない**（勝者を置かない）。
- 注記: 「「対象外」は、この環境で有効になっていない目的か、まだ作られていない目的です。どの案が良いかは、このツールは決めません。」

**シナリオのタブ**（`:368-415`）

| 表示 | フィールド | 整形 |
|---|---|---|
| タブ名 | `s.purposes`、`s.scenarioId` | `purposesLabel` で `PURPOSE_LABEL` を ` + ` で連結（同じ構成になった目的は 1 案にまとまる） |
| 目的の説明 | `active.purposes` | `PURPOSE_HINT`（`labels.ts:23-30`）を ` / ` で連結 |
| まとめた注記 | `purposes.length > 1` | 「{目的} は同じ構成になったため、1つの案にまとめています。」 |
| 暫定案 | `active.provisional` | `role="status"` で「暫定案: 探索が時間内に完了していません。最適性は保証されません。」 |

**TeamTable**（`team-table.tsx:10-135`）: `stored.roles` を行に、列は Role／担当／Evidence（要求水準に対する確認状況）／支援・レビュー。

| 列 | フィールド | 整形 | 空のとき |
|---|---|---|---|
| Role | `role.title`, `capacityHoursPerWeek`, `isCritical` | `{h}h/週・必須` / `・任意` | — |
| 担当 | `proposal.assignments[roleId].personId` → `person.pseudonym`, `currentRole`、`isStretch` | Stretch なら「Stretch（レビュー付き）」タグ | 「未配置」（任意 Role なら「未配置（任意 Role）」） |
| Evidence | `evaluation.coverage[roleId].skills[]` | `skillId` を code、`要求 L?`、`・検証済み L?`（あるとき）、`・参考`（soft）、`StatusBadge(SKILL_STATUS_PRESENTATION)` | `—` |
| 支援・レビュー | `supportPlan` のうち同じ roleId | Expert の仮名、`SUPPORT_TYPE_LABEL`、`・{h}h/週`、`accepted` なら「承諾済み」、それ以外は「承諾待ち」 | `—` |

**ConstraintPanel**（`constraint-panel.tsx:14-71`）: 見出し「必須条件の判定」。`FEASIBILITY_LABEL` を `role="status"` で、tone は feasible=ok／infeasible=violation／他=pending。件数 4 つ。`status !== "passed"` の結果だけを `StatusBadge`＋`{Role 名}: {message}`＋`（reasonNote）`＋`details「対応案」`（remedies）で並べる。無ければ「未解決の条件はありません。」。

**ExplanationPanel**（`explanation-panel.tsx:17-36`）: 見出し「この案が選ばれた理由と前提」。ブロックは 選ばれた理由／得られること／トレードオフ／他の案との違い（見送り側の見方）／未確認・不確実な点。空の配列のブロックは出さない。最後に「根拠: {evidenceRefs を、で連結 または —}／データ時点 {dataAsOf}」。

**ExtendedPanel**（S4/S5。`extended-panel.tsx:5-59`）: `opportunity` も `resilience` も無ければ出さない。

- 見出し: 両方→「チーム外の支援と副担当」、S4 だけ→「チーム外の支援」、S5 だけ→「副担当（欠員時の引継ぎ）」。
- S4: 「チーム外の Expert の支援 n 件・再利用できる資産 n 件（承諾や承認を得るまでは、確定した支援には数えません）」。
- S5: 「副担当を置ける Role: {round(backupCoverage*100)}%・副担当のいない必須 Role: n 件・1人が担う Role の最大数: n」。副担当の一覧（`{Role}: 副担当 {仮名}`）、無ければ「副担当を置ける Role はありません。」。注記「副担当は平常時の稼働には数えません。本人と関係者の合意が取れるまでは案にすぎず、決裁の確認の対象にもなっていません。」

**InterventionsPanel**（S6 Re:Align。`interventions-panel.tsx:12-66`）: `interventions` が空なら出さない。見出し「見直す内容（人員は変更しません）」。各項目は `INTERVENTION_KIND_LABEL`・`summary`・「理由: …・対象: {Role}・週{h}時間」・`StatusBadge(INTERVENTION_STATUS)`（proposed ○ 提案（チームの合意が必要）／pending_acceptance … 承諾待ち（確定扱いにしない）／pending_approval … 利用の承認・確認待ち（確定扱いにしない）／confirmed ✓ 確認済み。`labels.ts:271-291`）。`blockedAssets` があれば件数だけ「再利用が許可されていない資産が n 件あり、利用できません。名称や内容は表示しません。」（`role="note"`）。`expectedEffects` は「期待される変化（未検証の仮説）」として `EFFECT_METRIC_LABEL: EFFECT_DIRECTION_LABEL`（改善する見込み／変化なし／不明／増える見込み）だけ。**数値は出さない**。

**SupportPanel**（`support-panel.tsx:6-59`）: 見出し「支援関係（Expert / Mentor）」。`{Role} ─── or ┄┄┄（aria-hidden） {Expert 仮名} {種類}・{h}h/週 [承諾済み | 承諾待ち（確定工数に含めない）]`。空なら「この案で想定する Expert の支援はありません。」。注記「本人が支援可能と申告した Expert のみを表示します。この画面は人間関係のデータを使っていません。」

**生成できなかった目的**（`:333-361`）: `unavailablePurposes` が 1 件以上のとき。`purposesLabel`・`（reasonLabel(reasonCode)）`・`detail`・`details「安全な代替策」`。

**FailurePanel**（`failure-panel.tsx:5-39`）: `run.failure` があるとき。見出し「案を生成できませんでした」、`reasonLabel`＋`（reasonCode）`、`detail`、「条件を満たす候補がいない Role: …」、h4「安全な代替策」の一覧。

**TradeoffPanel**（目的別の指標。`tradeoff-panel.tsx:11-80`）: 注記「案ごとの目的別の値です。人物の評価ではなく、統合スコアも算出しません。」。`metricRows`:

| 行 | フィールド | 値 | 補足 |
|---|---|---|---|
| 必須 Role の充足 | `criticalRoleCoverage` | % | 横棒（`aria-hidden`） |
| 検証済みスキル充足率 | `verifiedSkillCoverage` | % | 横棒 |
| 確認待ち・承認待ち | `unconfirmedItems` | n 件 | — |
| ピーク稼働率 | `peakUtilization` | % | 横棒は 1 で頭打ち、1 超で「空きを超過」 |
| 兼務している人数 | `multiRolePeople` | n 人 | — |
| Stretch の Role | `stretchRoles` | n 件 | 「公開された希望 n 件」 |
| 支援工数（h/週） | `supportHoursConfirmed/Pending` | `確定 n / 承諾待ち n` | 「承諾待ちは確定に含めない」 |
| 拠点をまたぐ依存 | `crossLocationDependencies` | n 件 | — |
| 拠点数 | `distinctLocations` | n | — |
| 最短のコアタイム重複 | `minCoreOverlapHours` | n 時間 | `null` は「—（1人のみ）」 |

**探索の範囲と再現性**（`:432-469`）: 探索したチーム候補 `candidateTeamsExamined 件（ノード nodesExamined）`／探索の完了 `exhausted ? 全探索 : 範囲限定（最適性は保証されません）`／Snapshot `snapshotHash` 先頭 12 文字・`seed`／版 `rulesVersion / searchVersion`。

**DiffPanel**（再計算の後。`diff-panel.tsx:10-74`）: 見出し既定「前回との差分」。目的ごとに `PURPOSE_LABEL`、`CHANGE_STATUS_LABEL`（新しく生成された／変わった／生成できなくなった／変化なし）、`before → after` の案 ID、担当の変化（`{Role}: {前} → {後}`）、指標の変化（`METRIC_LABEL: 前 → 後`）。空なら「比較できる案がありません。」。

**ComparePanel**（`compare-panel.tsx:6-115`）: 比較が 2 案未満なら説明だけ（「「この案を比較」で2案以上（最大3案）を選ぶと…」）。2〜3 案では表: 判定（`FEASIBILITY_LABEL`）、Role ごとの担当の仮名、`metricRows` の各行。値が案で異なる行は `tste-differs` クラス＋ `sr-only`「（案により異なる）」。列見出しに「比較から外す」。注記「色付きの行は、案によって値が異なる項目です。」

**OperatingPanel**（`operating-panel.tsx:4-46`）: 見出し「現行チームの運営改善案（人員は変更しません）」。`note`、現行の担当、`{n} 拠点・拠点をまたぐ依存 n 件・最短のコアタイム重複 n 時間`、`actions`（topic・action・理由）。空なら「提案できる運営上の改善はありません。」。S6 の案（`interventions` あり）を開いているときは同じ助言の重複を避けて出さない（`scenario-studio.tsx:496-502`）。

**UI-14 根拠ネットワーク**（`CapabilityGraphSection`。`capability-graph-panel.tsx:423-451`）

- フラグ `capabilityGraph`（`useFeatures()`。`use-features.ts:6-13`。サーバーの `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`）が `false`、または未取得の間はセクションごと出さない。
- 見出し「根拠ネットワーク（読み取り専用）」、注記「この案の判定を、Role・スキル・根拠・支援・資産・副担当のつながりとして写したものです。判定は変えません。人どうしの関係や点数は扱いません。」
- 「根拠ネットワークを表示／閉じる」ボタン（`aria-expanded`）。開くまで API を呼ばない。
- 開いた中身（`GraphView`。`:368-420`）: 記号の見方（`Legend`）→ 要約（`Summary`）→ 種類の絞り込み（`KindFilter`）→ 階層（`Hierarchy`）→ 警告 → 版。

| 要素 | フィールド | 表示 |
|---|---|---|
| ノードの種類 | `GraphNodeType` | `NODE_LABEL`（`:34-47`）: ▣ プロジェクト／◆ Role／■ 作業／● スキル／▲ 根拠／○ 担当／◇ 支援／◈ 資産／▷ 見直し。記号は `aria-hidden`、言葉で種類を出す |
| 階層 | `nodes(type=project)` → `edges(PROJECT_HAS_ROLE)` で Role を振り分け → `roles[]` | プロジェクト → Role（必須 Role、`STATUS_PRESENTATION[constraintStatus]` または「担当なし」） → 担当（`assigneeLabel`）／スキル（`必須・参考`、`L? 以上`、`SKILL_STATUS_PRESENTATION[coverage]`、「確認済みの最高水準: L?」または「確認済みの水準はまだありません」）→ 根拠／支援／資産／副担当（案）／見直し／作業 |
| 根拠 | `nodes[evidence:<id>].evidence` | `EVIDENCE_STATUS_PRESENTATION`（確認済み／期限切れ／未確認／確認者なし）、確認日・期限・出典。未確認系には「（能力が足りないという意味ではなく、確認が必要という意味です）」 |
| 支援 | `RoleCoverageView.support[]` | `{expertLabel}の支援（種類・h/週）`＋`SUPPORT_STATUS_PRESENTATION`（pending は「承諾待ち（確定扱いにしない）」） |
| 資産 | `assets[]` | 名前、`（{skillId} の補助）`、`ASSET_AVAILABILITY_PRESENTATION`（再利用できる／再利用の承認待ち（承認前は使えない）／再利用の可否が未確認（確認前は使えない）） |
| 副担当 | `backups[]` | 「副担当（案）: {label} 本人の合意はまだ取っていません」 |
| チーム全体の見直し | `interventions` で `roleId === null` | 最初のプロジェクトの下にだけ出す |
| 要約 | `opportunity`, `resilience`, `blockedAssetRefs`, `expectedEffects` | 「チーム外の支援 n 件・再利用できる資産 n 件」／「単独の担当に頼る Role n 件・副担当の案がある Role n 件（全 m 件）」（D41 で割合から件数に変更）／使えない資産は件数のみ／期待される変化は方向だけ |
| 版 | `projectionVersion`, `rulesVersion`, `taxonomyVersion`, `snapshotHash` 先頭 12 | 「投影 …・ルール …・用語集 …・入力の識別子 …」 |

- 絞り込み（`FILTERABLE`。`:92-100`）: スキル・根拠・支援・資産・担当・見直し・作業のチェックボックス。初期値は全部表示。プロジェクトと Role は常に出る。スキルを隠すと、その下の根拠も隠れる（スキルの `li` ごと出さないため）。**表示だけで、再取得しない**（ローカル状態 `shown`）。

**UI-15 補完の計画**（`CapabilityPlanSection`。`capability-plan-panel.tsx:288-324`）

- 同じフラグで出し分け。見出し「補完の計画（読み取り専用）」。注記「…新しい依頼や配置は作りません。判定は変えず、どれが良いかも示しません。」。「補完の計画を表示／閉じる」で開くまで呼ばない。
- 冒頭 `role="status"`: 「足りない・確認が要るスキル n 件（どの案にも補完の材料がないもの n 件）」。
- 要約（`PlanSummary`。`:153-207`。`data-testid="plan-summary"`）: 「必須の条件 n 件・参考の条件 n 件」、表「この案にある補完の状態」（種類×状態ごとの件数。同じ補完は `kind:ref` で 1 回だけ数える。`uniqueHere`。`:142-147`）、支援の時間「承諾済み 週 n 時間・承諾待ち 週 n 時間（承諾待ちは確定に数えません）」（`data-testid="plan-support-hours"`）。**割合・進捗率は出さない**。
- 不足ごとのカード（`Gap`。`:88-139`。`data-testid="plan-gap"`）: `{roleTitle} ／ {skillId} {SKILL_STATUS}`、「必要な水準 L?（必須/参考）・確認済みの最高水準 L?」、h5「この案にある補完」（無ければ「この案には、補完の材料がありません。」）、h5「ほかの案にある補完」（`・{目的}の案`。案が見つからなければ「別の案」。注記「使うには、その案を選ぶか、条件を変えて再計画します。この案の判定は変わりません。」。無ければ「ほかの案にも、補完の材料がありません。」）。
- 補完の種類（`KIND_LABEL`。`:31-36`）: ◇ 支援／◈ 資産の再利用／○ 副担当／▷ レビューの追加。状態は `stateOf`（`:50-70`）。副担当はいつも「本人の合意は未取得（確定扱いにしない）」、想定外の状態は「状態を確認してください」。
- 不足が 0 件なら「この案には、足りない・確認が要るスキルはありません。」で要約は出さない。

**案どうしの能力の違い**（`CompareDiffSection`。`capability-diff-panel.tsx:237-258`）

- フラグが有効で、比較中の案が 2 つ以上のときだけ。1 つ目の案を基準に、2 つ目以降と突き合わせる（`title`: `{目的1} → {目的2}`）。
- 「能力の違いを表示／閉じる」で開いてから `fetchTsteCapabilityDiff` を呼ぶ（`DiffBody`。`:161-197`）。
- 要約: 実行可否 `前 → 後`、スキルの状態ごとの件数 `前 → 後`、承諾待ちの支援・見直しの件数、「変わらない Role n 件」。Role ごとの変化: 担当・判定・スキル（確認済みの最高水準の変化を括弧で）・支援（追加／変更／外れた）・資産・副担当（案）。違いが無ければ「能力・担当・支援に違いはありません。」。注記「…どちらが良いかは判断しません。」

**UI-27 送信済みの支援依頼**（`SentRequestsPanel`。`sent-requests-panel.tsx:101-167`）

- 0 件なら何も出さない。見出し「送信済みの支援依頼」。
- 各行（`data-testid="tste-sent-request"`）: `{expertPseudonym} → {roleTitle}`、`週{h}時間・{formatDateTime(createdAt)}・{目的: …・YYYY-MM-DD までに}`、状態タグ。状態は `withdrawnAt` があれば「取り消し済み」、なければ `STATUS[acceptanceStatus]`（承諾済み／辞退／返事待ち）。タグの色は ok か pending の 2 つだけ。
- `requestDetail`（`:22-31`）: 目的・必要な日を「・」で結ぶ。どちらも無ければ空文字（何も言わない）。
- 注記「承諾されたら「再計算」を押すと、確定した支援工数として反映されます。取り消した依頼は、記録として残りますが、工数には数えません。取り消しは、送った人だけができます。」

**UI-27 依頼に添えること**（`SupportRequestFields`。`sent-requests-panel.tsx:42-98`）

- `details` でたたむ。何か選んでいれば開いた状態で、summary に「依頼に目的と日付を添える（任意）: 目的: …・… までに」。
- 目的 `select aria-label="依頼の目的"`: 「指定しない」＋`SUPPORT_PURPOSE_LABEL`（レビュー／設計の相談／立ち上げの支援／知識の引き継ぎ。`labels.ts:79-84`）。
- 必要な日 `input type="date" aria-label="必要な日" min={minDate}`。`minDate` は `summary.asOf ?? metadata.asOf`（`scenario-studio.tsx:509`）。
- 注記「自由に書く欄はありません。相談の中身は、承諾のあとに本人どうしで決めてください。」

**ガードレール**（`GuardrailStrip`。`scenario-status-strip.tsx:70-92`）: 見出し「守っていること」。配置や人事を自動で決めない／最終の判断は、権限を持つ人が行う／承認されていない外部の仕組みとはつながない／つながりのグラフ（関係の強さ・交流）は、チーム設計の計算に使わない／合成データで確かめる（実配置への書き込みなし）。

#### 3.1.4 操作

| 操作 | 部品・ハンドラ | API | キャッシュ | 画面の結果 |
|---|---|---|---|---|
| データセットを変える | `selectDataset`（`:207-213`） | （新しいキーで）`runTsteScenarios` | `["tste-run", datasetId, seed, nonce]` が新規 | 再計算結果・`?run=`・案の選択・比較を捨てる |
| 案のタブを選ぶ | `setActiveChoice`（`:380`） | なし | — | 中央・左右のパネルとフッターの依頼対象が変わる。手動編集・根拠ネットワーク・補完の計画は `key` で作り直し |
| この案を比較／比較から外す | `toggleCompare`（`:198-205`） | なし（比較の差分は開いたとき） | — | 最大 `MAX_COMPARE=3`。4 つ目は無視（通知なし） |
| seed を入れて「再計算」 | `applySeed`（`:188-196`） | `runTsteScenarios(datasetId, seed)`（POST） | `nonce+1` で新しいキー | 0 以上の整数でなければ 0 に直す。再計算結果と `?run=` を捨てる |
| 条件変更（開閉） | `setShowConditions`（`:539-546`、`aria-pressed`） | なし | — | `ConditionPanel` を出す |
| この条件で再計算 | `ConditionPanel.apply`（`condition-panel.tsx:54-68`）→ `recompute.mutate(settings)` | `recomputeTste(今の runId, {exclusions, keepTeamFixed, pins, policy})` | 結果は**ローカル状態** `recomputed` に置く（キャッシュに入れない） | 案の選択と比較をリセット、`DiffPanel` を出す |
| 標準に戻す | `reset`（`:70-75`） | なし | — | パネルの入力だけを `DEFAULT_POLICY`・固定なし・除外なし・現行固定なしに戻す（送らない） |
| 手動編集（開閉） | `setShowEdit`（`:547-554`） | — | — | `EditPanel` |
| 担当・Stretch を変える | `EditPanel.change`（`edit-panel.tsx:64-73`） | `evaluateTsteTeam(runId, assignments)` | `["tste-edit", runId, JSON(assignments)]`、`staleTime: Infinity` | 判定を `aria-live="polite"` で出す。**何も保存しない** |
| この案の構成に戻す | `edit-panel.tsx:139-147` | なし | — | 下書きを案の構成に戻し、判定を隠す |
| 保留 | Link `decisionHref(runId, scenarioId, "hold")`（`:557-562`） | — | — | `/tste/decisions?run=…&scenario=…&kind=hold` |
| Decision Log へ | Link（`:563-568`） | — | — | `/tste/decisions?run=…&scenario=…` |
| 稼働の見通し | Link `capacityHref`（`:569-574`） | — | — | `/tste/capacity?run=…&scenario=…` |
| 支援を依頼（n件） | `requestSupport.mutate()`（`:167-186`） | 下書きごとに**順番に** `sendSupportRequest(runId, {hoursPerWeek, neededBy\|null, offerId, purpose\|null, roleId})` | `onSettled` で `["tste-run-requests", runId]` を無効化 | 成功「n件の支援依頼を送りました。承諾されたら「再計算」で確定した工数に反映されます。」、失敗は `tsteErrorText(…, "支援依頼を送れませんでした。")` |
| 取り消す | `SentRequestsPanel.withdraw.mutate(requestId)`（`sent-requests-panel.tsx:109-116`） | `withdrawSupportRequest(runId, requestId)` | `onSettled` で `["tste-run-requests", runId]` を無効化 | 一覧が「取り消し済み」になり、同じ Offer×Role の下書きがまた送れる |
| 根拠ネットワーク／補完の計画／能力の違いの表示 | 各セクションのボタン | §3.1.3 | `["tste-capability-graph", runId, scenarioId]`・`["tste-capability-plan", …]`・`["tste-capability-diff", from, to]`（いずれも `staleTime: 0`） | 開くたびに古ければ取り直す |
| 種類の絞り込み | `KindFilter` | なし | — | 表示だけ |

**依頼の下書きの決め方**（`:152-166`）: 今の案の `supportPlan` のうち、`requestId` が `draft-` で始まり、`acceptanceStatus === "pending"` で、まだ送っていないもの。「送った」とは、送信済み一覧に同じ `offerId` と `roleId` の依頼があり、それが辞退でも取り消し済みでもないこと（取り消した依頼は新しい依頼を妨げない。D39）。

#### 3.1.5 状態管理

| 種類 | 名前 | 中身 |
|---|---|---|
| Query | `["tste-datasets"]` | データセット一覧。**ロールに関係なく取りに行く**（`enabled` 無し。`:101-104`） |
| Query | `["tste-run-by-id", openedRunId]` | `?run=` で開いた実行。`enabled: allowed && openedRunId !== null`、`staleTime: Infinity`（`:105-110`） |
| Query | `["tste-run", datasetId, seed, nonce]` | 新しい実行（POST）。`enabled: allowed && datasetId && openedRunId === null`、`staleTime/gcTime: Infinity`（`:118-124`）。同じキーの間はセッション中に再生成しない |
| Query | `["tste-run-requests", runId, role]` | 送信済みの依頼。`enabled: stored && role ∈ {pl, staffing}`（`:146-151`） |
| Query | `["tste-features"]` | 機能フラグ。`staleTime: Infinity` |
| Query | `["tste-edit", …]`・`["tste-capability-graph", …]`・`["tste-capability-plan", …]`・`["tste-capability-diff", …]` | 上表 |
| Mutation | `recompute`, `requestSupport`, `withdraw` | 上表 |
| ローカル | `datasetChoice`, `seedInput`, `seed`, `nonce`, `activeChoice`, `compareIds`, `recomputed`, `showConditions`, `showEdit`, `paramDismissed`, `details`（`:77-90`） | `paramDismissed` が真になると `?run=` を無視して新規生成に戻る |
| URL | `?run=` | 保存済みの実行を開く |
| storage | `tste-role` / `tste-actor` | 読むだけ |

表示に使う実行は `recomputed?.after ?? (openedRunId ? openedRun.data : runQuery.data)`（`:126-127`）。条件変更の再計算は、さらにその実行を基にする（`:138`）。

#### 3.1.6 状態ごとの表示

| 状態 | 表示 |
|---|---|
| 読み込み中 | `role="status"`「シナリオを探索しています…」（データセット・実行・`?run=` の実行・再計算のどれかが進行中。`:300-307`） |
| エラー | `role="alert"`。`tsteErrorText(最初のエラー, "読み込みに失敗しました。時間をおいて再度お試しください。")`（`:286-299`）。送信済み一覧の取得エラーは出さない |
| 案が 0 件 | 帯・失敗パネル・比較の説明は出る。タブとグリッドは出ない（`scenarios.length > 0 && active`） |
| 401 | `ロールが指定されていません。`（`TSTE_AUTH_NOT_CONFIGURED` なら本人確認の文言） |
| 403 | 「このロールには、この操作は許可されていません。」 |
| ロールが使えない（member・tno_hr・admin） | `TsteNav` の注記とリンク。実行は作らない（`allowed=false`）。ただしデータセット一覧は取りに行く |
| フラグ無効 | UI-14・UI-15・能力の違い・要求能力マップが出ない。ほかは同じ |
| 暫定案 | 「暫定案: …最適性は保証されません。」 |
| 生成失敗 | `FailurePanel` |

#### 3.1.7 検証とガード

- 「この案を比較」: 案が無ければ無効（`:516`）。「再計算」: データセットが無ければ無効（`:533`）。「条件変更」: 実行が無ければ無効。「手動編集」: 案が無ければ無効。
- 「支援を依頼」: 実行が無い・下書きが 0・送信中・ロールが pl/staffing 以外のとき無効（`:577-583`）。title「必要な支援を、登録済みの Expert へ依頼します。承諾されるまで確定した工数には数えません。」
- 「取り消す」: `runId` があり、取り消し済みでも辞退でもない依頼だけに出す（承諾済みも取り消せる。`sent-requests-panel.tsx:133-136`）。送信中は無効。送った人かどうかは画面では見ず、サーバーが本人以外に 404 を返す。
- 条件変更: 重みは range（0〜3、0.5 刻み）、ピーク稼働率の上限は select（上限なし／70〜100%）、固定は Role ごとの select、除外はチェックボックス。注記「重みは探索の優先度です。必須基準・固定・除外は「必ず守る条件」で、他の指標で埋め合わせません。」（HC-T4）。実行中は両ボタン無効。
- 手動編集: 担当が未配置なら Stretch のチェックは無効（`edit-panel.tsx:123`）。担当を変えると Stretch は外れる。判定が `canMarkExecutable` でなければ「この編集は実行可能な案として保存できません。理由は次のとおりです。」。
- **「確定」と呼ばない**: 実行可能の文言は `feasible` のときだけ。配置を確定する操作はどこにも無い。フッターの注記「この画面は案を比較するための材料です。配置の確定は行わず、判断は PL / Staffing など権限を持つ人が行います。」（`:605-609`）。

#### 3.1.8 アクセシビリティ

- タブは `role="tablist" aria-label="シナリオの切り替え"`、各 `button role="tab" aria-selected aria-controls="tste-scenario-panel" id="tste-tab-{id}"`、パネルは `role="tabpanel" aria-labelledby`。**矢印キーでの移動は実装していない**（Tab キーで各ボタンへ移る）。
- 各セクションは `aria-labelledby` で見出しに結ぶ（「案件の条件」は `aria-label`）。表は `sr-only` の caption、`th scope`。
- 状態は記号＋言葉（`StatusBadge`）。横棒・支援の線は `aria-hidden`。比較表の違いは色に加えて `sr-only`「（案により異なる）」。
- 開閉ボタンは `aria-expanded`、トグルは `aria-pressed`。結果は `role="status"`／`role="alert"`、手動編集の判定は `aria-live="polite"`。

#### 3.1.9 禁止事項の実装

- **HC-T1**: 総合スコア・順位・推奨は無い。指標は案ごと・目的別のまま並べる（TradeoffPanel の注記）。S1〜S6 の帯は固定の順で同じ見た目。試験 `tests/tste-scenario-studio.test.tsx:157-166` が `★|☆|ランキング|順位|(?<!最)適性|成功確率` と「確定する|配置確定|配置を確定」のボタンが無いことを確かめる。
- **HC-T2**: 支援は本人が申告した Offer だけ（SupportPanel の注記）。ガードレールに「つながりのグラフ…は使わない」。
- **HC-T4**: 未確認は「未確認」「確認が必要」と書き、能力不足と言わない。承諾待ちの工数を確定に数えない。
- **HC-T5**: 案は「材料」で、決めるのは人。Decision Log への導線だけ。依頼の送信は TSTE の中の記録だけ。
- **HC-T6**: Stretch は「公開された希望」の件数だけ。依頼は承諾されるまで確定しない。
- **UI-27 の自由記述なし**: 目的は選択式、日付だけ。

---

### 3.2 S-02 `/tste/replanning` 再計画（What-if）

#### 3.2.1 画面 ID・URL・目的

- v7 の独立 ID は無い（UI-06 の「現行の中身」に含まれる）。URL `/tste/replanning`（クエリなし）。
- 目的: 起きたこと（イベント）を 1 つ入れて再計算し、現行チームへの影響・案の変化・代替の支援を見る。注記「この画面は変更の影響を示すだけで、配置の変更や確定は行いません。判断は PL / Staffing など権限を持つ人が行います。」（`features/tste/replanning-studio.tsx:549-552`）。
- 使えるロール: `pl`, `staffing`（`useCanUse("replanning")`。`:93`）。

#### 3.2.2 構成部品

```
ReplanningStudio (replanning-studio.tsx:69)
├─ AppRail / header（h1「再計画（What-if）」、TsteNav current="replanning"、Shadow Mode・架空データ タグ（固定））(:209-221)
├─ section「変更イベント」(:223-489)
│  ├─ データセット select / 起きたこと select
│  ├─ イベント別の入力欄（下表）
│  ├─ 「この変更で再計算」「変更を取り消して最初から」
│  └─ 適用済みの変更 ol（describe で文にする）
├─ エラー / 計算中
├─ (result があるとき)
│  ├─ ImpactPanel {impact, lookup} (impact-panel.tsx:38)
│  ├─ DiffPanel heading="シナリオの変化（変更前 → 変更後）"
│  ├─ ReplanDiffSection {after, baseRunId} (capability-diff-panel.tsx:265)
│  ├─ FailurePanel
│  └─ section「変更後に作成できる案」＋「この結果をシナリオ比較画面で開く」リンク
└─ 注記
```

#### 3.2.3 イベントと入力欄

`EVENT_TYPES`（`:28-39`。10 種、表示名は `EVENT_LABEL`。`labels.ts:159-170`）。送るイベントは `event`（`:139-198`）で組み立て、条件を満たさなければ `null`（ボタン無効）。

| eventType | 表示名 | 入力欄 | 送る値（満たす条件） |
|---|---|---|---|
| `member_unavailable` | メンバーが不在になった | 対象のメンバー | `{eventType, personId}`（人を選ぶ） |
| `demand_surge` | 顧客の要求が増えた（Role の条件が増える） | 対象の Role／追加の稼働（h/週）／追加で必要なスキル（任意）／必要な水準（スキルを選んだときだけ有効。L1〜L5、既定 L2）／追加のレビュー接点（回/週） | `{eventType, roleId, extraHoursPerWeek, extraReviewTouchpoints, extraSkillId?, extraSkillMinLevel?}`（Role があり、稼働>0・スキル・レビュー>0 のどれか） |
| `location_change` | 勤務地が変わった | 対象のメンバー／新しい勤務地（`datalist` は案件の `workLocations`） | `{eventType, personId, newLocation(trim)}` |
| `stretch_wish` | 本人が Stretch 希望を公開した | 対象のメンバー／スキルのチェック（注記「本人が公開した希望のみを反映します。未公開の希望は使いません。」） | `{eventType, personId, skillIds}`（1 つ以上） |
| `coordination_issue` | 拠点間で認識相違が起きている（人は変えない） | なし | `{eventType}` |
| `reviewer_unavailable` | レビュー担当がレビューできなくなった | 対象のメンバー | `{eventType, personId}` |
| `synchronous_window` | 同期できる時間帯が変わった | 対象のメンバー（空欄は全員）／開始（時、既定 10）／終了（時、既定 17） | `{eventType, coreHoursStart, coreHoursEnd, personId?}`（整数、0≤開始、終了≤24、終了>開始） |
| `skill_evidence_stale` | スキルの根拠が期限切れになった（再確認が必要） | 対象のメンバー／スキルのチェック（注記「期限切れは「未確認」として扱います。能力が足りないという意味ではありません。」） | `{eventType, personId, skillIds}` |
| `mentor_pending` | 支援者の承諾が保留に戻った | 承諾が保留に戻る支援（`current.offers`、`{Expert 仮名}・{スキル}`） | `{eventType, offerId}` |
| `asset_reuse_permission_missing` | 資産の再利用許可が確認できなくなった | 許可が確認できなくなった資産（`current.assets` の名前） | `{eventType, assetId}` |

- スキルの候補は `fetchTsteOverview` の Role の必要スキルの和集合（`:113-122`）。人・Role・Offer・資産の候補は今の実行（`current`）から。

#### 3.2.4 表示項目（結果）

**ImpactPanel**（`impact-panel.tsx:38-185`）

| セクション（見出し） | フィールド | 表示 |
|---|---|---|
| 何が変わったか | `impact.reasons[]` | 箇条書き |
| 現行チームへの影響（`teamBefore` と `teamAfter` が両方あるとき） | `teamBefore/After.evaluation.feasibility` | 変更前・変更後を `FEASIBILITY_LABEL` で |
| 〃 | `affectedRoleIds` | 「影響を受ける Role: …」、無ければ「なし」 |
| 〃 | `constraintChanges[]` | 表（Role／変更前／変更後／内容）。前後の状態は `StatusBadge`、無ければ `—`。0 件なら「必須条件の判定に変化はありません。」 |
| 〃 指標の変化（現行チーム） | `SHOWN_METRICS`（`:13-19`）: 検証済みスキル充足率・確認待ち・承認待ち・ピーク稼働率・拠点数・拠点をまたぐ依存 | `formatMetricValue(前) → (後)` |
| 代替の支援と追加で必要なこと | `expertOptions[]` | `{Role}: {skillId の支援 \| 最終レビュー} — {Expert 仮名}（種類）` ＋「承諾が必要」タグ。0 件は「現在利用できる代替 Expert の候補はありません。」 |
| 〃 | `uncoveredNeeds[]` | `role="status"` の警告「カバーできていない点」 |
| 〃 | `additionalReviewRequirements[]` | h4「追加のレビュー要件」 |
| 運営改善 | `operatingImprovement` | `OperatingPanel` |

**変更後に作成できる案**（`:520-545`）: 各案 `purposesLabel`・ID・`FEASIBILITY_LABEL`。リンク `/tste/scenarios?run={runId}`。

**ReplanDiffSection**（フラグ有効時。`capability-diff-panel.tsx:265-358`）: 「変更前後の能力の違い」。開いたら変更前の実行（`fetchTsteRun(baseRunId)`。キー `["tste-replan-diff-base", baseRunId]`、`staleTime: Infinity`）を取り、目的の組（ソートして `+` で結合）が同じ案どうしを突き合わせる。突き合わせられない案は「変更前だけにある案／変更後だけにある案」として名前を出す。共通が無ければ「変更の前後で共通する目的の案がないため、突き合わせられません。」。

#### 3.2.5 操作

| 操作 | ハンドラ | API | キャッシュ | 結果 |
|---|---|---|---|---|
| データセットを変える | `:227-230` | 概要と基準の実行を新しいキーで | — | 結果を捨てる（入力欄の値は残る） |
| この変更で再計算 | `recompute.mutate(event)`（`:125-129`） | `recomputeTste(current.runId, {events: [event]})` | ローカル状態 `result` | 影響・差分・後の案を出す。`current` が結果の後の実行になるので、続けて押すと**直前の結果を基に**再計算する |
| 変更を取り消して最初から | `reset`（`:200-203`） | `nonce+1` で基準の実行を作り直す（POST） | `["tste-replan-base", datasetId, nonce]` | 結果を捨てる |
| シナリオ比較で開く | Link | — | — | S-01 が `?run=` で開く |

#### 3.2.6 状態管理

| 種類 | キー・名前 | 中身 |
|---|---|---|
| Query | `["tste-datasets"]` | ロールに関係なく取る |
| Query | `["tste-overview", datasetId]` | `enabled: allowed && datasetId` |
| Query | `["tste-replan-base", datasetId, nonce]` | `runTsteScenarios(datasetId, 0)`（seed は常に 0）。`staleTime/gcTime: Infinity`。**S-01 とは別のキーなので、別の実行がもう 1 つ作られる** |
| Query | `["tste-replan-diff-base", baseRunId]` | 差分セクション用 |
| Mutation | `recompute` | — |
| ローカル | `datasetChoice`, `nonce`, `result`, `eventType`, `personId`, `roleId`, `extraHours("0")`, `extraSkill`, `extraLevel("L2")`, `extraReview("0")`, `newLocation`, `wishSkills`, `offerId`, `assetId`, `coreStart("10")`, `coreEnd("17")`（`:70-87`） | — |

#### 3.2.7 状態ごとの表示・ガード・アクセシビリティ

- 計算中: 「計算しています…」（`role="status"`）。エラー: `tsteErrorText(…, "読み込みまたは再計算に失敗しました。入力内容を確認してください。")`（`role="alert"`）。
- ロールが使えない: `TsteNav` の注記。概要・基準の実行は取らない（データセット一覧は取る）。
- 「この変更で再計算」: イベントが未完成・実行中・実行が無いとき無効（`:465`）。「変更を取り消して最初から」: 実行中は無効。
- 人・Role・Offer・資産の欄は `current` があるときだけ出る。どの select・input にも `aria-label` がある。適用済みの変更は `ol`。
- フラグ無効時: `ReplanDiffSection` だけ出ない。

#### 3.2.8 禁止事項の実装

- 結果は「影響」と「案」で、配置の変更・確定の操作は無い（注記）。
- 代替の Expert は「承諾が必要」と必ず付ける。注記「Expert の支援は、本人が支援可能と申告した範囲のみです。承諾を得るまで確定した工数には数えません。」（HC-T2・HC-T6）。
- Stretch は「本人が公開した希望のみ」、期限切れは「能力不足ではない」と書く（HC-T4・HC-T6）。

---

### 3.3 S-03 `/tste/capacity` 稼働の見通し（UI-29）

#### 3.3.1 画面 ID・URL・目的

- **UI-29 Team Capacity Planner**（implemented。D40）。URL `/tste/capacity?run=<runId>&scenario=<scenarioId>`。
- 目的: 1 つの案について、週ごとの需要と業務上許可された時間の合計、役割ごとの時間、ピーク週の調整の候補を読むだけで出す。画面の一文「案ごとに、週の需要と、業務上許可された時間の合計を並べます。人ごとの稼働率・休暇・不在の理由は出しません。」（`features/tste/capacity-view.tsx:215-217`。`data-testid="tste-cap-scope"`）。
- 使えるロール: `pl`, `staffing`（`useCanUse("capacity")`）。

#### 3.3.2 構成部品

```
CapacityView (capacity-view.tsx:170)
├─ AppRail / header（kicker「TEAM DESIGN · CAPACITY」、h1「稼働の見通し」、TsteNav current="capacity"、Shadow Mode・架空データ）
└─ (canUse のとき)
   ├─ 範囲の一文
   ├─ run が無いときの案内（シナリオ比較へのリンク）
   ├─ エラー / 読み込み中
   ├─ 案の select（案が 2 つ以上のとき）
   ├─ 「この結果には案がありません。」
   └─ (plan があるとき) Weeks {plan} / Roles {plan} / Candidates {plan, runId}
```

#### 3.3.3 表示項目

**週ごとの需要と許可された時間**（`Weeks`。`:37-87`）

| 列 | フィールド | 整形 | 空 |
|---|---|---|---|
| 要約 | `peakWeeks`, `unknownWeeks`, `weeks.length` | 「ピークの週 n・判断できない週 n（全 n 週）」（`data-testid="tste-cap-summary"`） | — |
| 週 | `weekStart`, `weekEnd` | `start〜end` | — |
| 需要 | `demandHours` | `hours()`: 整数ならそのまま、そうでなければ小数 1 桁、「 時間」 | — |
| 許可された時間 | `permittedHours` | 同上 | — |
| 未計測の人 | `unmeasuredPeople` | `n 人` | 0 は `—` |
| 担当なしの役割 | `unassignedRoles` | `n` | 0 は `—` |
| 状態 | `state` | `STATE_LABEL`（`:23-27`）: within 範囲内／peak ピーク（需要が許可された時間を超える）／unknown 判断できない（許可された時間が未計測の人がいる） | — |

行に `tste-cap-week--{state}` クラスと `data-testid="tste-cap-week"`。注記「…1 人は、いくつ役割を持っていても 1 回だけ数えます。未計測は 0 でも無制限でもありません。」（HC-T4）。

**役割ごとの時間**（`Roles`。`:89-130`）: 役割／期間／必要な時間（週）／割り当て（週。`null` は「担当なし」）／支援（承諾済み）／支援（承諾待ち）。行に `data-testid="tste-cap-role"`。注記「承諾待ちの支援は、確定した時間には数えません。」

**調整の候補（人が判断します）**（`Candidates`。`:132-168`）: 候補が 0 件なら「ピークの週はありません。」＋判断できない週があれば「判断できない週は、許可された時間を確かめてから見直してください。」。候補は「{weekStart} の週: {役割名を・で連結}」の下に `CANDIDATE_LABEL`（`:29-33`）: 作業の時期をずらす案／レビューの枠を分ける案／承諾済みの支援で補う案（承諾待ちは数えません）。注記「候補は決まった型で、効果の数字はありません。配置は変わりません。どうするかは人が決め、Decision Log に記録します。」（リンク `/tste/decisions?run=…&scenario=…`）。

#### 3.3.4 操作・状態管理

| 操作 | ハンドラ | API | キャッシュ |
|---|---|---|---|
| 開く | — | `fetchTsteRun(runId)` → `fetchCapacityPlan(runId, scenarioId)` | `["tste-run-by-id", runId]`（`staleTime: Infinity`。S-01・S-04 と共有）、`["tste-capacity", runId, scenarioId]` |
| 案を変える | `setChoice`（`:245`） | 新しいキーで `fetchCapacityPlan` | 同上 |
| Decision Log へ | Link | — | — |

- 案の決め方（`:184-186`）: ローカルの選択 → URL の `scenario` → 最初の案。
- 状態: `run` が無い→案内だけで API を呼ばない。エラー→`tsteErrorText(…, "稼働の見通しを読み込めませんでした。")`。読み込み中→「読み込み中…」。ロールが使えない→本文を出さず、API も呼ばない。

#### 3.3.5 ガード・アクセシビリティ・禁止事項

- 書き込みは無い。表は `caption`（週の表は `sr-only`）、`th scope`。案の select は `aria-label="案"`。
- 人の名前・人ごとの割合・「高負荷」・休暇は出さない。試験 `tests/tste-capacity.test.tsx:221-240` が `%`・`稼働率（`・`高負荷`・`休暇予定`・`最適`・`推奨`・`AI アサイン` と全員の仮名が無いことを確かめる。E2E `tests/e2e/v7-flagged.spec.ts:126-151` も `%|％|高負荷|最適` が無いことと 390px で横にはみ出さないことを確かめる。

---

### 3.4 S-04 `/tste/decisions` 決裁（Decision Log）

#### 3.4.1 画面 ID・URL・目的

- v7 の独立 ID は無い（UI-06 の一部）。URL `/tste/decisions?run=<runId>&scenario=<scenarioId>&kind=<hold|recommend|reject|request_change>`。
- 目的: 案に対する人の判断（推薦・保留・却下・条件変更の依頼）を、理由とともに記録し、必要な確認（PL・Staffing・本人）を集める。画面の注記「ここで記録するのは「誰が・いつ・何を・なぜ判断したか」です。人事・Staffing システムには何も書き込まず、配置の確定もしません。」（`features/tste/decision-workspace.tsx:353-356`）。
- ナビ上は `pl`, `staffing` だけが使える画面だが、**この画面は `useCanUse` を使っていない**。他ロールでも API を呼び、403 なら文言を出す（試験 `tests/tste-decisions.test.tsx:272-290`）。記録フォームは `canDecide`（`DECIDERS = ["pl", "staffing"]`。`:29`, `:85`）で出し分ける。

#### 3.4.2 構成部品

```
DecisionWorkspace (decision-workspace.tsx:31)
├─ AppRail / header（h1「決裁（Decision Log）」、TsteNav current="decisions"、Shadow Mode・架空データ）
├─ run が無いときの案内（シナリオ比較へのリンク）(:155-164)
├─ エラー / 読み込み中
└─ (stored && lookup)
   ├─ section「対象の案」(:182-226): radiogroup + TeamTable + ConstraintPanel
   ├─ section「判断を記録する」(:228-332): 判断の種類 radio / 推薦するチーム select 群 / 判断の理由 textarea / 記録ボタン
   └─ section「判断の履歴」(:334-349): DecisionLog {busy, decisions, lookup, onAnswer} (decision-log.tsx:38)
```

#### 3.4.3 表示項目

**対象の案**: 案が 0 件なら「この結果には案がありません。保留・却下・条件変更の依頼だけ記録できます。」。あれば radio（`purposesLabel` と ID）、その案の `TeamTable` と `ConstraintPanel`（§3.1.3 と同じ）。

**判断の履歴**（`DecisionLog`。`decision-log.tsx:64-169`）: 0 件は「まだ判断は記録されていません。」。各判断（`ol` の `li`）:

| 表示 | フィールド | 整形 |
|---|---|---|
| 種類 | `decision.kind` | `DECISION_KIND_LABEL`: 推薦／保留／却下／条件変更の依頼 |
| 状態タグ | `view.status` | `DECISION_STATUS_LABEL`: 記録済み／確認待ち／**記録上の合意（配置の確定ではありません）**／差し戻し（辞退あり） |
| 日時・誰 | `createdAt`, `decidedByRole`, `decidedById` | `formatDateTime`・`ROLE_NAME`（`:23-29`）・`（ID）` |
| 対象の案 | `scenarioId` | 無ければ「全体」 |
| 理由 | `rationale` | あれば段落 |
| Override | `override.changes[]`, `override.feasibility` | 「AI の案からの変更（Override）」、`{Role}: {前} → {後}`、「変更後の判定: …」 |
| 未解決の条件 | `hasOpenConditions`, `openConditions[]` | `details`「判断時点で未解決だった条件（n件）」＋「合意が揃っても、これらの確認・承認は既存の Staffing プロセスで必要です。」 |
| 必要な確認 | `slots[]` | `ul aria-label="必要な確認"`。`slotLabel` と `StatusBadge(SLOT_STATE)`（✓ 確認済み／✕ 辞退／◌ 確認待ち） |
| 注記 | — | 「この記録は人事・Staffing システムへ反映されません。実際の配置は既存の正式なプロセスで行います。」 |

#### 3.4.4 操作

| 操作 | ハンドラ | API | キャッシュ | 結果 |
|---|---|---|---|---|
| 案を選ぶ | radio `onChange`（`:203-206`） | なし | — | 編集中のチームを捨てる |
| 判断の種類 | radio（`:240-250`） | なし | — | 初期値は URL の `kind`（4 種のどれかなら）、無ければ `recommend`（`:44-48`） |
| 推薦するチームを変える | select（`:265-270`） | なし | — | 案の構成と違う Role があると Override。「AI の案から n 件変更しています。理由の入力が必要です。必須条件を満たさない構成は記録できません。」（`role="status"`） |
| 記録 | `record.mutate()`（`:92-121`） | `recordTsteDecision(runId, {kind, scenarioId, rationale(trim \| null), assignments})` | 成功で `["tste-decisions", runId]` を無効化、理由と編集を空にする | 履歴に追加。失敗は `tsteErrorText(…, "記録に失敗しました。")`。`TSTE_DECISION_BLOCKED` は「必須条件を満たさない構成のため、推薦として記録できません。」 |
| 確認する／辞退する | `onAnswer` → `answer.mutate`（`:123-133`） | `confirmTsteDecision(decisionId, slot, response)` | 成功で `["tste-decisions", runId]` を無効化 | 失敗は `tsteErrorText(…, "確認の記録に失敗しました。")` |

- `assignments` は Override のときだけ送る（`:95-109`）。未配置（空）の Role は除く。`isStretch` は「同じ Role に同じ人が提案されていて、その提案が Stretch だった」ときだけ真。Override でなければ `null`。
- `scenarioId` は推薦以外でも、選んでいる案（既定は先頭）を送る。

#### 3.4.5 状態管理

| 種類 | キー・名前 |
|---|---|
| Query | `["tste-run-by-id", runId]`（`enabled: runId !== null`、`staleTime: Infinity`） |
| Query | `["tste-decisions", runId]`（`enabled: runId !== null`） |
| Mutation | `record`, `answer` |
| ローカル | `scenarioChoice`, `kind`, `rationale`, `edited`（`:43-50`） |
| URL | `run`, `scenario`, `kind` |
| storage | ロール（フォームの出し分け）、ロールと操作者（`DecisionLog` の `canAnswer`） |

#### 3.4.6 状態ごとの表示

- `run` が無い: 案内「判断を記録する案を選んでください。シナリオ比較で案を開き、「Decision Log へ」から来ると、その案の判断を記録できます。」。API は呼ばない。
- 読み込み中: 実行の読み込みだけ「読み込み中…」。
- エラー: 実行か判断一覧のエラーを `tsteErrorText(…, "読み込みに失敗しました。時間をおいて再度お試しください。")`。
- 記録できないロール: `role="status"`「このロールは判断を記録できません。判断できるのは PL と Staffing です。」。記録ボタンは出ない。

#### 3.4.7 検証とガード

- 記録ボタンの無効条件（`:314-316`）: 送信中、**理由が要るのに空**（推薦以外、または Override。`:87-88`）、推薦なのに案が無い（`:89`）。理由が空のときは「理由を入力すると記録できます。」を出す。
- ボタン名: Override なら「Override として記録」、それ以外は「{種類}を記録」。
- 理由の欄: `maxLength=1000`。注記「健康・家庭の事情、面談や相談の内容、性格や感情についての推測は書かないでください。この欄は判断者の理由として記録され、監査ログには保存されません。」（HC-T3）。
- 確認ボタン（`canAnswer`。`decision-log.tsx:32-36`）: スロット `pl` は PL だけ、`staffing` は Staffing だけ、`member:<id>` はメンバー本人で操作者 ID が一致するときだけ。コメントのとおり、本当の強制はサーバー。**スロットの状態（確認済み・辞退）は見ていない**ので、回答済みでもボタンは出る。送信中は無効。
- 必須条件に違反する構成は、サーバーが 422 `TSTE_DECISION_BLOCKED` で拒む（画面は事前に止めない。編集の事前判定はこの画面には無い）。
- **配置の確定は無い**: 合意が揃った状態でも「記録上の合意（配置の確定ではありません）」。試験 `tests/tste-decisions.test.tsx:292-299` が「配置を確定|配置確定|アサイン|反映する」のボタンが無いことを確かめる。

#### 3.4.8 アクセシビリティ

- 案の選択は `role="radiogroup" aria-label="対象の案"` の中のネイティブ radio。判断の種類は `fieldset`/`legend`。推薦の select は `aria-label="{Role}の担当（推薦）"`、理由は `aria-label="判断の理由"`。
- 確認の状態は記号＋言葉。エラーは `role="alert"`。

#### 3.4.9 禁止事項の実装

- HC-T5: 記録は人の判断、Override の理由を必須にして保存する。外部（人事・Staffing）への書き込みも確定操作も無い。
- HC-T3: 理由の欄に書いてはいけないことを示す（内容の検査はしない）。
- HC-T1: 判断の一覧に点数・順位は無い。

---

### 3.5 S-05 `/tste/projects` 案件と Role の条件（Role Card）

#### 3.5.1 画面 ID・URL・目的

- v7 の独立 ID は無い（UI-06 の一部）。URL `/tste/projects`。
- 目的: 案件と Role の条件（期間・稼働・必要スキルと確認水準・絶対条件・区分）を見る。PL / Staffing は Role Card を編集できる。データの書き出し。要求能力マップ（フラグ配下）。
- 使えるロール: `pl`, `staffing`, `tno_hr`（`useCanUse("projects")`）。編集は `pl`, `staffing` だけ（`canEdit`。`features/tste/project-studio.tsx:116`）。

#### 3.5.2 構成部品

```
ProjectStudio (project-studio.tsx:106)
├─ AppRail / header（kicker「TEAM DESIGN · 02 PROJECT & ROLE STUDIO」、h1「案件と Role の条件」、Shadow Mode・架空データ）
├─ section「データセット」: select / 書き出しボタン 3 つ（role=group aria-label="書き出し"）/ 注記
├─ エラー / 読み込み中
├─ 案件ごとの section: 名前・期間・拠点・成果 / Role の表（RoleRow × n）/ RoleEditor（編集中の 1 件）
├─ RequirementMapSection {overview} (requirement-map-panel.tsx:113)
├─ section「タスクの依存関係」
└─ 「チーム設計シナリオへ」リンク
```

#### 3.5.3 表示項目

**Role の表**（`RoleRow`。`:31-104`）

| 列 | フィールド | 整形 |
|---|---|---|
| Role | `title`, `objective` | 編集できるロールには「編集」ボタン（`aria-label="{title} を編集"`） |
| 期間 | `period` | `start 〜 end` |
| 稼働 | `capacityHoursPerWeek`, `requiredReviewTouchpointsPerWeek` | `{h}h/週`、接点>0 なら `・レビュー接点 週n回` |
| 必要スキルと確認水準 | `requiredSkills[]` | `skillId`、`L? 以上`、`・検証必須`、`・参考`／`・必須条件` |
| 絶対条件 | `hardRules[]` | 説明、`requiresApproval` なら「承認が必要」タグ。無ければ `—` |
| 区分 | `isCritical`, `allowsStretch` | 「必須 Role」／「任意 Role」、「Stretch 可」 |

**タスクの依存関係**（`:302-330`）: タスクがあるとき。`{title}（{Role 名}・先行: …・レビュー: {Role 名}）`。

**要求能力マップ**（フラグ配下。`requirement-map-panel.tsx:113-143`、組み立ては `requirement-map.ts:59-114`）: 見出し「要求能力マップ（読み取り専用）」、注記「…人は含まれません。誰が満たせるかは、案ごとの「根拠ネットワーク」で確認します。点数や順位は扱いません。」。開くとプロジェクト → Role（必須/任意・Stretch 可・レビュー接点）→ スキル・絶対条件（⚑）・作業（先行・レビュー）の階層と、「複数の Role が必要とするスキル」（2 つ以上の Role が必要とするスキルを `skillId` 順で）。**追加の API 呼び出しは無い**（同じ概要から作る）。

#### 3.5.4 操作

| 操作 | ハンドラ | API | キャッシュ | 結果 |
|---|---|---|---|---|
| データセットを変える | `setDatasetChoice` | `fetchTsteOverview` | `["tste-overview", datasetId]` | — |
| 書き出し（JSON／Role 条件 CSV／Evidence CSV） | `:185-190` | `downloadTsteExport(datasetId, format)` | なし | ファイルを保存。失敗はローカル状態 `downloadError` → 共通のエラー表示 |
| 編集 | `save.reset(); setEditing(roleId)` | なし | — | その案件の表の下に `RoleEditor`。同時に 1 件だけ |
| 保存する | `RoleEditor.onSubmit` → `save.mutate({form, roleId})` | `saveRoleCard(datasetId, roleId, form)`（PUT） | 成功で `setQueryData(["tste-overview", datasetId], next)` | 編集を閉じ、新しい条件で表を出す |
| キャンセル | `onCancel` | なし | — | 何も送らずに閉じる |

**RoleEditor**（`role-editor.tsx:16-263`）: 編集できるのは Role 名（`maxLength=500`）・稼働・レビュー接点・目的（`maxLength=500`）・必須 Role・Stretch 許可・必要スキル（スキル・確認水準 L1〜L5・扱い 必須条件/参考・検証必須・外す・追加）。**期間と絶対条件は編集しない**（注記「期間と絶対条件（承認・契約など）はここでは変更しません。保存した内容は次回の計算から反映され、これまでの実行結果は保存時の条件のまま残ります。」）。スキルの選択肢は、今の行のスキル＋まだ使っていないスキル（データセット内の全 Role の必要スキルの和集合。`project-studio.tsx:139-145`）。追加の既定は `L2`・検証必須・必須条件・未使用の先頭。

検証（`role-editor.tsx:48-64`。満たさないと保存ボタン無効、`role="alert"` の一覧で出す）:

| 条件 | 文言 |
|---|---|
| Role 名が空 | Role 名を入力してください |
| 目的が空 | 目的を入力してください |
| 稼働が 0 以下・60 超・空 | 稼働は 0 より大きく 60 時間以下にしてください |
| レビュー接点が 0〜20 の整数でない | レビュー接点は 0〜20 の整数にしてください |
| スキルが 0 件 | 必要スキルを 1 つ以上設定してください |
| 同じスキルが 2 回 | 同じスキルを重複して設定できません |

送る本文は `RoleCardForm` だけで、Role の ID・期間・絶対条件は送らない（試験 `tests/tste-role-editor.test.tsx:160`）。サーバーの拒否は `tsteErrorText(…, "保存できませんでした。")` をフォームの中に出し、フォームは開いたまま。

#### 3.5.5 状態管理・表示

- Query: `["tste-datasets"]`（ロールに関係なく取る）、`["tste-overview", datasetId]`（`enabled: allowed && datasetId`）。Mutation `save`。ローカル `datasetChoice`, `downloadError`, `editing`。
- 読み込み中「読み込み中…」。エラーは概要・一覧・書き出しのどれかを `tsteErrorText(…, "読み込みに失敗しました。時間をおいて再度お試しください。")`。書き出しを許されないロールは 403 の文言（試験 `tests/tste-project-studio.test.tsx:94`）。
- データセット欄の注記「書き出しには、本人が公開した希望（Will / Career / Stretch）は含まれません。 Role 条件は、PL / Staffing が編集できます（新しい Role の追加と取り込みは未対応です）。」（HC-T6）。

#### 3.5.6 アクセシビリティ・禁止事項

- 編集フォームは `form aria-label="{title} の編集"`、各欄に `aria-label`（「スキル n」「確認水準 n」「扱い n」「スキル n を外す」）。表は `sr-only` caption。
- 要求能力マップは人・根拠・点数を持たない（`requirement-map.ts:55-58` のコメントと試験 `tests/tste-requirement-map.test.tsx:164`）。ノードの種類は記号＋言葉。

---

### 3.6 S-06 `/tste/overview` Executive Overview（KPI）

#### 3.6.1 画面 ID・URL・目的

- v7 の独立 ID は無い（UI-06 の一部。UI-20 とは別）。URL `/tste/overview`。
- 目的: データセットごとの指標を、試算（computed）・記録（recorded）・未計測（not_measured）に分けて示す。読み方の一文「この画面の数値は、架空データから計算した**試算**と、このデモ環境の操作の**記録**です。業務上の成果・実績ではありません。測っていない指標は、数値を作らず**未計測**と表示します。」（`features/tste/kpi-overview.tsx:99-110`）と「表示するのは件数・割合・時間の集計だけです。個人名・Role の中身・自由記述は含みません。」。
- 使えるロール: `pl`, `staffing`, `tno_hr`（`useCanUse("overview")`）。

#### 3.6.2 構成部品

```
KpiOverview (kpi-overview.tsx:64)
├─ AppRail / header（h1「Executive Overview」、TsteNav current="overview"、Shadow Mode・架空データ）
├─ section「この画面の読み方」（常に出す）
└─ (allowed のとき)
   ├─ section「対象」: データセット select / 最新の案と生成回数
   ├─ エラー / 読み込み中
   └─ SECTIONS × 3（computed / recorded / not_measured）: KindTag + 見出し + 説明 + 表（Row × n）
```

#### 3.6.3 表示項目

- 対象: `basedOnRunId` と `basedOnRunAt` があれば「最新の案: {id}（{日時}）。」、無ければ「まだ案が生成されていないため、試算はありません。」。続けて「このデータセットの案の生成: {runsRecorded} 回。」。
- 区分（`SECTIONS`。`:18-34`、`KIND_LABEL`。`kpi-labels.ts:3-10`）: ◇ 試算「最新の案から計算した値」／● 記録「この環境の操作から数えた値」（「母数（n）が小さいうちは、傾向として読まないでください。」）／— 未計測「測っていない指標」（「数値は作りません。」）。
- 表の列: 指標／値／意味（未計測の区分だけ「測るために必要なこと」。`index === 2` で判定）。

| 指標 ID | 表示名（`KPI_DEFINITIONS`。`kpi-labels.ts:22-114`） | 書式 |
|---|---|---|
| `scenarios_offered` | 提案できた案の数 | 数＋「案」 |
| `purposes_covered` | カバーした目的の数 | 数＋「種類」 |
| `verified_skill_coverage` | 検証済みスキル充足率（案ごとの範囲） | % または 最小〜最大 |
| `unconfirmed_items` | 確認待ち・承認待ちの項目数（案ごとの範囲） | 範囲＋「件」 |
| `scenarios_with_unfilled_critical_role` | 必須 Role が埋まらない案の数 | 数＋「案」 |
| `decision_lead_time_seconds` | 決裁までの時間（中央値） | 時間（`formatDuration`: 秒／分 秒／時間 分） |
| `decisions_recorded` | 決裁の記録数 | 数＋「件」 |
| `support_acceptance_share` | 支援依頼の承諾率 | % |
| `support_response_time_seconds` | 支援依頼に回答があるまでの時間（中央値） | 時間 |
| `time_to_staff` / `rework` / `time_to_productivity` / `member_buy_in` / `usefulness_share` / `financial_benefit` | 配置調整にかかる時間／Role の認識ズレによる手戻り／立ち上がり期間／本人の納得度／「判断に役立った」と答えた PL / Staffing の比率／実現した財務効果 | 測るために必要なことの説明 |

- 値（`formatIndicator`。`kpi-labels.ts:138-150`）: `value` があればその書式。無く `minimum`・`maximum` が両方あれば範囲（両端が同じなら 1 つ）。どれも無ければ `null` → 画面は「未計測」（**0 を作らない**）。値があり `sampleSize` があれば「（n=…）」。
- 定義に無い指標は ID をそのまま名前にし、意味は「（定義が未登録の指標です）」。

#### 3.6.4 操作・状態管理・状態ごとの表示

- 操作はデータセットの選択だけ（書き込みなし）。
- Query: `["tste-datasets"]`（**この画面だけ** `enabled: allowed`）、`["tste-kpi", datasetId]`（`staleTime: 0`）。
- 読み込み中「読み込み中…」、エラー `tsteErrorText(…, "読み込みに失敗しました。")`、ロールが使えなければ読み方の説明と注記だけ。
- 最下段の注記「この画面は集計を示すだけで、配置の変更や確定は行いません。」

#### 3.6.5 アクセシビリティ・禁止事項

- 各表に `sr-only` caption「{区分}の指標」、区分の記号は `aria-hidden`。
- 人ごとの値・名前は無い（集計だけ）。未計測を数字で埋めない（試験 `tests/tste-kpi-overview.test.tsx:134-180`）。

---

### 3.7 S-07 `/tste/me` 自分の希望と公開設定（UI-27 受信側）

#### 3.7.1 画面 ID・URL・目的

- UI-06 の一部、かつ **UI-27 Expert Support Request** の受信側（D39: 専用の `/support` 画面は作らない）。URL `/tste/me`。
- 目的: メンバー本人が、自分の希望（Will / Career / Stretch・働き方）の公開、支援できること（Offer）の登録と撤回、自分宛ての支援依頼への回答、自分が関わる推薦の確認、自分の操作の履歴を扱う。
- 使えるロール: `member` で、**操作者 ID が空でない**とき（`ready`。`features/tste/my-page.tsx:378`）。`useCanUse` ではなくこの条件で出し分ける。

#### 3.7.2 構成部品

```
MyPage (my-page.tsx:366)
├─ AppRail / header（kicker「TEAM DESIGN · 08 MY CAREER / PREFERENCES」、h1「自分の希望と公開設定」、Shadow Mode・架空データ）
├─ (!ready) 案内 section[role=status]
└─ (ready)
   ├─ section「データセット」: select / 「ここに表示されるのはあなたの情報だけです。…」
   ├─ 読み込みエラー
   ├─ PreferenceSection key=`pref-${profile.dataUpdatedAt}` (:56)
   ├─ OfferSection key=`offer-${offers.length}` (:221)
   ├─ section「あなたへの支援の依頼」(:515-576)
   ├─ section「あなたが関わる推薦」(:578-652)
   └─ section「自分の操作の履歴」(:654-675)
```

#### 3.7.3 表示項目と操作

**希望と働き方（Will / Career / Stretch）**（`PreferenceSection`。`:56-219`）

| 表示・入力 | フィールド | 整形・初期値 |
|---|---|---|
| 現在の状態（`role="status"`） | `preference`, `preference.revoked`, `preferenceInEffect` | 未設定（使われていません）／撤回済み（次の計算から使われません）／公開中（チーム設計の候補比較に使われます）／非公開（使われていません） |
| チーム設計の候補比較に使うことを許可する（checkbox） | `useForComparison` に送る | 初期値は「希望があり、撤回されておらず、`disclosureScope` が空でない」 |
| キャリアの希望（textarea、`maxLength=2500`） | `careerGoals` | 1 行 1 つ。送るときに trim して空行を捨てる。ラベルは「5つまで」だが画面では数えない |
| 挑戦してみたいスキル（Stretch） | `stretchSkillIds` | `profile.skillOptions` のチェックボックス |
| 働き方の条件 | `collaborationNeeds` | `NEEDS`（`:39-44`）: 同期の会議が必要／文章での仕様確認が得意／レビューを頻繁にしてほしい／出社での作業を希望 |
| 希望するレビュー回数（週） | `reviewTouchpointsPerWeek` | 空なら `null`、それ以外は `Number()`（画面での範囲検査なし） |
| 公開の期限（date） | `expiresAt` | 空なら `null` |

- 保存する → `saveMyPreference(datasetId, form)`（PUT）。公開を撤回する → `revokeMyPreference(datasetId)`。どちらも成功で `saved(next)`: `setQueryData(["tste-my-profile", datasetId, actor], next)` と `["tste-my-requests"]`・`["tste-my-activity"]` の無効化（`:411-418`）。`dataUpdatedAt` が変わるので、セクションは新しい値で作り直される。
- 撤回ボタンは送信中・未設定・撤回済みのとき無効。保存は送信中だけ無効。
- 注記「公開しなくても、配置案で不利になりません。公開した内容は、あなたが許可した目的にだけ使われ、いつでも撤回できます。」、「健康・家庭の事情や、相談で話した内容は書かないでください。この欄の文章は、あなた以外の誰にも表示されません。」（HC-T3・HC-T6）。

**支援できること（Expert / Mentor）**（`OfferSection`。`:221-364`）

- 一覧: `{種類}` `{スキル、で連結}・上限 週{max}時間・依頼済み {committedHours}時間` と状態（`inEffect` ? ✓ 公開中 : — 撤回済み・期限切れ）、「撤回する」ボタン（`aria-label="撤回する（{種類}・{スキル}）"`、公開中でなければ無効）。0 件は「まだ登録していません。」。
- 登録: スキルのチェック、支援の種類（レビュー／Mentor／知識移転。既定 review）、上限（時間/週。既定 "2"）、期限（任意）。「登録する」はスキルが 0・上限が 0 以下か数でない・送信中のとき無効。成功でスキルの選択を空にして `saved`。
- `createMyOffer` / `revokeMyOffer` の失敗は `tsteErrorText(…, "保存できませんでした。")`。
- 注記「依頼は都度あなたの承諾で確定します。承諾するまで、支援の工数としては数えられません。」

**あなたへの支援の依頼**（UI-27。`:515-576`）

| 表示 | フィールド | 整形 |
|---|---|---|
| 見出し行 | `projectName`, `roleTitle` | `{案件} / {Role}` |
| 補足 | `hoursPerWeek`, `createdAt`, `purpose`, `neededBy` | `週{h}時間・{日時}・目的: …・… までに` |
| 状態タグ | `withdrawnAt`, `acceptanceStatus` | 取り消しがあれば「依頼者が取り消しました」、それ以外は 承諾済み／辞退／返事待ち |
| ボタン | `acceptanceStatus === "pending" && !withdrawnAt` のときだけ | 承諾する／辞退する → `answerMyRequest(id, "accept" \| "decline")` |

- 依頼した人の名前・ロールは出さない（`requestedByRole` を使わない。試験 `tests/tste-my-page.test.tsx:359`）。
- 回答の成功で `["tste-my-requests"]`・`["tste-my-activity"]`・`["tste-my-profile"]` を無効化（依頼済み時間が変わる）。失敗は「回答を記録できませんでした。」。
- 読み込み前は「読み込み中…」（`isPending`）、0 件は「依頼はありません。」。

**あなたが関わる推薦**（`:578-652`）: 「あなたの担当: {Role 名、で連結}」、Stretch を含めば「Stretch（レビュー付き）」、「{日時}・全体の状況: {DECISION_STATUS_LABEL}」、自分のスロットの状態 `StatusBadge(SLOT_STATE[myState])`、「確認する／辞退する」→ `confirmTsteDecision(decisionId, mySlot, response)`。成功で `["tste-my-requests"]`・`["tste-my-activity"]`・`["tste-my-decisions"]` を無効化。**ボタンは状態に関係なくいつも出る**（送信中だけ無効）。注記「あなたの担当だけが表示されます。確認するかどうかは、あなたが決められます。」「この確認は記録のためのものです。人事・Staffing システムには反映されません。」。0 件は「あなたが関わる推薦はありません。」。

**自分の操作の履歴**（`:654-675`）: `{日時}・{activityLabel(e)}`、拒否されたものには「（許可されませんでした）」。注記「あなたが行った操作の記録です。他の人があなたの情報を見た履歴は、今後の対応です。」。0 件は「記録はまだありません。」。

#### 3.7.4 状態管理

| 種類 | キー | `enabled` |
|---|---|---|
| Query | `["tste-datasets"]` | `role === "member"`（操作者 ID が空でも取る） |
| Query | `["tste-my-profile", datasetId, actor]` | `ready && datasetId` |
| Query | `["tste-my-requests", datasetId, actor]` | 同上 |
| Query | `["tste-my-decisions", datasetId, actor]` | 同上 |
| Query | `["tste-my-activity", datasetId, actor]` | 同上、`staleTime: 0`（API はデータセットを取らない） |
| Mutation | PreferenceSection の `save`/`revoke`、OfferSection の `create`/`revoke`、`answer`、`confirm` | — |
| ローカル | `datasetChoice`、各セクションの入力 | — |

#### 3.7.5 状態ごとの表示

- `!ready`（member 以外、または操作者 ID が空）: `role="status"`「この画面は、メンバー本人が自分の情報を管理するためのものです。上の「表示ロール」で**メンバー本人**を選び、「操作者ID」に自分の仮名ID（例: p-c）を入力してください。」。`/me/` の API は呼ばない（試験 `tests/tste-my-page.test.tsx:61-82`）。
- 読み込みエラー: プロフィール・依頼・推薦のどれかを `tsteErrorText(…, "読み込みに失敗しました。")`。履歴とデータセット一覧のエラーは出さない。
- 未着のリストは「なし」と言わず「読み込み中…」（試験 `:485`）。

#### 3.7.6 アクセシビリティ・禁止事項

- 各セクションは `aria-labelledby`。撤回ボタンの名前は見える文字「撤回する」から始まる（試験 `:451`）。状態は記号＋言葉。
- HC-T6: 公開は本人がチェックしたときだけ（`useForComparison`）。非公開は不利にならないと明記。支援は承諾で初めて確定。
- HC-R/HC-T: 他人の情報は出さない。依頼者の名前も出さない。

---

### 3.8 S-08 `/tste/audit` 監査ログ

- 目的: TSTE の操作（生成・閲覧・書き出し・判断・確認、拒否を含む）を新しい順に見る。使えるロール: `admin`（ナビ上）。**`useCanUse` は使わず**、常に `fetchTsteAudit(100)` を呼ぶ（キー `["tste-audit"]`、`staleTime: 0`。`features/tste/audit-view.tsx:12-16`）。他ロールは 403 の文言（試験 `tests/tste-decisions.test.tsx:334-347`）。
- 表（`sr-only` caption「監査イベント（新しい順）」）: 日時（`formatDateTime`）／ロール（`ROLE_LABEL`）／操作者（`actorId` か `—`）／操作（`ACTION_LABEL`、`detail` があれば添える）／結果（✕ 拒否 か ✓ 許可）／対象（`runId` ?? `targetId` ?? `—`）。拒否の行は `tste-denied`。
- 注記「…許可されなかった操作も残ります。人が書いた自由記述（判断の理由など）はここには保存されません。」
- 読み込み中・エラー（`tsteErrorText(…, "読み込みに失敗しました。")`）。書き込みの操作は無い。

---

### 3.9 S-09 `/team-design/work` 仕事の分け方（UI-32）

#### 3.9.1 画面 ID・URL・目的

- **UI-32 Human-AI Work Design**（implemented。D45）。URL `/team-design/work`。ナビの「チーム設計」の下に常に出る（`features/shared/nav-model.ts:115-121`。フラグなし）。
- 目的（`features/work-design/work-design.tsx:90-92`）: 決まった手順の仕事を作業に分け、作業ごとに 人が主導／AI が支援／自動化の候補／人の最終判断 を下書きする。「人の評価・配置・採用は題材にしません。書いた内容は保存せず、サーバーにも送りません。何も自動では始まりません。」
- **ブラウザの中だけで完結**: API・BFF・storage・TanStack Query を使わない。ロールの切替（`TsteNav`）も無い。

#### 3.9.2 構成部品

```
WorkDesign (work-design.tsx:29)
├─ AppRail / header（kicker「TEAM DESIGN · 仕事の分け方」、h1「仕事の分け方の下書き」、タグ「合成のサンプル」「テンプレート（AI は使っていません）」）
├─ fieldset「題材の仕事」: radio × 3（SAMPLES）
├─ section「作業ごとの分け方」: 表（段階／作業／扱うもの／分け方 select／自分で続けたい checkbox）
├─ section「分けた結果」: 4 列（ALLOCATIONS）と未定の件数
└─ div.comm-grid
   ├─ section「試し方（任意）」: 始まり・終わり（date）/ 確かめること・止める条件（textarea）/ 守っていること
   └─ section「下書き（コピー用）」: pre / 確認 checkbox / 「下書きをコピー」/ 結果
```

#### 3.9.3 表示項目と定数（`features/work-design/work-model.ts`）

- 題材 `SAMPLES`（`:51-157`）: サンプル業務 01 社内の問い合わせ対応（5 作業）／02 設計書のレビュー（4 作業）／03 案件の資料の整理（3 作業）。各作業は段階・名前・扱うもの・自動化できない理由。
- 分け方 `ALLOCATIONS`（`:9-14`）と表示名・ヒント（`:16-28`）: human_led 人が主導「人が考えて行う」／ai_assisted AI が支援「人が行い、下書きや確認に道具を使う」／automation 自動化の候補「…試す前に承認が要る」／human_final 人の最終判断「道具の出力を使っても、決めるのは権限を持つ人」。
- 自動化を選べない作業: 正式な判断を含む（w1-4・w2-4・w3-3。`DECISION`）、個人の連絡先を扱う（w1-2。`CONTACT`）。select の「自動化の候補」を `disabled` にし、理由を `small` で出す（`work-design.tsx:153-162`、`allowed()`。`work-model.ts:166-168`）。
- 分けた結果: 列ごとにその列の作業、無ければ「なし」。未定が残れば「分け方が未定の作業: n 件」（`data-testid="work-left"`）。
- 下書き `composeDraft`（`work-model.ts:201-237`）: 【対象】【目的】【今】すべての作業を人が行っている → 空でない列ごとに【列名】と `・{作業}（{段階}。扱うもの: …）` → 【自分で続けたい作業】→【試し方】（期間・確かめること・止める条件、空なら「未定」）→「試すかどうかは、正式な承認者が判断します。この下書きは提案で、何も始めていません。」

#### 3.9.4 操作・状態

| 操作 | ハンドラ | 結果 |
|---|---|---|
| 題材を選ぶ | `choose`（`:48-55`） | 分け方・印・試し方を空にし、確認を外す |
| 分け方を選ぶ | `place`（`:56-59`） | 確認とコピー結果を外す |
| 自分で続けたい | `toggleKeep`（`:60-68`） | 同上 |
| 試し方を書く | `setField`（`:69-72`） | `TEXT_MAX=400` で切る（textarea にも `maxLength`）。確認を外す |
| 内容を自分で確かめました | checkbox（`:287-295`） | 下書きが出ているときだけ選べる |
| 下書きをコピー | `copyDraft`（`:73-80`） | `navigator.clipboard.writeText`。成功「コピーしました。試すかどうかの相談は、正式な手続き（判断の依頼など）で行ってください。」、失敗「コピーできませんでした。下書きを選んで、手でコピーしてください。」（`role="alert"`） |

- 下書きが出る条件 `ready` = 全作業が分けてあり（`complete`）かつ期間が逆向きでない（`trialError`。終わり<始まりなら「終わりの日が、始まりの日より前です。」）。出ていないときは「すべての作業の分け方を決めると、ここに下書きが出ます。」または「試す期間を直すと、ここに下書きが出ます。」。
- コピーは `ready && checked` のときだけ。どこかを変えると確認が外れる（`touched`。`:44-47`）。
- ローカル状態だけ: `sampleId`, `plan`, `keep`, `trial`, `checked`, `copy`（`:30-36`）。

#### 3.9.5 アクセシビリティ・禁止事項

- 各 select・checkbox・date に `aria-label`（「{作業}の分け方」「{作業}を自分で続けたい」「試す期間の始まり」など）。表に `sr-only` caption、セルに `data-label`。無効の選択肢の理由は `small` で出すが、`aria-describedby` での結び付けは無い。
- 守っていること（`data-testid="work-guards"`）: 正式な判断を含む作業は、自動化の候補に選べない／個人の連絡先を扱う作業は、データの承認まで自動化の候補に選べない／題材は人の評価・配置・採用を含まない仕事だけ／保存・送信・自動の開始をしない。画面が実際に止めているものだけを書く（D45）。
- 試験 `tests/work-design.test.tsx:279-301`: サーバーに送らない・storage に残さない・`%|％|スコア|機会性|高/中/低|運用計画へ進む` が無い・開始／進む／承認／保存／送信のボタンが無い。

## 4. 画面遷移図

```mermaid
flowchart TD
    Nav["AppRail: チーム設計"] --> Entry["/tste（ロールで振り分け）"]
    Nav --> Work["/team-design/work 仕事の分け方 UI-32"]
    Old["/project（旧チーム探し）"] -->|redirect| Scen
    Entry -->|pl / staffing| Scen["/tste/scenarios シナリオ比較 UI-06/14/15/27"]
    Entry -->|tno_hr| Proj["/tste/projects 案件と Role"]
    Entry -->|member| Me["/tste/me 自分の希望 UI-27 受信"]
    Entry -->|admin| Audit["/tste/audit 監査ログ"]
    Scen -->|保留 ?run&scenario&kind=hold| Dec["/tste/decisions 決裁"]
    Scen -->|Decision Log へ ?run&scenario| Dec
    Scen -->|稼働の見通し ?run&scenario| Cap["/tste/capacity UI-29"]
    Scen -->|Project & Role Studio| Proj
    Cap -->|Decision Log| Dec
    Cap -->|run が無い: シナリオ比較| Scen
    Dec -->|run が無い: シナリオ比較| Scen
    Rep["/tste/replanning 再計画"] -->|この結果をシナリオ比較画面で開く ?run| Scen
    Proj -->|チーム設計シナリオへ| Scen
    Over["/tste/overview Executive Overview"]
    subgraph TsteNav["TsteNav（ロールが使える画面だけ）"]
      Scen
      Rep
      Cap
      Dec
      Proj
      Over
      Me
      Audit
    end
    TsteNav -.->|表示ロール・操作者IDを変える| Reload["sessionStorage に保存して reload"]
```

## 5. シーケンス

### 5.1 案を比べる（S-01）

```mermaid
sequenceDiagram
    actor U as PL / Staffing
    participant S as ScenarioStudio
    participant Q as TanStack Query
    participant B as BFF /api/tste
    participant A as API /api/v1/tste
    U->>S: /tste/scenarios を開く
    S->>Q: ["tste-datasets"]
    Q->>B: GET /datasets（X-TSTE-Role, X-TSTE-Actor）
    B->>A: 転送
    A-->>S: datasets
    S->>Q: ["tste-run", datasetId, 0, 0]
    Q->>B: POST /datasets/{id}/scenarios {seed:0}
    B->>A: 転送
    A-->>S: StoredRun（scenarios, unavailablePurposes, metadata）
    S-->>U: S1〜S6 の帯・タブ・TeamTable・判定・指標
    U->>S: Delivery タブ →「この案を比較」
    U->>S: Balanced タブ →「この案を比較」
    S-->>U: ComparePanel（判定・Role ごとの担当・指標、違う行に印）
    opt フラグ capabilityGraph が有効
      U->>S: 「能力の違いを表示」
      S->>B: GET /capability-graph/diff?from…&to…
      B->>A: 転送
      A-->>S: ProjectionDiff
      S-->>U: 変わった点だけ（どちらが良いかは示さない）
    end
    Note over S,U: 「実行可能」は feasible のときだけ。確定ボタンは無い
```

### 5.2 変更を入れて再計算する（S-02）

```mermaid
sequenceDiagram
    actor U as PL / Staffing
    participant R as ReplanningStudio
    participant B as BFF
    participant A as API
    U->>R: /tste/replanning を開く
    R->>B: GET /datasets, GET /datasets/{id}/overview
    R->>B: POST /datasets/{id}/scenarios {seed:0}（基準の実行）
    B->>A: 転送
    A-->>R: StoredRun（current）
    U->>R: 起きたこと=メンバーが不在、対象=Aさん（架空）
    Note over R: event が揃うまで「この変更で再計算」は無効
    U->>R: 「この変更で再計算」
    R->>B: POST /scenarios/{current.runId}/recompute {events:[event]}
    B->>A: 転送
    A-->>R: RecomputeResult {baseRunId, after, diff, impact}
    R-->>U: 何が変わったか / 現行チームへの影響 / 代替の支援（承諾が必要）/ シナリオの変化 / 変更後に作成できる案
    U->>R: 「この結果をシナリオ比較画面で開く」
    R-->>U: /tste/scenarios?run={after.runId}（GET /scenarios/{runId} で開く）
```

### 5.3 判断を記録し、確認を集める（S-04・S-07）

```mermaid
sequenceDiagram
    actor PL as PL
    actor ST as Staffing
    actor M as メンバー本人（actor=p-x）
    participant D as DecisionWorkspace
    participant MP as MyPage
    participant B as BFF
    participant A as API
    PL->>D: /tste/decisions?run=R&scenario=S
    D->>B: GET /scenarios/R, GET /scenarios/R/decisions
    PL->>D: 種類=推薦（担当を変えると Override、理由必須）
    PL->>D: 「推薦を記録」/「Override として記録」
    D->>B: POST /scenarios/R/decisions {kind, scenarioId, rationale, assignments|null}
    B->>A: 転送
    alt 必須条件に違反
      A-->>D: 422 TSTE_DECISION_BLOCKED
      D-->>PL: 「必須条件を満たさない構成のため、推薦として記録できません。」
    else 記録
      A-->>D: DecisionView（status=awaiting_confirmations, slots=pl/staffing/member:…）
      D->>D: ["tste-decisions", R] を無効化して再取得
    end
    PL->>D: PL のスロットで「確認する」
    D->>B: POST /decisions/{id}/confirmations {response:"confirm", slot:"pl"}
    ST->>D: Staffing のスロットで「確認する」
    D->>B: POST /decisions/{id}/confirmations {slot:"staffing"}
    M->>MP: /tste/me（role=member, actor=p-x）
    MP->>B: GET /me/decisions?datasetId=
    M->>MP: 「確認する」（mySlot）
    MP->>B: POST /decisions/{id}/confirmations {slot:mySlot}
    A-->>MP: DecisionView
    Note over D,MP: 全員確認でも「記録上の合意（配置の確定ではありません）」。人事・Staffing へは書かない
```

### 5.4 支援を依頼し、取り消す（S-01・S-07。UI-27）

```mermaid
sequenceDiagram
    actor PL as PL
    actor E as Expert 本人
    participant S as ScenarioStudio
    participant MP as MyPage
    participant B as BFF（汎用中継 [...path]）
    participant A as API
    S->>B: GET /scenarios/R/support-requests
    S-->>PL: 下書き（draft- で始まり、未送信・承諾待ち）の件数で「支援を依頼（n件）」
    PL->>S: 「依頼に目的と日付を添える（任意）」で目的・必要な日を選ぶ
    PL->>S: 「支援を依頼（n件）」
    loop 下書きごとに順番に
      S->>B: POST /scenarios/R/support-requests {offerId, roleId, hoursPerWeek, purpose, neededBy}
      B->>A: 転送
    end
    S->>S: ["tste-run-requests", R] を無効化
    S-->>PL: 「n件の支援依頼を送りました。…」、送信済みの一覧に「返事待ち」
    E->>MP: /tste/me
    MP->>B: GET /me/support-requests?datasetId=
    MP-->>E: {案件}/{Role}・週h時間・目的・日付、承諾する／辞退する
    alt 取り消し（送った本人だけ）
      PL->>S: 送信済みの行で「取り消す」
      S->>B: POST /scenarios/R/support-requests/{id}/withdraw {}
      B->>A: 転送（送った本人以外は 404）
      A-->>S: RunSupportRequest(withdrawnAt)
      S->>S: ["tste-run-requests", R] を無効化
      S-->>PL: 「取り消し済み」。同じ Offer×Role をまた送れる
      MP-->>E: 「依頼者が取り消しました」（ボタンなし）
    else 承諾
      E->>MP: 「承諾する」
      MP->>B: POST /me/support-requests/{id}/answer {response:"accept"}
      MP->>MP: my-requests・my-activity・my-profile を無効化
      Note over PL,S: PL が「再計算」すると確定した支援工数に入る
    end
```

## 6. 定数一覧

| 定数 | 値 | 場所 |
|---|---|---|
| sessionStorage キー | `tste-role`, `tste-actor` | `lib/api/tste.ts:504-505` |
| 変更イベント名 | `tste-role-change` | `lib/api/tste.ts:506` |
| 既定ロール | `pl` | `lib/api/tste.ts:507` |
| 送るヘッダー | `X-TSTE-Role`, `X-TSTE-Actor` | `lib/api/tste.ts:551-556` |
| 操作者 ID の入力 | `maxLength=64`, `pattern=[A-Za-z0-9_.:@\-]*` | `features/tste/tste-nav.tsx:112-118` |
| 比較の上限 | `MAX_COMPARE = 3` | `features/tste/scenario-studio.tsx:56` |
| 依頼できるロール | `REQUESTERS = ["pl", "staffing"]` | `scenario-studio.tsx:74` |
| 判断できるロール | `DECIDERS = ["pl", "staffing"]` | `decision-workspace.tsx:29` |
| 判断の種類 | `recommend, hold, reject, request_change` | `decision-workspace.tsx:28` |
| 判断の理由 | `maxLength=1000` | `decision-workspace.tsx:296` |
| seed の既定 | `0`（負・非数は 0） | `scenario-studio.tsx:78-79, 191-192`。再計画は常に 0（`replanning-studio.tsx:103`） |
| 既定の方針 | 重み 5 つ=1、`verifiedOnly=false`、`maxPeakUtilization=null` | `lib/api/tste.ts:357-365` |
| 重みの範囲 | 0〜3、0.5 刻み | `condition-panel.tsx:93-98` |
| ピーク稼働率の上限 | 上限なし／0.7／0.8／0.9／1 | `condition-panel.tsx:22-28` |
| What-if のイベント | 10 種 | `replanning-studio.tsx:28-39` |
| 水準 | L1〜L5（What-if の既定 L2、Role Card の追加の既定 L2） | `replanning-studio.tsx:40, 80`、`role-editor.tsx:13, 227` |
| 同期の時間帯の既定 | 10〜17 時、0≤開始<終了≤24 の整数 | `replanning-studio.tsx:86-87, 161-179` |
| Role Card の検証 | 稼働 (0, 60]、レビュー接点 0〜20 の整数、名前・目的 `maxLength=500`、スキル 1 件以上・重複なし | `role-editor.tsx:48-64, 96, 125` |
| 書き出し形式 | `json`, `roles_csv`, `evidence_csv` | `project-studio.tsx:25-29` |
| 監査の取得件数 | 100 | `audit-view.tsx:13`、`lib/api/tste.ts:1239` |
| 本人の履歴の件数 | 30 | `lib/api/tste.ts:1503` |
| キャリアの希望 | `maxLength=2500` | `my-page.tsx:135` |
| Offer の既定 | 種類 `review`、上限 `"2"` 時間/週 | `my-page.tsx:231-232` |
| 支援の目的 | review, design_advice, kickoff, knowledge_transfer | `labels.ts:79-84` |
| S1〜S6 の順 | delivery, balanced, growth, opportunity, resilience, realign | `scenario-status-strip.tsx:7-14` |
| UI-14 の絞り込み対象 | skill, evidence, support_offer, asset, person, intervention, task | `capability-graph-panel.tsx:92-100` |
| UI-32 の文字数上限 | `TEXT_MAX = 400` | `work-model.ts:178` |
| 機能フラグ（Web サーバーで読む） | `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`、`NETWORK_COMPASS_TSTE_V3_SCENARIOS`（`1/true/yes/on`） | `app/api/tste/features/route.ts` |

### 6.1 クエリキー一覧

| キー | staleTime | 画面 |
|---|---|---|
| `["tste-datasets"]` | 既定 | S-01, S-02, S-05, S-06, S-07 |
| `["tste-run", datasetId, seed, nonce]` | ∞（gcTime ∞） | S-01 |
| `["tste-run-by-id", runId]` | ∞ | S-01, S-03, S-04 |
| `["tste-replan-base", datasetId, nonce]` | ∞（gcTime ∞） | S-02 |
| `["tste-replan-diff-base", baseRunId]` | ∞ | S-02 |
| `["tste-overview", datasetId]` | 既定 | S-02, S-05 |
| `["tste-run-requests", runId, role]` | 既定 | S-01 |
| `["tste-edit", runId, JSON]` | ∞ | S-01 |
| `["tste-features"]` | ∞ | S-01, S-02, S-05 |
| `["tste-capability-graph", runId, scenarioId]` | 0 | S-01 |
| `["tste-capability-plan", runId, scenarioId]` | 0 | S-01 |
| `["tste-capability-diff", from, to]` | 0 | S-01, S-02 |
| `["tste-capacity", runId, scenarioId]` | 既定 | S-03 |
| `["tste-decisions", runId]` | 既定 | S-04 |
| `["tste-kpi", datasetId]` | 0 | S-06 |
| `["tste-my-profile" / "tste-my-requests" / "tste-my-decisions" / "tste-my-activity", datasetId, actor]` | 既定（activity は 0） | S-07 |
| `["tste-audit"]` | 0 | S-08 |

## 7. 試験との対応

単体試験は `apps/web/tests/`（Vitest＋React Testing Library。共通の道具は `tests/tste-helpers.tsx`: `setRole`、`mockFetch`、`renderWithClient`、固定データ `tests/fixtures/tste-*.json`）。E2E はリポジトリ直下の `tests/e2e/`（Playwright）。

| 画面・部品 | 試験ファイル | 主に確かめること |
|---|---|---|
| ロールと API の土台 | `tests/tste-roles.test.tsx` | 既定 PL と保存（`:20`）、未知のロールを無視（`:27`）、全要求にロール・操作者のヘッダー（`:32`, `:42`）、`TsteApiError` の status と code（`:53`）、`tsteErrorText` の文言（`:67`）、切替で保存して reload（`:111`）、デモ用の明記（`:121`） |
| `TsteNav`・入口 | `tests/tste-nav.test.tsx` | ロールごとの画面（`:54-98`）、使えない画面の注記とリンク（`:101`）、`/tste` の振り分け 5 ロール（`:125-138`）、使えないロールでサーバーに聞かない（`:140-163`。対象 URL は scenarios/overview/kpi/audit/decisions で、datasets は含まない） |
| 表示の定数 | `tests/tste-labels.test.ts` | 実行可能は全確認のときだけ（`:13`）、色だけに頼らない（`:24`）、未確認は低い水準ではない（`:47`）、確認待ちを違反と呼ばない（`:62`）、`activityLabel`（`:79-108`） |
| S-01 本体（UI-06） | `tests/tste-scenario-studio.test.tsx` | バッジ（`:39`）、S1〜S6 の帯の順と状態と勝者なし（`:52`）、趣旨とガードレール（`:93`）、目的の統合（`:104`）、承諾待ちの Expert（`:129`）、未確認を実行可能と呼ばない（`:141`）、点数・順位・確定ボタンなし（`:157`）、比較（`:180`）、保留と Decision Log のリンク（`:198`）、seed（`:438`）、探索の範囲（`:453`）、運営改善（`:465`）、生成できなかった目的（`:474`）、暫定案（`:495`）、生成失敗（`:504`）、読み込みエラー（`:526`） |
| S-01 UI-27 送信側 | 同上 `:216-436` | 下書きだけを送る（`:243`）、目的と日付を送り自由記述が無い（`:269`）、取り消しの可否（`:297`）、承諾まで数えない（`:342`）、支援が要らない案（`:351`）、送信済みは送らない（`:357`）、取り消し後は再送できる（`:378`）、送信エラー（`:413`） |
| S-01 条件変更・手動編集 | `tests/tste-scenario-conditions.test.tsx` | 重み・必須基準・固定・除外の送信（`:33`）、差分（`:70`）、`?run=` で開く（`:80`）、違反を実行可能と呼ばない（`:95`）、構成に戻す（`:125`） |
| S-01 S4〜S6 | `tests/tste-realign.test.tsx` | Re:Align のタブと内容（`:33-93`）、配置（`:95-144`）、資産（`:146-197`）、S4・S5（`:199-245`） |
| UI-14 | `tests/tste-capability-graph.test.tsx` | フラグと遅延取得（`:67-118`）、階層・状態・承諾待ち・未確認の説明・版（`:120-185`）、点数・相性の語なし（`:187`）、人どうしの線なし（`:195`）、資産・見直し・副担当・絞り込み（`:207-337`）、エラー（`:339-358`）、S-01 での出し分け（`:360-389`） |
| UI-15 | `tests/tste-capability-plan.test.tsx` | フラグと遅延取得（`:56-104`）、不足・ほかの案・状態（`:106-221`）、おすすめ・最適・優先度などの語なし（`:223`）、要約の件数と時間、割合なし（`:252-320`） |
| 能力の違い | `tests/tste-capability-diff.test.tsx` | 比較の差分（`:47-206`。優劣の語なし `:174`）、再計画の前後（`:208-300`） |
| S-02 | `tests/tste-replanning-studio.test.tsx`、`tests/tste-whatif-extension.test.tsx` | ボタンの有効条件（`:36`, `:65`）、イベント別の欄（`:44`）、影響の表示（`:82`）、適用済みとリンク（`:114`）、やり直し（`:131`）、確定しない注記（`:147`）、エラー（`:155`）／追加の 5 イベントと 10 種（whatif `:48-235`）、現行チームの固定（`:170`） |
| S-03（UI-29） | `tests/tste-capacity.test.tsx`、`tests/tste-support-route.test.ts:57` | run なしで聞かない（`:127`）、案の切替（`:152`）、URL の案（`:165`）、週・役割・候補・リンク（`:176-219`）、割合・人・休暇などの語なし（`:221`）、エラー（`:241`）／BFF の capacity ルート |
| S-04・S-08 | `tests/tste-decisions.test.tsx` | run なし（`:60`）、履歴・Override・未解決（`:69`, `:86`）、確認の状態（`:98`）、答えられるスロット（`:112`, `:124`）、確認の送信（`:139`）、推薦は理由任意（`:159`）、他は理由必須（`:176`）、Override（`:190`）、拒否の文言（`:224`）、理由欄の注意（`:248`）、403（`:272`）、確定操作なし（`:292`）／監査（`:302-347`） |
| S-05 | `tests/tste-project-studio.test.tsx`、`tests/tste-role-editor.test.tsx`、`tests/tste-requirement-map.test.tsx` | Role 条件・書き出し（fetch で送る）・403・タスク（project）／編集できるロール、値、送らない項目、キャンセル、検証、エラー、1 件ずつ（role-editor）／マップの組み立てと出し分け、人・点数なし（requirement-map） |
| S-06 | `tests/tste-kpi-overview.test.tsx` | 試算と記録の明記（`:81`）、区分（`:92`）、n（`:114`）、未計測を数字にしない（`:134-178`）、未知の指標（`:180`）、定義の網羅（`:251`） |
| S-07 | `tests/tste-my-page.test.tsx` | アクセス（`:60-101`）、希望（`:103-230`）、Offer と依頼（`:232-366`。取り消された依頼 `:334`、依頼者の名前なし `:359`）、推薦と履歴（`:368-448`）、撤回ボタンの名前（`:451`, `:473`）、読み込み中（`:485`） |
| BFF（UI-27） | `tests/tste-support-route.test.ts:35` | 取り消しの POST の転送 |
| S-09（UI-32） | `tests/work-design.test.tsx` | モデル（`:49-156`）、自動化の無効と理由（`:159`）、下書きとコピーの条件（`:176-252`）、題材の切替（`:254`）、文字数（`:269`）、送らない・残さない・語とボタンなし（`:279`） |
| E2E S-01・S-02 | `tests/e2e/tste-demo.spec.ts` | E1 比較して確定と呼ばない（`:50`）、E2 不在（`:80`）、E3 需要増（`:110`）、E4 拠点間の認識相違（`:137`）、E5 Stretch 希望→シナリオ比較で承諾待ち（`:158`）。本番ビルドで `401 AUTH_NOT_CONFIGURED` ならスキップ（`:14-21`） |
| E2E UI-27・UI-29 | `tests/e2e/v7-flagged.spec.ts` | 目的と日付を付けて送り、取り消し、再送できる（`:89-124`）、稼働の見通しに割合・高負荷・最適が無く 390px ではみ出さない（`:126-151`）。同じスキップ条件 |

## 8. コードから読み取れない点・気づいた不整合

直さずに記録する。「要確認」は、コードだけでは意図が判断できないもの。

1. **本番の 401 の文言がずれる**: BFF は本番で `401 AUTH_NOT_CONFIGURED`（`lib/server/identity-forward.ts` の `refusedInProduction`）を返すが、`tsteErrorText` が見るのは `TSTE_AUTH_NOT_CONFIGURED`（`lib/api/tste.ts:578`）。BFF で止まると「この環境では本人確認が…」ではなく「ロールが指定されていません。」と出る。
2. **Origin の拒否がロールの拒否に見える**: BFF の `403 ORIGIN_NOT_ALLOWED` も `tsteErrorText` の 403 判定に入り、「このロールには、この操作は許可されていません。」と出る。
3. **ロールによる取得の抑止が画面ごとに違う**: S-01・S-02・S-05 は `useCanUse` で実行・概要を止めるが、データセット一覧は常に取る。S-06 は一覧も止める。S-04（決裁）と S-08（監査）は `useCanUse` を使わず、常に API を呼んで 403 を表示する。S-07 は独自の `ready`。試験 `tests/tste-nav.test.tsx:141` の対象 URL に `datasets` は入っていない。
4. **開くたびに実行が作られる**: S-01 は `?run=` が無ければ POST で新しい実行を作り、S-02 は別のキー（`tste-replan-base`）でもう 1 つ作る。両方を開くと実行が 2 つでき、監査と KPI の「案の生成: n 回」が増える（同じセッションの間はキャッシュで再生成しない）。
5. **「AI の案」という言い方**: S-04 は「AI の案から n 件変更しています」（`decision-workspace.tsx:283`）・「AI の案からの変更（Override）」（`decision-log.tsx:94`）と書くが、S-01 は「案は決まった手順の探索で作ります（AI が配置を決めることはありません）」と書く。
6. **回答済みでも確認ボタンが出る**: `DecisionLog.canAnswer`（`decision-log.tsx:32-36`）と S-07 の推薦（`my-page.tsx:616-643`）は、スロットが確認済み・辞退でも「確認する／辞退する」を出す。答え直しを許すのか、サーバーが拒むのかはコードの画面側からは不明（要確認）。
7. ~~**取り消しボタンが送った本人以外にも出る**: `SentRequestsPanel` は送った人かどうかを見ない。ほかの PL / Staffing が押すとサーバーが 404 を返し、文言は fallback の「依頼を取り消せませんでした。」になる（なぜ取り消せないかは伝わらない）。~~ 2026-12-29 に直した。API の一覧が `sentByYou`（取り下げと同じ規則）を返し、画面は送った本人にだけボタンを出す。
8. **辞退のタグの色**: `STATUS.declined.tone` は `violation` だが、描画は `ok` か `pending` の 2 クラスだけ（`sent-requests-panel.tsx:145`）なので、辞退は返事待ちと同じ色になる（言葉は「辞退」）。
9. **下書きの判定が ID の接頭辞頼み**: 送る依頼は `requestId.startsWith("draft-")` で選ぶ（`scenario-studio.tsx:161-166`）。API 側の ID 規約に依存しており、型にはその約束が書かれていない。
10. **複数件の送信が途中で失敗したとき**: `requestSupport` は順番に送り、途中で失敗するとそこで止まる。送れた件数は表示されず、エラー文だけが出る（一覧の再取得で分かる）。送信後も目的・必要な日の入力は残る。
11. **必要な日の下限**: `min` に `DatasetSummary.asOf` を渡す。固定データでは `YYYY-MM-DD` だが、型は文字列で形式の保証は無い。ブラウザの `min` は補助で、正しく止めるのはサーバー（D39）。
12. **送信済み一覧のエラーを出さない**: S-01 の `sent` クエリのエラーは画面に出ず、一覧が空に見える（下書きは「未送信」と見なされる）。
13. **S-07 で出さないエラー**: 履歴（activity）とデータセット一覧のエラーは `loadError` に入らない。データセットが 0 件だと各クエリが無効のままで、「読み込み中…」が出続ける。
14. **キャリアの希望の「5つまで」**: ラベルにあるが画面では数えない（サーバー頼み、要確認）。希望するレビュー回数も、数でない入力は `NaN` のまま送る。
15. ~~**`update_offer` の操作が画面に無い**: 本人の履歴の言葉（`labels.ts:235`「支援の内容を変更」）はあるが、Offer を変更する関数・画面は無い（撤回と登録だけ）。~~ 2026-12-29 に、各 Offer に「変更する」を足した（`updateMyOffer`、登録と同じ入力欄に今の内容を入れる。「やめる」で戻る）。
16. **`v3Scenarios` を Web が捨てる**: `/api/tste/features` は `v3Scenarios` も返すが、`fetchTsteFeatures` は `capabilityGraph` だけを返す（`lib/api/tste.ts:1001-1012`）。S4〜S6 を出すかは API が返す案だけで決まる（コメントどおりで、不具合ではない）。
17. **「架空データ」タグの出し方**: S-01 は `isFictitious` を見て出すが、S-02・S-03・S-04・S-05・S-06・S-07 は固定で出す。S-08 は出さない。
18. **S-05 の Shadow Mode タグ**: S-05・S-07・S-08 は「Shadow Mode」だけで、他の画面の「（実配置への書き込みなし）」が付かない。
19. **ロール名の二重定義**: `decision-log.tsx:23-29` の `ROLE_NAME` は member を「メンバー」とし、`ROLE_LABEL`（「メンバー本人」）と違う。
20. **KPI の書式**: `usefulness_share`（比率）・`time_to_staff`（時間）などが `format: "count"`（`kpi-labels.ts:91-107`）。今は未計測で値が来ないので表に影響しないが、値が来ると単位なしの数で出る。未計測の区分の列見出しは `index === 2`（`kpi-overview.tsx:178`）で決めており、`SECTIONS` の並びに依存する。
21. **再計画の続けての再計算**: 2 回目以降は直前の結果の実行を基にする。「適用済みの変更」は `result.after.appliedEvents` を出すだけで、前の変更が積み重なるかは API 次第（画面からは不明、要確認）。データセットを変えても人・Role などの入力値は残る。
22. **DecisionWorkspace の `kind` は最初の URL だけを読む**: 同じ画面のまま URL の `kind` が変わっても反映しない（`useState` の初期値）。推薦以外の判断にも、選んでいる案（既定は先頭）の `scenarioId` が付く。
23. **タブのキーボード操作**: S-01 のタブは ARIA の tab だが、矢印キー・Home/End の移動は無い。
24. **UI-32 の無効の理由**: 選べない理由の `small` は select と `aria-describedby` で結ばれていない。
25. **`TradeoffPanel` の横棒**: 画面対応表の UI-06 は「評価サマリーの百分率バー」を不採用としたが、既存の「目的別の指標」の横棒（案ごと。人ではない）は D35 で残した。人の評価ではないが、% の棒であることは同じなので、v7 の方針と照らして要確認。
26. **`Scenario.humanDecisionRequired` などを使っていない**: `humanDecisionRequired`・`evaluation.unfilledCriticalRoleIds`・`DecisionView.noExternalWrite` は型にあるが画面は読まない（文言は固定で出している）。
27. **E2E の作業ツリー**: `tests/e2e/tste-demo.spec.ts`・`v7-flagged.spec.ts` は未コミットの変更を含む状態で読んだ。コミット後に行番号がずれる可能性がある。
