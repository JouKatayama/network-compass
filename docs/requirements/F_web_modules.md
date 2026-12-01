# F. フロントエンド チームモジュール（TSTE / DFI / TCI）要求仕様（コードからの逆生成）

- 対象: `apps/web/features/{tste,dfi,tci}`, `apps/web/app/{tste,dfi,tci}`, `apps/web/app/api/{tste,dfi,tci}`, `apps/web/lib/api/{tste,dfi,tci}.ts`, `apps/web/lib/server/{api-proxy,identity-forward,tste-proxy,dfi-proxy,tci-proxy}.ts`
- 表記: 出典パスの `W/` は `apps/web/` の略。行番号は当該ファイル内の行。
- 方針: コードから読み取れる事実のみ。推測は末尾「コードから読み取れない／曖昧な点」に分離した。
- 3モジュールの共通前提: すべて「Shadow Mode（実配置・実システムへの書込みなし）」「合成/架空データ」を画面に明示する。個人スコア・順位・星評価は画面に出さない（テスト `W/tests/*` で禁止語を検査）。

---

## 0. 画面インベントリ

| ルート | 目的 | 主コンポーネント | 呼び出すAPI（ブラウザ→Next プロキシ） |
|---|---|---|---|
| `/tste` | ロール別の既定画面へリダイレクト | `W/app/tste/page.tsx` | なし（sessionStorage のロールのみ） |
| `/tste/scenarios` (`?run=`) | チーム設計シナリオ生成・比較・手動編集・条件変更・支援依頼 | `ScenarioStudio` | GET `/api/tste/datasets`, POST `/datasets/{id}/scenarios`, GET `/scenarios/{runId}`, POST `/scenarios/{runId}/recompute`, POST `/scenarios/{runId}/evaluate-team`, GET/POST `/scenarios/{runId}/support-requests`, GET `/scenarios/{runId}/capability-graph`, GET `.../capability-graph/complements`, GET `/capability-graph/diff`, GET `/features` |
| `/tste/replanning` | 再計画（What-if）: 変更イベントの影響を見る | `ReplanningStudio` | GET datasets, GET `/datasets/{id}/overview`, POST scenarios(seed=0), POST `/scenarios/{runId}/recompute`, GET `/scenarios/{runId}`（能力差分用） |
| `/tste/decisions` (`?run=&scenario=&kind=`) | 決裁（Decision Log）記録・確認 | `DecisionWorkspace` | GET `/scenarios/{runId}`, GET/POST `/scenarios/{runId}/decisions`, POST `/decisions/{id}/confirmations` |
| `/tste/projects` | 案件・Role条件の閲覧/編集/エクスポート/要求能力マップ | `ProjectStudio` | GET datasets, GET overview, PUT `/datasets/{id}/roles/{roleId}`, GET `/datasets/{id}/export?format=` |
| `/tste/overview` | Executive Overview（KPI集計） | `KpiOverview` | GET datasets, GET `/datasets/{id}/kpi` |
| `/tste/me` | メンバー本人の希望・支援登録・依頼回答・関与推薦・操作履歴 | `MyPage` | GET datasets, GET `/me/profile`, PUT `/me/preferences`, POST `/me/preferences/revoke`, POST `/me/support-offers`, POST `/me/support-offers/{id}/revoke`, GET `/me/support-requests`, POST `/me/support-requests/{id}/answer`, GET `/me/decisions`, GET `/me/activity?limit=30`, POST `/decisions/{id}/confirmations` |
| `/tste/audit` | 監査ログ閲覧（admin） | `AuditView` | GET `/api/tste/audit?limit=100` |
| `/dfi` | 判断の依頼と記録（Decision Flow Intelligence） | `DfiWorkspace`（+`NewRequestForm`,`RequestDetail`） | GET `/api/dfi/features`, GET/POST `/requests`, GET `/requests/{id}`, GET `/requests/{id}/history`, POST `/requests/{id}/{submit,withdraw,cancel,resubmit,request-info,record-agreement,record-decline,escalate}`, GET `/sources`, GET `/tasks`, GET `/analytics`, GET `/audit?limit=100` |
| `/tci` | チームの文脈（案件ブリーフ・役立つ資料・反応） | `TciWorkspace` | GET `/api/tci/features`, GET `/me/projects`, GET `/projects/{id}/brief`, GET `/projects/{id}/recommendations`, GET `/recommendations/{id}/explanation`, GET `/projects/{id}/feedback`, PUT/DELETE `/recommendations/{id}/feedback`, DELETE `/me/feedback`, GET/PUT `/me/settings` |

注: `/dfi`・`/tci` へのリンクは `W/features/shared/app-rail.tsx` に存在せず（grep 結果なし）、URL直打ちで到達する。`/tste/*` は AppRail の「チーム設計」から `/tste/scenarios` へ。

---

## 1. 共通基盤（プロキシ・認証・フィーチャーフラグ・エラー）

### 1.1 プロキシ共通（`W/lib/server/api-proxy.ts`）

- WEBM-001 [API] ブラウザからのAPI呼び出しは Next の Route Handler（`/api/tste/*`, `/api/dfi/*`, `/api/tci/*`）を経由し、バックエンド `${NETWORK_COMPASS_API_INTERNAL_URL ?? "http://127.0.0.1:8000"}`（末尾スラッシュ除去）の `/api/v1/{tste|dfi|tci}/...` に転送しなければならない。 出典 `W/lib/server/api-proxy.ts:3-13`, `W/app/api/dfi/[...path]/route.ts:35`, `W/app/api/tci/[...path]/route.ts:34`, `W/app/api/tste/[...path]/route.ts:25`
- WEBM-002 [非機能] 転送リクエストは `cache: "no-store"`、`Accept: application/json` を付与し、ボディがある場合は `Content-Type: application/json` を付与しなければならない。 出典 `api-proxy.ts:13-21`
- WEBM-003 [API] 全 Route Handler は `export const dynamic = "force-dynamic"` で動的評価でなければならない。 出典 各 `route.ts:5` 付近（例 `W/app/api/tci/[...path]/route.ts:5`）
- WEBM-004 [API] 応答は常に `content-type: application/json` で返し、上流ステータスを保持しなければならない。ただし 204/205/304 の場合は本文を `null`（空文字も不可）にしなければならない。 出典 `api-proxy.ts:22-28`
- WEBM-005 [エラー処理] 上流に接続できない場合は HTTP 502 とし、本文を `{error:{code:"NETWORK_UNAVAILABLE", message:"Network service is temporarily unavailable.", requestId:"req_<UUID のハイフン除去>"}}` としなければならない。 出典 `api-proxy.ts:29-39`
- WEBM-006 [制約・不変条件] パスのセグメントは `encodeURIComponent` で再エンコードし、許可パターンは `[\w-]+` に限定して、パス・トラバーサル（例 `projects/../audit`）をブラウザから到達不能にしなければならない。 出典 `W/app/api/tci/[...path]/route.ts:13-20,34`, `W/app/api/dfi/[...path]/route.ts:14-19`, `W/app/api/tste/[...path]/route.ts:9-13`

### 1.2 認証モードとオリジン検査（`W/lib/server/identity-forward.ts`）

- WEBM-007 [権限] 認証モードは環境変数 `NETWORK_COMPASS_{TSTE|DFI|TCI}_AUTH` を trim・小文字化し、値が `oidc` のときだけ oidc、それ以外はすべて demo としなければならない（モジュールごとに独立）。 出典 `identity-forward.ts:13-21`
- WEBM-008 [権限] oidc モードでは、Cookie `nc_session` の値が「base64url 3セグメント（`/^[\w-]+\.[\w-]+\.[\w-]+$/`）」のときだけ `Authorization: Bearer <token>` を付けて転送し、それ以外は付与しない。ブラウザが送った識別ヘッダのうち `x-<ctx>-role` のみ転送し、`x-<ctx>-actor` は転送してはならない。 出典 `identity-forward.ts:10,23-34,70-76`
- WEBM-009 [権限] demo モードでは `x-<ctx>-role` と `x-<ctx>-actor` をそのまま転送する。ただし `NODE_ENV === "production"` の demo モードは識別ヘッダを一切転送せず、HTTP 401 `{error:{code:"AUTH_NOT_CONFIGURED"}}` で拒否しなければならない。 出典 `identity-forward.ts:77-90`, `tste-proxy.ts:21-22`, `dfi-proxy.ts:21-22`, `tci-proxy.ts:17-18`
- WEBM-010 [権限][API] 状態変更メソッド（GET/HEAD/OPTIONS 以外）は、`Origin` ヘッダが「リクエストURLのオリジン」または `NETWORK_COMPASS_ALLOWED_ORIGINS`（カンマ区切り）に含まれる場合のみ許可し、Origin 欠落・不一致は HTTP 403 `{error:{code:"ORIGIN_NOT_ALLOWED"}}` としなければならない。この検査は識別ヘッダ処理より前に行う。 出典 `identity-forward.ts:11,36-56`, `tci-proxy.ts:14-16`
- WEBM-011 [プライバシー] ログアウト用のセッションクッキー消去は `nc_session=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0`（本番は `; Secure` 追加）としなければならない。 出典 `identity-forward.ts:92-97`

### 1.3 フィーチャーフラグ

- WEBM-012 [機能] `GET /api/tste/features` は `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH` が（trim・小文字化して）`1/true/yes/on` のとき `{capabilityGraph:true}` を返さなければならない。 出典 `W/app/api/tste/features/route.ts:7-13`
- WEBM-013 [機能] `GET /api/dfi/features` は `{dfi, analytics}` を返し、`dfi` は `NETWORK_COMPASS_DFI`、`analytics` は `dfi` が真かつ `NETWORK_COMPASS_DFI_ANALYTICS` が真のときのみ真でなければならない（分析は本体なしでは無意味）。 出典 `W/app/api/dfi/features/route.ts:7-19`
- WEBM-014 [機能] `GET /api/tci/features` は `NETWORK_COMPASS_TCI` が `1/true/yes/on` のとき `{tci:true}` を返さなければならない。 出典 `W/app/api/tci/features/route.ts:7-14`
- WEBM-015 [エラー処理] フラグ取得が失敗（非2xx/例外）した場合、クライアントは全機能オフとして扱わなければならない（`capabilityGraph:false` / `{dfi:false,analytics:false}` / `{tci:false}`）。値が厳密に `true` でない場合もオフ。 出典 `W/lib/api/tste.ts:1001-1012`, `W/lib/api/dfi.ts:280-291`, `W/lib/api/tci.ts:230-241`
- WEBM-016 [機能] フラグ結果は `staleTime: Infinity` でキャッシュし（TSTE `use-features.ts:10`, DFI `dfi-workspace.tsx:325`, TCI `tci-workspace.tsx:564`）、TSTE はフラグが判明するまでは能力グラフ系の追加セクションを表示してはならない。 出典 `W/features/tste/use-features.ts:5-13`
- WEBM-017 [UI] フラグはAPI側の同名スイッチと同時に設定する前提で、画面は「この環境で有効でないもの」を表示してはならない。 出典 `W/app/api/tci/features/route.ts:5-6`, `W/app/api/dfi/features/route.ts:5-6`

### 1.4 プロキシ許可リスト

- WEBM-018 [API][制約・不変条件] TSTE 汎用プロキシ `/api/tste/[...path]` は次のパスのみ転送し、それ以外は 404 `{error:{code:"NOT_FOUND"}}` を返さなければならない: `me/(profile|activity|decisions|support-requests|preferences|preferences/revoke)`, `me/support-offers` および `me/support-offers/{id}` と `me/support-offers/{id}/revoke`, `me/support-requests/{id}/answer`, `scenarios/{id}/support-requests`, `datasets/{id}/roles/{id}`。メソッドでは絞らず（GET/POST/PUT をエクスポート）、パスのみで判定する。 出典 `W/app/api/tste/[...path]/route.ts:7-14,22-24,38-40`
- WEBM-019 [API] TSTE の専用ルートは次のみ: `GET datasets`, `GET datasets/{id}/overview`, `GET datasets/{id}/kpi`, `POST datasets/{id}/scenarios`, `GET datasets/{id}/export`, `GET scenarios/{runId}`, `POST scenarios/{runId}/recompute`, `POST scenarios/{runId}/evaluate-team`, `GET/POST scenarios/{runId}/decisions`, `GET scenarios/{runId}/capability-graph`, `GET scenarios/{runId}/capability-graph/complements`, `GET capability-graph/diff`, `POST decisions/{id}/confirmations`, `GET audit`, `GET features`。 出典 `W/app/api/tste/**/route.ts`
- WEBM-020 [API] `GET /api/tste/audit` は `limit` クエリ（既定 "100"）のみを転送しなければならない。 出典 `W/app/api/tste/audit/route.ts:5-7`
- WEBM-021 [API] DFI プロキシは次の「メソッド+パス」だけを許可し、それ以外は 404 としなければならない: GET `requests`/`sources`/`tasks`/`analytics`/`audit`/`requests/{id}`/`requests/{id}/history`、POST `requests`、POST `requests/{id}/(submit|withdraw|cancel|resubmit|request-info|record-agreement|record-decline|escalate)`。非GETは `Content-Type: application/json` でボディを転送する。 出典 `W/app/api/dfi/[...path]/route.ts:7-46`
- WEBM-022 [API][制約・不変条件] TCI プロキシは次の「メソッド+パス」だけを許可しなければならない: GET `me/projects`, `projects/{id}/brief`, `projects/{id}/recommendations`, `recommendations/{id}/explanation`, `projects/{id}/feedback`, `me/settings`、PUT `recommendations/{id}/feedback`, `me/settings`、DELETE `recommendations/{id}/feedback`, `me/feedback`。TCI の監査（`audit`）はブラウザから到達不能でなければならない。DELETE はボディなし、PUT は JSON ボディを転送する。 出典 `W/app/api/tci/[...path]/route.ts:7-46`
- WEBM-023 [API] エクスポート `GET /api/tste/datasets/{id}/export` は `format` が `json|roles_csv|evidence_csv`（既定 json）以外のとき 400 `{error:{code:"TSTE_EXPORT_FORMAT_INVALID"}}` とし、応答の `content-type` と `content-disposition` のみを引き継ぎ、本文はそのまま返さなければならない。接続失敗は 502 `NETWORK_UNAVAILABLE`。 出典 `W/app/api/tste/datasets/[datasetId]/export/route.ts:8-34`

### 1.5 クライアントの識別（デモ用自己申告）

- WEBM-024 [権限][データ] TSTE のロールは sessionStorage キー `tste-role`（値: pl/staffing/member/tno_hr/admin）、操作者は `tste-actor` に保持し、変更時にイベント `tste-role-change` を発火しなければならない。未設定・不正値の既定ロールは `pl`。 出典 `W/lib/api/tste.ts:494-549`
- WEBM-025 [API] TSTE の各リクエストには `X-TSTE-Role: <role>` を付け、操作者が空でない場合のみ `X-TSTE-Actor` を付けなければならない。 出典 `tste.ts:551-556`
- WEBM-026 [権限][データ] DFI のロールは sessionStorage `dfi-role`（member/pl/peer_reviewer/sponsor/admin、既定 member）、操作者は `dfi-actor`、イベント `dfi-identity-change`。操作者が未設定の場合の既定は `demo-<role>`（`_` は `-` に置換、例 `demo-peer-reviewer`）。リクエストには常に `X-DFI-Actor` と `X-DFI-Role` を付ける。 出典 `W/lib/api/dfi.ts:128-195`
- WEBM-027 [権限][データ] TCI の操作者は sessionStorage `tci-actor`（既定 `member-demo-01`、空白のみは既定扱い）、イベント `tci-identity-change`。リクエストには `X-TCI-Actor: <actor>` と固定の `X-TCI-Role: member` を付けなければならない。デモ操作者は member-demo-01〜04（ラベル「メンバー 0N（デモ）」）。 出典 `W/lib/api/tci.ts:117-158`
- WEBM-028 [エラー処理] sessionStorage が使えない環境では例外を握りつぶして既定値で動作し、`storage` イベントも購読して他タブの変更に追随しなければならない。 出典 `tste.ts:513-549`, `dfi.ts:149-191`, `tci.ts:128-154`
- WEBM-029 [UI] デモ識別の注意書きとして、DFI/TCI は「デモ用の自己申告です。本人確認は未決定（ADR-016）のため、実データでは使えません。」を表示しなければならない。TSTE は「デモ用の切替です。実運用では SSO のロールを使います（MVP2）。」を表示する。 出典 `W/features/dfi/identity-switch.tsx:70-72`, `W/features/tci/tci-workspace.tsx:73-75`, `W/features/tste/tste-nav.tsx:108-110`

### 1.6 エラー文言の対応表（サーバ詳細は表示しない）

- WEBM-030 [エラー処理] TSTE のエラー文言は次のとおり: HTTP 403 →「このロールには、この操作は許可されていません。」／コード `TSTE_DECISION_BLOCKED` →「必須条件を満たさない構成のため、推薦として記録できません。」／HTTP 422 →「入力内容を確認してください。」／コード `TSTE_AUTH_NOT_CONFIGURED` →「この環境では本人確認がまだ設定されていないため、チーム設計は使えません。」／HTTP 401 →「ロールが指定されていません。」／その他は呼出し側の fallback。判定順は 403→DECISION_BLOCKED→422→AUTH_NOT_CONFIGURED→401。 出典 `tste.ts:570-584`
- WEBM-031 [エラー処理] DFI のエラー文言は: コード `DFI_ACTOR_NOT_PERMITTED` →「この依頼は、あなたの立場では審査できません。」／`DFI_AUTHORITY_NOT_FOUND` →「次の担当が登録されていないため、エスカレーションできません。依頼は審査待ちのままです。」／`DFI_INVALID_TRANSITION` →「いまの状態では、この操作はできません。」／`DFI_REQUEST_REVISED` →「依頼が更新されました。最新の内容を見直してから、もう一度操作してください。」／`DFI_SOURCE_NOT_AVAILABLE` →「選んだ出典は使えません。選び直してください。」／`DFI_AUTH_NOT_CONFIGURED` →「この環境では本人確認がまだ設定されていないため、判断フローは使えません。」／404 →「その依頼は見つかりませんでした。」／403 →「このロールには、この操作は許可されていません。」／422 →「入力内容を確認してください。」／401 →「ロールと操作者IDを指定してください。」。 出典 `dfi.ts:210-236`
- WEBM-032 [エラー処理] TCI のエラー文言は: `TCI_AUTH_NOT_CONFIGURED` →「この環境では本人確認がまだ設定されていないため、チームの文脈は使えません。」／404 →「見つかりませんでした。」／403 →「このロールには、この操作は許可されていません。」／401 →「操作者IDを指定してください。」。 出典 `tci.ts:174-185`
- WEBM-033 [エラー処理] APIエラーは本文の `error.code` のみ読み取り（JSON でなければ null）、`XxxApiError(status, code)` として投げ、メッセージ本文を画面に出してはならない。 出典 `tste.ts:558-595`, `dfi.ts:199-247`, `tci.ts:162-196`

---

## 2. TSTE（チーム設計）

### 2.1 共通UI（ナビ・ロール切替・バッジ）

- WEBM-034 [機能] `/tste` はロールに応じた既定画面へ `router.replace` しなければならない。ロール別の先頭画面: admin→`/tste/audit`、member→`/tste/me`、pl/staffing→`/tste/scenarios`、tno_hr→`/tste/projects`。SSR時の既定は `pl`。 出典 `W/app/tste/page.tsx:14-25`, `W/features/tste/tste-nav.tsx:28-49`
- WEBM-035 [権限][UI] 画面アクセス（サーバ権限の写し・最小権限）は次のとおり表示制御しなければならない: admin=[audit]、member=[me]、pl=staffing=[scenarios, replanning, decisions, projects, overview]、tno_hr=[projects, overview]。サブナビ（`aria-label="チーム設計の画面"`）には許可画面のみ表示し、現在画面に `aria-current="page"`。 出典 `tste-nav.tsx:15-34,115-135`
- WEBM-036 [権限][UI] 現在のロールで使えない画面を開いた場合、「『<画面名>』は、いまのロール（<ロール名>）では使えません。」と「このロールで使える画面へ」リンク（`homeFor`）を `role="note"` で表示しなければならない。 出典 `tste-nav.tsx:137-143`
- WEBM-037 [権限] `useCanUse(screen)` が偽の画面（scenarios/replanning/projects/overview）は、サーバへデータ取得クエリを発行してはならない（`enabled: allowed`）。 出典 `scenario-studio.tsx:82,90-91,104`, `replanning-studio.tsx:93-96,100-101`, `project-studio.tsx:122-124`, `kpi-overview.tsx:66-68,73-74`
- WEBM-038 [UI] 全TSTE画面のヘッダーに kicker（例 `TEAM DESIGN · 05 TEAM SCENARIO STUDIO`）、h1、サブナビ、ロール切替、バッジを置かなければならない。kicker/見出し: scenarios「05 TEAM SCENARIO STUDIO／チーム設計シナリオ」、replanning「06 DYNAMIC REPLANNING／再計画（What-if）」、decisions「07 DECISION WORKSPACE／決裁（Decision Log）」、projects「02 PROJECT & ROLE STUDIO／案件と Role の条件」、overview「11 EXECUTIVE OVERVIEW／Executive Overview」、me「08 MY CAREER / PREFERENCES／自分の希望と公開設定」、audit「10 GOVERNANCE / AUDIT／監査ログ」。 出典 各 `W/features/tste/*.tsx` header（例 `scenario-studio.tsx:205-206`）
- WEBM-039 [UI][制約・不変条件] Shadow Mode バッジを全TSTE画面に表示しなければならない。文言: scenarios/replanning/decisions/overview は「Shadow Mode（実配置への書き込みなし）」、projects/me/audit は「Shadow Mode」。 出典 `scenario-studio.tsx:210-212`, `replanning-studio.tsx:216-218`, `decision-workspace.tsx:148-150`, `kpi-overview.tsx:92-94`, `project-studio.tsx:160`, `my-page.tsx:454`, `audit-view.tsx:29`
- WEBM-040 [UI][制約・不変条件] 「架空データ」バッジを replanning/decisions/projects/overview/me で常時表示し、scenarios では選択中データセットの `isFictitious` が真のときのみ表示しなければならない。audit には表示しない。 出典 `scenario-studio.tsx:213-215`, `replanning-studio.tsx:219`, `decision-workspace.tsx:151`, `project-studio.tsx:161`, `kpi-overview.tsx:95`, `my-page.tsx:455`
- WEBM-041 [権限][UI] ロール切替UI（`role="group"`, aria-label「ロールの切替（デモ用）」）は、ロール `<select aria-label="表示ロール">`（管理者/メンバー本人/PL/Staffing/T&O / HR）と、操作者ID入力（aria-label「操作者ID」、maxLength 64、pattern `[A-Za-z0-9_.:@\-]*`、placeholder「例: p-c（任意・仮名）」）を持たなければならない。 出典 `tste-nav.tsx:73-107`, `tste.ts:494-502`
- WEBM-042 [機能] ロール変更時、および操作者ID欄の blur 時に値が保存済みと異なる場合、`setTsteIdentity` 後に `window.location.reload()` で全画面状態を初期化しなければならない（ロール依存データが残らないため）。ロール変更時の操作者IDは現在表示値を引き継ぐ。 出典 `tste-nav.tsx:67-71,83,98-101`
- WEBM-043 [UI][アクセシビリティ] 状態は「記号（glyph）＋文言＋色」の3要素で伝え、色のみで伝えてはならない（NFR-10）。記号は `aria-hidden`。 出典 `W/features/tste/status-badge.tsx:3-19`
- WEBM-044 [アクセシビリティ] すべての表は `<caption class="sr-only">`（読み上げ用）と `th scope="col|row"` を持たなければならない。 出典 例 `team-table.tsx:22-30`, `audit-view.tsx:51-60`
- WEBM-045 [データ] 画面上の人は仮名（pseudonym）で表示し、ID→名称解決は `buildLookup` で行う（未解決はIDそのまま、未設定は「—」）。 出典 `W/features/tste/lookup.ts:11-21`

### 2.2 ラベル・語彙（`W/features/tste/labels.ts`）

- WEBM-046 [UI] シナリオ目的の表示名/ヒントは: balanced「Balanced」稼働の偏りと拠点間の依存を抑える／delivery「Delivery」必須 Role の充足と検証済み Evidence を優先／growth「Growth」公開された Stretch 希望をレビュー付きで組み込む／opportunity「Opportunity」チーム外の Expert の支援や再利用できる資産を取り込む／realign「Re:Align（配置変更なし）」人員は今のまま、役割・完了条件・レビュー・決定の記録を見直す／resilience「Resilience」Role ごとに副担当を置き、欠員時に引き継げるようにする。複数目的が同一構成の案は「A + B」で連結表示する。 出典 `labels.ts:13-33`
- WEBM-047 [制約・不変条件][UI] 実行可否ラベルは4値でなければならない: `feasible`「実行可能（全条件が確認済み）」、`feasible_with_confirmations`「確認待ちあり（実行前に確認が必要）」、`awaiting_approval`「承認待ち（実行不可）」、`infeasible`「実行不可（必須条件の違反）」。全条件確認済みの場合のみ「実行可能」と呼べる。 出典 `labels.ts:35-41`
- WEBM-048 [UI] 制約状態は failed「必須違反」✕/violation、passed「充足」✓/ok、pending_confirmation「確認待ち」◌/pending、requires_approval「承認待ち」⚑/approval。スキル充足は below_required「水準未満」、met「充足」、not_assigned「未配置」、supported_stretch「支援付き Stretch」、unconfirmed「未確認」。Evidence水準は L1〜L5、unknown は「未確認」。 出典 `labels.ts:49-75`
- WEBM-049 [UI] 理由コードの表示名: INFEASIBLE_HARD_CONSTRAINT「必須条件を満たす組合せがない」, INSUFFICIENT_EVIDENCE「必須能力の証拠が不足・未確認」, MENTOR_UNAVAILABLE「必要な支援者が確保できない」, NETWORK_ACCESS_DENIED「Expert の支援が公開範囲外・撤回済み」, ASSET_NOT_PERMITTED「再利用が許可されていない資産がある」, NO_BASELINE_TEAM「人員を変えない案の基準となる現行チームがない」, NO_CONSENTED_PREFERENCE「本人が希望を公開していない」, SOLVER_TIMEOUT「探索が時間内に完了していない」, SUPPORT_ACCEPTANCE_PENDING「Expert の承諾待ち」。未知コードはコードそのまま。 出典 `labels.ts:83-97`
- WEBM-050 [UI][制約・不変条件] `INFEASIBLE_HARD_CONSTRAINT` の理由注記は、ステータスが `failed` のときだけ表示し、承認待ち・確認待ちには表示してはならない（失敗に見えないため）。 出典 `labels.ts:99-111`
- WEBM-051 [UI] 指標値の整形: 比率指標（critical_role_coverage, peak_utilization, verified_skill_coverage）は四捨五入の百分率、その他は数値そのまま、null は「—」。日時は `YYYY-MM-DD HH:mm`（ローカル時刻、解釈不能はそのまま）。期間は「start 〜 end」。 出典 `labels.ts:113-148,244-249`
- WEBM-052 [UI] 再計画イベントの表示名は10種: member_unavailable「メンバーが不在になった」, demand_surge「顧客の要求が増えた（Role の条件が増える）」, location_change「勤務地が変わった」, stretch_wish「本人が Stretch 希望を公開した」, coordination_issue「拠点間で認識相違が起きている（人は変えない）」, reviewer_unavailable「レビュー担当がレビューできなくなった」, synchronous_window「同期できる時間帯が変わった」, skill_evidence_stale「スキルの根拠が期限切れになった（再確認が必要）」, mentor_pending「支援者の承諾が保留に戻った」, asset_reuse_permission_missing「資産の再利用許可が確認できなくなった」。 出典 `labels.ts:150-161`
- WEBM-053 [UI] 決裁種別は recommend「推薦」/hold「保留」/reject「却下」/request_change「条件変更の依頼」。決裁状態は agreed_on_record「記録上の合意（配置の確定ではありません）」/awaiting_confirmations「確認待ち」/declined「差し戻し（辞退あり）」/recorded「記録済み」。確認スロット状態は confirmed「確認済み」✓, declined「辞退」✕, pending「確認待ち」◌。 出典 `labels.ts:170-188`
- WEBM-054 [UI] スロット表示名は、`pl`→「PL」、`staffing`→「Staffing」、それ以外（`member:<id>`）→「本人: <仮名>」でなければならない。 出典 `labels.ts:190-197`
- WEBM-055 [UI] 監査アクション表示名: answer_support「支援依頼への回答」, confirm_decision「決裁の確認」, edit_role_card「Role 条件の編集」, export_data「データの書き出し」, manage_identity_links「ログインと本人の結び付きの管理（データ所有者）」, manage_own_inputs「自分の希望・支援の管理」, record_decision「決裁の記録」, request_support「支援の依頼」, run_scenarios「シナリオの生成・再計算」, view_audit「監査ログの閲覧」, view_datasets「データセットの閲覧」, view_decisions「決裁履歴の閲覧」, view_kpi「Executive Overview の閲覧」, view_project「案件・Role の閲覧」, view_run「シナリオ結果の閲覧」, view_support_requests「支援依頼の閲覧」。 出典 `labels.ts:199-216`
- WEBM-056 [プライバシー][UI] 本人向け操作履歴の文言は、監査 `detail` の構造化コードから生成する: answer:accept「支援の依頼を承諾」, answer:decline「支援の依頼を辞退」, create_offer「支援を登録」, revoke_offer「支援を撤回」, revoke_preference「希望の公開を撤回」, save_preference「希望を保存」, update_offer「支援の内容を変更」, view_activity「自分の操作の履歴を表示」, view_my_decisions「自分が関わる推薦を表示」, view_profile「自分の情報を表示」, view_requests「自分宛ての依頼を表示」。未知コードは `action` のラベル、さらに無ければ action 文字列。 出典 `labels.ts:218-242`
- WEBM-057 [UI][制約・不変条件] 介入（Intervention）の状態は、confirmed「確認済み」✓、pending_acceptance「承諾待ち（確定扱いにしない）」、pending_approval「利用の承認・確認待ち（確定扱いにしない）」、proposed「提案（チームの合意が必要）」でなければならない。種別表示名8種（レビュー担当の指定/決定の記録/完了条件（DoD）/Agent による下書き支援/既存資産の再利用/支援者によるレビュー/レビューの頻度/同期の時間）。 出典 `labels.ts:251-282`
- WEBM-058 [UI] 期待効果の指標名（調整の待ち時間/重複作業の工数/レビュー担当の時間負担/レビュー待ちの時間/手戻りの工数/スキル不足によるリスク）と方向（改善する見込み/変化なし/不明/増える見込み）を表示する。 出典 `labels.ts:284-298`

### 2.3 シナリオ画面 `/tste/scenarios`

- WEBM-059 [機能] データセット一覧（`GET /api/tste/datasets`）から `<select>`（ラベル「データセット」）を表示し、未選択時は `?run=` で開いた run のデータセット、なければ先頭データセットを選択しなければならない。 出典 `scenario-studio.tsx:86-101,219-232`
- WEBM-060 [機能] `?run=<runId>` が指定され、かつデータセットを手動で変えていない・seed再計算していない場合は、新規生成せず `GET /scenarios/{runId}` の保存済み run を表示しなければならない（`staleTime: Infinity`）。それ以外は `POST /datasets/{id}/scenarios` に `{seed}` を送って run を生成する。 出典 `scenario-studio.tsx:83-95,103-111`
- WEBM-061 [機能] seed 入力（数値、初期値 0）で「再計算」を押すと、`Number.parseInt` 結果が有限かつ 0 以上のときそのseed、それ以外は 0 として新規 run を生成し、条件変更結果・`?run=` パラメータ固定を解除し、入力欄をその値に正規化しなければならない。 出典 `scenario-studio.tsx:67-70,169-177,490-504`
- WEBM-062 [機能] 条件変更（再計算）の結果が存在するときは、元 run ではなくその `after` run を表示対象とし、アクティブ案・比較選択を初期化しなければならない。 出典 `scenario-studio.tsx:112,121-129`
- WEBM-063 [UI] 案件コンテキスト領域に、案件名・期間・案件の成果・データ時点（`summary.asOf` または `metadata.asOf`）・必須条件の件数「充足 n／確認待ち n／承認待ち n／違反 n」を表示しなければならない（件数は現在の案から。無ければ「—」）。 出典 `scenario-studio.tsx:233-259`
- WEBM-064 [エラー処理] データセット取得・run取得・再計算のいずれかが失敗した場合、`role="alert"` で `tsteErrorText(..., "読み込みに失敗しました。時間をおいて再度お試しください。")` を表示しなければならない。 出典 `scenario-studio.tsx:263-276`
- WEBM-065 [UI] 読み込み/探索/再計算中は `role="status"` で「シナリオを探索しています…」を表示しなければならない。 出典 `scenario-studio.tsx:277-284`
- WEBM-066 [UI] 案の切替はタブ（`role="tablist"`, aria-label「シナリオの切り替え」、各 `role="tab"`、`aria-selected`、`aria-controls="tste-scenario-panel"`）で行い、タブ名は目的ラベル＋scenarioId。既定のアクティブ案は先頭。パネルは `role="tabpanel"`。 出典 `scenario-studio.tsx:341-367`
- WEBM-067 [UI] アクティブ案には、目的ヒント（複数目的は " / " 連結）、複数目的の場合「<目的> は同じ構成になったため、1つの案にまとめています。」を表示しなければならない。 出典 `scenario-studio.tsx:368-376`
- WEBM-068 [UI][制約・不変条件] 案が `provisional` の場合、`role="status"` で「暫定案: 探索が時間内に完了していません。最適性は保証されません。」を表示しなければならない。 出典 `scenario-studio.tsx:377-382`
- WEBM-069 [UI] チーム構成表（TeamTable）は、列「Role／担当／Evidence（要求水準に対する確認状況）／支援・レビュー」で、Role名＋「Nh/週」＋「・必須/・任意」、担当（仮名・現職ロール、Stretch は「Stretch（レビュー付き）」タグ、無ければ「未配置」または「未配置（任意 Role）」）、スキルごとに要求水準・検証済み水準（あれば）・「参考」（soft）とステータスバッジ、支援は Expert仮名・種別・「h/週」・「承諾済み」/「承諾待ち」タグを表示しなければならない。 出典 `team-table.tsx:20-119`
- WEBM-070 [UI][制約・不変条件] 必須条件パネルは、実行可否ラベル（`role="status"`）、件数4種、未解決（passed以外）制約の一覧（Role名: メッセージ＋理由注記＋「対応案」折りたたみ）を表示し、未解決が無ければ「未解決の条件はありません。」を表示しなければならない。実行可否の色調は feasible=ok/infeasible=violation/その他=pending。 出典 `constraint-panel.tsx:6-65`
- WEBM-071 [UI] 説明パネル「この案が選ばれた理由と前提」は、選ばれた理由／得られること／トレードオフ／他の案との違い（見送り側の見方）／未確認・不確実な点の各ブロック（空は非表示）と、「根拠: <refs または —>／データ時点 <日付>」を表示しなければならない。 出典 `explanation-panel.tsx:3-31`
- WEBM-072 [UI] 目的別指標パネルは「案ごとの目的別の値です。人物の評価ではなく、統合スコアも算出しません。」を明示し、11指標（必須Role充足%、検証済みスキル充足率%、確認待ち・承認待ち件、ピーク稼働率%（100%超は「空きを超過」注記・メーターは100%で頭打ち）、兼務人数、Stretch の Role（公開された希望n件注記）、支援工数「確定 x / 承諾待ち y」（注記「承諾待ちは確定に含めない」）、拠点をまたぐ依存、拠点数、最短のコアタイム重複（null は「—（1人のみ）」））を表示しなければならない。統合スコアを算出・表示してはならない。 出典 `tradeoff-panel.tsx:11-76`
- WEBM-073 [UI] 右カラムに「探索の範囲と再現性」を表示し、探索チーム候補数・ノード数、探索の完了（`exhausted` なら「全探索」、否なら「範囲限定（最適性は保証されません）」）、Snapshot（hash先頭12文字）と seed、rules/search バージョンを表示しなければならない。 出典 `scenario-studio.tsx:405-442`
- WEBM-074 [UI] 生成できなかった目的（`unavailablePurposes`）があれば、目的名・理由ラベル・詳細・「安全な代替策」折りたたみを表示しなければならない。案の生成自体に失敗（`failure`）した場合は「案を生成できませんでした」パネルに、理由ラベル・コード・詳細・条件を満たす候補がいない Role 名・「安全な代替策」を表示する。 出典 `scenario-studio.tsx:306-334`, `failure-panel.tsx:12-35`
- WEBM-075 [UI] 支援関係パネルは、案の `supportPlan` を Role↔Expert（仮名・種別・h/週）として並べ、承諾済み=「承諾済み」、それ以外「承諾待ち（確定工数に含めない）」（線種で区別）、無ければ「この案で想定する Expert の支援はありません。」。注記「本人が支援可能と申告した Expert のみを表示します。この画面は人間関係のデータを使っていません。」を表示しなければならない。 出典 `support-panel.tsx:5-50`
- WEBM-076 [UI] 拡張パネル（Opportunity/Resilience）は、`opportunity`/`resilience` のある案のみ表示し、チーム外Expertの支援件数・再利用資産件数（注記「承諾や承認を得るまでは、確定した支援には数えません」）、副担当を置ける Role %・副担当のいない必須 Role 件・1人が担う Role の最大数、副担当一覧（無ければ「副担当を置ける Role はありません。」）と「副担当は平常時の稼働には数えません。本人と関係者の合意が取れるまでは案にすぎず、決裁の確認の対象にもなっていません。」を表示しなければならない。 出典 `extended-panel.tsx:5-51`
- WEBM-077 [UI][制約・不変条件] 見直し（Re:Align等）パネル「見直す内容（人員は変更しません）」は介入が1件以上あるときだけ表示し、種別・要約・理由・対象Role・週時間・状態バッジ、再利用不許可資産の件数のみ（「名称や内容は表示しません」）、期待される変化（方向のみ。「効果は検証前の仮説で、数値は示していません。」）を表示しなければならない。 出典 `interventions-panel.tsx:12-65`
- WEBM-078 [UI] 運営改善案パネルは、`operatingImprovement` があり、かつアクティブ案に介入が無い場合のみ表示し、注記・現行担当一覧・拠点数/拠点またぎ依存/最短コアタイム重複・改善アクション（なければ「提案できる運営上の改善はありません。」）を表示しなければならない。見出し「現行チームの運営改善案（人員は変更しません）」。 出典 `scenario-studio.tsx:469-475`, `operating-panel.tsx:4-43`
- WEBM-079 [機能] 案の比較: 「この案を比較」ボタンで比較対象に追加/「比較から外す」で解除し、最大 3 案（`MAX_COMPARE=3`）を超える追加は無視しなければならない。2案未満の間は「『この案を比較』で2案以上（最大3案）を選ぶと、構成と指標の違いを並べて確認できます。」を表示する。 出典 `scenario-studio.tsx:51,179-186,481-489`, `compare-panel.tsx:17-26`
- WEBM-080 [UI][アクセシビリティ] 比較表は、判定（実行可否）、各Roleの担当仮名、指標行を案ごとに並べ、値が案により異なる行は `tste-differs` で色付けし、同時にスクリーンリーダー向け `sr-only`「（案により異なる）」を付けなければならない。注記「色付きの行は、案によって値が異なる項目です。」 出典 `compare-panel.tsx:52-95`
- WEBM-081 [機能] 前回との差分パネル（DiffPanel）は条件変更で再計算した結果があるときに表示し、目的ごとの状態（変化なし/変わった/新しく生成された/生成できなくなった）、案ID の前後、Role担当の移動（前→後）、指標差分（前→後）を表示しなければならない。比較可能な案が無い場合「比較できる案がありません。」 出典 `scenario-studio.tsx:289-291`, `diff-panel.tsx:10-69`, `labels.ts:163-168`
- WEBM-082 [機能] 「条件変更」ボタン（`aria-pressed`）でパネルを開閉できる。条件パネルは、重み5種（確認待ちを避ける/Stretch（育成）を優先する/稼働の偏りを避ける/拠点をまたぐ依存を避ける/兼務を避ける、range 0〜3・step 0.5・既定1、値は小数1桁表示）、「現行チームを固定する（人員は変えず、進め方だけを見直す）」（注記「現行チームが登録されているデータセットでのみ使えます。」）、必須基準（「検証済みの Evidence のみを使う（確認待ち・Stretch は使わない）」、ピーク稼働率の上限: 上限なし/70%/80%/90%/100%）、Role ごとの担当者固定（既定「固定しない」）、全Role共通の候補除外（人ごとチェック）を持たなければならない。 出典 `condition-panel.tsx:14-28,77-198`, `scenario-studio.tsx:505-512,292-299`, `W/lib/api/tste.ts:357-365`
- WEBM-083 [制約・不変条件][UI] 条件パネルには「重みは探索の優先度です。必須基準・固定・除外は『必ず守る条件』で、他の指標で埋め合わせません。」を表示しなければならない（Hard制約は相殺しない・HC-T4）。 出典 `condition-panel.tsx:82-84`
- WEBM-084 [機能] 「この条件で再計算」は `POST /scenarios/{runId}/recompute` に `{policy, pins（空文字の担当は除外）, exclusions（roleId=null）, keepTeamFixed}` を送り、「標準に戻す」は重み=1・固定なし・除外なし・keepFixed=false・policy既定（verifiedOnly=false, maxPeakUtilization=null）に戻さなければならない。処理中は両ボタン無効。 出典 `condition-panel.tsx:54-75,200-207`, `scenario-studio.tsx:121-129`
- WEBM-085 [機能] 手動編集パネルは「手動編集」トグル（`aria-pressed`）で開き、Role ごとの担当 `<select>`（未配置/仮名一覧）と「レビュー付き」Stretch チェック（担当未選択時は無効）を持ち、担当変更時は Stretch を false に戻し、最初の変更後に `POST /scenarios/{runId}/evaluate-team`（空担当を除く `{roleId, personId, isStretch}[]`）で全必須条件を再判定しなければならない。結果は変更内容ごとにキャッシュ（`staleTime: Infinity`）、`aria-live="polite"`。 出典 `edit-panel.tsx:21-62,86-111,142`
- WEBM-086 [制約・不変条件][UI] 手動編集では何も保存・確定せず（注記「担当を変えるたびに、すべての必須条件を再判定します。違反のある編集は『実行可能』として扱えません。ここでは何も保存・確定しません。」）、`canMarkExecutable` が偽のとき「この編集は実行可能な案として保存できません。理由は次のとおりです。」を、真のとき「全条件が確認済みです。」を表示し、未解決制約と対応案を列挙しなければならない。初期は「担当を変更すると、ここに判定が表示されます。」、判定中は「判定しています…」、失敗は `tsteErrorText(..., "判定に失敗しました。")`。 出典 `edit-panel.tsx:66-69,119-184`
- WEBM-087 [機能] 「この案の構成に戻す」で下書きを案の構成に戻し判定表示を消さなければならない。 出典 `edit-panel.tsx:119-129`
- WEBM-088 [機能] フッターに「保留」リンク（`/tste/decisions?run=<runId>&scenario=<id>&kind=hold`）と「Decision Log へ」リンク（kind なし）を、run がある場合に表示しなければならない。 出典 `scenario-studio.tsx:53-62,521-536`
- WEBM-089 [機能][権限] 「支援を依頼（n件）」ボタンは、アクティブ案の `supportPlan` のうち `requestId` が `draft-` で始まり `acceptanceStatus==="pending"` かつ送信済み（同一 offerId+roleId で declined 以外）でないものを下書きとし、下書きが1件以上・実行ロールが pl または staffing・送信中でないときのみ有効としなければならない。クリックで下書きを1件ずつ順に `POST /scenarios/{runId}/support-requests {offerId, roleId, hoursPerWeek}` する。 出典 `scenario-studio.tsx:63,131-167,537-549`, `W/lib/api/tste.ts:1442-1452`
- WEBM-090 [UI] 支援依頼の成功時は `role="status"` で「<n>件の支援依頼を送りました。承諾されたら『再計算』で確定した工数に反映されます。」、失敗は `tsteErrorText(..., "支援依頼を送れませんでした。")` を表示する。ツールチップ「必要な支援を、登録済みの Expert へ依頼します。承諾されるまで確定した工数には数えません。」 出典 `scenario-studio.tsx:545,551-564`
- WEBM-091 [機能][権限] 送信済み支援依頼（`GET /scenarios/{runId}/support-requests`）の取得は pl/staffing のときのみ行い、「送信済みの支援依頼」に `<Expert仮名> → <Role名>`、週時間・送信日時、状態（承諾済み/辞退/返事待ち）を表示し（0件なら非表示）、注記「承諾されたら『再計算』を押すと、確定した支援工数として反映されます。」を付けなければならない。 出典 `scenario-studio.tsx:131-136`, `sent-requests-panel.tsx:4-36`
- WEBM-092 [UI][制約・不変条件] フッター注記「この画面は案を比較するための材料です。配置の確定は行わず、判断は PL / Staffing など権限を持つ人が行います。」と「Project & Role Studio」リンクを表示しなければならない。「配置を確定する」操作を設けてはならない。 出典 `scenario-studio.tsx:565-569`, テスト `W/tests/tste-scenario-studio.test.tsx:105-108`
- WEBM-093 [制約・不変条件] シナリオ画面のテキストに「★」「☆」「ランキング」「順位」「適性」（「最適」を除く）「成功確率」を含めてはならない（テストで検査）。 出典 `W/tests/tste-scenario-studio.test.tsx:105-108`

### 2.4 能力グラフ（フィーチャーフラグ `capabilityGraph` 時のみ）

- WEBM-094 [機能] 「根拠ネットワーク（読み取り専用）」「補完の計画（読み取り専用）」「案どうしの能力の違い」「変更前後の能力の違い」「要求能力マップ（読み取り専用）」の各セクションは、`capabilityGraph` フラグが真のときだけ描画しなければならない。 出典 `capability-graph-panel.tsx:373-374`, `capability-plan-panel.tsx:229-230`, `capability-diff-panel.tsx:244-245,272-280`, `requirement-map-panel.tsx:119-120`
- WEBM-095 [非機能] これらのセクションは、ユーザが開閉ボタン（`aria-expanded`）で開くまでAPIを呼んではならない。ボタン文言: 「根拠ネットワークを表示/閉じる」「補完の計画を表示/閉じる」「能力の違いを表示/閉じる」「変更前後の違いを表示/閉じる」「要求能力マップを表示/閉じる」。 出典 `capability-graph-panel.tsx:381-390`, `capability-plan-panel.tsx:237-252`, `capability-diff-panel.tsx:207-231,313-322`, `requirement-map-panel.tsx:131-140`
- WEBM-096 [機能] 根拠ネットワークは `GET /scenarios/{runId}/capability-graph?scenarioId=` を呼び、プロジェクト→Role→（担当・スキル・根拠・支援・資産・副担当・見直し・作業）の階層ツリー（`aria-label="プロジェクトから根拠までの階層"`）で表示し、チーム全体の見直し（roleId=null）は先頭プロジェクト配下に表示しなければならない。ロード中「読み込み中…」、失敗は `tsteErrorText(..., "根拠ネットワークを表示できませんでした。")`。 出典 `capability-graph-panel.tsx:133-264,319-343`
- WEBM-097 [UI][アクセシビリティ] ノード種別は形＋語で示す: 資産◈、根拠▲、見直し▷、担当○、プロジェクト▣、Role◆、スキル●、支援◇、作業■。凡例（`aria-label="記号の見方"`）に「状態は記号と言葉で示します（✓ 充足・確認済み、◌ 確認待ち・未確認、✕ 未達・辞退）。」を含めなければならない。 出典 `capability-graph-panel.tsx:34-48,304-316`
- WEBM-098 [制約・不変条件][UI] 根拠が `verified` 以外の場合、「（能力が足りないという意味ではなく、確認が必要という意味です）」を併記しなければならない（未確認≠能力不足・HC-T4）。根拠状態は 確認済み✓/未確認◌/期限切れ◌/確認者なし◌、確認日・期限・出典を併記。 出典 `capability-graph-panel.tsx:50-58,101-121`
- WEBM-099 [UI][制約・不変条件] 副担当は「副担当（案）: <名前>」「本人の合意はまだ取っていません」、支援は「承諾待ち（確定扱いにしない）」、資産は「再利用の可否が未確認（確認前は使えない）」「再利用の承認待ち（承認前は使えない）」「再利用できる」と表示し、未確定を確定扱いにしてはならない。 出典 `capability-graph-panel.tsx:60-88,208-212`
- WEBM-100 [UI] グラフ要約は、チーム外の支援件数・再利用資産件数、単独の担当に頼る Role 件数・副担当がある Role の割合、再利用不許可資産件数（「名称や内容は表示しません」）、期待される変化（「未検証の仮説。数値は示しません」）を表示し、警告文・「投影／ルール／用語集／入力の識別子（hash先頭12）」バージョン行を付けなければならない。 出典 `capability-graph-panel.tsx:266-302,351-359`
- WEBM-101 [UI][制約・不変条件] 根拠ネットワーク説明文は「この案の判定を、Role・スキル・根拠・支援・資産・副担当のつながりとして写したものです。判定は変えません。人どうしの関係や点数は扱いません。」としなければならない。 出典 `capability-graph-panel.tsx:378-380`
- WEBM-102 [機能] 補完の計画は `GET /scenarios/{runId}/capability-graph/complements?scenarioId=` を呼び、「足りない・確認が要るスキル n 件（どの案にも補完の材料がないもの m 件）」を `role="status"` で示し、ギャップごとに Role/スキル/充足バッジ、必要水準（必須/参考）・確認済み最高水準、「この案にある補完」「ほかの案にある補完」（補完種別: 資産の再利用◈/副担当○/レビューの追加▷/支援◇、状態バッジ、週時間、出元の案名）を表示しなければならない。ギャップなしは「この案には、足りない・確認が要るスキルはありません。」。 出典 `capability-plan-panel.tsx:31-182`
- WEBM-103 [制約・不変条件][UI] 補完の計画は「新しい依頼や配置は作りません。判定は変えず、どれが良いかも示しません。」とし、他案の補完には「使うには、その案を選ぶか、条件を変えて再計画します。この案の判定は変わりません。」を表示しなければならない。 出典 `capability-plan-panel.tsx:130-132,235`
- WEBM-104 [機能] 案どうしの能力の違い（CompareDiffSection）は、比較選択が2案以上のとき、先頭案を基準に他案との `GET /capability-graph/diff?fromRunId&fromScenarioId&toRunId&toScenarioId` を並べて表示し、概要（実行可否の前後、スキル状態件数の前後、承諾待ち支援・見直し件数の前後、変わらないRole数）と、Roleごとの変更（担当・判定・スキル・支援・資産・副担当）を表示しなければならない。違いなしは「能力・担当・支援に違いはありません。」 出典 `capability-diff-panel.tsx:62-197,236-258`
- WEBM-105 [制約・不変条件][UI] 能力差分の説明は「二つの案の根拠ネットワークを突き合わせ、変わった点だけを示します。どちらが良いかは判断しません。」としなければならない。 出典 `capability-diff-panel.tsx:204-206`
- WEBM-106 [機能] 変更前後の能力の違い（ReplanDiffSection）は、再計画画面で、開いたときだけ元 run（`baseRunId`）を取得し、目的（purposes をソート連結したキー）が一致する案どうしを変更前→変更後で突き合わせ、一致しない案は「突き合わせられなかった案——変更前だけにある案: …／変更後だけにある案: …」と示さなければならない。共通目的が無ければ「変更の前後で共通する目的の案がないため、突き合わせられません。」 出典 `capability-diff-panel.tsx:260-357`
- WEBM-107 [機能] 要求能力マップは、概要（overview）のみから構築し（人・根拠・案・点数を使わない）、プロジェクト→Role→スキル/絶対条件/作業のツリーと、2つ以上の Role が必要とするスキル（スキルID昇順）を表示しなければならない。説明「…人は含まれません。誰が満たせるかは、案ごとの『根拠ネットワーク』で確認します。点数や順位は扱いません。」 出典 `W/features/tste/requirement-map.ts:55-114`, `requirement-map-panel.tsx:24-130`

### 2.5 再計画（What-if）`/tste/replanning`

- WEBM-108 [機能] 画面表示時（許可ロールのみ）に、選択データセット（既定は先頭）で seed=0 のベース run を生成（`POST scenarios`）し、overview を取得して、イベント入力フォームを表示しなければならない。「変更を取り消して最初から」で結果を消し、ベース run を再生成（nonce）する。データセット変更でも結果を消す。 出典 `replanning-studio.tsx:69-107,200-203,226-239,471-477`
- WEBM-109 [機能] イベント種別は10種（WEBM-052）から `<select aria-label="起きたこと">` で選び、種別ごとに入力を切り替え、入力が不足の間は「この変更で再計算」を無効にしなければならない。必須入力: member_unavailable/reviewer_unavailable=対象メンバー；location_change=メンバー＋新しい勤務地（trim、候補は案件の勤務地 datalist）；stretch_wish=メンバー＋スキル1つ以上；skill_evidence_stale=メンバー＋スキル1つ以上；mentor_pending=支援offer選択；asset_reuse_permission_missing=資産選択；coordination_issue=入力なし。 出典 `replanning-studio.tsx:28-39,131-198,256-280,352-404,429-461`
- WEBM-110 [制約・不変条件][UI] demand_surge は対象 Role が必須で、追加稼働 h/週（>0）、追加スキル（任意、ID選択）、必要水準（L1〜L5 以上、スキル未選択時は無効、既定 L2）、追加レビュー接点（回/週）のいずれかが有意（hours>0 または skill あり または review>0）のときだけ送信可能とし、送信ペイロードは `extraHoursPerWeek`, `extraReviewTouchpoints`、スキル指定時 `extraSkillId`/`extraSkillMinLevel` を含めなければならない。非数値は 0 扱い。 出典 `replanning-studio.tsx:181-194,282-350`
- WEBM-111 [制約・不変条件] synchronous_window の同期時間帯は、開始・終了とも整数、開始≥0、終了≤24、終了>開始のときのみ有効（既定 10〜17）。対象メンバー未指定は「全員」を意味し `personId` を送らない。 出典 `replanning-studio.tsx:161-180,256-272,406-427`
- WEBM-112 [UI][プライバシー] 注記: stretch_wish「本人が公開した希望のみを反映します。未公開の希望は使いません。」、skill_evidence_stale「期限切れは『未確認』として扱います。能力が足りないという意味ではありません。」 出典 `replanning-studio.tsx:455-459`
- WEBM-113 [機能] 「この変更で再計算」は `POST /scenarios/{currentRunId}/recompute` に `{events:[event]}`（1件）を送り、結果を `result` として保持する。適用済みイベントは「適用済みの変更:」に、仮名・Role名で人間可読文（例「<人> が不在」「「<Role>」の要求が増加」「<人> の勤務地を <地名> に変更」等）で番号付き表示しなければならない。 出典 `replanning-studio.tsx:42-67,125-129,479-488`
- WEBM-114 [UI] 結果がある場合、影響パネル（何が変わったか／現行チームへの影響［変更前後の実行可否、影響を受けるRole、条件ごとの変更前後表、指標の変化5種（検証済みスキル充足率/確認待ち・承認待ち/ピーク稼働率/拠点数/拠点またぎ依存）］／代替の支援と追加で必要なこと［承諾が必要タグ付きの代替Expert候補、カバーできていない点、追加のレビュー要件］／運営改善案）、シナリオの変化（DiffPanel）、変更前後の能力の違い、失敗パネル、「変更後に作成できる案」（目的名・案ID・実行可否）と「この結果をシナリオ比較画面で開く」（`/tste/scenarios?run=<encoded runId>`）を表示しなければならない。 出典 `replanning-studio.tsx:505-547`, `impact-panel.tsx:38-168`
- WEBM-115 [UI][制約・不変条件] 代替Expertの注記「Expert の支援は、本人が支援可能と申告した範囲のみです。承諾を得るまで確定した工数には数えません。」、画面注記「この画面は変更の影響を示すだけで、配置の変更や確定は行いません。判断は PL / Staffing など権限を持つ人が行います。」を表示しなければならない。 出典 `impact-panel.tsx:159-161`, `replanning-studio.tsx:549-552`
- WEBM-116 [エラー処理] 読み込み・再計算失敗は `role="alert"` で `tsteErrorText(..., "読み込みまたは再計算に失敗しました。入力内容を確認してください。")`、処理中は `role="status"`「計算しています…」。 出典 `replanning-studio.tsx:491-503`

### 2.6 決裁 `/tste/decisions`

- WEBM-117 [機能] クエリ `run`（必須）、`scenario`、`kind`（recommend/hold/reject/request_change のみ有効、他は recommend）を受け取り、`run` が無い場合は「判断を記録する案を選んでください。」と「シナリオ比較」リンクの案内を表示し、API を呼んではならない。 出典 `decision-workspace.tsx:28,32-35,44-48,52-62,155-164`
- WEBM-118 [機能] run が有れば `GET /scenarios/{runId}`（保存済みrun）と `GET /scenarios/{runId}/decisions` を取得し、対象の案をラジオ（`role="radiogroup"` aria-label「対象の案」）で選び（既定は `scenario` パラメータ、無ければ先頭）、案が無い run は「この結果には案がありません。保留・却下・条件変更の依頼だけ記録できます。」を表示しなければならない。案の切替時は編集内容を破棄する。 出典 `decision-workspace.tsx:52-69,182-213`
- WEBM-119 [権限] 判断を記録できるのは pl と staffing のみ（`DECIDERS`）。他ロールには `role="status"`「このロールは判断を記録できません。判断できるのは PL と Staffing です。」を表示し、フォームを出してはならない。 出典 `decision-workspace.tsx:29,85,230-235`
- WEBM-120 [機能] 判断の種類は 推薦/保留/却下/条件変更の依頼 のラジオで選ぶ。推薦のときのみ「推薦するチーム（変更すると Override として記録されます）」として Role ごとの担当 `<select>`（未配置/仮名）を表示しなければならない。 出典 `decision-workspace.tsx:237-288`
- WEBM-121 [制約・不変条件] Override とは、推薦（recommend）で AI 案の担当から1件以上変更した状態であり、そのとき「AI の案から N 件変更しています。理由の入力が必要です。必須条件を満たさない構成は記録できません。」を `role="status"` で表示し、記録ボタンは「Override として記録」とし、`assignments`（空以外の担当、Stretch は提案時と同一人物のみ維持）を送信しなければならない。Override でなければ `assignments=null`。 出典 `decision-workspace.tsx:80-121,281-286,320-322`
- WEBM-122 [制約・不変条件] 理由は、推薦以外（hold/reject/request_change）または Override のとき必須（「判断の理由（必須）」、それ以外「（任意）」）、textarea は maxLength 1000。必須なのに空（trim）の間は記録ボタンを無効にし「理由を入力すると記録できます。」を表示、推薦で案が無い場合も無効にしなければならない。送信時、空は null、それ以外は trim。 出典 `decision-workspace.tsx:87-89,111,290-329`
- WEBM-123 [プライバシー][UI] 理由欄の注意「健康・家庭の事情、面談や相談の内容、性格や感情についての推測は書かないでください。この欄は判断者の理由として記録され、監査ログには保存されません。」を表示しなければならない（HC-T3）。 出典 `decision-workspace.tsx:302-305`
- WEBM-124 [エラー処理] 記録成功時は理由欄・編集内容を空にし判断履歴を再取得する。失敗時は `tsteErrorText(..., "記録に失敗しました。")`。サーバコード `TSTE_DECISION_BLOCKED` は WEBM-030 の文言。読み込み失敗は `tsteErrorText(..., "読み込みに失敗しました。時間をおいて再度お試しください。")`、ロード中「読み込み中…」。 出典 `decision-workspace.tsx:114-121,135,166-178,307-311`
- WEBM-125 [UI] 判断の履歴（DecisionLog）は、種別・状態タグ・日時・判断者ロール（と ID）・対象の案（なければ「対象の案: 全体」）・理由、Override があれば「AI の案からの変更（Override）」として Role ごとの前→後と「変更後の判定: <実行可否>」、判断時点の未解決条件（n件、折りたたみ、「合意が揃っても、これらの確認・承認は既存の Staffing プロセスで必要です。」）、必要な確認スロット（`aria-label="必要な確認"`）を表示し、0件は「まだ判断は記録されていません。」。各項目に「この記録は人事・Staffing システムへ反映されません。実際の配置は既存の正式なプロセスで行います。」を付けなければならない。 出典 `decision-log.tsx:38-141`
- WEBM-126 [権限] スロットの「確認する」「辞退する」ボタンは、スロット `pl` は ロール pl、`staffing` は staffing、`member:<id>` はロール member かつ操作者ID=`<id>` の場合のみ表示しなければならない（実際の強制はサーバ）。押下で `POST /decisions/{id}/confirmations {slot, response: confirm|decline}`。進行中は無効。失敗は「確認の記録に失敗しました。」 出典 `decision-log.tsx:31-36,107-131`, `decision-workspace.tsx:123-133,336-340`
- WEBM-127 [制約・不変条件][UI] 画面注記「ここで記録するのは『誰が・いつ・何を・なぜ判断したか』です。人事・Staffing システムには何も書き込まず、配置の確定もしません。」を表示しなければならない（HC-T5）。 出典 `decision-workspace.tsx:353-356`

### 2.7 案件と Role `/tste/projects`

- WEBM-128 [機能] データセット選択（既定先頭）後、overview を取得し、プロジェクトごとに名称、期間・拠点（「・拠点: A・B」）、成果、Role条件表（列: Role／期間／稼働／必要スキルと確認水準／絶対条件／区分）を表示しなければならない。稼働は「Nh/週」＋レビュー接点>0なら「・レビュー接点 週n回」、スキルは「<水準> 以上」「・検証必須」「・参考/・必須条件」、絶対条件は説明＋「承認が必要」タグ、区分は「必須 Role/任意 Role」「Stretch 可」。 出典 `project-studio.tsx:31-103,219-298`
- WEBM-129 [機能] タスクの依存関係（taskがあれば）を「タスク名（Role名・先行: …・レビュー: …）」で表示し、「チーム設計シナリオへ」リンクを置かなければならない。 出典 `project-studio.tsx:302-335`
- WEBM-130 [権限] Role の「編集」ボタン（aria-label「<Role名> を編集」）は PL と Staffing のロールにのみ表示しなければならない。 出典 `project-studio.tsx:116,259-266,44-50`
- WEBM-131 [機能] Role編集フォームは、Role名（maxLength 500）、稼働（h/週）、レビュー接点（回/週）、目的（textarea maxLength 500）、「必須 Role（充足できないと案が成立しない）」「Stretch を許可する（レビュー付き）」、必要スキル行（スキル選択＝未使用スキルのみ追加可、確認水準 L1〜L5 以上、扱い=必須条件/参考、検証必須、「外す」）、「スキルを追加」（既定 L2・検証必須・必須条件、未使用スキルが無いと無効）を持たなければならない。スキル候補は同データセットの全Roleに登場するスキルID（昇順・重複排除）。 出典 `role-editor.tsx:16-261`, `project-studio.tsx:139-145`
- WEBM-132 [制約・不変条件] Role編集の検証: Role名・目的は空不可、稼働は 0 より大きく 60 以下、レビュー接点は 0〜20 の整数、必要スキルは1つ以上、同じスキルの重複不可。問題がある間は「保存する」を無効にし、問題を `role="alert"` のリストで表示しなければならない。メッセージは「Role 名を入力してください」「目的を入力してください」「稼働は 0 より大きく 60 時間以下にしてください」「レビュー接点は 0〜20 の整数にしてください」「必要スキルを 1 つ以上設定してください」「同じスキルを重複して設定できません」。 出典 `role-editor.tsx:44-64,241-256`
- WEBM-133 [機能][制約・不変条件] 保存は `PUT /datasets/{id}/roles/{roleId}` に `{title, objective, capacityHoursPerWeek, requiredReviewTouchpointsPerWeek, isCritical, allowsStretch, requiredSkills}` を送り、期間・絶対条件（承認・契約など）は編集対象に含めてはならない。成功時は返却された overview でキャッシュを置換し編集を閉じる。注記「期間と絶対条件（承認・契約など）はここでは変更しません。保存した内容は次回の計算から反映され、これまでの実行結果は保存時の条件のまま残ります。」 出典 `role-editor.tsx:73-90`, `project-studio.tsx:129-138`, `tste.ts:1468-1479`
- WEBM-134 [エラー処理] 保存失敗は `tsteErrorText(..., "保存できませんでした。")` をフォーム内に表示し、編集を開き直す際に保存状態をリセットしなければならない。 出典 `project-studio.tsx:259-266,278-285`
- WEBM-135 [機能][プライバシー] 書き出し（`role="group"` aria-label「書き出し」）として「JSON（案件・Role・人材）」「Role 条件 CSV」「Evidence CSV」を提供し、`fetch` で識別ヘッダ付きで取得して Blob をダウンロードしなければならない（ファイル名は `content-disposition` の `filename="…"`、無ければ `<datasetId>.<format>`）。失敗時はエラーを `role="alert"` で表示。注記「書き出しには、本人が公開した希望（Will / Career / Stretch）は含まれません。Role 条件は、PL / Staffing が編集できます（新しい Role の追加と取り込みは未対応です）。」 出典 `project-studio.tsx:25-29,179-203`, `tste.ts:1193-1213`
- WEBM-136 [エラー処理] overview/datasets/ダウンロードの失敗は `tsteErrorText(..., "読み込みに失敗しました。時間をおいて再度お試しください。")`、ロード中「読み込み中…」。 出典 `project-studio.tsx:205-218`

### 2.8 Executive Overview `/tste/overview`

- WEBM-137 [UI][制約・不変条件] 「この画面の読み方」として「この画面の数値は、架空データから計算した試算と、このデモ環境の操作の記録です。業務上の成果・実績ではありません。測っていない指標は、数値を作らず未計測と表示します。」「表示するのは件数・割合・時間の集計だけです。個人名・Role の中身・自由記述は含みません。」を表示しなければならない。 出典 `kpi-overview.tsx:99-110`
- WEBM-138 [機能] 許可ロールのみ、データセット選択後 `GET /datasets/{id}/kpi`（`staleTime: 0`）を取得し、指標を種別（computed「試算」◇／recorded「記録」●／not_measured「未計測」—）の3セクション（見出し: 最新の案から計算した値／この環境の操作から数えた値／測っていない指標）に分けて表で表示しなければならない。表の列: 指標／値／意味（not_measured のみ「測るために必要なこと」）。 出典 `kpi-overview.tsx:18-34,152-195`, `kpi-labels.ts:3-10`
- WEBM-139 [UI] 各セクションの導入文: 試算「最新の案（架空データ）から計算した値です。実際の配置の結果ではありません。」、記録「このデモ環境に残っている操作の記録から数えた値です。母数（n）が小さいうちは、傾向として読まないでください。」、未計測「測っていない指標です。数値は作りません。」 出典 `kpi-overview.tsx:18-34`
- WEBM-140 [制約・不変条件][UI] 値が無い指標は数値を作らず「未計測」を表示し、値がある指標で標本数があれば「（n=<標本数>）」を併記しなければならない。単一値、または最小〜最大の範囲（同値なら単一）で表示し、単位は 件/案/種類（percent は %、duration は 秒/分/時間）。定義が無い指標IDは「（定義が未登録の指標です）」。 出典 `kpi-overview.tsx:45-62`, `kpi-labels.ts:116-150`
- WEBM-141 [UI] 指標の定義文は15種（scenarios_offered, purposes_covered, verified_skill_coverage, unconfirmed_items, scenarios_with_unfilled_critical_role, decision_lead_time_seconds, decisions_recorded, support_acceptance_share, support_response_time_seconds, time_to_staff, rework, time_to_productivity, member_buy_in, usefulness_share, financial_benefit）を持ち、実案件データが必要な指標（rework, time_to_productivity）は「実データの接続は、正式承認（G3）の後です。」、time_to_staff は基準値必要（OQ-09）、usefulness_share は「仮の目安（70% 以上）は合意前の値で、実績ではありません。」、member_buy_in は「本人が自分で答えた回答だけを使います。推測はしません。回答を集める仕組みは未実装です。」、decisions_recorded は「利用の多さであって、成果ではありません。」と明記しなければならない。 出典 `kpi-labels.ts:22-114`
- WEBM-142 [UI] 最新の案の識別（`basedOnRunId`・日時）または「まだ案が生成されていないため、試算はありません。」、および「このデータセットの案の生成: N 回。」を表示し、失敗は `tsteErrorText(..., "読み込みに失敗しました。")`。注記「この画面は集計を示すだけで、配置の変更や確定は行いません。」 出典 `kpi-overview.tsx:128-150,199-201`
- WEBM-143 [権限] ロールが overview を使えない場合（admin/member）は、データセット選択・KPI表示を描画せず、サブナビの「使えません」案内のみとしなければならない。 出典 `kpi-overview.tsx:112-197`, `tste-nav.tsx:137-143`

### 2.9 自分の希望 `/tste/me`

- WEBM-144 [権限] この画面はロールが `member` かつ操作者IDが非空のときのみ中身を表示し、それ以外は `role="status"` で「この画面は、メンバー本人が自分の情報を管理するためのものです。上の『表示ロール』で『メンバー本人』を選び、『操作者ID』に自分の仮名ID（例: p-c）を入力してください。」を表示しなければならない。データセット取得は member ロールのときのみ、各クエリは `ready && datasetId` のときのみ。 出典 `my-page.tsx:365-389,459-466`
- WEBM-145 [プライバシー][UI] 「ここに表示されるのはあなたの情報だけです。他の人の情報は表示されません。」を表示しなければならない。 出典 `my-page.tsx:486-488`
- WEBM-146 [機能] プロフィール（`GET /me/profile?datasetId=`）から、希望セクションと支援セクションを描画する。希望の現在状態表示: 未設定「未設定（使われていません）」／撤回済み「撤回済み（次の計算から使われません）」／有効「公開中（チーム設計の候補比較に使われます）」／それ以外「非公開（使われていません）」。 出典 `my-page.tsx:103-109,497-512`
- WEBM-147 [プライバシー][制約・不変条件] 希望セクションは「公開しなくても、配置案で不利になりません。公開した内容は、あなたが許可した目的にだけ使われ、いつでも撤回できます。」を表示し、「チーム設計の候補比較に使うことを許可する」チェック（初期値: 未撤回かつ公開範囲が1つ以上）、キャリアの希望（1行1項目・5つまで、maxLength 2500、trim・空行除外）、Stretch スキル（`skillOptions` チェック）、働き方条件4種（同期の会議が必要/文章での仕様確認が得意/レビューを頻繁にしてほしい/出社での作業を希望）、希望レビュー回数（空は null）、公開の期限（date、空は null）を持たなければならない。 出典 `my-page.tsx:38-43,55-193`
- WEBM-148 [プライバシー][UI] キャリアの希望欄の注意「健康・家庭の事情や、相談で話した内容は書かないでください。この欄の文章は、あなた以外の誰にも表示されません。」を表示しなければならない。 出典 `my-page.tsx:140-142`
- WEBM-149 [機能] 「保存する」は `PUT /me/preferences {datasetId, useForComparison, careerGoals, stretchSkillIds, collaborationNeeds, reviewTouchpointsPerWeek, expiresAt}`、「公開を撤回する」は `POST /me/preferences/revoke {datasetId}`（設定が無い／撤回済みのときは無効）。成功時はプロフィールのキャッシュを更新し、依頼・操作履歴を再取得、フォームを再初期化（`key=pref-<dataUpdatedAt>`）。失敗は `tsteErrorText(..., "保存できませんでした。")`。 出典 `my-page.tsx:82-101,195-215,414-417,499-504`
- WEBM-150 [機能] 支援セクション「支援できること（Expert / Mentor）」は、登録済み offer を 種別（知識移転/Mentor/レビュー）・スキル・上限 週N時間・依頼済み N時間 と状態（`inEffect`: 「公開中」✓／「撤回済み・期限切れ」—）で表示し、「撤回する」（aria-label に種別とスキルを含む）は有効（inEffect）かつ送信中でないときのみ押せなければならない。 出典 `my-page.tsx:258-291`
- WEBM-151 [機能][制約・不変条件] 支援の登録は、スキル1つ以上、種別（既定 レビュー）、上限時間（既定 "2"、>0）、期限（任意）が揃うまで「登録する」を無効にし、`POST /me/support-offers {datasetId, skillIds, supportType, maxHoursPerWeek, expiresAt}` を送らなければならない。成功時にスキル選択をクリア。注記「依頼は都度あなたの承諾で確定します。承諾するまで、支援の工数としては数えられません。」 出典 `my-page.tsx:229-246,255-257,293-360`
- WEBM-152 [機能] 「あなたへの支援の依頼」は `GET /me/support-requests?datasetId=` を一覧し、案件名/Role名・週時間・日時・状態（承諾済み/辞退/返事待ち）を表示し、返事待ちのときのみ「承諾する」「辞退する」を `POST /me/support-requests/{id}/answer {response: accept|decline}` で提供しなければならない。0件「依頼はありません。」、読込中「読み込み中…」、失敗「回答を記録できませんでした。」 成功後に依頼・履歴・プロフィールを再取得する。 出典 `my-page.tsx:419-426,514-572`
- WEBM-153 [機能][プライバシー] 「あなたが関わる推薦」は `GET /me/decisions?datasetId=` を一覧し、自分の担当 Role（Stretch ありは「Stretch（レビュー付き）」タグ）、日時、全体の状況、自分の確認状態バッジ、「確認する」「辞退する」（`POST /decisions/{id}/confirmations {slot: mySlot, response}`）を表示しなければならない。注記「あなたの担当だけが表示されます。確認するかどうかは、あなたが決められます。」「この確認は記録のためのものです。人事・Staffing システムには反映されません。」0件「あなたが関わる推薦はありません。」 出典 `my-page.tsx:427-437,574-648`
- WEBM-154 [プライバシー][UI] 「自分の操作の履歴」は `GET /me/activity?limit=30`（`staleTime: 0`）を「日時・<操作の文言>」で一覧し、拒否された操作には「（許可されませんでした）」を付け、0件は「記録はまだありません。」。注記「あなたが行った操作の記録です。他の人があなたの情報を見た履歴は、今後の対応です。」 出典 `my-page.tsx:650-671`, `tste.ts:1432-1440`
- WEBM-155 [エラー処理] プロフィール・依頼・推薦の読み込み失敗は `role="alert"` で `tsteErrorText(..., "読み込みに失敗しました。")`。 出典 `my-page.tsx:439,491-495`

### 2.10 監査ログ `/tste/audit`

- WEBM-156 [機能] `GET /api/tste/audit?limit=100`（`staleTime: 0`）で最新100件を取得し、列（日時／ロール／操作者／操作／結果／対象）の表で表示しなければならない。操作は ACTION_LABEL（未知は生コード）＋detail（弱字）、結果は許可✓（ok）/拒否✕（violation）、拒否行には `tste-denied` クラス、対象は `runId ?? targetId ?? "—"`、操作者は無ければ「—」。 出典 `audit-view.tsx:11-104`, `tste.ts:1182-1191`
- WEBM-157 [UI][プライバシー] 説明「シナリオの生成・閲覧・書き出し・判断・確認の記録です。許可されなかった操作も残ります。人が書いた自由記述（判断の理由など）はここには保存されません。」を表示し、失敗は `tsteErrorText(..., "読み込みに失敗しました。")`、ロード中「読み込み中…」。 出典 `audit-view.tsx:34-47`
- WEBM-158 [権限] admin の使える画面は監査のみ（WEBM-035）。画面コンポーネントは `useCanUse` ガードを使わず、権限の強制はサーバに依存する。 出典 `audit-view.tsx:11-17`, `tste-nav.tsx:29`

---

## 3. DFI（判断フロー） `/dfi`

### 3.1 全体構成

- WEBM-159 [機能] ページは `fetchDfiFeatures` の結果で表示を切り替える: 取得中「読み込み中…」、`dfi=false` は `role="note"`「この環境では、判断フローはまだ有効になっていません。」、`dfi=true` のみ本体を表示しなければならない。 出典 `W/features/dfi/dfi-workspace.tsx:322-358`
- WEBM-160 [UI][制約・不変条件] ヘッダは kicker「DECISION FLOW · 判断の流れ」、h1「判断の依頼と記録」、ロール切替、バッジ「Shadow Mode」「合成データ」を表示しなければならない。導入文「誰が何を判断するのかを、記録として残します。ここでの『合意』や『見送り』は判断の記録であり、正式な承認ではありません。通知やほかのシステムへの書込みはありません。」を表示する。 出典 `dfi-workspace.tsx:333-343,359-361`
- WEBM-161 [権限][UI] ロールが `admin` の場合は監査パネルのみを表示し（依頼フォーム・一覧・作業・分析・詳細は表示しない）、それ以外は 新規依頼フォーム・依頼一覧・作業パネル・（条件付き）集計・選択中依頼の詳細を表示しなければならない。 出典 `dfi-workspace.tsx:362-376`
- WEBM-162 [権限] 集計パネルは `analytics` フラグが真かつロールが `pl` または `sponsor` のときのみ表示しなければならない。 出典 `dfi-workspace.tsx:371-373`
- WEBM-163 [権限][UI] DFIのロール切替は、ロール `<select aria-label="表示ロール">`（メンバー/PL/同僚レビュー担当/スポンサー/管理者（監査のみ））と操作者ID入力（aria-label「操作者ID」、maxLength 64、pattern `[A-Za-z0-9_.:@\-]*`、placeholder「例: member-a（仮名）」）を持ち、ロール変更時は操作者IDを空にして保存、IDは blur で保存済みと異なる場合のみ保存し、いずれも保存後に `window.location.reload()` しなければならない。 出典 `W/features/dfi/identity-switch.tsx:30-33,43-69`, `W/lib/api/dfi.ts:128-142`
- WEBM-164 [UI] DFIの状態表示は、agreed_on_record「合意を記録済み」✓、cancelled「取消し」、declined_on_record「見送りを記録済み」✕、draft「下書き」、escalation_requested「エスカレーション依頼中」⚑、needs_information「情報の追加待ち」?、pending_review「審査待ち」、withdrawn「取下げ」。承認を意味する語（「承認済み」等）を状態ラベルに使ってはならない（ADR-018, HC-T5）。 出典 `W/features/dfi/labels.ts:13-22`, `W/lib/api/dfi.ts:2-10`
- WEBM-165 [UI] 判断レベルは L1「自己判断（ポリシーの範囲内）」、L2「同僚のレビュー」、L3「リードの判断」、L4「正式な承認の導線へ（ここでは記録しません）」。リスク条件は 予算/契約/個人情報/人事/セキュリティ。判断の種類は 社内文書の構成/設計の同僚レビュー/検証対象の範囲の変更/優先順位の変更/その他（ポリシーに未登録）。担当ロールは 同僚レビュー担当/PL/申請者本人/スポンサー。 出典 `W/features/dfi/labels.ts:43-83`

### 3.2 新規依頼フォーム

- WEBM-166 [機能] 「新しい判断の依頼」フォームは、案件（既定 `project-demo-a`、maxLength 64、aria-label「案件」）、タスク（任意、maxLength 64、プレースホルダ「例: task-02」）、判断してほしいこと（必須、textarea maxLength 500）、選択肢（任意・1行に1つ・最大5つ）、出典（`GET /api/dfi/sources` の読める資料から複数選択）、判断の種類（既定 `verification_scope_change`）、当てはまる条件（リスクフラグ）、回答がほしい期限（datetime-local、既定=現在+2日）を持たなければならない。 出典 `W/features/dfi/new-request-form.tsx:22-23,43-45,195-291`
- WEBM-167 [制約・不変条件] 選択肢の検証: 空行・前後空白は除去、6件以上は「選択肢は 5 つまでです。」、重複は「同じ選択肢が重複しています。」、1つが500文字超は「1 つの選択肢は 500 文字までです。」とし、問題があれば `role="alert"` で表示して作成を無効にしなければならない。 出典 `new-request-form.tsx:22-41,109-113,237-241`
- WEBM-168 [制約・不変条件] 「下書きとして作る」は、質問（trim 後）・案件（trim 後）・期限が非空で、選択肢に問題が無く、送信中でないときのみ有効とし、`POST /api/dfi/requests {decisionType, dueAt(ISO), options, sourceRefs, projectRef, question, riskFlags, taskRef(trim 後が非空のときのみ)}` を送らなければならない。注記「提出するまで、ほかの人には見えません。」 出典 `new-request-form.tsx:212-241,277-288`
- WEBM-169 [機能] 作成成功時は質問・リスク・選択肢・出典をクリアし（案件・タスク・種類・期限は保持）、依頼一覧を再取得し、作成した依頼を詳細として選択しなければならない。失敗は `dfiErrorText(..., "依頼を作れませんでした。")`。 出典 `new-request-form.tsx:224-235,272-276`, `dfi-workspace.tsx:366-368`
- WEBM-170 [プライバシー][UI] 入力欄の注意「健康・家庭の事情、面談や相談の内容、性格や感情についての推測、顧客や社員の実名は書かないでください。合成データの範囲で使います。」を表示しなければならない（HC-T3）。 出典 `new-request-form.tsx:95-97`
- WEBM-171 [UI][制約・不変条件] 「当てはまる条件（あれば）」には「1 つでも選ぶと、この道具では記録せず、正式な承認の導線に回します。」を表示しなければならない（契約・予算・人事・個人情報・セキュリティは記録対象外）。 出典 `new-request-form.tsx:157-161`
- WEBM-172 [UI][プライバシー] 出典の選択肢は「あなたが読める資料から選ぶ」、無ければ「添付できる出典はありません。」、取得失敗は `dfiErrorText(..., "出典を読み込めませんでした。")`。 出典 `new-request-form.tsx:114-125`

### 3.3 依頼一覧・作業・集計・監査

- WEBM-173 [UI] 依頼一覧「依頼の一覧」は `GET /api/dfi/requests` を表示し、「自分の依頼と、自分の立場で審査できる依頼だけが出ます。期限の近い順です。」の注記、列（判断してほしいこと／状態／担当／期限／あなたの立場）、質問は40文字超を「…」で省略、判断の種類名、状態バッジ、担当ロール名（無ければ「—」）、期限と期限超過バッジ（⏰ 期限超過）、立場（「自分の依頼」/「審査できる」/「—」）を表示し、0件は「いま見られる依頼はありません。」、ロード中「読み込み中…」を表示しなければならない。行の質問ボタンは `aria-pressed` で選択状態を示し、クリックで詳細を開く。 出典 `dfi-workspace.tsx:227-316`
- WEBM-174 [UI][制約・不変条件] 作業パネル「判断を待つ間に進められる作業」は `GET /api/dfi/tasks` を読み取り専用で表示し、「作業の種類を PL が指定していないものは、推測せずに止めます。進めてよいかの確認ではなく、判断の結果として扱うこともありません。」を示し、列（作業／種類／いまの扱い／待っている判断）で、種類は「準備作業（PL が指定）」「判断の結果に依存する作業」「未指定（PL の指定待ち）」、扱いは「判断を待たずに進められる準備作業」✓／「判断を待つ」⚑／「依存が不明のため止める」✕／「判断待ちなし」を表示し、待っている判断があれば「依頼を開く」で詳細を開かなければならない。既定は「止める」（準備作業と明示されたものだけ進められる）。 出典 `dfi-workspace.tsx:81-149`, `W/features/dfi/labels.ts:25-35`
- WEBM-175 [制約・不変条件][プライバシー] 集計「判断の種類ごとの集計」は `GET /api/dfi/analytics` を表示し、「判断の種類ごとの集計だけです。人・役割・審査者ごとの数字は作りません。少数のセルは、人が特定されないよう非表示にします。全体の合計は、非表示のセルを逆算できてしまうため出しません。」を明示し、列（提出/審査中/記録済み/取下げ/期限超過/エスカレーション/記録までの時間の中央値（時間））、`suppressed` のセルは行全体を「件数が少ないため、人が特定されないよう非表示にしています。」、値が null の数値は「非表示」、中央値 null は「—」、`notice` があれば `role="note"` で表示し、0件は「集計できる依頼がまだありません。」とし、合計行・人別・順位は出してはならない。 出典 `dfi-workspace.tsx:151-225`, `W/lib/api/dfi.ts:293-310`, `W/tests/dfi-analytics.test.tsx:77`
- WEBM-176 [権限][プライバシー] 管理者の監査パネル「アクセスの記録（監査）」は `GET /api/dfi/audit?limit=100` を表示し、「管理者が見られるのは、この記録だけです。依頼の中身は見られません。許可されなかった操作も残り、書かれた本文は保存されません。」と、列（日時/ロール/操作者/操作/結果/対象）、結果は「✓ 許可」「✕ 拒否」、操作名（依頼の作成/自分の依頼の操作/審査の操作/監査ログの閲覧/依頼の閲覧）を表示しなければならない。 出典 `dfi-workspace.tsx:31-79`, `W/features/dfi/labels.ts:100-106`, `dfi.ts:367-375`

### 3.4 依頼詳細・操作

- WEBM-177 [機能] 詳細は `GET /api/dfi/requests/{id}` を表示し（`role="region"` aria-label「依頼の詳細」）、状態バッジ、「あなたの依頼」または「依頼者: <ID>」、サーバ提供の免責文 `disclaimer`（`role="note"`）、Decision Brief（判断してほしいこと/判断の種類/案件・タスク/期限＋超過バッジ/選択肢（無ければ「登録なし」）/出典（無ければ「添付なし」）/条件（無ければ「なし」）/版「第 n 版」/分類（ポリシー版）/理由/まだ確認が必要なこと（無ければ「登録された条件はありません」）/審査者からの一言）を表示しなければならない。 出典 `W/features/dfi/request-detail.tsx:48-144,265-285`
- WEBM-178 [UI] 分類の表示は、未提出（分類なし）は「提出すると分類されます。」、`needs_policy_review` は「未確定（ポリシーの確認が必要）」、分類済みは判断レベルラベル、末尾に「（担当: <ロール> / 次の担当: <ロール>）」。出典に関する注記「出典は、あなたが読める資料だけを表示します。権限が外れた資料は、その時点で表示されなくなります。」 出典 `request-detail.tsx:103-141`
- WEBM-179 [UI][制約・不変条件] 依頼者本人には、審査不能の説明を表示しなければならない: ポリシー未確定は「該当するポリシーが無い（または衝突している）ため、この道具では審査できません。ポリシーの確認が必要です。」、L4 は「正式な承認の導線に回す種類のため、この道具では記録できません。」 出典 `request-detail.tsx:38-46,289-293`
- WEBM-180 [権限][機能] 依頼者本人の操作: 下書き（draft）は「提出する」（`POST …/submit`）と「取り消す」（`…/cancel`）、情報追加待ち（needs_information）は「情報を足して再提出する」でフォームを開き、「修正して再提出する」（`…/resubmit` に `{decisionType, dueAt(ISO), options, question, riskFlags, sourceRefs}`）、審査待ち/情報追加待ち/エスカレーション依頼中は「取り下げる」（`…/withdraw`）を提供しなければならない。再提出は質問・期限が非空かつ選択肢に問題が無いときのみ有効。 出典 `request-detail.tsx:295-388`
- WEBM-181 [制約・不変条件] エスカレーション「期限超過のため、次の担当に依頼する」は、審査待ちかつ期限超過（`overdue`）のときだけ押せ（`POST …/escalate {reason:"due_date_passed"}`）、期限内は「期限を過ぎると、次の担当に依頼できます。待つだけでは合意にはなりません。」を表示しなければならない。待つだけで合意とみなしてはならない。 出典 `request-detail.tsx:371-386`
- WEBM-182 [権限] 審査操作（`canReview` が真の閲覧者のみ）: 「合意を記録する」（`POST …/record-agreement {expectedRevision}`）、「見送りを記録する」（`…/record-decline {expectedRevision, reason}`）、「情報を依頼する」（`…/request-info {reason}`）。見送り・情報依頼は理由（trim 後非空、textarea maxLength 500、ラベル「理由・コメント（見送りと情報の依頼では必須）」）が無い間は無効とし「理由を入力すると、見送りと情報の依頼ができます。」を表示しなければならない。進行中は全ボタン無効。 出典 `request-detail.tsx:390-449`
- WEBM-183 [UI][制約・不変条件] 審査欄には「ここで記録するのは『判断の記録』です。正式な承認ではなく、ほかのシステムへは何も送られません。」を表示し、委任（`viaDelegation`）に基づく審査の場合は追加で「記録された委任（<ID>）に基づく、代理としての審査です。委任の範囲は案件・レベル・期間で限られ、記録には代理であることが残ります。」を表示しなければならない。 出典 `request-detail.tsx:390-399`
- WEBM-184 [機能] 閲覧者が依頼者でも審査可でもなければ「いまできる操作はありません。」を表示しなければならない。操作失敗は `dfiErrorText(..., "操作に失敗しました。")`。 出典 `request-detail.tsx:451-458`
- WEBM-185 [機能] 操作成功時は理由・再提出フォームをクリアし一覧を再取得する。依頼者本人（`isMine`）の場合は詳細と履歴を再取得、審査者の場合は応答を保持して詳細を固定し、「操作を記録しました。状態が変わったため、この画面はここで固定されます。最新の状態は一覧から開き直してください。審査が終わった依頼は、依頼者だけが見られます。」を `role="status"` で表示しなければならない（審査後は審査者の閲覧対象から外れるため再取得しない）。 出典 `request-detail.tsx:209-241,279-283`
- WEBM-186 [UI][プライバシー] 状態の履歴は依頼者本人にのみ表示し（`GET …/{id}/history`）、列（日時/操作/操作者（代理なら「代理（委任 <ID>）」）/状態の変化「旧→新」/版）、操作名（提出/再提出/取下げ/取消し/エスカレーション依頼/合意を記録/見送りを記録/情報を依頼）、0件「まだ提出されていません。」、注記「履歴には、いつ・誰が・どの状態に変えたかだけを残します。書かれた問いや理由の本文は残しません。」を表示しなければならない。 出典 `request-detail.tsx:146-205,461`, `W/features/dfi/labels.ts:89-98`
- WEBM-187 [エラー処理] 詳細の取得失敗（固定前）は `role="alert"` で `dfiErrorText(..., "依頼を読み込めませんでした。")`、取得中は `role="status"`「読み込み中…」。依頼詳細は選択ID変更ごとに再マウント（`key={selected}`）。 出典 `request-detail.tsx:243-255`, `dfi-workspace.tsx:374`
- WEBM-188 [エラー処理][制約・不変条件] 競合時は版番号 `expectedRevision` を送って楽観排他とし、`DFI_REQUEST_REVISED` では WEBM-031 の文言（最新の内容を見直す）を表示しなければならない。 出典 `request-detail.tsx:413-431`, `dfi.ts:381-409,210-217`
- WEBM-189 [非機能] 各一覧・詳細のクエリは `staleTime: 0`（常に再取得）、識別ヘッダ（X-DFI-Actor/Role）は各リクエストごとに現在値で付与しなければならない。 出典 `dfi-workspace.tsx:35,85,155,237`, `dfi.ts:193-195`

---

## 4. TCI（チームの文脈） `/tci`

### 4.1 全体構成・案件選択

- WEBM-190 [機能] ページは `fetchTciFeatures` で表示を切り替える: 取得中「読み込み中…」、`tci=false` は `role="note"`「この環境では、チームの文脈は、まだ有効になっていません。」、`tci=true` のみ本体を表示しなければならない。 出典 `W/features/tci/tci-workspace.tsx:560-601`
- WEBM-191 [UI][制約・不変条件] ヘッダは kicker「TEAM CONTEXT · チームの文脈」、h1「案件の文脈と、役立つ資料」、操作者切替、バッジ「Shadow Mode」「合成データ」を表示し、導入文「自分が参加している案件の、目的・担当・決まっていること・必読資料を、出典つきで見られます。ここでの表示は、評価や配置には使われません。」を表示しなければならない。 出典 `tci-workspace.tsx:570-600`
- WEBM-192 [権限][UI] 操作者切替は `role="group"` aria-label「操作者の切替（デモ用）」、`<select aria-label="表示する人">`（メンバー 01〜04（デモ））で、変更時は `setTciActor`（sessionStorage `tci-actor` と変更イベント）を呼び、ページはリロードせず、クエリキーに actor を含めて再取得しなければならない。 出典 `tci-workspace.tsx:47-78`, `tci.ts:138-145`
- WEBM-193 [機能] 案件一覧は `GET /api/tci/me/projects`、0件は `role="note"`「あなたが参加している案件は、見つかりませんでした。」、取得失敗は `tciErrorText(..., "読み込みに失敗しました。")`。案件が2件以上のときのみ `<select aria-label="案件">` を表示し、選択が無効なら先頭案件を既定とする。案件・操作者が変わるとブリーフと資料パネルを再マウントしなければならない（`key`）。 出典 `tci-workspace.tsx:505-558`

### 4.2 ブリーフ（これまでの経緯）

- WEBM-194 [機能] ブリーフは `GET /api/tci/projects/{id}/brief` を `staleTime: 0` で取得し、見出し「<案件名>：これまでの経緯」と、ブロック5種（goal_and_context ●, my_assignments ○, decisions ◆, must_read ▲, review_method ■、記号は `aria-hidden`）を `<section aria-labelledby>` で表示しなければならない。各項目の末尾に「出典: <title>・版 <version>・更新 <updatedAt>」を付ける。 出典 `tci-workspace.tsx:39-45,80-150`
- WEBM-195 [制約・不変条件] 項目が無いブロックは `note` があればその文、無ければ「情報未確認」を表示しなければならない（出典のないことは書かない）。説明「各項目に、出典・版・更新日を付けています。出典のないことは書かず、「情報未確認」と表示します。」、末尾に API の `disclaimer` と「方針 <policyVersion>・<asOf> 時点」を表示する。 出典 `tci-workspace.tsx:109,139-147`
- WEBM-196 [エラー処理] ブリーフ取得中は `role="status"`「読み込み中…」、失敗は `role="alert"` で `tciErrorText(..., "読み込みに失敗しました。")`。 出典 `tci-workspace.tsx:122-133`

### 4.3 役立つ資料（レコメンド）・反応

- WEBM-197 [機能] 資料パネル「あなたの担当に役立つ資料」は `GET /api/tci/projects/{id}/recommendations` と `GET /api/tci/projects/{id}/feedback` を取得し、各カードに種別ラベル（itemLabel）・タイトル、理由コードタグ（KNOWLEDGE_REUSE「再利用できる資料」、PROJECT_ONBOARDING「参画したばかり」、TASK_SKILL_RELEVANCE「担当スキルに関連」）と理由文、`reuseStatus==="permitted"` のとき「再利用が承認済みの資料です。」、出典（title・版・更新）と有効期限（`expiresAt` があれば「・<日付> まで」）を表示しなければならない。 出典 `tci-workspace.tsx:33-37,201-234,320-332,451-471`
- WEBM-198 [制約・不変条件][UI] 説明文「あなたの担当と、再利用が承認された資料の組み合わせだけを出します。人どうしを比べたり、並べたりはしません。見つかったことは、承認の代わりになりません。」を表示しなければならない。画面に スコア/ランキング/順位/人気/相性/成功確率/★/おすすめ度 の語を使ってはならない（テストで検査）。 出典 `tci-workspace.tsx:368-370`, `W/tests/tci-workspace.test.tsx:217-221`, `W/tests/tci-feedback.test.tsx:485-489`
- WEBM-199 [UI] 候補が0件のときは「いま、出せる資料はありません。」、取得中「読み込み中…」、失敗は `tciErrorText(..., "読み込みに失敗しました。")`、`hasMore` が真のとき「ほかにも候補があります。表示は 5 件までです。」を表示しなければならない（件数上限5はサーバ側で適用）。 出典 `tci-workspace.tsx:438-476`
- WEBM-200 [機能][アクセシビリティ] 各カードに「なぜこれが出ていますか」ボタン（`aria-expanded`、開くと「理由を閉じる」）を設け、開いたときのみ `GET /api/tci/recommendations/{id}/explanation` を取得し、理由行（`why[]`）と未確認事項（`unknownFields[]`）を表示しなければならない。取得中「読み込み中…」、失敗は `tciErrorText(..., "理由を表示できませんでした。")`。 出典 `tci-workspace.tsx:152-186,236-244`
- WEBM-201 [機能][プライバシー] 各カードに反応ボタン3種（`role="group"` aria-label「『<タイトル>』への反応」）「役に立った」(useful)「不要」(not_needed)「誤情報」(wrong_info) を表示し、付与済みラベルのボタンに `aria-pressed=true`、保存中はそのカードのボタンを無効にし、押下で `PUT /api/tci/recommendations/{id}/feedback {label}` を送らなければならない。成功後はフィードバックと候補を再取得する。失敗は `tciErrorText(..., "反応を保存できませんでした。")`。 出典 `tci-workspace.tsx:188-194,245-261,343-347,422-426`
- WEBM-202 [制約・不変条件] 反応「誤情報」を付けた資料は、本人の一覧から隠れ、ほかの反応（役に立った/不要）では表示は変わらないものとし、成功時に「『<タイトル>』を、あなたの一覧から隠しました。下の『隠した資料』から戻せます。」を `role="status"` で表示しなければならない。反応は本人にのみ保存され、人の評価や配置には使わない。 出典 `tci-workspace.tsx:372-374,432-437`
- WEBM-203 [プライバシー][UI] 注記「『役に立った』『不要』『誤情報』は、あなただけに保存します。資料についての反応で、人の評価や配置には使いません。『誤情報』を付けた資料は、あなたの一覧から隠れます。ほかの人の一覧は変わらず、下の『隠した資料』からいつでも戻せます。ほかの反応では、表示は変わりません。」と、保持期間の注記「反応は、最後に更新してから 90 日を過ぎたものを、運用者が消します（期間は仮置きです）。自分で消すこともできます。」を表示しなければならない（90日は仮置き・実削除はサーバ/運用側）。 出典 `tci-workspace.tsx:372-378`
- WEBM-204 [機能] 「隠した資料（n 件）」は、候補応答の `hidden` が1件以上のときだけ `<details>` で表示し、説明「『誤情報』と付けて、あなたの一覧から隠した資料です。ほかの人の一覧には、そのまま出ています。」、各行に種別ラベル・タイトルと「一覧に戻す」（aria-label「『<タイトル>』を一覧に戻す」、`DELETE /api/tci/recommendations/{id}/feedback`）を持たなければならない。戻し中は無効、失敗は `tciErrorText(..., "表示に戻せませんでした。")`。 出典 `tci-workspace.tsx:477-500,349-352,427-431`
- WEBM-205 [機能][プライバシー] 「自分の反応をすべて消す」は確認フローを持たなければならない: 押下で確認状態に入り（直前の削除結果をリセット）、「これまでの反応をすべて消します。隠した資料は、一覧に戻ります。」と「消す」「やめる」を表示し、「消す」で `DELETE /api/tci/me/feedback` を送り（実行中は両ボタン無効）、成功時に確認状態を閉じ、`give`/`restore` の状態をリセットし、フィードバックと候補を再取得して `role="status"`「これまでの反応を、すべて消しました。」を表示する。「やめる」は確認を閉じるのみ。失敗は `tciErrorText(..., "反応を消せませんでした。")`。 出典 `tci-workspace.tsx:348,353-361,379-421`, `tci.ts:336-346`
- WEBM-206 [機能] 表示する種類の設定（「一覧に出す種類」fieldset）は `GET /api/tci/me/settings` を取得し、チェックボックス「資料・テンプレート」(knowledge)「参画時の必読資料」(work) を表示、切替ごとに `PUT /api/tci/me/settings {shownKinds}`（現在の選択を反転した配列）を送り、保存中は fieldset を無効にし、成功後に設定と候補を再取得しなければならない。失敗は `tciErrorText(..., "保存できませんでした。")`、設定取得失敗は「表示の設定を読み込めませんでした。」。 出典 `tci-workspace.tsx:196-199,266-318`, `tci.ts:107-109,357-365`
- WEBM-207 [プライバシー][制約・不変条件] 設定の注記「あなたの一覧にだけ効きます。ほかの人の一覧は変わりません。通知は送りません（通知の仕組みは、まだありません）。」を表示しなければならない。 出典 `tci-workspace.tsx:308-310`
- WEBM-208 [データ] TCI の応答は常に `dataClass:"synthetic"` と `mode:"shadow"`（ブリーフ・候補）として型付けされ、`disclaimer` を含む。UIはブリーフの免責文を表示する（候補/説明の免責文は API 型にあるが UI では参照しない）。 出典 `W/lib/api/tci.ts:32-43,62-82`, `tci-workspace.tsx:145-147`
- WEBM-209 [非機能] TCI の全クエリは `staleTime: 0` で、キーに actor（と projectId）を含め、操作者の切替で他人のキャッシュを使い回してはならない。 出典 `tci-workspace.tsx:118-120,155-157,270-273,324-332,508-511`

---

## 5. コードから読み取れない／曖昧な点

1. **認証エラーコードの不一致の可能性**: プロキシが本番demoで返すのは `AUTH_NOT_CONFIGURED`（`identity-forward.ts:85-90`）だが、クライアントの専用文言は `TSTE_/DFI_/TCI_AUTH_NOT_CONFIGURED`（`tste.ts:578`, `dfi.ts:226`, `tci.ts:176`）に対応。プロキシ発のコードでは専用文言ではなく 401 の汎用文言（「ロールが指定されていません。」等）になる。API側が `*_AUTH_NOT_CONFIGURED` を返す前提と思われるが、コードからは確認できない。
2. **TSTE 汎用プロキシのメソッド制限なし**: `/api/tste/[...path]` はパスのみ判定し GET/POST/PUT をすべて通す（`route.ts:22-24,38-40`）。DFI/TCI のように「メソッド+パス」では絞っていない。実際の許可はAPI側に依存。
3. **画面ガードの不統一**: `useCanUse` は scenarios/replanning/projects/overview のみで使用。decisions・audit・me は使わず、不許可ロールでもクエリが発行され得る（サーバが403を返す前提）。me は `role==="member"` で自前に判定。
4. **seed の上限**: 非負整数以外は 0 に丸めるが、上限や桁数の検証はない（`scenario-studio.tsx:169-177`）。
5. **条件パネルの再適用**: 初期値の除外は `roleId===null` のみ復元するため、Role指定の除外（`exclusions[].roleId` 非null）が元 run にあっても UI 上は保持されず、再計算時に落ちる可能性がある（`condition-panel.tsx:46-52`）。意図かは不明。
6. **支援依頼の一括送信**: 下書きを逐次送信し、途中で失敗すると以降は送らず（既送分はサーバに残る）、成功件数は表示されない（`scenario-studio.tsx:150-167`）。冪等性・ロールバックは不明。
7. **「キャリアの希望は5つまで」**: ラベルのみで、クライアント側の件数検証はない（maxLength 2500 のみ）。レビュー回数・上限時間の非数値/負数の検証も限定的（上限時間は `>0` のみ、レビュー回数は検証なし）。
8. **TCI の 5 件上限・90日保持**: 文言のみで、クライアントに強制ロジックはない（サーバ/運用依存）。90日は「仮置き」と明記。
9. **DFI の `projectRef` 既定 `project-demo-a`・TCI のデモ操作者4名**: 固定のデモ値。実運用での取得元は不明。
10. **/dfi・/tci へのナビゲーション**: AppRail に導線がない。公開方法（直リンク/別導線）は不明。
11. **多言語**: これら3モジュールの文言は日本語リテラル直書きで、`lib/i18n/translations.ts` を使っていない。
12. **audit 画面の admin 限定**: UI 上は SCREENS_BY_ROLE で admin のみだが、コンポーネント内に専用ガードがない。DFI の監査は `role==="admin"` で表示を切り替えるだけで、APIの権限はサーバ依存。
13. **DFI 審査後の固定表示**: 審査者が操作後に詳細を固定する理由（審査終了後は依頼者だけが見られる）はUIコメント・文言から読み取れるが、サーバ側の可視性ルールは本調査範囲外。
14. **TSTE features 取得**: `/api/tste/features` は認証不要の独立ルートだが、クライアントは識別ヘッダ付きで呼ぶ（`tste.ts:1005`）。ヘッダが必要か不要かは不明。
15. **`useFeatures` が未判明の間**: `capabilityGraph:false` として扱うため、初回描画で追加セクションが後から出現する（ちらつき）。仕様として許容かは不明。
16. **ローカルストレージ/セッションストレージ**: これら3モジュールが使うキーは sessionStorage の `tste-role`, `tste-actor`, `dfi-role`, `dfi-actor`, `tci-actor` のみ。localStorage 利用はない（`lib/browser-storage.ts` の `nc_project_skill_names`、`lib/insight-dismissals.ts` の `nc_insight_dismissals` は他機能用で本領域外）。
17. **オリジン検査の本番設定**: `NETWORK_COMPASS_ALLOWED_ORIGINS` の具体値、リバースプロキシ配下でのオリジン一致条件はコードからは不明。
