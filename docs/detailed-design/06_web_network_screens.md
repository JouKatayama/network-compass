# 06 Web: 人中心のネットワーク画面（詳細設計）

本章は、`apps/web/features/` のうち、人どうしのつながりを扱う画面（ホーム、マイネットワーク、ネットワーク状況、Network Ramp、おすすめ、スカウト、関係を深める、設定・公開範囲、メンバーを探す）を、**コードに書かれているとおりに**記述する。設計の意図ではなく、実装の事実を書く。食い違いは直さず、最後の「コードから読み取れない点・気づいた不整合」に並べる。

- 引用は `apps/web/` からの相対パスで `path:line` と書く（例: `features/network/network-screen.tsx:633`）。
- データ層（`lib/api/*.ts` の中身、BFF の proxy、生成型）は第 05 章が扱う。本章では、どの画面がどの関数・どのエンドポイントを使うかだけを書く。
- 値（件数の上限、時間、大きさ、色）は、コードにある値をそのまま書く。色は CSS 変数（トークン）があればトークン名で、コードに 16 進数で直書きされているものは 16 進数で書く。
- 「不明」「未確認」と書いたものは、コードから読み取れなかったものである。

---

## 0. 共通の前提

### 0.1 画面の外枠

| 項目 | 実装 | 引用 |
|---|---|---|
| 左のナビゲーション | すべての画面が `<div className="app-shell"><AppRail />…` で始まる。`AppRail` の中身（ナビ・ログインボタン・言語切替）は別章 | 例 `features/home/home-screen.tsx:369-370` |
| 合成データの帯 | `app/layout.tsx` が全画面に `SyntheticModeBanner` を出す。画面側は何もしない | `app/layout.tsx:16`, `app/layout.tsx:49` |
| TanStack Query の既定値 | `retry: 1`、`staleTime: 60_000`（60 秒）、`refetchOnWindowFocus: false`、`networkMode: "always"` | `app/providers.tsx:11-20` |
| 言語 | `useLocale()` / `useT()`。保存先は localStorage `nc-locale` | `lib/i18n/locale-context.tsx:23`, `:31` |
| 文言 | 多くは `lib/i18n/translations.ts` の `home` / `workHub` / `ramp` / `scout` / `settings` / `connect` / `peopleSearch` / `health` / `privacy`。マイネットワーク・人物ドロワー・接点記録・おすすめ・メンバーを探すは日本語の直書き（英語なし） | `lib/i18n/translations.ts:79-858` |

### 0.2 401（未ログイン）とエラーの扱い

- BFF（`lib/server/api-proxy.ts`）は上流の HTTP ステータスをそのまま返す（`lib/server/api-proxy.ts:29`）。上流に届かないときは 502（`:40`）。
- クライアントの API 関数は `response.ok` でないと例外を投げるだけで、**401 を他のエラーと区別しない**（例 `lib/api/network.ts:26`, `lib/api/people.ts:23`）。そのため、本章のどの画面にも「ログインしてください」という専用の表示は無く、401 は各画面の汎用エラー表示になる。ログインの導線は `AppRail` のログインボタンだけ（`features/shared/app-rail.tsx:294-304`。ログイン機能が有効で未ログインのときだけ出る）。
- `fetchTciFeatures` / `fetchDfiFeatures` は、失敗（401 を含む）を「機能が無効」として扱う（`lib/api/tci.ts:259-270`, `lib/api/dfi.ts:317-328`）。

### 0.3 本章の画面が使う BFF ルート（名前だけ。中身は第 05 章）

| クライアント関数（`lib/api/…`） | BFF | 上流 API |
|---|---|---|
| `fetchNetworkProjection`（`network.ts:13`） | GET `/api/network` | GET `/api/v1/me/network`（`app/api/network/route.ts:6`） |
| `expandNetworkProjection`（`network.ts:30`） | POST `/api/network/expand` | POST `/api/v1/me/network/expand`（`app/api/network/expand/route.ts:6`） |
| `fetchPersonDetail`（`people.ts:27`） | GET `/api/people/{id}` | GET `/api/v1/people/{id}` |
| `searchPeople`（`people.ts:37`、`limit=8`） / `searchPeopleFiltered`（`people.ts:48`、`limit=30`） | GET `/api/people/search` | GET `/api/v1/people/search`（許可するクエリは `q, limit, cursor, organizationId, communityId, activityId, skillId`。`app/api/people/search/route.ts:5-13`） |
| `captureInteraction`（`interactions.ts:13`） | POST `/api/interactions` | POST `/api/v1/interactions` |
| `fetchRecommendations`（`recommendations.ts:17`） | GET `/api/recommendations[?limit]` | GET `/api/v1/me/recommendations`（limit は 1〜6 の整数だけ渡す。`app/api/recommendations/route.ts:5-9`） |
| `fetchInvestmentRecommendations`（`recommendations.ts:35`） | GET `/api/recommendations/investment[?limit&skill]` | GET `/api/v1/me/recommendations?type=investment`（skill は 1〜100 文字・制御文字なし。`app/api/recommendations/investment/route.ts:5-19`） |
| `postRecommendationFeedback`（`recommendations.ts:61`） | POST `/api/recommendations/feedback` | POST `/api/v1/me/recommendations/feedback` |
| `fetchMe`（`me.ts:14`） | GET `/api/people/me` | GET `/api/v1/people/me` |
| `fetchNetworkGaps`（`me.ts:23`） | GET `/api/network-gaps` | GET `/api/v1/me/network-gaps` |
| `fetchHomeFeed`（`home-feed.ts:36`） | GET `/api/home-feed` | GET `/api/v1/me/home-feed` |
| `fetchInsights`（`insights.ts:9`） | GET `/api/insights` | GET `/api/v1/me/insights` |
| `fetchActionOutcomes`（`action-outcomes.ts:15`） | GET `/api/action-outcomes` | GET `/api/v1/me/action-outcomes` |
| `fetchNetworkRamp`（`network-ramp.ts:33`） | GET `/api/network-ramp` | GET `/api/v1/me/network-ramp` |
| `fetchNetworkHealth`（`network-health.ts:22`） | GET `/api/network-health` | GET `/api/v1/me/network-health` |
| `fetchScoutResults`（`scout.ts:30`） | GET `/api/scout?skillId` | GET `/api/v1/scout/search?skillId` |
| `fetchBusinessNetworkingCandidates`（`business-networking.ts:28`） | GET `/api/business-networking?skillId` | GET `/api/v1/me/business-networking-candidates?skill_id` |
| `fetchSkills`（`project-compatibility.ts:25`） / `fetchAvailableSkills`（`my-skills.ts:39`） | GET `/api/skills`（両方とも同じ URL） | GET `/api/v1/skills` |
| `fetchMySkills` / `addMySkill` / `toggleMySkillVisibility` / `removeMySkill`（`my-skills.ts:28-77`） | GET・POST `/api/me/skills`、PATCH・DELETE `/api/me/skills/{id}` | `/api/v1/me/skills…` |
| `fetchProfileViews` / `setProfileViewSharing`（`profile-views.ts:26-49`） | GET `/api/me/profile-views`、PUT `/api/me/profile-view-sharing` | `/api/v1/me/profile-views`、`/api/v1/me/profile-view-sharing` |
| `fetchTciFeatures` / `fetchTciProjects` / `fetchTciBrief`（`tci.ts`） | `/api/tci/...` | 別章（TCI） |
| `fetchDfiFeatures` / `fetchRequests`（`dfi.ts`） | `/api/dfi/...` | 別章（DFI） |

補足: 上流の GET `/api/v1/people/{id}` は、閲覧者と相手の**双方が**閲覧の相互表示に同意しているときだけ、閲覧を記録する（`services/api/app/api/routes/people.py:150-157`、`services/api/app/infrastructure/persistence/repositories.py:984-989`）。人物ドロワー・人物ページを開くことは、この記録の契機になる（同意が無ければ何も書かれない）。

---

## 1. 画面一覧

v7 の画面 ID は `docs/redesign-v7/02_screen_map.md` から引いた。本章で独自に付けた ID（SC-xx）を併記する。

| 本章 ID | v7 ID | URL | ページファイル | 主コンポーネント | 目的 |
|---|---|---|---|---|---|
| SC-01 | UI-01 NC01 My Work Hub | `/` | `app/page.tsx:3-5` | `HomeScreen`（`features/home/home-screen.tsx:296`） | 仕事の状況（Work Hub）と、自分のつながりのおすすめ・動き・気づき |
| SC-02 | UI-04 NC04 My Network | `/network` | `app/network/page.tsx:3-5` | `NetworkScreen`（`features/network/network-screen.tsx:703`） | 自分中心のグラフ、人物ドロワー、展開、検索、接点の記録 |
| SC-02a | （UI-04 の一部） | `/network` 内 | — | `PersonDetailDrawer`（`features/network/person-detail-drawer.tsx:279`） | 選んだ人との関係の事実・履歴・共通点、展開と接点記録の入口 |
| SC-02b | （UI-04 の一部） | `/network` 内 | — | `AnalogInteractionForm`（`features/network/analog-interaction-form.tsx:74`） | 対面の接点（会話・コーヒー等）の記録 |
| SC-03 | UI-11 NC11（状態は planned。現行は関係の概要だけ） | `/people/[personId]` | `app/people/[personId]/page.tsx:51` | ページ自身 | 人物のフルページ |
| SC-04 | UI-04 の現行対応に `/network/health` と記載 | `/network/health` | `app/network/health/page.tsx:3-5` | `NetworkHealthView`（`features/network-health/network-health-view.tsx:10`） | 自分のネットワークの状況（件数と言葉） |
| SC-05 | なし（UI-12 は TCI の最初の 30 日で、「入社 365 日の Ramp は別」と明記） | `/ramp` | `app/ramp/page.tsx:3-5` | `NetworkRampView`（`features/ramp/network-ramp-view.tsx:22`） | 新入社員向けの「まずつながりたい人」 |
| SC-06 | UI-13 NC13 Recommendation Studio | `/recommendations` | `app/recommendations/page.tsx:5-11` | `RecommendationStudio`（`features/recommendations/recommendation-studio.tsx:349`） | 種類別のおすすめと、外す操作 |
| SC-07 | UI-05 の一部（`/scout`） | `/scout` | `app/scout/page.tsx:5-11` | `ScoutView`（`features/scout/scout-view.tsx:67`） | 公開スキルで人を探す |
| SC-08 | UI-05 の一部（`/connect`） | `/connect` | `app/connect/page.tsx:3-5` | `ConnectView`（`features/connect/connect-view.tsx:130`） | スキル領域で、関係を深めたい人を 3 区分で出す |
| SC-09 | UI-05 NC05 Discovery | `/people` | `app/people/page.tsx:6-19` | `ExploreView`（`features/explore/explore-view.tsx:12`）＋`DiscoveryCategories`（`features/explore/discovery-categories.tsx:57`） | 名前・スキル・本部でメンバーを探す。探せるものの一覧 |
| SC-10 | UI-10 NC10 Privacy & Settings | `/settings` | `app/settings/page.tsx:5-11` | `SettingsView`（`features/settings/settings-view.tsx:48`） | 基本情報、スキル（自己申告）の公開、閲覧の相互表示 |
| SC-11 | UI-30 NC30 Consent Management | `/settings/privacy` | `app/settings/privacy/page.tsx:5-11` | `PrivacyView`（`features/settings/privacy-view.tsx:215`） | 何が誰に・何のために・いつまで見えるか、同意と取り消し |
| SC-12 | UI-06 の旧入口 | `/project` | `app/project/page.tsx:5-7` | なし（`redirect("/tste/scenarios")`） | 旧「チーム探し」（関係の強さで人を採点していた）を TSTE へ置き換え |

ページの `metadata.title` があるのは `/scout`（「スカウト — Network Compass」`app/scout/page.tsx:5-7`）、`/recommendations`（「おすすめ — Network Compass」）、`/settings`（「設定 — Network Compass」）、`/settings/privacy`（「公開範囲と同意 — Network Compass」）だけ。他の画面は `app/layout.tsx` の既定のタイトル。

ナビゲーション（`features/shared/nav-model.ts`）に載るのは `/`、`/network`、`/network/health`、`/people`、`/recommendations`、`/connect`、`/scout`、`/settings`、`/settings/privacy`（`nav-model.ts:56`, `:91-108`, `:185-187`）。`/ramp` はナビに無く、ホームのリンクからだけ行ける。

---

## 2. 画面別の詳細

### 2.1 SC-01 ホーム `/`（UI-01 My Work Hub）

#### 2.1.1 目的

上段に「My Work Hub」（仕事の状況。TCI と DFI の情報を読むだけ）、下段に本人のつながり（Ramp・再接続・新しい出会い・関係を育てる・気づき・ギャップ・最近の動き・行動の記録・おすすめアクション）を出す。

#### 2.1.2 構成部品

```
HomeScreen                          features/home/home-screen.tsx:296
├─ AppRail                          :370
├─ header.home-header               :372-395  （挨拶・「プライベート表示」バッジ）
├─ WorkHub                          :397 → features/home/work-hub.tsx:120
│   ├─ HubCard id=hub-mission       work-hub.tsx:285-337
│   ├─ HubCard id=hub-actions       :339-435
│   ├─ HubCard id=hub-context       :437-471
│   ├─ HubCard id=hub-decision      :473-506
│   └─ HubCard id=hub-network       :508-525
├─ (isLoading) HomeLoading          home-screen.tsx:267-285
├─ (isError)   HomeError            :287-294
└─ (それ以外)
    ├─ div.home-grid-top            :405-689
    │   ├─ section Ramp             :406-469
    │   ├─ section 再接続           :471-500 → ReconnectCard :110-265
    │   ├─ section 新しい出会い     :502-583
    │   ├─ section 関係を育てる     :585-678
    │   └─ p.rec-empty              :680-688
    ├─ InsightsSection              :691 → features/home/insights-section.tsx:20
    ├─ div.home-grid-bottom         :693-885
    │   ├─ section ギャップ         :694-722
    │   ├─ section 最近の動き       :724-791
    │   ├─ div.insight-card         :793-830
    │   ├─ div.value-ledger-card    :832-860
    │   └─ section おすすめアクション :862-884
    └─ Link.home-cta-link → /network :889-891
```

- `HubCard` の props: `id`, `title`, `status: "disabled"|"loading"|"error"|"empty"|"ready"`, `message?`, `onRetry?`, `className?`, `headerExtra?`, `footer?`, `children?`（`work-hub.tsx:46-56`）。`data-status` と `data-testid={id}` を出す（`:63-64`）。
- `ReconnectCard` の props: `rec: RecommendationSchema`, `onSelect(id)`, `projectSkillNames: string[]`（`home-screen.tsx:110-118`）。
- `features/home/recommendation-card.tsx` の `RecommendationCard` は、どこからも import されていない（使われていない部品）。

#### 2.1.3 表示項目

**ヘッダー**

| 項目 | 出所 | 書式・空のとき |
|---|---|---|
| キッカー | `home.kicker`「HOME」 | — |
| 挨拶 | `fetchMe().displayName` の空白区切り先頭語 | 日本語: `おかえりなさい、{先頭語}さん`。名前が無ければ「おかえりなさい」（`home-screen.tsx:345-346`, `:363-366`）。英語は全名 |
| 副題 | `home.subtitle`「今週、つながりを育てておきたい人がいます。」 | — |
| バッジ | `home.privateLabel`「プライベート表示」＋鍵アイコン | — |

**Work Hub**（`work-hub.tsx`）

| カード | 表示 | 出所 | 空・不明 |
|---|---|---|---|
| 今日のミッション（hub-mission） | 案件名、目的と文脈（先頭 2 行）、あなたの役割（先頭 3 行）、各行に「出典: {title}・版 {version}」 | `fetchTciBrief` の `blocks`（`goal_and_context`, `my_assignments`）。`blockLines`（`work-hub-model.ts:136-146`） | ブロックが `unknown` なら、ブロックの `note`、無ければ「情報未確認」（`work-hub.tsx:313-316`, `:330-333`） |
| 次の行動（hub-actions） | 種類ピル（判断/必読）、「期限超過」ピル、ラベル（リンク）、理由・期限（M/D、Asia/Tokyo）・出典、見送るボタン | `decisionActions` + `readingActions` を `orderActions` で並べる（`work-hub.tsx:205-208`） | 0 件で「いま、あなたの対応を待っている項目はありません。」。6 件目以降は「ほかにも、各画面に待っている項目があります ({n})」（`:407-411`） |
| チーム・案件（hub-context） | 必読資料の件数、情報未確認の項目の件数 | `must_read` ブロックの `items.length`、`unknownFields.length` | `must_read` が unknown なら「情報未確認」（`:461-463`） |
| 判断・業務継続（hub-decision） | あなたのレビュー待ち、あなたの依頼（進行中）、期限超過の件数と、「期限を過ぎても、承認になるわけではありません。」 | `decisionCounts`（`work-hub-model.ts:116-133`） | — |
| つながり（hub-network） | 説明文と 3 つのリンク（`/network`、`/people`、`/connect`） | 固定 | 常に `ready` |

- 期限の書式: `Intl.DateTimeFormat(ja-JP|en-US, {month:"numeric", day:"numeric", timeZone:"Asia/Tokyo"})`。読めない日付は「—」（`work-hub.tsx:102-113`）。
- 並び: 期限ありを先（早い順）、同じ期限は id 順、期限なし・読めない日付は元の順（`work-hub-model.ts:88-105`）。人は並べない。

**つながりの部分**

| 区画 | 表示条件 | 件数 | 表示項目（出所） | 書式・空 |
|---|---|---|---|---|
| まずつながりたい人（Ramp） | `rampData.eligible && recommendations.length > 0`（`:406`） | 先頭 3 件（`:424`） | 写真またはイニシャル、氏名、役割、理由コードのチップ（`reasonCodes`） | 理由コードは `ORG_PROXIMITY`→同じ組織、`COMMON_COMMUNITY`→共通コミュニティ、`COMMON_SKILL`→共通スキル、それ以外はコードのまま（`:24-34`, `:456-459`）。`score` は表示しない |
| 再びつながりたい人 | `category === "RECONNECT"` が 1 件以上 | 先頭 3 件（`:489`） | 写真/イニシャル、氏名、「役割 · 組織名」、「根拠：」＋`reasonText`、`historicalDepth >= 0.7` なら「以前、深い関係でした」、接触からの間隔バッジ、案件関連スキル（一致したもの）または申告スキル先頭 3 件、右端に最終接触 | 間隔バッジ（`timingBadge` `:91-108`）: 最終接触なし→「接点の記録なし」、30 日未満→出さない、365 日未満→「約{n}ヶ月ぶり」、以上→「約{n}年ぶり」。右端（`formatLastContact` `:69-89`）: 7 日未満「{n}日前」、30 日未満「{n}週間前」、365 日未満「{n}ヶ月前」、以上「{n}年以上前」、無ければ出さない |
| 新しくつながれそうな人 | `category === "DISCOVER"` が 1 件以上 | 先頭 3 件（`:520`） | 写真/イニシャル、氏名、「役割 · 組織名」（役割があるときだけ）、「共通点：」＋`reasonText`、「まだ接点はありません。気軽に見てみましょう。」、「グラフで確認 →」 | — |
| 関係を育てておくと良さそうな人 | 投資推薦（`fetchInvestmentRecommendations`）が 1 件以上 | 先頭 3 件（`:603`） | 写真/イニシャル、氏名、役割、スキルチップ先頭 3 件（aria-label「共通スキル（根拠）」）、「関係はまだ浅い段階です。」、`reasonText`、「グラフで確認 →」 | — |
| 空のとき | `!rampEligible && reconnect 0 件 && discover 0 件`（`:680-682`） | — | 「現時点では特にご提案できる相手がいません。」＋「接点を記録することで、より良いご提案ができるようになります。」 | 投資推薦の有無は条件に入っていない |
| 気づき | `InsightsSection`（2.1.4） | 全件 | — | — |
| ネットワークのギャップ | `gaps.length > 0` | 全件 | `gap.label`、`severity === "HIGH"` なら「⚠」（aria-hidden）とクラス `network-gap-severity-high` | — |
| 最近の動き | `networkUpdates.length > 0` | 先頭 5 件（`:740`） | 写真/イニシャル、「{氏名}さんと 」＋種類バッジ（`INTERACTION_RECORDED`→話しました、`RELATIONSHIP_RECONNECTED`→再接続、`RELATIONSHIP_DORMANT`→久しぶり）、`label`、経過時間 | 経過時間（`formatTimeAgo` `:57-67`）: 1 時間未満「今」、24 時間未満「{n}時間前」、30 日未満「{n}日前」、以上「{n}ヶ月前」。下に「すべての動きを見る →」（`/network`） |
| ネットワークインサイト | `feedData.insight` があるとき | — | 「アクティブなつながりは{activeCount}人です。」、アクティブ {activeCount}人、休眠中 {dormantCount}人、「ランプを確認する →」（`/ramp`） | `insight.text` は使わない |
| 行動の記録（Value Ledger） | `actionOutcomes.contactedCount > 0`（`:832`） | — | 「過去{windowDays}日間に連絡した{contactedCount}人のうち、{deepenedCount}人との関係が深まりました。」と注記 | `deepenedRatio` は表示しない |
| おすすめアクション | 常に | 3 件固定 | 絵文字・題・説明（`recommendedActions`、`lib/i18n/translations.ts:222-252`） | リンクでもボタンでもない（`li` に `›` が付くだけ） |

`useProjectSkillNames()`（sessionStorage `nc_project_skill_names`、`lib/browser-storage.ts:30-43`）を読んで、案件関連スキルを強調する。このキーに書き込むコードはリポジトリ内に無い（不整合 §8 参照）。

#### 2.1.4 InsightsSection（気づき）

- `fetchInsights` の `items` を、このブラウザで「今は表示しない」にした id を除いて出す（`insights-section.tsx:30-33`）。0 件・データ無し・エラーのときは**何も出さない**（`:29`, `:34`）。
- 各カード: 見出し `headline`、「なぜ表示されているか: 」＋`basis`、行き先リンク（`insightHref`。`PEOPLE_SEARCH` かつ `organizationId` あり → `/people?organizationId=…`、`SETTINGS_SKILLS` → `/settings#skills-heading`、それ以外はリンクなし。`lib/api/insights.ts:21-27`）、「今は表示しない」ボタン。
- 上部の注記: `data.notice`（サーバの文）と、「「今は表示しない」を選ぶと、このブラウザにだけ印が残ります。30日たつと消え、まだ当てはまるときは、また表示されます。」（`:46-50`。30 は `DISMISS_DAYS`）。

#### 2.1.5 操作

| 操作 | ハンドラ | API | キャッシュ | 結果の UI |
|---|---|---|---|---|
| 再接続カード本体／「グラフで確認」を押す | `onSelect` → `handleSelectPerson`（`home-screen.tsx:348-350`） | なし | なし | `router.push("/network?focus={personId}")`。ただし `/network` は `focus` を読まない（§8） |
| 「連絡済み」「後で」「×」 | `handleFeedback("CONTACTED"|"SNOOZED"|"DISMISSED")`（`:140-150`） | POST `/api/recommendations/feedback`（`subjectPersonId`, `category`, `reasonCode`, `feedbackType`, `clientRequestId=crypto.randomUUID()`） | 成功時 `["recommendations"]` を invalidate（`:133-138`）。楽観的更新なし | 再取得で、外した人が消える。成功・失敗の文言は出さない。送信中は 3 ボタンとも `disabled` |
| 新しい出会い／関係を育てるの「グラフで確認 →」 | `handleSelectPerson` | なし | なし | `/network?focus=…` へ |
| Ramp の「詳細を見る →」 | `Link` | — | — | `/ramp` |
| 気づきのリンク | `Link` | — | — | `/people?organizationId=…` または `/settings#skills-heading` |
| 「今は表示しない」 | `dismissInsight(id)` ＋ローカル state に追加（`insights-section.tsx:72-75`） | なし（サーバに送らない） | なし | そのカードがすぐ消える。localStorage `nc_insight_dismissals` に `{id: 時刻}`。30 日で失効、最大 50 件、id は 100 文字まで（`lib/insight-dismissals.ts:7-11`, `:70-88`） |
| Work Hub の案件切替（案件が 2 件以上のときだけ出る `select`） | `setChosen`（`work-hub.tsx:267-281`） | 新しい `projectId` で brief を取得 | キーが変わる | ミッション・必読・判断の件数が、選んだ案件に絞られる |
| 次の行動のラベル | `Link href={a.href}` | — | — | 判断 → `/dfi`、必読 → `/tci`（`work-hub-model.ts:55`, `:74`） |
| 「見送る」 | `set(id)` → `dismissAction` ＋ state（`work-hub.tsx:250-253`） | なし | なし | 一覧から外れ、`<details>`「見送った項目（n）」に移る。localStorage `nc_next_action_dismissals`、30 日（`lib/next-action-dismissals.ts:11`） |
| 「戻す」 | `restore(id)` → `restoreAction` ＋ `refresh()`（`:254-258`） | なし | なし | 一覧に戻る |
| 「もう一度読み込む」 | `retryContext`（projects が失敗なら projects、そうでなければ brief を refetch。`:197-200`）、判断カードは `requests.refetch()` | 該当 GET | refetch | — |

#### 2.1.6 状態管理

| 種類 | キー・名前 | staleTime | 引用 |
|---|---|---|---|
| Query | `["me"]` | 5 分 | `home-screen.tsx:307-311` |
| Query | `["recommendations"]` | 既定 60 秒 | `:313-316` |
| Query | `["home-feed"]` | 既定 | `:318-321` |
| Query | `["network-ramp"]` | 既定 | `:323-326` |
| Query | `["network-gaps"]` | 既定 | `:328-331` |
| Query | `["recommendations-investment"]` | 5 分 | `:333-337` |
| Query | `["action-outcomes"]` | 10 分 | `:339-343` |
| Query | `["insights"]` | 5 分 | `insights-section.tsx:24-28` |
| Query | `["features","tci"]` / `["features","dfi"]`（ナビと共有） | 5 分 | `work-hub.tsx:139-148` |
| Query | `["work-hub","tci-projects",tciActor]`（`enabled: tciOn && tciActor !== ""`） | 既定 | `:152-156` |
| Query | `["work-hub","tci-brief",tciActor,projectId]`（`projectId !== null` も条件） | 既定 | `:163-167` |
| Query | `["work-hub","dfi-requests",dfiWho]`（`dfiWho = "{role}|{actor}"`） | 既定 | `:169-173` |
| 外部ストア | `subscribeTciIdentity`/`getTciActor`（sessionStorage `tci-actor`、既定 `member-demo-01`）、`subscribeDfiIdentity`/`getDfiRole`・`getDfiActor`（sessionStorage `dfi-role`・`dfi-actor`） | — | `work-hub.tsx:127-136`, `lib/api/tci.ts:150-162`, `lib/api/dfi.ts:181-208` |
| ローカル state | `chosen`（案件）、`setAside`（見送った id）、`refresh`（再描画用 reducer） | — | `work-hub.tsx:123-125` |
| ローカル state | `setAside`（気づき） | — | `insights-section.tsx:23` |
| localStorage | `nc_insight_dismissals`、`nc_next_action_dismissals` | 30 日 | 上記 |
| sessionStorage | `nc_project_skill_names`（読むだけ） | — | `lib/browser-storage.ts:30` |

#### 2.1.7 状態ごとの表示

| 状態 | 表示 |
|---|---|
| 推薦の読込中（`["recommendations"]` の `isLoading`） | `HomeLoading`: `aria-busy="true"`、`aria-label="ホームを読み込み中"`、回転する 4 つの点、「つながりを整理しています」（`home-screen.tsx:267-285`）。Work Hub は独立して出る |
| 推薦のエラー | `HomeError`: `role="alert"`「読み込みに失敗しました。ページを更新してください。」（`:287-294`）。下段は全部出ない（気づき・ギャップ・動きも出ない） |
| 推薦以外の取得失敗 | その区画を出さないだけ（エラー表示なし） |
| Work Hub: 機能が無効 | ミッション・チーム「この環境では、チーム・案件の機能は有効になっていません。」、判断「この環境では、判断フローは有効になっていません。」、次の行動（両方無効）「チーム・案件と判断フローが、どちらも有効ではないため、ここに出す項目がありません。」 |
| Work Hub: 案件なし | 「参画中の案件が、まだありません。案件の情報が登録されると、ここに目的と役割が出ます。」 |
| Work Hub: 一部失敗 | 次の行動に `role="alert"`「一部の情報を読み込めませんでした。表示している項目だけが、すべてではありません。」。全部失敗で項目 0 なら `status="error"`（`work-hub.tsx:215-230`） |
| Work Hub: 一部読込中 | `role="status"`「ほかの情報を読み込み中です。項目が増えることがあります。」 |
| 401 | 推薦が 401 なら `HomeError`。TCI/DFI の機能確認は 401 を「無効」として扱う |

#### 2.1.8 検証とガード

- フィードバックボタンは送信中 `disabled`（`home-screen.tsx:237`, `:246`, `:255`）。二重送信は `clientRequestId` で上流が冪等にする（上流の扱いは第 05 章）。
- 気づきの「今は表示しない」は、保存に失敗してもローカル state でカードを消す（`insights-section.tsx:22-23`）。
- 次の行動は最大 5 件（`SHOWN_ACTIONS = 5`、`work-hub.tsx:42`）。

#### 2.1.9 アクセシビリティ

- 各 section に `aria-labelledby`（見出し id: `ramp-heading`, `reconnect-heading`, `discover-heading`, `investment-heading`, `gaps-heading`, `updates-heading`, `action-heading`, `insights-heading`, `work-hub-heading`, `{id}-heading`）。
- リストに `aria-label`（「RAMPレコメンデーション」「再接続のおすすめ」「新しいつながりのおすすめ」「育てるべき関係のおすすめ」「ネットワーク更新」）。
- アバターは `aria-hidden="true"`。インサイトカード・Value Ledger は `role="note"` と `aria-label`。
- 見送る／戻すボタンの `aria-label` は「見送る: {label}」「戻す: {label}」（`work-hub.tsx:396`, `:423`）。気づきの「今は表示しない」は「{headline}を今は表示しない」。
- フィードバックの「×」ボタンは `aria-label` が無く、`title`「今はいい（28日間非表示）」だけ（`home-screen.tsx:253-261`）。

#### 2.1.10 禁止事項の実装

- Ramp の `score`（`lib/api/network-ramp.ts:15`）は型にあるが表示しない。
- Work Hub の並びは期限と元の順だけで、人を並べない（`work-hub-model.ts:84-88` のコメント、画面の注記 `workHub.actionsHint`）。期限超過は元データの `overdue` をそのまま使い、自分では計算しない（`work-hub-model.ts:21`, `:59`）。
- 不明な案件情報は「情報未確認」と書き、埋めない。
- 気づきは送信・記録しない（`insights-section.tsx:16-19` のコメント、試験 `home-insights.test.tsx:131`）。
- 「人数」（アクティブ・休眠・連絡した・深まった）は本人にだけ出す件数で、割合・バーは出さない（`deepenedRatio` は未使用）。

---

### 2.2 SC-02 マイネットワーク `/network`（UI-04 My Network）

グラフの描画規則は §3 にまとめる。ここでは画面としての構成と操作を書く。

#### 2.2.1 目的

本人（focal）を中心に、直接のつながり（1-hop）と潜在的なつながり（2-hop）をグラフで出す。人を選ぶとドロワーで関係の事実を出し、そこから展開と接点記録ができる。

#### 2.2.2 構成部品

```
NetworkScreen                         features/network/network-screen.tsx:703
├─ AppRail                            :711
├─ header.network-header              :713-723 （PERSONAL NETWORK / My Network / プライベート表示）
├─ (isPending) NetworkLoading          :47-77
├─ (isError)   NetworkError           :79-90
├─ (focal 以外のノード 0) NetworkEmpty :92-103
└─ NetworkReady(projection)           :392-701
    ├─ div.network-toolbar            :574-610
    │   ├─ PeopleSearch(onSelect)     :575 → features/network/people-search.tsx:15
    │   ├─ div.hop-switch（1-hop / 2-hopまで） :576-595
    │   └─ div.network-count          :596-609
    ├─ div.network-workspace          :611-689
    │   ├─ section.graph-panel        :612-650
    │   │   ├─ NetworkGraphCanvas     :617-626 → graph/network-graph-canvas.tsx:48
    │   │   ├─ div.network-notices    :627-639
    │   │   ├─ HoverSummary           :640-644 （:376-390）
    │   │   ├─ CameraControls         :645 （:231-276）
    │   │   └─ div.canvas-hint        :646-649
    │   └─ selectedPersonId ? PersonDetailDrawer :651-669
    │                       : aside.network-context :671-687
    │                           ├─ RelationshipLegend :127-198
    │                           ├─ ClusterContext     :200-229
    │                           └─ div.privacy-note   :677-686
    ├─ NetworkStats                   :690 （:287-374）
    └─ p.sr-only ×2（読み上げ）        :691-698
```

主な props:

- `NetworkGraphCanvas`: `emphasizedPathPersonIds`, `hiddenEdgeCategories`, `hoveredPersonId`, `model`, `onHoverPerson`, `onSelectPerson`, `selectedPersonId`, `ref: NetworkGraphController`（`graph/network-graph-canvas.tsx:36-44`）。
- `PersonDetailDrawer`: `expanded`, `expansionError`, `expanding`, `onClose`, `onDetail`, `onExpand`, `onInteractionCaptured`, `personId`, `personNameById`（`person-detail-drawer.tsx:15-25`）。`key={selectedPersonId}` で人が変わるたびに作り直す（`network-screen.tsx:662`）。
- `RelationshipLegend`: `hiddenEdgeCategories`, `onToggleEdgeCategory`。
- `PeopleSearch`: `onSelect(result: PersonSearchResultSchema)`。

#### 2.2.3 表示項目

| 区画 | 項目 | 出所 | 書式・空 |
|---|---|---|---|
| ツールバー | 表示人数「{n}人を表示 / 全体{m}人」 | `n = model.graph.order`（見えているノード数。本人を含む）、`m = projection.meta.totalNetworkSize` | `aria-label="{n}人を表示。全体{m}人"`、`aria-live="polite"`（`:596-609`） |
| 通知 | 「一部のプロフィール情報は限定的です。分かっている事実だけを表示しています。」 | 本人以外で `shortRole === null` のノードが 1 件以上（`:526-529`, `:628-632`） | `role="status"` |
| 通知 | 「{n}人を表示しています。必要に応じて1-hop表示で見通しを整えられます。」 | `visibleCount >= 60`（`:633-638`） | `role="status"`、クラス `large-network-notice` |
| ホバー要約 | 「2-hop先の人」/「あなたのつながり」、氏名、`shortRole`（無ければ「役割情報は限定的です」）、状態の言葉＋「・クリックで詳細」 | ホバー中のノード | 状態の言葉（`:278-285`）: ACTIVE 今もつながっている、CLOSE 近いつながり、DORMANT 久しぶりのつながり、NEW 新しいつながり、RECONNECTED 再びつながった、WEAK ときどき思い出すつながり。状態なしは「つながり方を確認できます」 |
| 凡例 | エッジの 7 区分（色つきボタン）とノードの 4 種類（あなた・1-hop・2-hop・部署/組織） | 固定（`:105-125`, `:168-195`） | 「クリックでエッジを表示/非表示」 |
| 所属のまとまり | クラスタ名と人数、色見本 `cluster-swatch-{(index%6)+1}` | `projection.clusters` | 「色のにじみは所属を示します。境界ではありません。」 |
| プライバシー注記 | 「あなただけのネットワーク」「関係性の表示は他の人には見えません」 | 固定 | — |
| ネットワークの概要 | 総ネットワーク／直接のつながり(1-hop)／潜在的なつながり(2-hop) の人数 | `meta.totalNetworkSize` / `oneHopCount` / `twoHopCount` | — |
| 部門別の分布(1-hop) | クラスタ上位 5 件、横棒（最大のクラスタを 100% とした幅）、人数 | `projection.clusters` を `memberCount` 降順（`:301-304`, `:338-345`） | 幅は `Math.round(memberCount / max * 100)%` |
| ステータス別(1-hop) | 「つながりたい人」= ACTIVE/CLOSE/NEW、「再びつながりたい人」= RECONNECTED、「久しぶりのつながり」= DORMANT/WEAK の人数 | 本人以外かつ `!isPotential` のノードの `relationshipState`（`:288-299`） | — |
| 読み上げ | 「あなたを含む{n}人を表示しています。1-hopは{x}人、2-hopは{y}人です。」 | `meta` | `p.sr-only`（`:694-698`） |

#### 2.2.4 操作

| 操作 | ハンドラ | API | キャッシュ・状態 | 結果の UI |
|---|---|---|---|---|
| ノードをクリック | `attachGraphInteractionEvents` の `clickNode` → `selectPerson`（`network-screen.tsx:435-454`） | なし（ドロワーが詳細を取得） | `selectedPersonId` を設定、ホバーと経路強調を解除。ドロワーを開く前にフォーカスしていた要素を `focusBeforeDrawer` に保存（最初の選択のときだけ） | ドロワーが開き、読み上げ「{氏名}の詳細を開きました」。本人（focal）のクリックは無視（`:437`） |
| ノードにホバー／外す | `enterNode` / `leaveNode` → `setHoveredPersonId` | なし | `hoveredPersonId` | ホバー要約、ノードの色と大きさの強調（§3.4） |
| 1-hop / 2-hopまで | `setHopMode("ONE_HOP"|"TWO_HOP")`（`:581-594`） | なし | `hopMode`。`model` を作り直す（座標は保持） | 2-hop ノードとそれに付くエッジが消える／戻る。初期値は `TWO_HOP`（`:398`） |
| 凡例のエッジ区分ボタン | `toggleEdgeCategory`（`:531-541`） | なし | `hiddenEdgeCategories`（Set）。キャンバスでは `filteredOut` 属性を更新して `refresh()`（`graph/network-graph-canvas.tsx:89-105`） | その区分のエッジが描かれなくなる。ノードは残る。`aria-pressed` が切り替わる |
| 拡大／縮小／全体を表示／自分を中心に | `controller.current.zoomIn/zoomOut/fit/centerOnFocal`（`:231-276`） | なし | カメラ | §3.6 のアニメーション |
| 人を検索して選ぶ | `selectSearchResult`（`:492-514`） | `searchPeople`（PeopleSearch 内） | 見えていない人なら `addSearchResultToProjection` で投影に足し、座標を `calculateExpandedLayout` で追加、`hopMode` を `TWO_HOP` に | その人を選び、60ms 後に `focusPerson`（カメラがその人へ） |
| ドロワーの「この人からつながりを広げる」 | `expansionMutation.mutate(selectedPersonId)`（`:460-490`, `:665`） | POST `/api/network/expand`（`{ expandedFromPersonIds: meta.expandedFromPersonIds ?? [], selectedPersonId }`） | 成功: 座標を `calculateExpandedLayout` で追加、`projection` を置き換え、`hopMode` を `TWO_HOP`。Query キャッシュは更新しない | 読み上げ「{n}人のつながりを追加しました。既存の位置は維持されています。」、0 人なら「この人から追加できる新しいつながりはありませんでした。」。失敗: 「つながりを広げられませんでした。もう一度お試しください。」（読み上げ＋ドロワー内の `role="alert"`） |
| ドロワーを閉じる（×、Escape） | `closeDetail`（`:543-553`） | なし | 選択と経路強調を解除 | 読み上げ「詳細を閉じました。グラフの位置は変わっていません。」。保存しておいた要素へフォーカスを戻す（無ければキャンバス） |
| 接点の保存後 | `refreshAfterInteractionCapture`（`:555-570`） | GET `/api/network`（`fetchNetworkProjection()` を直接呼ぶ） | 座標を `calculateExpandedLayout` で足し、`projection` を置き換え、`queryClient.setQueryData(["current-network"], …)` | 読み上げ「接点を保存し、選択中の人物とネットワークを更新しました。既存の位置は維持されています。」 |
| 再読み込み／更新する | `networkQuery.refetch()` | GET `/api/network` | — | — |

`/network?focus={personId}`（ホーム・関係を深めるから来る）は、この画面では読まない。`useSearchParams` などの参照が `network-screen.tsx` に無い。

#### 2.2.5 状態管理

| 種類 | 名前 | 引用 |
|---|---|---|
| Query | `["current-network"]`（既定 staleTime 60 秒） | `network-screen.tsx:704-707` |
| ローカル state | `hopMode`（初期 `TWO_HOP`）、`hiddenEdgeCategories`、`projection`（初期は Query のデータ）、`positions`（初期は `calculateDeterministicLayout`）、`hoveredPersonId`、`selectedPersonId`、`emphasizedPathPersonIds`、`announcement` | `:398-415` |
| ref | `graphController`（`NetworkGraphController`）、`focusBeforeDrawer` | `:416-417` |
| Mutation | `expansionMutation`（`variables` で、どの人の展開が進行中・失敗かを判定） | `:460-490`, `:654-661` |
| 派生 | `model = buildNetworkGraph(projection, hopMode, positions)`（`useMemo`） | `:418-421` |

`NetworkReady` は `projection` を自分の state として持つので、`["current-network"]` が後で再取得されても、画面は最初に受け取った投影（とその後の展開・検索・接点保存の結果）を使い続ける。

#### 2.2.6 状態ごとの表示

| 状態 | 表示 |
|---|---|
| 読込中 | `aria-busy="true"`、`aria-label="ネットワークを読み込み中"`、「つながりを整理しています」「あなたのネットワークを安全に読み込んでいます」。10 秒（`10_000`）たつと、「読み込みが長時間かかっています。バックエンド(port 8000)が起動しているか確認してください。 ブラウザのF12→Networkタブで /api/network のリクエスト状態を確認できます。」を色 `#f87171`（直書き）で出す（`:47-77`） |
| エラー | `role="alert"`、「!」、「ネットワークを表示できませんでした」「接続を確認して、もう一度お試しください。」、ボタン「再読み込み」。応答の中身は出さない（`:79-90`） |
| 空（本人以外のノードが 0） | 「◌」、「あなたのNetworkはここから始まります」「表示できるつながりが増えると、ここに人との関係が広がります。」、ボタン「更新する」（`:92-103`）。「弱い」「少ない」とは書かない |
| 401 | エラー表示と同じ |
| 60 人以上 | 大きなネットワークの通知（上表） |

#### 2.2.7 検証とガード

- focal のクリックは選択しない（`:437`）。
- 展開ボタンは、その人から展開済み（`meta.expandedFromPersonIds` に含まれる）または展開中なら `disabled`（`person-detail-drawer.tsx:794`, `:845`）。
- 展開の件数（≤8）と表示の上限（hard 80）は**クライアントでは数えない**。上流の `NetworkProjectionConfig`（`expansion_limit = 8`、`soft_visible_limit = 60`、`hard_visible_limit = 80`、`default_one_hop_limit = 24`、`default_teaser_limit = 12`。`services/api/app/domain/network_projection.py:35-39`）に任せている。60 人の通知だけ、クライアントが `visibleCount >= 60` で出す（`meta.softLimitExceeded` は使わない）。
- 検索から足す人は、上流の検索結果で `connectionType` が `DIRECT` か `TWO_HOP` の人だけ。`NONE` は投影に足さず、選択だけする（`graph/search-projection.ts:26-28`）。

#### 2.2.8 アクセシビリティ

- キャンバス: `role="img"`、`tabIndex={0}`、`aria-label="あなたを中心とした人のつながりのグラフ。ドラッグで移動、ホイールで拡大縮小できます。"`（`graph/network-graph-canvas.tsx:376-384`）。キャンバス上のノードはキーボードで選べない。キーボードでの代替路は `PeopleSearch`（combobox）。
- hop 切替・カメラ操作は `role="group"` と `aria-label`（「表示するつながりの範囲」「グラフ表示操作」）。ボタンは `aria-pressed` または `aria-label`（拡大・縮小・全体を表示）。「自分を中心に」は文言がラベル。
- 状態の変化は `p.sr-only aria-live="polite"` の `announcement` で読み上げる（`:691-693`）。
- 凡例・所属の見出しは `h2.sr-only`（「関係性の凡例」「所属のまとまり」）。グラフ領域にも `h2.sr-only`「つながりのグラフ」。
- ドロワーを閉じると、開く前の要素へフォーカスを戻す（`:547-552`）。

#### 2.2.9 禁止事項の実装

- ノードの大きさは `relevance`（今の関連）で、役職・経歴では決めない（§3.2）。
- 関係の強さを数値・段階で人に付けない。ホバー要約・ドロワーは状態の言葉と事実（最終接触・履歴）だけ。
- プロフィールが限られることを「弱い」とせず、「分かっている事実だけを表示しています」と書く（試験 `network-screen.test.tsx:124`）。
- 空の状態で、つながりが少ないことを評価しない。
- 「あなただけのネットワーク」「関係性の表示は他の人には見えません」を常時表示。

---

### 2.3 SC-02a 人物ドロワー（`/network` 内）

#### 2.3.1 構成部品

```
PersonDetailDrawer                       features/network/person-detail-drawer.tsx:279
└─ aside.person-drawer role=dialog tabIndex=-1   :363-370
    ├─ button.drawer-close「×」          :371-378
    ├─ (isPending) div.detail-loading    :380-385
    ├─ (isError)   div.detail-error      :387-395
    ├─ (capturing) AnalogInteractionForm :397-403
    └─ (!capturing) div.detail-content   :405-883
        ├─ header.drawer-header          :408-439
        │   ├─ IdentityAvatar            :59-77
        │   └─ 氏名・役割・組織・バッジ・「フルページで見る →」
        ├─ ConnectionContextStrip        :230-277, :442-447
        ├─ div.drawer-actions（メッセージ / コーヒーに誘う / 紹介を依頼） :450-514
        ├─ nav.drawer-tabs（概要 / つながりの履歴 / 共通点 / つながりを広げる） :517-537
        ├─ タブ本文                      :540-806
        └─ div.drawer-bottom-actions（接点を記録 / この人からつながりを広げる） :809-882
    └─ p.sr-only role=status（captureStatus） :886-888
```

#### 2.3.2 表示項目（`PersonDetailSchema`）

| 区画 | 項目 | 出所 | 書式・空 |
|---|---|---|---|
| 写真 | 写真またはイニシャル（末尾 2 語の頭文字） | `person.avatarUrl`, `person.displayName` | `aria-label`「{氏名}のプロフィール画像」/「プロフィール画像なし」 |
| 見出し | 氏名（`h2#person-detail-title`）、役割、組織名 | `person.*` | 無い項目は出さない |
| バッジ | 関係のラベル、関係の状態（英字のまま。例 `DORMANT`） | `relationship.label`, `relationship.state` | クラス `relationship-{state 小文字}`（状態なしは `relationship-potential`） |
| 文脈の帯 | メンタリング（`isMentoring`）、プロジェクト・コミュニティ・活動（1 件ならその名前、2 件以上なら「プロジェクト {n}件」等） | `relationship.isMentoring`, `commonContext.projects/communities/activities` | どれも無ければ帯ごと出さない |
| 概要: 最終コンタクト | 日付（`ja-JP`、年・月(short)・日）と「（約{n}ヶ月前）」等 | `relationship.lastContactAt` | 無ければ「記録なし」。相対表記（`:38-48`）: 1 か月未満「最近」、12 か月未満「約{n}ヶ月前」、以上「約{y}年{m}ヶ月前」/「約{y}年前」（1 か月 = 30 日） |
| 概要: つながりの経路 | 経路の名前を「→」で並べる | `connectionPaths[0]`。名前は `personNameById`、本人なら氏名、それ以外「つながりのある人」 | 経路が 2 人以上のときだけ |
| 概要: 紹介パス | 「{仲介者}さんを通じてつながれます」と、`disabled` の「{仲介者}さんに紹介を依頼する」（`title="近日対応予定"`） | `connectionType === "TWO_HOP"` かつ経路が 3 人以上。仲介者は `path[1]` の名前（無ければ「共通のつながり」） | — |
| 概要: 関係性ステータス | 「{state} / {label}」 | `relationship.state`, `label` | 状態なしは「—」 |
| 概要: 関係性のメモ | `historyNote` | — | 無ければ出さない |
| 概要: つながりのタイムライン | 日付・題・文脈名 | `timeline[]` | 0 件: TWO_HOP なら「まだ直接話した記録はありません。」、それ以外「確認できる履歴はまだ多くありません。」。下に「すべての履歴を見る」ボタン（ハンドラなし） |
| 概要: 共通のつながり | 「共通のつながり（{n}人）」と、先頭 3 人のアバター。4 人以上なら「すべてを見る（{n}人）」ボタン（ハンドラなし） | `commonContext.mutualConnections` | 0 人なら出さない |
| 概要: 共通の… | プロジェクト・コミュニティ・アクティビティ・スキルのチップ | `commonContext.*` | 空なら出さない（`ContextChips` `:79-97`） |
| つながりの履歴タブ | 「関係の記憶」とタイムライン全件 | `timeline[]` | 「記録された履歴はありません。」 |
| 共通点タブ | 共通のつながり（氏名と役割の全件）と、各チップ | `commonContext.*` | — |
| つながりを広げるタブ | 説明、失敗時 `role="alert"`、展開ボタン（「つながりを広げています…」/「この人から展開済み」/「この人からつながりを広げる」＋「＋」） | props `expanding`, `expanded`, `expansionError` | — |
| 下部 | 「接点を記録」、展開ボタン（「広げています…」/「展開済み」/「この人からつながりを広げる」） | — | — |

#### 2.3.3 操作

| 操作 | ハンドラ | API・キャッシュ | 結果 |
|---|---|---|---|
| 開く | `useQuery(["person-detail", personId])` | GET `/api/people/{id}`（上流は閲覧を記録しうる。§0.3） | 読込中→本文 |
| 詳細の取得後 | `onDetail(detail)` → `handleDetail`（`network-screen.tsx:456-458`） | — | `connectionPaths[0]` の人を、グラフで経路として強調 |
| タブを押す | `setActiveTab`（`:526-535`） | — | 本文が切り替わる。初期は `overview` |
| 下部の展開ボタン | `expandFromActionBar`（タブを `expand` にしてから `onExpand()`。`:297-300`） | §2.2.4 | 進行中・失敗の表示は「つながりを広げる」タブに出る |
| 「接点を記録」 | `setCaptureStatus("")`, `setCapturing(true)`（`:812-815`） | — | 本文の代わりに `AnalogInteractionForm` |
| 接点の記録をやめる（「詳細へ戻る」、Escape） | `cancelCapture`（`:315-319`） | 書き込みなし | 本文に戻り、「接点を記録」ボタンへフォーカス |
| 接点を保存し終えた | `finishCapture`（`:331-338`）→ `onInteractionCaptured()`（= `refreshAfterInteractionCapture`） | §2.4 | 本文に戻り、`role="status"` で「{氏名}との接点を保存しました。」、ドロワーへフォーカス |
| Escape | `window` の keydown（`:321-329`） | — | 記録中なら記録をやめる、そうでなければドロワーを閉じる |
| 「フルページで見る →」 | `Link href="/people/{personId}"` | — | SC-03 へ |
| 「メッセージ」「コーヒーに誘う」「紹介を依頼」 | なし（`onClick` が無い。`:451`, `:469`, `:487`） | — | 押しても何も起きない |
| 「すべての履歴を見る」「すべてを見る（n人）」 | なし（`:648`, `:682`） | — | 何も起きない |
| 「再読み込み」（エラー時） | `detailQuery.refetch()` | GET 再取得 | — |

#### 2.3.4 状態ごとの表示

| 状態 | 表示 |
|---|---|
| 読込中 | `aria-busy="true"`、「この人とのつながりを読み込んでいます」（`:380-385`）。ドロワーの `aria-label`「人物詳細」 |
| エラー | `role="alert"`、`h2#person-detail-title`「詳細を表示できませんでした」、「接続を確認して、もう一度お試しください。」、「再読み込み」（`:387-395`） |
| 本文 | ドロワーは `aria-labelledby="person-detail-title"`（`:364-365`） |

#### 2.3.5 アクセシビリティ

- `role="dialog"`、`tabIndex={-1}`。人が変わるたびにドロワーへフォーカス（`:306-308`）。`aria-modal` とフォーカストラップは無い（グラフも操作できる非モーダル）。
- 閉じるボタン `aria-label="詳細を閉じる"`。
- タブは `role="tab"` と `aria-selected` を持つが、親は `nav aria-label="詳細タブ"` で `role="tablist"` ではなく、`aria-controls` / `tabpanel` も無い（`:517-537`）。
- Escape はドロワー外にフォーカスがあっても効く（`window` に登録）。

#### 2.3.6 禁止事項の実装

- 関係の強さ（`relationship_strength`）の数値は出さない。状態とラベル、最終接触、履歴だけ。
- 履歴が少ないとき「確認できる履歴はまだ多くありません。」と書き、弱さとして扱わない。
- 紹介依頼は `disabled`（「近日対応予定」）で、自動で何かを送らない。

---

### 2.4 SC-02b 接点の記録（`AnalogInteractionForm`）

#### 2.4.1 構成部品と表示項目

```
AnalogInteractionForm                        features/network/analog-interaction-form.tsx:74
└─ div.capture-content
    ├─ button.capture-back「← 詳細へ戻る」    :174-176
    ├─ header.capture-heading                 :177-183 （ANALOG CONTACT / h2「接点を記録」 / 相手の氏名）
    └─ form.capture-form noValidate           :185-412
        ├─ fieldset 誰と話しましたか？        :187-275
        ├─ fieldset どんな接点でしたか？      :277-302
        ├─ fieldset どのくらい話しましたか？  :304-329
        ├─ fieldset この接点の文脈は？（任意） :331-358
        ├─ label 案件・目標メモ（任意）        :360-374
        ├─ label いつの接点ですか？            :376-396
        ├─ p.capture-submit-error（失敗時）    :398-402
        └─ button.capture-save                 :404-411
```

| 入力 | 選択肢・形式 | 必須 | 送る値 |
|---|---|---|---|
| 誰と | 相手（固定・外せない）＋検索で追加。チェックボックス。合計「{n} 名選択中（最大 5 名）」 | 相手は常に含まれる | `otherPersonIds: selectedIds`（相手を含む） |
| 種類 | オフィスで会話 `OFFICE_CHAT`、コーヒー `COFFEE`、ランチ `LUNCH`、ディナー `DINNER`、コミュニティ `COMMUNITY`、アクティビティ `ACTIVITY`、メンタリング `MENTORING_SESSION`、その他 `OTHER`（`:25-34`） | 必須 | `type` |
| 長さ | 少し `SHORT`、しっかり `MEDIUM`、長く `LONG`（`:36-43`） | 必須 | `durationBucket` |
| 文脈 | 社交 `social`（ゴルフ・食事・社内イベントなど）、業務 `business`（案件相談・業務連絡など）、プロジェクト `project`（チームや案件の文脈での接点）（`:47-59`） | 任意 | `contextTag`（未選択は送らない） |
| 案件・目標メモ | テキスト、`maxLength={200}`、プレースホルダ「例：〇〇プロジェクト向けに関係を深めたい」、注記「記録した接点をどの案件・目標に紐づけるか（自分だけに見えます）」 | 任意 | `businessContextRef`（前後の空白を取り、空なら送らない） |
| 日時 | `datetime-local`、初期値はフォームを開いた時刻、`min` = 開いた時刻の 30 日前、`max` = 描画時の現在時刻。注記「現在時刻を入れています。必要なときだけ変更できます。」 | 必須 | `occurredAt`（ISO 文字列。ローカル時刻を `Date` にしてから `toISOString()`） |
| — | — | — | `clientRequestId`（フォームを開いたとき一度だけ `crypto.randomUUID()`。`:86`） |

検索結果の一覧は、相手本人を除いて出す（`:238-240`）。追加した人のチップは、今の検索結果に名前があればその名前、無ければ **person id をそのまま**出す（`:204-207`）。

#### 2.4.2 操作

| 操作 | ハンドラ | API | キャッシュ | 結果 |
|---|---|---|---|---|
| 検索欄に入力 | `setSearchQuery`、`useDeferredValue` | GET `/api/people/search?limit=8&q=…`。**空文字でも実行する**（`enabled: true`。`:101-106`） | `["people-search", deferredQuery]`、staleTime 10 秒 | 候補が出る（未入力でも初期候補が出る。試験 `vs003.spec.ts:175`） |
| 候補のチェック | `togglePerson`（`:143-150`） | — | `selectedIds` | 相手は外せない。合計 5 人に達すると、未選択の候補が `disabled` |
| チップの「×」 | `togglePerson(id)` | — | — | 外れる |
| 文脈のラジオ | 同じ値をもう一度選ぶと解除（`:343-347`） | — | — | — |
| 保存（submit） | `submit`（`:152-167`） | POST `/api/interactions` | 成功時、選んだ全員について `refetchQueries({queryKey:["person-detail", id], exact:true})` を順に待ち、その後 `onCaptured()`（`:119-131`） | §2.3.3 の保存後の流れ。Network の投影も再取得（§2.2.4） |
| 失敗 | `mutation.isError` | — | — | `role="alert"`「保存できませんでした。入力内容を保ったまま、もう一度お試しください。」。入力と `clientRequestId` はそのまま（再送が冪等になる。試験 `network-screen.test.tsx:262`） |
| 「← 詳細へ戻る」 | `onCancel` | 書き込みなし | — | ドロワー本文へ |

#### 2.4.3 検証とガード

- 送信時に `submitted = true`。種類・長さが未選択、または日時が空・不正・30 日前より前・現在より後なら送らない（`:133-141`, `:156`）。
- エラー表示: 「接点の種類を選んでください。」「時間の長さを選んでください。」「30日前から現在までの日時を指定してください。」。fieldset に `aria-invalid` と `aria-describedby`。
- 送信中は全入力と保存ボタンが `disabled`、ボタンは「保存しています…」。
- 人数の上限 `MAX_OTHER_PERSONS = 5` は相手を含む合計（`:45`, `:169`）。

#### 2.4.4 アクセシビリティ

- 開いたとき見出し「接点を記録」（`tabIndex={-1}`）へフォーカス（`:115-117`）。
- 人数表示は `aria-live="polite"`。追加した人のチップは `aria-label="{name}を削除"`。検索欄は `sr-only`「他の参加者を検索」。候補一覧 `aria-label="検索結果"`。
- `id="person-detail-title"` を見出しに付け、ドロワーの `aria-labelledby` が記録中も成り立つ。

#### 2.4.5 禁止事項の実装

- 記録するのは本人が申告した事実（種類・長さ・日時・同席者・任意の文脈とメモ）だけ。会話の中身・位置・音声は入力欄が無い。
- メモは「自分だけに見えます」と明記。

---

### 2.5 PeopleSearch（`/network` のツールバー）

| 項目 | 内容 | 引用 |
|---|---|---|
| ラベル | 「人を検索」（`htmlFor` で input に結ぶ） | `people-search.tsx:53` |
| プレースホルダ | 「名前・役割・スキルで検索」 | `:86` |
| 遅延 | 入力から 180ms 後に `query = input.trim()` | `:24-27` |
| Query | `["people-search", query]`、`enabled: query.length > 0`、staleTime 30 秒、`searchPeople`（`limit=8`） | `:29-34` |
| 結果 | 氏名、「役割 · 組織名」（無ければ「プロフィール情報は限定的です」）、`relationshipLabel` | `:125-133` |
| 空 | 「一致する人が見つかりませんでした。」 | `:104-108` |
| エラー | `role="alert"`「検索できませんでした。もう一度お試しください。」 | `:101-103` |
| 検索中 | スピナー（`aria-label`「検索中」） | `:92-97` |
| キーボード | ↓ で次、↑ で前、Enter で選択、Escape で閉じる | `:69-85` |
| マウス | `onMouseDown` で `preventDefault`（フォーカスを保つ）、`onClick` で選択、ホバーで active | `:120-122` |
| 選択後 | 入力欄に氏名、入力欄へフォーカス、一覧を閉じ、`onSelect(result)` | `:44-49` |
| ARIA | input `role="combobox"`、`aria-autocomplete="list"`、`aria-controls`、`aria-expanded`、`aria-activedescendant`。一覧 `role="listbox"`、項目 `role="option"` と `aria-selected` | `:56-91`, `:110-124` |

---

### 2.6 SC-03 人物ページ `/people/[personId]`（UI-11、状態 planned）

#### 2.6.1 構成と表示項目

`app/people/[personId]/page.tsx` 自身がクライアントコンポーネントで、`use(params)` で `personId` を受ける（`:51-56`）。

| 区画 | 項目 | 出所 | 書式・空 |
|---|---|---|---|
| 戻る | 「← ネットワークに戻る」（`/network`） | — | `:91-95` |
| ヒーロー | 写真/イニシャル、氏名（`h1`）、役割、組織名、所在地 | `person.*` | 無い項目は出さない |
| バッジ | `relationship.label`、状態の日本語（CLOSE 深いつながり、ACTIVE アクティブ、WEAK 薄いつながり、DORMANT 休眠中、RECONNECTED 再接続、NEW 新しいつながり。`:11-18`） | `relationship.*` | 未知の状態はコードのまま |
| 案件関連スキル | 共通スキルのうち sessionStorage `nc_project_skill_names` にあるもの | `commonContext.skills` | 一致なしは出さない |
| つながりの概要 | 最後の接点（相対）、つながり開始（日付）、既知の期間「{floor(days/30)}ヶ月以上」、メモ | `lastContactAt`, `knownSince`, `knownDurationDays`, `historyNote` | 日付・相対が無ければ「—」。既知の期間は `null` なら行ごと出さない |
| 紹介パス | ドロワーと同じ条件。仲介者の名前は `mutualConnections` から探す（無ければ「共通のつながり」）。ボタンは `disabled`（「近日対応予定」） | `:76-85`, `:214-231` |
| 共通のつながり | プロジェクト・コミュニティ・活動・共通のつながりのチップ | `commonContext.*` | 全部空なら区画ごと出さない。**スキルはここに出さない** |
| 最近の接点 | タイムライン先頭 8 件（題・文脈・日付） | `timeline` | 0 件なら区画ごと出さない |

#### 2.6.2 状態管理と状態ごとの表示

- Query `["person", personId]`（既定 staleTime）。ドロワーの `["person-detail", id]` とは別のキー（§8）。
- 読込中「読み込み中…」、エラー `role="alert"`「プロフィールの読み込みに失敗しました。」と「ネットワークに戻る」リンク。401 も同じエラー。
- 操作は戻るリンクだけ（書き込みなし）。

---

### 2.7 SC-04 ネットワーク状況 `/network/health`

#### 2.7.1 構成と表示項目

`NetworkHealthView`（`features/network-health/network-health-view.tsx:10`）。ヘッダー（キッカー「NETWORK HEALTH」、見出し「ネットワーク状況」、注記「これはあなた自身の状況把握のための参考情報です。接点の多寡がその人の価値を示すものではありません。」）と、11 枚のカード（`div.health-grid`、`:81-186`）。

| カード（ラベル） | 値 | 出所 | 補足文 | 色クラス |
|---|---|---|---|---|
| 総コネクション数 | 数 | `totalConnections` | 把握しているつながりの全体数 | — |
| アクティブな関係 | 数 | `activeCount` | 定期的に交流しているつながり | `--accent` |
| 深いつながり | 数 | `closeCount` | 特に親密な関係（CLOSEステート） | `--accent` |
| 休眠中 | 数 | `dormantCount` | しばらく接点のなかったつながり | 1 以上で `health-card-value--warn`（`#d97706` 直書き。`app/globals.css:5153-5155`） |
| 浅い繋がり | 数 | `weakTieCount` | これから深まる可能性があるつながり | — |
| 再接触の目安 | 数 | `reconnectDueCount` | 60日以上接点がなく、再接続の候補になりうる関係（参考） | 1 以上で `--danger` |
| 最近の再活性化 | 数 | `renewalCount` | 過去30日間に再びつながった関係（アクティブには含めません） | `--accent` |
| アクティブな関係（2 枚目） | 「{activeCount} / {totalConnections}」（`data-testid="health-active-count"`） | — | 活発・親密の関係の数 / 総数（再会は含めません） | — |
| 平均的な関係の充実度 | 言葉: 0.7 以上「良好」、0.4 以上「普通」、未満「確認中」 | `avgRelationshipStrength` | 接点の質・量・多様性から算出した参考値 | — |
| 双方向性 | 0.7 以上「バランス良好」、0.4 以上「普通」、未満「片方向が多め」 | `avgReciprocity` | どちらからも働きかけがあるか | — |
| 接点の多様性 | 0.6 以上「デジタル＋対面」、0.3 以上「一部対面あり」、未満「主にデジタル」 | `avgChannelDiversity` | デジタル＋対面の両方で接点があるか | — |

閾値は `network-health-view.tsx:13-29`。`activeRatio` は型にあるが表示しない（`lib/api/network-health.ts:7`）。

#### 2.7.2 状態

- Query `["network-health"]`、staleTime 2 分（`:31-35`）。
- 読込中: `aria-busy`、「ネットワーク状況を集計しています」。
- エラーまたはデータなし: 「データを取得できませんでした。再度お試しください。」（`p.home-error`。`role="alert"` も再試行ボタンも無い。`:60-69`）。401 も同じ。
- 操作なし（読むだけ）。

#### 2.7.3 禁止事項の実装

- 百分率・進捗バー・メーターを出さない（試験 `network-health-view.test.tsx:43`、`v7-screens.spec.ts:81`）。比は「数 / 総数」で出す。
- 平均値は数値を出さず、3 段の言葉にする。

---

### 2.8 SC-05 Network Ramp `/ramp`

#### 2.8.1 構成と表示項目

`NetworkRampView`（`features/ramp/network-ramp-view.tsx:22`）。

| 区画 | 項目 | 出所 | 書式 |
|---|---|---|---|
| ヘッダー | キッカー「NETWORK RAMP」、見出し「ネットワークを育てましょう」、フェーズのバッジ（`role="status"`） | `phaseLabel` | 無ければバッジを出さない |
| インサイト | `insight`（`role="note"`、aria-label「ネットワークインサイト」） | `insight` | 無ければ出さない |
| まずつながりたい人 | 全件。イニシャル（写真は使わない）、氏名、役割、理由コードのチップ | `recommendations[]` | 理由コード: `ORG_PROXIMITY` 同じ組織、`COMMON_COMMUNITY` 共通コミュニティ、それ以外はコードのまま（`:12-20`） |
| 空 | 「現在、ご提案できる相手がいません。」「接点を記録することで、より良いご提案ができるようになります。」 | `recommendations.length === 0` | — |

#### 2.8.2 状態と操作

- Query `["network-ramp"]`（ホームと共有。既定 staleTime）。
- `data.eligible === false` なら `router.replace("/")`（`:33-37`）。対象外の人（例 P001）は開けない（試験 `vs003.spec.ts:110`）。
- 読込中: `aria-busy`、「ネットワークを分析しています」。
- **エラーのときは `null` を返す**（何も描かない。AppRail も出ない。`:62-64`）。401 も同じ。
- 操作なし（カードにリンク・ボタンが無い）。
- `score` は表示しない。

---

### 2.9 SC-06 おすすめ `/recommendations`（UI-13 Recommendation Studio）

#### 2.9.1 構成部品

```
RecommendationStudio                         features/recommendations/recommendation-studio.tsx:349
├─ AppRail
├─ header.studio-header（RECOMMENDATIONS · おすすめ / おすすめ / 説明）  :360-366
├─ div.studio-purposes role=group aria-label=目的                       :368-383
└─ purpose === "connect"
    ├─ label.studio-limit 表示件数（種類ごと） select 1〜6 件           :387-402
    ├─ p.studio-meta（保存先と並びの説明）                              :403-405
    └─ ConnectPanel(limit)                                               :219-315
        ├─ p.studio-notice（外した直後）/ p.studio-error                 :266-276
        └─ Section ×3（RECONNECT / DISCOVER / INVESTMENT）               :160-217
            └─ PersonCard ×n                                             :97-158
   purpose !== "connect" → OtherPurpose(purpose)                         :317-347
```

#### 2.9.2 表示項目

**目的の切替**（`PURPOSES` `:35-40`）: 「つながり」、「仕事（別の画面）」、「成長（未実装）」、「貢献（未実装）」。

**区画**（`SECTIONS` `:58-86`）

| 区画見出し | category | 根拠の文 | データ源 |
|---|---|---|---|
| つながりを取り戻す | RECONNECT | 根拠: あなた自身の交流の記録 | `fetchRecommendations(limit)` |
| 新しく出会う | DISCOVER | 根拠: 共通の活動・コミュニティ・組織の公開情報 | 同上 |
| 関係を築き始める | INVESTMENT | 根拠: 本人が公開しているスキル | `fetchInvestmentRecommendations(limit, skill)` |

各区画は `items.filter(i => i.category === section.category)`（`:303-305`）。混ぜない。

**PersonCard**

| 項目 | 出所 | 書式・空 |
|---|---|---|
| イニシャル | `displayName` | 空なら「—」 |
| 氏名・組織名 | `person.displayName`, `person.organizationName` | 組織なしは出さない。**役割は出さない** |
| 理由タグ | `reasonCode` → `BECOMING_DORMANT` 関係が薄れかけている、`COMMON_ACTIVITY` 共通の活動、`COMMON_COMMUNITY` 共通のコミュニティ、`INVESTMENT_POTENTIAL` 公開スキルがある、`ORG_PROXIMITY` 同じ組織、`STRONG_PAST_RELATIONSHIP` 過去に深く関わった（`:49-56`） | 未知のコードは「理由あり」 |
| 理由文 | `reasonText` | — |
| 公開スキル | `person.skillNames`（aria-label「公開しているスキル」） | 無ければ出さない |
| 最後の交流 | `lastContactAt` の先頭 10 文字（YYYY-MM-DD） | 無ければ出さない |
| 操作 | 「プロフィールを見る」（`/people/{id}`、`<a>`）、「あとで」「見送り」「不要」 | — |

**OtherPurpose**: 「仕事」は説明文と、TCI が有効なら「チーム・案件を開く」（`/tci`）、無効なら「この環境では、有効になっていません。」。「成長」「貢献」は「この目的の推薦は、まだ作っていません（未実装）。出ていないのは、該当する人がいないからではありません。」。

#### 2.9.3 操作

| 操作 | ハンドラ | API | キャッシュ | 結果 |
|---|---|---|---|---|
| 目的を切り替える | `setPurpose`（`:374`） | 仕事のときだけ `fetchTciFeatures` | `["tci-features"]` | 本文が切り替わる |
| 表示件数を選ぶ | `saveLimit(Number(value))`（`:390`） | 新しい limit で再取得（キーが変わる） | localStorage `nc-reco-limit`、変更イベント `nc-reco-limit-change` | 3 区画の件数が変わる |
| 公開スキルで絞る（第 3 区画だけ） | `setSkill(value)`（`:286`。値はスキル**名**） | `fetchInvestmentRecommendations(limit, skill)` | `["studio-investment", limit, skill]` | 第 3 区画だけ絞られる。保存しない（再読込で消える） |
| 「あとで」「見送り」「不要」 | `answer.mutate({item, type})`（`:239-261`, `:307`） | POST `/api/recommendations/feedback`（`feedbackType` = `SNOOZED` / `DISMISSED` / `NOT_RELEVANT`） | 成功時 `["studio-recommendations"]`、`["studio-investment"]`、`["recommendations"]` を invalidate して待つ。楽観的更新なし | `role="status"`「{氏名}さんを、一覧から外しました。{days} 日間は、この一覧に出ません。」（days: あとで 60、見送り 28、不要 90。`:43-47`）。失敗は `role="alert"`「保存できませんでした。」 |
| 「再試行」 | `query.refetch()`（区画ごと） | 該当 GET | — | — |

日数は上流の `_PERSON_COOLDOWN`（DISMISSED 28、SNOOZED 60、NOT_RELEVANT 90、CONTACTED 28。`services/api/app/application/recommendations.py:31-36`）と一致する。

#### 2.9.4 状態管理

| 種類 | キー | staleTime | 引用 |
|---|---|---|---|
| Query | `["available-skills"]` | 10 分 | `:223-227` |
| Query | `["studio-recommendations", limit]` | 0 | `:228-232` |
| Query | `["studio-investment", limit, skill]` | 0 | `:233-238` |
| Query | `["tci-features"]` | Infinity | `:318-322` |
| 外部ストア | `useSyncExternalStore(subscribeLimit, readLimit, () => DEFAULT_LIMIT)` | — | `:351-355` |
| localStorage | `nc-reco-limit`（`DEFAULT_LIMIT = 3`、`MIN_LIMIT = 1`、`MAX_LIMIT = 6`。整数でない値は 3、範囲外は丸める。書けないときはメモリに保持） | — | `lib/recommendation-limit.ts:4-38` |
| ローカル state | `purpose`、`skill` | — | `:222`, `:350` |

#### 2.9.5 状態ごとの表示

| 状態 | 表示 |
|---|---|
| 区画の読込中 | `role="status"`「読み込み中…」 |
| 区画のエラー | `role="alert"`「読み込めませんでした。」＋「再試行」。他の区画は影響を受けない（区画 1・2 は同じ Query なので一緒に失敗する） |
| 区画の空 | 「いま、出せる人はいません。」 |
| 送信中 | そのカードの 3 ボタンだけ `disabled`（`busyId`） |
| 401 | 区画のエラーと同じ |

#### 2.9.6 アクセシビリティ

- 目的ボタンは `aria-pressed`。区画は `aria-labelledby="studio-{category}"`。
- 外すボタンの `aria-label` は「{氏名}を{あとで|見送り|不要}にする」、リンクは「{氏名}のプロフィールを見る」。

#### 2.9.7 禁止事項の実装

- 冒頭の説明: 「理由と根拠をつけて、種類ごとに分けて出します。人の点数や順位は付けず、人と資料を混ぜた一覧も作りません。外したい人は、いつでも外せます。」（`:363-365`）。
- 並びの説明: 「「つながりを取り戻す」「新しく出会う」の並びは、決まった規則による表示順です（内部の値は出しません）。「関係を築き始める」の並びは、公開スキルの数や役職と関係なく、週ごとに入れ替わります。どれも、人の優劣を示すものではありません。」（`:403-405`）。
- 役割・優先度・点数を出さない（試験 `recommendation-studio.test.tsx:120`, `:302`）。

---

### 2.10 SC-07 スカウト `/scout`（UI-05 の一部）

#### 2.10.1 構成と表示項目

`ScoutView`（`features/scout/scout-view.tsx:67`）。ヘッダー（「SCOUT」「スキルでメンバーを探す」「公開設定したスキルを持つメンバーを検索できます。スキルの公開は設定ページでオプトインできます。」）、スキル入力と候補ドロップダウン、結果。

| 項目 | 出所 | 書式・空 |
|---|---|---|
| スキル候補 | `fetchAvailableSkills().skills` を入力文字列で部分一致（大文字小文字無視）、先頭 12 件（`:88-90`, `:145`） | 0 件ならドロップダウンを出さない |
| 件数 | 「{n}人 が「{skillName}」を公開中」 | `results.items.length`, `results.skillName` |
| 空 | 「「{skillName}」を公開しているメンバーはまだいません。」 | — |
| 案内（未選択） | 「スキルを選択すると、そのスキルを公開中のメンバーが表示されます。」 | — |
| カード（`<a href="/people/{id}">`） | 写真/イニシャル、氏名、「役割 · 組織名」（無ければ「—」）、所在地、公開スキルのチップ | `ScoutPerson.person`, `publicSkills` |

#### 2.10.2 操作と状態

| 操作 | ハンドラ | 結果 |
|---|---|---|
| 入力 | `setSearchInput`、ドロップダウンを開く。入力が選択中のスキル名と違えば `selectedSkillId` を空にする（`:127-133`） | 結果が消え、案内に戻る |
| 候補を押す | `onMouseDown` → `selectSkill(id, name)`（`:150`） | GET `/api/scout?skillId=…` |
| フォーカスを外す | 150ms 後にドロップダウンを閉じる（`:126`） | — |
| カードを押す | 通常の `<a>` 遷移 | `/people/{id}` |

- Query: `["available-skills"]`（10 分）、`["scout", selectedSkillId]`（`enabled: !!selectedSkillId`、60 秒）。
- ローカル state: `selectedSkillId`、`searchInput`、`dropdownOpen`、`selectedSkillName`。
- 検索中は「検索中…」（`p.scout-loading`）。**エラー表示が無い**（失敗すると、結果も案内も出ない空の状態になる。`:161-186`）。401 も同じ。

#### 2.10.3 アクセシビリティ

- 入力 `aria-label`「スキルを選択」。候補 `role="listbox"` と `role="option"`、`aria-selected`。
- 候補はマウス（`onMouseDown`）でしか選べない。矢印キー・Enter の処理も `aria-activedescendant` も無い。

#### 2.10.4 禁止事項の実装

- 本人が公開にしたスキルだけを出す（`publicSkills`）。並びの基準は画面に書かれていない（上流の順のまま）。

---

### 2.11 SC-08 関係を深める `/connect`（UI-05 の一部）

#### 2.11.1 構成と表示項目

`ConnectView`（`features/connect/connect-view.tsx:130`）。ヘッダー（「CONNECT」「関係を深めたい人を探す」「スキル領域を選ぶと、接点を作るべき人を3段階で表示します。」）、スキル選択、3 区分。

| 区分（`TierSection`） | 見出し | 説明 | 出所 |
|---|---|---|---|
| direct | 直接声をかけられる | すでに信頼関係があります。 | `data.direct` |
| intro | 紹介経由でつながれる | 共通のつながりから紹介してもらえる可能性があります。 | `data.intro` |
| nurture | 今から育てたい関係 | スキルが合致しています。今のうちに接点を作っておきましょう。 | `data.nurture` |

0 件の区分は出さない（`:104`）。カード（`CandidateCard` `:25-87`）: 写真/イニシャル、氏名、「役割 · 組織名」（役割があるときだけ）、スキル先頭 4 件、`reasonText`、「プロフィールを見る」（`/people/{id}`）、「接点を記録 →」（`/network?focus={id}`）。

上部に `aria-live="polite"` で「「{skillName}」で {合計} 人が見つかりました」。

#### 2.11.2 操作と状態

| 操作 | 結果 |
|---|---|
| スキルを選ぶ（`select`、`id` は `useId`、`label htmlFor` あり） | `["business-networking", skillId]`（`enabled: !!skillId`、2 分）で GET |
| 「接点を記録 →」 | `/network?focus=…` に移るが、`/network` は `focus` を読まないので、その人は選ばれず、記録フォームも開かない（§8） |

- Query: `["skills"]`（10 分。`fetchSkills`）、`["business-networking", selectedSkillId]`。
- 未選択「スキルを選ぶと、関係を深めたい人が表示されます。」、読込中 `aria-busy`「候補を探しています…」、0 件「条件に合う候補が見つかりませんでした。」。**エラー表示が無い**。401 も同じ。

#### 2.11.3 禁止事項の観点

- 区分は 3 つの種類で、各区分の中の並びは上流の順のまま。点数は出さない。英語の説明文は「ranked in 3 tiers」と書いている（`lib/i18n/translations.ts:434`。§8）。

---

### 2.12 SC-09 メンバーを探す `/people`（UI-05 Discovery）

#### 2.12.1 ページファイル

`app/people/page.tsx:6-19`。`searchParams.organizationId`（配列なら先頭）を UUID の正規表現（`/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i`。`:3-4`）で確かめ、合っていれば `initialOrganizationId` として渡す。合わなければ無視する。

#### 2.12.2 構成と表示項目

```
ExploreView                          features/explore/explore-view.tsx:12
├─ header（PEOPLE / メンバーを探す）  :60-63
├─ DiscoveryCategories               :65 → features/explore/discovery-categories.tsx:57
├─ div.explore-filters role=search aria-label=メンバー検索フィルター :67-121
│   ├─ 名前で検索（input type=search） :72-84
│   ├─ スキルで絞り込む（select）      :86-103
│   └─ 本部で絞り込み中（chip＋解除）  :105-120
├─ p.explore-results-meta aria-live=polite（「検索中…」/「{n} 件」） :123-127
└─ ul.explore-grid（Link → /people/{id}：氏名・役割） / 空の文 :129-153
```

**DiscoveryCategories**（探せるもの）

| 名前 | 状態 | 説明・リンク |
|---|---|---|
| 人 | できます | この画面で、名前とスキルで探せます。 |
| 公開スキル | 別の画面 | スキルを選んで、公開している人を探します。（`/scout`） |
| コミュニティ | 未実装 | コミュニティを探す機能は、まだありません。 |
| 知識 | 未実装 | 知識を探す機能は、まだありません。案件の資料は、チーム・案件で、出典つきで見られます。 |
| 資産 | TCI 有効: 別の画面（`/tci/assets`）／無効: この環境では無効 | `discovery-categories.tsx:16-29` |
| 案件 | 未実装 | 案件を探す機能は、まだありません。 |

注記: 「探すのは、公開されている情報の範囲だけです。スキルでの絞り込みは、本人が公開しているスキルだけが対象です。件数は、あなたに見える分だけを数えます。人気や閲覧数での並びは、ありません。」（`:79-81`）。

#### 2.12.3 操作と状態

| 操作 | 結果 |
|---|---|
| 名前を入力 | `useDeferredValue` で `searchPeopleFiltered(q, skillId, signal, organizationId)`（`limit=30`） |
| スキルを選ぶ | 同上（`skillId`） |
| 本部の「×」（`aria-label`「本部の絞り込みを解除」） | `organizationId = null` |
| カードを押す | `/people/{id}` |

- Query: `["skills"]`（10 分）、`["people-explore", deferredQuery, deferredSkillId, organizationId]`（30 秒。**条件が空でも実行する**）、`["tci-features"]`（Infinity）。
- 本部の名前は、結果の中で最初に組織を持つ人の組織名。無ければ「選んだ本部」（`:53-54`, `:109`）。
- 空: 条件ありなら「条件に合うメンバーが見つかりませんでした。」、条件なしなら「名前やスキルで絞り込んでください。」。**エラー表示が無い**。401 も同じ。

#### 2.12.4 禁止事項の実装

- 人気・閲覧数・混合ランキングを作らない（注記）。件数は自分に見える範囲だけ。

---

### 2.13 SC-10 設定 `/settings`（UI-10 Privacy & Settings）

#### 2.13.1 構成と表示項目

```
SettingsView                             features/settings/settings-view.tsx:48
├─ header（SETTINGS / プロフィール設定 / 副題 / 「公開範囲と同意の一覧を見る」→ /settings/privacy） :144-151
├─ section 基本情報（profile-heading）                 :154-182
├─ section スキル（自己申告）（skills-heading）        :185-292
│   ├─ div role=list（スキルのチップ：名前・公開/非公開ボタン・×） :192-251
│   └─ 追加（検索 input＋listbox）                     :254-291
├─ section プロフィール閲覧履歴（profile-views-heading）:295-386
│   ├─ チェックボックス「プロフィールの閲覧を、お互いに見えるようにする」 :308-329
│   └─ 閲覧者の一覧（role=list）                       :335-385
└─ div.settings-privacy-note role=note                  :389-405
```

| 区画 | 項目 | 出所 | 空・不明 |
|---|---|---|---|
| 基本情報 | 写真/イニシャル、氏名、「役割 · 組織名」、所在地 | `fetchMe()` | 名前・役割とも無ければ「—」 |
| スキル | 名前、公開/非公開のボタン（文言「公開」/「非公開」、title「公開中（クリックで非公開）」/「非公開（クリックで公開）」）、削除「×」 | `fetchMySkills().skills` | 「まだスキルが登録されていません。」 |
| 追加 | 登録済みを除いた候補の部分一致、先頭 12 件 | `fetchAvailableSkills()` | 候補 0 なら一覧なし。注記「スキルを選択すると即座に登録されます。公開/非公開は各スキルのボタンで切り替えられます。」 |
| 閲覧履歴 | 見出しに「過去{windowDays}日間」。チェックボックス、説明 2 つ（相互の同意・オフで全消去） | `fetchProfileViews()` | オフ: 「オフです。閲覧は、あなたからも相手からも記録されません。」。オンで 0 件: 「まだ閲覧履歴がありません。」 |
| 閲覧者 | 写真/イニシャル、氏名、「役割 · 組織名」、相対時刻（今日・昨日・{n}日前・{n}週間前・{n}ヶ月前。`:34-46`）、`/people/{id}` へのリンク | `viewers[]` | — |
| 注記 | 「登録したスキルはあなた自身のレコメンド改善にのみ使用されます。公開スキルはスカウト検索に表示されます。管理職・HRへの集計は行われません（HC-R1）。」 | 固定 | — |

#### 2.13.2 操作

| 操作 | ハンドラ | API | invalidate | 備考 |
|---|---|---|---|---|
| 候補を押して追加 | `onMouseDown` → `addSkill(id)`（`:281`） | POST `/api/me/skills`（`{skill_id}`） | `["my-skills"]`、`["recommendations"]` | 成功で入力を空にし、閉じる。追加中は入力が `disabled` |
| 公開/非公開 | `toggleVisibility({skillId, isPublic: !isPublic})`（`:218-223`） | PATCH `/api/me/skills/{id}`（`{is_public}`） | `["my-skills"]`、`["scout"]` | 送信中も押せる（`disabled` なし） |
| 削除「×」 | `removeSkill(id)`（`:243`） | DELETE `/api/me/skills/{id}`（204 も成功） | `["my-skills"]`、`["recommendations"]`、`["scout"]` | 確認なし。削除中は全部の「×」が `disabled` |
| 閲覧の相互表示を切り替える | `changeSharing(checked)`（`:313`） | PUT `/api/me/profile-view-sharing`（`{enabled}`） | `["profile-views"]` | オフにすると記録が全部消えるが、**この画面では確認を挟まない**（説明文だけ）。失敗は `role="alert"`「設定を変更できませんでした。」 |
| 「公開範囲と同意の一覧を見る」 | `<a href="/settings/privacy">` | — | — | — |

#### 2.13.3 状態管理

- Query: `["me"]`（5 分）、`["my-skills"]`（既定）、`["available-skills"]`（10 分）、`["profile-views"]`（5 分）。
- ローカル state: `skillSearch`、`dropdownOpen`（フォーカスを外して 150ms 後に閉じる。`:260`）。
- 読込中・エラーの専用表示は無い（各区画は「—」や空の文になる）。チェックボックスは `profileViewsData` が未取得なら `disabled`（`:312`）。401 も同じ扱い。

#### 2.13.4 アクセシビリティ

- 各 section に `aria-labelledby`。スキル一覧 `role="list"` / `role="listitem"`、`aria-label`「登録済みスキル」。
- 公開切替の `aria-label`「{name}を非公開にする」/「{name}を公開する」、削除「{name}を削除」。
- 追加候補は `role="listbox"` / `role="option"`、`aria-selected={false}` 固定。**キーボードで候補を選んで追加する手段が無い**（`onMouseDown` のみ）。

#### 2.13.5 禁止事項の実装

- スキルの初期状態は非公開（`privacy.skillsUntil`「登録したスキルは、最初は非公開です。」。初期値の決定は上流）。
- 閲覧の相互表示は既定オフで、本人がチェックするまで記録されない。「評価や配置には使われません。」を明記。

---

### 2.14 SC-11 公開範囲と同意 `/settings/privacy`（UI-30 Consent Management）

#### 2.14.1 構成と表示項目

```
PrivacyView                         features/settings/privacy-view.tsx:215
├─ header（PRIVACY · 公開範囲と同意 / 公開範囲と同意 / 説明 / 「プロフィール設定へ戻る」） :221-228
├─ ul.privacy-list
│   ├─ SkillsRow  :66-105
│   ├─ ViewsRow   :107-189
│   └─ TciRow     :191-213（TCI 有効時だけ）
└─ section ここに無いもの（privacy-absent） :234-241
```

各行（`Row` `:16-64`）は `li`（`data-testid="privacy-row"`、`aria-labelledby`）に、見出しと 4 つの事実（誰に見えるか／何のために／いつまで／いまの状態。状態は `data-testid="privacy-state-{id}"`）。

| 行 | 誰に | 何のために | いつまで | いまの状態 | 操作 |
|---|---|---|---|---|---|
| 公開しているスキル | ほかのメンバー（人・知識を探す、スカウトの検索結果） | 人を探す人が、あなたを見つけられるように | あなたが非公開に戻すまで。登録したスキルは、最初は非公開です。 | 「公開 {n} 件・非公開 {m} 件」/「スキルを登録していません。」 | 「スキルの公開を変える」→ `/settings#skills-heading` |
| プロフィールの閲覧を、お互いに見えるようにする | 同じく同意している人どうしだけ。あなたを見た人は、あなたにだけ表示されます。 | 誰が見たかを、お互いに知るため。評価や配置には使いません。 | あなたが同意を取り消すまで。 | 「同意済み」/「未同意（閲覧は、どちら向きにも記録されません）」 | 「同意する」/「同意を取り消す」→確認 |
| チーム文脈での反応と、最初の 30 日の計画 | あなただけ。PL・管理者を含め、ほかの人には見えません。 | あなた自身の確認と、あなたの一覧の調整のため。評価や配置には使いません。 | 反応は最後の更新から 90 日（仮置き）…30 日の計画は、あなたが消すまで残ります（期限は未決）… | あなたが押した・書いた分だけ保存されます。 | 「チーム・案件を開く」→ `/tci` |

「ここに無いもの」: Teams・SharePoint・通知などの連携はしていない（合成データのみ）／同意を取り消した履歴はまだ記録していない／チーム設計への希望の共有は本人向けの画面がまだ無い（`lib/i18n/translations.ts:843-857`）。

#### 2.14.2 操作

| 操作 | ハンドラ | API | invalidate | 結果 |
|---|---|---|---|---|
| 同意する（未同意のときだけ出る） | `change.mutate(true)`（`:145`） | PUT `/api/me/profile-view-sharing` `{enabled:true}` | `["profile-views"]` | 状態が「同意済み」に |
| 同意を取り消す | `setAsking(true)`（`:154`） | — | — | 確認の `role="group"`（aria-label「同意を取り消す」）に「取り消すと、これまでの閲覧の記録は、あなたが見たものも、見られたものも、すべて消えます。」と「取り消す」「やめる」 |
| 「取り消す」 | `change.mutate(false)`、`setAsking(false)`（`:169-172`） | PUT `{enabled:false}` | `["profile-views"]` | 「未同意」に |
| 「やめる」 | `setAsking(false)` | 書き込みなし | — | 元に戻る |
| 失敗 | — | — | — | `role="alert"`「変更できませんでした。」 |
| 行の再試行 | `skills.refetch()` / `views.refetch()` | 該当 GET | — | その行だけ |

#### 2.14.3 状態管理と状態ごとの表示

- Query: `["my-skills"]`、`["profile-views"]`（5 分）、`["tci-features"]`（Infinity）。設定画面とキーを共有するので、片方の変更はもう片方に反映される。
- ローカル state: `asking`（確認を出しているか）。
- 読込中は状態欄に「読み込み中…」。エラーは状態欄に `role="alert"`「読み込めませんでした。」＋「再試行」。他の行は影響を受けない。401 も同じ。
- 同意の操作ボタンは、状態が分かる（`views.data !== undefined`）まで出さない（`:120`, `:142`）。送信中は `disabled`。

#### 2.14.4 禁止事項の実装

- 同意は本人が押すまで「未同意」。事前にチェックしない（試験 `privacy-view.test.tsx:86`）。
- 点数・順位・百分率を出さない（試験 `privacy-view.test.tsx:188`）。
- 未承認の外部連携・通知の設定を作らない（「ここに無いもの」で明示）。

---

### 2.15 SC-12 `/project`

`app/project/page.tsx:5-7` は `redirect("/tste/scenarios")` だけ。コメントに「"チーム探し" scored people with relationship strength (HC-R1). It was replaced by the team-design module (ADR-011), which never reads relationship data.」とある。画面は無い。

---

## 3. グラフの詳細（`features/network/graph/`）

### 3.1 データの流れ

```
GET /api/network → GraphProjectionSchema（nodes, edges, clusters, meta, focalPersonId）
  └ NetworkReady の state: projection
       positions = calculateDeterministicLayout(...)      （初回だけ）
       positions = calculateExpandedLayout(prev, ...)     （展開・検索追加・接点保存のたび）
  └ model = buildNetworkGraph(projection, hopMode, positions)   （Graphology の Graph と bounds）
  └ NetworkGraphCanvas が model ごとに Sigma を作り直す（カメラ状態は引き継ぐ）
       ├ nodeReducer（ホバー・選択・経路の強調）
       ├ canvas-layers: 組織のにじみ／意味づけしたエッジ（Sigma のエッジ層の手前に描く）
       └ SVG の写真オーバーレイ
```

ノードの属性（`types.ts:13-33`）: `avatarUrl, clusterId, color, displayName, forceLabel, hidden, highlighted, hop, isFocal, isPotential, label, relevance, relationshipState, shortRole, size, type:"circle", x, y, zIndex`。エッジの属性（`types.ts:37-49`）: `color, edgeType, filteredOut, hidden, opacity, relationshipState, size, style, type:"line", width, zIndex`。

### 3.2 ノードの描画規則（`build-network-graph.ts`, `semantic-values.ts`）

| 規則 | 値 | 引用 |
|---|---|---|
| グラフの種類 | `new Graph({ multi: true, type: "undirected" })`。人だけのノード（組織・コミュニティはノードにしない） | `build-network-graph.ts:40-44` |
| 見えるノード | `hopMode === "TWO_HOP"` なら全部、`ONE_HOP` なら `hop <= 1` だけ | `build-network-graph.ts:36-38` |
| 大きさ = 今の関連（relevance） | focal 17、2-hop（`isPotential`）7、それ以外 `8.5 + clamp(relevance, 0, 1) × 3.5`（8.5〜12.0） | `semantic-values.ts:60-68` |
| 色 | focal `FOCAL_NODE_COLOR = #b49cff`、潜在 `POTENTIAL_NODE_COLOR = #8292ad`、それ以外はクラスタ id の FNV-1a ハッシュで 6 色（`#67d7c4, #7aa7ff, #f1b86b, #f08fba, #9c8df2, #8dd17e`）から選ぶ | `semantic-values.ts:9-32`, `build-network-graph.ts:53-57` |
| ラベル | focal は「あなた」で常に表示（`forceLabel`）、他は氏名 | `build-network-graph.ts:59`, `:65` |
| 重なり順 | focal 3、1-hop 2、その他 1 | `build-network-graph.ts:73` |
| 職位・経歴 | ノードの大きさ・色・順に使わない（属性に無い） | — |

### 3.3 エッジの描画規則

Sigma 自身のエッジ描画は使わない。全エッジを `hidden: true` で登録し（`build-network-graph.ts:96`）、`canvas-layers.ts` の `semantic-edges` キャンバスで描く。

| 規則 | 値 | 引用 |
|---|---|---|
| 描く対象 | 両端が見えているエッジ（`build-network-graph.ts:78-83`）のうち、`filteredOut` でないもの | `canvas-layers.ts:127` |
| 太さ = 関係の強さ（上流が `width` に段階化） | MUTED 0.8、THIN 1.1、MEDIUM 1.8、THICK 2.7（px） | `semantic-values.ts:34-41` |
| 不透明度 = 今の活性（上流が `opacity` に段階化） | MUTED 0.18、LOW 0.28、MEDIUM 0.46、HIGH 0.7 | `semantic-values.ts:43-50` |
| 線種 | SOLID 実線、DASHED `[7, 6]`（休眠など）、DOTTED `[2, 7]`（2-hop・潜在の経路。線端 `round`） | `semantic-values.ts:52-58`, `canvas-layers.ts:148-149` |
| 色 | `POTENTIAL_PATH` は `#91a0b9` の α0.72。それ以外は関係の状態で CLOSE `#c084fc`、ACTIVE `#4ade80`、WEAK `#fb923c`、DORMANT `#94a3b8`、NEW `#60a5fa`、RECONNECTED `#34d399`、状態なし `#9fb1ce`、いずれも α0.9 | `semantic-values.ts:70-86` |
| 選択中 | 選択した人に付かないエッジは、不透明度 ×0.14 | `canvas-layers.ts:138-146` |
| 経路 | 両端が経路（`emphasizedPathPersonIds`）に入るエッジは、色 `#b59cff`、不透明度 0.92、太さ +1.15 | `canvas-layers.ts:136-147` |
| 重なり順 | 潜在 0、直接 1 | `build-network-graph.ts:103` |

どの状態をどの線種・太さ・不透明度にするか（例: 休眠＝DASHED、2-hop＝DOTTED）は、上流の投影が `style` / `width` / `opacity` として決める。クライアントは段階を数値に変えるだけ。

凡例のエッジ区分（`network-screen.tsx:105-125`）は、関係の状態 6 種と「潜在パス」で、エッジの `relationshipState`（潜在は `POTENTIAL_PATH`）と照合する（`graph/network-graph-canvas.tsx:93-99`）。状態が `null` のエッジは、どのボタンでも隠れない。

### 3.4 ホバー・選択・経路（`nodeReducer`、`graph/network-graph-canvas.tsx:189-225`）

| 状態 | 色 | 大きさ | ラベル | zIndex |
|---|---|---|---|---|
| ホバー | `#c0aeff` | ×1.16 | 表示 | 12 |
| 選択 | `#b59cff` | ×1.28 | 表示 | 12 |
| 経路上 | `#b59cff` | ×1.16 | 表示 | 12 |
| 選択した人の隣 | 元の色 | ×1 | 表示（`forceLabel`） | 元のまま |
| 選択があり、上のどれでもない | `#344054`（薄く） | ×1 | 元のまま | 元のまま |

- 経路は、ドロワーが取得した `connectionPaths[0]` の人（`network-screen.tsx:456-458`）。
- 幅 640px 未満のコンテナでは、focal・1-hop・ホバー・選択以外のラベルを消す（`:210-218`）。
- ホバー時の吹き出しは白地（`#FFF`、影 8px `#000`）に文字 `#1a2035`（`:143-180`）。通常ラベルの色は `#eef3ff`、フォント「Inter, ui-sans-serif, system-ui, sans-serif」、12px、太さ 600（`:142`, `:182-186`）。
- 写真のあるノードは、SVG オーバーレイ（`zIndex 5`、`pointerEvents: none`）で円形に切り抜いて重ねる。半径は `size / sqrt(camera.ratio)`。選択外は不透明度 0.18。縁取りは focal `#ffffff` 2.5、選択・経路 `#b59cff`、ホバー `#c0aeff` 2.5、それ以外はノード色 1.5、縁取りの不透明度 0.8（`:245-349`）。

### 3.5 組織のにじみ（`canvas-layers.ts:43-115`）

- `organization-regions` キャンバス（エッジ層の手前、`pointerEvents: none`）に、クラスタごと（id 順）に、2 人以上いるクラスタだけ楕円の放射グラデーションを描く。
- 半径 `min(280, max(74, 中心からの最大距離) + 58)`、横 1.22 倍。色はクラスタ色で α 0.11 → 0.055（72%）→ 0。
- クラスタ名を α0.55、`600 11px Inter`、字間 0.04em で描く。名前が無ければ「所属未設定」。
- 画面の注記「色のにじみは所属を示します。境界ではありません。」（`network-screen.tsx:213-215`）。

### 3.6 Sigma の設定とカメラ（`graph/network-graph-canvas.tsx:133-230`, `camera-controller.ts`）

| 設定 | 値 |
|---|---|
| `enableCameraPanning` / `enableCameraZooming` / `enableCameraRotation` | true / true / false |
| `hideEdgesOnMove` / `hideLabelsOnMove` | false / true |
| `minCameraRatio` / `maxCameraRatio` | 0.24 / 3.2 |
| `labelDensity` / `labelGridCellSize` / `labelRenderedSizeThreshold` | 0.6 / 100 / 3 |
| `stagePadding` | 48 |
| `renderEdgeLabels` / `renderLabels` / `zIndex` | false / true / true |
| `setCustomBBox(model.bounds)` | 全ノード（見えないものを含む）の座標の最小・最大に ±0.5（最低でも -1〜1 を含む）。`build-network-graph.ts:112-116` |

| 操作 | 実装 | 値 |
|---|---|---|
| 拡大／縮小 | `animatedZoom` / `animatedUnzoom` | factor 1.35、180ms |
| 全体を表示 | `animatedReset` | 280ms |
| 自分を中心に | focal の位置へ `animate`、`angle: 0`、`ratio = min(今, 0.82)` | 280ms |
| 人へ移動（検索選択） | その人の位置へ `animate`、`ratio = min(今, 0.78)` | 260ms。ノードが無ければ何もしない |

### 3.7 レイアウトとメンタルマップの保持

**初回（`deterministic-layout.ts`）**

- 乱数を使わない。ノードは person id 順、エッジは「source:target:edgeType」順に並べてから計算するので、入力の順に依らず同じ座標になる（`:70-91`）。
- クラスタの中心: クラスタ id の昇順で円周上に等間隔、楕円 x 3.1・y 2.6、回転は focal id のハッシュ（`:25-41`）。
- 初期位置: focal は (0,0)。他はクラスタ中心から、角度 = ハッシュ、半径 = （2-hop 1.75／1-hop 0.75）＋ハッシュ×1.1（`:43-58`）。
- 力学 180 回（`ITERATIONS`。`:9`）: 反発 `0.018 / max(d², 0.04)`＋衝突 `max(0, 最小距離 − d) × 0.075`（最小距離 2-hop どうし 0.42、他 0.56）、エッジの引力（DIRECT: 理想距離 1.75・強さ 0.012、潜在: 1.25・0.006）、クラスタ中心への引力（2-hop 0.004、1-hop 0.007）、原点への弱い引力 0.0008。1 回の移動の上限 `0.11 × (0.35 + 冷却 × 0.65)`。focal は毎回 (0,0) に戻す（`:93-176`）。
- 最後に、最大半径が 8.5 になるように拡大・縮小（`:178-193`）。

**追加（`expanded-layout.ts`）**

- 既存の座標は**そのまま**写す（`:24-26`）。新しいノードだけを、起点の人（展開した人・検索の錨・接点保存時は選択中の人か focal）の周りに置く: 角度 = 「起点:新 id」のハッシュ、半径 `1.05 + index × 0.16`（index は新ノードの id 順）（`:33-41`）。
- 既存ノードとエッジでつながる新ノードは、その既存ノード群の重心へ寄せる。56 回、1 回あたり差の 0.018 ずつ（`:43-68`）。
- 距離 0.72 未満の他ノードから押し出す（`(0.72 − d) × 0.055`）（`:70-84`）。
- 戻り値は `nodes` に含まれる人だけ（`:88-90`）。投影から消えた人の座標は落ちる。

**保持のしくみ**

- `buildNetworkGraph` は、渡された `positions` が全ノードを含むときだけそれを使い、欠けていれば決定的レイアウトで全体を計算し直す（`build-network-graph.ts:27-35`）。展開・検索追加・接点保存は必ず `calculateExpandedLayout` を通すので、全体の再配置は起きない。
- hop の切替は座標を変えない（`positions` 共通）。`bounds` は見えないノードも含む全座標から作るので、切替でカメラの枠も変わらない。
- `model` が変わると Sigma を `kill()` して作り直すが、直前のカメラ状態（`x, y, ratio, angle`）を `captureCameraState` で取り、新しい Sigma に `restoreCameraState` で戻す（`graph/network-graph-canvas.tsx:239`, `:365`）。
- ドロワーを閉じても座標は変わらない（読み上げで明示）。

### 3.8 件数の上限

| 上限 | 値 | どこで守るか |
|---|---|---|
| 初期の 1-hop | ≤ 24 | 上流 `default_one_hop_limit`（`network_projection.py:35`） |
| 初期の 2-hop（teaser） | ≤ 12 | 上流 `default_teaser_limit`（`:36`） |
| 1 回の展開で増える人 | ≤ 8 | 上流 `expansion_limit`（`:37`、1〜8 に制限 `:64-65`）。クライアントは返ってきた投影をそのまま使い、増えた人数を数えて読み上げるだけ（`network-screen.tsx:471-488`） |
| 表示の目安（soft） | 60 | 上流 `soft_visible_limit`（`:38`）。クライアントは `visibleCount >= 60` で通知（`network-screen.tsx:633`）。上流の `meta.softLimitExceeded` は使わない |
| 表示の上限（hard） | 80 | 上流 `hard_visible_limit`（`:39`）。クライアントには判定が無い。検索での追加（`search-projection.ts`）は上流を通らないので、80 を超えうる（§8） |
| 経路（teaser ごと） | ≤ 3 | 上流 `max_paths_per_teaser`（`:40`）。クライアントは先頭の 1 本だけ使う |

### 3.9 検索結果の投影への追加（`search-projection.ts`）

- 既に見えている人: 投影は変えず、その人を錨にする（`:16-18`）。
- `connectionType === "NONE"`: 投影は変えない（グラフ上の関係を作らない）。錨は経路のうち見えている最後の人、無ければ focal（`:20-28`）。
- `DIRECT`（hop 1）/ `TWO_HOP`（hop 2、`isPotential: true`）: ノードを足す。`relevance` は 0.45 固定、`clusterId` は `organization:{orgId}`（無ければ `organization:unassigned`）、`shortRole = person.role`（`:30-51`）。
- `TWO_HOP` のときだけ、錨からその人へ `POTENTIAL_PATH` のエッジ（MUTED・DOTTED・MUTED）を 1 本足す（`:52-64`）。`DIRECT` のときはエッジを足さない。
- クラスタが無ければ「{組織名}」（無ければ「所属未設定」）で新しく作り、あれば人数を +1。`meta.oneHopCount` / `twoHopCount` / `visibleNodeCount` を +1（`:65-96`）。`totalNetworkSize` は変えない。

---

## 4. シーケンス

### 4.1 ネットワークを開く → 展開する → ドロワーを開く

```mermaid
sequenceDiagram
    actor U as 利用者
    participant NS as NetworkScreen
    participant NR as NetworkReady
    participant GC as NetworkGraphCanvas (Sigma)
    participant DR as PersonDetailDrawer
    participant BFF as Next.js /api
    participant API as FastAPI

    U->>NS: /network を開く
    NS->>BFF: GET /api/network （Query ["current-network"]）
    BFF->>API: GET /api/v1/me/network
    API-->>BFF: GraphProjection（1-hop≤24, 2-hop≤12）
    BFF-->>NS: 200
    NS->>NR: projection
    NR->>NR: calculateDeterministicLayout（180回, 決定的）
    NR->>GC: model = buildNetworkGraph(projection, TWO_HOP, positions)
    GC->>GC: Sigma 生成, canvas-layers, 写真SVG

    U->>GC: ノードをクリック
    GC->>NR: onSelectPerson(id)
    NR->>NR: selectPerson（フォーカス元を保存, 読み上げ）
    NR->>DR: personId（key=personId）
    DR->>BFF: GET /api/people/{id} （["person-detail", id]）
    BFF->>API: GET /api/v1/people/{id}（双方同意なら閲覧を記録）
    API-->>DR: PersonDetail
    DR->>NR: onDetail(detail) → 経路を強調
    NR->>GC: emphasizedPathPersonIds → refresh

    U->>DR: 「この人からつながりを広げる」
    DR->>DR: activeTab = "expand"
    DR->>NR: onExpand()
    NR->>BFF: POST /api/network/expand {expandedFromPersonIds, selectedPersonId}
    BFF->>API: POST /api/v1/me/network/expand（増加≤8, 表示≤80）
    API-->>NR: 新しい GraphProjection
    NR->>NR: calculateExpandedLayout（既存座標はそのまま）
    NR->>NR: setProjection, hopMode=TWO_HOP, 読み上げ「{n}人のつながりを追加しました…」
    NR->>GC: 新しい model（カメラ状態を引き継いで Sigma を再生成）
    DR-->>U: 「この人から展開済み」（ボタン disabled）
```

### 4.2 接点を記録する

```mermaid
sequenceDiagram
    actor U as 利用者
    participant DR as PersonDetailDrawer
    participant AF as AnalogInteractionForm
    participant NR as NetworkReady
    participant QC as QueryClient
    participant BFF as Next.js /api
    participant API as FastAPI

    U->>DR: 「接点を記録」
    DR->>AF: capturing=true（見出しへフォーカス）
    AF->>BFF: GET /api/people/search?limit=8&q= （空でも実行）
    BFF-->>AF: 候補
    U->>AF: 同席者を選ぶ（相手を含め最大5人）, 種類, 長さ, 日時（30日前〜現在）
    U->>AF: 「この接点を保存」
    AF->>AF: 検証（種類・長さ・日時）。不正なら送らずエラー表示
    AF->>BFF: POST /api/interactions {clientRequestId, type, durationBucket, occurredAt, otherPersonIds, contextTag?, businessContextRef?}
    BFF->>API: POST /api/v1/interactions
    alt 失敗
        API-->>AF: エラー
        AF-->>U: 「保存できませんでした。入力内容を保ったまま…」（同じ clientRequestId で再送可）
    else 成功
        API-->>AF: InteractionCaptureResult
        loop 選んだ人ごと
            AF->>QC: refetchQueries(["person-detail", id], exact)
        end
        AF->>DR: onCaptured() → finishCapture
        DR->>NR: onInteractionCaptured() → refreshAfterInteractionCapture
        NR->>BFF: GET /api/network
        BFF-->>NR: 投影（既定の投影。展開の結果は含まれない）
        NR->>NR: calculateExpandedLayout（既存座標を保持）, setProjection
        NR->>QC: setQueryData(["current-network"], projection)
        DR-->>U: 本文に戻る。role=status「{氏名}との接点を保存しました。」
    end
```

### 4.3 おすすめへの応答（外す）

```mermaid
sequenceDiagram
    actor U as 利用者
    participant RS as RecommendationStudio / ConnectPanel
    participant QC as QueryClient
    participant BFF as Next.js /api
    participant API as FastAPI

    RS->>BFF: GET /api/recommendations?limit={1..6} （["studio-recommendations", limit]）
    RS->>BFF: GET /api/recommendations/investment?limit&skill （["studio-investment", limit, skill]）
    BFF->>API: GET /api/v1/me/recommendations[?type=investment]
    API-->>RS: items（区画ごとに category で分ける）
    U->>RS: 「あとで」/「見送り」/「不要」
    RS->>RS: そのカードのボタンを disabled（busyId）
    RS->>BFF: POST /api/recommendations/feedback {subjectPersonId, category, reasonCode, feedbackType, clientRequestId}
    BFF->>API: POST /api/v1/me/recommendations/feedback
    API-->>RS: 200（冷却期間: SNOOZED 60日, DISMISSED 28日, NOT_RELEVANT 90日）
    RS->>QC: invalidate ["studio-recommendations"], ["studio-investment"], ["recommendations"]
    QC->>BFF: 再取得
    RS-->>U: role=status「{氏名}さんを、一覧から外しました。{days} 日間は、この一覧に出ません。」
    Note over RS: ホームの ReconnectCard は CONTACTED/SNOOZED/DISMISSED を送り、["recommendations"] だけを invalidate。文言は出さない
```

---

## 5. 定数一覧

| 定数 | 値 | 引用 |
|---|---|---|
| `SHOWN_ACTIONS`（Work Hub の次の行動） | 5 | `features/home/work-hub.tsx:42` |
| ホームの各推薦区画の件数 | 3（`slice(0, 3)`） | `features/home/home-screen.tsx:424`, `:489`, `:520`, `:603` |
| 最近の動きの件数 | 5 | `home-screen.tsx:740` |
| 「以前、深い関係でした」の閾値 | `historicalDepth >= 0.7` | `home-screen.tsx:125` |
| 間隔バッジを出し始める日数 | 30 日 | `home-screen.tsx:100` |
| `DISMISS_DAYS`（気づき・次の行動の見送り） | 30 日 | `lib/insight-dismissals.ts:8` |
| 見送りの最大件数 / id の最大長 | 50 / 100 文字 | `lib/insight-dismissals.ts:10-11` |
| `DEFAULT_LIMIT` / `MIN_LIMIT` / `MAX_LIMIT`（おすすめの件数） | 3 / 1 / 6 | `lib/recommendation-limit.ts:6-8` |
| おすすめの冷却日数（画面の表示） | あとで 60、見送り 28、不要 90 | `features/recommendations/recommendation-studio.tsx:43-47` |
| ホームのフィードバックの title の日数 | 連絡済み 28、後で 60、今はいい 28 | `lib/i18n/translations.ts:140-151` |
| 人検索（ネットワーク）の件数 / 遅延 / staleTime | 8 / 180ms / 30 秒 | `lib/api/people.ts:41`, `features/network/people-search.tsx:25`, `:33` |
| 人検索（接点記録）の staleTime | 10 秒 | `features/network/analog-interaction-form.tsx:105` |
| メンバーを探すの件数 | 30 | `lib/api/people.ts:54` |
| `MAX_OTHER_PERSONS`（接点の同席者、相手を含む） | 5 | `analog-interaction-form.tsx:45` |
| 接点の日時の範囲 | フォームを開いた時刻の 30 日前〜現在 | `analog-interaction-form.tsx:108-113`, `:136-140` |
| 案件・目標メモの最大長 | 200 文字 | `analog-interaction-form.tsx:365` |
| ネットワーク読込が遅いときの案内 | 10 秒 | `features/network/network-screen.tsx:50` |
| 大きなネットワークの通知 | 60 人以上 | `network-screen.tsx:633` |
| 検索選択後のフォーカス移動の遅延 | 60ms | `network-screen.tsx:508-511` |
| ステータス別のクラスタ上位 | 5 | `network-screen.tsx:303` |
| ノードの大きさ | focal 17、潜在 7、他 8.5〜12.0 | `graph/semantic-values.ts:60-68` |
| 選択・ホバー時の拡大率 | 選択 1.28、ホバー・経路 1.16 | `graph/network-graph-canvas.tsx:219-221` |
| エッジの太さ | 0.8 / 1.1 / 1.8 / 2.7 | `graph/semantic-values.ts:34-41` |
| エッジの不透明度 | 0.18 / 0.28 / 0.46 / 0.7 | `graph/semantic-values.ts:43-50` |
| 破線・点線 | `[7, 6]` / `[2, 7]` | `graph/semantic-values.ts:52-58` |
| 選択外のエッジの減衰 / 経路のエッジ | ×0.14 / 不透明度 0.92・太さ +1.15 | `graph/canvas-layers.ts:143-147` |
| 決定的レイアウトの回数 / 最終半径 | 180 / 8.5 | `graph/deterministic-layout.ts:9`, `:182` |
| 追加レイアウトの回数 / 押し出し距離 | 56 / 0.72 | `graph/expanded-layout.ts:57`, `:75` |
| カメラ比 | 0.24〜3.2 | `graph/network-graph-canvas.tsx:187-188` |
| ズーム | factor 1.35、180ms | `graph/camera-controller.ts:74-77` |
| 全体表示・中心へ・人へ | 280ms・280ms（ratio≤0.82）・260ms（ratio≤0.78） | `graph/camera-controller.ts:40-70` |
| ラベルを省く幅 | コンテナ 640px 未満 | `graph/network-graph-canvas.tsx:211` |
| 検索で足すノードの relevance | 0.45 | `graph/search-projection.ts:47` |
| ネットワーク状況の閾値 | 充実度・双方向性 0.7/0.4、多様性 0.6/0.3 | `features/network-health/network-health-view.tsx:13-29` |
| スキル候補の表示件数 | 12 | `features/scout/scout-view.tsx:145`, `features/settings/settings-view.tsx:276` |
| ドロップダウンを閉じる遅延 | 150ms | `scout-view.tsx:126`, `settings-view.tsx:260` |
| 関係を深めるのスキル表示数 | 4 | `features/connect/connect-view.tsx:60` |
| 人物ページのタイムライン件数 | 8 | `app/people/[personId]/page.tsx:296` |
| 上流: 1-hop / teaser / 展開 / soft / hard / 経路 | 24 / 12 / 8 / 60 / 80 / 3 | `services/api/app/domain/network_projection.py:35-40` |
| 上流: 再接触の目安 | 60 日 | `services/api/app/domain/metrics_definitions.py:31` |

### 5.1 色（直書きの 16 進数。トークンではない）

| 用途 | 値 | 引用 |
|---|---|---|
| focal ノード | `#b49cff` | `graph/semantic-values.ts:18` |
| 潜在ノード | `#8292ad` | `:19` |
| クラスタ 6 色 | `#67d7c4, #7aa7ff, #f1b86b, #f08fba, #9c8df2, #8dd17e` | `:9-16` |
| エッジ（状態別） | CLOSE `#c084fc`、ACTIVE `#4ade80`、WEAK `#fb923c`、DORMANT `#94a3b8`、NEW `#60a5fa`、RECONNECTED `#34d399`、既定 `#9fb1ce`、潜在 `#91a0b9` | `:70-86`, `features/network/network-screen.tsx:124` |
| 選択・経路 / ホバー / 薄く | `#b59cff` / `#c0aeff` / `#344054` | `graph/network-graph-canvas.tsx:201-207` |
| ラベル / 吹き出しの文字 | `#eef3ff` / `#1a2035` | `:142`, `:174` |
| 遅延の案内文 | `#f87171` | `network-screen.tsx:67` |
| 休眠の件数（ネットワーク状況） | `#d97706` | `app/globals.css:5153-5155` |

### 5.2 CSS トークン（本章の画面で使うもの）

`app/globals.css:2-18`（明るい面）と `:28-44`（暗い面。`.person-drawer`、`.network-notice`、`.graph-hover-summary` など `:25-27` のセレクタに適用）で定義: `--canvas`、`--canvas-deep`、`--surface`、`--surface-raised`、`--surface-soft`、`--border`、`--border-strong`、`--text`、`--text-soft`、`--muted`、`--accent`、`--accent-bright`、`--mint`、`--mint-text`、`--danger`、`--shadow`。例: 部門別の分布の棒 `--accent-bright`（`globals.css:2471-2472`）、期限超過のピル `--danger`（`work-hub.css:258-261`）、おすすめの理由タグ `--border-strong` / `--text-soft`（`recommendations.css:117-120`）、ネットワーク状況のアクセント `--accent`、再接触 `--danger`（`globals.css:5150-5158`）。

---

## 6. 状態管理の一覧

### 6.1 TanStack Query のキー

| キー | 関数 | staleTime | 使う画面 |
|---|---|---|---|
| `["me"]` | `fetchMe` | 5 分 | ホーム、設定 |
| `["recommendations"]` | `fetchRecommendations()` | 既定 | ホーム（invalidate: ホームのフィードバック、おすすめの応答、設定のスキル追加・削除） |
| `["recommendations-investment"]` | `fetchInvestmentRecommendations()` | 5 分 | ホーム |
| `["home-feed"]` | `fetchHomeFeed` | 既定 | ホーム |
| `["network-ramp"]` | `fetchNetworkRamp` | 既定 | ホーム、Ramp |
| `["network-gaps"]` | `fetchNetworkGaps` | 既定 | ホーム |
| `["action-outcomes"]` | `fetchActionOutcomes` | 10 分 | ホーム |
| `["insights"]` | `fetchInsights` | 5 分 | ホーム |
| `["features","tci"]` / `["features","dfi"]` | `fetchTciFeatures` / `fetchDfiFeatures` | 5 分 | ホーム（Work Hub）、ナビ |
| `["tci-features"]` | `fetchTciFeatures` | Infinity | おすすめ、探せるもの、公開範囲 |
| `["work-hub","tci-projects",actor]` | `fetchTciProjects` | 既定 | ホーム |
| `["work-hub","tci-brief",actor,projectId]` | `fetchTciBrief` | 既定 | ホーム |
| `["work-hub","dfi-requests","role|actor"]` | `fetchRequests` | 既定 | ホーム |
| `["current-network"]` | `fetchNetworkProjection` | 既定 | ネットワーク（接点保存後に `setQueryData`） |
| `["person-detail", personId]` | `fetchPersonDetail` | 既定 | ドロワー（接点保存後に `refetchQueries`） |
| `["person", personId]` | `fetchPersonDetail` | 既定 | 人物ページ |
| `["people-search", q]` | `searchPeople`（limit 8） | 30 秒（ツールバー）／10 秒（接点記録） | ネットワーク |
| `["people-explore", q, skillId, orgId]` | `searchPeopleFiltered`（limit 30） | 30 秒 | メンバーを探す |
| `["network-health"]` | `fetchNetworkHealth` | 2 分 | ネットワーク状況 |
| `["studio-recommendations", limit]` | `fetchRecommendations(limit)` | 0 | おすすめ |
| `["studio-investment", limit, skill]` | `fetchInvestmentRecommendations(limit, skill)` | 0 | おすすめ |
| `["available-skills"]` | `fetchAvailableSkills`（`/api/skills`） | 10 分 | おすすめ、スカウト、設定 |
| `["skills"]` | `fetchSkills`（`/api/skills`） | 10 分 | 関係を深める、メンバーを探す |
| `["scout", skillId]` | `fetchScoutResults` | 60 秒 | スカウト（invalidate: 設定の公開切替・削除） |
| `["business-networking", skillId]` | `fetchBusinessNetworkingCandidates` | 2 分 | 関係を深める |
| `["my-skills"]` | `fetchMySkills` | 既定 | 設定、公開範囲 |
| `["profile-views"]` | `fetchProfileViews` | 5 分 | 設定、公開範囲 |

### 6.2 ブラウザの保存領域

| 領域 | キー | 中身 | 書く所 / 読む所 |
|---|---|---|---|
| localStorage | `nc-reco-limit` | 1〜6 の整数 | おすすめ |
| localStorage | `nc_insight_dismissals` | `{insightId: 時刻(ms)}`、30 日、最大 50 | ホームの気づき |
| localStorage | `nc_next_action_dismissals` | `{actionId: 時刻(ms)}`、30 日 | ホームの Work Hub |
| localStorage | `nc-locale` | `ja` / `en` | 全画面 |
| sessionStorage | `nc_project_skill_names` | スキル名の配列（JSON） | 読む: ホーム、人物ページ。**書く所なし** |
| sessionStorage | `tci-actor` / `dfi-role` / `dfi-actor` | デモ用の識別子 | 読む: Work Hub（書くのは TCI/DFI の画面） |

---

## 7. 試験との対応

### 7.1 単体・結合（`apps/web/tests/`、Vitest + RTL）

| 試験ファイル | 主な確認内容 | 対応する画面・部品 |
|---|---|---|
| `network-screen.test.tsx` | 読込→グラフ、空、部分的なプロフィールと 60 人表示（弱いと言わない）、安全な再試行可能エラー、ホバー→休眠の詳細→Escape、接点記録の検証と取り消し（書かない）、再送で同じ識別子→詳細とネットワークの更新、展開は上流の結果だけ・検索で潜在の人を選ぶ、↓+Enter で選択しフォーカスを戻す、展開失敗の表示と再試行、ドロワーの読込・エラー（`:91-531`） | SC-02, SC-02a, SC-02b, PeopleSearch |
| `graph-foundation.test.ts` | 決定的で入力順に依らない座標、focal 中心、人だけのモデルと上流の表現の写し、2-hop の切替で座標が動かない、同じ組織は近い、60 人の投影と hop 切替での座標保持（`:6-88`） | §3.2, §3.7 |
| `graph-interaction.test.ts` | 展開で新ノードだけを置き既存座標を正確に保つ、検索で最小の潜在経路だけを足す、つながりの無い検索結果に関係を作らない（`:11-74`） | §3.7, §3.9 |
| `camera-controller.test.ts` | ズーム・全体・中心への委譲、カメラ状態の保存と復元（`:8-47`） | §3.6 |
| `interaction-controller.test.ts` | enter/leave/click の委譲と解除（`:4`） | §3.4 |
| `network-dark-areas.test.ts` | 暗い面の文字色とコントラスト 4.5:1、凡例の大きさ、ドロワーの開始位置（`:52-138`） | SC-02 の CSS |
| `network-health-view.test.tsx` | 「数 / 総数」を言葉で、百分率・バー・メーターが無い（`:32-43`） | SC-04 |
| `home-insights.test.tsx` | 理由とリンク、スキル設定への誘導、誰が見るか、空なら何も出さない、失敗でも何も出さない、判断・予測・順位の言葉が無い、クリックで何も送らない、`insightHref`（`:58-165`） | SC-01 気づき |
| `insight-dismissals.test.tsx` | 30 日、id と時刻だけ、50 件、壊れたデータ、保存できなくても消える、サーバに送らない（`:72-228`） | SC-01 気づき |
| `next-action-dismissals.test.ts` | 別のキー、同じ日数、戻す、失敗しても例外にしない（`:31-86`） | SC-01 Work Hub |
| `work-hub.test.tsx` | 無効時の各カード、ミッションと出典、期限順の次の行動、判断の件数と注記、必読と未確認の件数、「情報未確認」、案件なし、何も待っていない、案件切替、1 つの失敗が他を巻き込まない、見送りと戻す、点数・順位・バーが無い、一部読込中（`:80-488`） | SC-01 Work Hub |
| `work-hub-model.test.ts` | `decisionActions` / `readingActions` / `orderActions` / `decisionCounts` / `blockLines`（`:16-213`） | `work-hub-model.ts` |
| `recommendation-studio.test.tsx` | 種類を混ぜない、理由と根拠・点数や役割なし、外す文言と日数、投資区画も外せる、件数 3 と選択、ブラウザ保存、成長・貢献は未実装、仕事は TCI 有効時だけ、1 区画の失敗と再試行、空の文、スキルで第 3 区画だけ絞る、第 3 区画の並びは順位でない（`:96-302`） | SC-06 |
| `recommendation-limit.test.ts` | 既定 3、保存と読み戻し、範囲外の無視、保存不可時（`:15-48`） | SC-06 |
| `recommendations-proxy.test.ts` | limit 1〜6 だけ渡す、他のパラメータを渡さない、investment と skill の制限（`:35-93`） | SC-06 の BFF |
| `settings-profile-view-sharing.test.tsx` | 既定オフ、オフ前の注意文、オン→閲覧者→オフ、失敗時（`:62-103`） | SC-10 |
| `privacy-view.test.tsx` | 4 つの事実、未同意から始まる、押したときだけ同意、取り消しの確認と取りやめ、TCI 行の条件、無いものの明示、行ごとの失敗、点数・順位・百分率なし（`:61-188`） | SC-11 |
| `discovery-categories.test.tsx` | 人と公開スキルは可能・他は未実装、TCI 有効時の資産リンク、公開範囲だけで人気順なし、スカウトへのリンク（`:25-62`） | SC-09 |
| `explore-organization-filter.test.tsx` | 本部で開く・解除・無し・該当なし（`:40-89`） | SC-09 |
| `people-page.test.tsx` | `organizationId` の受け渡し（正しい id、複数なら先頭、無し）（`:21-30`） | `app/people/page.tsx` |
| `locale-context.test.tsx` | 言語の保存と、`useProjectSkillNames` の読み取り（`:30-85`） | 共通、ホーム、人物ページ |

試験が無い部品: `features/scout/scout-view.tsx`、`features/connect/connect-view.tsx`、`features/ramp/network-ramp-view.tsx`、`app/people/[personId]/page.tsx`（人物ページ本体）、`features/settings/settings-view.tsx` のスキル操作、`features/home/home-screen.tsx` の推薦区画（単体試験としては無い。E2E の vs003 が一部を見る）、`features/home/recommendation-card.tsx`（未使用）。

### 7.2 E2E（`tests/e2e/`、Playwright）

| spec | 試験 | 対応 |
|---|---|---|
| `smoke.spec.ts` | My Network の土台（`:12`）、P001 が P018 を思い出し P067 に作り話の履歴なしで届く（`:28`）、ネットワーク失敗は安全で再試行可能（`:89`）、60 人の部分投影（`/api/network` を差し替え、「60人を表示。全体92人」、通知、8 秒以内、1-hop で 25 人・通知が消える、拡大ボタンのフォーカス）（`:127-165`）、接点記録の検証・取り消し・フォーカス復帰・390px 幅（`:167`）、API の health（`:207`） | SC-02, SC-02a, SC-02b |
| `vs003.spec.ts` | ホームの見出しとナビ（`:19`）、RECONNECT 区画（`:31`）、DISCOVER 区画（`:44`）、最近の動き（`:56`）、インサイトカード（`:86`）、RECONNECT カードで `/network?focus=` に移る（URL だけを確認。`:95-104`）、P001 は `/ramp` から `/` へ戻される（`:110`）、新入社員は `/ramp` を見られる（`:117`）、P001 にはホームの Ramp 区画が無い（`:159`）、接点記録で未入力でも候補が出る（`:175`）、相手は外せない（`:198`）、同席者の追加（`:217`）、5 人の上限（`:241`） | SC-01, SC-05, SC-02b |
| `v7-screens.spec.ts` | おすすめの 3 種類と電話幅（`:26`）、閲覧の相互表示の同意と取り消し（`:50`）、ネットワーク状況は言葉で・バーや百分率なし（`:81`）、最初の 30 日の計画（TCI。本章外。`:92`）、電話幅でドロワーが帯と上部バーの下から始まる（`:131`） | SC-06, SC-11, SC-04, SC-02a |
| `capture-writes.spec.ts` | P001 が休眠中の P018 とのコーヒーを再送安全に記録し、RECONNECTED になる（`:10`） | SC-02b（書き込みあり） |
| `shell-smoke.spec.ts` | `/`、`/network`、`/settings`、`/settings/privacy` がナビと見出しで開く（`:7-19`）、ナビのリンク（`:46`）、電話のメニュー（`:59`）、横スクロールしない（`:77`, `:93`） | SC-01, SC-02, SC-10, SC-11 |

---

## 8. コードから読み取れない点・気づいた不整合

直さずに並べる。

1. **`/network?focus={personId}` が効かない。** ホームの再接続・新しい出会い・関係を育てるのカード（`features/home/home-screen.tsx:348-350`）と、関係を深めるの「接点を記録 →」（`features/connect/connect-view.tsx:75-81`）は `focus` を付けて `/network` へ移るが、`NetworkScreen` / `NetworkReady` はクエリを読まない。その人は選ばれず、ドロワーも記録フォームも開かない。E2E（`tests/e2e/vs003.spec.ts:95-104`）は URL だけを確かめている。
2. **ドロワーの 3 つの行動ボタンに処理が無い。** 「メッセージ」「コーヒーに誘う」「紹介を依頼」（`features/network/person-detail-drawer.tsx:451`, `:469`, `:487`）、「すべての履歴を見る」（`:648`）、「すべてを見る（n人）」（`:682`）に `onClick` が無い。押しても何も起きない（紹介パスのボタンは `disabled` と「近日対応予定」で明示しているのと対照的）。
3. **接点の保存後、展開・検索で足した人が消えうる。** `refreshAfterInteractionCapture` は引数なしの `fetchNetworkProjection()`（既定の投影）で置き換える（`features/network/network-screen.tsx:555-566`）。上流の既定の投影に展開の結果が含まれるかはコードから読み取れない（GET `/api/v1/me/network` は引数を持たない）。含まれない場合、展開済みの人が消え、`expandedFromPersonIds` も初期化される。
4. **hard 80 をクライアントは守らない。** 検索結果の追加（`graph/search-projection.ts`）は上流を通らずにノードを足すので、80 人を超えうる。60 人の通知も上流の `meta.softLimitExceeded` ではなく、直書きの `visibleCount >= 60`（`network-screen.tsx:633`）で判定している。
5. **`DIRECT` の検索結果にエッジが付かない。** 検索で見えていない直接のつながりを足すと、ノードだけが置かれ、focal へのエッジは描かれない（`graph/search-projection.ts:52-64` は `TWO_HOP` のときだけエッジを足す）。
6. **凡例のノードの色が、実際のノードの色と合わない。** 凡例の 1-hop は `rgba(120,180,255,0.75)`、2-hop は `rgba(103,215,196,0.45)`（`app/globals.css:2071-2077`）だが、実際の 1-hop はクラスタ色 6 色のどれか、2-hop は `#8292ad`（`graph/semantic-values.ts:9-19`）。focal も凡例 `#b59cff` と実ノード `#b49cff` でわずかに違う。
7. **グラフの色が CSS トークンでなく直書き。** `apps/web/AGENTS.md` は「Use semantic design tokens; do not scatter hard-coded colors.」とするが、`semantic-values.ts`、`network-graph-canvas.tsx`、`network-screen.tsx:67`（`#f87171`）、`:124`（`#91a0b9`）、`globals.css:5154`（`#d97706`）は 16 進数の直書き。
8. **ステータス別(1-hop)の言葉が状態と合っていない。** ACTIVE/CLOSE/NEW を「つながりたい人」、RECONNECTED を「再びつながりたい人」と書く（`network-screen.tsx:355-364`）。既につながっている人を「つながりたい人」と呼んでおり、ホバー要約の言葉（「今もつながっている」等、`:278-285`）とも違う。
9. **部門別の分布に横棒（百分率幅）がある。** `stat-cluster-bar` は最大クラスタを 100% とした幅（`network-screen.tsx:338-345`）。人に付く値ではないが、v7 の「百分率バーを作らない」方針（`docs/redesign-v7/02_screen_map.md:63`）と照らして確認が要る。
10. **ドロワーの状態バッジが英字の内部値。** `relationship.state`（例 `DORMANT`）をそのまま出す（`person-detail-drawer.tsx:426-430`, `:603`）。人物ページは日本語に変換している（`app/people/[personId]/page.tsx:11-18`, `:160-161`）。
11. **ネットワーク状況の平均値を 3 段の言葉で出している。** 「良好／普通／確認中」等（`features/network-health/network-health-view.tsx:13-29`）は本人だけが見るが、UI-04 の不採用（「関係の強さを数値や段階で出さない（HC-R1）」、`02_screen_map.md:57`）と、個々の人ではなく平均である点の整理が、コードからは読み取れない。
12. **`nc_project_skill_names` を書く所が無い。** ホームと人物ページは sessionStorage の案件スキルを読んで強調するが（`lib/browser-storage.ts:30-43`）、書き込むコードはリポジトリ内に無い（試験だけが書く）。旧 `/project`（チーム探し）が書いていた可能性があるが、`/project` は今はリダイレクトだけ。
13. **人物の詳細が 2 つのキャッシュキーを持つ。** ドロワーは `["person-detail", id]`、人物ページは `["person", id]`。接点保存後の再取得はドロワー側だけ（`analog-interaction-form.tsx:123-128`）なので、人物ページは最大 60 秒（既定 staleTime）古い内容を出しうる。
14. **同じデータに 2 つのキー。** `/api/skills` は `["available-skills"]`（`fetchAvailableSkills`）と `["skills"]`（`fetchSkills`）の 2 つ、TCI の機能確認は `["features","tci"]`（5 分、Work Hub・ナビ）と `["tci-features"]`（Infinity、おすすめ・探せるもの・公開範囲）の 2 つで、別々に取得・保持される。
15. **`["people-search", q]` を staleTime の違う 2 か所が共有する。** ツールバーは 30 秒、接点記録は 10 秒（`people-search.tsx:33`, `analog-interaction-form.tsx:105`）。接点記録は空文字でも検索を出す（`enabled: true`）。
16. **閲覧の相互表示をオフにするとき、設定画面は確認しない。** `/settings` のチェックボックスは押した瞬間に PUT し、記録が消える（`features/settings/settings-view.tsx:309-317`）。`/settings/privacy` は確認を挟む（`features/settings/privacy-view.tsx:151-181`）。同じ操作で振る舞いが違う。
17. **キーボードで選べないドロップダウン。** スカウトのスキル候補（`features/scout/scout-view.tsx:146-151`）と設定のスキル追加（`features/settings/settings-view.tsx:277-282`）は `onMouseDown` だけで選ぶ。`apps/web/AGENTS.md` の「Preserve keyboard-accessible non-graph paths for critical selection/search actions」と食い違う。
18. **エラー表示が無い画面がある。** スカウト、関係を深める、メンバーを探すは、取得失敗を表示しない（空の状態と区別できない）。Ramp はエラー時に `null` を返し、AppRail も含めて何も描かない（`features/ramp/network-ramp-view.tsx:62-64`）。ネットワーク状況のエラーは `role="alert"` も再試行も無い（`network-health-view.tsx:60-69`）。どの画面も 401 を区別しない（§0.2）。
19. **ホームの推薦の失敗が、推薦以外も隠す。** `["recommendations"]` が失敗すると、気づき・ギャップ・最近の動き・インサイト・行動の記録・おすすめアクションも出ない（`home-screen.tsx:399-403`）。それらは別の Query で、失敗していない。
20. **理由コードの対応表が画面ごとに違う。** ホームは `COMMON_SKILL` を持つが Ramp は持たない（`home-screen.tsx:24-28`, `network-ramp-view.tsx:12-15`）。おすすめの `REASON_TAG` は生成型の `MUTUAL_CONNECTION`（`lib/api/generated/types.gen.ts:2468`）を持たず「理由あり」になる（`recommendation-studio.tsx:49-56`）。`COMMON_SKILL` は生成型の `RecommendationReasonCode` に無い（Ramp の理由コードは `string[]` で型が別。`lib/api/network-ramp.ts:14`）。
21. **ホームのフィードバックの「×」に名前が無い。** `aria-label` が無く、可視の文字は「×」だけ（`home-screen.tsx:253-261`）。また、送信の成功・失敗を何も表示しない（おすすめ画面は表示する）。
22. **ホームの空の判定に投資推薦が入っていない。** 「現時点では特にご提案できる相手がいません。」は Ramp・再接続・新しい出会いが無いときに出るので、「関係を育てる」区画が出ていても同時に表示される（`home-screen.tsx:680-688`）。
23. **ドロワーのタブの ARIA が不完全。** `role="tab"` を `nav` の下に置き、`tablist` / `tabpanel` / `aria-controls` が無い（`person-detail-drawer.tsx:517-537`）。ドロワーは `role="dialog"` だが `aria-modal` もフォーカストラップも無い。Escape は `window` で受けるので、検索欄で Escape を押してもドロワーが閉じる（`:321-329`）。
24. **関係を深めるの英語文に「ranked」。** 「…ranked in 3 tiers」（`lib/i18n/translations.ts:434`）。日本語は「3段階で表示します」。区分の中の順位付けの有無はコードから読み取れない（上流の順のまま表示）。
25. **`RecommendationCard` が使われていない。** `features/home/recommendation-card.tsx` はどこからも import されない。
26. **`/ramp` がナビに無い。** 入口はホームの「詳細を見る →」とインサイトの「ランプを確認する →」だけ。インサイトのリンクは対象外の人にも出て、押すと `/` に戻される（`home-screen.tsx:826-828`、`network-ramp-view.tsx:33-37`）。
27. **v7 の画面 ID が無い画面。** `/ramp` には対応する UI-xx が無い（UI-12 は TCI の最初の 30 日で、`02_screen_map.md:23` が Ramp は別と書く）。`/network/health` は UI-04 の「現行の中身」に名前があるだけで、独立した ID は無い。
28. **接点記録の同席者チップに id が出ることがある。** 検索語を変えて、追加した人が今の結果に無くなると、チップに person id（UUID）がそのまま出る（`analog-interaction-form.tsx:204-207`）。
29. **人物ページは共通のスキルを出さない。** 共通コンテキストの区画はプロジェクト・コミュニティ・活動・共通のつながりだけで、`commonContext.skills` は案件スキルとの一致にしか使わない（`app/people/[personId]/page.tsx:69-74`, `:234-289`）。ドロワーは「共通のスキル」を出す。
30. **閲覧の記録の契機。** ドロワー・人物ページを開くこと、および接点保存後の `["person-detail", id]` の再取得（同席者全員分）は、上流で閲覧の記録の契機になる（双方同意時だけ、スロットルあり。`services/api/app/api/routes/people.py:150-157`）。接点保存の後処理で、本人が「見た」とは言えない相手の閲覧が記録されうるかは、スロットルの秒数（`_VIEW_THROTTLE_SECONDS`）と合わせて上流側の確認が要る。
