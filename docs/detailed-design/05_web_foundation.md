# 05 Web の基盤（apps/web）詳細設計

この章は、Next.js の Web アプリ（`apps/web`）の土台をコードから読み直して書いたものです。各機能の画面の中身はほかの章に任せ、ここでは次を扱います。

- アプリの外枠（`app/layout.tsx`、`app/providers.tsx`）と全ページの一覧
- 中継（BFF）。`app/api/**/route.ts` の全ルートハンドラと `lib/server/**`
- クライアントのデータ層。`lib/api/*.ts`（自動生成以外）
- 共通 UI。`features/shared/**`、`lib/i18n`、ブラウザ保存領域、CSS とデザイントークン
- 全体に共通する振る舞い（エラー、読み込み中、空、アクセシビリティ、レスポンシブ）

書き方の約束:

- 引用は `apps/web/` からの相対パスで `path:line` と書きます（例 `lib/server/api-proxy.ts:7`）。リポジトリ直下のファイルは `../../` を付けずに「リポジトリ直下の `tests/e2e/...`」と書きます。
- 値はコードにある値をそのまま書きます。コードから読み取れないことは「不明」と書きます。
- 本人確認（OIDC、ヘッダの扱い）の考え方は 02 章が詳しく扱います。この章では BFF の仕組みとして、何をどう転送するかを書きます。

---

## 1. 範囲と構成

### 1.1 ディレクトリの地図

```
apps/web/
├─ app/                         Next.js App Router
│  ├─ layout.tsx                ルートレイアウト（CSS 12 本の読込、合成データ帯、Providers）
│  ├─ providers.tsx             QueryClient と LocaleProvider
│  ├─ page.tsx                  "/" → HomeScreen
│  ├─ <route>/page.tsx          37 ページ（第 2 節）
│  ├─ api/**/route.ts           BFF のルートハンドラ 59 本（第 3 節）
│  ├─ globals.css               トークンと大半の画面の CSS（6372 行）
│  └─ shell.css ほか 10 本       外枠と領域ごとの CSS（第 7 節）
├─ features/                    画面ごとの部品（各章で扱う）
│  └─ shared/                   app-rail.tsx / nav-model.ts / nav-icons.tsx / synthetic-banner.tsx
├─ lib/
│  ├─ api/                      ブラウザ側のデータ取得 23 モジュール + generated/
│  │  └─ generated/             OpenAPI からの型（index.ts 468 行、types.gen.ts 6126 行）
│  ├─ server/                   BFF の共通処理 9 ファイル
│  ├─ i18n/                     locale-context.tsx / translations.ts
│  ├─ browser-storage.ts
│  ├─ insight-dismissals.ts / next-action-dismissals.ts
│  └─ recommendation-limit.ts
├─ public/avatars/              合成データの顔写真 33 枚（a001.jpg …）
├─ tests/                       Vitest（jsdom）
├─ next.config.ts               output: "standalone"、画像の許可ホスト api.dicebear.com
├─ openapi-ts.config.ts         型生成の設定
└─ vitest.config.ts
```

主な依存（`package.json`）: `next` 16.3.0、`react` / `react-dom` 19.2.8、`@tanstack/react-query` 5.101.4、`graphology` 0.26.0、`sigma` 3.0.3。開発用に `@hey-api/openapi-ts` 0.99.0、`vitest` 4.1.10、`typescript` 6.0.3、`eslint` 9.39.5。エンジンは Node `>=24 <25`、pnpm `>=10 <11`。

`next.config.ts` は `output: "standalone"` と、`next/image` の外部画像の許可ホスト `https://api.dicebear.com` だけを設定しています。middleware（`middleware.ts` / `proxy.ts`）、`not-found.tsx`、`error.tsx`、`loading.tsx` はありません。

### 1.2 実行時の流れ

```mermaid
flowchart LR
  subgraph Browser["ブラウザ"]
    P["page.tsx<br/>(app/**)"] --> F["features/**<br/>画面部品"]
    F --> Q["TanStack Query<br/>useQuery / useMutation"]
    Q --> L["lib/api/*.ts<br/>fetch('/api/...')"]
    F --> S["lib/browser-storage ほか<br/>localStorage / sessionStorage"]
  end
  subgraph Next["Next.js サーバ（BFF）"]
    R["app/api/**/route.ts"] --> C["lib/server/*-proxy.ts<br/>許可表・Origin・本人ヘッダ"]
    C --> AP["lib/server/api-proxy.ts<br/>proxyNetworkCompassApi"]
    R --> FE["/api/&lt;ctx&gt;/features<br/>環境変数を読むだけ"]
    R --> SE["/api/session/*<br/>oidc-login.ts"]
  end
  L -->|"同一オリジン HTTP"| R
  AP -->|"NETWORK_COMPASS_API_INTERNAL_URL<br/>既定 http://127.0.0.1:8000"| API["FastAPI<br/>/api/v1/**"]
  SE -->|"code→token 交換"| IDP["本人確認の提供者（OIDC）"]
```

ブラウザは FastAPI を直接呼びません。すべて同一オリジンの `/api/...` を呼び、Next.js のルートハンドラが FastAPI の `/api/v1/...` に転送します。転送先は環境変数 `NETWORK_COMPASS_API_INTERNAL_URL`、無ければ `http://127.0.0.1:8000` です（`lib/server/api-proxy.ts:5`、`:11-13`）。リポジトリ直下の `docker-compose.yml:68` では `http://api:8000` が設定されています。

### 1.3 ルートレイアウトと Providers

`app/layout.tsx`:

| 行 | 内容 |
|---|---|
| `app/layout.tsx:4-15` | CSS を 12 本、この順で読み込む: `globals.css` → `shell.css` → `tci.css` → `privacy.css` → `continuity.css` → `dfi.css` → `growth.css` → `journal.css` → `collaboration.css` → `team-design.css` → `recommendations.css` → `work-hub.css` |
| `app/layout.tsx:19-22` | `metadata`: `title: "Network Compass"`、`description: "人とのつながりを思い出し、育てるためのNetwork Compass"` |
| `app/layout.tsx:28` | `<html lang="ja">`（固定。言語を英語に切り替えても変わらない） |
| `app/layout.tsx:30-47` | `<noscript>`: 赤帯（`#dc2626`、`position: fixed`、`zIndex: 9999`）で「JavaScriptが無効です。ブラウザのJavaScript設定を有効にしてください。」 |
| `app/layout.tsx:48-51` | `<AppProviders>` の中に `<SyntheticModeBanner />` と `children` |

`app/providers.tsx`（クライアントコンポーネント）:

| 行 | 内容 |
|---|---|
| `app/providers.tsx:9-21` | `QueryClient` を `useState` で 1 度だけ作る。既定値: `networkMode: "always"`、`refetchOnWindowFocus: false`、`retry: 1`、`staleTime: 60_000`（60 秒） |
| `app/providers.tsx:24-26` | 外側が `LocaleProvider`、内側が `QueryClientProvider` |

`mutations` の既定値は設定していません。`QueryClient` のエラー時の共通処理（`onError` など）もありません。エラーの表示は各画面が持ちます（第 8 節）。

外枠（左のナビ）はレイアウトには入っていません。各画面の部品が自分で `<div className="app-shell"><AppRail /><main>…</main></div>` を組み立てます（第 5 節）。

---

## 2. ルーティング（全ページ一覧）

`app/**/page.tsx` は 37 本です。ページファイルの多くは機能部品を 1 つ返すだけです。「機能フラグ」は、その画面の中身が出るかどうかを決める `/api/<ctx>/features` の値です。ページ自体はフラグに関係なく常に存在し、フラグが切れていると画面の中に「この環境では…まだ有効になっていません。」が出ます（第 8.3 節）。

| # | URL | ファイル | 描く部品 | 機能フラグ・表示条件 | 備考 |
|---|---|---|---|---|---|
| 1 | `/` | `app/page.tsx:3-5` | `HomeScreen`（`features/home/home-screen`） | ページ自体は無し。中の作業ハブが `tci`・`dfi` を読む（`features/home/work-hub.tsx:140-150`） | |
| 2 | `/admin` | `app/admin/page.tsx:3-5` | `AdminView`（`features/admin/admin-view`） | 無し。画面が全フラグを読み取り専用で表示（`lib/api/admin.ts:82-101`） | |
| 3 | `/collaboration` | `app/collaboration/page.tsx:3-5` | `CollaborationHub` | 無し。Re:Align の案内だけ `tste` の `v3Scenarios` を読む（`features/collaboration/collaboration-hub.tsx:40-56`） | |
| 4 | `/collaboration/communication` | `app/collaboration/communication/page.tsx:3-5` | `CommunicationBridge` | 無し | |
| 5 | `/collaboration/leadership` | `app/collaboration/leadership/page.tsx:3-5` | `LeadershipStudio`（`features/leadership/leadership-studio`） | 無し | |
| 6 | `/connect` | `app/connect/page.tsx:3-5` | `ConnectView` | 無し | |
| 7 | `/dfi` | `app/dfi/page.tsx:3-5` | `DfiWorkspace` | `dfi`（`features/dfi/dfi-workspace.tsx:256-260`、`:285-289`） | |
| 8 | `/dfi/analytics` | `app/dfi/analytics/page.tsx:9-11` | `AnalyticsView` | `dfi` かつ `analytics`。さらに DFI ロールが `pl` か `sponsor`（`features/dfi/analytics-view.tsx:117-122`） | `metadata.title` = 「判断の流れの集計 — Network Compass」 |
| 9 | `/dfi/continuity` | `app/dfi/continuity/page.tsx:9-11` | `ContinuityView` | `dfi` | title「判断待ちの間の業務 — Network Compass」 |
| 10 | `/dfi/policies` | `app/dfi/policies/page.tsx:9-11` | `PoliciesView` | `dfi` | title「判断の規則と委任 — Network Compass」 |
| 11 | `/governance` | `app/governance/page.tsx:3-5` | `GovernanceView` | 無し。文脈ごとにフラグを読み、切れている文脈は「この環境では有効になっていません。」 | |
| 12 | `/growth` | `app/growth/page.tsx:3-5` | `GrowthView` | `growth`（`features/growth/growth-view.tsx:303`） | |
| 13 | `/growth/journal` | `app/growth/journal/page.tsx:3-5` | `JournalView` | `journal`（`features/journal/journal-view.tsx:307`） | |
| 14 | `/growth/review` | `app/growth/review/page.tsx:3-5` | `AiOutputReview`（`features/review/ai-output-review`） | 無し | |
| 15 | `/network` | `app/network/page.tsx:3-5` | `NetworkScreen` | 無し | |
| 16 | `/network/health` | `app/network/health/page.tsx:3-5` | `NetworkHealthView` | 無し | |
| 17 | `/people` | `app/people/page.tsx:6-19` | `ExploreView` | 無し。中の分類の一部が `tci` を読む（`features/explore/discovery-categories.tsx:59-63`） | サーバコンポーネント。`?organizationId=` が UUID 形式（`app/people/page.tsx:3-4`）のときだけ `initialOrganizationId` に渡し、それ以外は `null` |
| 18 | `/people/[personId]` | `app/people/[personId]/page.tsx:51-322` | ページ自身が描く（クライアントコンポーネント） | 無し | 第 2.1 節 |
| 19 | `/project` | `app/project/page.tsx:5-7` | なし | — | `redirect("/tste/scenarios")`。旧「チーム探し」の置き換え |
| 20 | `/ramp` | `app/ramp/page.tsx:3-5` | `NetworkRampView` | 無し | ナビに項目が無い |
| 21 | `/recommendations` | `app/recommendations/page.tsx:9-11` | `RecommendationStudio` | 無し。一部が `tci` を読む（`features/recommendations/recommendation-studio.tsx:319`） | title「おすすめ — Network Compass」 |
| 22 | `/scout` | `app/scout/page.tsx:9-11` | `ScoutView` | 無し | title「スカウト — Network Compass」 |
| 23 | `/settings` | `app/settings/page.tsx:9-11` | `SettingsView` | 無し | title「設定 — Network Compass」 |
| 24 | `/settings/privacy` | `app/settings/privacy/page.tsx:9-11` | `PrivacyView` | 無し。チーム・案件の欄が `tci` を読む（`features/settings/privacy-view.tsx:194`） | title「公開範囲と同意 — Network Compass」 |
| 25 | `/tci` | `app/tci/page.tsx:3-5` | `TciWorkspace` | `tci`（`features/tci/tci-workspace.tsx:580`、`:608`） | |
| 26 | `/tci/assets` | `app/tci/assets/page.tsx:3-5` | `AssetLibraryView` | `tci`（`features/tci/asset-library.tsx:163`、`:191`） | |
| 27 | `/team-design/work` | `app/team-design/work/page.tsx:3-5` | `WorkDesign` | 無し | |
| 28 | `/team-improvement/rules` | `app/team-improvement/rules/page.tsx:3-5` | `RuleEvolution` | 無し | |
| 29 | `/tste` | `app/tste/page.tsx:14-25` | なし（`null` を返す） | — | クライアントでロールを読み、`router.replace(homeFor(role))`。サーバ側の仮のロールは `"pl"`（`app/tste/page.tsx:16-20`） |
| 30 | `/tste/audit` | `app/tste/audit/page.tsx:3-5` | `AuditView` | 無し（TSTE はフラグを持たない）。ロール `admin` 向け | |
| 31 | `/tste/capacity` | `app/tste/capacity/page.tsx:5-11` | `CapacityView` | 無し | `<Suspense fallback={null}>` で包む |
| 32 | `/tste/decisions` | `app/tste/decisions/page.tsx:5-11` | `DecisionWorkspace` | 無し | `<Suspense fallback={null}>` |
| 33 | `/tste/me` | `app/tste/me/page.tsx:3-5` | `MyPage` | 無し。ロール `member` 向け | |
| 34 | `/tste/overview` | `app/tste/overview/page.tsx:3-5` | `KpiOverview` | 無し | |
| 35 | `/tste/projects` | `app/tste/projects/page.tsx:3-5` | `ProjectStudio` | 無し | |
| 36 | `/tste/replanning` | `app/tste/replanning/page.tsx:3-5` | `ReplanningStudio` | 無し | |
| 37 | `/tste/scenarios` | `app/tste/scenarios/page.tsx:5-11` | `ScenarioStudio` | 無し | `<Suspense fallback={null}>` |

補足:

- TSTE の画面のうち根拠ネットワーク関連のパネル（`capability-graph-panel`、`capability-plan-panel`、`capability-diff-panel`、`requirement-map-panel`）は `useFeatures()` の `capabilityGraph` で出し分けます（`features/tste/use-features.ts:6-13`）。
- TSTE の画面はロールごとに使える画面が決まっています（`features/tste/tste-nav.tsx` の `SCREENS_BY_ROLE`）: `admin`→`audit`、`member`→`me`、`pl` と `staffing`→`scenarios, replanning, capacity, decisions, projects, overview`、`tno_hr`→`projects, overview`。`homeFor(role)` はその先頭の画面の URL を返します（`features/tste/tste-nav.tsx:61-64`）。
- `metadata.title` を持つページは 8 本（`dfi/analytics`、`dfi/continuity`、`dfi/policies`、`recommendations`、`scout`、`settings`、`settings/privacy`、ルートレイアウト）。ほかはルートの `"Network Compass"` のままです。

### 2.1 `/people/[personId]` ページ（ページ自身が画面を描く唯一の例）

ほかのページと違い、`app/people/[personId]/page.tsx` は `"use client"` で、データ取得と描画をページの中で行います。

| 行 | 内容 |
|---|---|
| `:11-18` | `STATE_LABEL`: `CLOSE`→深いつながり、`ACTIVE`→アクティブ、`WEAK`→薄いつながり、`DORMANT`→休眠中、`RECONNECTED`→再接続、`NEW`→新しいつながり |
| `:20-27` | `formatDate`: `Intl.DateTimeFormat("ja-JP", {year:"numeric", month:"short", day:"numeric"})`、値が無ければ「—」 |
| `:29-39` | `formatRelative`: 30 日を 1 か月として「最近」「約N ヶ月前」「約N 年Mヶ月前」 |
| `:41-49` | `initials`: 名前の末尾 2 語の頭文字 |
| `:58-65` | `useQuery({ queryKey: ["person", personId], queryFn: fetchPersonDetail })` |
| `:67-74` | `useProjectSkillNames()`（sessionStorage `nc_project_skill_names`）と人物のスキルの一致 |
| `:76-85` | 2 ホップの人なら、経路の 2 人目を共通のつながりから探して紹介者名を出す。見つからなければ「共通のつながり」 |
| `:88-90` | `<div className="app-shell"><AppRail /><main className="person-page">` |
| `:97-107` | 読み込み中: `.loading-orbit`（span 4 個）と「読み込み中…」 |
| `:109-114` | エラー: `role="alert"`「プロフィールの読み込みに失敗しました。」と `/network` へのリンク |
| `:221-228` | 紹介依頼ボタンは `disabled`、`title="近日対応予定"` |
| `:296` | 最近の接点は先頭 8 件まで |

---

## 3. 中継（BFF）設計

### 3.1 全体の方針

- ブラウザから見える API は `app/api/**/route.ts` の 59 本だけです。FastAPI の `/api/v1/...` は直接見えません。
- 転送は `lib/server/api-proxy.ts` の `proxyNetworkCompassApi` に集約されています。
- 文脈（`tste`、`dfi`、`tci`、`journal`、`growth`）ごとに専用の proxy 関数があり、Origin の確認と本人ヘッダの組み立てを行います（`lib/server/*-proxy.ts`）。
- 文脈の `[...path]` 型（catch-all）ルートは、許可表（メソッドと正規表現）に合うパスだけを通し、それ以外は `404 {"error":{"code":"NOT_FOUND"}}` を返します。
- 機能フラグ（`/api/<ctx>/features`）は FastAPI を呼ばず、Next.js サーバの環境変数を読むだけです。
- ほぼ全ルートが `export const dynamic = "force-dynamic"` で、キャッシュされません（例外: `app/api/debug-js/route.ts` と `app/api/debug-js/script/route.ts` には書かれていない）。

### 3.2 `lib/server/**` の関数

#### `lib/server/api-proxy.ts`

| 名前 | シグネチャ | 振る舞い |
|---|---|---|
| `DEFAULT_API_URL` | `"http://127.0.0.1:8000"`（`:5`） | 転送先の既定値 |
| `proxyNetworkCompassApi` | `(path: string, init?: RequestInit) => Promise<NextResponse>`（`:7-43`） | ① `NETWORK_COMPASS_API_INTERNAL_URL ?? DEFAULT_API_URL` の末尾 `/` を取る。② `fetch(apiUrl + path, { ...init, cache: "no-store", headers: { Accept: "application/json", (init.body があれば) "Content-Type": "application/json", ...init.headers } })`。③ 応答本文を `text()` で読み、状態コードはそのまま、`content-type: application/json` を付けて返す。④ 状態が 204・205・304 なら本文は `null`（`:25-26`）。⑤ `fetch` が例外を投げたら `502` と `{"error":{"code":"NETWORK_UNAVAILABLE","message":"Network service is temporarily unavailable.","requestId":"req_<UUIDのハイフン抜き>"}}`（`:31-41`） |
| `proxyWrite` | `(request: Request, path: string) => Promise<NextResponse>`（`:49-62`） | 本人ヘッダを付けない書き込み用。① `originRefusal(request)` が拒否なら即返す。② メソッドが GET・HEAD・DELETE 以外なら `request.text()` を本文にする。③ `proxyNetworkCompassApi(path, { method, body? })` |

`proxyNetworkCompassApi` は上流の応答ヘッダを 1 つも引き継ぎません。`content-type` は常に `application/json` に上書きされます。

#### `lib/server/identity-forward.ts`

| 名前 | シグネチャ | 振る舞い |
|---|---|---|
| `Context` | `"tste" \| "dfi" \| "tci" \| "journal" \| "growth"`（`:7`） | |
| `Env` | `Record<string, string \| undefined>`（`:8`） | テストで環境変数を差し替えるための型 |
| `SESSION_COOKIE` | `"nc_session"`（`:10`） | セッション Cookie の名前 |
| `SAFE_METHODS` | `GET, HEAD, OPTIONS`（`:11`） | Origin を確かめないメソッド |
| `authMode` | `(context, env?) => "oidc" \| "demo"`（`:13-21`） | `NETWORK_COMPASS_<CTX>_AUTH` を trim・小文字化して `"oidc"` なら oidc、それ以外は demo |
| `sessionToken` | `(request) => string \| null`（`:23-34`） | `cookie` ヘッダから `nc_session` を探し、値が `^[\w-]+\.[\w-]+\.[\w-]+$`（3 区切りの base64url）なら返す |
| `allowedOrigins`（非公開） | `(request, env) => Set<string>`（`:36-42`） | リクエスト URL の origin と、`NETWORK_COMPASS_ALLOWED_ORIGINS`（カンマ区切り）の各値 |
| `originRefusal` | `(request, env?) => NextResponse \| null`（`:45-56`） | 安全なメソッドなら `null`。それ以外は `Origin` ヘッダが許可集合にあれば `null`、無いか違えば `403 {"error":{"code":"ORIGIN_NOT_ALLOWED"}}` |
| `identityHeaders` | `(request, context, env?) => Record<string,string> \| null`（`:62-83`） | oidc: `authorization: Bearer <nc_session>`（あれば）と `x-<ctx>-role`（ブラウザが送っていれば）。`x-<ctx>-actor` は送らない。demo かつ `NODE_ENV === "production"`: `null`。demo かつ本番以外: ブラウザの `x-<ctx>-role` と `x-<ctx>-actor` をそのまま |
| `refusedInProduction` | `() => NextResponse`（`:85-90`） | `401 {"error":{"code":"AUTH_NOT_CONFIGURED"}}` |
| `sessionCookieClear` | `(env?) => string`（`:92-95`） | `nc_session=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0`、本番は `; Secure` を足す |

#### 文脈ごとの proxy（`lib/server/{tste,dfi,tci,journal,growth}-proxy.ts`）

5 本とも同じ形です。

```ts
export function proxyXxx(request: Request, path: string, init?: RequestInit): Promise<NextResponse>
```

1. `originRefusal(request)` が拒否なら返す。
2. `identityHeaders(request, "<ctx>")` が `null`（demo かつ本番）なら `refusedInProduction()`（401 `AUTH_NOT_CONFIGURED`）。
3. `proxyNetworkCompassApi(path, { ...init, headers: { ...identity, ...init.headers } })`。

| ファイル | 関数 | 追加の関数 |
|---|---|---|
| `lib/server/tste-proxy.ts:10-23` | `proxyTste` | なし（書き出しルートだけが使っていた `tsteHeaders` は 2026-12-28 に削除） |
| `lib/server/dfi-proxy.ts:14-27` | `proxyDfi` | `dfiHeaders(request)`（`:10-12`）: 同じ形。どこからも使われていない |
| `lib/server/tci-proxy.ts:10-23` | `proxyTci` | なし |
| `lib/server/journal-proxy.ts:10-23` | `proxyJournal` | なし |
| `lib/server/growth-proxy.ts:10-23` | `proxyGrowth` | なし |

#### `lib/server/audit-route.ts`

| 名前 | シグネチャ | 振る舞い |
|---|---|---|
| `auditTarget` | `(request, context: string) => string \| null`（`:5-11`） | `?limit=` を読み、無ければ `"100"`。`^\d{1,3}$` に合わない、または 1 未満・200 超なら `null`。合えば `/api/v1/<context>/audit?limit=<n>` だけを返す（ほかのクエリは捨てる） |
| `badLimit` | `() => NextResponse`（`:13-18`） | `400 {"error":{"code":"INVALID_LIMIT"}}` |

#### `lib/server/oidc-login.ts`

定数（`:9-19`）:

| 名前 | 値 |
|---|---|
| `LOGIN_COOKIE` | `"nc_login"` |
| `LOGIN_COOKIE_PATH` | `"/api/session"` |
| `LOGIN_TTL_SECONDS` | `600` |
| `MIN_SESSION_SECONDS` | `60` |
| `MAX_SESSION_SECONDS` | `8 * 3600`（28800） |
| `MAX_TOKEN_CHARS` | `3800` |
| `MAX_RESPONSE_CHARS` | `16 * 1024` |
| `TOKEN_TIMEOUT_MS` | `5000` |
| `TOKEN_SHAPE` | `^[\w-]+\.[\w-]+\.[\w-]+$` |
| `LOGIN_COOKIE_SHAPE` | `^[\w-]{20,128}\.[\w-]{43,128}\.[\w-]*$` |

関数:

| 名前 | シグネチャ | 振る舞い |
|---|---|---|
| `urlAllowed`（非公開） | `(raw, env) => boolean`（`:41-56`） | URL として読めること、利用者名・パスワード・`#` が無いこと。`https:` は可。`http:` は本番以外かつホストが `localhost`・`127.0.0.1`・`[::1]` のときだけ可 |
| `loginConfig` | `(env?) => LoginConfig \| null`（`:59-82`） | `tste` か `dfi` のどちらかが oidc でなければ `null`。`NETWORK_COMPASS_OIDC_{AUTHORIZE_URL,TOKEN_URL,CLIENT_ID,REDIRECT_URI,SCOPE,CLIENT_SECRET}` を読む。`SCOPE` の既定は `"openid"`。`CLIENT_ID` が空、または 3 つの URL のどれかが `urlAllowed` でなければ `null` |
| `safeReturnTo` | `(raw) => string`（`:85-100`） | 空、200 字超、`/` で始まらない、`//` で始まる、`/api/session` で始まる、`\`・制御文字（0–31、127）を含む、のどれかなら `"/"`。それ以外はそのまま |
| `cookieAttributes`（非公開） | `(env, path, maxAge) => string`（`:102-105`） | `Path=<path>; HttpOnly; SameSite=Lax; Max-Age=<n>`、本番は `; Secure` |
| `startLogin` | `(config, returnTo, env?) => LoginResult`（`:119-142`） | `state`=乱数 24 バイト、`verifier`=乱数 48 バイト（base64url）、`challenge`=SHA-256(verifier)。認可 URL に `response_type=code`、`client_id`、`redirect_uri`、`scope`、`state`、`code_challenge`、`code_challenge_method=S256`。Cookie `nc_login=<state>.<verifier>.<base64url(safeReturnTo)>`（Path `/api/session`、600 秒） |
| `failure`（非公開） | `(reason, config, env) => LoginResult`（`:150-158`） | `redirectUri` の origin の `/` に `?login_error=<reason>` を付け、`nc_login` を消す |
| `exchangeCode`（非公開） | `(config, code, verifier, fetchImpl) => Promise<Exchanged \| null>`（`:165-230`） | トークン URL へ `POST`（`application/x-www-form-urlencoded`、`redirect: "error"`、5 秒で打ち切り）。`grant_type=authorization_code`、`code`、`redirect_uri`、`client_id`、`code_verifier`、あれば `client_secret`。不成功、16 KiB 超、JSON でない、`token_type` が bearer 以外、`access_token` が 3800 字超か形が違う、`expires_in` が正の有限数でない、のどれかで `null`。寿命は 60〜28800 秒に丸める |
| `finishLogin` | `(request, config, env?, fetchImpl?) => Promise<LoginResult>`（`:233-269`） | `?error=` があれば `denied`。`code` が無い・2048 字超、`nc_login` が無い・形が違う、`state` が一致しない（`timingSafeEqual`）なら `state`。交換に失敗したら `exchange`。成功なら `nc_session=<token>`（Path `/`、寿命は交換結果）と `nc_login` の削除、戻り先は `safeReturnTo` を通した元のページ |

### 3.3 全ルートハンドラ一覧

表の見方:

- 「転送の仕組み」: `直`=`proxyNetworkCompassApi` を直接、`書`=`proxyWrite`（Origin 確認のみ、本人ヘッダ無し）、`ctx`=文脈の proxy（Origin 確認＋本人ヘッダ）、`自`=FastAPI を呼ばない。
- 「Origin」: 状態を変えるメソッド（GET・HEAD・OPTIONS 以外）で `originRefusal` が効くか。

#### (a) コア（人のつながり）領域 — 本人ヘッダを転送しない

| # | URL | メソッド | 転送先（FastAPI） | 仕組み | Origin | 入力の扱い | ファイル |
|---|---|---|---|---|---|---|---|
| 1 | `/api/action-outcomes` | GET | `/api/v1/me/action-outcomes` | 直 | — | なし | `app/api/action-outcomes/route.ts:5-7` |
| 2 | `/api/business-networking` | GET | `/api/v1/me/business-networking-candidates?skill_id=<skillId>` | 直 | — | `skillId` が無ければ `422 {"detail":"skillId is required"}`。値は `encodeURIComponent` | `app/api/business-networking/route.ts:6-17` |
| 3 | `/api/collaboration-outcomes` | POST | `/api/v1/me/collaboration-outcomes` | 書 | 有 | 本文はそのまま | `app/api/collaboration-outcomes/route.ts:5-7` |
| 4 | `/api/home-feed` | GET | `/api/v1/me/home-feed` | 直 | — | | `app/api/home-feed/route.ts:5-7` |
| 5 | `/api/insights` | GET | `/api/v1/me/insights` | 直 | — | | `app/api/insights/route.ts:5-7` |
| 6 | `/api/interactions` | POST | `/api/v1/interactions` | 書 | 有 | 本文はそのまま | `app/api/interactions/route.ts:5-7` |
| 7 | `/api/locations` | GET | `/api/v1/people/locations` | 直 | — | | `app/api/locations/route.ts:5-7` |
| 8 | `/api/me` | GET | `/api/v1/me` | 直 | — | | `app/api/me/route.ts:5-7` |
| 9 | `/api/me/profile-view-sharing` | GET, PUT | `/api/v1/me/profile-view-sharing` | GET 直 / PUT 書 | PUT 有 | | `app/api/me/profile-view-sharing/route.ts:8-14` |
| 10 | `/api/me/profile-views` | GET | `/api/v1/me/profile-views` | 直 | — | | `app/api/me/profile-views/route.ts:5-7` |
| 11 | `/api/me/skills` | GET, POST | `/api/v1/me/skills` | GET 直 / POST 書 | POST 有 | | `app/api/me/skills/route.ts:8-14` |
| 12 | `/api/me/skills/[skillId]` | PATCH, DELETE | `/api/v1/me/skills/<encodeURIComponent(skillId)>` | 書 | 有 | DELETE は本文を送らない | `app/api/me/skills/[skillId]/route.ts:7-18` |
| 13 | `/api/network` | GET | `/api/v1/me/network` | 直 | — | | `app/api/network/route.ts:5-7` |
| 14 | `/api/network/expand` | POST | `/api/v1/me/network/expand` | 書 | 有 | | `app/api/network/expand/route.ts:5-7` |
| 15 | `/api/network-gaps` | GET | `/api/v1/me/network-gaps` | 直 | — | | `app/api/network-gaps/route.ts:5-7` |
| 16 | `/api/network-health` | GET | `/api/v1/me/network-health` | 直 | — | | `app/api/network-health/route.ts:5-7` |
| 17 | `/api/network-ramp` | GET | `/api/v1/me/network-ramp` | 直 | — | | `app/api/network-ramp/route.ts:5-7` |
| 18 | `/api/people/[personId]` | GET | `/api/v1/people/<encodeURIComponent(personId)>` | 直 | — | | `app/api/people/[personId]/route.ts:5-13` |
| 19 | `/api/people/me` | GET | `/api/v1/people/me` | 直 | — | | `app/api/people/me/route.ts:5-7` |
| 20 | `/api/people/search` | GET | `/api/v1/people/search?<許可したキーだけ>` | 直 | — | 許可キー: `q`、`limit`、`cursor`、`organizationId`、`communityId`、`activityId`、`skillId`（`:5-13`）。値の検査は無し | `app/api/people/search/route.ts:15-23` |
| 21 | `/api/recommendations` | GET | `/api/v1/me/recommendations[?limit=n]` | 直 | — | `limit` が `^[1-6]$` のときだけ付ける | `app/api/recommendations/route.ts:6-16` |
| 22 | `/api/recommendations/feedback` | POST | `/api/v1/me/recommendations/feedback` | 書 | 有 | | `app/api/recommendations/feedback/route.ts:5-7` |
| 23 | `/api/recommendations/investment` | GET | `/api/v1/me/recommendations?type=investment[&limit=n][&skill=s]` | 直 | — | `limit` は `^[1-6]$`、`skill` は 1〜100 字で制御文字（U+0000–U+001F、U+007F）を含まないときだけ | `app/api/recommendations/investment/route.ts:6-20` |
| 24 | `/api/scout` | GET | `/api/v1/scout/search?skillId=<skillId>` | 直 | — | `skillId` が無ければ空文字で転送 | `app/api/scout/route.ts:7-12` |
| 25 | `/api/skills` | GET | `/api/v1/skills` | 直 | — | | `app/api/skills/route.ts:5-7` |

この領域の転送は本人を示すヘッダや Cookie を FastAPI に送りません。FastAPI 側が「誰の `me` か」をどう決めるかはこの章の範囲外です（リポジトリ直下の `docker-compose.yml:35` に API の環境変数 `NETWORK_COMPASS_DEVELOPMENT_PERSONA`（既定 `P001`）が見えます）。

#### (b) 文脈の catch-all ルートと許可表

**DFI** — `app/api/dfi/[...path]/route.ts`。エクスポート: `GET`、`POST`（`:51-52`）。転送先 `/api/v1/dfi/<各セグメントを encodeURIComponent して / で連結><元のクエリ文字列>`（`:38`）。GET 以外は本文を `request.text()` で読み `Content-Type: application/json` を付ける（`:39-48`）。

| メソッド | パターン（`path.join("/")` に対して） | 行 |
|---|---|---|
| GET | `^requests$` | `:9` |
| GET | `^sources$` | `:10` |
| GET | `^tasks$` | `:11` |
| GET | `^analytics$` | `:12` |
| GET | `^policies$` | `:13` |
| GET | `^delegations$` | `:14` |
| POST | `^requests$` | `:15` |
| GET | `^requests\/[\w-]+$` | `:16` |
| GET | `^requests\/[\w-]+\/history$` | `:17` |
| POST | `^requests\/[\w-]+\/(submit\|withdraw\|cancel\|resubmit\|request-info\|record-agreement\|record-decline\|escalate)$` | `:18-22` |
| POST | `^tasks\/[\w-]+\/plan(\/clear)?$` | `:23` |
| GET | `^audit$` | `:24` |

**TCI** — `app/api/tci/[...path]/route.ts`。エクスポート: `GET`、`PUT`、`DELETE`（`:54-56`）。転送先 `/api/v1/tci/...<クエリ>`。GET はそのまま、DELETE は `{ method: "DELETE" }` で本文無し、PUT は本文＋`Content-Type`（`:44-51`）。`OWN_ITEM = ^projects\/[\w-]+\/onboarding\/own-items\/own-[0-9a-f]{16}$`（`:11`）。

| メソッド | パターン | 行 |
|---|---|---|
| GET | `^me\/projects$` | `:14` |
| GET | `^me\/assets$` | `:15` |
| GET | `^projects\/[\w-]+\/brief$` | `:16` |
| GET | `^projects\/[\w-]+\/recommendations$` | `:17` |
| GET | `^recommendations\/[\w-]+\/explanation$` | `:18` |
| GET | `^projects\/[\w-]+\/feedback$` | `:19` |
| GET | `^me\/settings$` | `:20` |
| GET | `^projects\/[\w-]+\/onboarding$` | `:21` |
| PUT | `^recommendations\/[\w-]+\/feedback$` | `:22` |
| PUT | `^me\/settings$` | `:23` |
| DELETE | `^recommendations\/[\w-]+\/feedback$` | `:24` |
| DELETE | `^me\/feedback$` | `:25` |
| PUT | `^projects\/[\w-]+\/onboarding\/items\/[\w-]+$` | `:26` |
| PUT | `OWN_ITEM` | `:27` |
| DELETE | `OWN_ITEM` | `:28` |
| DELETE | `^projects\/[\w-]+\/onboarding$` | `:29` |

**Journal** — `app/api/journal/[...path]/route.ts`。エクスポート: `GET`、`POST`、`PUT`、`DELETE`（`:42-45`）。`ENTRY = ^me\/entries\/jr-[0-9a-f]{16}$`（`:9`）。

| メソッド | パターン | 行 |
|---|---|---|
| GET | `^me\/entries$` | `:12` |
| POST | `^me\/entries$` | `:13` |
| PUT | `ENTRY` | `:14` |
| DELETE | `ENTRY` | `:15` |
| DELETE | `^me\/entries$` | `:16` |
| GET | `^me\/export$` | `:17` |

**Growth** — `app/api/growth/[...path]/route.ts`。エクスポート: `GET`、`PUT`、`DELETE`（`:38-40`）。

| メソッド | パターン | 行 |
|---|---|---|
| GET | `^me\/profile$` | `:10` |
| PUT | `^me\/profile$` | `:11` |
| DELETE | `^me\/profile$` | `:12` |
| GET | `^me\/export$` | `:13` |

**TSTE** — `app/api/tste/[...path]/route.ts`。エクスポート: `GET`、`POST`、`PUT`（`:39-41`）。**許可表にメソッドが無く、パスだけで判定します**（`:8-15`、`:23`）。GET 以外は本文＋`Content-Type`。

| パターン | 行 |
|---|---|
| `^me\/(profile\|activity\|decisions\|support-requests\|preferences\|preferences\/revoke)$` | `:9` |
| `^me\/support-offers(\/[\w-]+(\/revoke)?)?$` | `:10` |
| `^me\/support-requests\/[\w-]+\/answer$` | `:11` |
| `^scenarios\/[\w-]+\/support-requests$` | `:12` |
| `^scenarios\/[\w-]+\/support-requests\/[\w-]+\/withdraw$` | `:13` |
| `^datasets\/[\w-]+\/roles\/[\w-]+$` | `:14` |

Next.js のルーティングでは、より具体的な静的ルート（例 `app/api/tste/datasets/route.ts`）が catch-all より先に当たります。したがって catch-all の許可表は「専用ルートを持たないパス」だけを対象にしています。

#### (c) TSTE の専用ルート — すべて `proxyTste`（Origin＋本人ヘッダ）

| # | URL | メソッド | 転送先 | 入力の扱い | ファイル |
|---|---|---|---|---|---|
| 1 | `/api/tste/datasets` | GET | `/api/v1/tste/datasets` | | `app/api/tste/datasets/route.ts:5-7` |
| 2 | `/api/tste/datasets/[datasetId]/overview` | GET | `/api/v1/tste/datasets/<id>/overview` | | `.../overview/route.ts:5-14` |
| 3 | `/api/tste/datasets/[datasetId]/kpi` | GET | `/api/v1/tste/datasets/<id>/kpi` | | `.../kpi/route.ts:5-14` |
| 4 | `/api/tste/datasets/[datasetId]/scenarios` | POST | `/api/v1/tste/datasets/<id>/scenarios` | 本文そのまま | `.../scenarios/route.ts:5-19` |
| 5 | `/api/tste/datasets/[datasetId]/export` | GET | `/api/v1/tste/datasets/<id>/export?format=<f>` | 第 3.4 節 | `.../export/route.ts:11-46` |
| 6 | `/api/tste/scenarios/[runId]` | GET | `/api/v1/tste/scenarios/<runId>` | クエリは捨てる | `app/api/tste/scenarios/[runId]/route.ts:5-14` |
| 7 | `/api/tste/scenarios/[runId]/capability-graph` | GET | `.../capability-graph<元のクエリ>` | クエリはそのまま | `.../capability-graph/route.ts:5-14` |
| 8 | `/api/tste/scenarios/[runId]/capability-graph/complements` | GET | `.../capability-graph/complements<元のクエリ>` | クエリはそのまま | `.../complements/route.ts:5-14` |
| 9 | `/api/tste/scenarios/[runId]/capacity` | GET | `.../capacity<元のクエリ>` | クエリはそのまま | `.../capacity/route.ts:6-15` |
| 10 | `/api/tste/scenarios/[runId]/decisions` | GET, POST | `.../decisions` | POST は本文そのまま | `.../decisions/route.ts:5-30` |
| 11 | `/api/tste/scenarios/[runId]/evaluate-team` | POST | `.../evaluate-team` | | `.../evaluate-team/route.ts:5-19` |
| 12 | `/api/tste/scenarios/[runId]/recompute` | POST | `.../recompute` | | `.../recompute/route.ts:5-19` |
| 13 | `/api/tste/decisions/[decisionId]/confirmations` | POST | `/api/v1/tste/decisions/<id>/confirmations` | | `.../confirmations/route.ts:5-19` |
| 14 | `/api/tste/capability-graph/diff` | GET | `/api/v1/tste/capability-graph/diff<元のクエリ>` | | `app/api/tste/capability-graph/diff/route.ts:5-10` |
| 15 | `/api/tste/audit` | GET | `/api/v1/tste/audit?limit=<encodeURIComponent(limit)>` | `limit` の既定 `"100"`。**範囲の検査は無し** | `app/api/tste/audit/route.ts:5-11` |
| 16 | `/api/tste/features` | GET | — | 第 3.5 節 | `app/api/tste/features/route.ts:14-19` |
| 17 | `/api/tste/[...path]` | GET, POST, PUT | 第 3.3(b) | | |

ID のパスパラメータはどれも `encodeURIComponent` してから組み立てます。

#### (d) 監査ルート（UI-35）

| URL | メソッド | 転送先 | 検査 | ファイル |
|---|---|---|---|---|
| `/api/tci/audit` | GET | `/api/v1/tci/audit?limit=<n>` | `auditTarget`（1〜200、数字 1〜3 桁）、外れたら 400 `INVALID_LIMIT` | `app/api/tci/audit/route.ts:8-12` |
| `/api/journal/audit` | GET | `/api/v1/journal/audit?limit=<n>` | 同上 | `app/api/journal/audit/route.ts:8-12` |
| `/api/growth/audit` | GET | `/api/v1/growth/audit?limit=<n>` | 同上 | `app/api/growth/audit/route.ts:8-12` |
| `/api/tste/audit` | GET | `/api/v1/tste/audit?limit=...` | 検査無し（上表 15） | `app/api/tste/audit/route.ts:5-11` |
| `/api/dfi/audit` | GET | `/api/v1/dfi/audit<元のクエリ>` | 専用ルートは無く、catch-all の `^audit$` で通る。クエリは無検査で転送 | `app/api/dfi/[...path]/route.ts:24`、`:38` |

監査を誰が読めるか（管理者だけ）は FastAPI が決めます（`lib/server/audit-route.ts:3-4` のコメント）。

#### (e) 機能フラグ（`/api/<ctx>/features`）

すべて GET のみで、FastAPI を呼びません。値の読み方は 4 本とも同じで、環境変数を trim・小文字化して `"1"`、`"true"`、`"yes"`、`"on"` のどれかなら真です。

| URL | 応答 | 環境変数 | ファイル |
|---|---|---|---|
| `/api/tci/features` | `{ "tci": bool }` | `NETWORK_COMPASS_TCI` | `app/api/tci/features/route.ts:7-14` |
| `/api/dfi/features` | `{ "analytics": bool, "dfi": bool }`。`analytics` は `dfi && NETWORK_COMPASS_DFI_ANALYTICS` | `NETWORK_COMPASS_DFI`、`NETWORK_COMPASS_DFI_ANALYTICS` | `app/api/dfi/features/route.ts:7-19` |
| `/api/journal/features` | `{ "journal": bool }` | `NETWORK_COMPASS_JOURNAL` | `app/api/journal/features/route.ts:7-14` |
| `/api/growth/features` | `{ "growth": bool }` | `NETWORK_COMPASS_GROWTH` | `app/api/growth/features/route.ts:7-14` |
| `/api/tste/features` | `{ "capabilityGraph": bool, "v3Scenarios": bool }` | `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`、`NETWORK_COMPASS_TSTE_V3_SCENARIOS` | `app/api/tste/features/route.ts:5-19` |

コメントによると、FastAPI 側にも同名のスイッチがあり、両方を一緒に設定する運用です（ADR-015/017/018/021/022）。`v3Scenarios` は管理画面への表示用で、どの目的のシナリオを作るかは API が決めます（`app/api/tste/features/route.ts:12-13`）。

#### (f) セッション（OIDC）

| URL | メソッド | 振る舞い | ファイル |
|---|---|---|---|
| `/api/session/login` | GET | `loginConfig()` が `null` なら `404 {"error":{"code":"LOGIN_NOT_CONFIGURED"}}`。あれば `startLogin(config, ?returnTo)` の結果で `302`、`set-cookie: nc_login=...` | `app/api/session/login/route.ts:9-22` |
| `/api/session/callback` | GET | 同じく未設定なら 404。`finishLogin` の結果で `302`、Cookie を付け、`cache-control: no-store` | `app/api/session/callback/route.ts:9-22` |
| `/api/session/logout` | POST | `originRefusal` を通ったら `{"signedOut":true}` と `set-cookie: nc_session=; ...Max-Age=0`。提供者側のトークン失効は行わない（「stage 4」） | `app/api/session/logout/route.ts:12-18` |
| `/api/session/status` | GET | `{"login": loginConfig()!==null, "signedIn": sessionToken(request)!==null}`、`cache-control: no-store`。トークン自体は返さない | `app/api/session/status/route.ts:10-17` |

#### (g) 開発用診断ページ

| URL | メソッド | 振る舞い | ファイル |
|---|---|---|---|
| `/api/debug-js` | GET | `NODE_ENV === "production"` なら `404 {"error":{"code":"NOT_FOUND"}}`（JSON）。それ以外は「JS診断ページ v2」の HTML（7 項目の検査: 外部 JS、crossorigin 付き・無しのチャンク読込、`/api/network` の fetch、`new Function`、インラインスクリプト、RSC 風インライン） | `app/api/debug-js/route.ts:3-76` |
| `/api/debug-js/script` | GET | 本番は同じ 404。それ以外は上のページが読む JS | `app/api/debug-js/script/route.ts:101-109` |

### 3.4 書き出しルート（`/api/tste/datasets/[datasetId]/export`）の特別扱い

このルートだけは `proxyNetworkCompassApi` を使わず、自前で `fetch` します（`app/api/tste/datasets/[datasetId]/export/route.ts:11-46`）。

- `format` の既定は `"json"`。`json`、`roles_csv`、`evidence_csv` 以外は `400 {"error":{"code":"TSTE_EXPORT_FORMAT_INVALID"}}`（`:8`、`:16-22`）。
- 本人ヘッダは `identityHeaders(request, "tste")`。`null`（demo かつ本番）なら `refusedInProduction()`（401 `AUTH_NOT_CONFIGURED`）を返し、転送しません（`:20-21`、2026-12-28 に他の TSTE ルートと揃えた）。
- 上流の `content-type` と `content-disposition` だけを引き継ぎ、本文は `text()` で読んで返します（ファイル名を保つため）。
- `fetch` の例外は `502 {"error":{"code":"NETWORK_UNAVAILABLE"}}`（`message`・`requestId` は無し）。
- GET なので Origin 確認は元から不要です。

### 3.5 本人ヘッダの組み立て（文脈ルート）

| 条件 | FastAPI へ送るヘッダ | 結果 |
|---|---|---|
| `NETWORK_COMPASS_<CTX>_AUTH=oidc` | `authorization: Bearer <nc_session>`（有効な形の Cookie があるときのみ）＋ブラウザが送った `x-<ctx>-role` | actor は送らない |
| demo かつ `NODE_ENV !== "production"` | ブラウザが送った `x-<ctx>-role` と `x-<ctx>-actor` | ブラウザの申告がそのまま通る |
| demo かつ `NODE_ENV === "production"` | — | `401 AUTH_NOT_CONFIGURED`（書き出しルートを除く） |

ブラウザ側で `x-<ctx>-*` を付けるのは `lib/api/{tste,dfi,tci,journal,growth}.ts` の `identityHeaders()` です（第 4 節）。sessionStorage に入っているデモ用のロールと操作者 ID を送ります。

### 3.6 エラー変換の一覧

BFF が自分で作るエラー応答:

| 状態 | 本文 | 出る場所 |
|---|---|---|
| 400 | `{"error":{"code":"INVALID_LIMIT"}}` | `lib/server/audit-route.ts:13-18`（tci/journal/growth の監査） |
| 400 | `{"error":{"code":"TSTE_EXPORT_FORMAT_INVALID"}}` | 書き出し |
| 401 | `{"error":{"code":"AUTH_NOT_CONFIGURED"}}` | 文脈 proxy（demo かつ本番） |
| 403 | `{"error":{"code":"ORIGIN_NOT_ALLOWED"}}` | `originRefusal` |
| 404 | `{"error":{"code":"NOT_FOUND"}}` | catch-all の許可表に無い、本番の debug-js |
| 404 | `{"error":{"code":"LOGIN_NOT_CONFIGURED"}}` | session/login・callback |
| 422 | `{"detail":"skillId is required"}` | business-networking（ほかと形が違う） |
| 502 | `{"error":{"code":"NETWORK_UNAVAILABLE","message":"Network service is temporarily unavailable.","requestId":"req_…"}}` | `proxyNetworkCompassApi` の通信失敗 |
| 502 | `{"error":{"code":"NETWORK_UNAVAILABLE"}}` | 書き出しの通信失敗 |

上流（FastAPI）が返した状態コードと本文は、そのまま通します（204/205/304 は本文 `null`）。

### 3.7 シーケンス図

#### 読み取り（コア領域、例: ホームのおすすめ）

```mermaid
sequenceDiagram
  autonumber
  participant UI as features/home
  participant Q as TanStack Query
  participant L as lib/api/recommendations.ts
  participant R as app/api/recommendations/route.ts
  participant P as proxyNetworkCompassApi
  participant A as FastAPI
  UI->>Q: useQuery(["recommendations"])
  Q->>L: fetchRecommendations(signal)
  L->>R: GET /api/recommendations
  R->>R: limit が ^[1-6]$ なら付ける
  R->>P: "/api/v1/me/recommendations"
  P->>A: GET (cache no-store, Accept json)
  alt 通信できた
    A-->>P: 状態 + 本文
    P-->>R: 同じ状態, content-type json
  else 通信失敗
    P-->>R: 502 NETWORK_UNAVAILABLE
  end
  R-->>L: 応答
  L-->>Q: ok なら JSON / そうでなければ RecommendationsRequestError
  Q-->>UI: data / isError（retry は 1 回）
```

#### 文脈の書き込み（例: Journal の新規記録）

```mermaid
sequenceDiagram
  autonumber
  participant L as lib/api/journal.ts
  participant R as app/api/journal/[...path]
  participant X as proxyJournal
  participant I as identity-forward
  participant A as FastAPI
  L->>R: POST /api/journal/me/entries<br/>X-Journal-Actor, X-Journal-Role: member
  R->>R: 許可表 (POST, ^me\/entries$) を確認
  alt 合わない
    R-->>L: 404 NOT_FOUND
  end
  R->>X: target=/api/v1/journal/me/entries, body, Content-Type
  X->>I: originRefusal(request)
  alt Origin が無い/違う
    X-->>L: 403 ORIGIN_NOT_ALLOWED
  end
  X->>I: identityHeaders(request,"journal")
  alt demo かつ production
    X-->>L: 401 AUTH_NOT_CONFIGURED
  else oidc
    I-->>X: authorization: Bearer nc_session, x-journal-role
  else demo（本番以外）
    I-->>X: x-journal-role, x-journal-actor
  end
  X->>A: POST + ヘッダ + 本文
  A-->>L: 状態と本文をそのまま
```

#### ログイン（OIDC、認可コード＋PKCE）

```mermaid
sequenceDiagram
  autonumber
  participant B as ブラウザ（AppRail）
  participant S as /api/session/*
  participant IdP as 提供者
  B->>S: GET /api/session/status
  S-->>B: {login, signedIn}
  B->>S: GET /api/session/login?returnTo=/現在のパス
  S-->>B: 302 → authorize URL, Set-Cookie nc_login=state.verifier.back (Path=/api/session, 600s)
  B->>IdP: 認可
  IdP-->>B: 302 → redirect_uri?code&state
  B->>S: GET /api/session/callback?code&state (Cookie nc_login)
  S->>IdP: POST token (code, verifier, 5s)
  alt 成功
    S-->>B: 302 → 元のページ, Set-Cookie nc_session (Path=/, 60–28800s), nc_login 削除
  else 失敗
    S-->>B: 302 → /?login_error=denied|state|exchange, nc_login 削除
  end
  B->>S: POST /api/session/logout (Origin)
  S-->>B: {signedOut:true}, nc_session 削除
```

---

## 4. クライアントのデータ層（`lib/api`）

### 4.1 共通の形

自動生成以外の 23 モジュールは、どれも次の形です。

- 相対 URL（`/api/...`）に `fetch` し、`Accept: application/json` を付ける。本文があれば `Content-Type: application/json`。
- `signal?: AbortSignal` を受け、TanStack Query の `queryFn: ({ signal }) => fn(signal)` から渡す。
- 失敗の扱いは 3 種類あります。
  1. **型付きエラー（文脈なし）**: 通信例外と `!response.ok` の両方で、そのモジュールの `XxxRequestError` を投げる（状態コードも本文も持たない）。action-outcomes、business-networking、home-feed、interactions、network-health、network-ramp、network、people、recommendations。
  2. **素の `Error`／名前付き Error**: `!res.ok` で `new Error("Failed to …")` か `MySkillsError` 等。通信例外はそのまま上へ。insights、me、my-skills、profile-views、project-compatibility、scout。
  3. **文脈 API エラー**: `XxxApiError { status, code }`。`code` は応答本文の `error.code`（JSON でなければ `null`）。画面向けの文言は `xxxErrorText(error, fallback)` が決め、**サーバの詳細は表示しない**。dfi、tci、tste、journal、growth。
- 機能フラグの取得関数（`fetchXxxFeatures`）は失敗しても例外を投げず、すべて「切」として返します。
- 応答は `as T` で型を当てるだけで、実行時の検査はありません（session.ts の `fetchSessionStatus` を除く）。

### 4.2 モジュール一覧（コア領域）

| モジュール | 関数（行） | エンドポイント | 要求 / 応答の型 | エラー | 使う Query キー |
|---|---|---|---|---|---|
| `action-outcomes.ts` | `fetchActionOutcomes(signal?)`（`:15-30`） | GET `/api/action-outcomes` | → `ActionOutcomes { contactedCount, deepenedCount, windowDays, deepenedRatio }`（`:1-6`） | `ActionOutcomesRequestError` | `["action-outcomes"]`（home） |
| `business-networking.ts` | `fetchBusinessNetworkingCandidates(skillId, signal?)`（`:28-44`） | GET `/api/business-networking?skillId=` | → `BusinessNetworkingCandidates { skillName, direct[], intro[], nurture[] }`、要素は `BusinessNetworkingPerson { personId, displayName, role, organizationName, avatarUrl, skillNames, tier, reasonText }`、`tier: "direct"\|"intro"\|"nurture"` | `BusinessNetworkingRequestError` | `["business-networking", selectedSkillId]`（connect） |
| `home-feed.ts` | `fetchHomeFeed(signal?)`（`:36-51`） | GET `/api/home-feed` | → `HomeFeedResponse { networkUpdates: NetworkUpdateItem[], insight: NetworkInsight }`。`NetworkUpdateType = INTERACTION_RECORDED \| RELATIONSHIP_RECONNECTED \| RELATIONSHIP_DORMANT` | `HomeFeedRequestError` | `["home-feed"]` |
| `insights.ts` | `fetchInsights(signal?)`（`:9-18`）、`insightHref(action)`（`:21-27`） | GET `/api/insights` | → 生成型 `InsightsResponseSchema`。`insightHref` は `PEOPLE_SEARCH`（`organizationId` あり）→ `/people?organizationId=…`、`SETTINGS_SKILLS` → `/settings#skills-heading`、それ以外は `null`（サーバが送ったリンク先には飛ばない） | `Error("Failed to fetch insights")` | `["insights"]`（home/insights-section） |
| `interactions.ts` | `captureInteraction(request, signal?)`（`:13-34`） | POST `/api/interactions` | 生成型 `InteractionCaptureRequestSchema` → `InteractionCaptureResultSchema` | `InteractionRequestError` | mutation |
| `me.ts` | `fetchMe(signal?)`（`:14-21`）、`fetchNetworkGaps(signal?)`（`:23-32`） | GET `/api/people/me`、GET `/api/network-gaps` | → `MeSchema { personId, displayName, role, organization{id,name}\|null, location, avatarUrl }`、生成型 `NetworkGapResponseSchema` | `Error` | `["me"]`（app-rail、home、settings）、`["network-gaps"]` |
| `my-skills.ts` | `fetchMySkills`（`:28-37`）、`fetchAvailableSkills`（`:39-48`）、`addMySkill(skillId)`（`:50-58`）、`toggleMySkillVisibility(skillId, isPublic)`（`:60-71`）、`removeMySkill(skillId)`（`:73-77`） | GET `/api/me/skills`、GET `/api/skills`、POST `/api/me/skills` 本文 `{skill_id}`、PATCH `/api/me/skills/<skillId>` 本文 `{is_public}`、DELETE `/api/me/skills/<skillId>` | `MySkill { skillId, name, declaredAt, isPublic }`、`AvailableSkill { skillId, name }` | `MySkillsError`（非公開クラス） | `["my-skills"]`、`["available-skills"]` |
| `network-health.ts` | `fetchNetworkHealth(signal?)`（`:22-37`） | GET `/api/network-health` | → `NetworkHealth`（11 項目: `totalConnections, activeCount, closeCount, dormantCount, weakTieCount, activeRatio, reconnectDueCount, renewalCount, avgRelationshipStrength, avgReciprocity, avgChannelDiversity`） | `NetworkHealthRequestError` | `["network-health"]` |
| `network-ramp.ts` | `fetchNetworkRamp(signal?)`（`:33-48`） | GET `/api/network-ramp` | → `NetworkRampResponse { eligible, phase, phaseLabel, recommendations: RampRecommendation[], insight }`。`phase: BELONG \| LEARN_CONNECT \| EXPAND \| ACTIVATE \| LAND_CONNECT` | `NetworkRampRequestError` | `["network-ramp"]` |
| `network.ts` | `fetchNetworkProjection(signal?)`（`:13-28`）、`expandNetworkProjection(request, signal?)`（`:30-51`） | GET `/api/network`、POST `/api/network/expand` | 生成型 `GraphProjectionSchema`、`GraphExpansionRequestSchema` | `NetworkRequestError` | `["current-network"]`（network-screen） |
| `people.ts` | `fetchPersonDetail(personId, signal?)`（`:27-35`）、`searchPeople(query, signal?)`（`:37-46`、`limit=8`）、`searchPeopleFiltered(query, skillId, signal?, organizationId?)`（`:48-61`、`limit=30`） | GET `/api/people/<id>`、GET `/api/people/search?limit&q[&skillId][&organizationId]` | 生成型 `PersonDetailSchema`、`PersonSearchPageSchema` | `PeopleRequestError`（共通の `readPeopleResponse`、`:10-25`） | `["person", id]`（人物ページ）、`["person-detail", id]`（ドロワー等）、`["people-search", q]`、explore 側のキー |
| `profile-views.ts` | `fetchProfileViews(signal?)`（`:26-35`）、`setProfileViewSharing(enabled)`（`:38-49`） | GET `/api/me/profile-views`、PUT `/api/me/profile-view-sharing` 本文 `{enabled}` | → `ProfileViewsResponse { viewers: ProfileViewer[], windowDays, sharingEnabled }`、PUT は応答の `enabled` を返す | `ProfileViewsError`（非公開） | `["profile-views"]` |
| `project-compatibility.ts` | `fetchLocations(signal?)`（`:14-23`）、`fetchSkills(signal?)`（`:25-34`）、`recordCollaborationOutcome(request, signal?)`（`:49-61`） | GET `/api/locations`、GET `/api/skills`、POST `/api/collaboration-outcomes` | `SkillsResponseSchema { skills: {skillId,name}[] }`、`LocationsResponseSchema { locations: string[] }`、`CollaborationOutcomeRequest { eventType: "TEAM_SUGGESTION_ACCEPTED"\|"CONTACT_INITIATED", teamMemberIds, contextSkillIds, preferredLocation?, teamId? }` → `{ eventId, recordedAt }` | `Error` | `["skills"]`（connect、explore）。`fetchLocations` と `recordCollaborationOutcome` は画面から使われていない |
| `recommendations.ts` | `fetchRecommendations(signal?, limit?)`（`:17-33`）、`fetchInvestmentRecommendations(signal?, limit?, skill?)`（`:35-59`）、`postRecommendationFeedback(body)`（`:61-80`） | GET `/api/recommendations[?limit]`、GET `/api/recommendations/investment[?limit&skill]`、POST `/api/recommendations/feedback` | 生成型 `RecommendationsResponseSchema`、`RecommendationFeedbackRequestSchema`、`RecommendationFeedbackResponseSchema` | `RecommendationsRequestError` | `["recommendations"]`、`["recommendations-investment"]`（home）、`["studio-recommendations", limit]`、`["studio-investment", limit, skill]`（おすすめ画面） |
| `scout.ts` | `fetchScoutResults(skillId, signal?)`（`:30-40`） | GET `/api/scout?skillId=` | → `ScoutSearchResponse { items: ScoutPerson[], skillName }` | `ScoutError`（非公開） | `["scout", selectedSkillId]` |
| `session.ts` | `fetchSessionStatus(signal?)`（`:9-28`）、`signOut()`（`:30-37`）、`loginErrorFrom(search)`（`:43-48`） | GET `/api/session/status`、POST `/api/session/logout` | `SessionStatus { login, signedIn }`。`signedIn` は `login === true` のときだけ真。`LoginErrorCode = "denied"\|"state"\|"exchange"` | 例外を投げない。失敗はすべて `{login:false, signedIn:false}`、`signOut` は `false` | `["session-status"]`（app-rail） |

### 4.3 モジュール一覧（文脈・管理）

#### `dfi.ts`（557 行）

- デモ本人（`:163-228`）: `DFI_ROLES = member, pl, peer_reviewer, sponsor, admin`（`:165-171`）、`DFI_ROLE_LABEL`（`:173-179`）。sessionStorage キー `dfi-role`、`dfi-actor`、イベント `dfi-identity-change`、既定ロール `member`。`getDfiActor()` は保存値が無ければ `demo-<role の _ を - に>`（`:201-209`）。`setDfiIdentity`（`:211-219`）、`subscribeDfiIdentity`（`:221-228`、`storage` イベントも購読）。
- 送るヘッダ: `X-DFI-Actor`、`X-DFI-Role`（`:230-232`）。
- エラー: `DfiApiError(what, status, code)`（`:236-245`）。`dfiErrorText`（`:257-273`）は `CONFLICT_TEXT`（`:247-254`: `DFI_ACTOR_NOT_PERMITTED`、`DFI_AUTHORITY_NOT_FOUND`、`DFI_INVALID_TRANSITION`、`DFI_REQUEST_REVISED`）、`DFI_SOURCE_NOT_AVAILABLE`、`DFI_AUTH_NOT_CONFIGURED`、状態 404/403/422/401 の順で日本語文に置き換える。
- 内部関数: `failure`（`:275`）、`readJson`（`:286`）、`get`（`:291`）、`post(url, body?)`（`:298`、本文が無ければ送らない）。`BASE = "/api/dfi/requests"`（`:310`）。

| 関数（行） | メソッドと URL | 応答 |
|---|---|---|
| `fetchDfiFeatures`（`:317`） | GET `/api/dfi/features` | `DfiFeatures { dfi, analytics }`、失敗は両方 false |
| `fetchAnalytics`（`:355`） | GET `/api/dfi/analytics` | `AnalyticsReport` |
| `fetchSources`（`:361`） | GET `/api/dfi/sources` | `SourceView[]` |
| `fetchTasks`（`:371`） | GET `/api/dfi/tasks` | `TaskView[]` |
| `saveTaskPlan(taskId, plan)`（`:379`） | POST `/api/dfi/tasks/<id>/plan` | `TaskView` |
| `clearTaskPlan(taskId)`（`:389`） | POST `/api/dfi/tasks/<id>/plan/clear` | `TaskView` |
| `fetchRequests`（`:396`） | GET `/api/dfi/requests` | `RequestView[]` |
| `fetchRequest(id)`（`:406`） | GET `/api/dfi/requests/<id>` | `RequestView` |
| `fetchHistory(id)`（`:416`） | GET `/api/dfi/requests/<id>/history` | `JudgmentEvent[]` |
| `fetchDfiAudit`（`:427`） | GET `/api/dfi/audit?limit=100` | `DfiAuditEvent[]` |
| `createRequest(data)`（`:437`） | POST `/api/dfi/requests` | `RequestView` |
| `actOnRequest(id, action)`（`:471`） | POST `/api/dfi/requests/<id>/<action.kind>`。本文は `bodyFor`（`:451-469`）: resubmit→内容、request-info→`{reason}`、record-agreement→`{expectedRevision}`、record-decline→`{expectedRevision, reason}`、escalate→`{reason}`、ほか無し | `RequestView` |
| `fetchPolicy`（`:546`） | GET `/api/dfi/policies` | `PolicyView` |
| `fetchDelegations`（`:550`） | GET `/api/dfi/delegations` | `DelegationList` |

Query キー: `["dfi-features"]`、`["features","dfi"]`（rail と作業ハブ）、`["dfi-requests"]`、`["dfi-request", id]`、`["dfi-history", id]`、`["dfi-tasks"]`、`["dfi-sources"]`、`["dfi-audit"]`、`["dfi-analytics"]`、`["dfi-policy"]`、`["dfi-delegations", role]`、`["work-hub","dfi-requests", who]`。

#### `tci.ts`（533 行）

- デモ本人: `DEMO_MEMBERS` 4 名（`member-demo-01`〜`04`、`:143-148`）。sessionStorage `tci-actor`、イベント `tci-identity-change`、既定 `member-demo-01`（`:150-180`）。ロールは常に `member`。
- 送るヘッダ: `X-TCI-Actor`、`X-TCI-Role: member`（`:182-184`）。
- エラー: `TciApiError`（`:188`）、`tciErrorText`（`:200-214`）: `TCI_AUTH_NOT_CONFIGURED`、`TCI_ONBOARDING_LIMIT`（「1 つの案件に 10 個まで」）、404/403/401。
- `BASE = "/api/tci"`（`:257`）。

| 関数（行） | メソッドと URL |
|---|---|
| `fetchTciFeatures`（`:259`） | GET `/api/tci/features` → `{tci}` |
| `fetchTciProjects`（`:272`） | GET `/api/tci/me/projects` |
| `fetchTciAssets`（`:281`） | GET `/api/tci/me/assets` |
| `fetchTciBrief(projectId)`（`:290`） | GET `/api/tci/projects/<id>/brief` |
| `fetchTciRecommendations(projectId)`（`:303`） | GET `/api/tci/projects/<id>/recommendations` |
| `fetchTciExplanation(recommendationId)`（`:316`） | GET `/api/tci/recommendations/<id>/explanation` |
| `fetchTciFeedback(projectId)`（`:329`） | GET `/api/tci/projects/<id>/feedback` |
| `putTciFeedback(recommendationId, label)`（`:342`） | PUT `/api/tci/recommendations/<id>/feedback` 本文 `{label}`、`label: useful \| not_needed \| wrong_info` |
| `deleteTciFeedback(recommendationId)`（`:359`） | DELETE 同 URL |
| `deleteAllTciFeedback`（`:375`） | DELETE `/api/tci/me/feedback` |
| `fetchTciSettings`（`:386`） | GET `/api/tci/me/settings` |
| `putTciSettings(shownKinds)`（`:395`） | PUT `/api/tci/me/settings` 本文 `{shownKinds}` |
| `newOwnItemId()`（`:448`） | 通信しない。`own-` ＋ 16 桁の 16 進（`crypto.getRandomValues`） |
| `fetchTciOnboarding(projectId)`（`:458`） | GET `/api/tci/projects/<id>/onboarding` |
| `putTciOnboardingCheck(projectId, itemId, done)`（`:468`） | PUT `.../onboarding/items/<itemId>` 本文 `{done}` |
| `putTciOnboardingOwnItem(projectId, itemId, item)`（`:485`） | PUT `.../onboarding/own-items/<itemId>` 本文 `{phase, text}` |
| `deleteTciOnboardingOwnItem(projectId, itemId)`（`:515`） | DELETE `.../onboarding/own-items/<itemId>` |
| `resetTciOnboarding(projectId)`（`:528`） | DELETE `.../onboarding` |

定数: `ONBOARDING_OWN_TEXT_MAX = 80`（`:445`）。Query キー: `["tci-features"]`、`["features","tci"]`、`["tci-projects", actor]`、`["tci-assets", actor]`、`["tci-brief", actor, projectId]`、`["tci-recommendations", actor, projectId]`、`["tci-feedback", actor, projectId]`、`["tci-why", actor, id]`、`["tci-settings", actor]`、`["work-hub","tci-projects", actor]`、`["work-hub","tci-brief", actor, projectId]`。actor をキーに含めるので、デモ本人を切り替えると別のキャッシュになります。

#### `journal.ts`（192 行）

- デモ本人: `DEMO_MEMBERS` 2 名（`:22-25`）、sessionStorage `journal-actor`、既定 `member-demo-01`（`:27-46`）。切替イベントは無い。
- 送るヘッダ: `X-Journal-Actor`、`X-Journal-Role: member`（`:48-50`）。
- 定数: `MAX_LEARNED = 1000`、`MAX_NEXT_STEP = 500`（`:54-55`）。
- エラー: `JournalApiError`、`journalErrorText`（`:99-113`）: `JOURNAL_AUTH_NOT_CONFIGURED`、`JOURNAL_LIMIT_REACHED`（「保存できるのは 500 件まで」）、404/403/422/401。
- `BASE = "/api/journal/me"`（`:153`）。

| 関数 | メソッドと URL |
|---|---|
| `fetchJournalFeatures`（`:7`） | GET `/api/journal/features` → `{journal}` |
| `fetchEntries`（`:155`） | GET `/api/journal/me/entries` → `JournalList` |
| `createEntry(body)`（`:162`） | POST `/api/journal/me/entries` |
| `updateEntry(entryId, body)`（`:166`） | PUT `/api/journal/me/entries/<id>` |
| `deleteEntry(entryId)`（`:176`） | DELETE `/api/journal/me/entries/<id>` |
| `deleteAllEntries`（`:183`） | DELETE `/api/journal/me/entries` |
| `fetchExport`（`:190`） | GET `/api/journal/me/export` → `JournalExport` |

Query キー: `["journal-features"]`、`["features","journal"]`、`["journal-entries"]`。

#### `growth.ts`（178 行）

- デモ本人: Journal と**同じキー** `journal-actor` を使う（`:27-29`。「1 つの切替で両画面」）。
- 送るヘッダ: `X-Growth-Actor`、`X-Growth-Role: member`（`:49-51`）。
- 定数: `MAX_LINE = 200`、`MAX_FOCUS = 5`、`MAX_EXPERIENCES = 10`、`MAX_OPPORTUNITIES = 10`（`:55-58`）。
- 型: `ProfileBody { supportMode: "challenge"\|"structured_support"\|null, focus[], experiences[], chosenOpportunities[] }`、`GrowthViewData { profile, retentionDays, note }`、`GrowthExport { format: "growth-export-v1", exportedAt, profile }`。
- エラー: `GrowthApiError`、`growthErrorText`（`:100-110`）: `GROWTH_AUTH_NOT_CONFIGURED`、403/422/401。

| 関数 | メソッドと URL |
|---|---|
| `fetchGrowthFeatures`（`:7`） | GET `/api/growth/features` |
| `fetchProfile`（`:148`） | GET `/api/growth/me/profile` |
| `saveProfile(body)`（`:157`） | PUT `/api/growth/me/profile` |
| `deleteProfile`（`:161`） | DELETE `/api/growth/me/profile` |
| `fetchExport`（`:166`） | GET `/api/growth/me/export` |
| `toLines(text)`（`:171`） | 通信しない。行ごとに trim、空行を捨て、重複を 1 つに |

Query キー: `["growth-features"]`、`["features","growth"]`、`["growth-profile"]`。

#### `tste.ts`（1565 行、型が 122 個）

- デモ本人（`:494-556`）: `TsteRole = pl \| staffing \| member \| tno_hr \| admin`、`ROLE_LABEL`（`:496-502`）。sessionStorage `tste-role`、`tste-actor`、イベント `tste-role-change`、既定ロール `pl`。actor の既定は空文字。
- 送るヘッダ: `X-TSTE-Role` は常に、`X-TSTE-Actor` は actor があるときだけ（`:551-556`）。
- エラー: `TsteApiError`（`:558`）、`tsteErrorText`（`:570-584`）: 403 → `TSTE_DECISION_BLOCKED` → 422 → `TSTE_AUTH_NOT_CONFIGURED` → 401 の順（403 が最優先）。
- 内部関数: `get`（`:602`）、`post`（`:609`）、`send(method, url, body, what)`（`:1383`、signal を受けない）。

| 関数（行） | メソッドと URL |
|---|---|
| `fetchTsteDatasets`（`:919`） | GET `/api/tste/datasets` → `DatasetSummary[]` |
| `fetchTsteOverview(datasetId)`（`:929`） | GET `/api/tste/datasets/<id>/overview` |
| `fetchTsteKpi(datasetId)`（`:942`） | GET `/api/tste/datasets/<id>/kpi` |
| `fetchTsteCapabilityGraph(runId, scenarioId)`（`:955`） | GET `/api/tste/scenarios/<run>/capability-graph?scenarioId=` |
| `fetchTsteCapabilityPlan(runId, scenarioId)`（`:969`） | GET `.../capability-graph/complements?scenarioId=` |
| `fetchTsteCapabilityDiff(from, to)`（`:983`） | GET `/api/tste/capability-graph/diff?fromRunId&fromScenarioId&toRunId&toScenarioId` |
| `fetchTsteFeatures`（`:1001`） | GET `/api/tste/features` → `TsteFeatures { capabilityGraph }`（`v3Scenarios` は読まない） |
| `runTsteScenarios(datasetId, seed, signal?, settings?)`（`:1014`） | POST `/api/tste/datasets/<id>/scenarios` 本文 `{seed, ...settings}` |
| `fetchTsteRun(runId)`（`:1030`） | GET `/api/tste/scenarios/<run>` |
| `fetchCapacityPlan(runId, scenarioId)`（`:1081`） | GET `.../capacity?scenarioId=` |
| `recomputeTste(runId, request)`（`:1096`） | POST `.../recompute` |
| `evaluateTsteTeam(runId, assignments)`（`:1111`） | POST `.../evaluate-team` 本文 `{assignments}` |
| `fetchTsteDecisions(runId)`（`:1193`） | GET `.../decisions` |
| `recordTsteDecision(runId, input)`（`:1207`） | POST `.../decisions` |
| `confirmTsteDecision(decisionId, slot, response)`（`:1222`） | POST `/api/tste/decisions/<id>/confirmations` 本文 `{response, slot}` |
| `fetchTsteAudit(limit = 100)`（`:1238`） | GET `/api/tste/audit?limit=` |
| `downloadTsteExport(datasetId, format)`（`:1250`） | GET `/api/tste/datasets/<id>/export?format=`。Blob を作り `<a download>` をクリックして保存。ファイル名は `content-disposition` の `filename="…"`、無ければ `<datasetId>.<format>` |
| `fetchMyProfile(datasetId)`（`:1401`） | GET `/api/tste/me/profile?datasetId=` |
| `saveMyPreference`（`:1414`） | PUT `/api/tste/me/preferences` |
| `revokeMyPreference(datasetId)`（`:1426`） | POST `/api/tste/me/preferences/revoke` |
| `createMyOffer`（`:1435`） | POST `/api/tste/me/support-offers` |
| `revokeMyOffer`（`:1447`） | POST `/api/tste/me/support-offers/<id>/revoke` |
| `fetchMyRequests(datasetId)`（`:1459`） | GET `/api/tste/me/support-requests?datasetId=` |
| `answerMyRequest`（`:1473`） | POST `/api/tste/me/support-requests/<id>/answer` |
| `fetchMyDecisions(datasetId)`（`:1485`） | GET `/api/tste/me/decisions?datasetId=` |
| `fetchMyActivity`（`:1499`） | GET `/api/tste/me/activity?limit=30` |
| `sendSupportRequest`（`:1509`） | POST `/api/tste/scenarios/<run>/support-requests` |
| `withdrawSupportRequest`（`:1528`） | POST `.../support-requests/<id>/withdraw` |
| `fetchRunSupportRequests(runId)`（`:1540`） | GET `.../support-requests` |
| `saveRoleCard(datasetId, roleId, form)`（`:1554`） | PUT `/api/tste/datasets/<id>/roles/<roleId>` |

Query キー（TSTE 画面）: `["tste-features"]`（`staleTime: Infinity`）、`["tste-datasets"]`、`["tste-overview", datasetId]`、`["tste-kpi", datasetId]`、`["tste-run", datasetId, seed, nonce]`、`["tste-run-by-id", runId]`、`["tste-run-requests", runId(, role)]`、`["tste-decisions", runId]`、`["tste-capacity", runId, scenarioId]`、`["tste-capability-graph", runId, scenarioId]`、`["tste-capability-plan", runId, scenarioId]`、`["tste-capability-diff", from, to]`、`["tste-replan-base", datasetId, nonce]`、`["tste-replan-diff-base", baseRunId]`、`["tste-edit", runId, JSON(assignments)]`、`["tste-my-profile"|"tste-my-requests"|"tste-my-decisions"|"tste-my-activity", datasetId, actor]`、`["tste-audit"]`。

#### `admin.ts`（201 行、UI-36）

- `FEATURES`（`:27-77`）: 7 項目。`{ id, label, env, url, key }`。

| id | env | url | key | label |
|---|---|---|---|---|
| `tci` | `NETWORK_COMPASS_TCI` | `/api/tci/features` | `tci` | チーム・案件（Team Context） |
| `dfi` | `NETWORK_COMPASS_DFI` | `/api/dfi/features` | `dfi` | 判断・業務継続（Decision Flow） |
| `dfiAnalytics` | `NETWORK_COMPASS_DFI_ANALYTICS` | `/api/dfi/features` | `analytics` | 判断の流れの集計（Decision Flow が有効なときだけ） |
| `journal` | `NETWORK_COMPASS_JOURNAL` | `/api/journal/features` | `journal` | 学びのジャーナル |
| `growth` | `NETWORK_COMPASS_GROWTH` | `/api/growth/features` | `growth` | 成長のスタジオ |
| `capabilityGraph` | `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH` | `/api/tste/features` | `capabilityGraph` | チーム設計の根拠ネットワーク |
| `tsteExtended` | `NETWORK_COMPASS_TSTE_V3_SCENARIOS` | `/api/tste/features` | `v3Scenarios` | チーム設計の S4〜S6（Opportunity・Resilience・Re:Align） |

- `fetchFeatureStates(signal?)`（`:82-101`）: URL ごとに 1 回だけ `fetch`、読めないものは切。Query キー `["admin-features"]`。
- `ROLES`（`:173-193`）: 文脈ごとのロールとできること（TSTE 5 ロール、DFI 5 ロール、TCI/Journal/Growth は `member` と `admin`）。人数は数えない（`:2-3`）。
- `NOT_CONNECTED`（`:196-201`）: 接続しない外部の仕組み 4 つ（人事・配置、Teams・メール・カレンダー、学習記録、通知配信）。

#### `governance.ts`（146 行、UI-35）

- `CONTEXTS`（`:20-57`）: 5 文脈。`{ id, label, header, personal, features }`。`tste` は `features: null`（常に有効）。`personal: true` は `tci`、`journal`、`growth`（行為者を表示しない）。
- `AUDIT_LIMIT = 50`（`:59`）、`ADMIN_ACTOR = "admin-demo"`（`:60`）。
- `isOn(info)`（`:86-99`）、`toRow(info, event)`（`:101-110`、personal なら `actor: null`）。
- `fetchAudit(info)`（`:112-138`）: 切なら `{state:"off"}`。`GET /api/<id>/audit?limit=50` に `X-<header>-Actor: admin-demo`、`X-<header>-Role: admin` を付けて呼ぶ。失敗は `{state:"error", status, code}`。
- `auditErrorText(status, code)`（`:140-145`）: `…AUTH_NOT_CONFIGURED` / 403 / 401 / その他 の 4 文。
- Query キー: `["governance-audit", info.id]`、`["governance-features"]`。

### 4.4 `lib/api/generated`

- 生成元: `../../packages/contracts/openapi.json`（`openapi-ts.config.ts:4`）。
- 生成器: `@hey-api/openapi-ts` 0.99.0、プラグインは `@hey-api/typescript` だけ（`openapi-ts.config.ts:8`）。型だけを生成し、HTTP クライアントは生成しない。
- 出力: `lib/api/generated/types.gen.ts`（6126 行、型定義）と `index.ts`（468 行、型の再エクスポート）。先頭に「This file is auto-generated by @hey-api/openapi-ts」。
- 手順: `pnpm api-types`（生成＋prettier）、`pnpm api-types:check`（生成後に `git diff --exit-code -- lib/api/generated` で差分が無いことを確かめる）（`package.json` の scripts）。
- 手書きモジュールのうち生成型を使うもの: `insights.ts`、`interactions.ts`、`me.ts`（`NetworkGapResponseSchema`）、`network.ts`、`people.ts`、`recommendations.ts`、`admin.ts`（`TsteRole`）。ほかは手書きの型です。

---

## 5. 外枠とナビゲーション

### 5.1 外枠の組み立て

「AppShell」という名前の部品はありません。外枠は次の 3 つでできています。

1. 合成データの帯 `SyntheticModeBanner` — ルートレイアウトが全ページの先頭に置く（`app/layout.tsx:49`）。
2. 左のナビ `AppRail` — 各画面の部品が自分で置く。
3. CSS の `.app-shell` グリッド — `grid-template-columns: 232px minmax(0, 1fr)`、`min-height: calc(100vh - var(--banner-h, 0px))`（`app/globals.css:102-109`）。

各画面は次の形で書かれています（`AppRail` を置くファイルは features 35 本＋`app/people/[personId]/page.tsx`。`className="app-shell"` は 38 か所）。

```tsx
<div className="app-shell">
  <AppRail />
  <main className="…">…</main>
</div>
```

`SyntheticModeBanner`（`features/shared/synthetic-banner.tsx:7-14`）は `<div className="synthetic-banner" role="note">` に `shell.banner` を表示します。日本語は「合成データ / Shadow Mode / 正式な社内システム未接続」、英語は「Synthetic data / Shadow Mode / Not connected to official company systems」（`lib/i18n/translations.ts:52-57`）。

### 5.2 `AppRail`（`features/shared/app-rail.tsx`）

| 行 | 内容 |
|---|---|
| `:37-40` | `watchAddress`: `popstate` を購読 |
| `:43-49` | `useLoginError`: `useSyncExternalStore` で `location.search` の `login_error` を読む。サーバ側は `null`（水和のずれを防ぐ） |
| `:51-58` | `CompassMark`（SVG、`aria-hidden`） |
| `:60-67` | `getInitials`: 空白で分けた先頭 2 語の頭文字 |
| `:69-96` | `ITEM_LABEL`: ナビ項目 id → `nav` の文言キー |
| `:98-103` | `GROUP_LABEL`: `workspace`→`groupWorkspace` ほか |
| `:113-117` | `useQuery(["me"], fetchMe, staleTime 5 分)` |
| `:119-124` | `useQuery(["session-status"], fetchSessionStatus, retry: false, staleTime 60 秒)` |
| `:126-145` | 機能フラグ 4 つ: `["features","tci"]`、`["features","dfi"]`、`["features","journal"]`、`["features","growth"]`（各 staleTime 5 分） |
| `:149-156` | `navGroups({...})` と `currentItem(groups, pathname)`。フラグは `=== true` のときだけ真（読めない間は切） |
| `:159-169` | メニューが開いている間だけ `keydown` を購読し、Escape で閉じてボタンにフォーカスを戻す |
| `:173-176` | `leave`: `signOut()` が成功したら `window.location.reload()`（キャッシュを残さないため） |
| `:178-190` | 各リンク: `aria-current="page"`（現在の項目だけ）、`className` は `rail-link` / `rail-link rail-link--child`、`title` に項目名、クリックでメニューを閉じる |
| `:193-197` | `<aside aria-label="メインナビゲーション" className="app-rail" data-menu-open>` |
| `:198-210` | ブランド表示「Network / Compass」「Accenture Japan」 |
| `:213-225` | ログイン失敗の文（`role="alert"`）と閉じるボタン（`aria-label` = `session.dismiss`）。メニューの外に置き、閉じていても見える |
| `:227-244` | メニューボタン: `aria-controls`、`aria-expanded`、`aria-label` = 「メニューを開く」/「メニューを閉じる」 |
| `:246-270` | `.rail-body` → `<nav>` → グループごとに `role="group"` ＋ `aria-labelledby`、見出しは `<p className="rail-group-label">`。項目ごとに `.rail-area`（現在の領域なら `data-open="true"`）、親リンクの下に子リンク |
| `:273-292` | 言語切替ボタン「JP / EN」。`aria-label` は日本語表示中 "Switch to English"、英語表示中「日本語に切り替え」 |
| `:294-306` | `sessionStatus.login` が真のときだけ: サインイン済みなら「ログアウト」ボタン、未なら `<a href="/api/session/login?returnTo=<現在のパス>">ログイン</a>` |
| `:308-346` | 本人表示（アバター画像か頭文字、無ければ "ME"、名前、所属名か役割）。`aria-label` は「<名前>のプロフィール」。下向きの山形アイコンがあるが、開くメニューは無い |

### 5.3 `nav-model.ts` の全項目

型（`features/shared/nav-model.ts:4-54`）:

- `NavGroupId = "workspace" | "discover" | "enablement" | "preferences"`
- `NavItemId`: 26 個（下表）
- `NavItem { id, href, prefix, children? }`
- `NavFeatures { tci: boolean; dfi: boolean; dfiAnalytics?: boolean; journal?: boolean; growth?: boolean }`

`navGroups(features)`（`:193-216`）が返す並び:

| グループ | 親項目 id | href | prefix | 子（id / href / prefix） | 表示条件 | 文言（ja / en） | 定義行 |
|---|---|---|---|---|---|---|---|
| workspace | `home` | `/` | `/` | — | 常に | ホーム / Home | `:56` |
| workspace | `teamContext` | `/tci` | `/tci` | `tciAssets` / `/tci/assets` / `/tci/assets`（使える資産 / Asset library） | `features.tci` | チーム・案件 / Team Context | `:58-63` |
| workspace | `decisionFlow` | `/dfi` | `/dfi` | `dfiPolicies` / `/dfi/policies`（判断の規則と委任）、`dfiContinuity` / `/dfi/continuity`（判断待ちの間の業務）、`dfiAnalytics` / `/dfi/analytics`（判断の流れの集計、`features.dfiAnalytics === true` のときだけ） | `features.dfi` | 判断・業務継続 / Decision Flow | `:64-87` |
| workspace | `collaboration` | `/collaboration` | `/collaboration` | `communication` / `/collaboration/communication`（伝え方の下書き）、`leadership` / `/collaboration/leadership`（リーダーの準備）、`ruleEvolution` / `/team-improvement/rules`（ルールの見直し） | 常に | 協働 / Collaboration | `:147-173` |
| discover | `myNetwork` | `/network` | `/network` | `networkHealth` / `/network/health`（ネットワーク状態） | 常に | マイネットワーク / My Network | `:89-96` |
| discover | `discovery` | `/people` | `/people` | `recommendations` / `/recommendations`（おすすめ）、`connect` / `/connect`（関係を深める）、`scout` / `/scout`（スカウト） | 常に | 人・知識を探す / Discovery | `:98-111` |
| enablement | `teamDesign` | `/tste/scenarios` | `/tste` | `workDesign` / `/team-design/work`（仕事の分け方） | 常に | チーム設計 / Team Design | `:113-125` |
| enablement | `growthStudio` | `/growth` | `/growth` | — | `features.growth` | 成長のスタジオ / Growth Studio | `:127-131` |
| enablement | `learningJournal` | `/growth/journal` | `/growth/journal` | — | `features.journal` | 学びのジャーナル / Learning Journal | `:133-137` |
| enablement | `aiReview` | `/growth/review` | `/growth/review` | — | 常に | AI の出力の見直し / AI output review | `:140-144` |
| preferences | `governance` | `/governance` | `/governance` | `administration` / `/admin` / `/admin`（環境と設定 / Environment） | 常に | 監査と機能の状態 / Audit & features | `:176-181` |
| preferences | `settings` | `/settings` | `/settings` | `privacy` / `/settings/privacy`（公開範囲と同意） | 常に | 公開・設定 / Privacy & Settings | `:183-190` |

グループ見出し: ワークスペース / Workspace、つながりを探す / Discover、チームづくり / Enablement、設定 / Preferences（`lib/i18n/translations.ts:43-46`）。

ナビに項目が無いページ: `/ramp`、`/project`（転送のみ）、`/tste`（転送のみ）。`/people/[personId]` と `/tste/*` は prefix で親項目に属します。

### 5.4 アクティブ判定

- `belongs(item, pathname)`（`:224-227`）: prefix が `/` なら完全一致のみ。それ以外は `pathname === prefix` か `pathname.startsWith(prefix + "/")`（`/networkx` は `/network` に属さない）。
- `currentItem(groups, pathname)`（`:233-248`）: 親と子を全部並べ、属する項目のうち prefix が最も長いもの 1 つの id。`pathname` が `null` なら `null`。子ページでは子だけが現在になり、`aria-current` は 1 リンクだけに付く。
- `isInArea(item, current)`（`:251-256`）: 親自身か子のどれかが現在なら真。`AppRail` は `.rail-area` に `data-open="true"` を付ける。

例:

| pathname | currentItem |
|---|---|
| `/` | `home` |
| `/people/abc` | `discovery` |
| `/tste/decisions` | `teamDesign` |
| `/team-design/work` | `workDesign`（親 `teamDesign` の領域が開く） |
| `/growth/review` | `aiReview` |
| `/ramp` | `null` |

### 5.5 ナビのアイコン（`features/shared/nav-icons.tsx`）

- `ICONS: Record<NavItemId, ReactNode>`（`:13-209`）に 26 項目すべての SVG パスがあります。線のアイコンは共通の `stroke`（`fill: none`、`stroke: currentColor`、丸い端、`strokeWidth: 1.4`、`:5-11`）を使います。
- `NavIcon({ id })`（`:211-217`）は `<svg aria-hidden="true" fill="none" viewBox="0 0 24 24">` で返します。名前は隣の `.rail-label` が担います。

### 5.6 外枠の CSS とレスポンシブ（`app/shell.css`）

| 幅 | 見え方 | 行 |
|---|---|---|
| 1025px 以上 | 左に 232px のレール（`--rail-w`）、`position: sticky; top: var(--banner-h)`、高さ `calc(100vh - var(--banner-h))` | `app/shell.css:37-43`、`app/globals.css:102-121` |
| 1024px 以下 | アイコンだけ 72px（`--rail-w-collapsed`）。ブランド文字・グループ見出しを隠し、`.rail-label` は視覚的に隠す（読み上げは残る）。ログイン失敗文はレールの右に浮かせる | `app/shell.css:97-161` |
| 768px 以下 | 上部バー（最小高 56px）とメニューボタン（44×44px）。`.rail-body` は既定で非表示、`data-menu-open="true"` で絶対配置のドロップダウンとして表示。リンクの最小高 44px | `app/shell.css:165-269` |
| 480px 以下 | 合成データの帯の文字を 0.68rem に | `app/shell.css:271-276` |
| 動きを減らす設定 | `.rail-link` の transition を無効 | `app/shell.css:278-282` |

現在のリンク: `background: rgba(109, 95, 208, 0.1)`、`color: var(--accent)`、`font-weight: 650`（`app/globals.css:292-296`）。

---

## 6. 文言と多言語

### 6.1 仕組み

- `lib/i18n/locale-context.tsx`:
  - `Locale = "ja" | "en"`、`T = { ja: string; en: string }`（`:7-8`）。
  - `LocaleProvider`（`:20-42`）: localStorage `nc-locale` を `useStorageItem` で読む。サーバと水和中は日本語。`toggle()` は状態を切り替え、`localStorage.setItem("nc-locale", next)` を試み、失敗は無視（保存できなくても今の訪問中は切り替わる）。
  - `useLocale()`（`:44-46`）、`useT()`（`:49-52`）: `(t: T) => t[locale]`。
- `lib/i18n/translations.ts`: 文言は `{ ja, en } satisfies T` の組で、グループごとの定数オブジェクトにまとめています。引き方は `t(nav.home)` のように、オブジェクトのプロパティを直接渡します。文字列キーで探す辞書ではないので、存在しないキーは型検査で止まります。
- 補間の仕組みはありません。数を含む文は接頭辞と接尾辞を別キーにしています（例 `scout.resultCount` と `resultCountSuffix`、`settings.windowLabelPrefix` と `windowLabelSuffix`）。
- `<html lang>` は常に `"ja"` です（`app/layout.tsx:28`）。

### 6.2 文言のグループ

| グループ | 行 | キー数 | 使う場所 |
|---|---|---|---|
| `nav` | `:4-49` | 32 | app-rail |
| `shell` | `:52-57` | 1（`banner`） | synthetic-banner |
| `session` | `:60-76` | 6（`login, logout, dismiss, denied, state, exchange`） | app-rail |
| `home` | `:79-219` | 44 | home-screen、insights-section |
| `recommendedActions(locale)` | `:222-253` | 関数。絵文字・題・説明の 3 件の配列 | home |
| `ramp` | `:255-274` | 6 | network-ramp-view |
| `scout` | `:277-311` | 12 | scout-view |
| `settings` | `:314-409` | 31 | settings-view |
| `time` | `:412-423` | 10（今、今日、昨日、時間前 …） | 相対時刻の表示 |
| `connect` | `:426-480` | 17 | connect-view |
| `peopleSearch` | `:483-503` | 7 | network/people-search |
| `health` | `:506-594` | 36 | network-health-view |
| `workHub` | `:597-730` | 49 | home/work-hub |
| `privacy` | `:733-858` | 39 | settings/privacy-view |

`translations.ts` を読む部品は 12 本だけです（connect-view、home-screen、insights-section、work-hub、network-health-view、people-search、network-ramp-view、scout-view、privacy-view、settings-view、app-rail、synthetic-banner）。DFI、TCI、TSTE、Journal、Growth、ガバナンス、管理、協働、探索、おすすめ、人物ページなどは日本語を直接書いており、英語に切り替えても日本語のままです。

---

## 7. デザイントークンと CSS 構成、レスポンシブ

### 7.1 CSS ファイルの構成

すべてグローバル CSS で、CSS Modules や CSS-in-JS は使っていません。読み込み順は第 1.3 節のとおりです。

| ファイル | 行数 | 担当 |
|---|---|---|
| `app/globals.css` | 6372 | トークン、共通要素、ナビの基本、ホーム、ネットワーク画面とドロワー、人物ページ、設定、探索、Connect、スカウト、TSTE（`:5675` 以降）、DFI の Brief（`:6350` 以降） |
| `app/shell.css` | 282 | 合成データの帯、レールの寸法、狭い画面のメニュー |
| `app/tci.css` | 244 | Team Context（Brief の 2 列など） |
| `app/privacy.css` | 117 | 公開範囲と同意 |
| `app/continuity.css` | 56 | 判断待ちの間の業務（4 列のボード） |
| `app/dfi.css` | 41 | DFI の作業台（受信箱と Brief） |
| `app/growth.css` | 27 | 成長のスタジオ |
| `app/journal.css` | 27 | 学びのジャーナル |
| `app/collaboration.css` | 194 | 伝え方の下書きほか協働 |
| `app/team-design.css` | 101 | チーム設計の S1〜S6 の帯とガードレール |
| `app/recommendations.css` | 224 | おすすめ画面 |
| `app/work-hub.css` | 337 | ホームの作業ハブ |

`globals.css` の主な区切り（コメント見出し）: グラフ領域の暗い配色（`:22`）、言語切替（`:184`）、ドロワー（`:1126`）、ネットワークの統計行（`:2349`）、ホーム（`:2531`）、写真カード（`:3109`）、投資おすすめ（`:3180`）、再接続一覧（`:3208`）、ドロワーの全画面リンク（`:3384`）、紹介パス（`:3398`）、Project Compatibility（`:3433`）、Team Suggestions（`:3890`）、人物ページ（`:4158`）、スキル一致チップ（`:4446`）、Value Ledger（`:4482`）、ネットワーク状態の注記（`:4520`）、設定ページ（`:4530`）、ネットワークの空白（`:4779`）、ホームの気づき（`:4813`）、おすすめ行動（`:4923`）、ホームのグリッド（`:4982`）、ネットワーク状態（`:5099`）、People / Explore（`:5165`）、Connect（`:5267`）、スキル公開切替（`:5439`）、閲覧履歴（`:5479`）、スカウト（`:5550`）、TSTE（`:5675`）、DFI（`:6350`）。

### 7.2 デザイントークン

**基本（明るい配色）** — `:root`（`app/globals.css:1-20`）、`color-scheme: light`

| トークン | 値 |
|---|---|
| `--canvas` | `#f2f2f7` |
| `--canvas-deep` | `#ffffff` |
| `--surface` | `#ffffff` |
| `--surface-raised` | `#f7f7fb` |
| `--surface-soft` | `#ededf5` |
| `--border` | `rgba(20, 20, 50, 0.09)` |
| `--border-strong` | `rgba(20, 20, 50, 0.16)` |
| `--text` | `#1a1a2e` |
| `--text-soft` | `#52526e` |
| `--muted` | `#676786` |
| `--accent` | `#a100ff`（コメント「Accenture brand purple」） |
| `--accent-bright` | `#7800be` |
| `--mint` | `#2db5a0` |
| `--mint-text` | `#0f6e5f` |
| `--danger` | `#c0354c` |
| `--shadow` | `0 4px 24px rgba(0, 0, 0, 0.08)` |

**暗い領域の上書き** — `.graph-panel, .network-context, .person-drawer, .network-notice, .graph-hover-summary`（`app/globals.css:23-47`）、`color-scheme: dark`

| トークン | 値 |
|---|---|
| `--canvas` | `#071019` |
| `--canvas-deep` | `#050b12` |
| `--surface` | `#0d1722` |
| `--surface-raised` | `#111e2b` |
| `--surface-soft` | `#152332` |
| `--border` | `rgba(157, 178, 207, 0.14)` |
| `--border-strong` | `rgba(157, 178, 207, 0.25)` |
| `--text` | `#f1f5fb` |
| `--text-soft` | `#c4cfdd` |
| `--muted` | `#96a4b8` |
| `--accent` | `#c966ff` |
| `--accent-bright` | `#e8aaff` |
| `--mint` | `#67d7c4` |
| `--mint-text` | `#67d7c4` |
| `--danger` | `#e88c9b` |
| `--shadow` | `0 24px 80px rgba(0, 0, 0, 0.3)` |

`.graph-panel` の背景は `#071019`（`:49-51`）。

**外枠の寸法** — `:root`（`app/shell.css:9-13`）

| トークン | 値 |
|---|---|
| `--banner-h` | `30px` |
| `--rail-w` | `232px` |
| `--rail-w-collapsed` | `72px` |

ほかの共通指定:

- フォント: `Inter, "Noto Sans JP", ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`（`app/globals.css:61-73`）。
- `body` の背景は `var(--canvas-deep)`、文字は `var(--text)`。
- `button:focus-visible, a:focus-visible` に `outline: 2px solid var(--accent-bright); outline-offset: 3px`（`:87-91`）。レールのリンクとメニューボタンは `outline-offset: 2px`（`app/shell.css:89-93`）。
- `.sr-only`（`:94-102`）: 画面には出さず読み上げだけに残す。
- 合成データの帯: 背景 `#2b1745`、文字 `#ffffff`、0.74rem、太さ 600、`position: sticky; top: 0; z-index: 60`（`app/shell.css:17-33`）。

トークンのコントラストは `tests/design-tokens-contrast.test.ts` が `globals.css` を読んで確かめます（文字色と面の組み合わせで 4.5:1 以上、帯は白地に濃い紫、`--mint` を文字色に使わない、暗い領域の緑）。

### 7.3 ブレークポイント（CSS にあるものすべて）

| 条件 | ファイル:行 | 何が変わるか |
|---|---|---|
| `max-width: 1200px` | `app/continuity.css:46` | 継続ボードの列 |
| `max-width: 1100px` | `app/globals.css:4991`、`:6138`、`app/collaboration.css:114`、`:152` | ホームのグリッド 2 列、TSTE のグリッド 1 列、協働 |
| `min-width: 1100px` | `app/dfi.css:20` | DFI の受信箱と Brief を横並び |
| `max-width: 1024px` | `app/shell.css:97`、`app/work-hub.css:323` | レールをアイコンだけに、作業ハブ |
| `max-width: 980px` | `app/globals.css:5028` | ネットワーク画面 1 列、文脈パネルを隠す、ドロワーを固定配置 |
| `max-width: 900px` | `app/recommendations.css:178`、`app/tci.css:84`、`:202` | おすすめ、TCI の 2 列 |
| `max-width: 768px` | `app/shell.css:165`、`app/globals.css:5047`、`app/work-hub.css:331` | 上部バーとメニュー、ドロワーの上端 |
| `max-width: 700px` | `app/continuity.css:52`、`app/privacy.css:109`、`app/recommendations.css:184` | |
| `max-width: 680px` | `app/globals.css:4998`、`:5010` | ホームのグリッド 1 列、写真カード 2 列 |
| `max-width: 640px` | `app/globals.css:5053`、`app/collaboration.css:120`、`app/team-design.css:92` | ネットワークのヘッダとツールバー、ドロワー全幅 |
| `max-width: 480px` | `app/shell.css:271` | 帯の文字を小さく |
| `max-width: 420px` | `app/globals.css:5016` | 写真カード 1 列 |
| `prefers-reduced-motion: reduce` | `app/globals.css:5089`、`app/shell.css:278` | アニメーションを実質止める（0.01ms・1 回、`scroll-behavior: auto`）、レールの transition 無効 |

E2E（リポジトリ直下の `tests/e2e/shell-smoke.spec.ts:77-91`）は 1440・1024・768・390px で横スクロールが出ないことを確かめます。

---

## 8. 共通の振る舞い

### 8.1 エラー表示

- ルート単位の `error.tsx` は無く、React のエラー境界も使っていません。データ取得の失敗は各画面が `useQuery` の `isError` / `error` を見て、その場に文を出します。
- 文脈 API（DFI・TCI・TSTE・Journal・Growth）の失敗は `xxxErrorText(error, fallback)` で日本語に置き換え、サーバの詳細（`message` など）は見せません（各 `lib/api/*.ts` のコメント「Never echoes server detail.」）。
- コア領域の失敗は型付きエラーか素の `Error` で、状態コードを区別しません。文言は画面側の固定文（例: 人物ページ「プロフィールの読み込みに失敗しました。」、`home.error`、`health.error`、`peopleSearch.error`）。
- 書き込みが Origin 確認で拒否されると 403 `ORIGIN_NOT_ALLOWED`、文脈 API なら各 `ErrorText` で「…許可されていません。」になります。
- 監査画面は `auditErrorText` の 4 種類の文（第 4.3 節）。
- ログイン失敗は `?login_error=` をレールが読み、`role="alert"` で出します（第 5.2 節）。
- `role="alert"` は features 全体で 80 か所あります。
- 再試行は QueryClient の `retry: 1`（1 回だけ自動で再試行）。いくつかの画面は「もう一度」等のボタンを持ちます（`workHub.retry`、`privacy.retry` などの文言がある）。

### 8.2 読み込み中

- 共通の部品はありません。2 つの型があります。
  - `.loading-orbit`（回る点、span 4 個、`app/globals.css:2265-2310`）: ホーム、ネットワーク、ネットワーク状態、Connect、Ramp、人物ページ。
  - 文字だけ: `<p className="tste-muted" role="status">読み込み中…</p>`（DFI・TSTE などの画面。例 `features/dfi/dfi-workspace.tsx:279-283`）。「読み込み中」を含む行は features と app で 39 か所。
- `role="status"` は 66 か所、`aria-live` 8 か所、`aria-busy` 6 か所。
- TSTE の 3 ページは `<Suspense fallback={null}>` で包みます（中で `useSearchParams` を使うため。fallback は何も出さない）。
- 機能フラグを読むまでは「切」として扱うので、ナビの該当項目は後から現れます。

### 8.3 空と「有効になっていない」

- 機能が切れている画面は、`role="note"` などで「この環境では、<機能名>はまだ有効になっていません。」を出し、中身を描きません（dfi-workspace `:285-289`、analytics-view `:146`、continuity-view `:318`、policies-view `:297`、growth-view `:328`、journal-view `:332`、asset-library `:191`、tci-workspace `:608`、governance-view `:45`、collaboration-hub `:104`、recommendation-studio `:335`、discovery-categories `:26`）。
- 結果が空のときの文言は文言ファイルにあります（例 `home.noSuggestions`、`ramp.empty` / `emptyTip`、`scout.noResults`、`connect.noResults`、`peopleSearch.noResults`、`settings.noSkills`、`settings.noViewers`）。
- 製品の不変条件「欠けたデータは弱い関係の証拠ではない」に合わせ、空は「まだ記録がない」「提案できる相手がいない」と表現します（例 `ramp.empty`「現在、ご提案できる相手がいません。」）。

### 8.4 アクセシビリティの約束ごと

- ナビは `<aside aria-label="メインナビゲーション">`、グループは `role="group"` ＋ `aria-labelledby`、現在のページは `aria-current="page"` が 1 つだけ。
- アイコンはすべて `aria-hidden="true"`、名前は隣の文字が担う。アイコンだけの幅では文字を視覚的に隠して読み上げに残す（`app/shell.css:119-126`）。
- 狭い画面のメニュー: `aria-expanded`、`aria-controls`、Escape で閉じてフォーカスを戻す、リンクを選ぶと閉じる。タップ領域 44px。
- フォーカスリングは `:focus-visible` に 2px の `--accent-bright`。
- 状態は色だけで伝えず文字で書く（`app/privacy.css`、`app/recommendations.css`、`app/work-hub.css` 冒頭のコメント）。
- 動きを減らす設定を尊重する（第 7.3 節）。
- JavaScript が無効なときは `<noscript>` の赤帯（第 1.3 節）。

### 8.5 ブラウザの保存領域

サーバへ送らない、このブラウザだけの記憶です。

| キー | 領域 | 書く場所 | 中身 | 寿命・上限 |
|---|---|---|---|---|
| `nc-locale` | localStorage | `lib/i18n/locale-context.tsx:31` | `"ja"` / `"en"` | 無期限 |
| `nc-reco-limit` | localStorage | `lib/recommendation-limit.ts:4`、`:27-37` | 1〜6 の整数（既定 3） | 無期限。書けないときはモジュール内の変数 `memory` に保持 |
| `nc_insight_dismissals` | localStorage | `lib/insight-dismissals.ts:7` | `{ <insightId>: <時刻ms> }` | 30 日、最大 50 件（新しい順）、id は 100 字まで |
| `nc_next_action_dismissals` | localStorage | `lib/next-action-dismissals.ts:11` | 同上 | 同上（実装を共有） |
| `nc_project_skill_names` | sessionStorage | 読むのは `lib/browser-storage.ts:30-43` | 文字列配列の JSON | 書く場所がコードに無い |
| `dfi-role` / `dfi-actor` | sessionStorage | `lib/api/dfi.ts:181-182` | デモのロール・操作者 | タブを閉じるまで |
| `tci-actor` | sessionStorage | `lib/api/tci.ts:150` | デモの操作者 | 同上 |
| `journal-actor` | sessionStorage | `lib/api/journal.ts:27`、`lib/api/growth.ts:28` | デモの操作者（Journal と Growth で共有） | 同上 |
| `tste-role` / `tste-actor` | sessionStorage | `lib/api/tste.ts:504-505` | デモのロール・操作者 | 同上 |

`lib/browser-storage.ts`:

- `useStorageItem(area, key)`（`:22-28`）: `useSyncExternalStore` で値を読む。購読するのは `storage` イベントだけ（別タブでの変更）。サーバと保存領域が使えないときは `null`。
- `useProjectSkillNames()`（`:32-43`）: 上のキーを JSON 配列として読む。壊れていれば空配列。

`lib/insight-dismissals.ts`:

- `dismissedIds(now?, store?, key?)`（`:56-67`）: 期限内の id の集合。壊れたデータは「何も伏せていない」。
- `dismissInsight(insightId, now?, store?, key?)`（`:70-88`）: 期限切れを捨て、追加し、新しい 50 件だけ保存。保存できなければ `false`。
- `restoreDismissed(id, now?, store?, key?)`（`:91-106`）: 1 件を戻す。
- テストのため `store`（`getItem`・`setItem` だけ）と `now` を差し替えられます。

`lib/next-action-dismissals.ts`: `dismissedActionIds`、`dismissAction`、`restoreAction`（`:15-36`）。キーだけを変えて上の関数を呼びます。

`lib/recommendation-limit.ts`:

- `clampLimit(value)`（`:13-17`）: 整数でなければ 3、1〜6 に丸める。
- `readLimit()`（`:19-26`）、`saveLimit(value)`（`:28-38`、変更イベント `nc-reco-limit-change` を出す）、`subscribeLimit(onChange)`（`:40-47`、自前イベントと `storage` を購読）。

---

## 9. 定数一覧

| 定数 | 値 | 場所 |
|---|---|---|
| `DEFAULT_API_URL` | `http://127.0.0.1:8000` | `lib/server/api-proxy.ts:5`、`app/api/tste/datasets/[datasetId]/export/route.ts:7` |
| 本文を持たない状態 | 204, 205, 304 | `lib/server/api-proxy.ts:26` |
| `SESSION_COOKIE` | `nc_session` | `lib/server/identity-forward.ts:10` |
| `SAFE_METHODS` | GET, HEAD, OPTIONS | `lib/server/identity-forward.ts:11` |
| `LOGIN_COOKIE` / パス / 寿命 | `nc_login` / `/api/session` / 600 秒 | `lib/server/oidc-login.ts:9-11` |
| セッション寿命の範囲 | 60〜28800 秒 | `lib/server/oidc-login.ts:12-13` |
| トークン最大長 | 3800 字 | `lib/server/oidc-login.ts:15` |
| トークン応答の最大長 | 16384 字 | `lib/server/oidc-login.ts:16` |
| トークン交換の打ち切り | 5000ms | `lib/server/oidc-login.ts:17` |
| `code` 最大長 | 2048 | `lib/server/oidc-login.ts:246` |
| `returnTo` 最大長 | 200 | `lib/server/oidc-login.ts:88` |
| OIDC の既定 scope | `openid` | `lib/server/oidc-login.ts:70` |
| 監査 limit | 既定 100、1〜200 | `lib/server/audit-route.ts:6-9` |
| おすすめ limit | `^[1-6]$` | `app/api/recommendations/route.ts:8` |
| 投資おすすめの skill | 1〜100 字、制御文字なし | `app/api/recommendations/investment/route.ts:12-18` |
| 人物検索の許可キー | q, limit, cursor, organizationId, communityId, activityId, skillId | `app/api/people/search/route.ts:5-13` |
| 書き出し形式 | json, roles_csv, evidence_csv | `app/api/tste/datasets/[datasetId]/export/route.ts:8` |
| フラグの真の値 | 1, true, yes, on | 各 `features/route.ts` |
| QueryClient 既定 | staleTime 60000、retry 1、refetchOnWindowFocus false、networkMode always | `app/providers.tsx:13-18` |
| レールの me / フラグの staleTime | 300000（5 分） | `features/shared/app-rail.tsx:116`、`:129` ほか |
| session-status の staleTime | 60000、retry false | `features/shared/app-rail.tsx:122-123` |
| `searchPeople` limit | 8 | `lib/api/people.ts:41` |
| `searchPeopleFiltered` limit | 30 | `lib/api/people.ts:54` |
| `AUDIT_LIMIT`（ガバナンス） | 50 | `lib/api/governance.ts:59` |
| `ADMIN_ACTOR` | `admin-demo` | `lib/api/governance.ts:60` |
| `fetchDfiAudit` の limit | 100 | `lib/api/dfi.ts:431` |
| `fetchTsteAudit` の既定 limit | 100 | `lib/api/tste.ts:1239` |
| `fetchMyActivity` の limit | 30 | `lib/api/tste.ts:1503` |
| `ONBOARDING_OWN_TEXT_MAX` | 80 | `lib/api/tci.ts:445` |
| `MAX_LEARNED` / `MAX_NEXT_STEP` | 1000 / 500 | `lib/api/journal.ts:54-55` |
| `MAX_LINE` / `MAX_FOCUS` / `MAX_EXPERIENCES` / `MAX_OPPORTUNITIES` | 200 / 5 / 10 / 10 | `lib/api/growth.ts:55-58` |
| デモの既定ロール | DFI `member`、TSTE `pl` | `lib/api/dfi.ts:184`、`lib/api/tste.ts:507` |
| デモの既定操作者 | `member-demo-01`（TCI・Journal・Growth） | `lib/api/tci.ts:152`、`lib/api/journal.ts:28`、`lib/api/growth.ts:29` |
| `DISMISS_DAYS` / 最大件数 / id 最大長 | 30 / 50 / 100 | `lib/insight-dismissals.ts:8-11` |
| おすすめ件数 | 既定 3、1〜6 | `lib/recommendation-limit.ts:6-8` |
| `--banner-h` / `--rail-w` / `--rail-w-collapsed` | 30px / 232px / 72px | `app/shell.css:10-12` |
| UUID の形（`/people?organizationId`） | `^[0-9a-f]{8}-…-[0-9a-f]{12}$`（大文字小文字無視） | `app/people/page.tsx:3-4` |
| 人物ページの接点の表示件数 | 8 | `app/people/[personId]/page.tsx:296` |

---

## 10. 試験との対応

Vitest の設定: `environment: "jsdom"`、`globals: true`、`include: tests/**/*.test.{ts,tsx}`、`setupFiles: ./tests/setup.ts`（`vitest.config.ts`）。`tests/setup.ts` は jest-dom を読み、`asyncUtilTimeout` を 5000ms にしています。

| 対象 | テストファイル | 確かめていること（describe / it の要旨） |
|---|---|---|
| `proxyWrite`、コアの書き込みルート | `tests/api-proxy-writes.test.ts` | Origin が無い・他サイトなら拒否して何も送らない、同一サイトと許可した Origin は転送、GET は Origin 無しで通る、skill id は別パスに届かないよう符号化 |
| `identity-forward.ts` | `tests/identity-forward.test.ts` | auth mode の判定、Cookie の形、oidc で Bearer にしてブラウザの申告を捨てる、actor を送らない、文脈ごとに選べる、demo は本番で拒否・oidc は本番でも可、Origin 確認（読み取りは対象外、偽装 Origin の拒否、追加 Origin）、セッション Cookie の消去と Secure |
| `oidc-login.ts`、session/login・callback | `tests/oidc-login.test.ts` | 設定が揃ったときだけ有効、scope の既定、危ない URL の拒否、http は localhost かつ本番以外、戻り先の制限、state と PKCE、毎回新しい値、短い httpOnly Cookie、交換と寿命の丸め、エラー状態・形の悪い寿命の拒否、提供者の不達・遅延・転送・過大応答、改ざんされた戻り先、ルートは未設定なら存在しない |
| session/status、`lib/api/session.ts` | `tests/session-status.test.ts` | 未設定ならサインイン無し、トークンを返さない、形の悪い Cookie を数えない、ブラウザ側ははっきりした yes のときだけボタン、POST でサインアウト、`login_error` は 3 種だけ |
| debug-js | `tests/debug-js-route.test.ts` | 開発中は出る、本番では存在しない |
| DFI catch-all | `tests/dfi-proxy.test.ts` | policies・delegations の GET、要求の操作、作業計画の POST、PUT/PATCH/DELETE のハンドラが無い |
| TCI catch-all・features | `tests/tci-proxy.test.ts` | 許可表どおりの読み書き、GET/PUT/DELETE 以外のハンドラが無い、DELETE の本文無し転送、Origin 拒否、クエリの素通し、30 日計画、oidc は文脈ごと、本番は oidc 以外閉じる、features ルート |
| Journal catch-all | `tests/journal-proxy.test.ts` | 許可表、Origin 拒否、本人ヘッダだけを送る |
| Growth catch-all | `tests/growth-proxy.test.ts` | 許可表、使わないメソッドのハンドラが無い、Origin 拒否、本人ヘッダだけ |
| 監査ルート（tci/journal/growth） | `tests/governance-audit-route.test.ts` | limit だけを範囲内で転送、範囲外は拒否、GET だけ、ブラウザの申告をそのまま API に渡す |
| TSTE の一部ルート | `tests/tste-support-route.test.ts` | 支援依頼の取り下げ POST、capacity の GET がクエリを付けて転送 |
| おすすめルート | `tests/recommendations-proxy.test.ts` | limit は 1〜6 だけ、ほかのパラメータは転送しない、investment は type を固定し skill を符号化・長さ制限、混ざった skill の密輸を防ぐ |
| `nav-model.ts` | `tests/nav-model.test.ts` | 旧ナビのページがすべて残る、Journal・Growth・DFI 集計・TCI・DFI はフラグのときだけ、監査と管理は設定グループ、協働の子、仕事の分け方、AI 見直し、資産ライブラリ、無いルートへのリンクが無い、重複が無い、ホームが先頭・設定が最後、`currentItem` の最長一致と子優先、似た文字列で始まるパスを含めない、`isInArea` |
| `AppRail` | `tests/app-rail-session.test.tsx` | サインインボタンの有無と戻り先、サインアウト後の再読込と失敗時、ログイン失敗の表示・閉じる・SSR に含めない・未知のコードは無視、TCI/DFI のリンクはフラグ次第、狭い画面のメニュー（開閉、Escape、リンク選択で閉じる）、グループと aria-current が 1 つ |
| `SyntheticModeBanner` | `tests/synthetic-banner.test.tsx` | 合成データ・Shadow Mode・未接続を言う |
| `LocaleProvider`、`useProjectSkillNames` | `tests/locale-context.test.tsx` | 既定は日本語、保存した英語の適用、切替と保存、保存できなくても切り替わる、スキル名の読み取り |
| `insight-dismissals.ts` と気づき欄 | `tests/insight-dismissals.test.tsx` | 30 日、id と時刻だけ、期限切れの掃除、最大 50 件、壊れたデータ、空・長すぎる id、保存不可、画面の「今は見ない」、サーバに何も送らない |
| `next-action-dismissals.ts` | `tests/next-action-dismissals.test.ts` | 気づきと別のキー、同じ日数、1 件だけ戻す、保存不可でも例外を投げない、同じ id の気づきの印を消さない |
| `recommendation-limit.ts` | `tests/recommendation-limit.test.ts` | 既定 3、保存と読み戻し、1〜6 以外は無視、保存不可で既定 |
| デザイントークン | `tests/design-tokens-contrast.test.ts` | 文字と面の組み合わせで 4.5:1 以上、帯は白地に濃い紫、`--mint` を文字色に使わない、暗い領域の緑 |
| TSTE のナビとロール | `tests/tste-nav.test.tsx` | （TSTE 章で扱う） |

E2E（リポジトリ直下の `tests/e2e/shell-smoke.spec.ts`、Playwright、131 行）:

| テスト | 内容 |
|---|---|
| `:18-44` | `/`、`/network`、`/settings`、`/settings/privacy` が 200 で開き、「メインナビゲーション」の中に「ホーム」「マイネットワーク」「公開・設定」、h1、合成データの帯があり、スクリプトエラーが無い |
| `:46-57` | ナビのリンクで `/network` → `/settings` → `/` に移れる |
| `:59-75` | 390px 幅でリンクがメニューの中に隠れ、ボタンで開き、Escape で閉じ、リンクで移れる |
| `:77-91` | 1440・1024・768・390px で `/`、`/network`、`/settings` が横にはみ出さない |
| `:93-131` | 390px 幅で `/`、`/people`、`/connect`、`/scout`、`/network/health`、`/tci`、`/settings/privacy` の `main` の中に画面より広い要素が無い |

テストが無い部分: コア領域の読み取りルート（`/api/network` など単純な転送）、TSTE の catch-all の許可表そのもの、`/api/tste/audit`、書き出しルート、`/api/dfi/features`・`/api/journal/features`・`/api/growth/features`・`/api/tste/features` 単体（TCI の features だけ `tci-proxy.test.ts` にある）、`lib/api/*.ts` の各関数（画面のテストを通して間接的に使われる）。この一覧は今回 grep で見た範囲での判断です。

---

## 11. コードから読み取れない点・気づいた不整合

直していません。記録だけです。

1. **TSTE の catch-all にメソッドの許可が無い**: `app/api/tste/[...path]/route.ts:8-15` はパスだけを見るので、例えば `PUT /api/tste/me/activity` や `POST /api/tste/me/profile` も FastAPI に転送されます。ほかの文脈の catch-all はメソッドとパスの組で判定しています。
2. **TSTE の監査ルートだけ limit を検査しない**: `app/api/tste/audit/route.ts:6-9` は任意の文字列を `encodeURIComponent` して渡します。tci/journal/growth は `auditTarget`（1〜200）を使います。
3. **DFI の監査に専用ルートが無い**: catch-all の `^audit$` で通り、クエリ文字列は無検査でそのまま転送されます（`app/api/dfi/[...path]/route.ts:24`、`:38`）。UI-35 の「limit だけを通す」方針と揃っていません。
4. **（2026-12-28 に解消）書き出しルートは本番の demo でも拒否しなかった**: `tsteHeaders` は `identityHeaders ?? {}` なので、ほかの TSTE ルートが 401 `AUTH_NOT_CONFIGURED` を返す条件でも、ヘッダ無しで FastAPI に転送します（`lib/server/tste-proxy.ts:10-12`、`app/api/tste/datasets/[datasetId]/export/route.ts:29`）。最終判断は API 側ですが、BFF の振る舞いが揃っていません。
5. **ログインの有効化が TSTE と DFI だけを見る**: `loginConfig` は `tste` か `dfi` が oidc のときだけ設定を返します（`lib/server/oidc-login.ts:60-62`）。TCI・Journal・Growth だけを oidc にした環境ではログインボタンが出ず、セッションを作れません。
6. **`dfiHeaders` が使われていない**: `lib/server/dfi-proxy.ts:10-12`。
7. **使われていない BFF ルートと関数**: `/api/me`（`app/api/me/route.ts`）はクライアントから呼ばれません（`fetchMe` は `/api/people/me`）。`fetchLocations`・`/api/locations`、`recordCollaborationOutcome`・`/api/collaboration-outcomes` も画面から呼ばれていません（`/project` は転送のみになった）。
8. **`nc_project_skill_names` を書く場所が無い**: 人物ページは sessionStorage の値で「案件関連スキル」を出しますが（`app/people/[personId]/page.tsx:67-74`）、書く処理がコードにありません。旧「チーム探し」が書いていたと推測されますが不明です。`globals.css` の Project Compatibility（`:3433`）・Team Suggestions（`:3890`）の節も、対応する画面が見当たりません。
9. **同じデータに別の Query キー**: 人物詳細は `["person", id]`（`app/people/[personId]/page.tsx:63`）と `["person-detail", id]`（ドロワー等）。機能フラグも `["features","dfi"]`（レール・作業ハブ）と `["dfi-features"]`（DFI 画面）、`["features","tci"]` と `["tci-features"]`、`["features","journal"]` と `["journal-features"]`、`["features","growth"]` と `["growth-features"]` があり、同じエンドポイントを二重に取りに行き、片方を無効化しても他方は残ります。
10. **画面部品の中に直接の fetch**: `features/collaboration/collaboration-hub.tsx:40-49` が `/api/tste/features` を直接呼びます。ほかはすべて `lib/api` 経由です。また `fetchTsteFeatures` は `v3Scenarios` を読まないため（`lib/api/tste.ts:1001-1012`）、こうなったと読めます。
11. **エラー応答の形が揃っていない**: ほぼすべてが `{"error":{"code":…}}` ですが、`/api/business-networking` だけ `422 {"detail":"skillId is required"}` です（`app/api/business-networking/route.ts:8-13`）。502 も `api-proxy` は `message` と `requestId` 付き、書き出しは `code` だけです。
12. **`proxyNetworkCompassApi` が content-type を常に JSON にする**: 上流がほかの形式を返しても `application/json` に上書きされ、上流のヘッダはすべて捨てられます（`lib/server/api-proxy.ts:27-30`）。今の API が JSON だけなら問題は無いと思われますが、前提がコードに書かれていません。
13. **debug-js の 404 は「未知のパスと同じ」ではない**: コミットの説明では「本番では未知のパスと同じ 404」ですが、実装は JSON 本文 `{"error":{"code":"NOT_FOUND"}}` を返し、Next.js の通常の 404 ページとは違います（`app/api/debug-js/route.ts:5-7`）。また開発用スクリプトは固定のチャンク名 `apps_web_04g3dnb._.js` を読みに行き（`app/api/debug-js/script/route.ts:24`、`:42`）、ビルドが変わると検査 2・3 は意味を失います。この 2 本には `dynamic = "force-dynamic"` もありません。
14. **多言語が一部だけ**: `translations.ts` を使うのは 12 部品だけで、DFI・TCI・TSTE・Journal・Growth・ガバナンス・管理・協働・探索・おすすめ・人物ページは日本語を直書きしています。レール自身にも直書きがあります（`aria-label="メインナビゲーション"`、本人表示の「…のプロフィール」、`features/shared/app-rail.tsx:194`、`:309`）。`<html lang="ja">` も切り替わりません（`app/layout.tsx:28`）。
15. **本人表示に山形アイコンがあるのに開くものが無い**: `features/shared/app-rail.tsx:332-345`。また `aria-label` を role の無い `<div>` に付けています（`:308-310`）。読み上げで名前が伝わるかは支援技術次第です。
16. **ナビの現在表示の端のケース**: Growth が有効で Journal が無効なとき、`/growth/journal` を開くと（画面は「有効になっていません」）`currentItem` は `growthStudio` になり、成長のスタジオが現在として印が付きます（prefix `/growth` の一致）。`/ramp` はナビに項目が無く、どれにも印が付きません。
17. **TSTE はナビ上で常に出る**: TSTE には機能フラグが無く（`/api/tste/features` は付加機能だけ）、「チーム設計」は常にナビにあります（`features/shared/nav-model.ts:113-125`）。意図どおり（UI-32 のコメント）と読めますが、ほかの文脈と扱いが違います。
18. **「AppShell」部品が無く外枠が 36 か所に複製**: 各画面が `<div className="app-shell"><AppRail />…` を自分で書いています。ルートレイアウトに置かない理由はコードからは読み取れません。
19. **色の直書き**: AGENTS.md（apps/web）は「意味のあるトークンを使い、色を散らさない」としていますが、`.app-rail` の背景 `#ffffff`（`app/globals.css:113`）、狭い画面の `.rail-body` 背景 `#ffffff`（`app/shell.css:207`）、帯 `#2b1745`（`app/shell.css:19`）、現在リンク `rgba(109, 95, 208, 0.1)`（`app/globals.css:293`、紫系だがトークン `--accent` 由来ではない）、`<noscript>` の `#dc2626`（`app/layout.tsx:33`）などがあります。
20. **トークン名と値の向き**: 明るい配色の `--accent-bright` は `#7800be` で、`--accent`（`#a100ff`）より暗い色です（`app/globals.css:13-14`）。名前と見た目が逆に読めますが、コントラスト確保のための選択かどうかは不明です。
21. **`removeMySkill` の条件が冗長**: `!res.ok && res.status !== 204`（`lib/api/my-skills.ts:75`）。204 は `ok` なので後半は常に真です。また `toggleMySkillVisibility` と `removeMySkill` は `skillId` を URL に入れる前に符号化していません（`:64`、`:74`）。BFF 側で `encodeURIComponent` するので転送先は安全ですが、`/` を含む id は別の BFF ルートに当たります。
22. **`useStorageItem` は同じタブの変更を拾わない**: 購読するのは `storage` イベントだけです（`lib/browser-storage.ts:7-10`）。`LocaleProvider` は自前の状態で補っていますが、ほかで同じタブ内の書き込みを読む用途があれば反映されません。
23. **`app/api/people/me/route.ts` の先頭に BOM（U+FEFF）がある**: 動作への影響は確認していません。
24. **ガバナンス画面はブラウザから admin を申告する**: `fetchAudit` が `X-<ctx>-Role: admin`、`X-<ctx>-Actor: admin-demo` を付けます（`lib/api/governance.ts:118-122`）。demo モードではブラウザが誰でも管理者を名乗れます（本番では demo が 401 になるので開発時だけの話です）。oidc では actor は捨てられ role だけが渡ります。
25. **監査の件数が画面ごとに違う**: ガバナンスは 50（`lib/api/governance.ts:59`）、DFI 画面は 100（`lib/api/dfi.ts:431`）、TSTE 画面は既定 100（`lib/api/tste.ts:1239`）。
26. **E2E のコメントと中身のずれ**: `tests/e2e/shell-smoke.spec.ts:96` は「Five screens」と書きますが、一覧は 7 画面です。
27. **コアの書き込みは本人を BFF が付けない**: `proxyWrite` は Origin だけを確かめ、本人ヘッダも Cookie も転送しません（`lib/server/api-proxy.ts:49-62`）。コア領域が FastAPI 側で誰の操作として記録されるかは、この章の範囲のコードからは分かりません（開発用ペルソナの環境変数があることだけ見える）。
