# 02 基盤とデータ（詳細設計・コードからの逆起こし）

この章は、Network Compass の「横断的な基盤」を、**いまのコードが実際にしていること**として書き起こしたものです。仕様書や ADR に「こうあるべき」と書いてあっても、コードがそうなっていなければコードの側を書きます。食い違いは 12 章に並べます（直してはいません）。

- 根拠は `パス:行` で示します（リポジトリのルートからの相対パス）。
- 調べた時点の作業ツリーは `feature/ui-redesign-v7` ブランチで、`docker-compose.yml` などにコミット前の変更があります（12 章 末尾）。
- ドメインの中身（関係性の計算、推薦、TSTE/DFI/TCI/Journal/Growth の業務ルール、効果測定の算法）は別の章の担当です。ここでは「それを支える器」（設定、起動、認証、中継、DB、マイグレーション、運用コマンド、合成データ、試験と CI）を扱います。

---

## 1. 範囲と全体構成

### 1.1 構成要素

| 層 | 実体 | 主なファイル |
|---|---|---|
| ブラウザ | Next.js の画面（React） | `apps/web/app/**`, `apps/web/features/**` |
| BFF（中継） | Next.js の Route Handler（`/api/**`） | `apps/web/app/api/**/route.ts`, `apps/web/lib/server/*.ts` |
| API | FastAPI（`app.main:app`） | `services/api/app/main.py` |
| DB | PostgreSQL 17（本番・CI・Compose）、SQLite（ローカルの `dev.ps1`・試験） | `services/api/app/infrastructure/database.py` |
| マイグレーション | Alembic | `services/api/migrations/**`, `services/api/alembic.ini` |
| 運用コマンド | `python -m app.commands.<名前>` | `services/api/app/commands/*.py` |
| 合成データ | `network_compass_synthetic` パッケージ | `tools/synthetic-data/network_compass_synthetic/*.py` |
| 外部 | 本人確認の提供者（OIDC の IdP。認可・トークン・JWKS） | `apps/web/lib/server/oidc-login.ts`, `services/api/app/auth/jwks.py` |

ブラウザは API を直接呼びません。画面は同じオリジンの `/api/**`（BFF）を呼び、BFF がサーバー側から API（既定 `http://127.0.0.1:8000`、Compose では `http://api:8000`）に転送します（`apps/web/lib/server/api-proxy.ts:5-14`, `docker-compose.yml:68`）。

### 1.2 実行時の配置図

```mermaid
flowchart LR
  subgraph Browser["ブラウザ"]
    UI["Next.js 画面<br/>(React / TanStack Query)"]
  end

  subgraph Web["web コンテナ / next start :3000"]
    BFF["Route Handler /api/**<br/>lib/server/*-proxy.ts"]
    SESS["/api/session/login|callback|status|logout<br/>oidc-login.ts"]
  end

  subgraph Api["api コンテナ / uvicorn :8000"]
    MW["CORS / X-Request-ID ミドルウェア<br/>例外ハンドラ"]
    R["ルーター<br/>/health, /api/v1/** (常時)<br/>/api/v1/dfi|tci|journal|growth|tste(graph) (フラグ)"]
    AUTH["app/auth<br/>OIDC 検証 + JWKS + 仮名化"]
    INFRA["SQLAlchemy Session<br/>リポジトリ / ストア"]
  end

  DB[("PostgreSQL 17<br/>(dev.ps1 では SQLite)")]
  IDP["IdP<br/>authorize / token / JWKS"]
  CMD["運用コマンド<br/>python -m app.commands.*"]

  UI -- "同一オリジン fetch<br/>Cookie nc_session (httpOnly)" --> BFF
  UI -- "302 リダイレクト" --> SESS
  SESS -- "認可コード + PKCE" --> IDP
  BFF -- "HTTP (サーバー間)<br/>Authorization: Bearer / X-*-Role 等" --> MW
  MW --> R --> INFRA --> DB
  R -. "oidc のとき" .-> AUTH
  AUTH -. "鍵の取得 (https, 1h キャッシュ)" .-> IDP
  CMD --> DB
```

### 1.3 境界づけられた文脈（データの島）

API の中は次の「文脈」に分かれ、互いに import できないことを試験で縛っています（10 章）。

| 文脈 | コードの場所 | 主なテーブル | 起動フラグ |
|---|---|---|---|
| Network（人を中心にした本体） | `app/domain`, `app/application`, `app/api/routes/*`（下記以外） | `people` ほか 19 表 | 常時 |
| TSTE（チーム設計） | `app/tste` | `tste_*` 9 表 | ルートは常時（Capability Graph のみフラグ） |
| DFI（判断の流れ） | `app/dfi` | `dfi_*` 4 表 | `NETWORK_COMPASS_DFI` |
| TCI（チーム文脈） | `app/tci` | `tci_*` 5 表 | `NETWORK_COMPASS_TCI` |
| Learning Journal | `app/journal` | `journal_*` 2 表 | `NETWORK_COMPASS_JOURNAL` |
| Growth Studio | `app/growth` | `growth_*` 2 表 | `NETWORK_COMPASS_GROWTH` |
| IRA（推薦の効果測定） | `app/domain/effect_measurement.py` ほか 4 モジュール | `ira_*` 3 表 | API のルートなし。鍵と割合が設定されたときだけ動く |

---

## 2. 設定（環境変数の全一覧）

### 2.1 読み込みのしくみ（API）

- 設定は `ApiSettings`（凍結 dataclass、`slots=True`）で、`ApiSettings.from_environment()` が環境変数から組み立てます（`services/api/app/settings.py:84-231`）。
- **`.env.local` の自動読み込み**: `app.settings` を import した時点で `services/api/.env.local` があれば読み、`KEY=VALUE` の行のうち**まだ環境変数にない名前だけ**を `os.environ` に入れます。`#` で始まる行・空行・`=` のない行は飛ばします（`settings.py:7-21`）。環境（development/test/production）に関係なく読みます。
- 真偽のフラグは、値を `strip().lower()` したものが `"1" / "true" / "yes" / "on"` のどれかなら真、それ以外（未設定を含む）は偽です（`settings.py:187-206`）。
- 値の検査は 2 段です。`from_environment()` の中の個別検査と、`__post_init__`（`settings.py:137-156`）の検査です。どちらかで外れると `ValueError` になり、`app.main` の import 時（`main.py:229` の `app = create_app()`）に API が起動しません。
- `DATABASE_URL` だけは `ApiSettings` の外で、`app/infrastructure/database.py:30-31` が直接読みます。

### 2.2 API が読む環境変数

| 変数名 | 型（ApiSettings の項目） | 既定値 | 検査・本番の決まり | 根拠 |
|---|---|---|---|---|
| `NETWORK_COMPASS_ENVIRONMENT` | `ApiEnvironment`（`environment`） | `development` | `development` / `test` / `production` 以外は `ValueError("... must be development, test, or production")` | `settings.py:78-81,160-169` |
| `NETWORK_COMPASS_DEVELOPMENT_PERSONA` | `str`（`development_persona`） | `A001` | 空文字は `ValueError`。本番ではこの値は使われない（本体ルートは常に 401。4.2） | `settings.py:170-172`, `api/dependencies.py:35-40` |
| `NETWORK_COMPASS_CORS_ORIGINS` | `tuple[str,...]`（`cors_origins`） | `http://localhost:3000` | カンマ区切り。空要素は捨てる。1 件もなければ `ValueError` | `settings.py:173-182` |
| `NETWORK_COMPASS_TSTE_V3_SCENARIOS` | `bool`（`tste_v3_scenarios`） | 偽 | TSTE の S4〜S6 シナリオ（`realign_enabled`）を有効にする | `settings.py:187-190`, `api/routes/tste.py:82` |
| `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH` | `bool`（`tste_capability_graph`） | 偽 | 真のとき `tste_graph` ルーターを登録 | `settings.py:191-194`, `main.py:212-213` |
| `NETWORK_COMPASS_DFI` | `bool`（`dfi`） | 偽 | 真のとき DFI ルーターを登録し、規則の写しを読み込む | `settings.py:195-196`, `main.py:214-217` |
| `NETWORK_COMPASS_DFI_ANALYTICS` | `bool`（`dfi_analytics`） | 偽 | `dfi` も真のときだけ分析ルーターを登録 | `settings.py:197-198`, `main.py:218-219` |
| `NETWORK_COMPASS_DFI_MIN_CELL` | `int \| None`（`dfi_min_cell`） | 未設定（`None`） | 整数で 2 以上。外れると `ValueError("... must be an integer of 2 or more")` | `settings.py:24-34,199` |
| `NETWORK_COMPASS_DFI_POLICY_FILE` | `str`（`dfi_policy_file`） | `""`（合成の写し `SYNTHETIC_COPY_V1` を使う） | DFI 有効時、読めない・検査に通らないファイルは起動を止める | `settings.py:200`, `api/routes/dfi.py` の `policy_copy_for`, `main.py:216` |
| `NETWORK_COMPASS_TCI` | `bool`（`tci`） | 偽 | 真のとき TCI ルーターを登録 | `settings.py:201-202`, `main.py:220-221` |
| `NETWORK_COMPASS_JOURNAL` | `bool`（`journal`） | 偽 | 真のとき Journal ルーターを登録 | `settings.py:203-204`, `main.py:222-223` |
| `NETWORK_COMPASS_GROWTH` | `bool`（`growth`） | 偽 | 真のとき Growth ルーターを登録 | `settings.py:205-206`, `main.py:224-225` |
| `NETWORK_COMPASS_TSTE_AUTH` | `str \| None`（`tste_auth`） | 未設定 | `demo` / `oidc` 以外は `ValueError`。本番で `demo` は `ValueError("the demo identity cannot be enabled in production")` | `settings.py:53-63,138-148,211` |
| `NETWORK_COMPASS_DFI_AUTH` | 同上（`dfi_auth`） | 未設定 | 同上 | `settings.py:212` |
| `NETWORK_COMPASS_TCI_AUTH` | 同上（`tci_auth`） | 未設定 | 同上 | `settings.py:213` |
| `NETWORK_COMPASS_JOURNAL_AUTH` | 同上（`journal_auth`） | 未設定 | 同上 | `settings.py:209` |
| `NETWORK_COMPASS_GROWTH_AUTH` | 同上（`growth_auth`） | 未設定 | 同上 | `settings.py:207` |
| `NETWORK_COMPASS_OIDC_ISSUER` | `str`（`oidc_issuer`） | `""` | oidc 検証器を作るとき空なら `ValueError("an issuer and an audience are required")`。`tste_identity_links` コマンドでも必須 | `settings.py:214`, `auth/oidc.py:42-44`, `commands/tste_identity_links.py:94-101` |
| `NETWORK_COMPASS_OIDC_AUDIENCE` | `str`（`oidc_audience`） | `""` | 同上 | `settings.py:215` |
| `NETWORK_COMPASS_OIDC_JWKS_URL` | `str`（`oidc_jwks_url`） | `""`（検証器なし） | 設定するなら `https://` で始まること。さらに資格情報を含まないこと（`HttpJwksFetcher`） | `settings.py:149-150,216`, `auth/jwks.py:57-59` |
| `NETWORK_COMPASS_OIDC_ALGORITHMS` | `tuple[str,...]`（`oidc_algorithms`） | `("RS256","ES256")` | カンマ区切り。`none` 系・空は不可。JWKS 検証器は `RS256/384/512, PS256/384/512, ES256/384/512` の部分集合だけ許す | `settings.py:54,219-224`, `auth/oidc.py:45-46`, `auth/jwks.py:25-35,92-97` |
| `NETWORK_COMPASS_OIDC_GROUPS_CLAIM` | `str`（`oidc_groups_claim`） | `groups`（空も `groups`） | 1〜64 文字 | `settings.py:151-152,217-218` |
| `NETWORK_COMPASS_OIDC_PSEUDONYM_KEY` | `str`（`oidc_pseudonym_key`、`repr=False`） | `""` | oidc 検証器を作るとき 32 バイト未満なら起動時 `ValueError` | `settings.py:124,225`, `auth/factory.py:24-26` |
| `NETWORK_COMPASS_IRA_KEY` | `str`（`ira_key`、`repr=False`） | `""` | 設定するなら 32 バイト以上 | `settings.py:126,153-154,226` |
| `NETWORK_COMPASS_IRA_HOLDOUT_PER_MILLE` | `int \| None`（`ira_holdout_per_mille`） | 未設定 | 0〜1000 の整数 | `settings.py:40-50,155-156,227` |
| `NETWORK_COMPASS_TSTE_ROLE_MAP` | `tuple[(group, role),...]` | `()` | `group=role,group=role`。`=` のない項目・空の group/role は起動を止める | `settings.py:66-75,228` |
| `NETWORK_COMPASS_DFI_ROLE_MAP` | 同上 | `()` | 同上 | `settings.py:229` |
| `NETWORK_COMPASS_TCI_ROLE_MAP` | 同上 | `()` | 同上 | `settings.py:230` |
| `NETWORK_COMPASS_JOURNAL_ROLE_MAP` | 同上 | `()` | 同上 | `settings.py:210` |
| `NETWORK_COMPASS_GROWTH_ROLE_MAP` | 同上 | `()` | 同上 | `settings.py:208` |
| `DATABASE_URL` | `str` | `postgresql+psycopg://network_compass:network_compass_local@localhost:5432/network_compass` | 検査なし。`sqlite` で始まると SQLite 用の接続設定に切り替わる（6.1） | `infrastructure/database.py:10-12,30-46` |
| `POSTGRES_TEST_URL` | `str`（試験のみ） | `""`（未設定なら PostgreSQL 統合試験を skip） | — | `services/api/tests/conftest.py:28-34` |

`create_app()` での追加の本番規則（`main.py:82-97`）: 本番で、5 つの `*_AUTH` のどれかが `oidc` なのに認証器が作れなかった（＝`NETWORK_COMPASS_OIDC_JWKS_URL` が空）場合は `RuntimeError("oidc is configured for production but there is no signature verifier ...")` で起動しません。

### 2.3 Web（Next.js サーバー）が読む環境変数

| 変数名 | 既定 | 用途 | 根拠 |
|---|---|---|---|
| `NETWORK_COMPASS_API_INTERNAL_URL` | `http://127.0.0.1:8000`（末尾 `/` は除去） | BFF の転送先 | `apps/web/lib/server/api-proxy.ts:5,11-13`, `apps/web/app/api/tste/datasets/[datasetId]/export/route.ts:7,23-25` |
| `NETWORK_COMPASS_ALLOWED_ORIGINS` | `""` | 状態を変える要求で許す追加の Origin（カンマ区切り）。要求 URL 自身のオリジンは常に許可 | `apps/web/lib/server/identity-forward.ts:36-42` |
| `NODE_ENV` | Next.js が設定（`next build/start` は `production`。web の Dockerfile も `production`） | `production` なら demo の本人ヘッダーを中継しない／Cookie に `Secure`／http の IdP URL を拒否／診断ページ 404 | `identity-forward.ts:77,93`, `oidc-login.ts:46-55,103`, `apps/web/Dockerfile:24`, `apps/web/app/api/debug-js/route.ts:5` |
| `NETWORK_COMPASS_TSTE_AUTH` / `_DFI_AUTH` / `_TCI_AUTH` / `_JOURNAL_AUTH` / `_GROWTH_AUTH` | 未設定 | 値が `oidc`（大小無視）なら oidc、**それ以外は何でも demo** | `identity-forward.ts:13-21` |
| `NETWORK_COMPASS_OIDC_AUTHORIZE_URL` | `""` | IdP の認可エンドポイント | `oidc-login.ts:59-82` |
| `NETWORK_COMPASS_OIDC_TOKEN_URL` | `""` | IdP のトークンエンドポイント | 同上 |
| `NETWORK_COMPASS_OIDC_CLIENT_ID` | `""` | 空ならログイン機能なし | 同上 |
| `NETWORK_COMPASS_OIDC_REDIRECT_URI` | `""` | コールバック URL（`/api/session/callback` を IdP に登録する想定） | 同上 |
| `NETWORK_COMPASS_OIDC_SCOPE` | `openid` | 認可要求の scope | 同上 |
| `NETWORK_COMPASS_OIDC_CLIENT_SECRET` | `""` | 空でなければトークン交換に `client_secret` を付ける（機密クライアント） | `oidc-login.ts:178` |
| `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`, `NETWORK_COMPASS_TSTE_V3_SCENARIOS`, `NETWORK_COMPASS_DFI`, `NETWORK_COMPASS_DFI_ANALYTICS`, `NETWORK_COMPASS_TCI`, `NETWORK_COMPASS_JOURNAL`, `NETWORK_COMPASS_GROWTH` | 偽 | 画面の出し分け（`/api/<context>/features`）。真偽の判定は API と同じ 4 語 | `apps/web/app/api/tste/features/route.ts:5-19`, `.../dfi/features/route.ts:7-19`, `.../tci/features/route.ts:13`, `.../journal/features/route.ts:13`, `.../growth/features/route.ts:13` |

### 2.4 開発・試験・Compose が読む環境変数

| 変数名 | 既定 | 用途 | 根拠 |
|---|---|---|---|
| `E2E_BASE_URL` | `http://127.0.0.1:3000` | Playwright の baseURL | `playwright.config.ts:3` |
| `E2E_API_BASE_URL` | `http://127.0.0.1:8000` | Playwright が API の `/health` を待つ先 | `playwright.config.ts:4` |
| `PLAYWRIGHT_EXTERNAL_SERVERS` | 未設定 | `"1"` なら webServer を起動しない（Compose 上で走らせる） | `playwright.config.ts:5,28` |
| `CI` | 未設定 | 真なら `forbidOnly`、再試行 2、workers 1、reporter `github`、既存サーバーを再利用しない | `playwright.config.ts:10-13,34,40` |
| `COMPOSE_PROJECT_NAME` | `network_compass` | Compose のプロジェクト名 | `docker-compose.yml:1` |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | `network_compass` / `network_compass` / `network_compass_local` | db コンテナと api の `DATABASE_URL` の組み立て | `docker-compose.yml:7-9,32` |
| `POSTGRES_PORT` / `API_PORT` / `WEB_PORT` | `5432` / `8000` / `3000` | ホストへの公開ポート | `docker-compose.yml:20,58,93` |

`.env.example`（リポジトリ直下）は上の多くを例として持ちます（`.env.example:1-57`）。`services/api/.env.local` は Git の無視対象（`.gitignore` の `.env.*`）で、調べた作業ツリーでは `DATABASE_URL` と `NETWORK_COMPASS_DEVELOPMENT_PERSONA` の 2 つが書かれていました（値は記載しません）。

### 2.5 本番での「閉じ方」まとめ（設定の面）

| 条件 | API の動き |
|---|---|
| 本番で `*_AUTH=demo` | 起動しない（`settings.py:147-148`） |
| 本番で `*_AUTH` 未設定 | その文脈の要求はすべて 401 `<P>_AUTH_NOT_CONFIGURED`（`auth/modes.py:6-10` と各 `get_gate`） |
| 本番で `*_AUTH=oidc` かつ JWKS URL なし | 起動しない（`main.py:82-97`） |
| `*_AUTH=oidc` かつ JWKS URL あり、仮名化鍵が 32 バイト未満 | 起動しない（`auth/factory.py:24-26`） |
| `*_AUTH=oidc` かつ JWKS URL あり、issuer/audience 空 | 起動しない（`auth/oidc.py:42-44`） |
| 非本番で `*_AUTH=oidc` かつ JWKS URL なし | 起動はする。要求は 401 `<P>_AUTH_NOT_CONFIGURED`（`api/auth_gate.py:17-25`） |
| 本番の Network 本体のルート（`CurrentPersonId` を使うもの） | 常に 401 `AUTHENTICATION_REQUIRED`（`api/dependencies.py:35-40`） |

---

## 3. 起動と終了

### 3.1 アプリの組み立て `create_app()`（`services/api/app/main.py:72-226`）

引数はすべて省略可能なキーワード引数で、試験から差し替えられます。

| 引数 | 省略時 |
|---|---|
| `settings: ApiSettings \| None` | `ApiSettings.from_environment()`（`main.py:78`） |
| `session_factory: sessionmaker[Session] \| None` | 自前でエンジンを作る（`create_database_engine()` → `create_session_factory()`、`main.py:98-103`） |
| `authenticator: Authenticator \| None` | `build_authenticator(settings)`（`main.py:79-81`） |

処理の順序:

1. 設定を決める（`main.py:78`）。
2. 認証器を決める（`main.py:79-81`）。`build_authenticator` は「どの文脈も oidc でない」か「JWKS URL が空」なら `None` を返す（`auth/factory.py:15-23`）。
3. 本番＋oidc＋認証器なしなら `RuntimeError`（`main.py:82-97`）。
4. セッション工場を決める。自前で作ったときだけ `owned_engine` を持つ（`main.py:98-103`）。
5. `lifespan` を定義（3.2）。
6. `FastAPI(title="Network Compass API", version="0.1.0", description=..., lifespan=...)` を作る（`main.py:119-124`）。
7. `app.state` に `settings`・`authenticator`・`session_factory` を載せる（`main.py:125-127`）。各ルートはここから取り出す。
8. CORS ミドルウェア（3.3）、要求 ID ミドルウェア（3.4）、例外ハンドラ（3.5）を付ける。
9. ルーターを登録（3.6）。
10. モジュールの最後で `app = create_app()` を一度だけ実行（`main.py:229`）。つまり **`app.main` を import しただけで設定の検査と（DFI 有効なら）規則ファイルの読み込みが走ります**。DB への接続はこの時点ではしません（`create_engine` は遅延接続）。

### 3.2 lifespan（起動時と終了時）（`main.py:105-117`）

- **起動時**（`owned_engine` があるとき＝本番・開発の通常起動。試験で `session_factory` を渡したときは何もしない）:
  1. `Base.metadata.create_all(owned_engine)` — モデルにあってまだない表を作る（既存の表は変えない）。
  2. `_apply_schema_migrations(owned_engine)` — 生 SQL を 1 本流す（`main.py:54-69`）:
     - SQLite 以外: `ALTER TABLE person_skills ADD COLUMN is_public BOOLEAN NOT NULL DEFAULT FALSE`
     - SQLite: `ALTER TABLE person_skills ADD COLUMN is_public INTEGER NOT NULL DEFAULT 0`
     - 失敗（列がすでにある等）は `rollback()` して黙って続ける。
  3. 上の 1・2 の例外はまとめて `LOGGER.warning("Schema setup skipped (DB may not be ready): %s", exc)` にして起動を続ける。
- **終了時**: `owned_engine.dispose()`。

API の Docker イメージは、さらに起動コマンドで `alembic upgrade head && uvicorn ...` を実行します（`services/api/Dockerfile:25`）。したがって Compose では「Alembic → create_all → 生 ALTER」の 3 段が毎回走ります（12 章 #2）。

### 3.3 CORS（`main.py:128-134`）

| 項目 | 値 |
|---|---|
| `allow_origins` | `NETWORK_COMPASS_CORS_ORIGINS`（既定 `http://localhost:3000`） |
| `allow_credentials` | `True` |
| `allow_methods` | `GET`, `POST`, `OPTIONS` |
| `allow_headers` | `Accept`, `Content-Type`, `X-Network-Compass-Persona` |

ブラウザは BFF を経由し、BFF→API はサーバー間通信なので、ふだんの経路では CORS は効きません。ブラウザから API を直接呼んだ場合だけ意味を持ちます（12 章 #7）。

### 3.4 要求 ID（`main.py:136-144`, `34-36`）

- すべての要求で `request.state.request_id = "req_" + uuid4().hex` を付け、応答ヘッダー `X-Request-ID` に入れます。
- 例外ハンドラは同じ ID を本文の `error.requestId` とヘッダーに入れます。ミドルウェアより前で落ちた場合は新しく採番します（`main.py:34-36`）。
- BFF の汎用中継は API の応答ヘッダーを引き継がないため、ブラウザには `X-Request-ID` が届きません（本文の `requestId` は届く）（`api-proxy.ts:24-30`）。

### 3.5 例外ハンドラとエラー応答の形（`main.py:39-51,146-209`）

エラー応答の本文はすべて次の形です。

```json
{ "error": { "code": "<コード>", "message": "<利用者向けの安全な文>", "requestId": "req_<32桁hex>" } }
```

| 例外 | HTTP | `code` | `message` |
|---|---|---|---|
| `ApiError`（`app/api/errors.py:1-6`） | 例外が持つ `status_code` | 例外が持つ `code` | 例外が持つ `safe_message` |
| `InvalidSearchCursorError` | 400 | `INVALID_CURSOR` | `The search cursor is invalid.` |
| `RequestValidationError` | 422（`HTTP_422_UNPROCESSABLE_CONTENT`） | `INVALID_REQUEST` | `One or more request parameters are invalid.` |
| `StarletteHTTPException`（404） | 404 | `NOT_FOUND` | `The requested resource was not found.` |
| `StarletteHTTPException`（404 以外） | 元の status | `HTTP_ERROR` | `The request could not be completed.` |
| その他すべての `Exception` | 500 | `INTERNAL_ERROR` | `An unexpected error occurred.`（ログには `exc_info` 付きで `Unhandled API error request_id=...`） |

検査エラー（422）の詳細（どの項目が悪いか）は応答に出しません。

### 3.6 ルーターの登録（`main.py:211-225`, `app/api/router.py:18-32`）

常に登録されるもの（`api_router`）:

| ルーター | パス接頭辞 | 根拠 |
|---|---|---|
| `health` | `/health`（接頭辞なし） | `router.py:21`, `api/routes/health.py:5-15` |
| `action_outcomes` | `/api/v1/me/action-outcomes` | `router.py:19`, `routes/action_outcomes.py:18` |
| `business_networking` | `/api/v1/me/business-networking-candidates` | `router.py:20` |
| `home_feed` | `/api/v1/me/home-feed` | `router.py:22` |
| `interactions` | `/api/v1/interactions` | `router.py:23` |
| `me` | `/api/v1/me` | `router.py:24` |
| `network` | `/api/v1/me`（network 系） | `router.py:25`, `routes/network.py:15` |
| `network_health` | `/api/v1/me/network-health` | `router.py:26` |
| `network_ramp` | `/api/v1/me/network-ramp` | `router.py:27` |
| `people` | `/api/v1/people` | `router.py:28` |
| `recommendations` | `/api/v1/me/recommendations` | `router.py:29` |
| `scout` | `/api/v1/scout` | `router.py:30` |
| `skills` | `/api/v1/skills` | `router.py:31` |
| `tste` | `/api/v1/tste` | `router.py:32`, `routes/tste.py:74` |

フラグで登録されるもの:

| 条件 | ルーター | パス接頭辞 | 根拠 |
|---|---|---|---|
| `tste_capability_graph` | `tste_graph.router` | `/api/v1/tste`（tag `tste-capability-graph`） | `main.py:212-213`, `routes/tste_graph.py:20` |
| `dfi` | `dfi.router`（＋ `app.state.dfi_policy_copy` を設定） | `/api/v1/dfi` | `main.py:214-217` |
| `dfi` かつ `dfi_analytics` | `dfi.analytics_router` | `/api/v1/dfi`（tag `dfi-analytics`） | `main.py:218-219` |
| `tci` | `tci.router` | `/api/v1/tci` | `main.py:220-221` |
| `journal` | `journal.router` | `/api/v1/journal` | `main.py:222-223` |
| `growth` | `growth.router` | `/api/v1/growth` | `main.py:224-225` |

登録されていないルートは FastAPI の 404 になり、上の表のとおり `NOT_FOUND` で返ります。`/health` は `HealthResponse()` を返すだけで DB を見ません（`routes/health.py:14-15`）。

---

## 4. 認証・本人確認

### 4.1 2 つの系統

コード上、本人の決め方は **2 系統** あります。

| 系統 | 対象ルート | 本人の決め方 |
|---|---|---|
| (A) Network 本体の「現在の人」 | `CurrentPersonId` 依存を使うルート（`/api/v1/me/**`, `/people/**`, `/interactions` など） | 開発用ペルソナのみ（4.2）。OIDC の道はない |
| (B) 文脈ごとのゲート | TSTE・DFI・TCI・Journal・Growth の各ルート | 文脈ごとの方式（`demo` / `oidc` / 未設定）（4.3〜4.5） |

### 4.2 (A) Network 本体: 開発用ペルソナ（`services/api/app/api/dependencies.py:22-62`）

1. 本番なら即 401 `AUTHENTICATION_REQUIRED`（`dependencies.py:35-40`）。
2. それ以外は、ヘッダー `X-Network-Compass-Persona`（最大 32 文字）、なければ `NETWORK_COMPASS_DEVELOPMENT_PERSONA` を使う（`dependencies.py:25-32,42`）。
3. `SqlAlchemyFactRepository.list_people()` で**全員を読み**、`source_system == "synthetic"` かつ `external_id` が一致する人の `id` を返す（`dependencies.py:49-54`）。
4. 見つからなければ 401 `INVALID_DEVELOPMENT_PERSONA`（`dependencies.py:43-48,55-59`）。

Web の BFF は本体ルートにこのヘッダーを付けません（`apps/web` の Route Handler に `X-Network-Compass-Persona` を送るコードはなく、生成型 `lib/api/generated/types.gen.ts` に名前が出るだけ）。そのため画面からの要求は、常に API 側の既定ペルソナ（コード既定 `A001`、Compose では `P001`、`docker-compose.yml:33-35`）として扱われます。

### 4.3 (B) 文脈ゲート: 方式の決まり方（`services/api/app/auth/modes.py:6-10`）

```
effective_auth_mode(settings, configured):
  configured が None でなければ configured（"demo" か "oidc"）
  None なら、本番 → None（全部拒否）、本番以外 → "demo"
```

各文脈の `get_gate` がこれを呼びます（`routes/tste.py:114-174`, `routes/dfi.py:64-112`, `routes/tci.py:43-91`, `routes/journal.py:37-85`, `routes/growth.py:31-79`）。

| 方式 | 各文脈の動き |
|---|---|
| `None` | 401 `<P>_AUTH_NOT_CONFIGURED`（例: `TSTE_AUTH_NOT_CONFIGURED`） |
| `oidc` | `auth_gate.authenticate` で本人を確かめ、`auth_gate.pick_role` で役割を選ぶ（4.4） |
| `demo` | ヘッダー `X-<Ctx>-Role` / `X-<Ctx>-Actor` をそのまま信じる（4.5） |

`<P>` は `TSTE` / `DFI` / `TCI` / `JOURNAL` / `GROWTH`。ヘッダー名は `X-TSTE-Role`, `X-TSTE-Actor`, `X-DFI-Role`, `X-DFI-Actor`, `X-TCI-Role`, `X-TCI-Actor`, `X-Journal-Role`, `X-Journal-Actor`, `X-Growth-Role`, `X-Growth-Actor` で、Role は最大 16 文字、Actor は最大 64 文字です。

### 4.4 (B) oidc 方式の API 側の検査

#### 4.4.1 部品

| 部品 | 役割 | 根拠 |
|---|---|---|
| `build_authenticator` | 設定から `OidcAuthenticator(OidcConfig, JwksSignatureVerifier(HttpJwksFetcher(url)))` を組む | `auth/factory.py:10-37` |
| `OidcConfig` | issuer・audience・許す alg・仮名化鍵・groups の claim 名・時刻の猶予（既定 30 秒、0〜60 秒） | `auth/oidc.py:33-48` |
| `OidcAuthenticator.authenticate` | ヘッダーから Bearer を取り出し、形・alg・署名・claim を確かめて `Identity` を返す | `auth/oidc.py:89-161` |
| `JwksSignatureVerifier` | 公開鍵の選択と署名検証（PyJWT の `get_algorithm_by_name(alg).verify`） | `auth/jwks.py:82-159` |
| `HttpJwksFetcher` | JWKS を https の固定 URL から取得（リダイレクト不可、5 秒、64 KiB 上限） | `auth/jwks.py:46-79` |
| `pseudonymize` | `HMAC-SHA256(key, issuer + "\n" + sub)` の 16 進先頭 32 文字に `u-` を付ける | `auth/pseudonym.py:13-19` |
| `Identity` | `subject`（仮名）と `groups`（frozenset） | `auth/identity.py:16-19` |
| `choose_role` | groups を役割表で役割に変え、要求された役割があれば許された中から選ぶ | `auth/identity.py:34-49` |
| `auth_gate.authenticate` / `pick_role` | 上を呼び、例外を `ApiError` に変える | `api/auth_gate.py:17-52` |

#### 4.4.2 トークンの検査手順（`auth/oidc.py:101-161`）

失敗はすべて同じ `AuthenticationError`（理由は利用者に返さない、`auth/identity.py:12-13`）→ 401 `AUTHENTICATION_REQUIRED`。

1. `Authorization` ヘッダー（大小無視）が `Bearer <token>` であること。token の前後に空白がないこと。8192 文字以下（`oidc.py:68-75`）。
2. `.` で 3 つに分かれ、どれも空でないこと（`oidc.py:103-105`）。
3. ヘッダー部を base64url → JSON オブジェクトにできること（`oidc.py:51-65,106`）。
4. `alg` が文字列で、`none`/`None`/`NONE`/空でなく、許可リストにあり、`crit` を含まず、`kid` があれば文字列であること（`oidc.py:107-116`）。
5. 署名検証器が `True` を返すこと。例外は拒否扱い（`oidc.py:117-124`）。
6. 本体部を JSON オブジェクトにし、claim を確かめる（`oidc.py:125-161`）:
   - `iss` が設定の issuer と一致
   - `aud`（文字列か配列）に設定の audience を含む
   - `exp` は必須の数値。`now >= exp + 猶予` なら拒否
   - `nbf` があれば `now + 猶予 < nbf` で拒否、`iat` があれば `iat > now + 猶予` で拒否
   - `sub` は 1〜256 文字の文字列
   - groups の claim（既定 `groups`、なければ空配列）は配列で 100 件以下、各要素は 1〜128 文字の文字列
7. `sub` を仮名化した `u-<32hex>` を `subject` にする。IdP の生の `sub` は `app.auth` の外に出ない（`oidc.py:157-161`）。

#### 4.4.3 鍵の選び方（`auth/jwks.py:108-172`）

- 鍵集合は最初の利用時に取得し、`cache_seconds=3600` 秒たつと取り直す。`kid` が見つからないときは鍵の回転とみなして取り直すが、取り直しの間隔は最短 `min_refresh_seconds=60` 秒（`jwks.py:87-89,120-133`）。
- 取得に失敗したら、いま信じている鍵を保ったまま新しい鍵を受け入れない（`jwks.py:135-147`）。`keys` が配列でない、または 50 件を超えると失敗扱い。
- 使える鍵の条件（`_usable`）: `kty` が alg に合う（RSA / EC）、秘密部 `d` を含まない、EC は曲線一致（ES256→P-256、ES384→P-384、ES512→P-521）、`use` は未指定か `sig`、`key_ops` は未指定か `verify` を含む、`alg` は未指定か一致。
- `kid` 付きなら `kid` で絞る。候補がちょうど 1 つでなければ拒否（鍵なし・曖昧）。RSA は 2048 ビット未満を拒否（`jwks.py:149-159`）。
- HS 系（共有鍵）は表にない＝使えない（アルゴリズム混同攻撃の防止、`jwks.py:23-24`）。

#### 4.4.4 役割の決め方（`auth/identity.py:34-49`, `api/auth_gate.py:35-52`）

- `granted = { 役割表[g] | g ∈ groups かつ g が役割表にある }`。
- granted が空 → 403 `<P>_ROLE_NOT_GRANTED`。
- 要求ヘッダー `X-<Ctx>-Role` があって granted にない → 403 `<P>_ROLE_NOT_GRANTED`。
- 要求ヘッダーがなく granted が 2 つ以上 → 400 `<P>_ROLE_REQUIRED`。
- 文脈の役割 enum に変換できない値 → 403 `<P>_ROLE_NOT_GRANTED`（例 `routes/tste.py:143-148`）。
- oidc では Actor ヘッダーは使わず、`actor_id = identity.subject`（仮名）。
- TSTE の `member` 役だけは、`tste_identity_links` で仮名→データセット上の人 ID を引き、`AccessGate(..., person_id=..., person_linked_only=True)` を作る（`routes/tste.py:149-159`）。

### 4.5 (B) demo 方式（本番では使えない）

| 文脈 | 役割ヘッダーなし | Actor ヘッダーなし | 不正な値 |
|---|---|---|---|
| TSTE | 役割 `pl` とみなす（`routes/tste.py:160-161`） | `actor_id=None` で通す | 400 `TSTE_ROLE_INVALID` |
| DFI | 401 `DFI_IDENTITY_REQUIRED` | 401 `DFI_IDENTITY_REQUIRED` | 400 `DFI_ROLE_INVALID` |
| TCI | 401 `TCI_IDENTITY_REQUIRED` | 401 `TCI_IDENTITY_REQUIRED` | 400 `TCI_ROLE_INVALID` |
| Journal | 401 `JOURNAL_IDENTITY_REQUIRED` | 401 `JOURNAL_IDENTITY_REQUIRED` | 400 `JOURNAL_ROLE_INVALID` |
| Growth | 401 `GROWTH_IDENTITY_REQUIRED` | 401 `GROWTH_IDENTITY_REQUIRED` | 400 `GROWTH_ROLE_INVALID` |

役割の候補（各ヘッダーの説明文より）: TSTE `pl, staffing, member, tno_hr, admin`、DFI `member, pl, peer_reviewer, sponsor, admin`、TCI・Journal・Growth `member, admin`。

### 4.6 Web 側: ログインとセッション（`apps/web/lib/server/oidc-login.ts`, `apps/web/app/api/session/*`）

#### 4.6.1 ログインの設定 `loginConfig()`（`oidc-login.ts:59-82`）

次のすべてを満たすときだけ設定オブジェクトを返し、満たさなければ `null`（ログイン機能なし）。

1. `NETWORK_COMPASS_TSTE_AUTH` か `NETWORK_COMPASS_DFI_AUTH` が `oidc`（**TCI・Journal・Growth は見ない**、12 章 #4）。
2. `CLIENT_ID` が空でない。
3. `AUTHORIZE_URL`・`TOKEN_URL`・`REDIRECT_URI` がすべて `urlAllowed`（`oidc-login.ts:41-56`）: URL として読め、ユーザー名・パスワード・`#` を含まず、`https:` であること。ただし `NODE_ENV !== "production"` で、ホストが `localhost` / `127.0.0.1` / `[::1]` の `http:` は許す。

#### 4.6.2 セッション用 Route Handler

| ルート | メソッド | 動き | 根拠 |
|---|---|---|---|
| `/api/session/login?returnTo=<path>` | GET | 設定なし → 404 `LOGIN_NOT_CONFIGURED`。あり → 302 で IdP の認可 URL へ。`nc_login` Cookie を付ける | `app/api/session/login/route.ts:9-22` |
| `/api/session/callback` | GET | 設定なし → 404 `LOGIN_NOT_CONFIGURED`。あり → `finishLogin` の結果で 302。`cache-control: no-store` | `app/api/session/callback/route.ts:9-22` |
| `/api/session/status` | GET | `{ login: 設定があるか, signedIn: nc_session がトークンの形か }`。`no-store`。トークンの中身・有効性は見ない | `app/api/session/status/route.ts:10-17` |
| `/api/session/logout` | POST | Origin 確認（5.2）→ `{ signedOut: true }` と `nc_session` を消す Cookie。IdP での失効はしない | `app/api/session/logout/route.ts:12-18` |

#### 4.6.3 ログイン開始 `startLogin`（`oidc-login.ts:119-142`）

- `state` = 24 バイト乱数の base64url、`verifier` = 48 バイト乱数の base64url、`challenge` = `base64url(SHA-256(verifier))`。
- 認可 URL のクエリ: `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, `code_challenge`, `code_challenge_method=S256`。
- Cookie `nc_login=<state>.<verifier>.<base64url(safeReturnTo(returnTo))>; Path=/api/session; HttpOnly; SameSite=Lax; Max-Age=600`（本番は `; Secure`）。
- `safeReturnTo`（`oidc-login.ts:85-100`）: 200 文字以下、`/` で始まり `//` で始まらず、`/api/session` で始まらず、`\`・制御文字（0〜31, 127）を含まないパスだけ通す。それ以外は `/`。

#### 4.6.4 コールバック `finishLogin`（`oidc-login.ts:233-269`）

常にリダイレクトで終わります。失敗時は `REDIRECT_URI` のオリジンの `/` に `?login_error=<理由>` を付け、`nc_login` を消します（`oidc-login.ts:150-158`）。

| 段 | 失敗の条件 | 理由 |
|---|---|---|
| 1 | クエリに `error` がある | `denied` |
| 2 | `code` が空・2048 文字超、`nc_login` がない、または形 `^[\w-]{20,128}\.[\w-]{43,128}\.[\w-]*$` に合わない | `state` |
| 3 | クエリの `state` が空、または Cookie の state と定時間比較で一致しない | `state` |
| 4 | トークン交換の失敗（下記） | `exchange` |

トークン交換 `exchangeCode`（`oidc-login.ts:165-230`）:

- `POST TOKEN_URL`、`application/x-www-form-urlencoded`、本文 `grant_type=authorization_code, code, redirect_uri, client_id, code_verifier`（＋あれば `client_secret`）。`redirect: "error"`（リダイレクトを追わない）、タイムアウト 5000 ms。
- 応答が 2xx でない、本文が 16 KiB 超、JSON オブジェクトでない、`token_type` が文字列で `bearer` 以外、`access_token` が 3800 文字超か `^[\w-]+\.[\w-]+\.[\w-]+$` に合わない、`expires_in` が正の有限数でない → 失敗。
- Cookie の寿命 = `min(28800, max(60, floor(expires_in)))` 秒。

成功時: `nc_session=<access_token>; Path=/; HttpOnly; SameSite=Lax; Max-Age=<寿命>`（本番は `; Secure`）を付け、`nc_login` を消し、`REDIRECT_URI` のオリジン＋戻り先パスへ 302。

保存するのは **アクセストークンそのもの** です。リフレッシュトークンは扱いません。

### 4.7 シーケンス図

#### 4.7.1 OIDC ログインから API 呼び出しまで

```mermaid
sequenceDiagram
  autonumber
  participant B as ブラウザ
  participant W as Next.js BFF
  participant I as IdP
  participant A as FastAPI
  participant D as DB

  B->>W: GET /api/session/login?returnTo=/team
  W->>W: loginConfig() (TSTE か DFI が oidc、URL 検査)
  W-->>B: 302 IdP/authorize?...code_challenge (S256)<br/>Set-Cookie nc_login=state.verifier.back (Path=/api/session, 600s)
  B->>I: 認可 (利用者がサインイン)
  I-->>B: 302 REDIRECT_URI?code=...&state=...
  B->>W: GET /api/session/callback?code&state (Cookie nc_login)
  W->>W: state を定時間比較
  W->>I: POST token (code, code_verifier, client_id[, secret])
  I-->>W: { access_token, token_type: Bearer, expires_in }
  W-->>B: 302 戻り先<br/>Set-Cookie nc_session=<JWT> (Path=/, HttpOnly, Lax, 60〜28800s)<br/>nc_login を消す
  B->>W: POST /api/dfi/requests (Cookie nc_session, Origin, X-DFI-Role 任意)
  W->>W: originRefusal() / identityHeaders(dfi)=oidc
  W->>A: POST /api/v1/dfi/requests<br/>Authorization: Bearer <JWT>, x-dfi-role
  A->>A: get_gate → effective_auth_mode=oidc
  A->>I: (必要時のみ) JWKS 取得 1h キャッシュ
  A->>A: alg/署名/iss/aud/exp/nbf/iat/sub/groups を検査<br/>sub → u-<hmac32> に仮名化
  A->>A: 役割表で groups→役割、要求された役割を確認
  A->>D: 監査イベント・業務データを保存 (各ストアが commit)
  A-->>W: 2xx JSON (X-Request-ID)
  W-->>B: 同じ status / 本文 (content-type: application/json)
```

#### 4.7.2 demo 方式（本番以外）

```mermaid
sequenceDiagram
  autonumber
  participant B as ブラウザ
  participant W as Next.js BFF (NODE_ENV!=production)
  participant A as FastAPI (environment!=production)

  B->>W: GET /api/tci/me/projects<br/>X-TCI-Role: member, X-TCI-Actor: demo-member
  W->>W: authMode(tci)=demo → 役割・Actor ヘッダーをそのまま写す
  W->>A: GET /api/v1/tci/me/projects (x-tci-role, x-tci-actor)
  A->>A: effective_auth_mode → demo (未設定なら demo)
  A->>A: TciRole(role), Actor(actor_id) を作る (不正なら 400)
  A-->>W: 200
  W-->>B: 200
```

#### 4.7.3 本番で閉じる経路

```mermaid
flowchart TD
  S["要求 (本番)"] --> Q1{"BFF: authMode(ctx)"}
  Q1 -- demo --> R1["BFF 401 AUTH_NOT_CONFIGURED<br/>(identityHeaders が null)"]
  Q1 -- oidc --> F["Bearer を付けて転送<br/>(Cookie がなければ付けない)"]
  F --> Q2{"API: effective_auth_mode"}
  Q2 -- "None (未設定)" --> R2["401 <P>_AUTH_NOT_CONFIGURED"]
  Q2 -- oidc --> Q3{"authenticator あり?"}
  Q3 -- "なし (起動時に RuntimeError で<br/>そもそも起動しない)" --> R3["起動失敗"]
  Q3 -- あり --> Q4{"トークン検査"}
  Q4 -- 不合格 --> R4["401 AUTHENTICATION_REQUIRED"]
  Q4 -- 合格 --> Q5{"役割"}
  Q5 -- 未付与 --> R5["403 <P>_ROLE_NOT_GRANTED"]
  Q5 -- 複数で未選択 --> R6["400 <P>_ROLE_REQUIRED"]
  Q5 -- OK --> OK["処理"]
  N["本体ルート (CurrentPersonId)"] --> R7["401 AUTHENTICATION_REQUIRED"]
```

### 4.8 認証まわりのエラーコード一覧

API 側（本文 `error.code`）:

| コード | HTTP | 出る場所 |
|---|---|---|
| `AUTHENTICATION_REQUIRED` | 401 | 本番の本体ルート（`dependencies.py:36-40`）、oidc のトークン不合格（`auth_gate.py:26-31`） |
| `INVALID_DEVELOPMENT_PERSONA` | 401 | ペルソナが空・見つからない（`dependencies.py:43-48,55-59`） |
| `TSTE_AUTH_NOT_CONFIGURED` / `DFI_…` / `TCI_…` / `JOURNAL_…` / `GROWTH_AUTH_NOT_CONFIGURED` | 401 | 方式 `None`（各 `get_gate`）または oidc で認証器なし（`auth_gate.py:19-25`） |
| `<P>_ROLE_NOT_GRANTED` | 403 | 役割が付与されていない／enum にない |
| `<P>_ROLE_REQUIRED` | 400 | 付与が複数で選択なし（`auth_gate.py:46-52`） |
| `<P>_IDENTITY_REQUIRED`（DFI/TCI/JOURNAL/GROWTH） | 401 | demo で役割か Actor がない |
| `<P>_ROLE_INVALID` | 400 | demo で役割・Actor が不正 |

Web（BFF）側:

| コード | HTTP | 出る場所 |
|---|---|---|
| `ORIGIN_NOT_ALLOWED` | 403 | Origin 確認の失敗（`identity-forward.ts:45-56`） |
| `AUTH_NOT_CONFIGURED` | 401 | 本番で demo 方式の文脈（`identity-forward.ts:85-90`） |
| `LOGIN_NOT_CONFIGURED` | 404 | ログイン設定なし（`session/login`, `session/callback`） |
| `login_error=denied/state/exchange` | 302 のクエリ | コールバックの失敗（`oidc-login.ts:150-158`） |

---

## 5. 中継（BFF）の共通処理

### 5.1 汎用中継 `proxyNetworkCompassApi(path, init)`（`apps/web/lib/server/api-proxy.ts:7-43`）

- 宛先: `NETWORK_COMPASS_API_INTERNAL_URL`（既定 `http://127.0.0.1:8000`、末尾 `/` 除去）＋ `path`。
- `fetch` の設定: `cache: "no-store"`、ヘッダー `Accept: application/json`、`init.body` があれば `Content-Type: application/json`、その上に `init.headers` を重ねる。
- 応答: API の本文を**テキストのまま**、API の status で返す。ヘッダーは `content-type: application/json` だけ（API のヘッダーは捨てる）。204/205/304 は本文なし。
- `fetch` が例外（接続不可など）なら 502 と次の本文:
  `{"error":{"code":"NETWORK_UNAVAILABLE","message":"Network service is temporarily unavailable.","requestId":"req_<uuid の - を除いたもの>"}}`。
- API の 4xx/5xx はそのまま通す（形は 3.5 のもの）。

### 5.2 Origin の確認 `originRefusal(request)`（`identity-forward.ts:36-56`）

- `GET` / `HEAD` / `OPTIONS` は確認しない。
- それ以外は、`Origin` ヘッダーが「要求 URL のオリジン」または `NETWORK_COMPASS_ALLOWED_ORIGINS` のどれかと**完全一致**しなければ 403 `ORIGIN_NOT_ALLOWED`。`Origin` がない場合も拒否。
- 使う場所: `proxyWrite`（本体の書き込み、`api-proxy.ts:49-62`）、5 つの文脈プロキシ（`tste-proxy.ts:19-20` など）、`/api/session/logout`。
- Compose の web は本番ビルドで自分を `localhost` と見るため、`NETWORK_COMPASS_ALLOWED_ORIGINS` の既定に `http://127.0.0.1:3000,http://localhost:3000` を入れている（`docker-compose.yml:69-71`、2026-12-28 にコミット）。

### 5.3 本人の転送 `identityHeaders(request, context)`（`identity-forward.ts:62-83`）

| 方式（Web 側の判定） | 転送するヘッダー |
|---|---|
| `oidc` | Cookie `nc_session` がトークンの形なら `authorization: Bearer <token>`。ブラウザが送った `x-<ctx>-role` は転送（選んだ役割。API が付与済みか確かめる）。**`x-<ctx>-actor` は転送しない** |
| `demo` かつ `NODE_ENV === "production"` | `null` を返す → 各プロキシが 401 `AUTH_NOT_CONFIGURED` |
| `demo`（本番以外） | ブラウザの `x-<ctx>-role` と `x-<ctx>-actor` をそのまま転送 |

Cookie の読み取り `sessionToken`（`identity-forward.ts:23-34`）は、`nc_session` の値が `^[\w-]+\.[\w-]+\.[\w-]+$` に合うときだけトークンとみなします。

### 5.4 文脈ごとのプロキシ

`proxyTste` / `proxyDfi` / `proxyTci` / `proxyJournal` / `proxyGrowth`（`apps/web/lib/server/*-proxy.ts`）は同じ手順です。

1. `originRefusal` → 拒否なら返す。
2. `identityHeaders` → `null` なら 401 `AUTH_NOT_CONFIGURED`。
3. `proxyNetworkCompassApi(path, { ...init, headers: { ...本人ヘッダー, ...init.headers } })`。

各文脈の catch-all ルート（`app/api/<ctx>/[...path]/route.ts`）は**許可リスト**にある経路とメソッドだけを通し、それ以外は 404 `{"error":{"code":"NOT_FOUND"}}` を返します。

| 文脈 | 受けるメソッド | 許可リスト | 根拠 |
|---|---|---|---|
| TSTE | GET/POST/PUT（メソッドは見ない） | `me/(profile\|activity\|decisions\|support-requests\|preferences\|preferences/revoke)`、`me/support-offers(/id(/revoke))`、`me/support-requests/id/answer`、`scenarios/id/support-requests(/id/withdraw)`、`datasets/id/roles/id` | `app/api/tste/[...path]/route.ts:8-15` |
| DFI | GET/POST | `requests`, `sources`, `tasks`, `analytics`, `policies`, `delegations`, `audit`（GET）、`requests`（POST）、`requests/id`, `requests/id/history`（GET）、`requests/id/(submit\|withdraw\|cancel\|resubmit\|request-info\|record-agreement\|record-decline\|escalate)`（POST）、`tasks/id/plan(/clear)`（POST） | `app/api/dfi/[...path]/route.ts:8-25` |
| TCI | GET/PUT/DELETE | `me/projects`, `me/assets`, `projects/id/brief`, `projects/id/recommendations`, `recommendations/id/explanation`, `projects/id/feedback`, `me/settings`, `projects/id/onboarding`（GET）ほか PUT/DELETE 7 種 | `app/api/tci/[...path]/route.ts:13-30` |
| Journal | GET/POST/PUT/DELETE | `me/entries`（GET/POST/DELETE）、`me/entries/jr-<16hex>`（PUT/DELETE）、`me/export`（GET） | `app/api/journal/[...path]/route.ts:11-18` |
| Growth | GET/PUT/DELETE | `me/profile`（GET/PUT/DELETE）、`me/export`（GET） | `app/api/growth/[...path]/route.ts:9-14` |

その他の専用ルート:

- 監査（TCI・Journal・Growth）: `auditTarget` で `limit`（既定 100）を 1〜3 桁の数字かつ 1〜200 に限り、外れたら 400 `INVALID_LIMIT`（`lib/server/audit-route.ts:5-18`）。TSTE の監査ルートはこの検査を使わず `limit` を URL エンコードして渡すだけ（`app/api/tste/audit/route.ts:5-11`）。DFI の監査は catch-all の許可リスト経由。
- TSTE のデータセット出力: `format` は `json` / `roles_csv` / `evidence_csv` のみ（外れたら 400 `TSTE_EXPORT_FORMAT_INVALID`）。API の `content-type` と `content-disposition` を引き継いで本文をそのまま返す。Origin 確認はしない（GET）。接続失敗は 502 `NETWORK_UNAVAILABLE`（`app/api/tste/datasets/[datasetId]/export/route.ts:8-46`）。
- 人の検索: 転送するクエリを `q, limit, cursor, organizationId, communityId, activityId, skillId` に限る（`app/api/people/search/route.ts:5-23`）。
- 本体の書き込み（`proxyWrite`）: `interactions`, `collaboration-outcomes`, `me/skills`（POST）, `me/skills/[skillId]`（PATCH/DELETE）, `me/profile-view-sharing`, `network/expand`, `recommendations/feedback`。本文は GET/HEAD/DELETE 以外で `request.text()` をそのまま送る（`api-proxy.ts:49-62`）。
- 機能フラグ: `/api/<ctx>/features` は Web サーバーの環境変数だけを読んで真偽を返す（API に問い合わせない）。
- 開発用の診断ページ `/api/debug-js`, `/api/debug-js/script` は `NODE_ENV === "production"` で 404 `NOT_FOUND`。

### 5.5 エラーの変換のまとめ

| 状況 | ブラウザが受けるもの |
|---|---|
| API が応答した（成功・失敗とも） | API の status と本文（`content-type: application/json` 固定） |
| API に届かない | 502 `NETWORK_UNAVAILABLE`（汎用中継は `message` と `requestId` 付き、出力ルートは `code` のみ） |
| 許可リスト外 | 404 `{"error":{"code":"NOT_FOUND"}}` |
| Origin 不一致 | 403 `ORIGIN_NOT_ALLOWED` |
| 本番で demo | 401 `AUTH_NOT_CONFIGURED` |

---

## 6. データベース

### 6.1 接続（`services/api/app/infrastructure/database.py`）

- `get_database_url()`: `DATABASE_URL`、なければ PostgreSQL の既定 URL（`database.py:10-12,30-31`）。
- `create_database_engine(url)`（`database.py:34-46`）:
  - `sqlite` で始まり、かつメモリ DB（`sqlite://`, `sqlite+pysqlite://`, または `:memory:` を含む）→ `StaticPool`、`check_same_thread=False`（1 本の接続を共有）。
  - `sqlite` のファイル DB → 通常のプール、`check_same_thread=False`, `timeout=30`。
  - それ以外（PostgreSQL）→ `pool_pre_ping=True`。
  - SQLite で `PRAGMA foreign_keys=ON` を設定するコードはない（`app` 配下に `PRAGMA` / `listens_for` なし）。SQLite では外部キーと `ON DELETE` は効かないとみられます。
- `create_session_factory(engine)`: `sessionmaker(bind=engine, class_=Session, expire_on_commit=False)`（`database.py:49-54`）。
- 命名規約（`database.py:14-24`）:

| 種類 | 形 |
|---|---|
| index | `ix_%(column_0_label)s` |
| unique | `uq_%(table_name)s_%(column_0_name)s` |
| check | `ck_%(table_name)s_%(constraint_name)s` |
| foreign key | `fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s` |
| primary key | `pk_%(table_name)s` |

- `python -m app.infrastructure.database` は `SELECT 1` を実行し、成功で `database connection ok`、失敗で `SystemExit("database connection check failed")`（`database.py:67-87`）。

### 6.2 セッションとトランザクション

- 要求ごとのセッション: 依存 `get_session` が `with request.app.state.session_factory() as session: yield session`（`api/dependencies.py:14-19`）。自動コミットはしない。要求の終わりで `with` を抜けると閉じる（未コミットの変更は捨てられる）。
- **Network 本体**: リポジトリ（`SqlAlchemyFactRepository` など）は `flush()` までしかしない。コミットはルートが `transaction_boundary(session)`（成功で `commit`、例外で `rollback` して再送出、`database.py:57-64`）で囲んだときだけ。使用箇所: `routes/interactions.py:80`, `routes/me.py:167,192,215,292,323`, `routes/people.py:152`, `routes/recommendations.py:203`。
- **TSTE・DFI・TCI・Journal・Growth の各ストア**: 書き込みメソッドの中で `self._session.commit()` する（例 `persistence/dfi.py:43,67,73,89,113`, `persistence/tci.py:33,64,70,76,129,174,183,197,212`, `persistence/journal.py:29,89,96,103`, `persistence/growth.py:33,78,85`, `persistence/tste_decisions.py:26,37,81`, `persistence/tste_person.py:64,74,83,96`, `persistence/tste_runs.py:24`）。1 呼び出し＝1 コミット。
- **IRA ストア**: コミットしない（`persistence/ira.py:27`）。呼び手（`MeasurementGate` または `ira_measurement` コマンド）がコミットする。`MeasurementGate` は要求のセッションを共有して `commit()` / `rollback()` し、失敗しても要求は止めない（`application/measurement_gate.py:47-77`）。
- **運用コマンド**: 自分でエンジン・セッションを作り、`--commit` のときだけ 1 回コミット（8 章）。`demo_reset` は `with session_factory() as session, session.begin():` で全体を 1 トランザクションにする（`commands/demo_reset.py:73`）。

### 6.3 リポジトリとストア（`services/api/app/infrastructure/persistence/`）

| クラス | ファイル | 扱う表 | 備考 |
|---|---|---|---|
| `SqlAlchemyFactRepository` | `repositories.py:74-722` | 本体の事実 15 表 | `clear_all` は 15 表を子→親の順に `DELETE`（`repositories.py:78-96`）。`list_people` などは**全行読み**（AGENTS.md の「全行ロード」制約の対象） |
| `SqlAlchemyRelationshipProfileRepository` | `repositories.py:724-881` | `relationship_profiles` | 派生データ。`clear_all` / `replace_all` / `upsert` |
| `RecommendationFeedbackRepository` | `repositories.py:883-920` | `recommendation_feedback_events` | `(current_person_id, client_request_id)` で冪等 |
| `CollaborationOutcomeRepository` | `repositories.py:922-957` | `collaboration_outcome_events` | |
| `ProfileViewRepository` | `repositories.py:959-1042` | `profile_views`, `profile_view_consents` | 同意の解除で本人の閲覧記録（見た・見られた）を全削除。記録は双方同意時だけ、同じ組は 3600 秒に 1 回、一覧は直近 30 日・最大 50 件（`repositories.py:955-956`） |
| `SqlAlchemyTsteRunStore` | `tste_runs.py` | `tste_scenario_runs` | |
| `SqlAlchemyTsteDecisionStore` / `SqlAlchemyTsteAuditStore` | `tste_decisions.py` | `tste_decisions`, `tste_decision_confirmations`, `tste_audit_events` | |
| `SqlAlchemyTstePersonStore` | `tste_person.py` | `tste_person_preferences`, `tste_role_cards`, `tste_support_offers`, `tste_support_requests` | |
| `SqlAlchemyTsteIdentityLinkStore` | `tste_identity.py` | `tste_identity_links` | `put` / `remove` はコミットしない（コマンドが監査追加でまとめてコミット、`commands/tste_identity_links.py:123-125`） |
| `SqlAlchemyDfiRequestStore` / `…TaskPlanStore` / `…EventStore` / `…AuditStore` | `dfi.py` | `dfi_*` 4 表 | |
| `SqlAlchemyTciAuditStore` / `…FeedbackStore` / `…PreferenceStore` / `…OnboardingStore` | `tci.py` | `tci_*` 5 表 | |
| `SqlAlchemyJournalAuditStore` / `…EntryStore` | `journal.py` | `journal_*` 2 表 | |
| `SqlAlchemyGrowthAuditStore` / `…ProfileStore` | `growth.py` | `growth_*` 2 表 | |
| `SqlAlchemyIraStore` | `ira.py:26-132` | `ira_*` 3 表 | 7 章・8.6 も参照 |

### 6.4 全テーブル定義

全 44 表。定義は `services/api/app/infrastructure/persistence/models.py` です（`__tablename__` は 44 個、他のファイルに表の定義はない）。

型の書き方: `UUID` は `Uuid(as_uuid=True)`（PostgreSQL では `uuid`、SQLite では `CHAR(32)`）、`TIMESTAMPTZ` は `DateTime(timezone=True)`、`VARCHAR(n)` は `String(n)`。**Enum** はすべて `native_enum=False, create_constraint=True, validate_strings=True` で、`VARCHAR(長さ)` と値を並べた CHECK 制約になります（`models.py:34-89`）。

Enum の値（`app/domain/enums.py`）:

| Enum（DB 上の名前・長さ） | 値 |
|---|---|
| `hire_type`（16） | `GRADUATE`, `EXPERIENCED`, `OTHER` |
| `visibility`（16） | `PRIVATE`, `NETWORK`, `ORGANIZATION` |
| `interaction_channel`（16） | `DIGITAL`, `ANALOG` |
| `interaction_type`（24） | `TEAMS_CHAT`, `EMAIL`, `ONLINE_1ON1`, `GROUP_MEETING`, `OFFICE_CHAT`, `COFFEE`, `LUNCH`, `DINNER`, `COMMUNITY`, `ACTIVITY`, `OTHER`, `MENTORING_SESSION`（※0002 の CHECK には無く、2026-12-28 の 0023 で足した。12 章 #1） |
| `interaction_source`（24） | `SYSTEM`, `SELF_REPORTED`, `MUTUAL_CONFIRMED`, `INFERRED` |
| `duration_bucket`（16） | `SHORT`, `MEDIUM`, `LONG` |
| `relationship_state`（16） | `NEW`, `CLOSE`, `ACTIVE`, `WEAK`, `DORMANT`, `RECONNECTED` |

#### 6.4.1 Network 本体（19 表）

**organization_units**（`models.py:92-96`）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| id | UUID | 不可 | PK `pk_organization_units` |
| name | VARCHAR(255) | 不可 | |

**people**（`models.py:99-116`）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| id | UUID | 不可 | PK `pk_people` |
| display_name | VARCHAR(255) | 不可 | |
| joined_at | TIMESTAMPTZ | 不可 | |
| hire_type | Enum hire_type | 不可 | CHECK（Enum） |
| primary_organization_unit_id | UUID | 可 | FK → `organization_units.id` ON DELETE SET NULL |
| role | VARCHAR(255) | 可 | |
| career_level | VARCHAR(255) | 可 | |
| location | VARCHAR(255) | 可 | |
| avatar_url | VARCHAR(2048) | 可 | |

索引: `ix_people_primary_organization (primary_organization_unit_id)`。

**person_external_identifiers**（`models.py:119-136`）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| person_id | UUID | 不可 | PK(1/3)、FK → `people.id` ON DELETE CASCADE |
| source_system | VARCHAR(100) | 不可 | PK(2/3) |
| external_id | VARCHAR(255) | 不可 | PK(3/3) |

一意: `uq_person_external_identifiers_source_external (source_system, external_id)`。

**communities**（`models.py:139-143`）: `id UUID PK`, `name VARCHAR(255) NOT NULL`。

**community_memberships**（`models.py:146-167`）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| person_id | UUID | 不可 | PK(1/2)、FK → `people.id` CASCADE |
| community_id | UUID | 不可 | PK(2/2)、FK → `communities.id` CASCADE |
| joined_at | TIMESTAMPTZ | 不可 | |
| left_at | TIMESTAMPTZ | 可 | |

CHECK `membership_interval`: `left_at IS NULL OR left_at >= joined_at`。

**activities**（`models.py:170-174`）: `id UUID PK`, `name VARCHAR(255) NOT NULL`。

**person_activities**（`models.py:177-191`）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| person_id | UUID | 不可 | PK(1/2)、FK → `people.id` CASCADE |
| activity_id | UUID | 不可 | PK(2/2)、FK → `activities.id` CASCADE |
| declared_at | TIMESTAMPTZ | 不可 | |
| visibility | Enum visibility | 不可 | CHECK（Enum） |

**skills**（`models.py:194-198`）: `id UUID PK`, `name VARCHAR(255) NOT NULL`。

**person_skills**（`models.py:201-215`）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| person_id | UUID | 不可 | PK(1/2)、FK → `people.id` CASCADE |
| skill_id | UUID | 不可 | PK(2/2)、FK → `skills.id` CASCADE |
| declared_at | TIMESTAMPTZ | 不可 | |
| is_public | BOOLEAN | 不可 | ORM 既定 `False`。マイグレーション 0017 は `server_default false`、起動時の生 ALTER は `DEFAULT FALSE` / `DEFAULT 0` |

**profile_views**（`models.py:218-235`）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| viewer_id | UUID | 不可 | PK(1/3)、FK → `people.id` CASCADE |
| viewed_person_id | UUID | 不可 | PK(2/3)、FK → `people.id` CASCADE |
| viewed_at | TIMESTAMPTZ | 不可 | PK(3/3) |

索引: `ix_profile_views_viewed_person_id (viewed_person_id)`。

**profile_view_consents**（`models.py:238-248`）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| person_id | UUID | 不可 | PK、FK → `people.id` CASCADE |
| consented_at | TIMESTAMPTZ | 不可 | |

行がある＝同意している。

**project_contexts**（`models.py:251-264`）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| id | UUID | 不可 | PK |
| name | VARCHAR(255) | 不可 | |
| started_at | TIMESTAMPTZ | 不可 | |
| ended_at | TIMESTAMPTZ | 可 | |

CHECK `project_interval`: `ended_at IS NULL OR ended_at >= started_at`。

**project_participations**（`models.py:267-288`）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| person_id | UUID | 不可 | PK(1/2)、FK → `people.id` CASCADE |
| project_id | UUID | 不可 | PK(2/2)、FK → `project_contexts.id` CASCADE |
| started_at | TIMESTAMPTZ | 不可 | |
| ended_at | TIMESTAMPTZ | 可 | |

CHECK `participation_interval`: `ended_at IS NULL OR ended_at >= started_at`。

**interaction_events**（`models.py:291-357`）— 事実の中心

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| id | UUID | 不可 | PK |
| occurred_at | TIMESTAMPTZ | 不可 | 索引 `ix_interaction_events_occurred_at` |
| channel | Enum interaction_channel | 不可 | |
| type | Enum interaction_type | 不可 | |
| source | Enum interaction_source | 不可 | |
| confidence | FLOAT | 不可 | CHECK `confidence_unit`: 0〜1 |
| created_at | TIMESTAMPTZ | 不可 | CHECK `created_after_occurrence`: `created_at >= occurred_at` |
| conversation_participant_count | INTEGER | 可 | CHECK `conversation_participants_minimum`: NULL か 2 以上 |
| duration_bucket | Enum duration_bucket | 可 | |
| activity_id | UUID | 可 | FK → `activities.id`（ON DELETE 指定なし） |
| community_id | UUID | 可 | FK → `communities.id`（同） |
| project_id | UUID | 可 | FK → `project_contexts.id`（同） |
| initiator_person_id | UUID | 可 | FK → `people.id`（同） |
| created_by_person_id | UUID | 可 | FK → `people.id`（同） |
| source_system | VARCHAR(100) | 可 | CHECK `source_identifier_complete`: `source_system` と `external_event_id` は両方 NULL か両方非 NULL |
| external_event_id | VARCHAR(255) | 可 | 一意 `uq_interaction_events_source_external (source_system, external_event_id)` |
| context_tag | VARCHAR(32) | 可 | 0005 で追加 |
| business_context_ref | VARCHAR(200) | 可 | 0006 で追加 |

**interaction_participants**（`models.py:360-374`）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| interaction_event_id | UUID | 不可 | PK(1/2)、FK → `interaction_events.id` CASCADE |
| person_id | UUID | 不可 | PK(2/2)、FK → `people.id` CASCADE |

索引: `ix_interaction_participants_person (person_id)`。

**user_relationship_feedback**（`models.py:377-409`）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| id | UUID | 不可 | PK |
| person_a_id | UUID | 不可 | FK → `people.id` CASCADE |
| person_b_id | UUID | 不可 | FK → `people.id` CASCADE |
| created_by_person_id | UUID | 不可 | FK → `people.id` CASCADE |
| created_at | TIMESTAMPTZ | 不可 | |

CHECK `canonical_pair`: `person_a_id < person_b_id`、CHECK `creator_in_pair`: 作成者が a か b。索引 `ix_user_relationship_feedback_pair (person_a_id, person_b_id)`。

**recommendation_feedback_events**（`models.py:412-444`）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| id | UUID | 不可 | PK |
| current_person_id | UUID | 不可 | FK → `people.id` CASCADE |
| subject_person_id | UUID | 不可 | FK → `people.id` CASCADE |
| category | VARCHAR(32) | 不可 | |
| reason_code | VARCHAR(64) | 不可 | |
| feedback_type | VARCHAR(32) | 不可 | |
| occurred_at | TIMESTAMPTZ | 不可 | |
| client_request_id | VARCHAR(128) | 不可 | |

一意 `uq_recommendation_feedback_events_current_person_id (current_person_id, client_request_id)`。索引 `ix_recommendation_feedback_events_current_person_id (current_person_id, occurred_at)`。

**relationship_profiles**（`models.py:447-530`）— 派生データ（再計算可能）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| person_a_id | UUID | 不可 | PK(1/2)、FK → `people.id` CASCADE |
| person_b_id | UUID | 不可 | PK(2/2)、FK → `people.id` CASCADE |
| current_activation | FLOAT | 不可 | 0〜1 |
| historical_depth | FLOAT | 不可 | 0〜1 |
| digital_evidence | FLOAT | 不可 | 0〜1 |
| analog_evidence | FLOAT | 不可 | 0〜1 |
| social_context | FLOAT | 不可 | 0〜1 |
| reciprocity | FLOAT | 不可 | 0〜1 |
| channel_diversity | FLOAT | 不可 | 0〜1 |
| relationship_strength | FLOAT | 不可 | 0〜1（HC-R1 により本人以外に出さない値） |
| state | Enum relationship_state | 不可 | 索引 `ix_relationship_profiles_state` |
| first_meaningful_interaction_at | TIMESTAMPTZ | 不可 | |
| last_meaningful_interaction_at | TIMESTAMPTZ | 不可 | |
| expected_cadence_days | FLOAT | 不可 | `> 0` |
| dormancy_ratio | FLOAT | 不可 | `>= 0` |
| data_confidence | FLOAT | 不可 | 0〜1 |
| model_version | VARCHAR(100) | 不可 | 索引 `ix_relationship_profiles_model_version` |
| calculated_at | TIMESTAMPTZ | 不可 | |

CHECK: `canonical_pair`（a < b）、各 `*_unit`（0〜1、9 本）、`positive_cadence`、`nonnegative_dormancy`、`meaningful_interval`（first ≤ last）、`calculated_after_interaction`（last ≤ calculated_at）。

**collaboration_outcome_events**（`models.py:533-552`）

| 列 | 型 | NULL | 鍵・制約 |
|---|---|---|---|
| id | UUID | 不可 | PK |
| actor_person_id | UUID | 不可 | FK → `people.id` CASCADE。索引 `ix_collaboration_outcome_events_actor` |
| event_type | VARCHAR(64) | 不可 | 索引 `ix_collaboration_outcome_events_type` |
| team_member_ids | TEXT | 不可 | ID の並びを文字列で保持（形式は別章） |
| context_skill_ids | TEXT | 不可 | 同上 |
| preferred_location | VARCHAR(255) | 可 | |
| team_id | VARCHAR(32) | 可 | |
| recorded_at | TIMESTAMPTZ | 不可 | |

#### 6.4.2 TSTE（9 表、他文脈への FK なし）

TSTE の表は主に「キー＋索引列＋時刻＋`payload`（TEXT、JSON と思われる直列化）」の形です。`payload` の中身は TSTE の章を参照してください。

| 表 | 列（型・NULL） | PK | 索引 | 根拠 |
|---|---|---|---|---|
| tste_scenario_runs | run_id VARCHAR(64), dataset_id VARCHAR(64) 不可, snapshot_hash VARCHAR(64) 不可, created_at TIMESTAMPTZ 不可, payload TEXT 不可 | run_id | `ix_tste_scenario_runs_snapshot_hash` | `models.py:555-564` |
| tste_decisions | decision_id VARCHAR(80), run_id VARCHAR(64) 不可, created_at TIMESTAMPTZ 不可, payload TEXT 不可 | decision_id | `ix_tste_decisions_run_id` | `models.py:567-575` |
| tste_decision_confirmations | confirmation_id VARCHAR(80), decision_id VARCHAR(80) 不可, created_at TIMESTAMPTZ 不可, payload TEXT 不可 | confirmation_id | `ix_tste_decision_confirmations_decision_id` | `models.py:578-584` |
| tste_audit_events | event_id VARCHAR(80), occurred_at TIMESTAMPTZ 不可, actor_id VARCHAR(64) **可**, payload TEXT 不可 | event_id | `ix_tste_audit_events_occurred_at`, `ix_tste_audit_events_actor_id` | `models.py:587-597` |
| tste_person_preferences | record_key VARCHAR(160), dataset_id VARCHAR(64) 不可, updated_at TIMESTAMPTZ 不可, payload TEXT 不可 | record_key | `ix_tste_person_preferences_dataset_id` | `models.py:600-608` |
| tste_support_offers | offer_id VARCHAR(80), dataset_id VARCHAR(64) 不可, updated_at TIMESTAMPTZ 不可, payload TEXT 不可 | offer_id | `ix_tste_support_offers_dataset_id` | `models.py:611-617` |
| tste_role_cards | record_key VARCHAR(160), dataset_id VARCHAR(64) 不可, updated_at TIMESTAMPTZ 不可, payload TEXT 不可 | record_key | `ix_tste_role_cards_dataset_id` | `models.py:620-626` |
| tste_support_requests | request_id VARCHAR(80), dataset_id VARCHAR(64) 不可, updated_at TIMESTAMPTZ 不可, payload TEXT 不可 | request_id | `ix_tste_support_requests_dataset_id` | `models.py:629-635` |
| tste_identity_links | actor_id VARCHAR(64), person_id VARCHAR(64) 不可, created_at TIMESTAMPTZ 不可 | actor_id | `ix_tste_identity_links_person_id`（**一意**） | `models.py:850-857` |

`tste_identity_links.actor_id` は 4.4.2 の仮名（`u-<32hex>`）、`person_id` は TSTE データセット上の人 ID（文字列。`people.id` ではない）。

#### 6.4.3 DFI（4 表、FK なし）

| 表 | 列（型・NULL） | PK | 索引 | 根拠 |
|---|---|---|---|---|
| dfi_requests | request_id VARCHAR(64), requester_ref VARCHAR(64) 不可, status VARCHAR(32) 不可, updated_at TIMESTAMPTZ 不可, payload TEXT 不可 | request_id | `ix_dfi_requests_requester_ref`, `ix_dfi_requests_status` | `models.py:638-647` |
| dfi_task_plans | task_id VARCHAR(64), project_ref VARCHAR(64) 不可, updated_at TIMESTAMPTZ 不可, payload TEXT 不可 | task_id | `ix_dfi_task_plans_project_ref` | `models.py:650-661` |
| dfi_events | event_id VARCHAR(80), request_id VARCHAR(64) 不可, occurred_at TIMESTAMPTZ 不可, payload TEXT 不可 | event_id | `ix_dfi_events_request_id` | `models.py:664-672` |
| dfi_audit_events | event_id VARCHAR(80), occurred_at TIMESTAMPTZ 不可, actor_id VARCHAR(64) 不可, payload TEXT 不可 | event_id | `ix_dfi_audit_events_occurred_at`, `ix_dfi_audit_events_actor_id` | `models.py:675-685` |

#### 6.4.4 Learning Journal（2 表）

| 表 | 列（型・NULL） | PK | 索引 | 根拠 |
|---|---|---|---|---|
| journal_entries | actor_id VARCHAR(64), entry_id VARCHAR(64), entry_on DATE 不可, learned TEXT 不可, next_step TEXT 可, created_at TIMESTAMPTZ 不可, updated_at TIMESTAMPTZ 不可 | (actor_id, entry_id) | `ix_journal_entries_updated_at` | `models.py:688-705` |
| journal_audit_events | event_id VARCHAR(80), occurred_at TIMESTAMPTZ 不可, actor_id VARCHAR(64) 不可, payload TEXT 不可 | event_id | `ix_journal_audit_events_occurred_at`, `ix_journal_audit_events_actor_id` | `models.py:708-718` |

#### 6.4.5 Growth Studio（2 表）

| 表 | 列（型・NULL） | PK | 索引 | 根拠 |
|---|---|---|---|---|
| growth_profiles | actor_id VARCHAR(64), support_mode VARCHAR(32) 可, focus TEXT 不可, experiences TEXT 不可, chosen_opportunities TEXT 不可, created_at TIMESTAMPTZ 不可, updated_at TIMESTAMPTZ 不可 | actor_id | `ix_growth_profiles_updated_at` | `models.py:721-738` |
| growth_audit_events | event_id VARCHAR(80), occurred_at TIMESTAMPTZ 不可, actor_id VARCHAR(64) 不可, payload TEXT 不可 | event_id | `ix_growth_audit_events_occurred_at`, `ix_growth_audit_events_actor_id` | `models.py:741-751` |

#### 6.4.6 TCI（5 表）

| 表 | 列（型・NULL） | PK | 索引 | 根拠 |
|---|---|---|---|---|
| tci_audit_events | event_id VARCHAR(80), occurred_at TIMESTAMPTZ 不可, actor_id VARCHAR(64) 不可, payload TEXT 不可 | event_id | `ix_tci_audit_events_occurred_at`, `ix_tci_audit_events_actor_id` | `models.py:754-764` |
| tci_feedback | actor_id VARCHAR(64), recommendation_id VARCHAR(64), label VARCHAR(16) 不可, updated_at TIMESTAMPTZ 不可 | (actor_id, recommendation_id) | なし | `models.py:767-775` |
| tci_preferences | actor_id VARCHAR(64), shown_kinds VARCHAR(64) 不可, updated_at TIMESTAMPTZ 不可 | actor_id | なし | `models.py:778-785` |
| tci_onboarding_own_items | actor_id VARCHAR(64), project_id VARCHAR(64), item_id VARCHAR(80), phase VARCHAR(16) 不可, text VARCHAR(80) 不可, created_at TIMESTAMPTZ 不可 | (actor_id, project_id, item_id) | なし | `models.py:788-798` |
| tci_onboarding_checks | actor_id VARCHAR(64), project_id VARCHAR(64), item_id VARCHAR(80), checked_at TIMESTAMPTZ 不可 | (actor_id, project_id, item_id) | なし | `models.py:801-809` |

#### 6.4.7 IRA 効果測定（3 表）

| 表 | 列（型・NULL・既定） | PK | 根拠 |
|---|---|---|---|
| ira_participants | pseudonym VARCHAR(32), cohort VARCHAR(16) 不可, registered_at TIMESTAMPTZ 不可 | pseudonym | `models.py:812-822` |
| ira_windows | pseudonym VARCHAR(32), arm VARCHAR(16) 不可, cohort VARCHAR(16) 不可, opened_on DATE 不可, recommended BOOLEAN 不可（ORM 既定 False）, contacted BOOLEAN 不可（ORM 既定 False） | pseudonym | `models.py:825-835` |
| ira_counters | arm VARCHAR(16), cohort VARCHAR(16), period VARCHAR(7), persons INTEGER 不可（ORM 既定 0）, contacted INTEGER 不可（ORM 既定 0） | (arm, cohort, period) | `models.py:838-847` |

- 参加者は仮名と群（cohort）だけ。仮名を作る鍵（`NETWORK_COMPASS_IRA_KEY`）は DB にない（`models.py:812-816`）。
- 窓（window）は 1 人 1 行。`opened_on <= 今日 - 14 日`（`WINDOW_DAYS = 14`, `domain/effect_measurement.py:22`）で「締め切り済み」とみなされ、`close` コマンドでカウンタに畳み込まれて消える（`persistence/ira.py:84-100`）。
- カウンタは群・腕（arm）・月（`period`、7 文字＝`YYYY-MM` と思われる。全期間は `POV = "all"`, `effect_measurement.py:79`）ごとの人数と接触数だけ。
- このデータへ読み書きできるのは `MeasurementGate`（推薦一覧と接触記録の 2 ルートから）と `ira_measurement` コマンドだけ（10.2 の試験で固定）。

### 6.5 ER 図

#### 6.5.1 Network 本体（FK あり）

```mermaid
erDiagram
  organization_units ||--o{ people : "primary_organization_unit_id (SET NULL)"
  people ||--o{ person_external_identifiers : "person_id"
  people ||--o{ community_memberships : "person_id"
  communities ||--o{ community_memberships : "community_id"
  people ||--o{ person_activities : "person_id"
  activities ||--o{ person_activities : "activity_id"
  people ||--o{ person_skills : "person_id"
  skills ||--o{ person_skills : "skill_id"
  people ||--o{ project_participations : "person_id"
  project_contexts ||--o{ project_participations : "project_id"
  interaction_events ||--o{ interaction_participants : "interaction_event_id"
  people ||--o{ interaction_participants : "person_id"
  activities |o--o{ interaction_events : "activity_id"
  communities |o--o{ interaction_events : "community_id"
  project_contexts |o--o{ interaction_events : "project_id"
  people |o--o{ interaction_events : "initiator / created_by"
  people ||--o{ relationship_profiles : "person_a_id / person_b_id"
  people ||--o{ user_relationship_feedback : "a / b / created_by"
  people ||--o{ recommendation_feedback_events : "current / subject"
  people ||--o{ collaboration_outcome_events : "actor_person_id"
  people ||--o{ profile_views : "viewer / viewed"
  people ||--o| profile_view_consents : "person_id"

  people {
    uuid id PK
    string display_name
    datetime joined_at
    string hire_type
    uuid primary_organization_unit_id FK
  }
  interaction_events {
    uuid id PK
    datetime occurred_at
    string channel
    string type
    string source
    float confidence
    string source_system
    string external_event_id
  }
  relationship_profiles {
    uuid person_a_id PK
    uuid person_b_id PK
    float relationship_strength
    string state
    string model_version
  }
  person_skills {
    uuid person_id PK
    uuid skill_id PK
    bool is_public
  }
  profile_views {
    uuid viewer_id PK
    uuid viewed_person_id PK
    datetime viewed_at PK
  }
```

#### 6.5.2 独立した文脈（どの表も他の表への FK を持たない）

各文脈の表は互いにも本体にも FK を張りません。結び付きは文字列の ID（`actor_id`, `run_id`, `request_id` など）だけで、DB の制約はありません。図の線は「ID の値で論理的に関係する」ことを示すもので、FK ではありません。

```mermaid
erDiagram
  tste_scenario_runs ||..o{ tste_decisions : "run_id (論理)"
  tste_decisions ||..o{ tste_decision_confirmations : "decision_id (論理)"
  tste_identity_links ||..o{ tste_audit_events : "actor_id (論理)"
  dfi_requests ||..o{ dfi_events : "request_id (論理)"
  journal_entries }o..|| journal_audit_events : "actor_id (論理)"
  growth_profiles }o..|| growth_audit_events : "actor_id (論理)"
  tci_feedback }o..|| tci_preferences : "actor_id (論理)"
  tci_onboarding_own_items }o..|| tci_onboarding_checks : "actor_id+project_id (論理)"
  ira_participants ||..o| ira_windows : "pseudonym (論理)"

  tste_scenario_runs { string run_id PK
    string dataset_id
    string snapshot_hash }
  tste_decisions { string decision_id PK
    string run_id }
  tste_decision_confirmations { string confirmation_id PK
    string decision_id }
  tste_audit_events { string event_id PK
    string actor_id }
  tste_person_preferences { string record_key PK
    string dataset_id }
  tste_support_offers { string offer_id PK
    string dataset_id }
  tste_role_cards { string record_key PK
    string dataset_id }
  tste_support_requests { string request_id PK
    string dataset_id }
  tste_identity_links { string actor_id PK
    string person_id UK }
  dfi_requests { string request_id PK
    string requester_ref
    string status }
  dfi_task_plans { string task_id PK
    string project_ref }
  dfi_events { string event_id PK
    string request_id }
  dfi_audit_events { string event_id PK
    string actor_id }
  journal_entries { string actor_id PK
    string entry_id PK
    date entry_on }
  journal_audit_events { string event_id PK
    string actor_id }
  growth_profiles { string actor_id PK
    string support_mode }
  growth_audit_events { string event_id PK
    string actor_id }
  tci_audit_events { string event_id PK
    string actor_id }
  tci_feedback { string actor_id PK
    string recommendation_id PK
    string label }
  tci_preferences { string actor_id PK
    string shown_kinds }
  tci_onboarding_own_items { string actor_id PK
    string project_id PK
    string item_id PK }
  tci_onboarding_checks { string actor_id PK
    string project_id PK
    string item_id PK }
  ira_participants { string pseudonym PK
    string cohort }
  ira_windows { string pseudonym PK
    string arm
    date opened_on }
  ira_counters { string arm PK
    string cohort PK
    string period PK }
```

---

## 7. マイグレーション一覧

- 設定: `services/api/alembic.ini`（`script_location = %(here)s/migrations`、`prepend_sys_path = .`、`sqlalchemy.url` は既定の PostgreSQL URL）。ただし `migrations/env.py:16` が `config.set_main_option("sqlalchemy.url", get_database_url())` で **`DATABASE_URL` を優先**します。
- 比較対象メタデータは `app.infrastructure.persistence.models` の `Base.metadata`（`env.py:9,17`）。オンライン実行は `NullPool`（`env.py:32-43`）。
- 版の系列は一本道（分岐なし）。各ファイルの `down_revision` が直前の版を指します。

| # | revision | ファイル名の日付 / Create Date | 変更内容 | downgrade |
|---|---|---|---|---|
| 0001 | `20260808_0001` | 2026-08-08 / 2026-08-08 | 空の基準点（何もしない） | 何もしない |
| 0002 | `20260809_0002` | 2026-08-09 / 2026-08-09 17:23:17 | 本体の 15 表を作成: activities, communities, organization_units, project_contexts, skills, people（＋`ix_people_primary_organization`）, community_memberships, interaction_events（CHECK 4 本、一意、`ix_interaction_events_occurred_at`、Enum の CHECK に **`MENTORING_SESSION` なし**）, person_activities, person_external_identifiers, person_skills（`is_public` なし）, project_participations, relationship_profiles, user_relationship_feedback, interaction_participants | 索引と 15 表を逆順に削除 |
| 0003 | `20260812_0003` | 2026-08-12 / 2026-08-12 | `recommendation_feedback_events` を作成（FK 2 本 CASCADE、一意、索引） | 索引と表を削除 |
| 0004 | `20260813_0004` | 2026-08-13 / 2026-08-13 | `collaboration_outcome_events` を作成（FK CASCADE、索引 2 本） | 索引 2 本と表を削除 |
| 0005 | `20260813_0005` | 2026-08-13 / 2026-08-13 | `interaction_events.context_tag VARCHAR(32) NULL` を追加 | 列を削除 |
| 0006 | `20260813_0006` | 2026-08-13 / 2026-08-13 | `interaction_events.business_context_ref VARCHAR(200) NULL` を追加 | 列を削除 |
| 0007 | `20261109_0007` | 2026-11-09 / 2026-11-09 | `tste_scenario_runs` を作成（`ix_…_snapshot_hash`） | 索引と表を削除 |
| 0008 | `20261109_0008` | 2026-11-09 / 2026-11-09 | `tste_decisions`, `tste_decision_confirmations`, `tste_audit_events`（この時点で `actor_id` なし）を作成 | 3 表と索引を削除 |
| 0009 | `20261109_0009` | 2026-11-09 / 2026-11-09 | `tste_person_preferences`(key 160), `tste_support_offers`(80), `tste_support_requests`(80) を作成（各 `ix_<表>_dataset_id`）。`tste_audit_events.actor_id VARCHAR(64) NULL` と索引を追加 | 列・索引・3 表を削除 |
| 0010 | `20261116_0010` | 2026-11-16 / 2026-11-16 | `tste_role_cards` を作成 | 索引と表を削除 |
| 0011 | `20261117_0011` | 2026-11-17 / 2026-11-17 | `dfi_requests`（索引 2）, `dfi_events`（索引 1）, `dfi_audit_events`（索引 2）を作成 | 全索引と 3 表を削除 |
| 0012 | `20261118_0012` | 2026-11-18 / 2026-11-18 | `tste_identity_links` を作成（`ix_…_person_id` は一意でない） | 索引と表を削除 |
| 0013 | `20261125_0013` | 2026-11-25 / （docstring 参照） | 同じ `person_id` に 2 つ以上の `actor_id` があれば `RuntimeError` で止まる（データは変えない）。なければ `ix_tste_identity_links_person_id` を**一意索引**に張り替え | 一意でない索引に戻す |
| 0014 | `20261127_0014` | 2026-11-27 / （docstring 参照） | `tci_audit_events` を作成（索引 2） | 索引と表を削除 |
| 0015 | `20261128_0015` | 2026-11-28 / （docstring 参照） | `tci_feedback`（PK 2 列）, `tci_preferences` を作成 | 2 表を削除 |
| 0016 | `20261129_0016` | 2026-11-29 / （docstring 参照） | `ira_participants`, `ira_windows`, `ira_counters` を作成（server_default なし） | 3 表を削除 |
| 0017 | `20261201_0017` | 2026-12-01 / 2026-12-01 | `person_skills.is_public BOOLEAN NOT NULL server_default false` を追加。`profile_views`（FK 2 本 CASCADE、PK 3 列、索引）を作成。「モデルにはあったがマイグレーションがなかった」ものの後追い | 索引・表・列を削除 |
| 0018 | `20261201_0018` | 2026-12-01 / （docstring 参照） | `profile_view_consents` を作成し、**`profile_views` の既存行を全削除**（同意なしで集めたため） | `profile_view_consents` を削除。消した閲覧記録は戻らない |
| 0019 | `20261202_0019` | 2026-12-02 / 2026-12-02 | `tci_onboarding_own_items`, `tci_onboarding_checks` を作成（PK 3 列） | 2 表を削除 |
| 0020 | `20261203_0020` | **2026-12-03 / 2026-12-15** | `dfi_task_plans` を作成（`ix_…_project_ref`） | 索引と表を削除 |
| 0021 | `20261204_0021` | **2026-12-04 / 2026-12-16** | `journal_entries`（PK 2 列、`ix_…_updated_at`）, `journal_audit_events`（索引 2）を作成 | 全索引と 2 表を削除 |
| 0022 | `20261205_0022` | **2026-12-05 / 2026-12-17** | `growth_profiles`（`ix_…_updated_at`）, `growth_audit_events`（索引 2）を作成 | 全索引と 2 表を削除 |

根拠: `services/api/migrations/versions/` の各ファイル。0013 の停止条件は `20261125_0013_tste_identity_links_one_login_per_person.py:25-44`、0018 の削除は `20261201_0018_profile_view_consent.py:36`。

**モデルとの差の検査**: `tests/migrations/test_migrations_match_models.py` が SQLite にマイグレーションで `head` まで作り、`alembic.autogenerate.compare_metadata` の結果のうち **表と列の追加・削除だけ** を見ます（`test_migrations_match_models.py:29-52`）。索引・制約・Enum の値は見ません。同じファイルで 0017 の既存スキルが非公開になること・戻せること、0018 で閲覧記録が消えることも確かめています（`:55-103`）。CI はさらに PostgreSQL で `alembic check` を実行します（10.1）。

---

## 8. 運用コマンド

すべて `services/api` を作業ディレクトリにして `python -m app.commands.<名前>` で実行します。`demo_reset` は合成データのパッケージを使うので、ホストで動かすときは `PYTHONPATH` に `tools/synthetic-data` を加えます（`Makefile:61`）。API の Docker イメージには `network_compass_synthetic` がコピー済みです（`services/api/Dockerfile:21`）。

共通の作法（書き込むコマンド）:

| 項目 | 内容 |
|---|---|
| 既定はドライラン | `--commit` がない限り書かない |
| 実行者 | `--commit` には `--operator <id>` が必須。英数字と `_.:@-`、1〜64 文字（`tste_identity_links` は `app.application.identity_link_admin.OPERATOR` の正規表現） |
| 1 コミット = 1 トランザクション | 失敗時は `rollback` して「nothing ... : the database refused the change.」 |
| 終了コード | `0` 成功 / `1` 使い方の誤り / `2` 拒否（問題あり・DB 拒否） |
| 入力ファイル | （識別子を含むもの）リポジトリやアプリのフォルダの中にあると拒否、2 MiB 超は拒否、UTF-8（BOM 可）以外は拒否 |
| 出力 | 個人の識別子・仮名を表示しない（件数と行番号・コードのみ） |

### 8.1 demo_reset（`services/api/app/commands/demo_reset.py`）

| 項目 | 内容 |
|---|---|
| 使い方 | `python -m app.commands.demo_reset [--family demo\|edge_cases\|accenture] [--seed N]` |
| 既定 | `--family demo`、`--seed 20260809`（`DEFAULT_SEED`） |
| 処理 | 1) `generate_dataset(family, seed)` 2) `accenture` 以外は `validate_dataset` を通し、`FAIL` が 1 つでもあれば `ValueError("synthetic dataset validation failed: ...")` 3) 1 トランザクションで `DemoResetService.reset`: 関係プロファイルを全削除 → 事実 15 表を全削除して入れ直し → 事実から `RelationshipProfile` を再計算して保存（`application/persistence.py:87-116`） |
| 出力 | 標準出力に JSON（キー順ソート、2 字下げ）: `calculatedAt`（`Z` 付き）, `datasetVersion`, `modelVersion`, `relationshipProfileCount`, `seed`, `sourceCounts`（表ごとの件数） |
| ドライラン | なし（実行すると必ず置き換える） |
| 注意 | 表は作らない（事前に `alembic upgrade head` か API 起動が要る）。`clear_all` が消すのは事実 15 表のみ。`collaboration_outcome_events`, `profile_views`, `profile_view_consents` は PostgreSQL では `people` 削除の CASCADE で消えるが、SQLite では外部キーが効かないため残るとみられる（12 章 #12）。TSTE 以下の文脈の表には触れない |

根拠: `demo_reset.py:18-24,62-90`。

### 8.2 export_openapi（`services/api/app/commands/export_openapi.py`）

| 項目 | 内容 |
|---|---|
| 使い方 | `python -m app.commands.export_openapi [--output PATH] [--check]` |
| 既定の出力先 | `packages/contracts/openapi.json`（`export_openapi.py:7`） |
| 処理 | `app.main.app.openapi()` を JSON（`ensure_ascii=False`, 2 字下げ, キー順ソート, 末尾改行）にし、UTF-8 の**バイト列**で書く（Windows の CRLF・cp932 対策、`:14-17`） |
| `--check` | ファイルがない・バイトが違う → `SystemExit("OpenAPI artifact is out of date: ...")`。同じなら `OpenAPI artifact is current: ...` |
| 注意 | import 時に `create_app()` が走るため、**その時点の環境変数（と `.env.local`）のフラグで登録されたルートだけ**が出る。コミット済みの `openapi.json` には `/api/v1/dfi`, `/tci`, `/journal`, `/growth`, capability graph のパスがない（12 章 #8） |

### 8.3 projection_review（`services/api/app/commands/projection_review.py`）

| 項目 | 内容 |
|---|---|
| 使い方 | `python -m app.commands.projection_review [--source-system synthetic] [--external-id P001]` |
| 処理 | 外部 ID で中心の人を 1 人だけ特定（0 人・複数は `ValueError`）→ `PersonalNetworkProjectionQueryService.get_for_current_user` でグラフ投影を作る → 審査用の JSON を組み立てる（`:92-180`） |
| 出力 | `artifactVersion: "nc006-gate-b-v1"`, `graphProjection`, `persona`, `review.bounds`（1-hop ≤ 24、teaser ≤ 12、可視 ≤ 80 の判定）, `review.composition`, `review.heroFixtures`（P018, P067）, `review.heroPathAvailable`（P001→P010→P067 の経路）, `review.privacy`（潜在経路の辺に第三者の関係値が載っていないか）, `visibleExternalIdsByPersonId` |
| 書き込み | しない（読み取りのみ） |
| 用途 | CI が `docs/review-artifacts/NC-006-p001-graph-projection.json` と `diff -u` で突き合わせる（`.github/workflows/ci.yml:71-76`）。`make projection-review-p001` で作り直す（`Makefile:63-65`） |

### 8.4 journal_retention / growth_retention / tci_feedback_retention

3 つは同じ骨組みです（`journal_retention.py` と他 2 つの差分は対象ストアと文言だけ）。

| 項目 | journal_retention | growth_retention | tci_feedback_retention |
|---|---|---|---|
| 使い方 | `purge [--days N] [--commit --operator ID]` | 同左 | 同左 |
| 対象 | `journal_entries`（`updated_at` が基準） | `growth_profiles`（`updated_at`） | `tci_feedback`（`updated_at`） |
| 既定の日数 `RETENTION_DAYS` | 365（`app/journal/domain/entry.py:18`、暫定） | 365（`app/growth/domain/profile.py:16`、暫定） | 90（`app/tci/domain/preferences.py:17`） |
| 最小日数 | 1（`MIN_DAYS`） | 1 | 1 |

処理（`journal_retention.py:43-76`）: `cutoff = 今(UTC) - days` → `count_older_than(cutoff)` を表示 → ドライランなら終了 → 0 件なら「nothing to delete.」→ `delete_older_than(cutoff)` → `commit` → ログ `operator %s: deleted %d ...` と `deleted: N ...`。中身や持ち主は読まず、年齢だけで消します。

### 8.5 dfi_policy_copy（`services/api/app/commands/dfi_policy_copy.py`）

| 項目 | 内容 |
|---|---|
| 使い方 | `python -m app.commands.dfi_policy_copy check FILE` |
| 処理 | API と同じ `load_policy_copy` でファイルを検査（DB には触れない） |
| 出力（成功） | `ok: <source_label> / version <source_version>`、`source updated on ..., copied on ...`、`policy <version>: N rules, M delegations. Nothing was changed.`（終了 0） |
| 出力（失敗） | `refused: <どこが悪いか>`（終了 2） |
| 反映 | このコマンドでは反映しない。`NETWORK_COMPASS_DFI_POLICY_FILE` を設定して API を再起動 |

### 8.6 ira_measurement（`services/api/app/commands/ira_measurement.py`）

前提: `NETWORK_COMPASS_IRA_KEY` が 32 バイト以上（なければ使い方の誤り、`:149-155`）。腕の割り当てには `NETWORK_COMPASS_IRA_HOLDOUT_PER_MILLE` を使う。

| サブコマンド | 引数 | 動き | 書き込み |
|---|---|---|---|
| `register` | `--file people.csv [--commit --operator]` | CSV（列は `person_id` だけ、UUID）を読み、`people` に実在するか・`check_registration` で参加資格（雇用区分による群）を確かめる。問題が 1 つでもあれば何も書かない | `ira_participants` に追加（窓の開設は別処理） |
| `revoke` | `--file people.csv [--commit --operator]` | 取り下げた人を外す。開いている窓は数えずに捨てる | `ira_windows`, `ira_participants` から削除 |
| `status` | なし | 群ごとの参加人数、開いている窓・締め切り済みの窓の数、holdout の割合（未設定なら `not set`） | なし |
| `close` | `[--commit --operator]` | 締め切り済み（開設から 14 日以上）の窓をカウンタに畳み込み、窓を消す | `ira_counters` 更新、`ira_windows` 削除 |
| `report` | `[--by-month]` | カウンタを表示。`MIN_CELL = 10` 人未満のセルは `(非表示)`。合計は出さない。期間・群ごとの差（推薦あり − holdout、ポイント） | なし |
| `purge` | `[--include-counters] [--commit --operator]` | PoV 終了時。参加者と窓を消す。カウンタは `--include-counters` のときだけ消す | 削除 |

CSV の検査（`parse_people`, `:113-137`）: 1 行目が厳密に `person_id`、1 行 1 列、UUID として読めること、合計 10,000 行（`ROW_LIMIT`）まで。問題は「行番号＋コード」（`bad_header`, `too_many_rows`, `bad_row`, `bad_person_id`, `bad_csv`, `unknown_person`, `not_eligible`）で表示し、値は出しません。

### 8.7 tste_identity_links（`services/api/app/commands/tste_identity_links.py`）

ログイン（IdP の `sub`）と TSTE データセット上の人を結ぶ表 `tste_identity_links` を、データの持ち主が管理します。

| サブコマンド | 引数 | 動き |
|---|---|---|
| `apply` | `--file links.csv --dataset <カタログ名> [--allow-change] [--commit --operator]` | CSV（列 `subject,person_id`）を読み、`subject` を API と同じ方法で仮名化（`NETWORK_COMPASS_OIDC_ISSUER` と 32 バイト以上の `NETWORK_COMPASS_OIDC_PSEUDONYM_KEY` が必須）。`DEFAULT_CATALOG` のデータセットに実在する人だけ受け付ける。既存のログインの付け替えは `--allow-change` のときだけ |
| `revoke` | `--person-id <id>`（複数可）と／または `--file subjects.csv`（列 `subject`）`[--commit --operator]` | 該当の結び付きを外す |
| `list` | なし | `N linked` と、各行 `person_id  <仮名の先頭 8 文字>...  <作成日>` |

書き込み時は、結び付きの追加・変更・削除の後に TSTE 監査イベント（役割 `admin`、`actor_id = --operator`、`action = MANAGE_IDENTITY_LINKS`、`detail = added-N_changed-N_revoked-N`）を追加し、監査ストアの `commit` で全部を一度に確定します（`:118-135`）。マイグレーション 0013 以降、DB も「1 人に 1 ログイン」を一意索引で強制します。

---

## 9. 合成データ生成

### 9.1 パッケージの構成（`tools/synthetic-data/network_compass_synthetic/`）

| ファイル | 役割 |
|---|---|
| `generator.py` | `generate_dataset(family, seed)` と 3 つの家族の組み立て |
| `models.py` | `SyntheticDataset`, `ScenarioExpectation`, `ValidationCheck`, `ValidationReport`, `DatasetSummary`、`DatasetFamily = "demo" \| "edge_cases" \| "accenture"`（`models.py:21`） |
| `validation.py` | `validate_dataset`（検査）, `summarize_dataset`（要約） |
| `serialization.py` | `to_primitive`（camelCase、UTC の `Z` 付き時刻、UUID は文字列）, `canonical_json`, `write_outputs` |
| `cli.py` / `__main__.py` | `python -m network_compass_synthetic` |

ドメインの型（`app.domain.entities` など）を API から直接 import して使うので、`PYTHONPATH` に `services/api` が必要です（`Makefile:40,43`）。

### 9.2 決定性（シード）

| 定数 | 値 | 根拠 |
|---|---|---|
| `DEFAULT_SEED` | `20_260_809` | `generator.py:31` |
| `REFERENCE_TIME`（生成時刻・基準時刻） | `2026-08-09T12:00:00Z` | `generator.py:35` |
| `UUID_NAMESPACE` | `f4526691-e3cd-5d9d-931c-283b814a9f4f` | `generator.py:36` |
| ID | `uuid5(UUID_NAMESPACE, f"{version}:{seed}:{kind}:{code}")` | `generator.py:447-448` |
| 疑似乱数 | `SHA-256(f"{seed}:{key}")` の先頭 8 バイトを整数にして剰余 | `generator.py:442-444` |

乱数生成器の状態を使わないので、同じシードと版なら常に同じ出力になります。

### 9.3 家族（family）

| 家族 | 版 | 人数・ID | 中身 | 根拠 |
|---|---|---|---|---|
| `demo` | `demo-v0.1.2`（ID 用の版は `demo-v0.1.0`） | 250 人、`P001`〜`P250`。組織 7（TECH 80, STRATEGY 35, INDUSTRY 45, OPERATIONS 30, PEOPLE 20, GLOBAL 25, CORPORATE 15） | コミュニティ 8、活動 6、スキル 10、プロジェクト（標準 12 件ほか）、交流イベント。P201〜P225 は入社 20〜170 日（P201 卒 30 日、P202 経験者 45 日）、それ以外は 365〜1825 日前。P053・P202・P248 はアバターなし、P249 は長い名前 | `generator.py:32-33,46-89,525-575` |
| `edge_cases` | `edge-cases-v0.1.0` | demo のうち、シナリオ期待値に名前が出る人だけ | demo から人・所属・イベント（参加者が全員選ばれた人のもの）を抜き出す | `generator.py:34,1268-1337` |
| `accenture` | `accenture-v0.1.2` | 40 人、`A001`〜`A040`。組織 4（ACN_TECH 12, ACN_STRAT 8, ACN_IND 10, ACN_CORP 10） | A036〜A038 は新入社員、A021/25/27/32/34/39/40 は写真なし（`/avatars/aNNN.jpg` を使わない）。A039・A040 は交流なし。シナリオ期待値は空 | `generator.py:92-101,1340-1458,1905-1909` |

人の外部 ID は `ExternalIdentifier("synthetic", <code>)` で、API の開発用ペルソナ解決（4.2）はこれを使います。コードの既定ペルソナ `A001` は `accenture` 家族、Compose と CI の `P001` は `demo` 家族です。

### 9.4 生成の手順（demo）

`_DemoBuilder.build()`（`generator.py:483-503`）:

1. 組織（`_build_organization_units`）→ 人（`_build_people`、番号で組織を割り当て、役職・等級・勤務地はハッシュで選ぶ）。
2. 文脈の事実（`_build_context_facts`, `:577-`）: コミュニティ・活動・スキル・プロジェクトと、その所属・宣言・参加。
3. 交流の事実（`_build_interaction_facts`, `:876-`）: P001 の 40 人の相手（親しい・活発・弱い・休眠・再会の混合）、P010 経由の P067 への 2-hop 経路（`PATH-P010-P067`）、P102 の再会（`P001-P102-RECONNECTED-COFFEE`）、1 対 1 の昼食・大人数イベントのみ・古いプロジェクトなどの端のケース。
4. シナリオ期待値（`_build_scenario_expectations`, `:1130-`）: 検査のための別の目録。**関係状態を事実として保存しない**（DB に入るのは事実だけ。`demo_reset` も期待値は読み込まない）。

### 9.5 検査（`validation.py:174-870`）

- 各検査は `PASS` / `FAIL` とメッセージ・詳細を持ち、`structural_checks_passed = 全部が FAIL でない`（`validation.py:863`）。
- demo の主な検査: `AC-S02`（250 人）、`AC-S03`（組織の構成）、`RECENT_JOINERS`（180 日以内の入社 20〜30 人、卒・経験者の両方）、`AC-S04`（P001 の直接の相手がちょうど 40 人）、`P001_TWO_HOP_REACH`（2-hop が 40〜60 人）、`P001_MIXED_FACT_PATTERN`、`P201_GRADUATE_PERSONA`、`P202_EXPERIENCED_PERSONA`、`EDGE_CASE_COVERAGE`、`AC-S10`、`AC-S08-S09`、`P018_DORMANT_FACT_PATTERN`、`P018_SHARED_PROJECT_FACTS`、`P102_RECONNECTED_FACT_PATTERN`。
- 端のケース: `DIGITAL_ONLY_CLOSE`, `ANALOG_ONLY_CLOSE`, `SAME_COMMUNITY_NO_INTERACTION`, `SAME_ACTIVITY_NO_INTERACTION`, `LARGE_EVENT_ONLY`, `ONE_TO_ONE_LUNCH`, `ONE_SIDED_DIRECTION`, `RECIPROCAL_DIRECTION`, `OLD_PROJECT`, `MISSING_ANALOG`, `NEW_JOINER_PERSONAS`, `MULTIPLE_ORG_CONTEXT`, `DUPLICATE_ANALOG`, `NO_NETWORK`, `LONG_NAME`, `MISSING_AVATAR`。
- 安全の検査: `SYNTHETIC_IDENTITIES`、`PRIVACY_FIELDS`（`audiobody`, `bluetoothproximity`, `emailbody`, `gpslocation`, `messagebody`, `privateaudio`, `transcript` という鍵が出力に一つもないこと、`validation.py:48-56`）。
- 関係エンジンとの突き合わせ: `RELATIONSHIP_ENGINE_DIGITAL_ONLY_CLOSE`, `…_ANALOG_ONLY_CLOSE`, `…_CONTEXT_ONLY_NONE`, `…_LARGE_EVENT_MINIMAL`, `…_RECIPROCITY`, `…_MISSING_ANALOG_CONFIDENCE`, `…_P001_MIXED_RELATIONSHIPS`, および期待状態を持つシナリオごとの `RELATIONSHIP_ENGINE_<code>`。
- 必須のシナリオコード 21 個（`REQUIRED_SCENARIO_CODES`, `validation.py:26-47`）。

### 9.6 出力（CLI）

- `python -m network_compass_synthetic --family demo|edge_cases [--seed N] --output DIR`（**`accenture` は選べない**、`cli.py:10-19`）。
- `DIR/dataset.json`, `DIR/summary.json`, `DIR/validation-report.json` を UTF-8 で書く（`serialization.py:60-78`）。標準出力に `{outputs, summary}`。検査に 1 つでも `FAIL` があれば終了コード 1。
- `make synthetic-demo` / `make synthetic-edge-cases` は `tools/synthetic-data/output/<family>/` に書く（Git では無視）。

---

## 10. 境界の試験と品質ゲート

### 10.1 文脈間の import 規則（`services/api/tests/test_context_boundaries.py`）

AST で `app/` 配下の全 `.py` の import を読み、モジュールを次の種類に分けて許可表と照らします。

| 種類 | 判定（`module_kind`, `:26-47`） | import してよい先（`allowed_targets`, `:66-75`） |
|---|---|---|
| 文脈本体 `tste` / `dfi` / `tci` / `journal` / `growth` | `app.<ctx>.…` | 自分の文脈と外部ライブラリだけ（さらに厳しい規則は各文脈の試験） |
| 文脈のアダプタ `adapter:<ctx>` | `app.api.routes.<ctx>[_…]`, `app.infrastructure.persistence.<ctx>[_…]`, `app.commands.<ctx>_…` | Network 側（other）、外部、自分の文脈、自分のアダプタ |
| 組み立ての根 | `main.py`, `api/router.py` | other・外部・全アダプタ（文脈本体は不可） |
| Network 側（other） | それ以外 | other と外部だけ |

試験は「走査が全種類を見ていること」「全ファイルが違反しないこと」「検出器が正しく旗を立てること」（例 45 件）を確かめます（`:92-187`）。

### 10.2 IRA の島（`services/api/tests/test_ira_boundary.py`）

- 測定のモジュール（`app.domain.effect_measurement`, `app.application.effect_measurement`, `app.infrastructure.persistence.ira`, `app.commands.ira_measurement`）を import してよいのは、その 4 つと `application/measurement_gate.py` だけ（`:15-29,67-73`）。
- `IraParticipantRecord` などの名前を書いてよいのは `models.py` と `persistence/ira.py` だけ（`:21,37,76-80`）。
- ゲート（`app.application.measurement_gate`）を使ってよいのは `api/dependencies.py`, `api/routes/recommendations.py`, `api/routes/interactions.py` だけ（`:31-35,102-104`）。
- ゲートの公開メソッドはちょうど 2 つで人の ID 以外を受け取らないこと、ルートが渡すのは `current_person_id` だけであること、純粋な中核が保存・配信の層を import しないこと、API ルート・推薦・交流のコードが `effect_measurement` / `ira_` という文字列を含まないこと、なども確かめます（`:83-189`）。

### 10.3 文脈ごとの境界試験

| 試験 | 規則 |
|---|---|
| `tests/tste/test_boundary.py` | `app/tste` は標準ライブラリ・`pydantic`・`app.tste` だけを import。`__import__` / `import_module` の呼び出し禁止。ソースに `relationship_strength` を含まない（HC-T2） |
| `tests/dfi/test_boundary.py` | 同様の許可表。さらに `smtplib`, `httpx`, `urllib`, `teams`, `outlook`, `power_automate`, `webhook` の語を含まない。`relationship_strength`, `two_hop`, `contact_history`, `second_brain` を含まない |
| `tests/tci/test_boundary.py` | 同様の許可表。`relationship_strength`, `two_hop`, `contact_history`, `social_memory` を含まない |
| `tests/journal/test_journal_boundary.py`, `tests/growth/test_growth_boundary.py` | 同様の許可表と禁止語。項目が他人・点数・タグを持てないこと、読み手になりうる役割名を enum が持たないこと |

### 10.4 マイグレーションとモデルの差

7 章末尾のとおり（`tests/migrations/test_migrations_match_models.py`）。加えて `tests/migrations/test_identity_links_one_login_per_person.py` が 0013 を確かめます。

### 10.5 CI（`.github/workflows/ci.yml`）

起動条件: すべての pull request と `main` への push。権限は `contents: read`。

**frontend ジョブ**（ubuntu-latest、pnpm 10.34.5、Node 24）

| 順 | 手順 | 内容 |
|---|---|---|
| 1 | `pnpm install --frozen-lockfile` | |
| 2 | `pnpm api-types:check` | `openapi-ts` で `packages/contracts/openapi.json` から `apps/web/lib/api/generated` を作り、prettier をかけ、`git diff --exit-code` で差がないこと |
| 3 | `pnpm format:check:js` | prettier の確認（対象は `package.json`, `pnpm-workspace.yaml`, `playwright.config.ts`, `apps/web/**`, `tests/e2e/**`, `ci.yml`） |
| 4 | `pnpm lint:web` | `eslint . --max-warnings=0` |
| 5 | `pnpm typecheck:web` | `tsc --noEmit` |
| 6 | `pnpm test:web` | `vitest run` |
| 7 | `pnpm build:web` | `next build` |

**backend ジョブ**（PostgreSQL 17 alpine をサービスで起動、`DATABASE_URL` を設定、Python 3.13、uv 0.11.16）

| 順 | 手順 |
|---|---|
| 1 | `uv --directory services/api sync --frozen` |
| 2 | `ruff format --check . ../../tools/synthetic-data` |
| 3 | `ruff check . ../../tools/synthetic-data` |
| 4 | `mypy app tests ../../tools/synthetic-data/network_compass_synthetic ../../tools/synthetic-data/tool_tests`（strict） |
| 5 | `pytest`（`tests` と `tools/synthetic-data/tool_tests`。PostgreSQL 統合試験は `POSTGRES_TEST_URL` 未設定で skip） |
| 6 | `make openapi-check` |
| 7 | `make synthetic-demo` |
| 8 | `alembic upgrade head`（PostgreSQL） |
| 9〜10 | `make demo-reset-host` を 2 回（冪等の確認） |
| 11 | `projection_review --source-system synthetic --external-id P001 > /tmp/...json` |
| 12 | `diff -u docs/review-artifacts/NC-006-p001-graph-projection.json /tmp/...json` |
| 13 | `alembic check`（モデルとマイグレーションの差がないこと） |
| 14 | `alembic current` |
| 15 | `python -m app.infrastructure.database`（接続確認） |

**compose-e2e ジョブ**

| 順 | 手順 |
|---|---|
| 1 | pnpm と依存のインストール、`playwright install --with-deps chromium` |
| 2 | `docker compose up --build --wait` |
| 3 | `docker compose exec -T api alembic upgrade head` |
| 4 | `docker compose exec -T api python -m app.commands.demo_reset --family demo` |
| 5 | `PLAYWRIGHT_EXTERNAL_SERVERS=1 pnpm test:e2e` |
| 失敗時 | `docker compose logs --no-color` |
| 常に | `docker compose down --volumes` |

### 10.6 Makefile（`Makefile`）

| ターゲット | 中身 |
|---|---|
| `install` | `corepack pnpm install --frozen-lockfile` と `uv sync --frozen` |
| `start` / `stop` | `docker compose up --build` / `docker compose down` |
| `dev-web` / `dev-api` | `pnpm dev:web` / `uvicorn app.main:app --reload --host 0.0.0.0 --port 8000` |
| `format` / `format-check` | prettier と ruff format |
| `lint` | eslint と ruff check |
| `typecheck` | tsc と mypy（CI と同じ範囲） |
| `test` | vitest と pytest |
| `synthetic-demo` / `synthetic-edge-cases` | 合成データを `tools/synthetic-data/output/<family>` に出す |
| `build` / `e2e` | `pnpm build:web` / `pnpm test:e2e` |
| `db-check` | Compose の api で `python -m app.infrastructure.database` |
| `demo-reset` | db を起動 → api をビルド → `alembic upgrade head` → `demo_reset --family demo`（Compose 内） |
| `demo-reset-host` | ホストで `demo_reset --family demo` |
| `projection-review-p001` | `demo-reset` の後、審査用 JSON を `docs/review-artifacts/` に書く |
| `openapi` / `openapi-check` | `export_openapi` / `--check` |
| `api-types` / `api-types-check` | 生成型の作成 / 差分確認 |
| `migrate` / `migrate-current` | Compose の api で `alembic upgrade head` / `alembic current` |
| `check` | `format-check lint typecheck test openapi-check api-types-check build` |

### 10.7 Docker と Compose

**API イメージ**（`services/api/Dockerfile`）: uv 0.11.16 のイメージから `uv`/`uvx` をコピー → `python:3.13-slim-bookworm`（digest 固定）。`uv sync --frozen --no-dev --no-install-project` で本番依存だけ入れ、`alembic.ini`・`migrations`・`app`・`network_compass_synthetic` をコピー。`EXPOSE 8000`、起動は `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000`。

**Web イメージ**（`apps/web/Dockerfile`）: `node:24-bookworm-slim`（digest 固定）、pnpm 10.34.5、`NEXT_TELEMETRY_DISABLED=1`。依存インストール → `pnpm --filter @network-compass/web build` → 実行段で `NODE_ENV=production`、`node_modules` と `apps/web` をコピーし、`pnpm --filter @network-compass/web start`（`next start --hostname 0.0.0.0`）。`next.config.ts` は `output: "standalone"` だが、イメージは standalone の `server.js` ではなく `next start` を使う。

**Compose**（`docker-compose.yml`）:

| サービス | 内容 |
|---|---|
| `db` | `postgres:17-alpine`（digest 固定）、ヘルスチェック `pg_isready`（5 秒間隔、10 回）、ボリューム `postgres_data` |
| `api` | `db` が healthy になってから起動。`DATABASE_URL` は db を指す。`NETWORK_COMPASS_DEVELOPMENT_PERSONA` 既定 `P001`。機能フラグ 7 つはシェルか `.env` にあるときだけ渡す。ヘルスチェックは `urllib` で `/health`（5 秒、12 回、開始猶予 5 秒） |
| `web` | `api` が healthy になってから起動。`NETWORK_COMPASS_API_INTERNAL_URL=http://api:8000`、`NETWORK_COMPASS_ALLOWED_ORIGINS` 既定 `http://127.0.0.1:3000,http://localhost:3000`（未コミットの変更）、機能フラグ 7 つ。ヘルスチェックは `fetch('http://127.0.0.1:3000')` |

Compose の api は `NETWORK_COMPASS_ENVIRONMENT` を渡さないので `development`、web は `production` ビルドです。そのため Compose 上では TSTE・DFI など文脈の画面は BFF が demo ヘッダーを拒み（401 `AUTH_NOT_CONFIGURED`）、データが出ません（`.env.example:15-18` の注記と一致）。

### 10.8 Playwright（`playwright.config.ts`）

- `testDir: ./tests/e2e`、`fullyParallel: true`、`trace: on-first-retry`。
- プロジェクトは 2 つ: `screens`（`capture-writes.spec.ts` 以外）と、`screens` の後に走る `writes`（`capture-writes.spec.ts` だけ。P018 を「再会」に変えて他の画面の前提を壊すため最後に回す）。
- `PLAYWRIGHT_EXTERNAL_SERVERS=1` でなければ `pnpm dev:web`（`E2E_BASE_URL`）と `pnpm dev:api`（`E2E_API_BASE_URL/health`）を起動し、各 120 秒待つ。

### 10.9 API 型の生成（`apps/web/openapi-ts.config.ts`）

`@hey-api/openapi-ts` 0.99.0 で、入力 `../../packages/contracts/openapi.json`、出力 `lib/api/generated`、プラグイン `@hey-api/typescript`（型のみ）。

### 10.10 ローカル開発（Docker なし）

`dev.ps1` は `DATABASE_URL=sqlite+pysqlite:///network_compass_dev.db`、`PYTHONPATH=services/api;tools/synthetic-data` にして、`scripts/dev_db_init.py`（`Base.metadata.create_all` だけ。Alembic は使わない）で表を作り、`python -m app.commands.demo_reset`（既定の `demo` 家族）でシードし、API を `uvicorn --reload`、Web を `pnpm dev` で起動します。Web には `NETWORK_COMPASS_ALLOWED_ORIGINS='http://localhost:3000,http://127.0.0.1:3000'` を設定します（`dev.ps1` の 60 行目以降）。`-Reset` で DB ファイルを消してやり直し、`-Seed` でシードだけやり直し。

---

## 11. 定数・設定値一覧

| 定数 | 値 | 意味 | 根拠 |
|---|---|---|---|
| `AUTH_MODES` | `("demo","oidc")` | 本人確認の方式 | `settings.py:53` |
| `DEFAULT_ALGORITHMS` | `("RS256","ES256")` | 既定の許可 alg | `settings.py:54` |
| `MIN_IRA_KEY_BYTES` | 32 | IRA 鍵の最小長 | `settings.py:37` |
| 既定 CORS | `http://localhost:3000` | | `settings.py:88` |
| 既定ペルソナ | `A001` | | `settings.py:87` |
| `MAX_TOKEN_CHARS`（API） | 8192 | Bearer の最大長 | `auth/oidc.py:21` |
| `MAX_GROUPS` / `MAX_GROUP_CHARS` | 100 / 128 | groups の件数・長さ | `auth/oidc.py:22-23` |
| `MAX_SUBJECT_CHARS` | 256 | `sub` の最大長 | `auth/oidc.py:24` |
| `FORBIDDEN_ALGORITHMS` | `none`, `None`, `NONE`, 空 | | `auth/oidc.py:25` |
| `leeway_seconds` | 30（0〜60） | 時刻の猶予 | `auth/oidc.py:40,47` |
| `MIN_RSA_BITS` | 2048 | | `auth/jwks.py:36` |
| `MAX_JWKS_BYTES` | 65536 | | `auth/jwks.py:37` |
| `MAX_KEYS` | 50 | | `auth/jwks.py:38` |
| JWKS タイムアウト | 5.0 秒 | | `auth/jwks.py:53` |
| JWKS キャッシュ / 最短再取得 | 3600 秒 / 60 秒 | | `auth/jwks.py:88-89` |
| 仮名化鍵の最小長 `MIN_KEY_BYTES` | 32 | | `auth/pseudonym.py:10` |
| 仮名の形 | `u-` + HMAC-SHA256 16 進の先頭 32 文字 | | `auth/pseudonym.py:18-19` |
| `SESSION_COOKIE` | `nc_session` | | `identity-forward.ts:10` |
| `LOGIN_COOKIE` / パス | `nc_login` / `/api/session` | | `oidc-login.ts:9-10` |
| `LOGIN_TTL_SECONDS` | 600 | | `oidc-login.ts:11` |
| `MIN_SESSION_SECONDS` / `MAX_SESSION_SECONDS` | 60 / 28800 | セッション Cookie の寿命の下限・上限 | `oidc-login.ts:12-13` |
| `MAX_TOKEN_CHARS`（Web） | 3800 | Cookie に入れるトークンの最大長 | `oidc-login.ts:15` |
| `MAX_RESPONSE_CHARS` | 16384 | トークン応答の最大長 | `oidc-login.ts:16` |
| `TOKEN_TIMEOUT_MS` | 5000 | トークン交換のタイムアウト | `oidc-login.ts:17` |
| `state` / `verifier` | 24 / 48 バイトの乱数 | PKCE | `oidc-login.ts:124-125` |
| `safeReturnTo` 最大長 | 200 | | `oidc-login.ts:88` |
| `code` 最大長 | 2048 | | `oidc-login.ts:246` |
| BFF 既定 API URL | `http://127.0.0.1:8000` | | `api-proxy.ts:5` |
| 監査 `limit` | 既定 100、1〜200 | | `audit-route.ts:6-9` |
| 要求 ID | `req_` + uuid4 の hex | | `main.py:36,141` |
| 閲覧記録の間引き | 3600 秒 | 同じ組の記録は 1 時間に 1 回 | `repositories.py:955` |
| 閲覧一覧の期間 | 30 日（最大 50 件） | | `repositories.py:956,1017` |
| `RETENTION_DAYS`（Journal / Growth / TCI 反応） | 365 / 365 / 90 | 保持日数（Journal・Growth は暫定） | `journal/domain/entry.py:18`, `growth/domain/profile.py:16`, `tci/domain/preferences.py:17` |
| 保持コマンドの `MIN_DAYS` | 1 | | `commands/journal_retention.py:24` |
| `WINDOW_DAYS`（IRA） | 14 | 観察窓の日数 | `domain/effect_measurement.py:22` |
| `MIN_CELL`（IRA） | 10 | 報告で隠すセルの人数 | `domain/effect_measurement.py:23` |
| `PER_MILLE` | 1000 | | `domain/effect_measurement.py:25` |
| `MIN_KEY_BYTES`（IRA） | 32 | | `domain/effect_measurement.py:26` |
| `ROW_LIMIT`（ira_measurement） | 10000 | CSV の行上限 | `commands/ira_measurement.py:41` |
| `MAX_FILE_BYTES`（ira_measurement, tste_identity_links） | 2 MiB | 入力ファイル上限 | `ira_measurement.py:40`, `tste_identity_links.py:36` |
| `HIDDEN` | `(非表示)` | 報告の隠しセル表示 | `ira_measurement.py:45` |
| 終了コード | 0 / 1 / 2 | 成功 / 使い方 / 拒否 | 各コマンド |
| `DEFAULT_SEED` | 20260809 | 合成データ | `generator.py:31` |
| `REFERENCE_TIME` | 2026-08-09 12:00 UTC | 合成データ | `generator.py:35` |
| projection_review の上限 | 1-hop 24 / teaser 12 / 可視 80 | | `commands/projection_review.py:148-153` |
| SQLite の接続待ち | 30 秒 | ファイル DB | `database.py:45` |
| CI のツール版 | pnpm 10.34.5 / Node 24 / Python 3.13 / uv 0.11.16 / PostgreSQL 17-alpine | | `ci.yml:20,24,56,60,38` |

---

## 12. コードから読み取れない点・気づいた不整合

直してはいません。番号は返信の要約と対応します。

1. **（2026-12-28 にマイグレーション 0023 と CHECK 制約の比較試験で解消）`interaction_type` の CHECK 制約の差**: モデルの Enum には `MENTORING_SESSION` があり（`app/domain/enums.py:53`）、API も受け付ける（`app/application/interactions.py:31`, `app/models/interactions.py:19`）が、マイグレーション 0002 の CHECK 制約の値一覧に `MENTORING_SESSION` がなく（`20260809_0002_nc005_persistence.py` の `interaction_type`）、後のマイグレーションでも直していない。マイグレーションで作った PostgreSQL では、この種類の交流の保存が CHECK 違反になり 500 `INTERNAL_ERROR` になると読める（`create_all` で作った DB では起きない）。モデル差の試験は表と列しか見ず（`test_migrations_match_models.py:29-44`）、`alembic check` も非ネイティブ Enum の CHECK は比べないとみられるため、CI では見つからない。実際の DB で確かめてはいない。
2. **スキーマを作る経路が 3 つある**: Alembic（Docker の起動コマンド、`services/api/Dockerfile:25`）、lifespan の `create_all`、lifespan の生 `ALTER TABLE person_skills ADD COLUMN is_public ...`（`main.py:54-69,105-112`）。後の 2 つは本番でも毎回走り、失敗は警告ログだけで飲み込む。`dev.ps1` は `create_all` だけで Alembic を使わない。0017 の docstring は「モデルにはあったがマイグレーションがなかった」状態がこの経路の差で生まれたと書いている。
3. **Network 本体には本番の本人確認の道がない**: `resolve_current_person_id` は本番で常に 401（`api/dependencies.py:35-40`）で、OIDC を使う分岐がない。さらに BFF の本体ルートは本人のヘッダーを何も転送しない（`proxyNetworkCompassApi` / `proxyWrite`）ので、画面は常に API 側の既定ペルソナ（コード既定 `A001`、Compose `P001`）として動く。
4. **Web のログインは TSTE・DFI しか見ない**: `loginConfig()` は `TSTE_AUTH` か `DFI_AUTH` が `oidc` のときだけ有効（`oidc-login.ts:59-62`）。TCI・Journal・Growth だけを `oidc` にした場合、ログインの入口がなく `nc_session` を得られないので、それらの画面は常に 401 になると読める。
5. **Web と API で方式の判定が違う**: Web は `oidc` 以外の値（綴り違いを含む）をすべて `demo` とみなす（`identity-forward.ts:13-21`）が、API は不正値で起動しない。また Web と API の `*_AUTH` は別々に設定されるため、片方だけ `oidc` にすると噛み合わない（例: Web が oidc で API が demo だと Actor ヘッダーが転送されず、DFI 等は 401 `<P>_IDENTITY_REQUIRED`）。
6. **TSTE の demo だけ緩い**: TSTE は役割ヘッダーがなければ `pl` とみなし、Actor なしでも通す（`routes/tste.py:160-163`）。DFI・TCI・Journal・Growth は役割と Actor の両方を要求する。
7. **CORS の設定が API の実際のメソッド・ヘッダーと合わない**: `allow_methods` は `GET, POST, OPTIONS`、`allow_headers` は `Accept, Content-Type, X-Network-Compass-Persona` だけ（`main.py:128-134`）。API には PUT・PATCH・DELETE のルートがあり、`Authorization` や `X-<Ctx>-Role` も使う。BFF 経由（サーバー間）では影響しないが、ブラウザから API を直接呼ぶと通らない。意図かどうかはコードからは分からない。
8. **OpenAPI がフラグに依存する**: `export_openapi` は `app.main` の import 時の環境（`.env.local` を含む）で登録されたルートだけを書く。コミット済みの `packages/contracts/openapi.json` には DFI・TCI・Journal・Growth・Capability Graph のパスがなく、生成型（`apps/web/lib/api/generated`）もそれらを含まない。開発者の `.env.local` でフラグを立てたまま `make openapi` を実行すると内容が変わり、CI の `openapi-check` と食い違う。
9. **`.env.example` の IRA の説明が実装と違う**: 「Used by the offline command only」（`.env.example:41`）とあるが、API の `MeasurementGate` も `NETWORK_COMPASS_IRA_KEY` と `NETWORK_COMPASS_IRA_HOLDOUT_PER_MILLE` を読み、推薦一覧と交流記録の要求の中で書き込む（`application/measurement_gate.py:35-45`）。
10. **マイグレーションのファイル名の日付と Create Date が違う**: 0020（`20261203` / 2026-12-15）、0021（`20261204` / 2026-12-16）、0022（`20261205` / 2026-12-17）。revision ID はファイル名側の日付。
11. **`.env.local` は本番でも読まれる**: `settings.py:7-21` は環境を問わず `services/api/.env.local` を読む（既存の環境変数は上書きしない）。本番のイメージには `.env.local` をコピーしていない（`services/api/Dockerfile:18-21`）ので、Docker 経由では実害はないとみられる。
12. **SQLite では外部キーが効かない**: `PRAGMA foreign_keys=ON` を設定しないため、`ON DELETE CASCADE` / `SET NULL` が効かないとみられる。`demo_reset` の `clear_all` は事実 15 表しか消さないので、SQLite の開発 DB（`dev.ps1`）では `collaboration_outcome_events`・`profile_views`・`profile_view_consents` に旧データ（存在しない人を指す行）が残りうる。PostgreSQL では `people` 削除の CASCADE で消える。
13. **測定ゲートが要求のセッションをコミットする**: `MeasurementGate` は要求と同じセッションで `commit()` / `rollback()` する（`measurement_gate.py:58,62,65,74,76`）。その時点で同じセッションに未確定の変更があれば一緒に確定・破棄される。現状のルートの順序で問題が起きるかは、この章の範囲では確かめていない。
14. **Web のイメージが standalone 出力を使っていない**: `next.config.ts` は `output: "standalone"` だが、Dockerfile は `next start` で起動し、`node_modules` を丸ごとコピーしている（`apps/web/Dockerfile:28-35`）。Next.js はこの組み合わせで警告を出すことがある。意図は不明。
15. **TSTE の監査ルートだけ `limit` を検査しない**: TCI・Journal・Growth は `auditTarget` で 1〜200 に限るが、TSTE は文字列をそのまま渡す（`app/api/tste/audit/route.ts:5-11`）。API 側の検査に任せていると思われる。
16. **BFF が API の応答ヘッダーを落とす**: 汎用中継は `content-type: application/json` 以外のヘッダーを返さないので、`X-Request-ID` がブラウザに届かない（本文の `requestId` は届く）（`api-proxy.ts:24-30`）。
17. **`/health` は DB を見ない**: Compose の api のヘルスチェックはこれを使うため、DB が落ちていても healthy になる（`routes/health.py:14-15`）。
18. **`tste_identity_links list` の説明と出力**: ヘルプは「no logins are shown」だが、各行に仮名の先頭 8 文字（`u-` を含む）を表示する（`tste_identity_links.py:69,228-230`）。仮名であってログイン ID そのものではない。
19. **既定ペルソナと既定データの家族が違う**: コードの既定ペルソナ `A001` は `accenture` 家族の人だが、`demo_reset` の既定は `demo` 家族（P001〜P250）。Compose はこれを `P001` で上書きしている（`docker-compose.yml:33-35`）。`accenture` は `demo_reset` で検査を通さず、合成データの CLI では選べない（`cli.py:13-16`）。
20. **`.env.example` に `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH` がない**: Compose はこの変数を api・web の両方に渡し、API・Web とも読むが、例のファイルの機能フラグ一覧（`.env.example:19-23`）にはない。
21. **調べた時点の作業ツリーの状態**: `docker-compose.yml`（web の `NETWORK_COMPASS_ALLOWED_ORIGINS` 既定値の追加）、`apps/web/next-env.d.ts`、`tests/e2e/tste-demo.spec.ts`、`tests/e2e/v7-flagged.spec.ts` にコミット前の変更があり、`playwright.tmp.config.ts` は未追跡。この章はその作業ツリーを読んで書いた。
22. **`payload` 列の中身はこの章では確認していない**: TSTE・DFI・各監査表の `payload`（TEXT）はドメイン型の直列化だと読めるが、形式（JSON のキーなど）は各文脈の章で確かめる必要がある。`collaboration_outcome_events.team_member_ids` / `context_skill_ids` の文字列形式も同様。
