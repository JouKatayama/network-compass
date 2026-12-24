# 08 試験の報告（v7 の UI 刷新）

**対象:** ブランチ `feature/ui-redesign-v7`（コミット c7e881a 時点）。戻り先はタグ `pre-ui-redesign`。
**実測した日:** 2026-12-24。Windows 11、合成データだけ。過去の件数は流用していない（各 Slice の記録は `07_regression_baseline.md`）。

## 1. 結果

| 種類 | コマンド | 結果 |
|---|---|---|
| Web の単体試験 | `npx vitest run`（apps/web） | **1074 passed**（77 ファイル） |
| Web の型・lint・整形 | `npx tsc --noEmit`、`npx eslint . --max-warnings=0`、`prettier --check`（変更したファイル） | すべて問題なし |
| Web の本番ビルド | `npx next build` | 通った（すべてのルートを生成） |
| バックエンドの試験 | `pytest` | **2988 passed、8 skipped**（8 件は PostgreSQL 用で、`POSTGRES_TEST_URL` が無いと飛ぶ） |
| バックエンドの lint・整形 | `ruff check . ../../tools/synthetic-data`、`ruff format --check …` | 問題なし（373 ファイル） |
| バックエンドの型 | `mypy app tests ../../tools/synthetic-data/network_compass_synthetic ../../tools/synthetic-data/tool_tests`（**CI と同じ範囲**） | 問題なし（347 ファイル） |
| API の契約 | `python -m app.commands.export_openapi --check` | 成果物と一致 |
| マイグレーションと ORM | `alembic check`（SQLite、head） | 差分なし |
| マイグレーションの戻し | head → 0018 → head（SQLite） | 成功（`10_release_and_rollback.md`） |
| グラフの投影の成果物 | `projection_review --external-id P001` と `docs/review-artifacts/NC-006-p001-graph-projection.json` | 一致 |
| E2E（全 12 ファイル） | Chrome（`channel: "chrome"`）、新しい SQLite、スイッチ 7 つすべて有効、本人 P001 | **62 passed** |

E2E の内訳: 外枠（shell-smoke 8）、My Network と記録（smoke 6）、ホームと推薦（vs003 13）、v7 の画面（v7-screens 5、v7-drafts 7、v7-flagged 3、v7-readonly 2）、判断の流れ（dfi-screens 7）、チーム設計（tste-demo 5）、学びのジャーナル（journal 3）、成長のスタジオ（growth 2）、書き込み（capture-writes 1、最後に流れる）。

## 2. 見つけて直したこと（2026-12-24）

GitHub の CI は、**2026-12-11 から main で 7 回続けて失敗していた**（最後に通ったのは 2026-08-10）。原因は 7 つで、すべて直した（7 つ目は 2026-12-24 の後半に見つけた）。

| 原因 | 影響 | 直し方（コミット） |
|---|---|---|
| `generator.py` が ruff の整形から外れていた | バックエンドのゲートが最初の段で止まり、後ろ（mypy・pytest ほか）が一度も走っていなかった | ruff で整形（e18502e）。見た目だけ |
| 試験コードに mypy の strict のエラーが 66 件（main の時点で 62 件） | 同上。各 Slice の記録は `mypy app` だけを流していて、CI の範囲（試験・合成データの道具を含む）と違っていた | 型注釈・冗長な cast の削除など（f0f7a44）。挙動は変えていない（同じ 2988 件が通る） |
| 推薦への反応の表の、索引と一意制約の名前が、ORM とマイグレーションで違っていた | `alembic check` が差分を出す | ORM の名前をマイグレーションに合わせた（7b4a527）。データベースは変えていない |
| 投影の成果物が 2026-08 のまま | CI の比較が失敗する | 作り直した（6a9f7af）。変わったのは合成の氏名と画像の URL だけで、人・hop・役割・つながりは同じ |
| Docker の API の本人が既定の `A001`（別の合成データの人）で、デモデータは `P001` | 本人として見る画面（My Network・ホーム・記録など）の E2E が 401 で 20 件失敗 | Compose で `P001` を既定にした（4af1cce）。シェルや `.env` で変えられる |
| 書き込む E2E（capture-writes）が最初に走り、P018 を「再びつながった」にしていた。外枠の試験の「設定」が、UI-36 の「環境と設定」にも当たっていた | 「つながりを取り戻す」の推薦を見る試験が落ちる。外枠の試験が 5 件落ちる | 書き込む試験を別のプロジェクトにして最後に回した。リンクの名前を正確にした（c7e881a） |
| API の契約の成果物 `packages/contracts/openapi.json` が、Windows の既定の文字コード（cp932）と CRLF で書き出されていた（main も同じ）。書き出しと比較が `read_text`・`write_text` で、OS の既定に従っていた | Linux の CI では読めず、`make openapi-check` が必ず落ちる（整形の段で止まっていたので表に出ていなかった）。手元の比較は、同じ既定で読むので通っていた | 書き出しと比較を UTF-8・LF のバイトにした。試験もバイトで比べる。成果物を作り直した。中身の JSON は同じ（a1348bd） |

このほか、2026-12-22 に、取り消した支援の依頼があると「支援を依頼」が押せないままだった不具合（e4249f9）と、Docker Compose がスイッチを 2 つ渡していなかったこと（89f2bd6）を直した。2026-12-24 には、ジャーナルか成長のスタジオだけを OIDC にすると本人を確かめられなかったことを直した（a00cf86。D53）。直したあとも、バックエンドの試験は同じ件数で通る。同日、`/api/debug-js` を本番では 404 にし、Web の試験が 1076 件になった（3a5fca6）。v7 で保存した依頼を v7 の前のコードが読めなかったことを直し、バックエンドの試験を 4 件足した（827213c。D54）。

## 3. 試験が効いているか

新しい試験は、**修正やつくりを壊すと落ちる**ことを、Slice ごとに確かめた（壊し方と結果は `07_regression_baseline.md` の各節）。通り抜けた壊し方は、試験を足して落ちるようにした。

## 4. 手元では確かめていないこと

- **CI そのもの:** 直したものはまだ GitHub に送っていない（送るのは頼まれたときだけ）。CI が緑になるかは、送ってから確かめる。
- **PostgreSQL:** 上の `alembic check`・マイグレーションの戻し・8 件の統合試験は SQLite で流した。CI は PostgreSQL で流す。
- **Linux と Docker:** この PC には Docker が無い。CI の E2E は、Docker Compose（スイッチはすべて無効）と、同梱の Chromium で流れる。スイッチの切れた環境では、v7 の E2E のうちスイッチの要るものは自分で飛ばす。
- **性能・効果:** 測っていない。未検証のまま。

## 5. 残っていること

- 承認待ちの画面（UI-09・11・16・17・20・25・34）は作っていない。`09_decision_log.md` と `02_screen_map.md`。
- 合成データの氏名と、外部の画像サービス（dicebear）の扱いは、2026-11-16 の基準から変えていない。写真のない 5 人の扱いは、決定待ちのまま。
