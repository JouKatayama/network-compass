# 07 回帰ベースライン（変更前）と Slice 0 後の結果

**実測日:** 2026-12-02。**過去の件数は流用していない**（指示書 §10.1-2）。
**変更前:** コミット 1443194（タグ `pre-ui-redesign`）。ブランチ `feature/ui-redesign-v7` の ca7c5d7 は、指示書と画像を足しただけで、コードは同じ。
**環境:** Windows 11、Python 3.13（`services/api/.venv`）、Node 22.23.4（`package.json` は 24 系を要求、CI は 24。D9）、pnpm 10.34.5。DB は SQLite（PostgreSQL の結合試験は `POSTGRES_TEST_URL` が無いので未実行）。

## 変更前

| 区分 | コマンド | 結果 |
|---|---|---|
| バックエンド試験 | `pytest -q` | **2533 passed**、8 skipped（PostgreSQL 用）。所要 5 分 55 秒（他の処理と並行） |
| 型検査 | `mypy app` | 185 ファイル、問題なし |
| lint・整形 | `ruff check` / `ruff format --check`（`app tests migrations ../../tools/synthetic-data`） | 問題なし |
| OpenAPI | `export_openapi --check` | 最新 |
| Web 試験 | `vitest run`（単独実行） | **552 passed**（41 ファイル） |
| Web 試験（並行実行） | 同上（バックエンドの試験と同時） | vitest の表示は `3 failed, 537 passed (552)`（`network-screen` の ArrowDown と Enter、`tste-scenario-conditions`、`tste-scenario-studio` の支援依頼の送信）。単独で再実行すると 552 件通る → **負荷による時間切れ** |
| 型検査・lint | `tsc --noEmit`、`eslint . --max-warnings=0` | どちらも問題なし |
| 整形（CI の `format:check:js`） | `prettier --check` | **93 ファイルが不合格**（変更前から。CI のこの工程は落ちる状態） |
| **E2E** | Playwright（Chrome、外部サーバー、SQLite・移行済み・デモ初期化済み） | **24 件中 通過 1、失敗 3、未実行 21**（serial のため、各ファイルの最初の失敗以降を実行しない） |

### E2E の失敗（変更前から）

| テスト | 失敗の内容 | 原因 |
|---|---|---|
| `smoke` ›「P001 remembers P018 and reaches P067…」 | 検索結果に「Synthetic Person P018」が出ない | テストが、古い人物名（Synthetic Person…）を前提にしている。デモの人物名は日本人名に変わっている（確認済み） |
| `vs003` ›「home screen renders heading and navigation」 | 「My Network を開く」というリンクが無い | ホームの文言・構成が変わっている（見出しの「おかえりなさい」は見えた）（確認済み） |
| `tste-demo` ›「E1 normal」 | シナリオのタブが 30 秒待っても出ない | **未特定**。性能か、画面の変更か、確認していない |

→ 刷新の前提として、E2E は信頼できない（`09_decision_log.md` D8）。ブラウザでの確認は、Slice ごとの手動確認（スクリーンショット）で補う。

## Slice 0 後（同じコマンド、直列実行）

| 区分 | 結果 | 変化 |
|---|---|---|
| バックエンド試験 | **2536 passed**、8 skipped（3 分 55 秒） | +3（`test_network_health_renewal.py`） |
| `mypy`、`ruff check`、`ruff format --check`、OpenAPI | すべて問題なし（306 ファイル整形済み） | 変わらない |
| Web 試験 | **590 passed**（42 ファイル） | +38（`api-proxy-writes.test.ts` 34、`app-rail-session.test.tsx` に 4） |
| `tsc --noEmit`、`eslint . --max-warnings=0` | どちらも問題なし | 変わらない |
| 整形（`format:check:js`） | 93 ファイル不合格のまま。**私が変更・追加したファイルは含まれない** | 変わらない |
| E2E | 既存の 24 件は再実行していない（変更前から赤）。**新しい最小スモーク `shell-smoke.spec.ts` を追加し、4 件が通る**（ホーム・ネットワーク・設定が開く、ナビのリンクが同じ、見出し、スクリプトエラーなし）。ナビの見出しを一時的に変えると 4 件とも落ちることを確認 | +4（Slice 1 の外枠の置き換えの安全網） |

## 新しい試験が、修正なしで落ちることの確認

| 修正 | 新しい試験 | 修正を外した結果 |
|---|---|---|
| 中継の書き込みの同一サイト検査（FIX-02） | `tests/api-proxy-writes.test.ts` | **17 件が失敗**（拒否されるべき 16 件と、スキル ID のエンコード 1 件）。修正ありで 34 件が通る |
| DFI・TCI のナビ（FIX-05） | `tests/app-rail-session.test.tsx` の 4 件 | **2 件が失敗**（リンクが出るべき 2 件）。リンクが出ないことを見張る 2 件は、修正前でも通る（フラグ OFF で出さない性質を、今後も守るための見張り） |
| 再活性化の起点（FIX-07） | `tests/api/test_network_health_renewal.py` | **2 件が失敗**、修正ありで 3 件が通る |

## 既知の既存問題（今回は直していない）

1. E2E が赤（上記）。
2. `format:check:js` が 93 ファイルで不合格。
3. Node の版が要求と違う（この環境）。
4. 並行して重い処理を走らせると、Web 試験の 3 件が時間切れになる。
5. ポート 3000 は、この環境では別のプロジェクト（KimochiPlus）が使っている。E2E は 3100 で実行した。
6. PostgreSQL の結合試験（8 件）は、この環境では実行できない。

## 再現手順（E2E を除く）

```
cd services/api
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\mypy.exe app
.venv\Scripts\ruff.exe check app tests migrations ..\..\tools\synthetic-data
.venv\Scripts\ruff.exe format --check app tests migrations
.venv\Scripts\python.exe -m app.commands.export_openapi --check
cd ..\..\apps\web
npx vitest run
npx tsc --noEmit -p .
npx eslint . --max-warnings=0
```

E2E を実行するときは、スクラッチの SQLite に `alembic upgrade head` と `python -m app.commands.demo_reset --family demo` を行い、API（8000）と Web（`next dev`、3100）を起動して、`PLAYWRIGHT_EXTERNAL_SERVERS=1` 相当の設定（`channel: "chrome"`、`workers: 1`）で `tests/e2e` を実行した。ブラウザは、この環境では Chrome を使った（Playwright 1.61.1 が要求する Chromium が入っていない）。

## Slice 1 後（外枠の置き換え）

| 区分 | 結果 | 変化 |
|---|---|---|
| Web 試験 | **644 passed**（45 ファイル） | +54（`nav-model` 20、`design-tokens-contrast` 25、`synthetic-banner` 1、`app-rail-session` に 8） |
| `tsc --noEmit`、`eslint . --max-warnings=0` | どちらも問題なし | 変わらない |
| `next build` | 通る | — |
| 整形（変更したファイル） | `globals.css` だけが不合格。**変更前から不合格**（同じ検査を HEAD の版にかけて確認） | 変わらない |
| E2E `shell-smoke.spec.ts` | **6 件が通る**（3 画面が開く、ナビで行き来、スマホ幅のメニュー、4 幅で横スクロールなし） | +2 |
| バックエンド | 変更なし（再実行していない） | — |

実ブラウザ（Chrome）で、1440・1024・768・390 の幅と、ログイン失敗の理由の表示（3 幅、閉じるボタンも）を確認した。ホームが 390px 幅で収まらないことは、変更前から同じだった（同じ測定で比較）。

## 指標の統一と推薦の並び・文面（D5・ADR-020、2026-12-11）

| 区分 | 結果 | 変化 |
|---|---|---|
| バックエンド試験 | **2616 passed**、8 skipped（PostgreSQL 用） | +9（新しい `test_metrics_definitions.py`、`test_network_health_renewal.py`・`test_recommendations.py` への追加、`test_discover_engine.py` の差し替え。再会の窓の試験は 90 日から 30 日に直した） |
| `ruff check`・`ruff format --check`・`mypy app`・OpenAPI の整合・生成型 | すべて問題なし | OpenAPI と生成型を再生成（`skill` の追加） |
| Web 試験 | **795 passed**（55 ファイル） | +5（スキルでの絞り込みと、中継の `skill` の規則） |
| `tsc`、`eslint . --max-warnings=0`、変更ファイルの `prettier --check` | すべて問題なし | — |
| 試験が効いているか | 壊して確認（バックエンド 6 通り: 「活発」に再会を入れる、再会の窓を 90 日に戻す、再接続の期限から状態の条件を外す、INVESTMENT をスキル数順に戻す、種類をまたいで並べ替える、DISCOVER に候補側の情報を戻す）。**どれも落ちる** | — |
| 数字の変化 | `09_decision_log.md` の D23 に、5 人分の変更前後 | 再接続の期限: P001 40 → 1、ほか 4〜5 → 0。活発率: P001 0.600 → 0.575 |
| 実ブラウザ・E2E | **今回は行っていない** | 画面の変更は、絞り込みの選択肢と注記の文だけ（試験で確認） |

## Phase 2 の最初: UI-21 判断の規則と委任（2026-12-11）

| 区分 | 結果 |
|---|---|
| バックエンド試験 | **2641 passed**、8 skipped（PostgreSQL 用）。+25（新しい `test_policy_views.py` と、禁止語の検査への追加） |
| `ruff`・`mypy`・OpenAPI の整合 | すべて問題なし（DFI のルートはフラグ配下で、OpenAPI の成果物には含まれない。既存の方針どおり） |
| Web 試験 | **817 passed**（58 ファイル）。新規: `dfi-policies.test.tsx` 10、`dfi-proxy.test.ts` 9、`nav-model.test.ts` 1 |
| 試験が効いているか | 壊して確認: API 5 通り（L4 を委任可にする ×2、メンバーに台帳を見せる、食い違いの検出を外す、台帳の権限確認を外す）と、L4 の規則を含む試験を足したあとの再確認。Web 6 通り（無効のボタンを有効に、L4 の「できない」を消す、403 の扱いを外す、「承認済み」を書く、中継の許可を外す、PUT を出す）。**どれも落ちる**。2 通りは最初は通り抜け、L4 の規則を含む試験を足して落ちるようにした |
| 実ブラウザ（Chrome、DFI 有効、合成データ） | PL: 規則 4 行・委任 1 行・ナビの現在地が 1 つ・1024/768/390 ではみ出し 0・ページエラー 0。メンバー: 規則 4 行、台帳は「この立場では見られません」。管理者: 規則は拒否、台帳は閉じている |
| E2E | 今回は実行していない |

## Phase 2 の 2 本目: UI-22 判断待ちの間の業務（2026-12-11）

| 区分 | 結果 |
|---|---|
| バックエンド | **変更なし**（既存の `/dfi/tasks` を使う。再実行していない） |
| Web 試験 | **826 passed**（59 ファイル）。新規: `dfi-continuity.test.tsx` 8、`nav-model.test.ts` 1 |
| `tsc`・`eslint --max-warnings=0`・`prettier` | すべて問題なし |
| 試験が効いているか | 壊して確認（4 通り: 列の分け方を壊す、列の説明を変える、必要な権限に値を入れる、「実行を開始」のボタンを足す）。**どれも落ちる**（`getByRole("button")` が複数に当たる書き方を、列の中のボタンの数を数える形に直した） |
| 実ブラウザ（Chrome、DFI 有効、合成データ、判断の依頼を 1 件出した状態） | PL・メンバー: 判断を待つ 1・準備作業 0・依存が不明 1・判断待ちなし 1。管理者: 拒否の文だけで、再試行は出ない。ナビの現在地が 1 つ、1024/768/390 ではみ出し 0、ページエラー 0 |
| E2E | 今回は実行していない |

## Phase 2 の 3 本目: UI-03 判断の流れの配置（2026-12-14）

| 区分 | 結果 |
|---|---|
| バックエンド | **変更なし**（再実行していない） |
| Web 試験 | **833 passed**（60 ファイル）。既存の DFI の試験 37 件は変更なしで通る。新規: `dfi-workbench.test.tsx` 7（受信箱と Brief の置き場所、段階の列、4 つの見出しの順、「情報未確認」2 件、同格の選択肢、根拠・リスク・権限、点数・棒が無いこと） |
| `tsc`・`eslint --max-warnings=0`・`prettier` | すべて問題なし |
| 試験が効いているか | 壊して確認（4 通り: 目的に値を入れる、判断しない場合の影響に値を入れる、「推奨案」を書く、Brief を受信箱の置き場所に移す）。**どれも落ちる** |
| 実ブラウザ（Chrome、DFI 有効、合成データ、依頼 1 件） | 1440: 受信箱 520px・Brief 624px で左右に並ぶ。1280・1100: 並ぶ。1099 以下: 縦に並ぶ。4 つの見出し、段階 L3。全幅で、ページ全体のはみ出し 0、ページエラー 0 |
| E2E | 今回は実行していない |

## 最終確認（2026-12-11。ネットワーク状態の棒の撤去、全体の一括確認、E2E）

| 区分 | 結果 |
|---|---|
| ネットワーク状態 | 「アクティブ率」の百分率と、棒 4 本（`role="progressbar"`）を撤去。「アクティブな関係 23 / 40」の文字と、文字のラベルは残した。Web 試験 797 件 |
| 一括確認 | `ruff check`・`ruff format --check`・`mypy app`・OpenAPI の整合・`api-types:check`・`tsc`・`eslint --max-warnings=0`・**`next build`（コンパイルと型検査）**: すべて問題なし。バックエンド 2616 件、Web 797 件 |
| E2E（Playwright、Chrome） | **13 件すべて通った**: 既存のスモーク 8 件（3 画面 + `/settings/privacy`、ナビ、スマホのメニュー、横スクロール、スマホ幅のはみ出し）と、新しい `v7-screens.spec.ts` 5 件（おすすめの 3 種類と 390px、同意と取り消し、ネットワーク状態に棒が無い、30 日計画のチェックの保持と他のメンバーに見えないこと、スマホ幅のドロワーの位置）。使い捨ての DB（合成データ）とサーバーで実行 |
| 整形 | `format:check:js` は、**全ファイル通る**ようにした（88 ファイルを Prettier で整形、`globals.css` は CRLF を保って整形、`.prettierrc.json` に `endOfLine: auto`）。整形だけの差分で、Web 試験 797 件・tsc・eslint は変わらず通る |
| レガシーの E2E（`smoke.spec.ts`、`vs003.spec.ts`、`capture-writes.spec.ts`） | **すべて通る**（2026-12-11 に整理）。直列実行をやめ、1 件ずつ独立に。直したもの: 人物の名前と検索語、ホームの文言とカードの class、2-hop の経路の class（`connection-path-row`）、インサイトの class、接点を記録の再送に Origin ヘッダー（書き込みの Origin 検査に合わせた）、ネットワーク取得の失敗は「再読み込みを押すまで失敗」にした（自動の再試行の回数に依存しない）、「最近の動き」はホームの取得を固定の 1 件で応答（デモデータの日付が古いため）、5 人上限の試験は、基点を実際の検索で選んでから候補の検索だけを差し替える。**データベースに書き込む 1 件（Shimizu さんとコーヒー）は `capture-writes.spec.ts` に分けた。** これを先に流すと、ホームの「再びつながりたい人」が空になるので、最後に流すか、先に `make demo-reset-host` で戻す（ファイルの冒頭にも書いた）。きれいなデータで 19 件 + 1 件が通ることを確認 |

## Slice 8 後（マイネットワーク）

| 区分 | 結果 | 変化 |
|---|---|---|
| Web 試験 | **790 passed**（55 ファイル） | +8（`network-dark-areas.test.ts`: 暗い範囲の文字色の指定、暗い範囲の文字のコントラスト 2 つ、グラフの背景色、操作の案内文、ボタンの文字、凡例のサイズ、ドロワーの位置） |
| バックエンド | 変更なし（再実行していない） | — |
| `tsc`、`eslint . --max-warnings=0`、変更ファイルの `prettier --check` | すべて問題なし | `globals.css` は CRLF のまま（差分は 13 行の追加と 5 行の変更） |
| 試験が効いているか | 壊して確認（7 通り: 暗い範囲の `color` を外す、グラフの背景色を外す、ドロワーの位置を戻す ×2、`--muted` を戻す、案内文を半透明に戻す、ボタンの文字を白に戻す）。**どれも落ちる** | — |
| 実測（Chrome、合成データ入り。テキストを隠して、後ろの画素の平均色と文字色の比を測る） | `/network`: 基準を下回る文字 **6 → 0**（画面内の 35 要素）。人物ドロワーを開いた状態は **7 → 0**（44 要素）。768px（ドロワーを開いた状態）も 0（ドロワーの下に隠れた要素は除く）。`/network/health`: 0 | 修正前（`globals.css` だけを元に戻して測定）: 凡例の 4 つが約 1.0:1、案内文が 1.1:1、小さい注記が 4.1:1、ドロワーの氏名・日付・履歴が 1.02〜1.09:1、ボタンが 3.0:1 |
| 実ブラウザ（目視） | 1440 で、暗いグラフにノード名が読める、凡例が読める。390 で、ドロワーが帯とバーの下から始まり、閉じるボタンが全部見える | — |
| E2E | 今回は実行していない | — |

## Slice 5 後（おすすめ・探せるもの）

| 区分 | 結果 | 変化 |
|---|---|---|
| バックエンド試験 | **2607 passed**、8 skipped（PostgreSQL 用） | +10（`test_recommendations.py`: 既定は 3、種類ごとの上限、上限を上げても先頭が変わらない、範囲外は 422 ×5、INVESTMENT の上限、見送った人は INVESTMENT に出ない） |
| `ruff check`・`ruff format --check`・`mypy app`・OpenAPI の整合 | すべて問題なし | OpenAPI と生成型を再生成（`limit` の追加）。`api-types:check` は、コミット済みの内容との差を見るので、コミット前は落ちる。コミット後に通ることを確認した |
| Web 試験 | **782 passed**（54 ファイル） | +46（`recommendation-studio.test.tsx` 13、`recommendations-proxy.test.ts` 15、`recommendation-limit.test.ts` 14、`discovery-categories.test.tsx` 3、`nav-model.test.ts` 1） |
| `tsc`、`eslint . --max-warnings=0`、変更ファイルの `prettier --check` | すべて問題なし | — |
| 試験が効いているか | 壊して確認（Web 6 通り: 中継の検査を緩める ×2、画面が `limit` を送らない、種類の絞り込みを外す、フィードバックの理由コードを変える、件数の範囲を外す。バックエンド 1 通り: INVESTMENT のフィードバックを無視する）。**どれも落ちる** | — |
| 実ブラウザ（Chrome、合成データ入りの一時 DB） | 3 つの独立したセクション、件数の変更（3 → 5）が要求に反映され、再読み込み後も残ること、INVESTMENT の人を見送ると、どの一覧にも出ないこと、成長が「未実装」、仕事がチーム・案件へのリンク、`/people` の「探せるもの」、1024・768・390 ではみ出し 0、ページエラー 0 | — |
| E2E | 今回は実行していない | — |

## Slice 6 後（公開範囲と同意）

| 区分 | 結果 | 変化 |
|---|---|---|
| Web 試験 | **736 passed**（50 ファイル） | +9（`privacy-view.test.tsx` 8、`nav-model.test.ts` 1。既存の設定・ナビの試験は、変更なしで通る） |
| `tsc`、`eslint . --max-warnings=0`、変更ファイルの `prettier --check` | すべて問題なし | — |
| バックエンド | 変更なし（再実行していない） | — |
| 試験が効いているか | 壊して確認: 取り消しの確認を外す／TCI の行を常に出す／状態を常に「同意済み」にする。**いずれも落ちる**。ナビの子を外す壊し方は、整形で文字列が合わず実行できなかった（ナビの試験は、リンクの有無と現在地を検査している） | — |
| 実ブラウザ（Chrome、合成データを入れた一時 DB、TCI 有効） | 3 つのカード、状態（公開 2 件・非公開 0 件／未同意）、同意 → 再読み込みでも保持 → 取り消し（確認つき）→ 未同意、ナビの現在地が 1 つ、`/settings` からのリンク、1024・768・390 ではみ出し 0、ページエラー 0 | — |
| E2E | `shell-smoke.spec.ts` に `/settings/privacy` を追加（開く、スマホ幅で中身がはみ出さない）。**今回は実行していない**（実ブラウザの測定で代えた） | — |

## Slice 4 後（最初の 30 日）

| 区分 | 結果 | 変化 |
|---|---|---|
| バックエンド試験 | **2597 passed**、8 skipped（PostgreSQL 用） | +49（`tests/tci/test_onboarding.py`。操作の一覧・禁止語・所有の既存の試験は、新しい型・操作を足して更新） |
| `ruff check`・`ruff format --check`・`mypy app`・OpenAPI の整合 | すべて問題なし | 移行 `20261202_0019` は、SQLite で upgrade → downgrade → upgrade を確認 |
| Web 試験 | **727 passed**（49 ファイル） | +36（`tci-onboarding.test.tsx` 12、`tci-proxy.test.ts` の追加。既存の TCI の試験は、新しい読み取りの模擬を足しただけ） |
| `tsc`、`eslint`、変更ファイルの `prettier --check` | すべて問題なし | — |
| 試験が効いているか | 壊して確認: 項目 ID が計画に無くても通る／保存先の読み出しから本人の条件を外す／期間の境界を 1 日ずらす／上限の無効化／やり直しの確認を外す／「いま」を常に出す／中継の許可を 1 行外す。**どれも落ちる**（中継の許可は、最初は落ちなかったので、試験を足した） | — |
| 実ブラウザ（Chrome、TCI 有効、SQLite の一時 DB） | チェックの保存と再読み込み後の保持、自分の項目の追加・保持・削除、別のメンバーには見えないこと、やり直し、11 個目が足せないこと、1440・1024・768・390 でのはみ出し 0。ページエラー 0（401 は、ナビのセッション確認で、今回の変更とは無関係） | — |

注意: 開発サーバーを `127.0.0.1` で動かすと、中継の Origin 検査で PUT・DELETE が 403 になる。`NETWORK_COMPASS_ALLOWED_ORIGINS` に `http://127.0.0.1:3100` を指定して確かめた（既存の仕組みで、今回の変更ではない）。

## Slice 3 後（Team Context）

| 区分 | 結果 | 変化 |
|---|---|---|
| Web 試験 | **691 passed**（48 ファイル） | +4（`tci-workspace.test.tsx`）。既存の TCI の試験 41 件は、変更なしで通る |
| `tsc`、`eslint . --max-warnings=0`、変更ファイルの `prettier --check` | すべて問題なし | 変わらない |
| E2E `shell-smoke.spec.ts` | 7 件が通る（スマホ幅の確認に `/tci` を追加） | 変わらない |
| 試験が効いているか | 「未確認のブロックを出典ありと数える」「出典が 1 行にならない」の 2 通りに壊して、どちらも落ちることを確認 | — |
| 実ブラウザ（Chrome、TCI 有効） | 1440・1024・390 で、ブロックの配置（読む順どおり）、はみ出し 0、ページエラー 0 | — |

**試験の安定化:** 全体を流すと、毎回、別の試験が 1 件だけ 1 回落ちた（`dfi-delegation`、`app-rail-session`、以前は `network-screen` ほか。どれも単独では通る）。`tests/setup.ts` で、`findBy`・`waitFor` の待ち時間の既定を 1 秒から 5 秒にした。**全体を 3 回続けて流して、すべて通った**（直った証明ではなく、様子見。原因は、失敗の内容を見られなかったため、未確認）。

## Slice 2 後（My Work Hub）

| 区分 | 結果 | 変化 |
|---|---|---|
| Web 試験 | **687 passed**（48 ファイル） | +37（`work-hub.test.tsx` 16、`work-hub-model.test.ts` 15、`next-action-dismissals.test.ts` 6）。全体を流したとき 1 回だけ `dfi-delegation.test.tsx` が失敗した。単独で 3 回、全体でもう 1 回流して、すべて通った（負荷による時間切れの類。原因は未確認） |
| `tsc`、`eslint . --max-warnings=0`、変更ファイルの `prettier --check` | すべて問題なし | 変わらない |
| E2E `shell-smoke.spec.ts` | **7 件が通る**（コールドスタートのサーバーでも）。1 回だけ 7 件目が時間切れ。再現せず、原因は未特定（初回コンパイルか負荷と推測、未確認）。待ち方を堅くした | 変わらない |
| バックエンド | 変更なし（再実行していない） | — |
| 試験が効いているか | 規則を 6 通りに壊して確認: 5 通りは落ち、1 通り（未確認のブロックの中身を使う）は最初は通り抜けたので、試験を足して落ちるようにした | — |

実ブラウザ（Chrome、TCI・DFI を有効にして、合成の判断の依頼を 4 件作って）で確認: 表示、並び、見送りと再読み込み後も残ること、戻すこと、判断の API を落としたときにそのカードだけ失敗の表示になり再試行で戻ること、レビュー担当のロールで「レビューを待っています」が出ること、390px 幅ではみ出しが 0、ページエラー 0。

## Slice 1 の追加修正（`--mint`、ホームの 390px 幅）

| 区分 | 結果 |
|---|---|
| コントラスト試験 | 31 件が通る（`--mint-text` を足した 28 通りと、暗い領域、帯、`--mint` を文字に使わないこと）。値を戻す・`--mint` を文字に戻すと落ちることを 3 通りで確認 |
| E2E `shell-smoke.spec.ts` | 7 件が通る（+1: スマホ幅で、ページの中身が画面より広くない）。コミット済みの CSS では、この 1 件が落ちる |
| 実測（390px、ホーム） | 画面より右にはみ出す要素: コミット済み CSS **63** → 修正後 **0**。セクション幅 810px → 342px。5 幅 × 7 画面で、はみ出しなし |
