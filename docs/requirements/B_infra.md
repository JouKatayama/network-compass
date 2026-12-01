# B. プラットフォーム・永続化・運用・認証 要件（ソースコードからの逆引き）

対象: `services/api/app/{settings,main}.py`, `auth/`, `infrastructure/`, `migrations/`, `commands/`, IRA計測（`domain|application/effect_measurement.py`, `measurement_gate.py`）, `tools/synthetic-data`, 開発・CI基盤、アーキテクチャテスト。
パスは `services/api/` 起点で省略表記する場合は `app/...`（= `services/api/app/...`）とする。種別タグ: [機能][データ][API][制約・不変条件][非機能][エラー処理][プライバシー][運用][設定]

---

## 1. 設定（環境変数・ApiSettings）

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-001 | システムは `NETWORK_COMPASS_ENVIRONMENT` で実行環境を `development` / `test` / `production` のいずれかに設定できなければならない。それ以外の値は起動時に ValueError で拒否する。未設定時は `development`（前後空白は除去）。 | 既定 `development` | app/settings.py:78-81,141-152 | [設定][エラー処理] |
| INF-002 | `NETWORK_COMPASS_DEVELOPMENT_PERSONA` で開発用ペルソナ外部IDを設定できなければならない。既定は `A001`、空文字は拒否する。（.env.example の例は `P001`） | 既定 `A001` | app/settings.py:87,153-155 | [設定] |
| INF-003 | `NETWORK_COMPASS_CORS_ORIGINS`（カンマ区切り）でCORS許可オリジンを指定できなければならない。既定は `http://localhost:3000`。空要素は無視し、有効なオリジンが0件なら起動時に拒否する。 | 既定 `http://localhost:3000` | app/settings.py:88,156-165 | [設定][エラー処理] |
| INF-004 | 機能フラグ `NETWORK_COMPASS_TSTE_V3_SCENARIOS`（TSTE新シナリオ, ADR-013/DR-08）、`..._TSTE_CAPABILITY_GRAPH`（ADR-015）、`..._DFI`（ADR-018）、`..._DFI_ANALYTICS`、`..._TCI`（ADR-017）は、値が `1`/`true`/`yes`/`on`（大文字小文字不問・前後空白除去）のときのみ有効とし、未設定・その他の値では無効（既定オフ）でなければならない。 | 既定すべて False | app/settings.py:89-100,170-184 | [設定][制約・不変条件] |
| INF-005 | `NETWORK_COMPASS_DFI_MIN_CELL` は未設定なら None（未決定）とし、設定する場合は2以上の整数でなければならない。整数でない値・2未満は起動時に ValueError。 | 最小値 2、既定 None | app/settings.py:24-34,97-98,182 | [設定][エラー処理] |
| INF-006 | `NETWORK_COMPASS_TSTE_AUTH` / `..._DFI_AUTH` / `..._TCI_AUTH` は `demo` または `oidc`（小文字化して判定）のみ受け付け、他の値は起動時に拒否しなければならない。未設定は None。 | AUTH_MODES=("demo","oidc") | app/settings.py:53-63,104-106,185-187 | [設定][エラー処理] |
| INF-007 | 本番環境（production）では、いずれかのコンテキスト（TSTE/DFI/TCI）の認証モードが `demo` の場合、ApiSettings の生成を ValueError で拒否しなければならない（デモIDは本番で有効化不可）。 | "the demo identity cannot be enabled in production" | app/settings.py:126-131 | [制約・不変条件][エラー処理] |
| INF-008 | `NETWORK_COMPASS_OIDC_JWKS_URL` は設定する場合 `https://` で始まらなければならない（空は可＝検証器なし）。 | https のみ | app/settings.py:109-110,132-133 | [設定][制約・不変条件] |
| INF-009 | `NETWORK_COMPASS_OIDC_GROUPS_CLAIM`（グループを列挙するトークンクレーム名）の既定は `groups`、空ならば既定を使い、指定時は1〜64文字でなければならない。 | 既定 `groups`, 1〜64文字 | app/settings.py:113,134-135,191-192 | [設定] |
| INF-010 | `NETWORK_COMPASS_OIDC_ALGORITHMS`（カンマ区切り）の既定は `RS256,ES256`。空要素は無視し、全体が空なら既定にフォールバックする。 | 既定 ("RS256","ES256") | app/settings.py:54,111,193-198 | [設定] |
| INF-011 | `NETWORK_COMPASS_OIDC_ISSUER` / `..._AUDIENCE` / `..._JWKS_URL` / `..._PSEUDONYM_KEY` は前後空白を除去して読み込み、既定は空文字でなければならない。 | 既定 "" | app/settings.py:107-110,188-190,199 | [設定] |
| INF-012 | `oidc_pseudonym_key` と `ira_key`（秘密値）は dataclass の `repr` に含めてはならない（ログ流出防止）。 | field(repr=False) | app/settings.py:114-117 | [プライバシー][非機能] |
| INF-013 | `NETWORK_COMPASS_IRA_KEY` を設定する場合は UTF-8 で32バイト以上でなければならない。短い場合は ApiSettings 生成時に ValueError。未設定（空）は許容する。 | MIN_IRA_KEY_BYTES=32 | app/settings.py:37,136-137,200 | [設定][制約・不変条件] |
| INF-014 | `NETWORK_COMPASS_IRA_HOLDOUT_PER_MILLE`（比較群＝推薦を見せない群の割合、千分率）は未設定なら None（既定なし）、設定する場合は0〜1000の整数でなければならない。非整数・範囲外は拒否する。 | 0〜1000, 既定 None | app/settings.py:40-50,118-120,138-139,201 | [設定][エラー処理] |
| INF-015 | `NETWORK_COMPASS_TSTE_ROLE_MAP` / `..._DFI_ROLE_MAP` / `..._TCI_ROLE_MAP` は `group=role,group=role` 形式でIdPグループ→各コンテキストのロールを対応付けられなければならない。要素の前後空白は除去し、`=` 欠落や group/role が空の要素が1つでもあれば（無視せず）起動を停止する。 | 形式 `group=role` | app/settings.py:66-75,121-123,202-204 | [設定][エラー処理] |
| INF-016 | `services/api/.env.local` が存在する場合、各行 `KEY=VALUE`（空行・`#`行・`=`なしの行は無視）を読み込み、既に環境変数に存在するキーは上書きしてはならない（実環境変数が優先）。 | UTF-8, 値は strip | app/settings.py:7-21 | [設定] |
| INF-017 | `DATABASE_URL` 環境変数でDB接続先を指定できなければならない。未設定時の既定は `postgresql+psycopg://network_compass:network_compass_local@localhost:5432/network_compass`。 | 既定値左記 | app/infrastructure/database.py:10-12,30-31 | [設定] |

## 2. アプリ起動・共通HTTP挙動（main.py）

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-020 | APIは FastAPI アプリ（title `Network Compass API`, version `0.1.0`）として `create_app()` で生成され、モジュール読込時に `app = create_app()` が作られなければならない。 | | app/main.py:69-115,214 | [機能] |
| INF-021 | 本番環境で TSTE/DFI/TCI のいずれかが `oidc` に設定されているのに署名検証器（authenticator）が無い場合、起動時に RuntimeError で失敗しなければならない（メッセージ: `NETWORK_COMPASS_OIDC_JWKS_URL` を設定せよ）。 | | app/main.py:79-88 | [制約・不変条件][エラー処理] |
| INF-022 | `session_factory` が注入されない場合、アプリは自前のDBエンジンを作成し、シャットダウン時に `dispose()` しなければならない。注入された場合はエンジンを所有しない。 | | app/main.py:89-108 | [非機能] |
| INF-023 | 自前エンジン使用時、起動(lifespan)で `Base.metadata.create_all` と簡易スキーマ補正（`person_skills.is_public` 列追加の ALTER TABLE）を実行しなければならない。失敗しても起動は継続し、警告ログ（"Schema setup skipped"）のみ出す。ALTER の失敗（列が既存など）は無視しrollbackする。 | PostgreSQL: BOOLEAN NOT NULL DEFAULT FALSE / SQLite: INTEGER NOT NULL DEFAULT 0 | app/main.py:51-66,96-108 | [運用][エラー処理] |
| INF-024 | CORSは `cors_origins` のみを許可し、`allow_credentials=True`、許可メソッドは `GET, POST, OPTIONS`、許可ヘッダは `Accept, Content-Type, X-Network-Compass-Persona` に限定しなければならない。 | | app/main.py:119-125 | [API][制約・不変条件] |
| INF-025 | すべてのHTTPレスポンスに `X-Request-ID`（`req_` + uuid4 hex）を付与し、リクエストごとに新規採番しなければならない。 | `req_<32hex>` | app/main.py:127-135 | [API][非機能] |
| INF-026 | エラーレスポンスは統一形式 `{"error": {"code","message","requestId"}}` とし、`X-Request-ID` ヘッダを併せて返さなければならない。 | | app/main.py:36-48 | [API][エラー処理] |
| INF-027 | `ApiError` は `status_code` / `code` / `safe_message` をそのまま返さなければならない。 | | app/main.py:137-144; app/api/errors.py | [API][エラー処理] |
| INF-028 | 不正な検索カーソル（InvalidSearchCursorError）は HTTP 400, code `INVALID_CURSOR`, message "The search cursor is invalid." を返さなければならない。 | | app/main.py:146-156 | [API][エラー処理] |
| INF-029 | リクエスト検証エラーは HTTP 422, code `INVALID_REQUEST`, message "One or more request parameters are invalid." を返し、詳細（入力値）を含めてはならない。 | | app/main.py:158-168 | [API][エラー処理][プライバシー] |
| INF-030 | HTTPException は 404 のとき code `NOT_FOUND`（"The requested resource was not found."）、それ以外は code `HTTP_ERROR`（"The request could not be completed."）で元のステータスを返さなければならない。 | | app/main.py:170-186 | [API][エラー処理] |
| INF-031 | 未捕捉例外は HTTP 500, code `INTERNAL_ERROR`, message "An unexpected error occurred." を返し、request_id付きでスタックトレースをログ出力するが、例外内容をクライアントへ返してはならない。 | | app/main.py:188-200 | [API][エラー処理][非機能] |
| INF-032 | `GET /health` は HTTP 200 で `HealthResponse` を返さなければならない（liveness）。 | docker healthcheck が利用 | app/api/routes/health.py:8-18 | [API][運用] |
| INF-033 | `api_router` は常に登録し、Capability Graph ルータは `tste_capability_graph` オン時のみ、DFIルータは `dfi` オン時のみ、DFI分析ルータは `dfi` かつ `dfi_analytics` オン時のみ、TCIルータは `tci` オン時のみ、`/api/v1` プレフィックスで登録しなければならない。無効時はルート自体が存在しない。 | | app/main.py:202-210 | [機能][制約・不変条件] |
| INF-034 | 開発ペルソナ解決（`X-Network-Compass-Persona`, 最大32文字、未指定は `development_persona`）は production では常に 401 `AUTHENTICATION_REQUIRED` を返さなければならない。非本番で外部ID(source_system=`synthetic`)に一致する人物が無い、または空の場合は 401 `INVALID_DEVELOPMENT_PERSONA`。 | | app/api/dependencies.py:21-55 | [API][制約・不変条件][エラー処理] |
| INF-035 | DBセッションはリクエスト単位で `session_factory` から取得し、リクエスト終了時にクローズしなければならない。 | | app/api/dependencies.py:15-18 | [非機能] |

## 3. 認証（OIDCトークン検証）

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-040 | 認証方式は各コンテキスト（TSTE/DFI/TCI）ごとに決まり、設定済みならその値、未設定なら本番では None（＝すべて拒否）、非本番では `demo` でなければならない。 | effective_auth_mode | app/auth/modes.py:6-10 | [機能][制約・不変条件] |
| INF-041 | authenticator が無い状態で oidc 経路に来た場合は 401 `{TSTE|DFI|TCI}_AUTH_NOT_CONFIGURED` を返さなければならない。モードが None の場合も 401 `*_AUTH_NOT_CONFIGURED`。 | | app/api/auth_gate.py:17-23; app/api/routes/tci.py:51-57; tste.py:128-134 | [API][エラー処理] |
| INF-042 | トークン検証に失敗した場合の応答は常に 401 `AUTHENTICATION_REQUIRED`（"Authentication is required."）の単一表現とし、拒否理由を呼び出し側に漏らしてはならない。 | AuthenticationError は理由を持たない | app/auth/identity.py:12-13; app/api/auth_gate.py:24-31 | [API][プライバシー][エラー処理] |
| INF-043 | Authorizationヘッダは `Bearer <token>` 形式（スキームは大文字小文字不問）でなければならず、トークンが空、前後に空白あり、または8192文字超の場合は拒否する。ヘッダ名は大小文字を区別しない。 | MAX_TOKEN_CHARS=8192 | app/auth/oidc.py:21,68-75,102 | [制約・不変条件] |
| INF-044 | トークンは `.` で区切った3セグメントで、いずれも空でないことが必要。ヘッダ・ペイロードは base64url JSON オブジェクトでなければならない。 | | app/auth/oidc.py:103-106,125 | [制約・不変条件] |
| INF-045 | JWTヘッダの `alg` は文字列で、`none`/`None`/`NONE`/空を禁止し、設定された許可アルゴリズムに含まれなければならない。`crit` ヘッダがある場合、`kid` が文字列以外の場合も拒否する。 | FORBIDDEN_ALGORITHMS | app/auth/oidc.py:25,107-116 | [制約・不変条件] |
| INF-046 | 署名検証は注入された SignatureVerifier に委譲し、検証器が例外を投げた場合・戻り値が厳密に `True` でない場合は拒否しなければならない（フェイルクローズ）。署名検証が通る前にクレームを解釈してはならない。 | | app/auth/oidc.py:117-125 | [制約・不変条件] |
| INF-047 | `iss` は設定された issuer と完全一致しなければならない。 | | app/auth/oidc.py:129-130 | [制約・不変条件] |
| INF-048 | `aud` は文字列または配列で、設定された audience を含まなければならない。 | | app/auth/oidc.py:131-134 | [制約・不変条件] |
| INF-049 | `exp` は必須の数値（bool不可）で、現在時刻 >= exp + leeway なら拒否する。`nbf`（任意）は now + leeway < nbf なら拒否、`iat`（任意）は iat > now + leeway なら拒否する。leeway の既定は30秒、許容範囲は0〜60秒（範囲外は OidcConfig 生成時に ValueError）。 | leeway 30s (0..60) | app/auth/oidc.py:40,47-48,78-86,135-146 | [制約・不変条件] |
| INF-050 | `sub` は空でない文字列で256文字以下でなければならない。 | MAX_SUBJECT_CHARS=256 | app/auth/oidc.py:24,147-149 | [制約・不変条件] |
| INF-051 | グループクレーム（設定名、既定 `groups`）は未存在なら空リスト、存在する場合は文字列のリストで、100件以下、各要素1〜128文字でなければならない。違反は拒否。 | MAX_GROUPS=100, MAX_GROUP_CHARS=128 | app/auth/oidc.py:22-23,150-156 | [制約・不変条件] |
| INF-052 | OidcConfig は issuer と audience が空、許可アルゴリズムが空または禁止アルゴリズムを含む場合に ValueError としなければならない。 | | app/auth/oidc.py:42-48 | [制約・不変条件][エラー処理] |
| INF-053 | 認証成功時の `Identity.subject` はIdPの `sub` ではなく擬似ID（pseudonym）でなければならず、IdP固有の識別子は `app.auth` の外へ出してはならない。 | | app/auth/oidc.py:157-161; app/auth/identity.py:16-19 | [プライバシー][制約・不変条件] |
| INF-054 | 擬似IDは `HMAC-SHA256(key, f"{issuer}\n{subject}")` の16進先頭32文字に `u-` を前置した形式（`u-` + 32hex）でなければならず、鍵が32バイト未満、または issuer/subject が空の場合は ValueError としなければならない。 | MIN_KEY_BYTES=32 | app/auth/pseudonym.py:10-19 | [プライバシー][制約・不変条件] |
| INF-055 | `build_authenticator` は、TSTE/DFI のいずれも `oidc` でない、または JWKS URL が未設定の場合は None を返さなければならない。JWKS URL が設定済みで `oidc_pseudonym_key` が32バイト未満なら起動時に ValueError とする。 | | app/auth/factory.py:10-30 | [機能][エラー処理] |
| INF-056 | oidc経路では、呼び出し者が `X-{TSTE,TCI}-Role` ヘッダ等で要求したロールは、IdPから付与されたグループ→ロール対応に含まれる場合のみ有効でなければならない。 | choose_role | app/auth/identity.py:38-49 | [制約・不変条件] |
| INF-057 | ロール選択: 付与ロールが0件または要求ロールが付与外 → RoleNotGranted（HTTP 403 `{PREFIX}_ROLE_NOT_GRANTED`）、要求なしで付与ロールが複数 → RoleChoiceRequired（HTTP 400 `{PREFIX}_ROLE_REQUIRED`）、要求なしで1件のみ → そのロールを自動採用。 | | app/auth/identity.py:26-49; app/api/auth_gate.py:35-52 | [API][制約・不変条件] |
| INF-058 | 付与ロールは `groups` と role_map の交差で決まり、マップにないグループは無視しなければならない。 | | app/auth/identity.py:34-35 | [機能] |
| INF-059 | demoモード（非本番）では、TSTEは `X-TSTE-Role`（既定 `pl`）・`X-TSTE-Actor`、TCIは `X-TCI-Role`・`X-TCI-Actor`（両方必須）でロール/アクターを自己申告できる。ロールが不正な場合は TSTE: 400 `TSTE_ROLE_INVALID`、TCI: 400 `TCI_ROLE_INVALID`、TCIで未指定: 401 `TCI_IDENTITY_REQUIRED`。 | role ヘッダ max 16, actor max 64 | app/api/routes/tste.py:115-153; app/api/routes/tci.py:33-79 | [API][設定] |
| INF-060 | TSTEのoidc経路で、ロールが `member` の場合のみアイデンティティリンク表から `person_id` を引き当て、人物リンクのみで動作する（`person_linked_only=True`）AccessGate を構築しなければならない。 | | app/api/routes/tste.py:135-152 | [機能][制約・不変条件] |
| INF-061 | （要確認）`build_authenticator` は `tste_auth`/`dfi_auth` のみを oidc 判定に使い、`tci_auth` を判定に含めない。一方 main.py の本番チェックは `tci_auth` を含む。TCIのみ oidc の場合に authenticator が生成されない設計になっている。 | 「コードから読み取れない／曖昧な点」参照 | app/auth/factory.py:15; app/main.py:79-84 | [制約・不変条件] |

## 4. JWKS 署名検証

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-070 | 署名アルゴリズムは RS256/384/512, PS256/384/512, ES256/384/512 のみ対応し、HS* 等の対称鍵アルゴリズムは対応しない（アルゴリズム混同攻撃の防止）。許可アルゴリズムが空、または対応外を含む場合は JwksSignatureVerifier 生成時に ValueError。 | ES256=P-256, ES384=P-384, ES512=P-521 | app/auth/jwks.py:23-35,92-97 | [制約・不変条件] |
| INF-071 | JWKS取得は固定URL1つのみ、https かつホスト名ありで認証情報（user/password）を含まないことが必要。違反時は ValueError。 | | app/auth/jwks.py:46-63 | [制約・不変条件] |
| INF-072 | JWKS取得は HTTPリダイレクトを追従してはならず、タイムアウトは既定5秒、レスポンスは最大64KiB（`MAX_JWKS_BYTES`）まで。200以外、サイズ超過、JSONオブジェクトでない場合はエラーとする。 | timeout 5.0s, 65536 bytes | app/auth/jwks.py:37,41-79 | [非機能][制約・不変条件] |
| INF-073 | 鍵セットは最大50鍵までで、`keys` が配列でない/50超の場合は更新失敗として扱い、既に信頼している鍵を維持して新規鍵は取り込まない。 | MAX_KEYS=50 | app/auth/jwks.py:38,135-147 | [制約・不変条件] |
| INF-074 | 鍵キャッシュは既定3600秒、更新試行の最小間隔は60秒。未知の `kid` の場合は（最小間隔を満たすなら）再取得して鍵ローテーションに追随しなければならない。 | cache 3600s, min refresh 60s | app/auth/jwks.py:88-89,120-147 | [非機能] |
| INF-075 | 鍵選択は alg に対応する kty/curve、`use` が未指定または `sig`、`key_ops` が未指定または `verify` を含む、`alg` が未指定または一致、のものに限る。秘密鍵成分 `d` を含む鍵は拒否する。`kid` 指定時は一致するもの、候補がちょうど1件でなければ（0件・曖昧）拒否する。RSA鍵は2048ビット未満を拒否する。 | MIN_RSA_BITS=2048 | app/auth/jwks.py:36,149-172 | [制約・不変条件] |
| INF-076 | 署名検証中の例外は握りつぶして警告ログのみ出し、検証結果を False（拒否）としなければならない。 | | app/auth/jwks.py:108-118 | [エラー処理] |
| INF-077 | 鍵の取得・更新はロック（threading.Lock）で直列化されなければならない。 | | app/auth/jwks.py:103,121 | [非機能] |
| INF-078 | 署名の暗号処理は PyJWT(cryptography) に委譲し、自前の署名検証実装を持ってはならない。 | `pyjwt[crypto]==2.15.1` | app/auth/jwks.py:1-5; pyproject.toml:12 | [制約・不変条件] |

## 5. DB接続・トランザクション基盤

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-090 | 制約・索引・外部キー・主キーの命名規約は `ix_%(column_0_label)s` / `uq_%(table_name)s_%(column_0_name)s` / `ck_%(table_name)s_%(constraint_name)s` / `fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s` / `pk_%(table_name)s` に従わなければならない。 | | app/infrastructure/database.py:14-24 | [データ][制約・不変条件] |
| INF-091 | PostgreSQL等の通常DBでは `pool_pre_ping=True` でエンジンを作成しなければならない。 | | app/infrastructure/database.py:46 | [非機能] |
| INF-092 | SQLiteのインメモリDB（`sqlite://`, `sqlite+pysqlite://`, `:memory:` を含むURL）は StaticPool＋`check_same_thread=False` の単一共有接続、SQLiteファイルDBは通常プール＋`check_same_thread=False`・`timeout=30`秒で作成しなければならない。 | | app/infrastructure/database.py:36-45 | [非機能] |
| INF-093 | セッションファクトリは `expire_on_commit=False` でなければならない。 | | app/infrastructure/database.py:49-54 | [非機能] |
| INF-094 | `transaction_boundary` は正常終了で commit、例外時は rollback して再送出しなければならない。 | | app/infrastructure/database.py:57-64 | [機能] |
| INF-095 | `python -m app.infrastructure.database` は `SELECT 1` で接続確認し、成功時 "database connection ok" を出力、失敗時は "database connection check failed" で SystemExit しなければならない。 | `make db-check` / CI で使用 | app/infrastructure/database.py:67-87; Makefile:db-check | [運用] |

## 6. テーブル定義・制約（ORM models.py）

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-100 | 列挙型（hire_type, visibility, interaction_channel, interaction_type, interaction_source, duration_bucket, relationship_state）は非ネイティブENUM（VARCHAR＋CHECK制約、`validate_strings=True`）として保存しなければならない。長さ: hire_type/visibility/channel/duration/relationship_state=16, interaction_type/source=24。 | | models.py:34-89 | [データ] |
| INF-101 | `organization_units(id UUID PK, name VARCHAR255 NOT NULL)`、`communities`、`activities`、`skills` も同形（id, name）で保持しなければならない。 | | models.py:92-96,139-143,170-174,194-198 | [データ] |
| INF-102 | `people`: id UUID PK, display_name VARCHAR255 NOT NULL, joined_at TZ付き日時 NOT NULL, hire_type NOT NULL, primary_organization_unit_id（FK organization_units.id, ON DELETE SET NULL, NULL可, 索引 `ix_people_primary_organization`）, role/career_level/location VARCHAR255 NULL可, avatar_url VARCHAR2048 NULL可。 | | models.py:99-116 | [データ] |
| INF-103 | `person_external_identifiers`: 主キー(person_id[FK people CASCADE], source_system VARCHAR100, external_id VARCHAR255)、かつ (source_system, external_id) に一意制約 `uq_person_external_identifiers_source_external`。同一外部IDは1人にのみ紐づく。 | | models.py:119-136 | [データ][制約・不変条件] |
| INF-104 | `community_memberships`: PK(person_id, community_id)、joined_at NOT NULL、left_at NULL可、CHECK `left_at IS NULL OR left_at >= joined_at`（`membership_interval`）。 | FK CASCADE | models.py:146-167 | [データ][制約・不変条件] |
| INF-105 | `person_activities`: PK(person_id, activity_id)、declared_at NOT NULL、visibility（PRIVATE/NETWORK/ORGANIZATION）NOT NULL。 | | models.py:177-191; domain/enums.py:Visibility | [データ][プライバシー] |
| INF-106 | `person_skills`: PK(person_id, skill_id)、declared_at NOT NULL、`is_public` BOOLEAN NOT NULL 既定 False（スキルは既定で非公開）。 | | models.py:201-215 | [データ][プライバシー] |
| INF-107 | `profile_views`: PK(viewer_id, viewed_person_id, viewed_at)、両IDは people への FK CASCADE、`ix_profile_views_viewed_person_id` 索引。 | | models.py:218-235 | [データ] |
| INF-108 | `project_contexts`: id, name VARCHAR255, started_at NOT NULL, ended_at NULL可、CHECK `ended_at IS NULL OR ended_at >= started_at`（`project_interval`）。`project_participations`: PK(person_id, project_id)、同様の期間CHECK（`participation_interval`）。 | | models.py:238-275 | [データ][制約・不変条件] |
| INF-109 | `interaction_events` のCHECK制約: confidence は0以上1以下（`confidence_unit`）、`created_at >= occurred_at`（`created_after_occurrence`）、conversation_participant_count は NULL か2以上（`conversation_participants_minimum`）、source_system と external_event_id は両方NULLか両方非NULL（`source_identifier_complete`）。 | | models.py:326-337 | [データ][制約・不変条件] |
| INF-110 | `interaction_events` は (source_system, external_event_id) に一意制約 `uq_interaction_events_source_external`（取込の冪等性）、`ix_interaction_events_occurred_at` 索引を持たなければならない。 | | models.py:338-343 | [データ][制約・不変条件] |
| INF-111 | `interaction_events` の列: id UUID PK, occurred_at/created_at NOT NULL, channel/type/source NOT NULL, confidence FLOAT NOT NULL, duration_bucket NULL可, activity_id/community_id/project_id/initiator_person_id/created_by_person_id は各テーブルへのFK(NULL可, ON DELETE 指定なし), source_system VARCHAR100, external_event_id VARCHAR255, context_tag VARCHAR32, business_context_ref VARCHAR200（いずれもNULL可）。 | | models.py:278-324 | [データ] |
| INF-112 | `interaction_participants`: PK(interaction_event_id[FK CASCADE], person_id[FK CASCADE])、`ix_interaction_participants_person` 索引。 | | models.py:347-361 | [データ] |
| INF-113 | `user_relationship_feedback`: id, person_a_id, person_b_id, created_by_person_id（すべて people FK CASCADE, NOT NULL）、created_at。CHECK `person_a_id < person_b_id`（正準順序, `canonical_pair`）と `created_by_person_id` が a または b（`creator_in_pair`）。索引 (person_a_id, person_b_id)。 | | models.py:364-396 | [データ][制約・不変条件] |
| INF-114 | `recommendation_feedback_events`: id, current_person_id, subject_person_id（people FK CASCADE）、category VARCHAR32, reason_code VARCHAR64, feedback_type VARCHAR32, occurred_at, client_request_id VARCHAR128。(current_person_id, client_request_id) に一意制約 `uq_recommendation_feedback_idempotency`（冪等キー）、索引 (current_person_id, occurred_at)。 | | models.py:399-430 | [データ][制約・不変条件] |
| INF-115 | `relationship_profiles`（導出データ）: PK(person_a_id, person_b_id) 、current_activation / historical_depth / digital_evidence / analog_evidence / social_context / reciprocity / channel_diversity / relationship_strength / data_confidence は 0以上1以下のCHECK、expected_cadence_days > 0、dormancy_ratio >= 0、first <= last_meaningful_interaction_at、last_meaningful_interaction_at <= calculated_at、person_a_id < person_b_id。state(RelationshipState), model_version VARCHAR100, calculated_at NOT NULL。索引: state, model_version。 | | models.py:433-516 | [データ][制約・不変条件] |
| INF-116 | `collaboration_outcome_events`: id, actor_person_id（people FK CASCADE）, event_type VARCHAR64, team_member_ids TEXT, context_skill_ids TEXT（UUID配列のJSON文字列）, preferred_location VARCHAR255 NULL可, team_id VARCHAR32 NULL可, recorded_at。索引: actor_person_id, event_type。 | | models.py:519-538; repositories.py:920-954 | [データ] |
| INF-117 | TSTE系テーブルは関係データへの外部キーを持たない独立テーブルでなければならない: `tste_scenario_runs(run_id PK64, dataset_id 64, snapshot_hash 64[索引], created_at, payload TEXT)`, `tste_decisions(decision_id 80 PK, run_id 64[索引], created_at, payload)`, `tste_decision_confirmations(confirmation_id 80 PK, decision_id 80[索引], ...)`, `tste_audit_events(event_id 80 PK, occurred_at[索引], actor_id 64 NULL可[索引], payload)`。 | HC-T2/T7 | models.py:541-583 | [データ][制約・不変条件] |
| INF-118 | 本人申告系: `tste_person_preferences(record_key 160 PK)`, `tste_support_offers(offer_id 80 PK)`, `tste_role_cards(record_key 160 PK)`, `tste_support_requests(request_id 80 PK)` はいずれも dataset_id VARCHAR64[索引], updated_at, payload TEXT を持つ。 | | models.py:586-621; migrations 0009,0010 | [データ] |
| INF-119 | DFI系: `dfi_requests(request_id 64 PK, requester_ref 64[索引], status 32[索引], updated_at, payload)`, `dfi_events(event_id 80 PK, request_id 64[索引], occurred_at, payload)`, `dfi_audit_events(event_id 80 PK, occurred_at[索引], actor_id 64 NOT NULL[索引], payload)`。他コンテキストへのFKは持たない。 | | models.py:624-657 | [データ][制約・不変条件] |
| INF-120 | TCI系: `tci_audit_events(event_id 80 PK, occurred_at[索引], actor_id 64 NOT NULL[索引], payload)`、`tci_feedback(PK actor_id 64 + recommendation_id 64, label 16, updated_at)`、`tci_preferences(actor_id 64 PK, shown_kinds 64, updated_at)`。監査には「何を見せたか」を保存してはならない。 | | models.py:660-691; migrations 0014,0015 | [データ][プライバシー] |
| INF-121 | `tste_identity_links(actor_id 64 PK, person_id 64 NOT NULL 一意索引, created_at)`: 1つの人物に複数のログイン（actor）を紐づけてはならない（DBレベルの一意索引）。 | | models.py:732-739; migration 0013 | [データ][制約・不変条件] |
| INF-122 | IRA系: `ira_participants(pseudonym 32 PK, cohort 16, registered_at)`, `ira_windows(pseudonym 32 PK, arm 16, cohort 16, opened_on DATE, recommended BOOL, contacted BOOL)`, `ira_counters(PK arm 16 + cohort 16 + period 7, persons INT, contacted INT)`。個人ID・誰が推薦/接触されたかの列を持ってはならない。 | | models.py:694-729; migration 0016 | [データ][プライバシー][制約・不変条件] |
| INF-123 | `person_external_identifiers` や各種IDの「人物削除」時、依存行（memberships, activities, skills, participations, interaction_participants, feedback, profiles, collaboration events）は ON DELETE CASCADE で削除されなければならない。`interaction_events` の人物FK（initiator/created_by）は CASCADE 指定なし。 | | models.py（各FK） | [データ][制約・不変条件] |

## 7. マイグレーション（Alembic）

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-130 | マイグレーションは線形の16リビジョン（0001 baseline〜0016 ira_measurement）で、`down_revision` が前のリビジョンに連なり、各 upgrade に対応する downgrade を備えなければならない。 | 0001 20260808_baseline, 0002 nc005_persistence, 0003 nc018_recommendation_feedback, 0004 hc007_collaboration_outcome_events, 0005 nc036_interaction_context_tag, 0006 hc011_business_context_ref, 0007 tste004_scenario_runs, 0008 tste006_decisions_audit, 0009 tste007_person_inputs, 0010 tste_role_cards, 0011 dfi_requests, 0012 tste_identity_links, 0013 one_login_per_person, 0014 tci_audit_events, 0015 tci_feedback_and_preferences, 0016 ira_measurement | migrations/versions/*.py | [データ][運用] |
| INF-131 | 0001 は空のベースライン（upgrade/downgrade とも何もしない）。 | | migrations/versions/20260808_0001_baseline.py | [データ] |
| INF-132 | 0002 は NC-005 のコア15テーブル（activities, communities, organization_units, project_contexts, skills, people, community_memberships, interaction_events, person_activities, person_external_identifiers, person_skills, project_participations, relationship_profiles, user_relationship_feedback, interaction_participants）と索引・CHECK・一意制約を作成する。 | | migrations/versions/20260809_0002_nc005_persistence.py | [データ] |
| INF-133 | 0005 は `interaction_events.context_tag VARCHAR(32) NULL`、0006 は `interaction_events.business_context_ref VARCHAR(200) NULL` を追加する（NULL許容の追加列のみ）。 | | migrations 0005, 0006 | [データ] |
| INF-134 | 0009 は `tste_audit_events.actor_id VARCHAR(64) NULL` と索引 `ix_tste_audit_events_actor_id` を追加する。 | | migration 0009 | [データ] |
| INF-135 | 0013 は `tste_identity_links.person_id` の索引を一意索引へ置換する。適用前に同一 person_id を持つ行が存在する場合は、何も変更せず RuntimeError で停止し、`python -m app.commands.tste_identity_links revoke` で余分なリンクを失効してから再実行するよう案内しなければならない（どのリンクを残すかはデータオーナーが決める）。 | | migration 0013:34-49 | [運用][エラー処理][制約・不変条件] |
| INF-136 | `alembic upgrade head` はコンテナ起動コマンド（Dockerfile CMD）で uvicorn 起動前に実行されなければならない。Alembic のDB URL は `DATABASE_URL`（`get_database_url()`）で上書きされ、対象メタデータは ORM の `Base.metadata`。 | | services/api/Dockerfile; migrations/env.py:17-19 | [運用][設定] |
| INF-137 | Alembicは offline（`literal_binds=True`）と online（NullPool）の両モードで動作しなければならない。 | | migrations/env.py:22-49 | [運用] |
| INF-138 | CIは `alembic check`（モデルとマイグレーションの差分なし）と `alembic current` を実行しなければならない。 | | .github/workflows/ci.yml:backend | [運用][非機能] |

## 8. リポジトリ・永続化アダプタの挙動

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-140 | `SqlAlchemyFactRepository.replace_all` は全ファクトを削除後、組織→人物→外部ID→コミュニティ…の依存順に flush しながら再投入しなければならない。`clear_all` は FK 依存の子から親の順（推薦フィードバック→関係フィードバック→…→組織）で全削除する。 | | repositories.py:77-228 | [機能][データ] |
| INF-141 | `list_*` 系メソッドはID等で決定的に並べ替えて返さなければならない（人物は id、外部IDは安定順など）。 | | repositories.py:230-470 | [非機能] |
| INF-142 | `get_interaction_by_source` は source_system を `casefold()` して (source_system, external_event_id) で検索し、参加者を person_id 順で返す。 | | repositories.py:484-504 | [機能] |
| INF-143 | `list_interaction_events_for_pair` は、ペア両名が参加している（参加者行数が2）イベントのみを occurred_at 昇順・id順で返し、`list_interaction_events_for` は occurred_at 降順・id順で返す。 | | repositories.py:538-612 | [機能] |
| INF-144 | `relationship_contexts` は、算出時刻 `calculated_at` 時点で有効なコミュニティ所属（joined_at<=t かつ left_at が NULL か >=t）、PRIVATE 以外の活動、開始済みプロジェクト参加を共有数として数え、`same_primary_organization` は双方の主組織が非NULLかつ同一の場合のみ真としなければならない。PRIVATE の活動は共有活動数に含めてはならない。 | | repositories.py:640-709 | [機能][プライバシー] |
| INF-145 | `counts()` は人物・コミュニティ・活動・スキル・イベント等の「ソースレコード」テーブルごとの行数を返さなければならない（導出データ・推薦フィードバックは含まない）。 | SOURCE_RECORD_TYPES 14種 | repositories.py:55-70,712-719 | [機能] |
| INF-146 | `SqlAlchemyRelationshipProfileRepository` は `replace_all`（全削除→一括挿入）、`upsert`（主キー(person_a,person_b)で存在すれば全項目更新、無ければ追加）、`get(pair)`, `list_all`, `list_profiles_for(person)`, `count` を提供しなければならない。 | | repositories.py:722-838 | [機能] |
| INF-147 | 推薦フィードバックは冪等キー (current_person_id, client_request_id) で検索でき、本人の分を occurred_at 昇順で取得できなければならない。 | | repositories.py:881-917 | [機能] |
| INF-148 | スキル操作: `add_person_skill` は既存なら何もせず（重複追加しない）、公開フラグは既定 False で追加。`toggle_person_skill_visibility` は is_public を更新、`list_people_with_public_skill` は is_public=True の人物のみ返す。 | | repositories.py:379-421 | [機能][プライバシー] |
| INF-149 | プロフィール閲覧記録: 本人による自己閲覧は記録せず、同一(viewer, viewed)の記録は3600秒（1時間）以内に再記録しない（スロットル）。直近閲覧者一覧は過去30日の閲覧者ごとの最新閲覧時刻で降順、既定上限50件で返す。 | `_VIEW_THROTTLE_SECONDS=3600`, `_VIEW_WINDOW_DAYS=30`, limit=50 | repositories.py:954-1015 | [機能][プライバシー] |
| INF-150 | リポジトリ全体は全行ロード型（`list_people` など）で実装されており、新規メソッドは全行SELECTを避け WHERE/LIMIT をSQL側に入れることを検討しなければならない（想定規模は約500人まで）。 | AGENTS.md スケーリング制約 | AGENTS.md; repositories.py | [非機能][制約・不変条件] |
| INF-151 | DB日時は UTC（tz付）として扱い、取得時にタイムゾーン無しの値はUTCとして正規化しなければならない。 | `_database_utc` | repositories.py:50-52 | [データ][非機能] |
| INF-152 | コレボレーション成果イベントは `team_member_ids` / `context_skill_ids` を UUID文字列のJSON配列としてTEXT列に保存しなければならない。 | | repositories.py:937-953 | [データ] |

## 9. TSTE/DFI/TCI 永続化アダプタ

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-160 | TSTE/DFI/TCI の各ストアはドメインオブジェクトをJSONペイロード（`model_dump_json`）として TEXT列に保存し、読出時に `model_validate_json` で復元しなければならない。 | | persistence/tste_*.py, dfi.py, tci.py | [データ] |
| INF-161 | TSTEシナリオ実行は run_id で保存・取得でき、データセットごとの最新実行（created_at 降順, run_id 降順の先頭）と、payload を読まない「run_id→created_at」の一覧取得ができなければならない。保存時に `snapshot_hash` を別列へ複製する。 | | persistence/tste_runs.py:13-46 | [機能][データ] |
| INF-162 | TSTE決定・確認は追記専用（INSERTのみ、更新・削除APIなし）で保存し、run_id / decision_id 単位で created_at, id 順に取得しなければならない。 | | persistence/tste_decisions.py:13-60 | [機能][制約・不変条件] |
| INF-163 | TSTE/DFI/TCI の監査イベントは追記専用で保存し、`list_recent(limit)` は occurred_at 降順・event_id 降順で最大 limit 件を返す。TSTEは `list_by_actor` も提供する。 | | persistence/tste_decisions.py:62-98; dfi.py:66-87; tci.py:17-38 | [機能] |
| INF-164 | TSTE本人申告（preference, role card, offer, request）は dataset_id と人物/ロールIDから決まるキー（`{dataset_id}:{person_id}` 等）で upsert し、保存のたびに `updated_at` を現在UTCで更新、保存後にcommitしなければならない。読出は dataset_id で絞り込みキー順に返す。 | | persistence/tste_person.py:20-99 | [機能][データ] |
| INF-165 | TSTEアイデンティティリンクは、API側は `person_for(actor_id)` による読み取りのみを行い、書込（put=merge/remove）はオフラインコマンド専用でなければならない。 | | persistence/tste_identity.py:11-47 | [制約・不変条件][運用] |
| INF-166 | DFIリクエストは request_id で `merge`（upsert）保存し、保存のたびに `updated_at` を現在UTCにし、一覧は request_id 順。DFIイベントは `dfi-ev-<uuid4hex>` のIDで追記し、request_id 単位で occurred_at, event_id 順に取得する。 | | persistence/dfi.py:17-63 | [機能] |
| INF-167 | TCIフィードバックは (actor_id, recommendation_id) 単位で upsert/削除でき、`remove_all(actor_id)` で本人の全反応を削除でき、`given_by(actor, ids)` は本人分のみ返さなければならない（他者の反応は読み出せない）。 | | persistence/tci.py:41-103 | [機能][プライバシー] |
| INF-168 | TCI保存済みの表示種別（shown_kinds）は `ItemKind` 値のカンマ区切り文字列で保存し、読出時と保存時に `normalised` で正規化しなければならない。未設定の人物は None を返す。 | | persistence/tci.py:106-126 | [データ] |
| INF-169 | TCIの保持期間削除用 `count_older_than` / `delete_older_than(cutoff)` は `updated_at < cutoff` の行のみを対象とし、`delete_older_than` 自身はcommitしない（コマンド側が確定する）。 | | persistence/tci.py:75-90 | [機能][運用] |
| INF-170 | IRAストアは commit せず、呼び出し側が1変更ずつ1トランザクションで確定しなければならない。 | | persistence/ira.py:26-27 | [制約・不変条件] |

## 10. IRA（推薦効果測定, ADR-019 案B）ドメイン

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-180 | 観測窓は14日（`WINDOW_DAYS=14`、暫定・2026-11-28にユーザー設定）、非表示の最小セルは10人（`MIN_CELL=10`、暫定）でなければならない。 | Privacy決定まで暫定 | app/domain/effect_measurement.py:21-23 | [設定][プライバシー] |
| INF-181 | 測定は個人の行動ログを持たず、1人×1観測窓につき「推薦を見せられたか」「接触を記録したか」の2つの真偽値のみを保持しなければならない。窓が閉じるとそれらはカウンタ（腕×コホート×月）に加算され、個人の窓レコードは削除されなければならない。 | | app/domain/effect_measurement.py:1-9; app/application/effect_measurement.py:141-151 | [プライバシー][制約・不変条件] |
| INF-182 | 腕（Arm）は `recommended`（推薦あり）と `holdout`（比較群＝推薦なし）の2種でなければならない。 | | domain/effect_measurement.py:37-39 | [データ] |
| INF-183 | コホートは `EXPERIENCED`（キャリア採用）と `GRADUATE`（新卒）の2種で、HireType `OTHER` は対象外（None）、両コホートは別々に集計し平均してはならない。 | | domain/effect_measurement.py:42-55 | [データ][制約・不変条件] |
| INF-184 | 擬似ID（IRA用）は `HMAC-SHA256(key, b"ira-id:" + person_id.bytes)` の16進先頭32文字でなければならず、鍵が32バイト未満なら ValueError。鍵なしでは復元・再計算できない。 | MIN_KEY_BYTES=32 | domain/effect_measurement.py:26,58-66 | [プライバシー][制約・不変条件] |
| INF-185 | 腕の割当は `HMAC-SHA256(key, b"ira-arm:" + person_id.bytes)` の先頭8バイト（ビッグエンディアン）を1000で割った余り（バケット）が `holdout_per_mille` 未満なら `holdout`、それ以外は `recommended` とし、鍵のみで決定論的に決まり、腕は保存してはならない（同一人物は常に同じ腕）。holdout_per_mille は0〜1000以外なら ValueError。 | PER_MILLE=1000 | domain/effect_measurement.py:25,69-76 | [機能][プライバシー] |
| INF-186 | 観測窓（Window）は `opened_on <= today < opened_on + 14日` の間のみ「開いている」とし、`closes_on = opened_on + 14日` でなければならない。 | | domain/effect_measurement.py:98-103 | [機能] |
| INF-187 | 比較群（holdout）の人物に推薦を記録しようとした場合は ValueError、窓が開いていない場合も ValueError としなければならない。窓外の接触記録はカウントせず窓を変更しないで返す。 | | domain/effect_measurement.py:105-116 | [制約・不変条件] |
| INF-188 | 窓を閉じてカウンタに加算するとき、推薦群の窓で一度も推薦が表示されていないもの（`recommended=False`）はカウントしてはならない。比較群の窓は常にカウントする。キーは (arm, cohort, period=窓の開始月 `YYYY-MM`)、persons を+1、contacted は接触ありの場合+1。 | | domain/effect_measurement.py:132-144,82-84 | [機能] |
| INF-189 | レポートは小セル非表示規則を常に適用しなければならない: セルの persons が `min_cell`(10)未満なら persons/contacted とも非表示（None, 0で置換しない）。persons が10以上でも、contacted が10未満、または 非接触(persons-contacted)が10未満なら contacted のみ非表示（逆算による復元防止）。 | | domain/effect_measurement.py:192-196 | [プライバシー][制約・不変条件] |
| INF-190 | レポートには合計行・個人別行を含めてはならない。月次を足し上げる集計（`roll_up`, period=`all`）は非表示判定の前に行わなければならない。 | | domain/effect_measurement.py:79,147-154,199-203 | [プライバシー] |
| INF-191 | レポートのセルは (period, cohort, arm) の昇順で並べ、比較値（difference_points）は同一 (cohort, period) で推薦群・比較群の双方の persons/contacted が表示可能な場合のみ、`round((rc/rp − hc/hp) × 100, 1)`（パーセントポイント）で算出しなければならない。 | | domain/effect_measurement.py:204-220 | [機能] |
| INF-192 | レポートには常に注記2件を付与しなければならない: 「これは参考値です。アプリが原因で接触が増えたことの証明ではありません。参加者が少ない間は、偶然の差と区別できません。」および「10 人未満のセルは、人数も隠します。合計は出さず、個人別の記録は、誰にも読めません。」 | NOT_PROOF, SMALL_CELLS | domain/effect_measurement.py:28-34,221 | [プライバシー][機能] |
| INF-193 | ドメイン層(`domain/effect_measurement.py`)は標準ライブラリ（hashlib, hmac, collections, dataclasses, datetime, enum, uuid）と `app.domain.enums` のみをimportする純粋層でなければならない。 | test_ira_boundary | tests/test_ira_boundary.py:test_the_pure_core_imports_nothing_that_stores_or_serves | [制約・不変条件] |

## 11. IRA アプリケーションサービス・ゲート

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-200 | `EffectMeasurement` は生成時に鍵長（32バイト以上）を検証し、不足なら何も保存する前に ValueError としなければならない。 | | app/application/effect_measurement.py:80-84 | [制約・不変条件] |
| INF-201 | 参加登録は HR フォームで同意した人物をPoV運用者がオフラインコマンドで登録するもので、`register` は OTHER 雇用区分なら `NOT_ELIGIBLE`、既登録なら `ALREADY`、新規なら `REGISTERED` を返さなければならない。`check_registration` は書込なしで同じ判定を返す。 | | app/application/effect_measurement.py:47-103 | [機能] |
| INF-202 | 参加取消（`revoke`）は参加者行と未クローズの窓を削除し、その窓はカウントしてはならない（離脱者は集計しない）。 | | application/effect_measurement.py:108-109; persistence/ira.py:45-51 | [機能][プライバシー] |
| INF-203 | `open_window` は holdout_per_mille が未設定なら `NotConfigured` を送出し（誰も腕に割り当てない）、既存の窓があればそれを返し、参加者でなければ None、参加者なら腕を決めて当日開始の窓を新規作成しなければならない。 | | application/effect_measurement.py:111-125 | [機能][エラー処理] |
| INF-204 | `record_recommendation` / `record_contact` は窓が存在し開いている場合のみ記録して True、それ以外は False を返さなければならない。 | | application/effect_measurement.py:127-139 | [機能] |
| INF-205 | `close_due(today)` は `opened_on <= today − 14日` の窓をすべてカウンタへ加算し、窓を削除して、閉じた件数を返さなければならない。対象がなければ0。 | | application/effect_measurement.py:141-151; persistence/ira.py:84-91 | [機能] |
| INF-206 | `status` は参加者数（コホート別）、未クローズ窓数、クローズ対象窓数のみを返し、個人も腕も含めてはならない。 | | application/effect_measurement.py:53-59,153-158 | [プライバシー] |
| INF-207 | `purge` は参加者と全窓を削除（窓はカウントしない）し、カウンタは `include_counters=True` のときのみ削除しなければならない（カウンタが結果のため既定は残す）。削除前に件数（participants/windows/counters）を返す。 | | application/effect_measurement.py:160-174; persistence/ira.py:102-107 | [機能][運用] |
| INF-208 | `report` には最小セルを下げる手段を提供してはならない（常に `MIN_CELL=10`）。既定は期間を全PoVに集約、`by_month=True` で月別。 | | application/effect_measurement.py:176-179 | [プライバシー][制約・不変条件] |
| INF-209 | `MeasurementGate` は、`ira_key` が32バイト以上かつ `ira_holdout_per_mille` が設定済みの場合のみ有効とし、そうでなければ推薦をそのまま通し何も記録してはならない。 | | app/application/measurement_gate.py:208-224,226-229,247-249 | [制約・不変条件] |
| INF-210 | ゲートの `recommendations_for(person_id, items)`: 参加者でない人物には items をそのまま返す。比較群(holdout)の人物には空タプルを返してコミットする。推薦群の人物には items を返し、items が非空なら推薦表示を窓に記録してコミットする。 | | measurement_gate.py:226-241 | [機能] |
| INF-211 | ゲートは計測の失敗でリクエストを止めてはならない: 例外時は rollback、警告ログ（例外クラス名のみ）を出し、`recommendations_for` は items をそのまま返し、`note_contact` は何もせず返す。 | log "effect measurement skipped" | measurement_gate.py:242-244,253-255 | [エラー処理][非機能] |
| INF-212 | ゲートの公開メソッドは `recommendations_for(person_id, items)` と `note_contact(person_id)` の2つだけで、引数は人物IDのみ（誰に会ったか・何が推薦されたかの情報を受け取らない）でなければならない。 | | measurement_gate.py; tests/test_ira_boundary.py | [プライバシー][制約・不変条件] |
| INF-213 | 推薦フィード（`api/routes/recommendations.py`）は `measurement.recommendations_for(current_person_id, ...)`、接触記録（`api/routes/interactions.py`）は `measurement.note_contact(current_person_id)` のみを現在人物IDで呼ばなければならない。 | | api/routes/recommendations.py:94; interactions.py:114 | [機能][制約・不変条件] |
| INF-214 | IRAの読み取りAPI・画面は存在してはならない（本人確認DR-06が整うまで、カウンタを読む手段はオフラインコマンドのみ）。 | | application/effect_measurement.py:1-7; commands/ira_measurement.py:10-15 | [プライバシー][制約・不変条件] |
| INF-215 | 「今日」はUTC日付（`datetime.now(UTC).date()`）で判定しなければならない。 | | measurement_gate.py:204-205; commands/ira_measurement.py:382 | [機能] |

## 12. IRA オフラインコマンド（`python -m app.commands.ira_measurement`）

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-220 | サブコマンドは `register --file`, `revoke --file`, `status`, `close`, `purge [--include-counters]`, `report [--by-month]` の6種で、`register/revoke/close/purge` は `--commit --operator ID` を取らなければならない。`--commit` なしは常にドライランで何も書き込まない。 | | commands/ira_measurement.py:60-90 | [機能][運用] |
| INF-221 | 終了コードは 0=成功/ドライラン/変更なし、1=使用方法エラー（UsageError）、2=拒否（入力問題あり／DBが変更を拒否）でなければならない。 | EXIT_OK/USAGE/REFUSED | commands/ira_measurement.py:42,164-193,400-402 | [運用][エラー処理] |
| INF-222 | `--commit` 時は `--operator` が1〜64文字で、使用可能文字 `A-Za-z0-9_.:@-` のみでなければならず、違反は終了コード1。ドライランでは検証しない。 | OPERATOR_CHARS | commands/ira_measurement.py:44,140-146 | [制約・不変条件][運用] |
| INF-223 | 入力CSVはリポジトリおよびアプリ領域の外にある必要があり（パスの親に `services/api` ルート、または `.git` を持つディレクトリがあれば拒否）、UTF-8（BOM許容）で2MiB以下でなければならない。違反は UsageError（終了コード1）。 | MAX_FILE_BYTES=2*1024*1024 | commands/ira_measurement.py:40,43,93-110 | [プライバシー][制約・不変条件] |
| INF-224 | 入力CSVのヘッダは `person_id` のみの1列でなければならず（前後空白は無視）、行は最大10,000行。行ごとの問題コードは `bad_header`, `too_many_rows`, `bad_row`（列数不一致）, `bad_person_id`（UUID不正）, `bad_csv`, `unknown_person`（DBに無い人物）, `not_eligible`（OTHER区分）とし、行番号とコードのみを出力して値は出力してはならない。 | ROW_LIMIT=10000 | commands/ira_measurement.py:41,113-137,157-161,207,226 | [プライバシー][エラー処理] |
| INF-225 | 人物ID・擬似IDをいかなる出力にも表示してはならない。 | | commands/ira_measurement.py:10-12 | [プライバシー] |
| INF-226 | 問題が1件でもある場合は「nothing written: fix the problems above first.」を出力し、終了コード2で何も書き込まない。`--commit` なしは "nothing written (dry run)..." を出力し終了コード0。書込件数が0なら "nothing to change." で終了コード0。 | | commands/ira_measurement.py:164-193 | [運用] |
| INF-227 | 実際の書込は1コミット=1トランザクションで、失敗時は rollback し "nothing written: the database refused the change." を出力して終了コード2。成功時は `operator %s: <done>` をログに記録する。 | | commands/ira_measurement.py:184-192 | [運用][エラー処理] |
| INF-228 | `register` は CSV内の重複IDを除去して処理し、集計「add / already registered / problems」を出力する。登録時刻は実行時刻（UTC）。人物のコホートはDBの `hire_type` から決める。 | | commands/ira_measurement.py:211-249 | [機能] |
| INF-229 | `revoke` は登録済みの人物のみを削除対象に数え（未登録は "not registered" として数え問題にはしない）、参加者行と窓を削除する。 | | commands/ira_measurement.py:252-278 | [機能] |
| INF-230 | `status` は参加者数（コホート名順）、open windows 数、due to close 数、holdout share（未設定なら "not set"、設定済みなら "N per mille"）を出力し、書込を行わない。 | | commands/ira_measurement.py:281-296 | [機能] |
| INF-231 | `close` は期限切れ窓の件数を表示し、`--commit` で窓をカウンタに畳み込んで削除する。 | | commands/ira_measurement.py:299-318 | [機能] |
| INF-232 | `purge` は参加者・窓・カウンタの対象件数（カウンタは "deleted"/"kept"）を表示し、`--commit` で実行する。 | | commands/ira_measurement.py:321-346 | [機能] |
| INF-233 | `report` はヘッダ「report (cells under 10 people are hidden; there are no totals):」、セル行（period, cohort, arm, persons, contacted）、非表示値は `(非表示)`、閉じた窓がなければ "no closed windows yet"、比較行（`difference <period> <cohort>: ±N.N points (recommended minus holdout)`）、注記2件を出力する。 | HIDDEN="(非表示)" | commands/ira_measurement.py:45,349-373 | [機能] |
| INF-234 | `NETWORK_COMPASS_IRA_KEY`（32バイト以上）が未設定または短い場合、全サブコマンドが UsageError（終了コード1）で失敗しなければならない。holdout が未設定でも register/revoke/status/close/purge/report は実行できる（`open_window` のみ NotConfigured）。 | | commands/ira_measurement.py:149-155 | [設定][エラー処理] |

## 13. TCI 反応の保持期間コマンド（`python -m app.commands.tci_feedback_retention`）

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-240 | TCIの反応（tci_feedback）は、最終更新から `RETENTION_DAYS=90` 日（暫定、Privacy決定まで）を超えたものを運用者のコマンドで削除できなければならない。`purge --days N` で日数を変更可能。 | 既定90日 | app/tci/domain/preferences.py:15-17; commands/tci_feedback_retention.py:37 | [運用][プライバシー] |
| INF-241 | `--days` は1以上でなければならず、1未満は "error: --days must be at least 1" を出力して終了コード1。 | MIN_DAYS=1 | commands/tci_feedback_retention.py:24,44-46 | [エラー処理] |
| INF-242 | `--commit` なしはドライラン（対象件数のみ表示し削除しない、終了コード0）。`--commit` 時は `--operator`（1〜64文字、`A-Za-z0-9_.:@-`）が必要で、違反は終了コード1。 | | commands/tci_feedback_retention.py:47-61 | [運用] |
| INF-243 | 削除は更新日時が `now − days日` より古い行のみを対象とし、誰が何についてどう反応したかを読み出さず、件数のみを出力しなければならない。対象0件なら "nothing to delete."（コード0）。 | | commands/tci_feedback_retention.py:51-64 | [プライバシー][機能] |
| INF-244 | 削除は1コミット=1トランザクションで、失敗時は rollback して "nothing deleted: the database refused the change."（終了コード2）、成功時は "deleted: N reactions." と操作者付きログを出力する。 | | commands/tci_feedback_retention.py:65-76 | [運用][エラー処理] |

## 14. アイデンティティリンク管理コマンド（`python -m app.commands.tste_identity_links`）

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-250 | サブコマンドは `apply --file --dataset [--allow-change]`, `revoke [--person-id ID]... [--file]`, `list` で、`apply/revoke` は `--commit --operator` を取る。`--commit` なしはドライラン。データオーナーがオフラインで実行する。 | | commands/tste_identity_links.py:45-70 | [機能][運用] |
| INF-251 | 終了コード: 0=成功/ドライラン/変更なし、1=使用方法エラー、2=計画に問題あり／DBが拒否。 | | commands/tste_identity_links.py:37,138-166,251-253 | [運用][エラー処理] |
| INF-252 | 入力ファイルはリポジトリ・アプリ領域の外で、UTF-8、2MiB以下でなければならない（実識別子を含むため）。 | | commands/tste_identity_links.py:36,73-91 | [プライバシー][制約・不変条件] |
| INF-253 | `apply` の入力CSVはヘッダが `subject`, `person_id`（順不同）で、各行 subject は1〜256文字、前後空白なし、制御文字（0x00-0x1F, 0x7F）なし、person_id は `^[A-Za-z0-9_.:@\-]{1,64}$`、最大10,000行。 | ROW_LIMIT=10_000 | app/application/identity_link_admin.py:16-87 | [制約・不変条件] |
| INF-254 | リンクにはIdPの `sub` を保存・出力・ログしてはならず、APIと同じ方式で計算した擬似ID（issuer＋`sub`のHMAC）のみを保存しなければならない。そのため `NETWORK_COMPASS_OIDC_ISSUER` と32バイト以上の `NETWORK_COMPASS_OIDC_PSEUDONYM_KEY` が必須（無い場合は終了コード1）。 | | commands/tste_identity_links.py:94-101; identity_link_admin.py:1-6 | [プライバシー][設定] |
| INF-255 | `apply` の計画で、問題コード `unknown_person`（`--dataset` のカタログに無い人物ID）、`duplicate_subject`、`duplicate_person`（CSV内重複）、`person_already_linked`（1人に複数ログイン）、`change_not_allowed`（既存ログインが別人物を指す場合に `--allow-change` なし）、`bad_header`, `bad_row`, `bad_csv`, `too_many_rows`, `empty_subject`, `subject_too_long`, `bad_subject`, `bad_person_id` を検出し、行番号とコードのみ（値は出さず）を行番号順で表示する。1件でも問題があれば何も書き込まない。 | | identity_link_admin.py:42-157; commands/tste_identity_links.py:112-115,149-152 | [エラー処理][プライバシー] |
| INF-256 | `apply` は既存と同一ペアは `unchanged` として扱い、新規は `add`、既存ログインが別人物へ変わる場合は `--allow-change` 指定時のみ `change` として扱わなければならない。`--dataset` は `DEFAULT_CATALOG` に存在しなければ UsageError。 | | identity_link_admin.py:142-157; commands/tste_identity_links.py:169-196 | [機能] |
| INF-257 | `revoke` は `--person-id`（形式チェック `bad_person_id`）または subject 列CSVのいずれか（または両方）が必須で、どちらも無いと UsageError。人物ID指定は該当する全ログイン、subject指定は擬似IDの一致するログインを削除対象とし、見つからないものは `not linked` として数える。 | | commands/tste_identity_links.py:199-222; identity_link_admin.py:160-186 | [機能] |
| INF-258 | 書込時は、リンクの変更と監査イベント（`AuditEvent`, 役割 ADMIN, action `MANAGE_IDENTITY_LINKS`, outcome ALLOWED, actor_id=operator, detail=`added-N_changed-N_revoked-N`）を同一トランザクションで確定しなければならない。監査には人物の識別子を含めてはならない。 | | commands/tste_identity_links.py:118-135 | [運用][プライバシー] |
| INF-259 | `--commit` 時 `--operator` は `^[A-Za-z0-9_.:@\-]{1,64}$` でなければならない。 | OPERATOR | identity_link_admin.py:19; commands/tste_identity_links.py:104-109 | [制約・不変条件] |
| INF-260 | `list` は紐づく人物ID・ログインの擬似IDの先頭8文字＋`...`・作成日（UTC日付）のみを表示し、総数を「N linked」で出力しなければならない。 | | commands/tste_identity_links.py:225-231 | [機能][プライバシー] |

## 15. 運用コマンド（デモリセット・投影レビュー・OpenAPI）

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-270 | `python -m app.commands.demo_reset [--family demo|edge_cases|accenture] [--seed N]`（既定 family=demo, seed=`DEFAULT_SEED`=20260809）は、合成データを生成し、正規ファクトを全置換して関係プロファイルを決定論的に再計算（`calculated_at=dataset.generated_at`）し、結果JSON（calculatedAt, datasetVersion, modelVersion, relationshipProfileCount, seed, sourceCounts）を標準出力しなければならない。 | | commands/demo_reset.py:25-74,87-94 | [運用][機能] |
| INF-271 | demo_reset は family が `accenture` 以外の場合、生成データを検証し、FAILチェックが1つでもあれば `ValueError("synthetic dataset validation failed: ...")` で中止しなければならない。置換は1トランザクション（`session.begin()`）で行う。 | | commands/demo_reset.py:63-83 | [制約・不変条件][運用] |
| INF-272 | demo_reset を2回連続で実行しても同じ結果になる（冪等・決定論的）ことをCIで確認しなければならない。 | `make demo-reset-host` を2回 | .github/workflows/ci.yml:backend | [運用][非機能] |
| INF-273 | `python -m app.commands.projection_review [--source-system synthetic] [--external-id P001]` は指定ペルソナの個人ネットワーク投影レビュー成果物（artifactVersion `nc006-gate-b-v1`）をJSON出力し、1人だけに一致しなければ `ValueError` としなければならない。 | | commands/projection_review.py:1-81,120-141 | [運用] |
| INF-274 | 投影レビュー成果物は境界を検証値として含めなければならない: defaultOneHopLimit=24, defaultTeaserLimit=12, hardVisibleLimit=80、およびそれらを満たすか（oneHopWithinLimit等）、ポテンシャル経路エッジに relationshipState / relationshipStrength / currentActivation が含まれないこと（focalRelativeMetricsOnlyOnDirectEdges, thirdPartyPathMetricsOmitted）、P018（hop/state）・P067（最短経路, `["P001","P010","P067"]` の有無）。 | | commands/projection_review.py:51-100 | [機能][プライバシー] |
| INF-275 | CIは projection_review の出力を `docs/review-artifacts/NC-006-p001-graph-projection.json` と diff 比較し、差分があれば失敗しなければならない（成果物の再現性）。 | | .github/workflows/ci.yml:backend | [運用][非機能] |
| INF-276 | `python -m app.commands.export_openapi [--output PATH] [--check]` は `app.openapi()` を `sort_keys=True, indent=2, ensure_ascii=False` で `packages/contracts/openapi.json`（既定）へ書き出し、`--check` では不一致または不存在なら "OpenAPI artifact is out of date" で SystemExit しなければならない。 | | commands/export_openapi.py:1-38 | [運用][API] |

## 16. 合成データ生成ツール（tools/synthetic-data）

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-290 | 合成データは明示的なシード・バージョンで決定論的に生成されなければならない（既定シード `20260809`）。乱数は `sha256(f"{seed}:{key}")` 先頭8バイトの剰余、IDは `uuid5(固定NAMESPACE, f"{version}:{seed}:{kind}:{code}")` で生成し、同じシードなら同一出力。基準時刻は `2026-08-09T12:00:00Z` 固定。 | UUID_NAMESPACE=f4526691-e3cd-5d9d-931c-283b814a9f4f | generator.py:31-36,242-249; tools/synthetic-data/AGENTS.md | [非機能][制約・不変条件] |
| INF-291 | データセット族は `demo`, `edge_cases`, `accenture` の3種で、未知の族は ValueError。CLI（`python -m network_compass_synthetic`）は `demo`/`edge_cases` のみ選択可（既定 demo）、`--output` 必須、`dataset.json`, `summary.json`, `validation-report.json` を出力する。`accenture` は demo_reset 経由のみ。 | | generator.py:1681-1693; cli.py; serialization.py:74-96 | [機能] |
| INF-292 | `demo` は250人（P001〜P250）、組織構成は Technology / AI & Data 80、Strategy 35、Industry 45、Operations 30、HR / People 20、Global / Regional 25、Corporate / Other 15（合計250）、コミュニティ8、活動6、スキル10、プロジェクト13でなければならない。バージョン `demo-v0.1.2`。 | | generator.py:46-89,255-262,420-460; validation.py AC-S02/S03 | [データ] |
| INF-293 | `demo` の直近入社者は P201〜P225（25人、20〜170日前入社、奇数=GRADUATE・偶数=EXPERIENCED。P201=30日前GRADUATE、P202=45日前EXPERIENCED）で、それ以外は OTHER・入社365〜1825日前。検証は「入社180日以内が20〜30人かつ新卒・キャリア採用の両方を含む」こと。 | | generator.py:273-292; validation.py RECENT_JOINERS | [データ][制約・不変条件] |
| INF-294 | 主人公P001は直接相手がちょうど40人（CLOSE: P002〜P009=6件/10日間隔で直近60日以内、デジタル＋アナログ混在。ACTIVE: P010〜P017, P019〜P025=3件で90日以内。WEAK: P026〜P040=1件で175〜200日前。DORMANT: P018=5件で全て180日超前＆直近なし。RECONNECTED: P102=過去4件＋4日前のMUTUAL_CONFIRMEDコーヒー）、2ホップ到達者が40〜60人（P041〜P090）でなければならない。P067はP001と直接イベントなく、P010経由のみ（P001-P010-P067）。 | 検証 AC-S04, P001_TWO_HOP_REACH, AC-S08-S09 | generator.py:675-750; validation.py:236-260,365-392 | [データ][制約・不変条件] |
| INF-295 | `edge_cases` は demo のシナリオ期待に登場する人物に絞った部分集合で、バージョン `edge-cases-v0.1.0`、同一シード。必須シナリオ21種（P001_MIXED_RELATIONSHIPS, P018_DORMANT, P067_TWO_HOP, P102_RECONNECTED, DIGITAL_ONLY_CLOSE, ANALOG_ONLY_CLOSE, ONE_SIDED_DIGITAL, RECIPROCAL_DIGITAL, SAME_COMMUNITY_NO_INTERACTION, SAME_ACTIVITY_NO_INTERACTION, LARGE_EVENT_ONLY, ONE_TO_ONE_LUNCH, OLD_PROJECT, MISSING_ANALOG, DUPLICATE_ANALOG_ENTRY, GRADUATE_NEW_JOINER, EXPERIENCED_NEW_JOINER, NO_NETWORK, MULTIPLE_ORG_CONTEXT, LONG_NAME, MISSING_AVATAR）を網羅しなければならない（検証 EDGE_CASE_COVERAGE）。 | demo は上記＋全21件、ソート済み | generator.py:929-1064,1067-1136; validation.py:23-45 | [データ] |
| INF-296 | 特殊人物: P250=インタラクション無し（NO_NETWORK）、P249=極端に長い表示名、P248・P053・P202=avatar_url なし（MISSING_AVATAR 他）、P130/P137は同一コミュニティで交流なし、P140/P147は同一活動で交流なし、P120〜P158偶数20人は大規模イベントのみ、P154/P155は重複アナログ入力候補。 | | generator.py:293-310,929-1064; validation.py | [データ] |
| INF-297 | 合成データは次を守らなければならない: 参加者の入社前にインタラクションが存在しない（AC-S10）、共有コンテキストだけでは関係を作らない、アナログ重複は生データを変更せずフィンガープリントで検出（DUPLICATE_ANALOG）、すべて合成IDを使い avatar は `api.dicebear.com` / `randomuser.me` 等の予約・プレースホルダ系ドメインに限る（SYNTHETIC_IDENTITIES）。 | | validation.py:343-381,695-710 | [制約・不変条件][プライバシー] |
| INF-298 | 合成データには禁止キー（messagebody, emailbody, transcript, audiobody, privateaudio, gpslocation, bluetoothproximity）が一切含まれてはならない（PRIVACY_FIELDS）。 | FORBIDDEN_KEYS | validation.py:46-54,707-717 | [プライバシー][制約・不変条件] |
| INF-299 | 合成データは関係状態（RelationshipState）をソースに含めてはならない。シナリオ期待は検証メタデータにとどまり、ソース行としてロードされてはならない。関係エンジンで導出した結果（DIGITAL_ONLY_CLOSE等、`RELATIONSHIP_ENGINE_*`）が期待に一致することを検証する。 | | validation.py:720-870; tools/synthetic-data/README.md | [制約・不変条件] |
| INF-300 | `accenture` 族は40人（A001〜A040）、組織: Technology / AI & Data 12、Strategy & Consulting 8、Industry X / Operations 10、Corporate Functions 10、コミュニティ6、活動6、スキル8、プロジェクト5（AP01〜AP05）、バージョン `accenture-v0.1.2`。A036=30日前GRADUATE、A037=45日前EXPERIENCED、A038=60日前GRADUATE、他は800〜1499日前OTHER。A039・A040はインタラクション無し、アバターは `/avatars/aNNN.jpg`（A021,A025,A027,A032,A034,A039,A040 は無し）。シナリオ期待は空。 | | generator.py:92-137,1143-1260,1259-1300,1683-1692 | [データ] |
| INF-301 | 出力JSONは正準形（キーのソート、camelCase化、UTC `Z` 付き日時、UUIDは文字列）でなければならず、構造検査に失敗した場合、CLIは終了コード1で終了する。 | `structural_checks_passed` | serialization.py; cli.py:27-31 | [非機能][運用] |
| INF-302 | 生成ツールは実在社員の氏名・データを使ってはならず、不要な機微属性を追加してはならない。生成ロジックと関係エンジンのロジックは分離しなければならない。 | | tools/synthetic-data/AGENTS.md | [プライバシー][制約・不変条件] |

## 17. 開発・ビルド・CI・実行環境

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-310 | docker compose は `db`（postgres:17-alpine、ダイジェスト固定）, `api`, `web` の3サービスで、`db` が healthy → `api` が healthy → `web` の順で起動しなければならない。 | | docker-compose.yml | [運用] |
| INF-311 | `db` のヘルスチェックは `pg_isready`（interval 5s, timeout 5s, retries 10）、`api` は `GET http://127.0.0.1:8000/health`（interval 5s, timeout 5s, retries 12, start_period 5s）、`web` は `http://127.0.0.1:3000` の取得成功（同条件）でなければならない。 | | docker-compose.yml | [運用] |
| INF-312 | ホスト側ポートは環境変数で変更可能: `POSTGRES_PORT`(5432), `API_PORT`(8000), `WEB_PORT`(3000)。DB既定値 `POSTGRES_DB`/`POSTGRES_USER`=`network_compass`, `POSTGRES_PASSWORD`=`network_compass_local`、`COMPOSE_PROJECT_NAME`=`network_compass`。データは named volume `postgres_data`。`web` は `NETWORK_COMPASS_API_INTERNAL_URL=http://api:8000`。 | | docker-compose.yml; .env.example | [設定] |
| INF-313 | APIコンテナは Python 3.13-slim（ダイジェスト固定）で uv により `--frozen --no-dev` 依存を導入し、ポート8000、起動コマンドは `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000` でなければならない。 | | services/api/Dockerfile | [運用] |
| INF-314 | バックエンドは Python `>=3.13,<3.14`、依存はバージョン固定（alembic 1.18.5, fastapi 0.139.2, networkx 3.6.1, pydantic 2.13.4, psycopg[binary] 3.3.4, pyjwt[crypto] 2.15.1, sqlalchemy 2.0.51, uvicorn 0.51.0）でなければならない。承認スタック外（Neo4j, Redis, Kafka/RabbitMQ, Kubernetes, GraphQL, ベクトルDB, エージェントフレームワーク, 分割マイクロサービス）はADRなしに追加してはならない。 | | services/api/pyproject.toml:1-17; AGENTS.md | [制約・不変条件] |
| INF-315 | 品質ゲート: ruff（line-length 100, target py313, 規則 B,E,F,I,SIM,UP）、ruff format、mypy `strict=true`（python 3.13, migrations除外）、pytest（`-ra --strict-markers`、testpaths: `tests` と `../../tools/synthetic-data/tool_tests`）をすべて通過しなければならない。 | | services/api/pyproject.toml:26-48 | [非機能] |
| INF-316 | `make check` は format-check, lint, typecheck, test, openapi-check, api-types-check, build を順に実行しなければならない。他の主なターゲット: install, start, stop, dev-api(8000), dev-web, migrate, migrate-current, db-check, demo-reset, demo-reset-host, synthetic-demo, synthetic-edge-cases, projection-review-p001, openapi, api-types, e2e。 | | Makefile | [運用] |
| INF-317 | CI（GitHub Actions: pull_request と main への push）は frontend job（pnpm 10.34.5, Node 24: api-types:check, format:check:js, lint:web, typecheck:web, test:web, build:web）、backend job（Postgres 17、`DATABASE_URL` 指定、ruff format/check, mypy, pytest, openapi-check, synthetic-demo, alembic upgrade head, demo-reset-host×2, projection_review＋diff, alembic check/current, DB接続確認）、compose-e2e job（docker compose up --wait, alembic upgrade, demo_reset, Playwright E2E）で構成され、権限は `contents: read` のみでなければならない。 | | .github/workflows/ci.yml | [運用][非機能] |
| INF-318 | PRテンプレート・Issueテンプレート（implementation）を `.github/` に備えなければならない。 | | .github/pull_request_template.md; .github/ISSUE_TEMPLATE/implementation.md | [運用] |
| INF-319 | `dev.ps1`（Windows）は uv と Node.js の存在を確認し（無ければエラー）、ポート8000/3000の使用中を警告、`-Reset` で `services/api/network_compass_dev.db` を削除、`-Seed` でシードのみ再実行、初回（DBファイル無し）はテーブル作成＋`demo_reset`を実行、node_modules が無ければ `pnpm@10 install --frozen-lockfile`、API（uvicorn --reload, 8000）とフロント（next dev, 3000）を別ウィンドウで起動しなければならない。ローカルDBは `sqlite+pysqlite:///network_compass_dev.db`。フロントには `NETWORK_COMPASS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000` を設定する。 | | dev.ps1 | [運用][設定] |
| INF-320 | `scripts/dev_db_init.py` は `DATABASE_URL`（既定 `sqlite+pysqlite:///network_compass_dev.db`）に対し `Base.metadata.create_all` でテーブルを冪等に作成し "Tables ready: <url>" を出力しなければならない。 | | scripts/dev_db_init.py | [運用] |
| INF-321 | `scripts/test-integration.sh` は `docker compose up -d db` → pg_isready 待機 → `pytest tests/integration/ -m integration`（`POSTGRES_TEST_URL` 指定）を実行し、終了時（trap EXIT）に `docker compose down -v` で後片付けしなければならない。 | | scripts/test-integration.sh | [運用] |
| INF-322 | `scripts/new-issue.ps1` を課題ファイル作成の補助スクリプトとして備える（`docs/issues/` 運用用）。 | 内容は未精読 | scripts/new-issue.ps1 | [運用] |
| INF-323 | `.env.example` は、認証・OIDC関連（TSTE/DFI/TCI_AUTH, OIDC_ISSUER/AUDIENCE/JWKS_URL/ALGORITHMS/GROUPS_CLAIM/PSEUDONYM_KEY, IRA_KEY, IRA_HOLDOUT_PER_MILLE, 3種のROLE_MAP, Web側 OIDC_AUTHORIZE_URL/TOKEN_URL/CLIENT_ID/REDIRECT_URI/SCOPE/CLIENT_SECRET, ALLOWED_ORIGINS）をコメントアウトした既定オフの形で示さなければならない。本番では demo を受け付けず、oidc と JWKS URL が無ければすべて拒否する。 | ROLE_MAP例: `grp-pl=pl,grp-staff=staffing,grp-member=member,grp-hr=tno_hr,grp-admin=admin`（TSTE） | .env.example:14-42 | [設定][運用] |

## 18. アーキテクチャ境界（アーキテクチャテストが固定している要件）

| ID | 要件 | 値・詳細 | ソース | 種別 |
|---|---|---|---|---|
| INF-330 | バウンデッドコンテキスト TSTE（`app/tste`）, DFI（`app/dfi`）, TCI（`app/tci`）, Network側（それ以外）は、他コンテキストをimportしてはならない。各コンテキストは自身と外部ライブラリ（`external`）のみ参照可能。 | DR-19 | tests/test_context_boundaries.py:allowed_targets | [制約・不変条件] |
| INF-331 | 各コンテキストのアダプタ（`api/routes/<ctx>*.py`, `infrastructure/persistence/<ctx>*.py`, `commands/<ctx>_*.py`）は、自コンテキストと共有基盤（Network側"other"・外部）のみ参照でき、他コンテキストおよびそのアダプタを参照してはならない。 | | tests/test_context_boundaries.py:module_kind/allowed_targets | [制約・不変条件] |
| INF-332 | コンポジションルート（`main.py`, `api/router.py`）のみが全アダプタを名指しでimportでき、コンテキスト本体（`app.tste.domain...` 等）を直接importしてはならない。 | | tests/test_context_boundaries.py:COMPOSITION_ROOTS | [制約・不変条件] |
| INF-333 | Network側（`application/people.py`, `domain/...` 等）は TSTE/DFI/TCI のコード、およびそれらのAPIルートをimportしてはならない。 | | tests/test_context_boundaries.py | [制約・不変条件] |
| INF-334 | TCI（`app/tci`）は標準ライブラリ・pydantic・`app.tci` 自身のみをimportでき、TSTE/DFI/Network/DB層/FastAPI/sqlalchemy をimportしてはならない。動的import（`__import__`, `import_module`）も禁止。 | | tests/tci/test_boundary.py | [制約・不変条件] |
| INF-335 | TCIのソースは `relationship_strength`, `two_hop`, `contact_history`, `social_memory` の語を含んではならない（関係データ・閲覧履歴を扱わない）。 | FORBIDDEN_WORDS | tests/tci/test_boundary.py | [プライバシー][制約・不変条件] |
| INF-336 | IRA計測モジュール（domain/application/persistence/ira/commands の4つとゲート）は閉じた島でなければならず、`app.domain.effect_measurement` 等をimportできるのは計測自身（5ファイル）のみ。ゲートを使えるのは `api/dependencies.py`, `api/routes/recommendations.py`, `api/routes/interactions.py` のみ。 | | tests/test_ira_boundary.py:MAY_USE_THE_MEASUREMENT, MAY_USE_THE_GATE | [制約・不変条件][プライバシー] |
| INF-337 | IRAのレコード型（IraParticipantRecord, IraWindowRecord, IraCounterRecord）を名指しできるのは `infrastructure/persistence/models.py` と `ira.py` のみ。`api/` 配下、および推薦・インタラクション・インサイト・評価に関するコードは、`effect_measurement` や `ira_` を含んではならず、計測にアクセスしてはならない（HC-R3/R4）。 | | tests/test_ira_boundary.py | [プライバシー][制約・不変条件] |
| INF-338 | ゲートは `app.application.effect_measurement`, `app.domain.effect_measurement`, `app.infrastructure.persistence.ira`, `app.settings` 以外の自アプリモジュールをimportしてはならない（何が推薦されたか・誰と会ったかを読まない）。 | | tests/test_ira_boundary.py | [プライバシー][制約・不変条件] |
| INF-339 | 推薦・インタラクションのルートがゲートへ渡す引数は `current_person_id` のみ（キーワード引数なし）でなければならない。 | | tests/test_ira_boundary.py | [プライバシー][制約・不変条件] |

---

## コードから読み取れない／曖昧な点

1. **TCIのみ oidc の場合の authenticator**: `build_authenticator` は `tste_auth`/`dfi_auth` のみで oidc 判定する一方、`main.py` の本番チェックと TCI ルートは `tci_auth` も oidc 経路で使う。`TCI_AUTH=oidc` のみ設定した場合、authenticator が None となり TCI は `TCI_AUTH_NOT_CONFIGURED`（401）になる（意図的か漏れか不明）。（INF-061）
2. **マイグレーションとモデルの不整合**: `profile_views` テーブルと `person_skills.is_public` 列は ORM にあるが、`migrations/versions` に該当記述が見つからない。本番はアプリ起動時の `create_all`＋アドホックな `ALTER TABLE person_skills ADD COLUMN is_public`（main.py）で補っているように見える。CIが実行する `alembic check` との関係は未確認。また 0003 の一意制約名は `uq_recommendation_feedback_events_current_person_id`、モデルは `uq_recommendation_feedback_idempotency` で名称が異なる。
3. **本番でのスキーマ作成**: lifespan の `create_all` は環境に関係なく自前エンジン使用時に実行される。本番でもAlembic管理に加えて `create_all` が走る設計かは不明。
4. **IRA窓の更新タイミング**: `open_window` は既存の窓（期間を過ぎていても）をそのまま返し、新しい窓は運用者が `close` コマンドを実行して旧窓を畳み込んだ後にのみ開く。`close` を実行しない間、期限切れ窓の推薦群は推薦表示が窓に記録されず（`is_open` が偽）、比較群は推薦なしのままとなる。`close` の運用頻度は定義されていない。
5. **IRAで推薦が0件のとき**: `recommendations_for` は items が空でも窓を開く（推薦が一度も表示されなければその窓は推薦群ではカウントされない）。この仕様がPoVの母数にどう影響するかはコードからは判断できない。
6. **`close` と日付境界**: 窓の「開いている」判定は `today < opened_on + 14日`、クローズ対象は `opened_on <= today − 14日`。日付はUTC基準で、日本時間の運用日との境界差は考慮されていない。
7. **identity_links の `--operator` 検証**: `_apply`/`_revoke` の「誤った --operator はドライランでも使用方法エラー」というコメントに対し、`_operator()` は `--commit` なしでは None を返すだけで検証しない。実際はドライランでは検証されない。
8. **argparse の終了コード**: 引数エラー時の終了コードは argparse の既定（2）であり、`EXIT_REFUSED=2` と同値になる。使い分けは定義されていない。
9. **暫定値**: `WINDOW_DAYS=14`、`MIN_CELL=10`、`RETENTION_DAYS=90`、`dfi_min_cell`（未設定）、`ira_holdout_per_mille`（既定なし）は Privacy／データオーナー決定待ち。確定値はコードにない。
10. **`/health` の範囲**: `HealthResponse` は liveness のみで、DB接続は確認しない（DB確認は別コマンド）。レスポンスの具体的フィールドは本領域では未確認。
11. **CORSメソッド**: `PUT`/`DELETE`/`PATCH` は許可されていない。dev.ps1 のコメントには「POST/PUT」とあるが、APIが他のメソッドを使うのか（フロント側のプロキシ経由か）は不明。
12. **dev.ps1 の表示**: 「250名 + Accenture 40名」を投入するとメッセージで述べるが、実行するのは `demo_reset`（既定 family=demo のみ）で、accenture 族は投入されない。
13. **`persistence/repositories.py` の全行ロード**: 規模の上限（約500人）超での挙動・移行手順は `docs/architecture/scaling.md` に委ねられており、コード側に上限チェックは無い。
14. **`scripts/new-issue.ps1`** は内容を精読していない（INF-322は存在のみ）。
15. **Web側OIDCサインイン**（authorize/token URL, PKCE等）は `.env.example` に項目のみ存在し、本領域（API）には実装がない。
16. **audit保存の詳細ポリシー**（保持期間・削除）は TSTE/DFI/TCI 監査テーブルについてコードに定義がない（TCI反応のみ90日保持コマンドがある）。
17. **ロール文字列の検証**: ロールマップの右辺（role）は設定時には検証されず、実リクエスト時に各コンテキストの Role 列挙で不正なら403になる（起動時検証はない）。
