# E. Web フロント（個人ネットワーク側）要求仕様（コードからの逆引き）

対象: `apps/web/` のうち TSTE / DFI / TCI 固有部分を除く部分。表記規則: パスは `apps/web/` 起点。型タグ = [機能][UI][データ][API][制約・不変条件][非機能][エラー処理][アクセシビリティ][プライバシー]。
「ID」は WEB-001 から連番。根拠は `path:line`（行番号は実ファイルの行）。コードから確認できたことだけを記載し、推測は末尾「コードから読み取れない／曖昧な点」に分離した。

---

## 0. 画面インベントリ（route → 目的 → API 呼び出し）

ブラウザは常に同一オリジンの Next.js Route Handler（BFF `app/api/**`）を呼び、BFF が `NETWORK_COMPASS_API_INTERNAL_URL`（既定 `http://127.0.0.1:8000`）の FastAPI `/api/v1/...` へ中継する。

| route | 画面 / 目的 | 呼び出す BFF API（→ 背後の API） |
|---|---|---|
| `/` | ホーム。おすすめ（再接続・新規・育てる）、気づき、ネットワーク更新、ギャップ、行動記録 | GET `/api/people/me`、GET `/api/recommendations`、GET `/api/home-feed`、GET `/api/network-ramp`、GET `/api/network-gaps`、GET `/api/recommendations/investment`、GET `/api/action-outcomes`、GET `/api/insights`、POST `/api/recommendations/feedback` |
| `/network` | My Network。Sigma.js グラフ、検索、1-hop/2-hop 切替、エッジフィルタ、人物詳細ドロワー、接点記録 | GET `/api/network`、POST `/api/network/expand`、GET `/api/people/search`（limit=8）、GET `/api/people/{id}`、POST `/api/interactions` |
| `/network/health` | ネットワーク状況（自分用の参考情報） | GET `/api/network-health` |
| `/people` | メンバーを探す（名前・スキル・本部で絞り込み） | GET `/api/skills`、GET `/api/people/search`（limit=30） |
| `/people/[personId]` | 人物のフルページ（つながりの概要・紹介パス・共通点・直近の接点） | GET `/api/people/{id}` |
| `/connect` | 関係を深める。スキル領域→3 段階の候補 | GET `/api/skills`、GET `/api/business-networking?skillId=` |
| `/ramp` | Network Ramp（新入者向けの最初のつながり）。対象外なら `/` へ | GET `/api/network-ramp` |
| `/scout` | スカウト。公開スキルで検索 | GET `/api/skills`、GET `/api/scout?skillId=` |
| `/settings` | プロフィール設定（スキル登録・公開切替・プロフィール閲覧履歴） | GET `/api/people/me`、GET `/api/me/skills`、GET `/api/skills`、GET `/api/me/profile-views`、POST `/api/me/skills`、PATCH/DELETE `/api/me/skills/{skillId}` |
| `/project` | 廃止。`/tste/scenarios` へ redirect | なし |
| `/api/session/{login,callback,status,logout}` | OIDC サインイン（BFF） | IdP の authorize/token エンドポイント（環境変数） |
| `/api/debug-js`, `/api/debug-js/script` | JS 実行診断用の HTML/JS（開発用） | `/api/network` を fetch（診断ページ内） |
| `/tste/*`, `/dfi`, `/tci` ほか | 範囲外（本書では扱わない） | — |

BFF → 背後 API 対応: action-outcomes→`/api/v1/me/action-outcomes`、business-networking→`/api/v1/me/business-networking-candidates?skill_id=`、collaboration-outcomes→`/api/v1/me/collaboration-outcomes`、home-feed→`/api/v1/me/home-feed`、insights→`/api/v1/me/insights`、interactions→`/api/v1/interactions`、locations→`/api/v1/people/locations`、me→`/api/v1/me`、me/profile-views→`/api/v1/me/profile-views`、me/skills→`/api/v1/me/skills`、network→`/api/v1/me/network`、network/expand→`/api/v1/me/network/expand`、network-gaps→`/api/v1/me/network-gaps`、network-health→`/api/v1/me/network-health`、network-ramp→`/api/v1/me/network-ramp`、people/{id}→`/api/v1/people/{id}`、people/me→`/api/v1/people/me`、people/search→`/api/v1/people/search`、recommendations→`/api/v1/me/recommendations`、recommendations/investment→`/api/v1/me/recommendations?type=investment`、recommendations/feedback→`/api/v1/me/recommendations/feedback`、scout→`/api/v1/scout/search?skillId=`、skills→`/api/v1/skills`。

---

## 1. 共通基盤（レイアウト・プロバイダ・i18n・ブラウザ保存）

- **WEB-001** [UI] ルート `<html>` は `lang="ja"` 固定でなければならない（ロケール切替では変わらない）。 — `app/layout.tsx:16`
- **WEB-002** [UI] ページのメタデータは title「Network Compass」、description「人とのつながりを思い出し、育てるためのNetwork Compass」。`/scout` の title は「スカウト — Network Compass」、`/settings` は「設定 — Network Compass」。 — `app/layout.tsx:7-10`, `app/scout/page.tsx:5-7`, `app/settings/page.tsx:5-7`
- **WEB-003** [エラー処理] JavaScript が無効な場合、画面上部に固定表示の赤い帯「JavaScriptが無効です。ブラウザのJavaScript設定を有効にしてください。」を出さなければならない。 — `app/layout.tsx:18-22`
- **WEB-004** [非機能] サーバ状態は TanStack Query で扱い、既定は `networkMode: "always"`、`refetchOnWindowFocus: false`、`retry: 1`、`staleTime: 60_000`（60 秒）とする。 — `app/providers.tsx:11-20`
- **WEB-005** [機能] 表示言語は ja / en の 2 種で、初期値（サーバ描画・ハイドレーション中・未保存）は ja でなければならない。保存値が `"en"` のときだけ en になる。 — `lib/i18n/locale-context.tsx:20-25`
- **WEB-006** [データ] 言語選択は `localStorage` のキー `nc-locale`（値 `ja`/`en`）に保存する。 — `lib/i18n/locale-context.tsx:23,29-31`
- **WEB-007** [エラー処理] ストレージが使えない（ブロック）場合でも、同一タブ内では言語切替が有効でなければならない（保存失敗は無視）。 — `lib/i18n/locale-context.tsx:24-34`; 意図確認 `tests/locale-context.test.tsx:51`
- **WEB-008** [機能] 左レール下部に言語トグル（表示「JP / EN」）を置き、aria-label は現在 ja なら「Switch to English」、en なら「日本語に切り替え」とする。 — `features/shared/app-rail.tsx:260-273`
- **WEB-009** [データ] セッションストレージのキー `nc_project_skill_names`（JSON 文字列配列）を「案件スキル名」として読み取る。値なし／JSON 不正／配列でない場合は空配列として扱う。 — `lib/browser-storage.ts:30-43`; `tests/locale-context.test.tsx:69-90`
- **WEB-010** [非機能] ブラウザ保存の読み取りはサーバ側では常に null、`storage` イベントを購読して更新し、ストレージ例外（プライバシーモード）は null として扱わなければならない。 — `lib/browser-storage.ts:7-28`
- **WEB-011** [非機能] `next.config` は `output: "standalone"` とし、外部画像は `https://api.dicebear.com` のみ許可する。 — `next.config.ts:3-12`
- **WEB-012** [UI] アバター画像が無い人物はイニシャル（氏名を空白で分割し先頭 2 語の頭文字を大文字化）を表示する。ホーム・レール・接続・スカウト・設定は「先頭 2 語」、人物ドロワー/フルページは「末尾 2 語」を使う。 — `features/home/home-screen.tsx:49-56`, `features/network/person-detail-drawer.tsx:50-57`, `app/people/[personId]/page.tsx:41-49`
- **WEB-013** [アクセシビリティ] 装飾用のアバター・アイコン SVG は `aria-hidden="true"` とする。 — `features/shared/app-rail.tsx:34,43`, `features/home/home-screen.tsx:161,380`
- **WEB-014** [非機能] `prefers-reduced-motion: reduce` のとき、アニメーション/遷移時間を実質ゼロ（0.01ms、反復 1 回）にしなければならない。 — `app/globals.css:5092-5099`

### 1.1 左レール（AppRail、全画面共通）

- **WEB-015** [UI] 左レールにナビゲーション 8 項目を次の順で表示する: ホーム `/`、マイネットワーク `/network`、チーム設計 `/tste/scenarios`、関係を深める `/connect`、メンバーを探す `/people`、スカウト `/scout`、ネットワーク状態 `/network/health`、設定 `/settings`。各ラベルは ja/en の対訳を持つ。 — `features/shared/app-rail.tsx:101-257`, `lib/i18n/translations.ts:4-13`
- **WEB-016** [アクセシビリティ] 現在のページに該当するリンクには `aria-current="page"` を付ける（`/tste` は前方一致、他は完全一致）。 — `features/shared/app-rail.tsx:103,124,138,152,177,191,223,247`
- **WEB-017** [アクセシビリティ] レールは `<aside aria-label="メインナビゲーション">` としなければならない。 — `features/shared/app-rail.tsx:86`
- **WEB-018** [機能] レール下部のユーザー表示は `GET /api/people/me`（staleTime 5 分）の `displayName` と、組織名（無ければ役割）を表示し、未取得時は氏名「—」・イニシャル「ME」とする。aria-label は「{氏名}のプロフィール」（未取得時「プロフィール」）。 — `features/shared/app-rail.tsx:63-67,302-325`, `lib/api/me.ts:14-18`
- **WEB-019** [機能] サインイン用ボタンは、`GET /api/session/status` が `login: true` を返した場合にのみ表示しなければならない。`signedIn: true` ならログアウトボタン、そうでなければログインリンクを表示する。 — `features/shared/app-rail.tsx:275-287`, `lib/api/session.ts:9-23`
- **WEB-020** [エラー処理] セッション状態の取得失敗・非 OK・オブジェクト以外・予期しない応答は「サインインなし（login:false, signedIn:false）」として扱い、`login` が厳密に `true` でない限りボタンを出してはならない。`signedIn` は `login===true && signedIn===true` のときのみ真。 — `lib/api/session.ts:6-22`; `tests/session-status.test.ts:73-100`
- **WEB-021** [機能] ログインリンクの href は `/api/session/login?returnTo={encodeURIComponent(現在の pathname)}`（pathname 無しなら `/`）とし、ログイン後に元のページへ戻れるようにする。 — `features/shared/app-rail.tsx:281-285`
- **WEB-022** [機能] ログアウトは `POST /api/session/logout` を呼び、成功（HTTP ok）のときだけページを `window.location.reload()` で全再読込する。失敗時はページに留まる。 — `features/shared/app-rail.tsx:80-83`, `lib/api/session.ts:25-32`
- **WEB-023** [エラー処理] アドレスの `login_error` が `denied` / `state` / `exchange` のときだけ、レールに `role="alert"` の通知を出す（閉じるボタン付き、aria-label「閉じる」）。未知の値は何も表示しない。メッセージ: denied「ログインが取り消されました。」/ state「ログインを完了できませんでした。もう一度お試しください。」/ exchange「ログインできませんでした。時間をおいて、もう一度お試しください。」。 — `features/shared/app-rail.tsx:24-30,288-300`, `lib/api/session.ts:34-41`, `lib/i18n/translations.ts:16-32`
- **WEB-024** [非機能] ログインエラーはサーバ描画に含めず（サーバでは null）、クライアントでのみアドレスから読み、`popstate` を購読して更新する（ハイドレーション不一致防止）。 — `features/shared/app-rail.tsx:18-30`; `tests/app-rail-session.test.tsx:115`
- **WEB-025** [UI] 画面幅 980px 以下ではレールを 76px 幅のアイコンのみ表示（ブランド文字・ラベル・言語トグル非表示）、640px 以下では上部固定の横並び（高さ 64px、ナビは横スクロール）、ログイン導線はナビの末尾に押し出されないよう先頭側へ寄せる。 — `app/globals.css:4916-4986,4987-5090`

---

## 2. ホーム `/`

### 2.1 画面構造・状態

- **WEB-026** [UI] ホームはヘッダ（kicker「HOME」、見出し、サブタイトル、「プライベート表示 / Private」バッジ）を常に表示する。見出しは ja「おかえりなさい、{姓}さん」（氏名の最初の空白区切り語を「姓」として使用、氏名が無ければ「おかえりなさい」）、en「Welcome back, {displayName}」。サブタイトルは「今週、つながりを育てておきたい人がいます。」。 — `features/home/home-screen.tsx:346-347,364-396`, `lib/i18n/translations.ts:36-42`
- **WEB-027** [UI] おすすめ取得（`/api/recommendations`）が読み込み中の間はローディング状態（`aria-busy="true"`、aria-label「ホームを読み込み中」、文言「つながりを整理しています」）を表示する。 — `features/home/home-screen.tsx:268-286,398-399`
- **WEB-028** [エラー処理] `/api/recommendations` の取得に失敗した場合は `role="alert"` で「読み込みに失敗しました。ページを更新してください。」を表示する。他のクエリ（feed/ramp/gaps/investment/outcomes/insights）の失敗では画面全体のエラーにせず、該当セクションを出さないだけとする。 — `features/home/home-screen.tsx:288-295,314-317,400-401`
- **WEB-029** [UI] どの状態でもページ末尾に「マイネットワークを開く →」（`/network`）の CTA リンクを表示する。 — `features/home/home-screen.tsx:888-890`
- **WEB-030** [UI] ホームのグリッドは 1100px 以下で 2 列、680px 以下で 1 列（ヘッダは縦積み）にする。 — `app/globals.css:4892-4909`
- **WEB-031** [API] ホームは次を並行取得する: `me`(staleTime 5 分)、`recommendations`、`home-feed`、`network-ramp`、`network-gaps`、`recommendations-investment`(staleTime 5 分)、`action-outcomes`(staleTime 10 分)。 — `features/home/home-screen.tsx:308-344`

### 2.2 おすすめセクション

- **WEB-032** [機能] 「まずつながりたい人」（Network Ramp）セクションは、`eligible === true` かつ `recommendations` が 1 件以上のときのみ表示し、最大 3 件、見出し横に「詳細を見る →」（`/ramp`）を置く。各カードは氏名・役割・理由コードのラベルを表示する（写真があれば背景画像、なければイニシャル）。 — `features/home/home-screen.tsx:405-468`
- **WEB-033** [UI] 理由コードの表示ラベルは ORG_PROXIMITY=「同じ組織」/Same org、COMMON_COMMUNITY=「共通コミュニティ」/Shared community、MUTUAL_CONNECTION=「人気コネクター」/Popular connector、COMMON_SKILL=「共通スキル」/Shared skill。未知コードはコード文字列をそのまま表示する。 — `features/home/home-screen.tsx:23-35,457`
- **WEB-034** [機能] 「再びつながりたい人」は `category === "RECONNECT"` の項目のみを最大 3 件表示する。「新しくつながれそうな人」は `category === "DISCOVER"` の項目のみを最大 3 件表示する。「関係を育てておくと良さそうな人」は investment 推薦を最大 3 件表示する。該当が 0 件のセクションは出さない。 — `features/home/home-screen.tsx:353-357,470-677`
- **WEB-035** [機能] 再接続カードには、氏名・「役割 · 組織名」・根拠（「根拠：{reasonText}」）を表示し、根拠が無ければ根拠行を出さない。すべてのおすすめは根拠文（reasonText）を伴って表示されなければならない（AI 設計原則 3）。 — `features/home/home-screen.tsx:171-183`, `lib/i18n/translations.ts:78`
- **WEB-036** [UI] 再接続カードで `historicalDepth >= 0.7` のとき「以前、深い関係でした / Strong past connection」バッジを出す。 — `features/home/home-screen.tsx:126,184-186`
- **WEB-037** [UI] 再接続カードの最終接点が無い場合は「接点の記録なし / No contact recorded」、最終接点から 30 日未満は何も出さず、30 日以上 365 日未満は「約Nヶ月ぶり」（N=日数/30 切り捨て）、365 日以上は「約N年ぶり」を出す（en: `~N months` / `~N years`）。 — `features/home/home-screen.tsx:92-109`
- **WEB-038** [UI] 再接続カード右端の最終接点表示は、7 日未満「N日前」、30 日未満「N週間前」、365 日未満「Nヶ月前」、以降「N年以上前」（en: d ago / wk ago / mo ago / yr+ ago）とする。接点日が無ければ表示しない。 — `features/home/home-screen.tsx:70-90`
- **WEB-039** [機能] 再接続カードで、おすすめ人物の `skillNames` と案件スキル名（WEB-009）が一致するスキルがあれば「案件に関連するスキル」のチップとして強調表示し、一致が無く申告スキルがあれば先頭 3 件を「申告スキル」として表示する。案件スキル名が空のときは一致判定を行わない。 — `features/home/home-screen.tsx:127-133,188-215`
- **WEB-040** [機能] 再接続カードの本体クリック、および「グラフで確認」ボタンは `/network?focus={personId}` へ遷移しなければならない。 — `features/home/home-screen.tsx:155-158,223-229,349-351`
- **WEB-041** [UI] 再接続カードには行動を軽い順に示す「行動の選択肢」領域（aria-label）に「グラフで確認」とヒント「→ メッセージ → 情報交換」を表示する（軽い→中→重の提示順）。 — `features/home/home-screen.tsx:219-231`, `lib/i18n/translations.ts:88-92`
- **WEB-042** [機能] 再接続カードはフィードバック 3 ボタン「連絡済み」「後で」「×」を持ち、それぞれ `POST /api/recommendations/feedback` に `feedbackType` = CONTACTED / SNOOZED / DISMISSED、`subjectPersonId`、`category`、`reasonCode`、`clientRequestId`（`crypto.randomUUID()`、クリックごとに新規）を送らなければならない。 — `features/home/home-screen.tsx:134-151,236-262`, `lib/api/recommendations.ts:48-64`
- **WEB-043** [UI] フィードバックのツールチップ（title）は「連絡済み（28日間非表示）」「後で（60日間非表示）」「今はいい（28日間非表示）」と表示する（実際の非表示期間はサーバ側で決まり、画面は文言のみ）。 — `lib/i18n/translations.ts:96-107`
- **WEB-044** [機能] フィードバック送信中はその 3 ボタンを無効化し、成功時は `recommendations` クエリを無効化して再取得し、対象カードを一覧から消す。失敗時の UI 通知は無い。 — `features/home/home-screen.tsx:134-139,236-262`
- **WEB-045** [UI] 「新しくつながれそうな人」カードは「共通点：{reasonText}」、固定文「まだ接点はありません。気軽に見てみましょう。」、「グラフで確認 →」ボタン（`/network?focus=`）を表示し、関係の強弱を断定する表現を使わない。 — `features/home/home-screen.tsx:519-576`, `lib/i18n/translations.ts:58,79,108-111`
- **WEB-046** [UI] 「関係を育てておくと良さそうな人」カードは、共通スキル（根拠）を最大 3 件、固定文「関係はまだ浅い段階です。」、`reasonText`、「グラフで確認 →」を表示する。 — `features/home/home-screen.tsx:602-675`, `lib/i18n/translations.ts:112-115`
- **WEB-047** [UI] `ramp 非対象` かつ RECONNECT と DISCOVER がともに 0 件のとき、「現時点では特にご提案できる相手がいません。」と「接点を記録することで、より良いご提案ができるようになります。」を表示する。 — `features/home/home-screen.tsx:679-687`
- **WEB-048** [アクセシビリティ] 各セクションは `aria-labelledby` で見出し（h2）と関連付け、リストには aria-label（「RAMPレコメンデーション」「再接続のおすすめ」「新しいつながりのおすすめ」「育てるべき関係のおすすめ」「ネットワーク更新」）を付ける。 — `features/home/home-screen.tsx:406,416-419,471,481-485,502,512-516,585,595-599,724,734-736`
- **WEB-049** [制約・不変条件] ホームのおすすめ・フィードに人物のスコア／順位／関係強度の数値を表示してはならない（Ramp 推薦の `score` フィールドは型にあるが UI では使用しない）。 — `features/home/home-screen.tsx:423-465`, `lib/api/network-ramp.ts:11-16`

### 2.3 ホーム下段

- **WEB-050** [機能] 「ネットワークのギャップ」セクションは `network-gaps` の `gaps` が 1 件以上のときのみ表示し、各項目は `label` を表示、`severity === "HIGH"` の項目には強調クラスと「⚠」（`aria-hidden`）を付ける。 — `features/home/home-screen.tsx:693-721`
- **WEB-051** [機能] 「最近の動き」セクションは `networkUpdates` が 1 件以上のときのみ最大 5 件表示する。各項目は「{氏名}さんと」＋種別バッジ（INTERACTION_RECORDED=「話しました」/Talked、RELATIONSHIP_RECONNECTED=「再接続」/Reconnected、RELATIONSHIP_DORMANT=「久しぶり」/Dormant）＋`label`＋経過時間。末尾に「すべての動きを見る →」（`/network`）。 — `features/home/home-screen.tsx:37-47,723-790`
- **WEB-052** [UI] 「最近の動き」の経過時間は 1 時間未満「今 / just now」、24 時間未満「N時間前」、30 日未満「N日前」、以降「Nヶ月前」。 — `features/home/home-screen.tsx:58-68`
- **WEB-053** [機能] ネットワークインサイトカードは `home-feed.insight` がある場合に表示し、アクティブ人数・休眠人数と「ランプを確認する →」（`/ramp`）を示す。`role="note"`、aria-label「ネットワークインサイト」。 — `features/home/home-screen.tsx:792-829`, `lib/i18n/translations.ts:135-160`
- **WEB-054** [機能] 「あなたの行動の記録（Value Ledger）」カードは `action-outcomes.contactedCount > 0` のときのみ表示し、「過去{windowDays}日間に連絡した{contactedCount}人のうち、{deepenedCount}人との関係が深まりました。」と「AIは選択肢を提示するだけ — 行動したのはあなた自身です。」の注記を示す。`role="note"`。 — `features/home/home-screen.tsx:831-859`, `lib/i18n/translations.ts:162-174`
- **WEB-055** [制約・不変条件] 行動記録カードは本人の行動結果（連絡した人数と関係が深まった人数）のみを表し、比率（deepenedRatio）や他者比較を表示してはならない。 — `features/home/home-screen.tsx:840-856`, `lib/api/action-outcomes.ts:1-6`
- **WEB-056** [UI] 「おすすめアクション」セクションは常に固定の 3 項目（コレーグに声をかけてみる／スキルを公開してみる／プロフィールを充実させる、各 en 対訳つき）を表示する。これらはリンクでもボタンでもない静的リストである。 — `lib/i18n/translations.ts:177-208`, `features/home/home-screen.tsx:861-883`
- **WEB-057** [UI] 「気づき」セクション（`InsightsSection`）は「おすすめ」ブロックの直後、下段グリッドの前に配置する。 — `features/home/home-screen.tsx:690`

---

## 3. 気づき（Insights）とブラウザ内の非表示記憶

- **WEB-058** [API] 気づきは `GET /api/insights`（staleTime 5 分）のみで取得し、読み取り以外の通信（閲覧記録・クリック記録・非表示の送信）を一切行ってはならない。 — `features/home/insights-section.tsx:18-28`; `tests/home-insights.test.tsx:123-150`
- **WEB-059** [プライバシー] 気づきは本人にのみ表示され、閲覧もリンクの追従も記録されない旨を設計上の前提とする（コンポーネントコメント）。サーバ提供の `notice` 文（例: 「…あなた以外には表示されず、評価や配置には使われません。見たことも、記録しません。」）をそのまま表示する。 — `features/home/insights-section.tsx:16-19,45`
- **WEB-060** [エラー処理] 気づきの取得中・取得失敗・0 件・全件非表示のとき、セクション全体（見出し・注記を含む）を描画せず、エラー表示もしてはならない。 — `features/home/insights-section.tsx:29,34`; `tests/home-insights.test.tsx:97-121`
- **WEB-061** [UI] 気づきセクションは h2「気づき / Insights」、`notice` 文、固定の説明文「『今は表示しない』を選ぶと、このブラウザにだけ印が残ります。{30}日たつと消え、まだ当てはまるときは、また表示されます。」を表示する。 — `features/home/insights-section.tsx:36-50`
- **WEB-062** [UI] 各気づきカードは h3 見出し（headline）、「なぜ表示されているか: {basis}」（根拠の常時表示）、行動リンク「{action.label} →」（リンク先がある場合のみ）、「今は表示しない」ボタンを含む。 — `features/home/insights-section.tsx:55-80`
- **WEB-063** [制約・不変条件] 気づきの行動リンク先は次の 2 種に限定しなければならない: `kind=PEOPLE_SEARCH` かつ `organizationId` あり → `/people?organizationId={encodeURIComponent(id)}`、`kind=SETTINGS_SKILLS` → `/settings#skills-heading`。それ以外（未知の kind、organizationId の無い PEOPLE_SEARCH）はリンクを出さない。 — `lib/api/insights.ts:20-27`; `tests/home-insights.test.tsx:152-174`
- **WEB-064** [プライバシー] 「今は表示しない」は `localStorage` のキー `nc_insight_dismissals` に `{ [insightId]: 設定時刻のエポックms }` の形で保存し、人物・ページなどの情報は保存せず、サーバへ何も送ってはならない。 — `lib/insight-dismissals.ts:7,76-83`; `tests/insight-dismissals.test.tsx:88,228`
- **WEB-065** [制約・不変条件] 非表示の有効期間は 30 日（`DISMISS_DAYS = 30`）とし、経過後は印を無効として扱い、気づきが引き続き該当すれば再表示されなければならない。時刻が未来（age < 0）の印も無効とする。 — `lib/insight-dismissals.ts:8,46-53`; `tests/insight-dismissals.test.tsx:72-86,193`
- **WEB-066** [制約・不変条件] 非表示エントリは最大 50 件（新しい順）、`insightId` は 100 文字以内でなければならない。空 ID・100 文字超は記憶せず `false` を返す。書込み時に期限切れエントリを同時に除去する。 — `lib/insight-dismissals.ts:9-10,76-82`; `tests/insight-dismissals.test.tsx:97-146`
- **WEB-067** [エラー処理] 保存値が壊れている（JSON 不正・配列・非数値・100 文字超 ID）場合は「非表示なし」として扱い、ストレージがブロックされていても例外にしてはならない（`dismissInsight` は false を返す）。 — `lib/insight-dismissals.ts:15-44,56-68,84-87`
- **WEB-068** [機能] 「今は表示しない」押下時は、カードを即座に画面から除去しなければならない。ブラウザが保存を拒否した場合に備え、コンポーネント内状態（setAside）にも保持し、同一表示中は再出現させない。 — `features/home/insights-section.tsx:22-23,69-77`; `tests/insight-dismissals.test.tsx:165,216`
- **WEB-069** [アクセシビリティ] 非表示ボタンの aria-label は「{headline}を今は表示しない」とする。 — `features/home/insights-section.tsx:70`
- **WEB-070** [制約・不変条件] 気づきの文言に、孤立・離職・リスク・スコア・順位・ランキング・相性・不足・足りない・遅れ・「⚠」といった評価・予測・順位づけの語を使ってはならない（テストで正規表現により検査）。 — `tests/home-insights.test.tsx:131-141`
- **WEB-071** [制約・不変条件] 気づきの根拠文は、つながりが少ないことを本人の評価に結びつけず、公開設定は本人の判断であり不利益がないことを明示する内容でなければならない（サーバ供給文の受入基準）。 — `tests/home-insights.test.tsx:21-39`（意図確認）

---

## 4. My Network `/network`

### 4.1 画面状態

- **WEB-072** [UI] 画面ヘッダは kicker「PERSONAL NETWORK」、h1「My Network」、「人とのつながりを、思い出しやすい形で。」、「プライベート表示」ステータスを表示する。 — `features/network/network-screen.tsx:696-706`
- **WEB-073** [API] 初期データは `GET /api/network`（クエリキー `current-network`）から取得する。 — `features/network/network-screen.tsx:687-690`, `lib/api/network.ts:13-28`
- **WEB-074** [UI] 取得中は `aria-busy="true"`・aria-label「ネットワークを読み込み中」で、「つながりを整理しています」「あなたのネットワークを安全に読み込んでいます」を表示する。10 秒を超えて読み込み中の場合は、バックエンド（port 8000）の起動確認と `/api/network` の確認を促す赤字の注記に切り替える。 — `features/network/network-screen.tsx:47-76`
- **WEB-075** [エラー処理] 取得失敗時は `role="alert"` で「ネットワークを表示できませんでした」「接続を確認して、もう一度お試しください。」と「再読み込み」ボタン（再取得）を表示し、レスポンスの詳細は表示してはならない。 — `features/network/network-screen.tsx:78-89,707-710`; `tests/network-screen.test.tsx:148`
- **WEB-076** [UI] 自分以外のノードが 0 人のときは「あなたのNetworkはここから始まります」「表示できるつながりが増えると、ここに人との関係が広がります。」と「更新する」ボタン（再取得）の空状態を表示する。弱い・少ないなど否定的な表現を使わない。 — `features/network/network-screen.tsx:91-102,711-716`; `tests/network-screen.test.tsx:115`
- **WEB-077** [UI] 自分以外のノードが 1 人以上のとき、グラフ画面（NetworkReady）を表示する。 — `features/network/network-screen.tsx:717-722`

### 4.2 ツールバー・表示範囲・件数

- **WEB-078** [機能] 表示範囲を「1-hop」/「2-hopまで」のトグル（`role="group"`、aria-label「表示するつながりの範囲」、各 `aria-pressed`）で切り替えられなければならない。初期値は 2-hop まで。1-hop では `hop <= 1` のノードのみ描画し、ノード位置は動かしてはならない。 — `features/network/network-screen.tsx:381,559-578`, `features/network/graph/build-network-graph.ts:37-39`; `tests/graph-foundation.test.ts:42`
- **WEB-079** [UI] ツールバーに表示人数「{n}人を表示 / 全体{totalNetworkSize}人」を示し、`aria-live="polite"`、aria-label「{n}人を表示。全体{N}人」とする。 — `features/network/network-screen.tsx:579-592`
- **WEB-080** [UI] 表示ノード数が 60 以上のとき、`role="status"` で「{n}人を表示しています。必要に応じて1-hop表示で見通しを整えられます。」を表示する（ソフト上限 60 の周知。ハード上限 80 のクライアント側強制は無い）。 — `features/network/network-screen.tsx:616-621`; `tests/network-screen.test.tsx:124`
- **WEB-081** [UI] 自分以外で `shortRole === null` のノードが 1 人でもあるとき、`role="status"` で「一部のプロフィール情報は限定的です。分かっている事実だけを表示しています。」を表示する（欠損を関係が弱い証拠として扱わない）。 — `features/network/network-screen.tsx:509-515,611-615`
- **WEB-082** [UI] キャンバス下部に「ドラッグで移動 ・ スクロールで拡大縮小」のヒントを表示する（640px 以下では非表示）。 — `features/network/network-screen.tsx:629-632`, `app/globals.css:4987-5090`

### 4.3 検索（キーボード経路）

- **WEB-083** [機能] 人物検索は入力を 180ms デバウンスし、トリム後 1 文字以上のとき `GET /api/people/search?limit=8&q=...` を呼ぶ（staleTime 30 秒）。 — `features/network/people-search.tsx:24-34`, `lib/api/people.ts:37-46`
- **WEB-084** [アクセシビリティ] 検索は ARIA combobox（`role="combobox"`、`aria-autocomplete="list"`、`aria-controls`、`aria-expanded`、`aria-activedescendant`）とし、結果は `role="listbox"` / `role="option"`（`aria-selected`）とする。ラベルは「人を検索」、プレースホルダ「名前・役割・スキルで検索」。 — `features/network/people-search.tsx:51-92,106-117`, `lib/i18n/translations.ts:419-439`
- **WEB-085** [アクセシビリティ] 検索はキーボードのみで操作できなければならない: ArrowDown/ArrowUp で候補移動（範囲内にクランプ）、Enter で選択、Escape で候補を閉じる。選択後は入力欄にフォーカスを戻す。グラフ（canvas）上の選択に依存しない非グラフ経路として機能する。 — `features/network/people-search.tsx:44-49,69-85`; `tests/network-screen.test.tsx:428`
- **WEB-086** [UI] 検索結果の各行は「氏名」「役割 · 組織名」（どちらも無ければ「プロフィール情報は限定的です」）と `relationshipLabel` を表示する。検索中はスピナー（aria-label「検索中」）、エラー時は `role="alert"`「検索できませんでした。もう一度お試しください。」、0 件は「一致する人が見つかりませんでした。」を表示する。 — `features/network/people-search.tsx:92-130`
- **WEB-087** [機能] 検索結果を選択すると、その人が未表示なら最小限の投影（ノード・必要なら点線の潜在パス）をグラフに追加し、2-hop 表示に切り替え、人物詳細を開き、60ms 後にその人へカメラを寄せなければならない。 — `features/network/network-screen.tsx:475-497`
- **WEB-088** [制約・不変条件] 検索結果がすでにグラフに存在する場合は投影を変更しない。`connectionType === "NONE"` の結果は投影を変更せず、関係があるように見せるノード/エッジを追加してはならない。 — `features/network/graph/search-projection.ts:16-18,26-28`; `tests/graph-interaction.test.ts:74`
- **WEB-089** [機能] 未表示の検索結果をグラフへ加える際は、ノードを `relevance: 0.45`、DIRECT なら hop=1（実線扱い）、それ以外は hop=2 かつ `isPotential=true` とし、TWO_HOP かつアンカーが本人でないときのみ「POTENTIAL_PATH・DOTTED・MUTED 幅・MUTED 透過」のエッジをアンカー（接続経路の末尾から見て最初に画面にいる人、無ければ本人）→対象で追加する。クラスタは `organization:{orgId}`（組織なしは `organization:unassigned`、ラベル「所属未設定」）に加え、各カウント（oneHop/twoHop/visibleNodeCount、クラスタ人数）を +1 する。 — `features/network/graph/search-projection.ts:20-88`; `tests/graph-interaction.test.ts:43`

### 4.4 グラフ描画（Sigma.js / Graphology）

- **WEB-090** [制約・不変条件] グラフは Person ↔ Person の無向マルチグラフ（Graphology `multi:true, type:"undirected"`）として構築し、ノードは人物のみとする。組織はクラスタの背景領域としてのみ描画し、ノードにしてはならない。 — `features/network/graph/build-network-graph.ts:41-45`; `tests/graph-foundation.test.ts:25`
- **WEB-091** [UI] ノードサイズは関係の現在の重要度（relevance）で決め、本人=17、潜在（2-hop）=7、それ以外=`8.5 + clamp(relevance,0,1) × 3.5` とし、役職・職位でサイズを決めてはならない。 — `features/network/graph/semantic-values.ts:60-68`
- **WEB-092** [UI] ノード色は、本人=`#b49cff`、潜在ノード=`#8292ad`、その他は所属クラスタ ID の安定ハッシュ（FNV-1a）で 6 色パレットから決める。 — `features/network/graph/semantic-values.ts:9-19,21-32`, `build-network-graph.ts:52-56`
- **WEB-093** [UI] ノードラベルは本人を「あなた」、他者は氏名とする。zIndex は本人=3、1-hop=2、2-hop=1。 — `features/network/graph/build-network-graph.ts:66,74`
- **WEB-094** [UI] エッジの太さは関係の強さ（width: MUTED=0.8、THIN=1.1、MEDIUM=1.8、THICK=2.7）、不透明度は現在の活性（MUTED=0.18、LOW=0.28、MEDIUM=0.46、HIGH=0.7）、線種は SOLID=実線、DASHED=[7,6]、DOTTED=[2,7]（丸端）で描き、休眠は破線・低不透明、潜在/2-hop は点線・ミュートで表す（値はサーバ供給）。 — `features/network/graph/semantic-values.ts:34-58`, `canvas-layers.ts:147-148`
- **WEB-095** [UI] エッジ色は関係状態別に CLOSE=`#c084fc`、ACTIVE=`#4ade80`、WEAK=`#fb923c`、DORMANT=`#94a3b8`、NEW=`#60a5fa`、RECONNECTED=`#34d399`（不透明度 0.9）、POTENTIAL_PATH=`#91a0b9`（0.72）とする。状態不明は `#9fb1ce`。 — `features/network/graph/semantic-values.ts:70-86`
- **WEB-096** [UI] エッジは Sigma 標準描画を使わず（`hidden:true`）、専用 canvas レイヤー「semantic-edges」へ描画し、組織領域「organization-regions」をエッジの下に描く。両レイヤーは `pointer-events:none`。 — `features/network/graph/build-network-graph.ts:97`, `canvas-layers.ts:162-168`
- **WEB-097** [UI] 組織領域は 2 人以上いるクラスタのみ、放射グラデーションの楕円（半径=min(280, 広がり+58)）として淡く描き、クラスタ名（不明時「所属未設定」）を表示する。 — `features/network/graph/canvas-layers.ts:67,81-111`
- **WEB-098** [UI] 選択中の人がいるとき、選択ノードに接続しないエッジの不透明度を 0.14 倍に落とし、強調経路のエッジは `#b59cff`・不透明度 0.92・線幅 +1.15 で描く。 — `features/network/graph/canvas-layers.ts:142-147`
- **WEB-099** [UI] ノードのホバー時は色 `#c0aeff`・サイズ×1.16、選択時は色 `#b59cff`・サイズ×1.28、選択に無関係なノードは `#344054` へ減光する。強調経路上の人は選択色・×1.16。 — `features/network/graph/network-graph-canvas.tsx:185-221`
- **WEB-100** [UI] 640px 未満の幅では、本人・1-hop・ホバー・選択以外のノードのラベルを非表示にする。ラベル密度 0.6、最小描画サイズ 3、移動中はラベルを隠す。 — `features/network/graph/network-graph-canvas.tsx:141,177-181,206-214`
- **WEB-101** [UI] 顔写真（avatarUrl）がある人は、canvas の CORS 汚染を避けるため SVG オーバーレイ（`aria-hidden`、`pointer-events:none`）で円形クリップして重ね、非選択時は枠 1.5・不透明 0.8、選択に無関係な人は不透明度 0.18、本人は白の太枠 2.5 とする。 — `features/network/graph/network-graph-canvas.tsx:241-343`
- **WEB-102** [制約・不変条件] ユーザの心的地図を保つため、座標は決定的でなければならない: 同一入力は入力順に依存せず同一座標（ノードは personId 順で処理）、本人は常に (0,0)、180 回の反復の力学計算後、最大半径が 8.5 になるよう拡縮する。 — `features/network/graph/deterministic-layout.ts:9,70,164-168,182`; `tests/graph-foundation.test.ts:6`
- **WEB-103** [制約・不変条件] クリック・展開・検索追加・接点記録後の更新で全体の再レイアウトをしてはならない。既存ノードの座標は完全に維持し、新規ノードのみ選択ノード周辺（半径 `1.05 + 0.16×順位`、56 回の緩和）へ配置する。保存座標が全ノード分そろっている場合のみ再利用する。 — `features/network/graph/expanded-layout.ts:24-36,57`, `build-network-graph.ts:28-36`; `tests/graph-interaction.test.ts:11`
- **WEB-104** [UI] 同一組織の人は互いに近く、組織間は離すクラスタ引力を持つ（2-hop 同士の最小距離 0.42、それ以外 0.56）。 — `features/network/graph/deterministic-layout.ts:28-37,119-123`; `tests/graph-foundation.test.ts:60`
- **WEB-105** [UI] カメラは回転不可、パン・ズーム可、倍率は 0.24〜3.2 に制限し、描画余白（stagePadding）は 48 とする。 — `features/network/graph/network-graph-canvas.tsx:137-139,183-184,224`
- **WEB-106** [機能] カメラ操作として「拡大」「縮小」「全体を表示」「自分を中心に」のボタンを `role="group"`（aria-label「グラフ表示操作」）で提供する。拡大/縮小は係数 1.35・180ms、全体表示はリセットアニメ 280ms、自分を中心には角度 0・倍率 min(現在,0.82)・280ms、人物フォーカスは倍率 min(現在,0.78)・260ms。 — `features/network/network-screen.tsx:216-261`, `features/network/graph/camera-controller.ts:31-78`
- **WEB-107** [機能] 描画の再生成（グラフモデル変更）時にもカメラ状態を保持・復元しなければならない。 — `features/network/graph/network-graph-canvas.tsx:235,358`
- **WEB-108** [アクセシビリティ] キャンバスは `role="img"`、`tabIndex=0`、aria-label「あなたを中心とした人のつながりのグラフ。ドラッグで移動、ホイールで拡大縮小できます。」を持つ。さらにスクリーンリーダー向けに「あなたを含む{n}人を表示しています。1-hopは{x}人、2-hopは{y}人です。」を `sr-only` で出す。 — `features/network/graph/network-graph-canvas.tsx:368-377`, `features/network/network-screen.tsx:677-681`
- **WEB-109** [機能] キャンバス上のクリックは `clickNode` で人物選択、`enterNode`/`leaveNode` でホバー設定にする。本人ノードはクリックしても詳細を開かない。 — `features/network/graph/interaction-controller.ts:22-29`, `network-screen.tsx:420`
- **WEB-110** [UI] ホバー中の人には `aria-live="polite"` のサマリを出す: 「あなたのつながり」（2-hop は「2-hop先の人」）、氏名、役割（無ければ「役割情報は限定的です」）、関係状態の平易な文（ACTIVE=今もつながっている、CLOSE=近いつながり、DORMANT=久しぶりのつながり、NEW=新しいつながり、RECONNECTED=再びつながった、WEAK=ときどき思い出すつながり、状態なし=つながり方を確認できます）＋「・クリックで詳細」。 — `features/network/network-screen.tsx:263-270,359-373,623-627`
- **WEB-111** [制約・不変条件] グラフ表示用の関係状態文言に「弱い関係」を使ってはならない（WEAK は「ときどき思い出すつながり」「薄いつながり」）。 — `features/network/network-screen.tsx:269`; `tests/network-screen.test.tsx:124-146`

### 4.5 凡例・エッジフィルタ・統計

- **WEB-112** [機能] 凡例パネル（人物未選択時のみ表示）で、エッジカテゴリ 7 種（近いつながり CLOSE、活発なつながり ACTIVE、薄いつながり WEAK、休眠中 DORMANT、新しい NEW、再会 RECONNECTED、潜在パス POTENTIAL_PATH）をボタンで個別に表示/非表示に切り替えられる（`aria-pressed`、初期は全表示）。フィルタはレイアウトを変えない。 — `features/network/network-screen.tsx:104-157,514-524,654-659`, `graph/network-graph-canvas.tsx:89-105`
- **WEB-113** [UI] 凡例にノード種別（あなた／1-hop（直接のつながり）／2-hop（潜在的なつながり）／部署・組織）と、ヒント「クリックでエッジを表示/非表示」を表示し、「表示の見かた」見出しと sr-only の「関係性の凡例」を持つ。 — `features/network/network-screen.tsx:130-180`
- **WEB-114** [UI] 「所属のまとまり」パネルに、各クラスタの色見本・名称・人数を一覧し、「色のにじみは所属を示します。境界ではありません。」の注記を表示する。 — `features/network/network-screen.tsx:185-214`
- **WEB-115** [プライバシー] 凡例側パネルに「あなただけのネットワーク／関係性の表示は他の人には見えません」を常に表示する。 — `features/network/network-screen.tsx:660-669`
- **WEB-116** [UI] 画面下部に統計 3 カード（ネットワークの概要: 総ネットワーク／1-hop／2-hop の人数、部門別の分布(1-hop): 人数上位 5 クラスタの棒グラフ、ステータス別(1-hop): 「つながりたい人」=ACTIVE/CLOSE/NEW、「再びつながりたい人」=RECONNECTED、「久しぶりのつながり」=DORMANT/WEAK）を表示する。 — `features/network/network-screen.tsx:272-357,673`
- **WEB-117** [制約・不変条件] 統計は本人自身のネットワークの件数表示に限り、人物間の順位づけ・スコア表示・他者との比較を含めてはならない（HC-R4）。 — `features/network/network-screen.tsx:272-357`（実装上スコア表示なし）

### 4.6 展開（Expand）

- **WEB-118** [機能] 人物詳細から「この人からつながりを広げる」を実行すると `POST /api/network/expand` に `{ expandedFromPersonIds: meta.expandedFromPersonIds ?? [], selectedPersonId }` を送り、返却された投影で置換する。既存座標を維持して新規のみ配置し、2-hop 表示に切り替える。 — `features/network/network-screen.tsx:443-473`, `lib/api/network.ts:30-51`
- **WEB-119** [UI] 展開後は新規ノード数が 1 以上なら「{n}人のつながりを追加しました。既存の位置は維持されています。」、0 なら「この人から追加できる新しいつながりはありませんでした。」をライブリージョンで告知する。失敗時は「つながりを広げられませんでした。もう一度お試しください。」と告知する。 — `features/network/network-screen.tsx:449-471`
- **WEB-120** [制約・不変条件] 1 回の展開で追加されるノード数（≤8）、初期投影（1-hop≤24、2-hop≤12）、可視上限（ソフト 60／ハード 80）はサーバ側で制御し、フロントは返却された件数をそのまま表示する（フロントに上限強制のロジックは無い）。 — `features/network/network-screen.tsx:455-456`; `tests/network-screen.test.tsx:362`
- **WEB-121** [機能] すでに展開済みの人（`expandedFromPersonIds` に含まれる）からは再展開できず、ボタンは無効化され「この人から展開済み」/「展開済み」と表示しなければならない。展開中も無効（「つながりを広げています…」/「広げています…」）。 — `features/network/network-screen.tsx:506-508`, `features/network/person-detail-drawer.tsx:633-645,666-678`

### 4.7 フォーカス・告知

- **WEB-122** [アクセシビリティ] 人物を選択して詳細ドロワーを開く際、開く直前のフォーカス要素（body 以外）を記憶し、ドロワーを閉じたときそこへフォーカスを戻す（要素が消えていればキャンバスへ）。 — `features/network/network-screen.tsx:418-437,526-536`
- **WEB-123** [アクセシビリティ] 操作結果はライブリージョン（`aria-live="polite"`、sr-only）で告知する: 「{氏名}の詳細を開きました」、「詳細を閉じました。グラフの位置は変わっていません。」、「接点を保存し、選択中の人物とネットワークを更新しました。既存の位置は維持されています。」。 — `features/network/network-screen.tsx:432-434,529,550-552,674-676`
- **WEB-124** [機能] 人物詳細で取得した最短経路（`connectionPaths[0]`）上の人物をグラフ上で強調する。ドロワーを閉じる／切り替えると強調を解除する。 — `features/network/network-screen.tsx:439-441,526-528`, `features/network/person-detail-drawer.tsx:234-237`

---

## 5. 人物詳細ドロワー（`/network` 内）

- **WEB-125** [UI] ドロワーは `role="dialog"` の `<aside>`、`tabIndex=-1`。詳細取得後は `aria-labelledby="person-detail-title"`、取得前は aria-label「人物詳細」。人物が変わるたびにドロワー自体へフォーカスを移す。 — `features/network/person-detail-drawer.tsx:286-293,230-232`
- **WEB-126** [API] 詳細は `GET /api/people/{personId}`（`person-detail` キー）で取得する。 — `features/network/person-detail-drawer.tsx:225-228`, `lib/api/people.ts:27-35`
- **WEB-127** [UI] 取得中は `aria-busy`「この人とのつながりを読み込んでいます」、失敗時は `role="alert"` で「詳細を表示できませんでした／接続を確認して、もう一度お試しください。」と「再読み込み」ボタンを表示する。 — `features/network/person-detail-drawer.tsx:304-319`
- **WEB-128** [アクセシビリティ] 「詳細を閉じる」ボタン（aria-label、×）と Escape キーでドロワーを閉じられなければならない。ただし接点記録フォーム表示中の Escape はフォームのキャンセル（詳細へ戻る）だけを行う。 — `features/network/person-detail-drawer.tsx:245-253,295-302`; `tests/network-screen.test.tsx:162`
- **WEB-129** [UI] ヘッダにアバター（aria-label「{氏名}のプロフィール画像」/「プロフィール画像なし」）、氏名（h2）、役割、組織名、関係ラベルバッジ、関係状態バッジ、「フルページで見る →」（`/people/{id}`）を表示する。 — `features/network/person-detail-drawer.tsx:59-77,332-356`
- **WEB-130** [UI] ヘッダ下に共通コンテキストのストリップ（メンタリング中バッジ、プロジェクト/コミュニティ/活動。1 件ならその名前、2 件以上なら「プロジェクト N件」等）を表示する。 — `features/network/person-detail-drawer.tsx:136-201,359-364`
- **WEB-131** [UI] アクションボタン「メッセージ」「コーヒーに誘う」「紹介を依頼」を表示するが、現状いずれもクリック時の処理を持たない（見た目のみ）。 — `features/network/person-detail-drawer.tsx:367-387`
- **WEB-132** [UI] タブ（`role="tab"`、`aria-selected`）は「概要」「つながりの履歴」「共通点」「つながりを広げる」の 4 つ、初期は「概要」。 — `features/network/person-detail-drawer.tsx:27,390-410`
- **WEB-133** [UI] 「概要」タブは、最終コンタクト（日付と「（約Nヶ月前）」。無ければ「記録なし」）、つながりの経路（経路が 2 人以上のとき、氏名を矢印で連結。氏名不明は「つながりのある人」）、関係性ステータス、関係性のメモ（あれば）、タイムライン（無ければ 2-hop なら「まだ直接話した記録はありません。」、それ以外「確認できる履歴はまだ多くありません。」）、共通のつながり（人数と先頭 3 人のアバター）、共通のプロジェクト/コミュニティ/アクティビティ/スキルを表示する。 — `features/network/person-detail-drawer.tsx:413-569`
- **WEB-134** [UI] 相対時間は 30 日=1 ヶ月換算で、1 ヶ月未満「最近」、12 ヶ月未満「約Nヶ月前」、以降「約N年Mヶ月前/約N年前」。日付は `ja-JP` の「年 月(短) 日」形式。 — `features/network/person-detail-drawer.tsx:29-48`
- **WEB-135** [UI] 2-hop 先の人（`connectionType === "TWO_HOP"` かつ経路が 3 人以上）には「紹介パス」セクションに「{仲介者}さんを通じてつながれます」を表示する。「{仲介者}さんに紹介を依頼する」ボタンは無効化（title「近日対応予定」）されなければならない。 — `features/network/person-detail-drawer.tsx:276-282,451-461`
- **WEB-136** [UI] 「つながりの履歴」タブは「関係の記憶」として全タイムラインを日付・タイトル・文脈名で表示し、無ければ「記録された履歴はありません。」を表示する。 — `features/network/person-detail-drawer.tsx:573-597`
- **WEB-137** [UI] 「共通点」タブは共通のつながり（氏名と役割）、プロジェクト、コミュニティ、アクティビティ、スキルを表示する。 — `features/network/person-detail-drawer.tsx:600-620`
- **WEB-138** [UI] 「つながりを広げる」タブは説明文、展開失敗時の `role="alert"`、展開ボタンを表示する。下部の常時表示ボタンから展開した場合は、進行・失敗・再試行がこのタブに現れるよう自動でこのタブへ切り替える。 — `features/network/person-detail-drawer.tsx:219-224,623-647`
- **WEB-139** [機能] 下部の常時表示ボタン「接点を記録」で接点記録フォームに切り替える。記録後は完了メッセージ「{氏名}との接点を保存しました。」を `role="status"`（sr-only）で告知する。 — `features/network/person-detail-drawer.tsx:255-262,650-665,683-685`
- **WEB-140** [UI] 関係状態バッジ・関係性ステータスにはサーバ供給の状態コード（例 CLOSE/DORMANT）をそのまま表示する（フルページのような日本語ラベル変換は無い）。 — `features/network/person-detail-drawer.tsx:346-350,466-471`
- **WEB-141** [UI] 「すべての履歴を見る」「すべてを見る（N人）」ボタンは表示されるが、現状クリック時の処理を持たない。 — `features/network/person-detail-drawer.tsx:508-510,541-544`

---

## 6. 接点記録フォーム（Analog Interaction、ドロワー内）

- **WEB-142** [機能] フォームは「どんな接点でしたか？」（種類）、「どのくらい話しましたか？」（時間）、「この接点の文脈は？（任意）」、案件・目標メモ（任意）、「いつの接点ですか？」（日時）、参加者選択で構成され、送信は `POST /api/interactions` とする。 — `features/network/analog-interaction-form.tsx:164-400`, `lib/api/interactions.ts:13-34`
- **WEB-143** [機能] 接点の種類は必須で、選択肢は OFFICE_CHAT「オフィスで会話」、COFFEE「コーヒー」、LUNCH「ランチ」、DINNER「ディナー」、COMMUNITY「コミュニティ」、ACTIVITY「アクティビティ」、MENTORING_SESSION「メンタリング」、OTHER「その他」の 8 種（ラジオ）。 — `features/network/analog-interaction-form.tsx:25-34,125,273-293`
- **WEB-144** [機能] 時間の長さは必須で、SHORT「少し」、MEDIUM「しっかり」、LONG「長く」の 3 種（ラジオ）。 — `features/network/analog-interaction-form.tsx:36-43,126,300-320`
- **WEB-145** [機能] 文脈タグは任意で、social「社交（ゴルフ・食事・社内イベントなど）」、business「業務（案件相談・業務連絡など）」、project「プロジェクト（チームや案件の文脈での接点）」のいずれか。同じ選択肢を再クリックすると未選択に戻る。 — `features/network/analog-interaction-form.tsx:47-51,323-348`
- **WEB-146** [制約・不変条件] 案件・目標メモは任意・最大 200 文字（`maxLength=200`）、トリム後に空なら送信しない。注記「記録した接点をどの案件・目標に紐づけるか（自分だけに見えます）」を表示する。 — `features/network/analog-interaction-form.tsx:350-362,157`
- **WEB-147** [制約・不変条件] 日時は必須で、フォームを開いた時点から 30 日前〜現在までの範囲でなければならない（`datetime-local` の min/max も設定）。範囲外・不正は「30日前から現在までの日時を指定してください。」と表示して送信を止める。初期値は現在時刻（注記「現在時刻を入れています。必要なときだけ変更できます。」）。送信値は ISO（UTC）に変換する。 — `features/network/analog-interaction-form.tsx:81-105,127-133,151-153,364-384`
- **WEB-148** [エラー処理] 未入力の必須項目は送信時（`submitted` 後）に、種類「接点の種類を選んでください。」、時間「時間の長さを選んでください。」を表示し、`aria-invalid`/`aria-describedby` で関連付ける。ブラウザ標準検証は `noValidate` で無効化している。 — `features/network/analog-interaction-form.tsx:125-126,177,269-321`
- **WEB-149** [制約・不変条件] 一度の記録に含められる人数は最大 5 名（記録対象の本人（アンカー）を含む。表示「{n} 名選択中（最大 5 名）」）。上限に達したら未選択の検索結果のチェックボックスを無効化する。アンカー人物は選択解除できない。 — `features/network/analog-interaction-form.tsx:45,135-142,161,182-184,234-235`
- **WEB-150** [機能] 追加参加者は検索入力（`GET /api/people/search?limit=8&q=`）から複数選択でき、選択済みはチップ（「{氏名} ×」、aria-label「{氏名}を削除」）で削除できる。検索 0 件は「見つかりませんでした。」。 — `features/network/analog-interaction-form.tsx:93-98,193-266`
- **WEB-151** [API] 送信内容は `clientRequestId`（フォームを開いたとき 1 回だけ `crypto.randomUUID()` で生成）、`type`、`durationBucket`、`occurredAt`、`otherPersonIds`（アンカー+追加参加者）、任意の `contextTag`/`businessContextRef`とする。失敗後の再送でも同じ `clientRequestId` を使い、重複登録を防げなければならない。 — `features/network/analog-interaction-form.tsx:78,150-158`; `tests/network-screen.test.tsx:262`
- **WEB-152** [エラー処理] 送信失敗時は `role="alert"`「保存できませんでした。入力内容を保ったまま、もう一度お試しください。」を表示し、入力を保持する（サーバ内部情報は表示しない）。送信中は全入力を無効化し、ボタンは「保存しています…」になる。 — `features/network/analog-interaction-form.tsx:386-399`
- **WEB-153** [機能] 送信成功時は、選択した全員の `person-detail` を再取得し、続いてネットワーク投影（`GET /api/network`）を再取得して座標を維持したまま更新、フォームを閉じて詳細へ戻る。 — `features/network/analog-interaction-form.tsx:111-123`, `features/network/network-screen.tsx:538-553`
- **WEB-154** [アクセシビリティ] フォームを開くと見出し「接点を記録」（h2）にフォーカスし、「詳細へ戻る」で破棄できる。キャンセル時は「接点を記録」ボタンへフォーカスを戻す。ログ上は種類・時間・日時など事実のみで、感情・評価の入力欄を持たない。 — `features/network/analog-interaction-form.tsx:107-109,166-175`, `features/network/person-detail-drawer.tsx:239-243`
- **WEB-155** [プライバシー] 接点記録に Teams/メール本文・音声・位置情報などの取り込みや入力欄は無く、本人が手入力した事実のみを送る（AGENTS.md の Privacy invariants に適合）。 — `features/network/analog-interaction-form.tsx:22-34,47-51`

---

## 7. 人物フルページ `/people/[personId]`

- **WEB-156** [API] `GET /api/people/{personId}`（キー `person`）で詳細を取得する。 — `app/people/[personId]/page.tsx:58-61`
- **WEB-157** [UI] 取得中「読み込み中…」、失敗時 `role="alert"`「プロフィールの読み込みに失敗しました。」と「ネットワークに戻る」リンク。常時ページ上部に「← ネットワークに戻る」（`/network`）を表示する。 — `app/people/[personId]/page.tsx:86-106`
- **WEB-158** [UI] ヒーローは氏名（h1）、役割、組織名、所在地、関係ラベルバッジ、関係状態バッジ（NEW/CLOSE/ACTIVE/WEAK/DORMANT/RECONNECTED を「新しいつながり/深いつながり/アクティブ/薄いつながり/休眠中/再接続」へ日本語化）を表示する。 — `app/people/[personId]/page.tsx:11-18,125-149`
- **WEB-159** [機能] 案件スキル名（WEB-009）と共通スキルが一致する場合のみ「案件関連スキル」チップ（aria-label「案件に関連するスキル」）を表示する。 — `app/people/[personId]/page.tsx:65-70,150-157`
- **WEB-160** [UI] 「つながりの概要」に 最後の接点（「最近」「約Nヶ月前」…、無ければ「—」）、つながり開始（日付）、既知の期間（日数/30 切り捨ての「Nヶ月以上」、値があるときのみ）、メモ（あれば）を表示する。 — `app/people/[personId]/page.tsx:162-188`
- **WEB-161** [UI] 2-hop の場合のみ「紹介パス」を出し、仲介者名（共通つながりから経路の 2 番目の人物を探し、見つからなければ「共通のつながり」）を表示する。紹介依頼ボタンは無効（title「近日対応予定」）。 — `app/people/[personId]/page.tsx:72-80,191-201`
- **WEB-162** [UI] 「共通のつながり」セクションは、プロジェクト/コミュニティ/活動/共通のつながりのいずれかがあるときのみ表示する。「最近の接点」は最大 8 件を日付・タイトル・文脈名で表示する。 — `app/people/[personId]/page.tsx:204-276`

---

## 8. 関係を深める `/connect`

- **WEB-163** [UI] ヘッダは kicker「CONNECT」、見出し「関係を深めたい人を探す」、説明「スキル領域を選ぶと、接点を作るべき人を3段階で表示します。」。 — `features/connect/connect-view.tsx:155-159`, `lib/i18n/translations.ts:361-371`
- **WEB-164** [機能] スキル領域をセレクトボックス（ラベル付き、既定「— スキルを選択してください —」）で選ぶ。選択肢は `GET /api/skills`（staleTime 10 分）。選択すると `GET /api/business-networking?skillId=` で候補を取得する（staleTime 2 分）。 — `features/connect/connect-view.tsx:125-136,161-178`
- **WEB-165** [UI] 未選択のときは「スキルを選ぶと、関係を深めたい人が表示されます。」、取得中は `aria-busy`「候補を探しています…」、結果ヘッダは `aria-live="polite"` で「「{skill}」で N 人が見つかりました」（en: Found N people for "…"）、0 件は「条件に合う候補が見つかりませんでした。」。 — `features/connect/connect-view.tsx:138-146,180-200`
- **WEB-166** [機能] 候補は 3 段階で表示する: direct「直接声をかけられる（すでに信頼関係があります。）」、intro「紹介経由でつながれる（共通のつながりから紹介してもらえる可能性があります。）」、nurture「今から育てたい関係（スキルが合致しています。今のうちに接点を作っておきましょう。）」。0 件の段階は表示しない。 — `features/connect/connect-view.tsx:203-226`, `lib/i18n/translations.ts:392-415`
- **WEB-167** [UI] 候補カードは氏名、「役割 · 組織名」（役割がある場合）、スキル最大 4 件、理由文（reasonText）、「プロフィールを見る」（`/people/{id}`）、「接点を記録 →」（`/network?focus={id}`）を表示する。 — `features/connect/connect-view.tsx:25-79`
- **WEB-168** [制約・不変条件] 3 段階は優先順位・良否の序列ではなく接触方法の違いとして提示し、人物に点数・順位を付けてはならない。 — `features/connect/connect-view.tsx:203-226`（スコア表示なし）、`lib/api/business-networking.ts:3-12`
- **WEB-169** [API] `/api/business-networking` は `skillId` が無い場合に 422 `{detail:"skillId is required"}` を返す。 — `app/api/business-networking/route.ts:7-10`

---

## 9. メンバーを探す `/people`

- **WEB-170** [機能] 名前の検索入力（`type="search"`、ラベル「名前で検索」、プレースホルダ「名前を入力…」）とスキル絞り込み（既定「すべてのスキル」）で `GET /api/people/search?limit=30&q=&skillId=&organizationId=` を呼ぶ。入力は `useDeferredValue` で遅延させ、結果は 30 秒キャッシュ。 — `features/explore/explore-view.tsx:19-49,64-98`, `lib/api/people.ts:48-61`
- **WEB-171** [制約・不変条件] `organizationId` クエリは UUID 形式（8-4-4-4-12 の 16 進、大文字小文字不問）のときのみ受け付け、それ以外は無視（絞り込みなし）。配列で複数渡された場合は先頭のみ使う。 — `app/people/page.tsx:3-18`; `tests/people-page.test.tsx:20-45`
- **WEB-172** [UI] 本部絞り込み中は「本部で絞り込み中」チップ（結果から得た組織名、取得不能なら「選んだ本部」）を出し、×ボタン（aria-label「本部の絞り込みを解除」）で解除できる。 — `features/explore/explore-view.tsx:52-53,102-117`; `tests/explore-organization-filter.test.tsx:55`
- **WEB-173** [UI] 結果件数を `aria-live="polite"` で「N 件」（検索中は「検索中…」）と表示する。結果は人物名と役割のカード（`/people/{id}`）のグリッド。 — `features/explore/explore-view.tsx:120-143`
- **WEB-174** [UI] 0 件のとき、条件がある場合「条件に合うメンバーが見つかりませんでした。」、条件が無い場合「名前やスキルで絞り込んでください。」を表示する。 — `features/explore/explore-view.tsx:144-150`
- **WEB-175** [アクセシビリティ] フィルタ群は `role="search"`、aria-label「メンバー検索フィルター」、結果リストは aria-label「検索結果」とする。 — `features/explore/explore-view.tsx:64-70,126`
- **WEB-176** [制約・不変条件] 探索結果に関係強度・スコア・順位を表示せず、結果は人物名と役割のみとする。 — `features/explore/explore-view.tsx:128-141`

---

## 10. ネットワーク状況 `/network/health`

- **WEB-177** [API] `GET /api/network-health`（staleTime 2 分）を取得する。 — `features/network-health/network-health-view.tsx:35-39`
- **WEB-178** [UI] 取得中は `aria-busy`「ネットワーク状況を集計しています」、失敗時は「データを取得できませんでした。再度お試しください。」を表示する。 — `features/network-health/network-health-view.tsx:58-69`
- **WEB-179** [制約・不変条件] ヘッダに常時、免責「これはあなた自身の状況把握のための参考情報です。接点の多寡がその人の価値を示すものではありません。」を表示しなければならない。 — `features/network-health/network-health-view.tsx:84`, `lib/i18n/translations.ts:453-456`
- **WEB-180** [UI] 指標カードは、総コネクション数、アクティブな関係、深いつながり（CLOSE）、休眠中、浅い繋がり、再接触の目安（60 日以上接点なし・参考）、最近の再活性化（過去 90 日）、アクティブ率（アクティブ÷総数、%表示とプログレスバー）、平均的な関係の充実度、双方向性、接点の多様性の 11 種。 — `features/network-health/network-health-view.tsx:86-198`, `lib/i18n/translations.ts:457-517`
- **WEB-181** [UI] 平均関係の充実度（数値→語）は 0.7 以上「良好」、0.4 以上「普通」、それ未満は「確認中」（「低い」等の否定語を使わない）。双方向性は 0.7 以上「バランス良好」、0.4 以上「普通」、未満「片方向が多め」。接点の多様性は 0.6 以上「デジタル＋対面」、0.3 以上「一部対面あり」、未満「主にデジタル」。 — `features/network-health/network-health-view.tsx:17-33`, `lib/i18n/translations.ts:518-526`
- **WEB-182** [アクセシビリティ] 比率バーは `role="progressbar"` に `aria-valuemin=0`/`aria-valuemax=100`/`aria-valuenow`（%の整数）を付ける。バー幅は値を 1 で頭打ちにする。 — `features/network-health/network-health-view.tsx:71-74,141-147,157-163`
- **WEB-183** [UI] 休眠数が 1 以上のとき警告スタイル、再接触の目安が 1 以上のとき危険スタイル（色クラス）を適用する。 — `features/network-health/network-health-view.tsx:108,124`
- **WEB-184** [制約・不変条件] この画面は本人のみの閲覧を前提とし、管理者・上長・HR 向けに集計値を送ったり、個人間比較を表示したりしてはならない（HC-R1/HC-R4）。 — `lib/api/network-health.ts:1-13`, `lib/i18n/translations.ts:453-456`

---

## 11. Network Ramp `/ramp`

- **WEB-185** [API] `GET /api/network-ramp` を取得する（ホームと同じキー `network-ramp` で共有）。 — `features/ramp/network-ramp-view.tsx:30-33`
- **WEB-186** [機能] `eligible === false` のときは `router.replace("/")` でホームへ戻し、画面は何も描画しない。取得失敗時も何も描画しない（null）。 — `features/ramp/network-ramp-view.tsx:35-39,60-62`
- **WEB-187** [UI] 取得中は `aria-busy`「ネットワークを分析しています」。対象者には kicker「NETWORK RAMP」、見出し「ネットワークを育てましょう」、フェーズラベル（`role="status"`）、インサイト文（`role="note"`）、推薦カード一覧（氏名・役割・理由ラベル。イニシャルのみで写真は出さない）を表示する。 — `features/ramp/network-ramp-view.tsx:41-139`
- **WEB-188** [UI] 推薦が 0 件のときは「現在、ご提案できる相手がいません。」と「接点を記録することで、より良いご提案ができるようになります。」を表示する。 — `features/ramp/network-ramp-view.tsx:133-139`, `lib/i18n/translations.ts:222-229`
- **WEB-189** [UI] Ramp 画面の理由ラベルは ORG_PROXIMITY/COMMON_COMMUNITY/MUTUAL_CONNECTION の 3 種のみ翻訳し、他はコード文字列をそのまま出す。 — `features/ramp/network-ramp-view.tsx:12-22,120`
- **WEB-190** [制約・不変条件] Ramp は新卒・中途の入社形態を前提にせず、フェーズ名は API 提供の `phaseLabel` をそのまま表示する（フロントに入社区分の分岐は無い）。フェーズ値は BELONG/LEARN_CONNECT/EXPAND/ACTIVATE/LAND_CONNECT。 — `lib/api/network-ramp.ts:1-24`, `features/ramp/network-ramp-view.tsx:71-75`

---

## 12. スカウト `/scout`

- **WEB-191** [UI] ヘッダは kicker「SCOUT」、見出し「スキルでメンバーを探す」、説明「公開設定したスキルを持つメンバーを検索できます。スキルの公開は設定ページでオプトインできます。」。 — `features/scout/scout-view.tsx:101-105`, `lib/i18n/translations.ts:233-242`
- **WEB-192** [機能] スキル入力欄は、スキルマスタ（`GET /api/skills`、staleTime 10 分）を部分一致（大文字小文字無視）で絞り込み、最大 12 件の候補（`role="listbox"`）を出す。候補は mousedown で選択する。入力文字列を選択済みスキル名と異なる値に編集すると選択を解除する。 — `features/scout/scout-view.tsx:74-83,109-139`
- **WEB-193** [API] スキルを選ぶと `GET /api/scout?skillId=`（staleTime 60 秒）で、そのスキルを公開しているメンバーを検索する。 — `features/scout/scout-view.tsx:67-72`, `lib/api/scout.ts:30-40`
- **WEB-194** [UI] 検索中「検索中…」、結果は「N人 が「{skill}」を公開中」、0 件は「「{skill}」を公開しているメンバーはまだいません。」、未選択時は「スキルを選択すると、そのスキルを公開中のメンバーが表示されます。」を表示する。 — `features/scout/scout-view.tsx:85-95,143-168`
- **WEB-195** [UI] 結果カードは `/people/{personId}` への通常リンク（`<a>`）で、氏名、「役割 · 組織名」（無ければ「—」）、所在地、公開スキルのチップ（aria-label「公開スキル」）を表示する。公開されていないスキルは表示しない。 — `features/scout/scout-view.tsx:21-51`
- **WEB-196** [プライバシー] スカウトで検索対象になるのは本人が公開（オプトイン）したスキルのみである。 — `lib/i18n/translations.ts:240-241`, `features/scout/scout-view.tsx:21-51`

---

## 13. 設定 `/settings`

- **WEB-197** [UI] ヘッダは kicker「SETTINGS」、h1「プロフィール設定」、「スキルを登録すると、より精度の高いつながりの提案を受けられます。」。 — `features/settings/settings-view.tsx:120-124`, `lib/i18n/translations.ts:270-277`
- **WEB-198** [UI] 「基本情報」に本人のアバター/イニシャル、氏名、「役割 · 組織名」（無ければ「—」）、所在地を表示する（`GET /api/people/me`、読み取り専用）。 — `features/settings/settings-view.tsx:126-153`
- **WEB-199** [機能] 「スキル（自己申告）」は登録済みスキルのチップ一覧（`role="list"`）と、公開/非公開トグル、削除（×）を提供する。0 件は「まだスキルが登録されていません。」。見出しは id `skills-heading`（気づきからのアンカー先）。 — `features/settings/settings-view.tsx:156-203`
- **WEB-200** [機能] 公開トグルは `PATCH /api/me/skills/{skillId}` に `{ is_public: boolean }` を送り、成功時に `my-skills` と `scout` クエリを無効化する。ボタン表示は公開中=「公開」、非公開=「非公開」、aria-label「{スキル名}を非公開にする / を公開する」。スキルの公開は本人の任意のオプトインで、既定値はサーバ側に依存する。 — `features/settings/settings-view.tsx:99-106,178-192`, `lib/api/my-skills.ts:50-61`
- **WEB-201** [機能] スキル削除は `DELETE /api/me/skills/{skillId}`（204 も成功扱い）とし、削除中は削除ボタンを無効化し、成功時に `my-skills`/`recommendations`/`scout` を無効化する。aria-label は「{スキル名}を削除」。 — `features/settings/settings-view.tsx:90-97,193-203`, `lib/api/my-skills.ts:63-66`
- **WEB-202** [機能] スキル追加は、入力で絞り込んだ未登録スキルの候補（最大 12 件、部分一致・大文字小文字無視、登録済みを除外）から選ぶと即座に `POST /api/me/skills` に `{ skill_id }` を送って登録する（確認なし）。成功時に `my-skills`/`recommendations` を無効化して入力を空にし候補を閉じる。追加中は入力欄を無効化する。 — `features/settings/settings-view.tsx:74-88,212-246`, `lib/api/my-skills.ts:40-48`
- **WEB-203** [制約・不変条件] スキルはスキルマスタから選択して登録する方式で、自由入力によるスキル作成は提供しない。 — `features/settings/settings-view.tsx:226-244`
- **WEB-204** [UI] 「プロフィール閲覧履歴」は `GET /api/me/profile-views`（staleTime 5 分）の閲覧者一覧（氏名・「役割 · 組織名」・相対時間）を `/people/{id}` へのリンクで表示し、見出しに「過去N日間」を付ける。説明「あなただけが閲覧できます。同一メンバーの閲覧は最新の1件のみ表示されます。」。0 件は「まだ閲覧履歴がありません。」。 — `features/settings/settings-view.tsx:110-114,251-296`, `lib/i18n/translations.ts:325-340`
- **WEB-205** [UI] 閲覧履歴の相対時間は「今日」「昨日」「N日前」（7 日未満）、「N週間前」（30 日未満）、「Nヶ月前」。 — `features/settings/settings-view.tsx:28-40`
- **WEB-206** [プライバシー] 設定画面末尾（`role="note"`）に「登録したスキルはあなた自身のレコメンド改善にのみ使用されます。公開スキルはスカウト検索に表示されます。管理職・HRへの集計は行われません（HC-R1）。」を常時表示する。 — `features/settings/settings-view.tsx:299-305`, `lib/i18n/translations.ts:341-344`
- **WEB-207** [エラー処理] 設定画面のスキル追加・削除・公開切替の失敗時に、ユーザーへ表示するエラーメッセージは実装されていない（状態は再取得でサーバと同期されるのみ）。 — `features/settings/settings-view.tsx:80-106`

---

## 14. BFF（`app/api/**`）と許可メソッド

- **WEB-208** [API] すべての BFF ルートは `dynamic = "force-dynamic"` とし、背後 API への中継は `cache: "no-store"`、ヘッダ `Accept: application/json`（body がある場合 `Content-Type: application/json`）とする。 — `lib/server/api-proxy.ts:13-20`, 各 `app/api/**/route.ts`
- **WEB-209** [API] 背後 API の URL は環境変数 `NETWORK_COMPASS_API_INTERNAL_URL`（末尾スラッシュ除去、既定 `http://127.0.0.1:8000`）とする。 — `lib/server/api-proxy.ts:3,9-11`
- **WEB-210** [エラー処理] 背後 API に接続できない場合、BFF は HTTP 502 で `{ error: { code: "NETWORK_UNAVAILABLE", message: "Network service is temporarily unavailable.", requestId: "req_<UUID(ハイフン無し)>" } }` を返す。 — `lib/server/api-proxy.ts:29-39`
- **WEB-211** [API] 背後 API の応答は本文をそのまま返し、`content-type: application/json` を付ける。ステータス 204/205/304 のときは本文を持たせない。 — `lib/server/api-proxy.ts:22-28`
- **WEB-212** [API] 許可メソッド（このエリア）: GET のみ=action-outcomes, business-networking, home-feed, insights, locations, me, me/profile-views, network, network-gaps, network-health, network-ramp, people/{id}, people/me, people/search, recommendations, recommendations/investment, scout, skills。POST のみ=collaboration-outcomes, interactions, network/expand, recommendations/feedback。GET+POST=me/skills。PATCH+DELETE=me/skills/{skillId}。POST=session/logout。GET=session/{login,callback,status}。それ以外のメソッドは Next.js 既定により 405 となる（個別ハンドラ無し）。 — 各 `app/api/**/route.ts`
- **WEB-213** [制約・不変条件] `GET /api/people/search` は許可リスト `q, limit, cursor, organizationId, communityId, activityId, skillId` のクエリキーのみを背後 API へ転送し、他のパラメータは破棄する。 — `app/api/people/search/route.ts:5-22`
- **WEB-214** [API] `GET /api/people/{personId}` は personId を `encodeURIComponent` して転送し、`GET /api/business-networking` / `GET /api/scout` は skillId を `encodeURIComponent` して転送する（scout は skillId 無しでも空文字で転送）。 — `app/api/people/[personId]/route.ts:10-12`, `app/api/business-networking/route.ts:11-13`, `app/api/scout/route.ts:8-9`
- **WEB-215** [制約・不変条件] 同一オリジン書込み検査（`Origin` が自サイトまたは `NETWORK_COMPASS_ALLOWED_ORIGINS`（カンマ区切り）に含まれること。GET/HEAD/OPTIONS は対象外。Origin 欠落は拒否し 403 `{error:{code:"ORIGIN_NOT_ALLOWED"}}`）は共通関数 `originRefusal` として存在し、このエリアでは `POST /api/session/logout` にのみ適用されている。他の書込み系 BFF ルート（interactions, network/expand, recommendations/feedback, me/skills 系, collaboration-outcomes）には適用されていない。 — `lib/server/identity-forward.ts:44-56`, `app/api/session/logout/route.ts:9-11`（grep: `originRefusal` の使用箇所）
- **WEB-216** [制約・不変条件] このエリアの BFF（`proxyNetworkCompassApi`）はブラウザからの認証・本人識別ヘッダやセッション Cookie を背後 API へ転送しない（identityHeaders を使うのは TSTE/DFI/TCI のプロキシのみ）。 — `lib/server/api-proxy.ts:5-21`（grep: `identityHeaders` は dfi/tci/tste プロキシのみ）
- **WEB-217** [API] `/api/me/skills/{skillId}` は skillId をエンコードせず背後 URL に連結する。 — `app/api/me/skills/[skillId]/route.ts:11,23`

### 14.1 サインイン / セッション（BFF）

- **WEB-218** [機能] サインイン関連ルート（login/callback）は、いずれかのコンテキスト（tste または dfi）が OIDC モードで、かつ `NETWORK_COMPASS_OIDC_{AUTHORIZE_URL,TOKEN_URL,CLIENT_ID,REDIRECT_URI}` が揃い（`SCOPE` 既定 `openid`、`CLIENT_SECRET` 任意）、URL が許可形式のときのみ有効で、そうでなければ 404 `{error:{code:"LOGIN_NOT_CONFIGURED"}}` を返す。 — `lib/server/oidc-login.ts:59-77`, `app/api/session/login/route.ts:10-13`, `app/api/session/callback/route.ts:10-13`
- **WEB-219** [制約・不変条件] 認可・トークン・リダイレクト URL は https のみ許可する（http は非本番かつ localhost/127.0.0.1/[::1] のみ）。ユーザー名・パスワード・フラグメントを含む URL は不可。 — `lib/server/oidc-login.ts:41-56`
- **WEB-220** [機能] ログイン開始は認可コードフロー + PKCE（S256）で、`state`（24 バイト乱数）・`code_verifier`（48 バイト乱数）を生成し、IdP の authorize URL（response_type=code, client_id, redirect_uri, scope, state, code_challenge, code_challenge_method）へ 302 リダイレクトする。 — `lib/server/oidc-login.ts:114-137`, `app/api/session/login/route.ts:14-18`
- **WEB-221** [制約・不変条件] ログイン途中の状態は Cookie `nc_login`（値=`state.verifier.戻り先(base64url)`、Path=`/api/session`、HttpOnly、SameSite=Lax、Max-Age=600 秒、本番は Secure）に保持する。 — `lib/server/oidc-login.ts:9-11,97-100,130-135`
- **WEB-222** [制約・不変条件] 戻り先（returnTo）は同一サイト内パスのみ有効で、空・200 文字超・`/` で始まらない・`//` で始まる・`/api/session` で始まる・バックスラッシュや制御文字（コード<32, 127）を含む場合は `/` に置き換える。 — `lib/server/oidc-login.ts:80-95`
- **WEB-223** [エラー処理] コールバックは、IdP の `error` パラメータあり→`denied`、`code` 欠落または 2048 文字超・`nc_login` Cookie の形式不正・`state` 不一致（定数時間比較）→`state`、トークン交換失敗→`exchange` として、リダイレクト URI のオリジンの `/?login_error={理由}` へ 302 し、`nc_login` を削除する。 — `lib/server/oidc-login.ts:145-149,220-237`
- **WEB-224** [制約・不変条件] トークン交換は `POST`（`application/x-www-form-urlencoded`、grant_type=authorization_code、code, redirect_uri, client_id, code_verifier、secret があれば client_secret）を、リダイレクト禁止・5 秒タイムアウトで行い、応答は 16 KiB 以内の JSON、`token_type` があれば `bearer`、`access_token` は 3 セグメントの JWT 形式かつ 3800 文字以内、`expires_in` は正の有限数でなければ受理しない（有効期限のないトークンは保存しない）。 — `lib/server/oidc-login.ts:12-19,156-217`
- **WEB-225** [制約・不変条件] 成功時は Cookie `nc_session`（トークン、Path=/、HttpOnly、SameSite=Lax、本番は Secure、Max-Age=`clamp(expires_in, 60秒, 8時間)`）を設定し、`nc_login` を削除して、保存済み戻り先（検証済み）へ 302 する。ブラウザの JavaScript はトークンを読めない。 — `lib/server/oidc-login.ts:12-13,238-246`, `lib/server/identity-forward.ts:10`; コールバックは `cache-control: no-store` — `app/api/session/callback/route.ts:17`
- **WEB-226** [API] `GET /api/session/status` は `{ login: <ログイン可能か>, signedIn: <形式が有効な nc_session Cookie があるか> }` のみを返し（トークン自体は返さない）、`cache-control: no-store` とする。トークン形式（3 つの base64url セグメント）でない Cookie は「サインイン済み」と見なさない。 — `app/api/session/status/route.ts:10-17`, `lib/server/identity-forward.ts:23-34`; `tests/session-status.test.ts:34-71`
- **WEB-227** [機能] `POST /api/session/logout` は同一オリジン検査後、`nc_session` を即時失効（Max-Age=0、Path=/、HttpOnly、SameSite=Lax、本番 Secure）させて `{signedOut:true}` を返す。IdP 側のトークン失効は行わない（コメント上は将来対応）。 — `app/api/session/logout/route.ts:7-14`, `lib/server/identity-forward.ts:92-97`

### 14.2 デバッグ用ルート

- **WEB-228** [非機能] `GET /api/debug-js` は JS 診断用 HTML（外部 JS・crossorigin・`/api/network` fetch・eval・インライン script・RSC 風インラインの 7 テスト）を返し、`GET /api/debug-js/script` は診断用 JavaScript を返す。認証・環境制限は無い。 — `app/api/debug-js/route.ts:3-72`, `app/api/debug-js/script/route.ts:1-105`
- **WEB-229** [制約・不変条件] `/project`（旧「チーム探し」）は、関係強度で人を採点する旧機能（HC-R1 に反する）であるため廃止し、チーム設計モジュール（ADR-011）の `/tste/scenarios` へ常にリダイレクトしなければならない。 — `app/project/page.tsx:3-6`

---

## 15. API クライアント共通規約

- **WEB-230** [エラー処理] 各 API クライアントは、通信例外または非 OK 応答のとき専用エラー（例: `NetworkRequestError`, `PeopleRequestError`, `InteractionRequestError`, `RecommendationsRequestError`）を投げ、サーバ応答本文を例外メッセージに含めない。 — `lib/api/network.ts:6-28`, `lib/api/people.ts:3-25`, `lib/api/interactions.ts:6-33`, `lib/api/recommendations.ts:7-29`
- **WEB-231** [API] 読み取りリクエストは `Accept: application/json` を付け、AbortSignal を受け取って中断可能とする（TanStack Query の `signal`）。 — `lib/api/*.ts`
- **WEB-232** [API] 書込みリクエスト本文のキー表記は、interactions / network/expand / recommendations/feedback は camelCase、me/skills 系は snake_case（`skill_id`, `is_public`）で送る。 — `lib/api/interactions.ts:19-27`, `lib/api/network.ts:36-44`, `lib/api/my-skills.ts:44,57`
- **WEB-233** [API] ホームフィードのネットワーク更新種別は INTERACTION_RECORDED / RELATIONSHIP_RECONNECTED / RELATIONSHIP_DORMANT の 3 種を型として扱う。 — `lib/api/home-feed.ts:1-2`
- **WEB-234** [API] `RecommendationFeedbackRequestSchema` は `subjectPersonId`, `category`, `reasonCode`, `feedbackType`, `clientRequestId` を必須とする。 — `lib/api/generated/types.gen.ts:2308-2320`

---

## 16. 横断的な制約（UI 文言・プライバシー）

- **WEB-235** [制約・不変条件] 画面にスコア・ランク・影響力・中心性・関係数による人物の順位づけを表示してはならない。このエリアの画面（ホーム、ネットワーク、接続、探索、ヘルス、Ramp、スカウト、設定）は人物に対する数値スコアや順位を一切描画していない。 — 各 `features/**`（スコア表示コード無し）; `AGENTS.md` Product invariants
- **WEB-236** [プライバシー] 「プライベート表示」ラベルを、ホーム（ヘッダのバッジ）とネットワーク（ヘッダ・凡例パネル）に表示し、関係グラフが本人にのみ見えることを明示する。 — `features/home/home-screen.tsx:379-395`, `features/network/network-screen.tsx:702-705,660-669`
- **WEB-237** [制約・不変条件] AI/推薦は選択肢の提示にとどめ、不可逆な自動実行を行わない。画面は「AIは選択肢を提示するだけ — 行動したのはあなた自身です。」と明示し、フィードバック操作（連絡済み／後で／今はいい）は元に戻せる軽い操作として提供する。 — `lib/i18n/translations.ts:171-174`, `features/home/home-screen.tsx:232-263`
- **WEB-238** [制約・不変条件] 欠損データを関係の弱さの根拠として表示してはならない。プロフィール情報不足は「限定的です」と中立に表現する（「役割情報は限定的です」「プロフィール情報は限定的です」「一部のプロフィール情報は限定的です。分かっている事実だけを表示しています。」）。 — `features/network/network-screen.tsx:364,613`, `lib/i18n/translations.ts:435-438`
- **WEB-239** [非機能] ビジネスロジック（関係状態・推薦ランキング・Ramp フェーズ・ネットワーク健康度の計算）はフロントで行わず、バックエンドの読取モデルを表示する。フロントが行うのは表示用の分類・文言変換・しきい値による言い換え（ヘルスの良好/普通/確認中等）に限る。 — `apps/web/AGENTS.md`; `features/network-health/network-health-view.tsx:17-33`
- **WEB-240** [UI] 色は意味づけ用のトークンとして CSS 変数（`var(--border)` 等）を用い、グラフ描画では semantic-values の定数を介して色を決める（一部画面にハードコード色が残る: 10 秒超の読み込み注記の `#f87171` 等）。 — `features/network/graph/semantic-values.ts`, `features/network/network-screen.tsx:67`

---

## コードから読み取れない／曖昧な点

1. **`/network?focus={personId}` のクエリは読み取られていない。** ホームのカード・接続画面の「接点を記録 →」は `?focus=` を付けて遷移するが、`NetworkScreen` / `NetworkReady` は `useSearchParams` などで `focus` を参照しておらず、遷移後に該当人物の詳細が自動で開く実装は確認できない（リンク文言「接点を記録 →」とも齟齬）。意図は不明。 — `features/home/home-screen.tsx:350`, `features/connect/connect-view.tsx:69`, `features/network/network-screen.tsx`（全体）
2. **フィードバックの非表示期間**（連絡済み 28 日・後で 60 日・今はいい 28 日）はツールチップの文言のみで、フロントは期間を計算しない。実際の期間はサーバ側仕様に依存する。 — `lib/i18n/translations.ts:96-107`
3. **`nc_project_skill_names`（sessionStorage）の書き込み元** が `apps/web` 内に存在しない（読み取りのみ）。TSTE 側や旧「チーム探し」が書いていた名残の可能性があるが、このエリアのコードからは判断できない。 — `lib/browser-storage.ts:30-43`
4. **未使用/未接続のコード**: `features/home/recommendation-card.tsx`（`RecommendationCard`）はどこからも import されていない。`fetchLocations`（`/api/locations`）、`recordCollaborationOutcome`（`/api/collaboration-outcomes`）、`/api/me` ルート、`GET /api/people/me` と `/api/me` の二重存在も、このエリアの画面からは使われていない（TSTE 側で使用される可能性あり）。
5. **ドロワーの「メッセージ」「コーヒーに誘う」「紹介を依頼」、「すべての履歴を見る」、「すべてを見る（N人）」ボタン** はハンドラが無い（将来機能か未実装かは不明）。紹介依頼の 2 つは「近日対応予定」として無効化されている。
6. **非 TSTE の書込み系 BFF に同一オリジン検査が無い**（WEB-215/216）。意図された仕様（SameSite=Lax と別制御に任せる）か未実装かはコードのみでは判断できない。ホームの推薦フィードバック、接点記録、スキル更新などは Origin を検査せず、本人識別ヘッダも転送しない（認証は背後 API の既定動作に依存）。
7. **`loginConfig` は tste と dfi の OIDC 設定のみを条件にしており、tci は含まれない**（`authMode("tci")` は存在するが login 有効化の判定に使われない）。意図的かは不明。 — `lib/server/oidc-login.ts:60`
8. **ログアウトで IdP 側のトークン失効は行わない**（コメントで「stage 4」と記載）。サーバ側セッション失効の仕様は未実装。
9. **英語表示の適用範囲**: i18n（ja/en 切替）が効くのはレール、ホーム、Ramp、スカウト、設定、接続、ヘルス、人物検索コンポーネントの辞書化部分のみ。`/network` 本体、人物ドロワー、接点記録フォーム、人物フルページ、`/people`（探索）、気づきセクションの固定文は日本語固定で、`<html lang>` も常に `ja`。
10. **グラフの可視上限**: AGENTS.md の「ソフト 60／ハード 80」はフロントでは 60 以上の通知表示のみで、80 での打ち切りはフロントに無い（サーバ責務と推測されるが、コードからは確認できない）。
11. **ドロワーの関係状態バッジは英語の状態コード（CLOSE 等）をそのまま表示**し、フルページのみ日本語化される。統一方針は不明。
12. **接点記録の人数上限 5 名は「アンカー本人を含む」件数**（`otherPersonIds` にアンカーが含まれる）であり、表示文言「最大 5 名」と整合するが、変数名 `MAX_OTHER_PERSONS`（他の人の最大数）とは意味が異なる。サーバ側の上限との整合は不明。
13. **接点記録フォームの参加者検索** は `enabled: true` のため、検索語が空でも初期表示で `GET /api/people/search?q=`（空）を呼ぶ。空クエリの結果仕様（全員か先頭 8 人か）はサーバ依存。
14. **`/people`（探索）の初期状態**でも条件なしで検索 API を呼ぶ（`enabled` 条件なし）。結果が返れば最大 30 件が表示され、「名前やスキルで絞り込んでください。」は 0 件のときだけ表示される。
15. **設定画面のエラー通知が無い**（WEB-207）。ホームのフィードバック失敗時も無通知。エラー時の UX 要件は不明。
16. **ホームの「ネットワークのギャップ」** は `severity === "HIGH"` に「⚠」を付ける。気づき機能（WEB-070）では「不足・⚠」等の語を禁じる一方、ギャップ欄には同種の表現があり得る。両者の方針の整合（適用範囲）は文書側に確認が必要。
17. **統計カードのラベル**: ネットワーク画面の「ステータス別(1-hop)」は ACTIVE/CLOSE/NEW を「つながりたい人」、RECONNECTED を「再びつながりたい人」と表記する。ホームの用語（RECONNECT/DISCOVER）との対応や意図は不明。「部門別の分布(1-hop)」はサーバ提供の `clusters.memberCount` を使い、2-hop を含むかはサーバ依存。
18. **SSR/CSP**: `/api/debug-js` は開発診断用と思われるが、本番での無効化・認証制限は実装されておらず、運用上の扱いが不明。固定のチャンク名 `apps_web_04g3dnb._.js` に依存する。
19. **ロールとアクセス制御**: このエリアの画面には管理者/上長向けの分岐が存在しないため、本人以外にグラフを見せない保証は完全にバックエンド側（"Enforce visibility server-side"）に依存する。フロントのみでは検証できない。
20. **Scout・設定のスキル候補はキーボード操作（矢印・Enter）に未対応**（候補選択は `onMouseDown` のみ。Tab で入力欄には到達可能）。アクセシビリティ要件としては未充足の可能性がある（WEB-084 のネットワーク検索のみ combobox 準拠）。
