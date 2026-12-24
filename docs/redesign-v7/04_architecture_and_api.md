# 04 アーキテクチャと API（v7 の UI 刷新）

**対象:** ブランチ `feature/ui-redesign-v7`（コミット a00cf86 時点）。戻り先はタグ `pre-ui-redesign`。
**書き方:** 指示書 §6 の「候補」ではなく、**今のコードにあるもの**だけを書いた。行番号つきの出典は、`services/api/app/` と `apps/web/` からの相対パス。設計の背景は ADR（`docs/architecture/adr/`）、API の型は `packages/contracts/openapi.json`（ADR-009）が正本。権限・同意・データの流れは [05_permissions_and_privacy.md](05_permissions_and_privacy.md)。

## 1. 構成

モジュラーモノリス（ADR-003）。新しい依存・サービス・外部接続は足していない。

```mermaid
flowchart TB
  UI[Next.js の画面] --> BFF[同じオリジンの中継 apps/web/app/api]
  BFF -->|Origin 確認・本人の転送| API[FastAPI /api/v1]
  API --> NET[つながり（中核）]
  API --> TSTE[チーム設計 app/tste]
  API --> DFI[判断の流れ app/dfi]
  API --> TCI[チームの文脈 app/tci]
  API --> JR[学びのジャーナル app/journal]
  API --> GR[成長のスタジオ app/growth]
  NET & TSTE & DFI & TCI & JR & GR --> DB[(SQLite（開発）/ PostgreSQL)]
```

| 文脈 | パッケージ | API の接頭辞 | 登録のスイッチ（既定は無効） | ADR |
|---|---|---|---|---|
| つながり（中核） | `api/`・`application/`・`domain/`・`infrastructure/` | `/api/v1/me/*`、`/people`、`/interactions`、`/scout`、`/skills`、`/health` | なし（常に登録） | 004〜006・019・020 |
| チーム設計（TSTE） | `tste/` | `/api/v1/tste` | なし（常に登録）。`NETWORK_COMPASS_TSTE_V3_SCENARIOS` は経路でなく、S6 の有無だけを切り替える（`api/routes/tste.py:82`） | 011〜013・016 |
| Capability Graph | `tste/` | `/api/v1/tste/...capability-graph` | `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`（`main.py:212`） | 015 |
| 判断の流れ（DFI） | `dfi/` | `/api/v1/dfi` | `NETWORK_COMPASS_DFI`（`main.py:214`） | 018・021 |
| 判断の集計 | `dfi/` | `/api/v1/dfi/analytics` | `NETWORK_COMPASS_DFI_ANALYTICS`。DFI が有効なときだけ（`main.py:218`） | 018 |
| チームの文脈（TCI） | `tci/` | `/api/v1/tci` | `NETWORK_COMPASS_TCI`（`main.py:220`） | 017・021 |
| 学びのジャーナル | `journal/` | `/api/v1/journal` | `NETWORK_COMPASS_JOURNAL`（`main.py:222`） | 021（S-4b） |
| 成長のスタジオ | `growth/` | `/api/v1/growth` | `NETWORK_COMPASS_GROWTH`（`main.py:224`） | 022（P-1） |

- **スイッチの値:** `1`・`true`・`yes`・`on` が有効（`settings.py:187-206`）。API と Web の両方に同じ値を渡す（`10_release_and_rollback.md`）。
- **スイッチが無効のとき:** 経路そのものが登録されないので、404 `NOT_FOUND` になる（`main.py:179-195`）。Web の中継はスイッチを見ずに中継するので、拒むのは API。画面は `/api/<文脈>/features` でスイッチを読み、無効なら入口を出さない。
- **DFI の規則のファイル:** DFI が有効で、規則のファイルが読めないときは、API が起動しない（`main.py:216`）。

## 2. 境界の守り方

文脈どうしは、互いのコード・表を読まない。統合は画面（とその中継）で行う。守っているのは試験で、破ると CI が落ちる。

| 試験 | 守っていること |
|---|---|
| `tests/test_context_boundaries.py` | `app/<文脈>` は自分の文脈と外部ライブラリだけを import する。経路・永続化・コマンドの各アダプタも、ほかの文脈を import しない。全部を名指しできるのは `main.py` と `api/router.py` だけ |
| `tests/tste/test_boundary.py`（HC-T2） | `app/tste` は標準ライブラリ・pydantic・`app.tste.*` だけ。`__import__`・`import_module` も禁止。関係データに届かない |
| `tests/dfi/test_boundary.py`・`tests/tci/test_boundary.py` | 同じ形。TCI はさらに `relationship_strength`・`two_hop`・`contact_history`・`social_memory` の語を禁止 |
| `tests/journal/test_journal_boundary.py`・`tests/growth/test_growth_boundary.py` | 同じ形。項目名に共有・点数・順位・スキル・関係などの語を使わない |
| `tests/test_ira_boundary.py` | 推薦の効果の測定（ADR-019）に触れられるのは 5 モジュールだけ。公開する関数は 2 つだけ |

層は `api → application → domain → infrastructure`。v7 で足した計算（DFI の集計、TSTE の稼働の見通し、TCI の 30 日計画など）は、すべて domain か application にあり、経路や React の部品には置いていない。

## 3. v7 で増えた API

タグ `pre-ui-redesign` から増えた経路は 24 本。消した経路・意味を変えた経路は無い（既存の応答には、省略できる項目を足しただけ）。

| 文脈 | 経路 | 種類 | 画面・決定 |
|---|---|---|---|
| DFI | `GET /dfi/policies`、`GET /dfi/delegations` | 読む | UI-21（D25・D30。版つきの読み取り専用の写し。書く経路は API にも中継にも無い） |
| DFI | `POST /dfi/tasks/{task_id}/plan`、`POST .../plan/clear` | 書く | UI-22（D31、ADR-021 S-2b） |
| TCI | `GET /tci/me/assets` | 読む | UI-26（D38。参加している案件で再利用できる資産だけ） |
| TCI | `GET /tci/projects/{id}/onboarding`、`PUT .../items/{item_id}`、`PUT`・`DELETE .../own-items/{item_id}`、`DELETE .../onboarding` | 読む・書く | UI-12（D12・D19・D29、ADR-021 S-1b） |
| TSTE | `GET /tste/scenarios/{run_id}/capacity` | 読む | UI-29（D40。新しい保存なし） |
| TSTE | `POST /tste/scenarios/{run_id}/support-requests/{request_id}/withdraw` | 書く | UI-27（D39。送った本人だけが取り消せる） |
| ジャーナル | `GET`・`POST /journal/me/entries`、`PUT`・`DELETE .../{entry_id}`、`DELETE /journal/me/entries`、`GET /journal/me/export`、`GET /journal/audit` | 読む・書く | UI-33 Learning Journal（D32、ADR-021 S-4b） |
| 成長 | `GET`・`PUT`・`DELETE /growth/me/profile`、`GET /growth/me/export`、`GET /growth/audit` | 読む・書く | UI-07 Growth Studio（D34、ADR-022 P-1） |

すべての経路の一覧と型は `packages/contracts/openapi.json`。ただし、この成果物はスイッチを無効にした状態の API から書き出すので、スイッチの要る文脈（DFI・TCI・ジャーナル・成長・Capability Graph）は入っていない。それらの型は、各文脈の pydantic の schema と、Web の `lib/api/` が正本。

## 4. 書き込みの決まり

- **中継（BFF）:** 文脈ごとに、方法と経路の許可リストがあり、外れたものは 404（`app/api/dfi/[...path]/route.ts:115-144` ほか、tci・journal・growth も同じ形）。TSTE の残りの経路を受ける中継は、経路の形だけを見て、方法は見ていない（`app/api/tste/[...path]/route.ts:8-25`。拒むのは API）。中核の経路は、1 経路 1 ファイル。
- **CSRF:** GET 以外は `Origin` が同じオリジンか `NETWORK_COMPASS_ALLOWED_ORIGINS` にあるものだけ。無ければ 403 `ORIGIN_NOT_ALLOWED`（`lib/server/identity-forward.ts:72-83`）。
- **入力:** pydantic で検証する。自由記述は長さの上限つき（例: ジャーナルの「学んだこと」1000 字、`journal/domain/entry.py:16`）。監査の `detail` は `^[A-Za-z0-9_:.\-]{1,80}$` だけで、本文が入らない。
- **競合・二重送信:** DFI の状態の遷移の誤りは 409 か 403（`api/routes/dfi.py:167-202`）。支援の依頼は、同じ相手への返事待ちの依頼があると送れない（取り消したものは数えない。e4249f9）。
- **エラーの形:** すべて `{"error": {"code", "message"}}`（`ErrorResponseSchema`）。見せないものは 404、本人が確かめられないときは 401、ロールが足りないときは 403。

## 5. データベース

マイグレーションは 22 本（`services/api/migrations/versions/`）。v7 で足したのは次の 4 本で、どれも新しい表だけを作り、既存の表は変えていない。戻すときは `alembic downgrade 20261201_0018`（SQLite で確かめた。`10_release_and_rollback.md`）。

| マイグレーション | 作る表 | 中身 |
|---|---|---|
| `20261202_0019_tci_onboarding` | `tci_onboarding_own_items`、`tci_onboarding_checks` | 本人の 30 日計画の確認と、本人が足した項目 |
| `20261203_0020_dfi_task_plans` | `dfi_task_plans` | 作業の依存・必要な権限・期限（PL が宣言する） |
| `20261204_0021_learning_journal` | `journal_entries`、`journal_audit_events` | 本人の学びの記録と、その監査（コードだけ） |
| `20261205_0022_growth_studio` | `growth_profiles`、`growth_audit_events` | 本人の支援の受け方・焦点・経験・選んだ学びと、その監査 |

`alembic check`（SQLite）で、ORM とマイグレーションの差は無い（7b4a527 で名前のずれを直した）。

**作っていない表（承認待ち）:** チームで共有する記録（Team Agreement・業務課題・Re:Align・ルール見直し。ADR-023 Q-1/T-1）、本人専用の次の画面（ADR-022 P-2〜P-4）、公開職務プロフィール（UI-11、Slice 7）、指標の元データ（UI-20）。指示書 §13 のとおり、承認の前に表や経路を先に作らない。

## 6. わかっている弱いところ（直していないもの）

v7 より前からあり、今回は変えていない。直すかはオーナーの判断（`09_decision_log.md`）。

| 項目 | 内容 | 影響 |
|---|---|---|
| 起動時の表の作成 | API の起動時に `Base.metadata.create_all` と、`person_skills.is_public` を足す `ALTER TABLE` を流す（`main.py:54-69`、`:109-110`）。失敗は警告にして続ける | Alembic を通らずに表ができうる。正本は Alembic のまま。PostgreSQL の本番では止めるのが望ましい |
| 中核の中継が本人を渡さない | 中核の経路の中継は、本人のヘッダーを API に渡さない（`lib/server/api-proxy.ts:7-23`）。API は `NETWORK_COMPASS_DEVELOPMENT_PERSONA` の人として答える | 開発・デモだけ。本番では中核は 401（`api/dependencies.py:35-40`）。中核の正式な本人確認は DR-06（D13）の後 |
| 診断のページ | `app/api/debug-js/route.ts` が、本番でも静的な「JS診断ページ」を返す | データは返さない。本番の前に外すか、開発だけにするのが望ましい |
| OpenAPI の成果物の範囲 | スイッチの要る文脈が入っていない（§3） | Web の型の生成（`api-types`）は中核と TSTE だけ |

今回直したもの: OpenAPI の成果物が cp932・CRLF だった（a1348bd）。ジャーナルか成長だけを OIDC にすると、本人を確かめる部品が作られなかった（a00cf86。05 の §2）。
