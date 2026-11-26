# ADR-016: TSTE の本人確認と権限を、自己申告のヘッダーから「検証された本人確認」へ移す

**Status:** **Proposed** — 2026-11-18 に、推奨案（A: OIDC + BFF）で進める指示があり、**段階 1・2 を実装した**（合成データ・偽の IdP のみ）。DR-06b〜e は推奨どおりの暫定。**段階 3 は実装した（セッション Cookie→Bearer の転送、Origin 確認、ログアウト、2026-11-25 にログイン〈認可コード＋PKCE〉とセッションの発行）。更新トークン・アイドルでの失効・IdP 側での失効は無い。同日、署名検証（JWKS・RS256／ES256 など。PyJWT）も実装した（段階 4 の部品）。偽の IdP との通し検証は済み。実際の IdP との接続はまだ無い**
**Date:** 2026-11-17
**Relates to:** ADR-011（TSTE の隔離）、ADR-014（People Support。認証が前提）、`09_decision_required.md`（DR-06）、PROS-NFR-02（RBAC+ABAC+Purpose）、PROS-NFR-08（Fail Closed）
**Source:** `services/api/app/api/routes/tste.py`（`get_gate`）、`app/api/dependencies.py`（`resolve_current_person_id`）、`apps/web/lib/api/tste.ts`、`apps/web/lib/server/tste-proxy.ts`

## Context

### 現状（コードで確認した事実）

1. **TSTE の身元は、リクエストのヘッダーが決める。** `X-TSTE-Role`（pl / staffing / member / tno_hr / admin）と `X-TSTE-Actor`（任意の仮名 ID）を、そのまま信じる。本番以外でロールが無指定なら `pl` として扱う。
2. **`member` は他人になれる。** `X-TSTE-Actor` に他人の ID（例 `p-a`）を書けば、その人の `/me/*`（希望の公開、支援の承諾）を読み書きできる。本人確認ではなく自己申告のため。
3. **本番でも、ヘッダーの中身は検証されていなかった。** 本番では「ロールのヘッダーが付いているか」だけを見て、`X-TSTE-Role: admin` と名乗れば通る状態だった（**2026-11-17 に是正。段階 0**）。
4. **Network 本体は、本番では常に閉じている。** `resolve_current_person_id` は、開発・テストでだけ `X-Network-Compass-Persona`（または既定の `A001`）を受け付け、本番ではヘッダーの有無によらず 401 `AUTHENTICATION_REQUIRED` を返す。
5. **ブラウザが身元を決める。** Web は、ロールと操作者 ID を `sessionStorage` に持ち、すべての要求のヘッダーに付ける。Next のプロキシ（`tste-proxy.ts`）は、そのヘッダーを検証せずに API へ転送する。
6. **セッション・Cookie・トークン・SSO は無い。** CORS は `http://localhost:3000` だけ許可（`allow_credentials=True`）。監査ログには、自己申告のロールと操作者 ID が残る。
7. **「本人」の意味。** `member` の本人は、データセット上の `TstePerson.person_id`（例 `p-a`）で、操作者 ID と同じ文字列。両者を結び付ける表は無い。

### 問題

このままでは、**実ユーザーの前（G3）にも、People Support（ADR-014）にも、本人専用の機会マップ（CG-06）にも進めない。** 権限の許可表（`PERMISSIONS`）と監査は正しく動くが、その入力である「誰か」が信用できない。

## 満たすべき条件

1. **身元は、検証された情報だけから決まる。** ブラウザや呼び出し元が名乗った値で決めない。
2. **Fail Closed。** 認証手段が無い・検証できないときは拒否する（本番では起動時にも拒否できる）。
3. **ロールの出どころは認証基盤。** 本番に「デモ用のロール切替」は無い。複数のロールを持つ人が選べるのは、**付与された範囲の中だけ**。
4. **`member` は、自分の `person_id` にだけ結び付く。** 自己申告では結び付かない。
5. **実在の識別子を TSTE の保存データ・監査に持ち込まない。** 仮名にする（HC-T3・ADR-011 の趣旨）。
6. **有効期限・失効・ログアウトがある。**
7. **既存の許可表・`AccessGate`・監査は変えない。** 差し替えるのは「身元の取り方」だけ。
8. **デモの切替は残してよいが、明示的な設定でだけ有効**にし、本番では有効にできない。

## 選択肢

| | 方式 | 利点 | 難点 |
|---|---|---|---|
| **A** | API が OIDC のアクセストークン（JWT）を検証する。Web は、サーバー側（Next の BFF）がセッション Cookie（httpOnly・Secure・SameSite）を持ち、API への要求にトークンを付ける。**ブラウザにトークンを渡さない** | 検証が API の中で完結し、前段のネットワーク構成に依存しない。ブラウザが身元を決められない | IdP の情報（issuer・audience・グループの出し方）が要る。BFF の実装が要る |
| **B** | 前段のゲートウェイ（oauth2-proxy・社内の認証プロキシなど）が認証し、署名付きヘッダーで API に渡す | API の変更が小さい | ヘッダーを信頼してよい経路が、ネットワークで守られていることが前提。守れていないと偽造できる。環境依存が大きい |
| **C** | 現状（デモ用ヘッダー）を維持し、本番では動かさない | 追加の実装が無い | 実ユーザーには進めない。合成データ専用のまま |

## Decision（提案）

### 1. 方式: **A（OIDC + BFF）を推奨。C はデモ用として明示的に残す。** B は、組織の基盤が提供し、経路を保証できるなら代替にできる

### 2. 構成（A の場合）

- **`Authenticator` の差し込み口**を作る（`Identity(role, actor_id)` を返す）。`get_gate` は、設定で選ばれた Authenticator だけを呼ぶ。`AccessGate`・`PERMISSIONS`・監査は、そのまま使う。
- **設定 `NETWORK_COMPASS_TSTE_AUTH`**: `demo`（現行のヘッダー方式）／`oidc`／未設定。**本番で `demo` は起動時に拒否。** 未設定の本番は、段階 0 のとおり全 TSTE ルートが 401（`TSTE_AUTH_NOT_CONFIGURED`）。
- **ロールの対応:** IdP のグループ／ロールの claim を、設定の表で `TsteRole` に対応づける。複数のロールが付与されている人は、`X-TSTE-Role` で、**付与された中から**選ぶ。付与されていないロールを名乗っても拒否する。
- **仮名の操作者 ID:** `actor_id` は、IdP の `iss` と `sub` から、秘密鍵つきのハッシュ（HMAC-SHA256）で作る（`ActorId` の書式に収まる長さ）。実在の識別子は TSTE に入らない。鍵は秘密情報の保管先で管理する。
- **本人の結び付け:** 仮名の `actor_id` と `TstePerson.person_id` を結ぶ表（`tste_identity_links`）を持つ。**表を管理するのはデータ所有者（HR 側）で、本人ではない。** `oidc` モードでは `X-TSTE-Actor` を無視し、`member` の `/me/*` は、結び付いた `person_id` だけに働く。結び付きが無ければ 403（`TSTE_PERSON_NOT_LINKED`）。
- **BFF（Next）:** セッション Cookie から身元を取り、API へ `Authorization: Bearer` を付ける。**ブラウザが送った `x-tste-*` ヘッダーは捨てる。** 状態を変える要求（POST・PUT）は、Origin を確認する（SameSite と併用）。
- **有効期限:** アクセストークンは短命。アイドルタイムアウトとログアウトを持つ（時間は DR-06d）。
- **監査:** 仮名の `actor_id` とロールを記録する（現状と同じ形。内容は残さない）。

### 3. 段階

| 段階 | 内容 | 前提 |
|---|---|---|
| 0 | **本番を閉じる。** 本番では、名乗られたロールを信用せず、TSTE のルートを常に 401（`TSTE_AUTH_NOT_CONFIGURED`）にする | **完了（2026-11-17）** |
| 1 | `Authenticator` の差し込み口と、`NETWORK_COMPASS_TSTE_AUTH=demo` の明示（挙動は変えない）。本番で `demo` を起動時に拒否 | 本 ADR の承認 |
| 2 | OIDC の Authenticator（**テスト用の偽の IdP**・合成ユーザーで検証）、ロール対応、仮名化、本人の結び付き | DR-06a〜c |
| 3 | BFF のセッション（Cookie）、Origin 確認、ログアウト・期限 | DR-06d |
| 4 | 実際の IdP への接続 | セキュリティ・Privacy の承認（G3 の一部） |

段階 1〜3 は合成データのまま、偽の IdP で完結できる。実際の IdP の情報や実ユーザーは、段階 4 まで要らない。

### 4. 受入テスト（先に書く）

- 本番で、どんなヘッダーを付けても TSTE は 401。（段階 0 で実装済み）
- `oidc` モードで、ヘッダーのロール・操作者 ID を偽っても、トークンの身元だけが使われる。
- 署名・issuer・audience・有効期限のどれかが不正なトークンは拒否される。
- 付与されていないロールを名乗ると拒否される。付与された範囲では選べる。
- 結び付いていない `member` は `/me/*` で 403。他人の `person_id` には届かない。
- `x-tste-*` を付けた要求が、BFF で捨てられる。
- 本番で `demo` を指定すると、起動時に失敗する。
- 既存の許可表・監査のテストが、`demo`・`oidc` の両方で同じ結果になる。

## Consequences

- 実ユーザー・People Support・本人専用画面への道が開く。認証より先に進められなかった範囲（G3、ADR-014、CG-06）の前提が揃う。
- 段階 0 により、**本番の TSTE は今は使えない**（意図した状態。合成データ専用のデモのため）。
- 仮名と本人の結び付きの表は、新しい個人関連データになる。管理者、保存期間、アクセス権の決定が要る（DR-06c）。
- BFF の追加で、Web の構成が変わる。API の `view_*` の許可表は変わらない。

## Alternatives considered

- **API が、Cookie のセッションを直接持つ。** ブラウザ・API 間の状態管理が増える。BFF で足りる。
- **ロールを、ユーザーが自由に切り替える（現行のデモ）。** 実運用では不可。`demo` に限る。
- **本人の結び付きを、IdP の claim（社員番号など）から直接作る。** 実在の識別子が TSTE に入る。仮名化と表を挟む。

## Reconsider when

- IdP とプロトコルが決まったとき（DR-06a）。B のほうが適すと分かったとき。
- Network 本体と TSTE で身元を共通にする方針が決まったとき（DR-06e）。TCI・DFI の権限モデル（DR-21）が決まったとき。
- Privacy / Security / Legal から、仮名化・保存期間の指示が出たとき。

## 実装状況（段階 1・2、2026-11-18）

実装した範囲: 共通の `app/auth/`（`Identity`・`Authenticator`・OIDC のクレーム検査・仮名化・ロール選択）、`app/api/auth_gate.py`、TSTE と DFI のゲート（`get_gate`）、`tste_identity_links`（移行 0012、読み取りのみ）。受入テストは `tests/auth/`（114 件。変異 45 種中 42 種を検出、残り 3 種は他の検査が先に守る等価な変更）。

- **差し込み口:** `Identity` は仮名の subject と IdP のグループだけを持ち、context のロールを含まない（DR-21 に沿う）。TSTE と DFI が、それぞれのロール対応表（`NETWORK_COMPASS_TSTE_ROLE_MAP`・`NETWORK_COMPASS_DFI_ROLE_MAP`、`group=role,...`）で変換する。複数のロールを持つ人は、付与された中からだけ選べる。
- **設定:** `NETWORK_COMPASS_TSTE_AUTH`・`NETWORK_COMPASS_DFI_AUTH`（`demo`／`oidc`／未設定）。未設定は、本番以外で `demo`、本番では全拒否（401 `*_AUTH_NOT_CONFIGURED`）。**本番で `demo` は設定の構築時に拒否**。本番で `oidc` かつ検証部品が無ければ、起動を拒否する。
- **署名検証は差し込み式。** クレーム（issuer・audience・期限・nbf・iat・アルゴリズムの許可表・`none` 禁止・`crit` 拒否・サイズ上限・グループの形）は自前で検査する。署名そのものは `SignatureVerifier` が行い、`True` 以外・例外は拒否。段階 1・2 のテストは HS256 の偽の IdP（`tests/auth/idp.py`）で行い、本番コードには含めない。
- **署名検証の実装（2026-11-25。DR-06 の暗号ライブラリは「実績のあるライブラリを追加する」案 A に決定。ユーザー）:** `app/auth/jwks.py`。暗号は **PyJWT 2.15.1（`cryptography` を伴う）**に任せ、自作しない。このモジュールは「どの鍵を使うか」と「疑わしいものの拒否」だけを担う。RS256／384／512・PS256／384／512・ES256／384／512 のみ（HS\*・`none`・EdDSA は設定できない。公開鍵を HMAC の秘密にする型の攻撃を防ぐ）。鍵は設定した https の URL（`NETWORK_COMPASS_OIDC_JWKS_URL`。リダイレクトなし、5 秒、64 KB まで）から取り、`kid` で 1 本だけ選ぶ（`kid` が無く複数あるとき、同じ `kid` が複数あるときは拒否）。鍵の型・曲線・`use`・`key_ops`・`alg` が合わないもの、秘密部分（`d`）を含むもの、2048 ビット未満の RSA は使わない。キャッシュは 1 時間。未知の `kid` は、前回の取得から 60 秒以上たっているときだけ 1 回取り直す（ローテーションへの対応と、取得先への連打の防止）。取得に失敗したときは、すでに信頼している鍵だけを使い続け、新しい鍵は受け付けない。起動時には取りに行かず、最初の要求のときに取る。`oidc` を設定した環境で、JWKS の URL・issuer・audience・仮名の鍵（32 バイト以上）のどれかが欠けると、起動時に失敗する（本番では、`oidc` なのに URL が無い場合も起動しない）。受入テストは `tests/auth/test_jwks.py`（41 件。実際の RSA・EC 鍵で署名。変異 22 種のうち 21 種を検出。残る 1 種は、PyJWT 側でも拒否される鍵の型の検査で、二重の防御）。**社内の許可パッケージの確認と、実際の IdP の issuer・audience・JWKS の URL は、段階 4 の接続の前に要る。**
- **仮名:** `u-` + HMAC-SHA256（`iss`＋`sub`）の先頭 32 桁。鍵は 32 バイト以上で、`NETWORK_COMPASS_OIDC_PSEUDONYM_KEY`（設定の表示には出ない）。IdP の実 ID は TSTE・DFI に入らない。
- **本人の結び付き:** `oidc` の `member` は、`tste_identity_links`（仮名→`person_id`）に結び付いた人だけ。無ければ 403 `TSTE_PERSON_NOT_LINKED`。`X-TSTE-Actor` は無視する。**この表の登録・管理の操作は無い**（データ所有者が管理する前提で、読み取りだけ。DR-06c）。
- **段階 3 の実装済み部分（Web 側。2026-11-24 にコミット）:** `apps/web/lib/server/identity-forward.ts`。`oidc` のとき、httpOnly の Cookie `nc_session` を Bearer に変えて API へ転送し、ブラウザが名乗った本人のヘッダー（アクター）は捨てる（ロールだけは、付与された中から選ぶために転送し、API が検査する）。状態を変える要求は、同じサイト（または設定で許可した Origin）からだけ通す（`NETWORK_COMPASS_ALLOWED_ORIGINS`）。`POST /api/session/logout` は Cookie を消す。TSTE・DFI の中継の両方が使う。`demo` は、本番以外でだけ名乗りのヘッダーを通し、本番では 401。受入テストは `apps/web/tests/identity-forward.test.ts`。
- **ログインとセッションの発行（2026-11-25）:** `apps/web/lib/server/oidc-login.ts` と `/api/session/login`・`/api/session/callback`。認可コード＋PKCE（S256）。`GET /api/session/login?returnTo=/…` が、IdP の認可 URL へ送る（`state` とコード検証子は、短命〈10 分〉の httpOnly Cookie `nc_login` に持つ。パスは `/api/session` だけ）。戻り先は、このサイトのパスだけ（`//host`・`\`・制御文字・`/api/session` は `/` に直す）。`callback` は、`state` が一致し、証明の形が正しいときだけ、サーバー側でコードをトークンに交換する（`state` が違えば IdP へは問い合わせない）。リダイレクトなし、5 秒、応答 16 KB まで。トークンは JWT の形で 3800 文字以下、`token_type` は bearer、`expires_in` は有限の正の数でなければ、セッションを作らない。通れば httpOnly の `nc_session` に入れる（有効期間は `expires_in`。60 秒〜8 時間に収める）。失敗は、理由の短い符号（`denied`・`state`・`exchange`）だけを付けて `/` に戻す。ブラウザにトークンは渡らない。設定は Web 側の `NETWORK_COMPASS_OIDC_AUTHORIZE_URL`・`TOKEN_URL`・`CLIENT_ID`・`REDIRECT_URI`・`SCOPE`・`CLIENT_SECRET`（`.env.example`）。登録済みの `REDIRECT_URI` だけを使い、`Host` ヘッダーからは作らない。いずれかが欠けると、ルートは 404（存在しないのと同じ）。受入テストは `apps/web/tests/oidc-login.test.ts`（34 件。変異 33 種のうち 32 種を検出。残る 1 種は、型の検査が `Number.isFinite` と重なる同値な変異）。
- **通し検証（2026-11-25、使い捨て）:** 自己署名の https で動く偽の IdP（RS256）、実際の API（PyJWT・JWKS）、実際の Next で、ログイン〈302→302→302→200〉、ロール `pl` での API 呼び出し（200）、付与されていない `admin` の名乗り（403）、署名を壊したトークン（401）、claim を書き換えたトークン（401）、でたらめの `code`・`state` のコールバック（`login_error=state`）、ログアウト後（401）を確認した。**ブラウザでの操作は、まだ確認していない。**
- **この方式の限界:** 更新トークンを使わないので、トークンの有効期限でセッションが終わり、再ログインになる。アイドルでの失効は無い。ログアウトは Cookie を消すだけで、IdP 側のセッションとトークンは失効しない（段階 4）。AppRail などに、ログインのボタンはまだ無い（URL で `/api/session/login` を開く）。トークンは Cookie に入れるので、大きなトークン（グループが多い人）は入らず、ログインに失敗する。
- **未着手:** 段階 4（実際の IdP との接続）。Network 本体の認証との共通化（DR-06e）。`tste_graph` と Network 側のルートは変更していない。

## 追記（2026-11-17）: TCI・DFI から見た範囲

[ADR-017](ADR-017-tci-team-context-intelligence.md)（TCI）・[ADR-018](ADR-018-dfi-decision-flow-intelligence.md)（DFI）は、案件の所属、受任関係、出典の ACL など、**静的なロールでは決まらない権限**を必要とする。本 ADR の「ロールの出どころは IdP のグループ」だけでは足りないため、次の点を DR-06 と一緒に決める（DR-21）:

- 本人確認を TSTE 専用にせず、**共通の本人確認（誰か）と、context ごとの権限（何をしてよいか）**に分ける。
- 案件の所属・受任関係の判定の出どころ。
- DR-06e（Network 本体と共通にするか）を前倒しで決める。

段階 1 の `Authenticator` の差し込み口は、この分け方に合わせて作る（`Identity` に TSTE のロールを埋め込まない）。

## 決める項目（`09_decision_required.md` の DR-06a〜e）

a. 認証方式（推奨 A + BFF。代替 B）　b. ロールの出どころ（IdP のグループか、HR 側の表か）　c. 仮名の作り方・鍵の管理・本人の結び付きの管理者　d. セッションの方針（期限・アイドル・ログアウト）　e. Network 本体の認証との共通化
