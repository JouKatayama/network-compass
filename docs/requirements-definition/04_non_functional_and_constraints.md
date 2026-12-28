# 04 非機能要件と制約条件（要件定義書）

**作成日:** 2026-12-28
**対象:** ブランチ `feature/ui-redesign-v7`（コミット 438c43b の時点。作業ツリーに未コミットの変更が 4 ファイル、未追跡が 1 ファイルある）
**データ:** 合成データだけ。実在の社員・顧客・案件のデータは扱わない（ADR-011、G3 の承認が先）。
**読む人:** セキュリティ・プライバシーの審査者、運用者、プロダクトオーナー、開発者。

> **この文書は承認ではない。** 今あるコード・設定・設計書から「求められていること」と「今どこまで満たしているか」を書き起こしたもの（逆起こし）。ここで「充足」と書いても、所管部門の承認や G2・G3 の通過を意味しない。Claude Code は承認者にならない（CON-07）。

---

## 0. この章の読み方

### 0.1 出典の優先順位

食い違いがあるときは、上にあるものを正とし、食い違いをその場で書いた。

1. コードと設定（`services/api/**`、`apps/web/**`、`docker-compose.yml`、`.github/workflows/ci.yml`）
2. 基本設計 [06_non_functional.md](../basic-design/06_non_functional.md)・[01_system_overview.md](../basic-design/01_system_overview.md)
3. 詳細設計 [02_platform_and_data.md](../detailed-design/02_platform_and_data.md) と、各章の末尾の「読み取れない点・不整合」
4. [AGENTS.md](../../AGENTS.md)、[privacy-security.md](../architecture/privacy-security.md)、[scaling.md](../architecture/scaling.md)、[ai-design-principles.md](../product/ai-design-principles.md)
5. v7 の文書 [05_permissions_and_privacy.md](../redesign-v7/05_permissions_and_privacy.md)、[08_test_report.md](../redesign-v7/08_test_report.md)、[10_release_and_rollback.md](../redesign-v7/10_release_and_rollback.md)
6. v7 仕様 [Network_Compass_v7_Claude_Code_Implementation.md](../requirements/Network_Compass_v7_Claude_Code_Implementation.md) の §7（権限・同意・禁止事項）、§9（非機能要件）、§11（受入試験・Critical Gate）

### 0.2 要件の書き方

各要件は次の 6 項目で書く。

| 項目 | 中身 |
|---|---|
| 要件 | 確かめられる 1 文。数値は実装・設定の値 |
| 優先度 | **Must**（無いと合成データの範囲でも使えない、または不変条件に反する）、**Should**（実データ・本番の前に要る）、**Could**（あると良い） |
| 充足状況 | 下の 0.3 の 5 つのどれか |
| 受入基準 | 何をすれば満たしたと言えるか |
| 根拠 | 設計書の節、コードの `path:line` |
| 試験 | 守っている試験・CI の段。無ければ「なし」 |

### 0.3 充足状況の印

| 印 | 意味 |
|---|---|
| **充足** | コードにあり、試験か CI の段で守られている（手元で実行して通った。CI が緑かは TST-10 を参照） |
| **一部** | 仕組みはあるが、抜け・例外・未検証の環境がある |
| **未充足** | 仕組みが無い、または要件に反する振る舞いがある |
| **未計測** | 測っていない。性能は**一度も測っていない**ので、性能の数値の要件はすべてこれ |
| **承認待ち** | 値や方針を所管部門・プロダクトオーナーが決めるまで確定できない |

### 0.4 用語

- **本番**: `NETWORK_COMPASS_ENVIRONMENT=production`（API）と `NODE_ENV=production`（Web）で動かしたときの、**コードの振る舞い**。本番の環境そのものは存在しない（ENV-04）。
- **中核のつながり**: ホーム・マイネットワーク・人物・記録・推薦・Ramp・スキル・公開と同意など、`/api/v1/me/**`・`/people/**`・`/interactions` ほか。
- **文脈**: TSTE（チーム設計）・DFI（判断の流れ）・TCI（チームの文脈）・ジャーナル・成長のスタジオ。文脈ごとに本人確認の方式を持つ。
- **中継（BFF）**: Next.js の `/api/**`。ブラウザは API を直接呼ばない。

---

## 1. セキュリティ（NFR-SEC）

### NFR-SEC-01 本番では demo 方式で API を起動しない
- 要件: `NETWORK_COMPASS_ENVIRONMENT=production` で、5 文脈のどれかの `NETWORK_COMPASS_<文脈>_AUTH` が `demo`、または `demo`・`oidc` 以外の値なら、API は起動しない。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 上の組み合わせで `ApiSettings` を作ると `ValueError` で止まる。
- 根拠: `services/api/app/settings.py:137-148`。基本設計 06 §1.2、詳細設計 02 §2.5。
- 試験: `services/api/tests/auth/test_hardening.py`、`tests/auth/test_gates.py`

### NFR-SEC-02 本番で方式が未設定の文脈は全部拒む
- 要件: 本番で `*_AUTH` が未設定の文脈は、すべての要求に 401 `<文脈>_AUTH_NOT_CONFIGURED` を返す。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 本番・未設定で各文脈の任意の経路を呼ぶと 401 と上のコードが返る。
- 根拠: `services/api/app/api/auth_gate.py:23`、`api/routes/tste.py:137`、`dfi.py:86`、`tci.py:65`、`journal.py:55`、`growth.py:49`。
- 試験: `tests/auth/test_gates.py`、`tests/tste/test_decisions.py`（本番 401）

### NFR-SEC-03 本番で oidc なのに署名の鍵が無ければ起動しない
- 要件: 本番で 1 つでも `*_AUTH=oidc` があり、`NETWORK_COMPASS_OIDC_JWKS_URL` が無い（検証器が組めない）なら起動しない。JWKS の URL は `https://` だけ許す。仮名の鍵が 32 バイト未満、issuer・audience が空のときも起動しない。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 上の各条件で `create_app()` が `RuntimeError`/`ValueError` で止まる。本番以外で鍵の URL が無いときは起動し、要求が 401 になる。
- 根拠: `services/api/app/main.py:82-97`、`settings.py:149-150`。基本設計 06 §1.2。
- 試験: `tests/auth/test_hardening.py`

### NFR-SEC-04 OIDC のトークンを API が検証する
- 要件: `Authorization: Bearer`（8192 文字まで）の JWT を、許可したアルゴリズム（既定 `RS256`・`ES256`。`none`・HS 系は不可、`crit` は拒否）と、https の JWKS（リダイレクト不可・5 秒・64 KiB・50 鍵まで、1 時間キャッシュ、未知の `kid` で最短 60 秒おきに取り直し、RSA は 2048 ビット以上）で検証し、`iss`・`aud` の一致、`exp` 必須、`nbf`・`iat` は 30 秒の猶予、`sub` 1〜256 文字、グループ 100 件までを確かめる。失敗の理由は返さず 401 `AUTHENTICATION_REQUIRED`。
- 優先度: Must ／ 充足状況: **一部**（実装と試験はある。**実際の IdP には一度もつないでいない**）
- 受入基準: 試験の IdP で各違反が 401 になる。加えて、採用する IdP の実トークンでログインから API 呼び出しまで通る（未実施）。
- 根拠: `services/api/app/auth/oidc.py:101-161`、`auth/jwks.py:89,108-172`。詳細設計 02 §4.4。
- 試験: `tests/auth/test_oidc.py`、`tests/auth/test_jwks.py`（試験用の `tests/auth/idp.py`）

### NFR-SEC-05 中核のつながりは本番で開発用の本人を受け付けない
- 要件: 本番では、中核のつながりの経路は `X-Network-Compass-Persona` と `NETWORK_COMPASS_DEVELOPMENT_PERSONA` を使わず、常に 401 `AUTHENTICATION_REQUIRED` を返す。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 本番設定でペルソナのヘッダーを付けて `/api/v1/me/network` などを呼ぶと 401。
- 根拠: `services/api/app/api/dependencies.py:35-38`。v7 仕様 AT-012。
- 試験: `tests/api/test_api_v01.py`

### NFR-SEC-06 中核のつながりに本番の本人確認がある
- 要件: 中核のつながりは、本番で確かめた本人（OIDC など）の ID だけで読み書きする。
- 優先度: Should（実データの前に Must） ／ 充足状況: **未充足**
- 受入基準: 本番設定で、ログインした本人が自分のマイネットワークを読め、他人の ID では読めない。
- 根拠: 経路が無い（基本設計 06 §1.12 S3、§9 #1）。方式は DR-06（D13、DEC-02）で決める。
- 試験: なし

### NFR-SEC-07 Web の中継は本番で demo の本人を渡さない
- 要件: `NODE_ENV=production` のとき、文脈の方式が `oidc` でなければ、中継は本人のヘッダー（`X-<文脈>-Role`・`-Actor`）を API に渡さず 401 `AUTH_NOT_CONFIGURED` を返す。`oidc` のときは、ブラウザが送った操作者のヘッダーを捨て、Cookie のトークンを Bearer にして渡す。開発用の診断ページ `/api/debug-js` は 404。
- 優先度: Must ／ 充足状況: **充足**（2026-12-28 に書き出しの経路も揃えた。SEC-08）
- 受入基準: 本番ビルドで demo の文脈の経路を呼ぶと 401。oidc で `X-<文脈>-Actor` を送っても API に届かない。
- 根拠: `apps/web/lib/server/identity-forward.ts:62-83`（`:77` で本番は `null`）、`:85-90`。
- 試験: `apps/web/tests/identity-forward.test.ts`

### NFR-SEC-08 TSTE の書き出しの中継も本番で閉じる
- 要件: `/api/tste/datasets/{id}/export` は、ほかの TSTE の中継と同じく、本番の Web で demo の文脈を拒む。
- 優先度: Must ／ 充足状況: **充足**（2026-12-28。本番で本人の方式が無ければ 401 `AUTH_NOT_CONFIGURED` を返し、API に送らない）
- 受入基準: 本番ビルドの Web・demo の API で書き出しを呼ぶと 401 になる。
- 根拠: `apps/web/app/api/tste/datasets/[datasetId]/export/route.ts:20-21`（`identityHeaders` が `null` なら `refusedInProduction()`）。基本設計 06 §1.2・§1.12 S4、詳細設計 05 §11 #4（いずれも解消済み）。
- 試験: `apps/web/tests/tste-export-route.test.ts`

### NFR-SEC-09 Web のログインは認可コード＋PKCE で行う
- 要件: ログインは認可コード＋PKCE（`S256`）、`state` は Cookie の値と定時間で比べ、戻り先は `/` で始まる 200 文字までのパス（`//`・`\`・制御文字・`/api/session` は拒否）、トークン交換は 5 秒・リダイレクトを追わない・16 KiB まで、IdP の URL は本番で `https` だけ。
- 優先度: Must ／ 充足状況: **一部**（ログインの入口が **TSTE か DFI が `oidc` のときだけ**出る。TCI・ジャーナル・成長だけを oidc にすると入口が無く常に 401。実 IdP では未検証）
- 受入基準: 試験の IdP でログイン・コールバック・戻り先の拒否が通る。5 文脈のどれか 1 つでも oidc なら入口が出る。
- 根拠: `apps/web/lib/server/oidc-login.ts:49,119-142,233-269`。詳細設計 02 §4.6。
- 試験: `apps/web/tests/oidc-login.test.ts`

### NFR-SEC-10 Cookie の属性
- 要件: セッションの Cookie `nc_session` は `Path=/; HttpOnly; SameSite=Lax`、寿命は `expires_in` を 60〜28800 秒（8 時間）に丸めた値。ログイン中の Cookie `nc_login` は `Path=/api/session; HttpOnly; SameSite=Lax; Max-Age=600`。本番ではどちらも `Secure` を付ける。リフレッシュトークンは扱わない。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 本番・本番以外それぞれで `Set-Cookie` の属性が上のとおり。
- 根拠: `apps/web/lib/server/oidc-login.ts:103-104`、`identity-forward.ts:92-95`。基本設計 06 §1.4。
- 試験: `apps/web/tests/oidc-login.test.ts`

### NFR-SEC-11 セッションの失効
- 要件: ログアウトで Cookie を消し、IdP 側のトークンの扱い（失効・期限）を IdP と決めた方針に従う。
- 優先度: Should ／ 充足状況: **一部**（Cookie はアクセストークンそのもので、ログアウトは Cookie を消すだけ。漏れたら最大 8 時間使える）
- 受入基準: 失効の方針が決まり、その方針で漏れたトークンの有効時間が説明できる。
- 根拠: 基本設計 06 §1.4・§1.12 S12。
- 試験: なし

### NFR-SEC-12 認可はサーバーで決める
- 要件: 誰が何をできるかは API が決める。文脈ごとの権限表（`<文脈>/domain/governance.py`）を `AccessGate` が操作の前に確かめ、許可も拒否も監査に残す。画面の出し分けは補助で境界にしない。v7 でロールを増やさず、既存ロールの許可を広げない。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 画面を通さず API を直接呼んでも、権限表に無い操作は拒まれる。
- 根拠: 基本設計 06 §1.5、[05_permissions_and_privacy.md](../redesign-v7/05_permissions_and_privacy.md) §2・§3、v7 仕様 §7.2。
- 試験: `tests/tste/test_decisions.py`、`tests/dfi/test_service.py`、`tests/tci/`、`tests/journal/`、`tests/growth/`

### NFR-SEC-13 404 と 403 の使い分け
- 要件: ロールの権限表に無い操作は 403（例 `<文脈>_ROLE_NOT_GRANTED`、`DFI_FORBIDDEN`）。操作の権限はあるが対象が無い・見る範囲の外なら **404**（「無い」と「あなたのものではない」を区別しない）。見えている対象に本人でない人が本人の操作をしたら 403（`DFI_ACTOR_NOT_PERMITTED` など）。機能のスイッチが切れていれば 404（経路を登録しない）。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 他人の DFI 依頼・参加していない TCI 案件・他人が送った TSTE の支援依頼の取り消しで 404 が返り、本文に対象の有無が出ない。
- 根拠: 基本設計 06 §1.5、`services/api/app/main.py:212-225`。v7 仕様 AT-037。
- 試験: `tests/dfi/test_service.py`、`tests/tci/`、`tests/tste/test_decisions.py`

### NFR-SEC-14 demo 方式はヘッダーを信じることを前提に閉じた環境だけで使う
- 要件: demo 方式（本番以外）は `X-<文脈>-Role`・`-Actor` をそのまま本人とするので、合成データの閉じた環境でだけ使い、他人に公開しない。TSTE はロールが無いと `pl` とみなす。
- 優先度: Must ／ 充足状況: **一部**（本番では閉じるが、本番以外では誰にでもなれる。運用の約束に頼っている）
- 受入基準: 合成環境の公開範囲が運用の手順に書かれ、実データの前に OIDC に切り替わっている。
- 根拠: 基本設計 06 §1.1・§1.12 S1。v7 仕様 §7.2「フロントが渡す role や actor を信頼しない」。
- 試験: なし（運用の要件）

### NFR-SEC-15 監査の画面は与えられたロールで読む
- 要件: 監査と機能の状態の画面（`/governance`、UI-35）は、本人に与えられた `admin` ロールでだけ各文脈の監査を読む。
- 優先度: Should ／ 充足状況: **一部**（画面が自分で `X-<文脈>-Role: admin`、操作者 `admin-demo` を送る。demo では誰でも全文脈の監査を読める。oidc では与えられていなければ 403）
- 受入基準: oidc で `admin` を持たない利用者が `/governance` を開くと 403 の表示になる。
- 根拠: `apps/web/lib/api/governance.ts:60,121`。基本設計 06 §1.12 S2。
- 試験: なし（画面の試験はあるが、ロールの偽装を拒む試験は無い）

### NFR-SEC-16 書き込みの Origin を確かめる（CSRF）
- 要件: 中継は `GET`・`HEAD`・`OPTIONS` 以外の要求で `Origin` を確かめ、要求 URL 自身のオリジンか `NETWORK_COMPASS_ALLOWED_ORIGINS` のどれかと完全一致しなければ 403 `ORIGIN_NOT_ALLOWED`。`Origin` が無い要求も拒む。
- 優先度: Must ／ 充足状況: **一部**（仕組みと試験はある。本番ビルド（`next start`）では自分の URL のホストが `localhost` になり、`127.0.0.1` で開くと書き込みがすべて 403 になる（2026-12-24 に実測）。Compose の既定を足す変更 `docker-compose.yml:71` は**未コミット**）
- 受入基準: 別オリジン・Origin 無しの POST が 403。本番の配置で公開 URL を `NETWORK_COMPASS_ALLOWED_ORIGINS` に入れると書き込みが通る。
- 根拠: `apps/web/lib/server/identity-forward.ts:11,36-56`。基本設計 06 §1.6・§1.12 S5、v7 仕様 AT-013。
- 試験: `apps/web/tests/identity-forward.test.ts`

### NFR-SEC-17 CORS を API の経路と揃える
- 要件: API の CORS は、許すオリジン（`NETWORK_COMPASS_CORS_ORIGINS`、既定 `http://localhost:3000`）・メソッド・ヘッダーを、ブラウザから直接呼ぶ設計の有無に合わせて決める。
- 優先度: Could ／ 充足状況: **一部**（メソッドは `GET`・`POST`・`OPTIONS`、ヘッダーは `Accept`・`Content-Type`・`X-Network-Compass-Persona` だけ。API には `PUT`・`PATCH`・`DELETE` と `Authorization`・`X-<文脈>-Role` がある。今は直接呼ばないので害は無い）
- 受入基準: 直接呼ばないなら CORS を絞るか外す、呼ぶなら経路と揃える、のどちらかに決まっている。
- 根拠: `services/api/app/main.py:128-134`、`settings.py:173-182`。基本設計 06 §1.7・§1.12 S6。
- 試験: なし

### NFR-SEC-18 入力を検証し、検証エラーに入力を出さない
- 要件: API は pydantic で入力を検証し、文脈のモデルと中核の多くのモデルは知らない項目を拒む（`extra="forbid"`）。検証エラーは 422 `INVALID_REQUEST` で、どの項目が悪いかを出さない。SQL は ORM とパラメータで組む。
- 優先度: Must ／ 充足状況: **一部**（DFI の `DFI_INVALID_REQUEST` だけ例外の文を 200 文字まで返し、入力値が混じりうる。パスの ID が 64 文字を超えると監査の検証で失敗し TSTE・TCI で 500 になる見込み（未検証）。起動時に固定文の `ALTER TABLE` が 1 本ある）
- 受入基準: 知らない項目・型違いで 422、本文に入力値が出ない。DFI も同じ扱いになる。
- 根拠: `services/api/app/main.py:167-177`、基本設計 06 §1.8・§1.11。
- 試験: 各文脈の `test_api.py`・`test_service.py`

### NFR-SEC-19 中継は許可した経路だけを通す
- 要件: 文脈ごとの中継は、許可した経路とメソッドの組だけを通し、ほかは 404。人の検索は転送するクエリ名を限る。監査の `limit` は 1〜200。
- 優先度: Must ／ 充足状況: **一部**（TSTE の中継はパスだけを見てメソッドを見ない。最後は API が拒む。TSTE の許可リストそのものの試験が無い）
- 受入基準: 許可していないメソッド・パスが中継で 404 になる（TSTE を含む）。
- 根拠: 詳細設計 02 §5.4、基本設計 06 §1.8。v7 仕様 §9「BFF allowlist」、AT-013。
- 試験: `apps/web/tests/`（DFI・TCI・ジャーナル・成長の中継）。TSTE はなし

### NFR-SEC-20 要求の本文の大きさに上限を持つ
- 要件: 中継または API で、要求の本文の大きさの上限を決める。
- 優先度: Should ／ 充足状況: **未充足**（アプリに上限が見当たらない。前段の設定に任せる形）
- 受入基準: 上限を超える本文が 413 などで拒まれる。
- 根拠: 基本設計 06 §1.8・§9 #7。
- 試験: なし

### NFR-SEC-21 秘密は環境変数だけに置く
- 要件: 秘密（仮名の鍵、IRA の鍵、OIDC のクライアントの秘密、DB の URL）は環境変数だけに置き、リポジトリに入れない。`.env.example` は名前と例だけ。設定のオブジェクトで鍵は `repr=False`。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: リポジトリに秘密の値が無い。`ApiSettings` の表示に鍵が出ない。
- 根拠: `services/api/app/settings.py:123-126`。基本設計 06 §1.9。
- 試験: なし（コードの規則。鍵の長さの検査は `tests/auth/test_hardening.py`）

### NFR-SEC-22 IdP の ID は仮名にする
- 要件: IdP の `sub` は認証の部品の外に出さず、`u-` ＋ `HMAC-SHA256(鍵, issuer + "\n" + sub)` の 16 進の先頭 32 文字の仮名にする。鍵 `NETWORK_COMPASS_OIDC_PSEUDONYM_KEY` は 32 バイト以上。監査の `actor_id` も仮名。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 監査の表・応答に生の `sub` が出ない。同じ issuer・sub から同じ仮名ができる。
- 根拠: `services/api/app/auth/pseudonym.py:18-19`。基本設計 06 §1.9。
- 試験: `tests/auth/test_oidc.py`

### NFR-SEC-23 鍵の保管と回転の手順がある
- 要件: 仮名の鍵・IRA の鍵の保管場所と回転の手順を決める。回転したときに既存の仮名（TSTE の本人の結び付け、監査の操作者）をどう扱うかも決める。
- 優先度: Should ／ 充足状況: **未充足**
- 受入基準: 手順書があり、合成環境で回転を一度試している。
- 根拠: 基本設計 06 §1.9・§9 #9。
- 試験: なし

### NFR-SEC-24 エラー応答は決まった形で、内部の詳細を出さない
- 要件: API のエラーはすべて `{"error":{"code","message","requestId"}}`。`message` は決まった文。予期しない例外は 500 `INTERNAL_ERROR` で、詳細はサーバーのログにだけ出す。画面は文脈 API の失敗を日本語の固定文に置き換える。
- 優先度: Must ／ 充足状況: **一部**（DFI の例外は SEC-18）
- 受入基準: 各種の失敗で、本文に例外の文・入力値・スタックが出ない。
- 根拠: `services/api/app/main.py:39-51,146-209`。詳細設計 05 §8（`lib/api/*.ts` の「Never echoes server detail」）。
- 試験: `tests/test_health.py` ほか各 API の試験、`apps/web/tests/`

### NFR-SEC-25 濫用・画面の埋め込みへの備え
- 要件: レート制限・総当たり対策と、セキュリティのヘッダー（CSP・HSTS・X-Frame-Options など）を、前段かアプリのどちらで持つか決めて設定する。
- 優先度: Should ／ 充足状況: **未充足**（どちらも無い。`next.config.ts` に無い）
- 受入基準: 決めた場所で設定され、応答ヘッダーで確かめられる。
- 根拠: 基本設計 06 §1.12 S9・S10。
- 試験: なし

### NFR-SEC-26 依存の脆弱性に気づける
- 要件: 依存は固定し（`pnpm install --frozen-lockfile`、`uv sync --frozen`）、既知の脆弱性を検査する仕組みを持つ。
- 優先度: Should ／ 充足状況: **一部**（固定はある。脆弱性の検査は CI に無い。足すなら CON-05 の新しい依存の扱いに従う）
- 受入基準: 検査の方法が決まり、結果を定期に見ている。
- 根拠: `.github/workflows/ci.yml:25,61`。基本設計 06 §1.12 S11。
- 試験: なし

---

## 2. プライバシー（NFR-PRV）

### 2.1 関係の不変条件（HC-R1〜R4）

### NFR-PRV-01 HC-R1 関係性採点拒否
- 要件: 関係の強さ・関係グラフは本人だけが見る。管理者・上長・人事の画面、評価・配置への書き出しに出さない。他人の ID で関係グラフを要求する経路を持たない。
- 優先度: Must ／ 充足状況: **一部**
- 受入基準: 中核に管理者の経路が無い。強さ・活性は本人と直接の相手のエッジだけに載り、2-hop の経路のエッジは型で指標を持てない。推薦の応答に強さが出ない。v7 AT-010 を満たす。
- 根拠: 基本設計 06 §2.1、[privacy-security.md](../architecture/privacy-security.md)。**残る点:** (1) 他人どうしの関係の**存在**は 2-hop・共通の知人として本人に見える（ADR-020 D24）。(2) 「ビジネスネットワーキング」の候補は、仲介者の判定に本人以外どうしの関係の強さを使う（詳細設計 01 §12 #4）。HC-R1 の解釈の決定が要る。
- 試験: `tests/api/test_api_v01.py`、`tests/api/test_recommendations.py`、`tests/api/test_home_feed.py`

### NFR-PRV-02 HC-R2 個人不利益予測拒否
- 要件: 関係データから離職・不調・低評価・意欲の予測を作らず、項目・計算・画面の文に持たない。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: そのような項目・計算が無い。推薦・気づきの文は事実の言い換えだけ。画面に「つながりがないことは、あなたの評価とは関係ありません」がある。禁止語の試験が通る。
- 根拠: 基本設計 06 §2.1、v7 仕様 §7.1。
- 試験: `apps/web/tests/` の禁止語の試験、E2E `tests/e2e/v7-*.spec.ts`

### NFR-PRV-03 HC-R3 評価遮断
- 要件: 交流の記録を人事評価・査定・雇用判断に流さない。文脈どうしは互いのコードと表を読まない。IRA の測定は本人の行動の記録を残さず、14 日の窓を 2 つの真偽値で持ち、閉じたら月×群の人数に足して捨て、報告は 10 人未満の組を必ず伏せる。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: import の境界の試験と IRA の境界の試験が通る。評価・配置のシステムへの経路が無い。
- 根拠: 基本設計 06 §2.1。
- 試験: `tests/test_context_boundaries.py`、`tests/test_ira_boundary.py`

### NFR-PRV-04 HC-R4 個人/組織境界
- 要件: 個人の関係グラフを組織の信号に集めず、管理者・上長に見せない。集計は人と関係データを入れない。
- 優先度: Must ／ 充足状況: **一部**（管理者・上長向けの集計 API は無い。DFI の集計は判断の種類ごとで人と関係データを入れない。ただし小さい組を伏せる下限は未決（PRV-21）。ADR-019（IRA）と HC-R4 の関係は決定待ち）
- 受入基準: 集計 API の入力に関係データが無い。小さい組の下限が決まり、設定されている。
- 根拠: 基本設計 06 §2.1、v7 仕様 §7.1（HC-R4 の IRA 例外は未承認）。
- 試験: `tests/dfi/test_analytics.py`、`tests/dfi/test_boundary.py`

### 2.2 チーム設計の不変条件（HC-T1〜T7）

### NFR-PRV-05 HC-T1 総合人物スコア禁止
- 要件: 人の総合点・性格や適性の点・成功確率・人どうしの順位を作らない。シナリオの指標は 12 項目を並べるだけで合成しない。パレートは支配関係だけで選ぶ。期待効果は方向と仮説だけで数値なし。
- 優先度: Must ／ 充足状況: **充足**（注: 禁止語の試験の対象から外れているモジュールが 7 つある。詳細設計 03 §13 #15）
- 受入基準: UI・API・書き出し・フィクスチャ・探索の出力に総合点・順位が無い（v7 AT-032）。
- 根拠: 基本設計 06 §2.2、AGENTS.md。
- 試験: `tests/tste/test_schema_forbidden_fields.py`、`tests/tste/test_domain.py`

### NFR-PRV-06 HC-T2 関係データ遮断
- 要件: `app/tste/` は標準ライブラリ・pydantic・`app.tste` だけを import し、動的 import をせず、`relationship_strength` の文字列を含まない。Expert・Mentor の候補は本人が申告した `SupportOffer` だけ。TSTE の表に関係データへの外部キーが無い。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: AST の境界の試験が通る。Capability Graph の投影に人対人のエッジ・関係の強さ・Network Health が無い（v7 AT-031）。
- 根拠: 基本設計 06 §2.2・§6.1。
- 試験: `tests/tste/test_boundary.py`、`tests/tste/test_capability_graph.py`

### NFR-PRV-07 HC-T3 保護属性・推定禁止
- 要件: 年齢・性別・国籍・民族・健康・家族・私的な相談・ログからの性格や感情の推定を、スキーマ・API・ETL・説明文に持たない。協働の条件は本人申告の閉じた 4 値、支援依頼の目的は固定 4 値で自由記述なし。説明は定型文で LLM を使わない。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 禁止の項目名の試験が通る。合成のフィクスチャに保護属性が無い。
- 根拠: 基本設計 06 §2.2、v7 仕様 §7.1。
- 試験: `tests/tste/test_schema_forbidden_fields.py`

### NFR-PRV-08 HC-T4 Hard 制約は相殺しない
- 要件: 未確認・未検証・期限切れの根拠は「確認待ち」とし、資格あり／なしに補完しない。Hard 制約に違反するチームは Soft の評価が高くても捨てる。違反を判断として記録できない。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: v7 AT-025・AT-026 のケースが期待どおり。
- 根拠: 基本設計 06 §2.2。
- 試験: `tests/tste/test_constraints.py`

### NFR-PRV-09 HC-T5 人間決裁・Shadow Mode
- 要件: 人事・配置のシステムへ書く経路と「配置を確定」の操作を持たない。「合意」は記録で、配置の確定ではない。Override は差分と理由を保存する。画面は「架空データ」「Shadow Mode」の印を出す。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 外部への送信・書き込みの経路が無い。判断・Override に理由・版・snapshot・監査が残る（v7 AT-033）。
- 根拠: 基本設計 06 §2.2。
- 試験: `tests/tste/test_decisions.py`

### NFR-PRV-10 HC-T6 同意と公開範囲
- 要件: 希望・キャリア・ストレッチ・働き方は、本人が目的ごとに開示したものだけ使い、既定は非公開で撤回できる。開示しないことを不利にしない。書き出しに希望を出さない。Expert の支援は相手が承諾してから数える。
- 優先度: Must ／ 充足状況: **充足**（注: シナリオの詳細の応答に、秘匿化済みの全員分の申告が入る点は、最小化の観点で要確認。詳細設計 03 §13 #17）
- 受入基準: 撤回・未承諾・期限切れの支援が確定工数に入らない（v7 AT-030）。
- 根拠: 基本設計 06 §2.2・§2.3。
- 試験: `tests/tste/test_personal.py`、`tests/tste/test_support_request_details.py`

### NFR-PRV-11 HC-T7 再現性・監査
- 要件: 実行ごとに入力の snapshot のハッシュ・`RULES_VERSION`・`SEARCH_VERSION`・seed・秘匿化済みの入力を保存し、実行・閲覧・Override・判断を監査に残す。同じ入力・seed・版なら同じ案になる。
- 優先度: Must ／ 充足状況: **一部**（ハッシュは秘匿化前の入力で計算するので、保存データから同じハッシュを作り直せない。過去の実行の再構成は今のフィクスチャのコードに依存する。詳細設計 03 §13 #4・#5）
- 受入基準: 保存した入力だけから、ハッシュと案を作り直せる（v7 AT-024）。
- 根拠: 基本設計 06 §2.2・§4.5。
- 試験: `tests/tste/test_generation.py`、`tests/tste/test_decisions.py`

### 2.3 監査

### NFR-PRV-12 監査に本文を入れない
- 要件: 監査に残すのは時刻・ロール・操作者（OIDC では仮名）・操作・許否・対象の ID・短いコード `detail` だけ。`detail` は型で `^[A-Za-z0-9_:.\-]{1,80}$` に縛る。本文・自由記述・相談の理由・ジャーナルや成長の中身・希望の中身・関係の強さは入れない。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: パターンに合わない `detail` が検証で拒まれる。監査の表に本文の列が無い（v7 AT-014）。
- 根拠: `services/api/app/tste/domain/governance.py:95`、`dfi/domain/governance.py:16`、`tci/domain/governance.py:16`、`journal/domain/governance.py:17`、`growth/domain/governance.py:17`。
- 試験: 各文脈の `test_boundary.py`・`test_service.py`

### NFR-PRV-13 監査の網羅
- 要件: 5 文脈（`tste_audit_events`・`dfi_audit_events`・`tci_audit_events`・`journal_audit_events`・`growth_audit_events`）で、許可も**拒否した試みも**残す。TSTE は閲覧・実行・書き出し・判断・確認も残す。DFI の状態の履歴 `dfi_events` は追記だけ。運用コマンドは実行者（`--operator`）を残す。
- 優先度: Must ／ 充足状況: **一部**（中核のつながりには監査の表が無い（管理者の経路が無いため）。保存期間と改ざん防止は無い（PRV-20）。本人専用の文脈で、画面は操作者を伏せるが API は `actor_id` を返す）
- 受入基準: 各文脈で拒否の試みが監査に 1 行残る。保存期間と保護の方針が決まっている。
- 根拠: 基本設計 06 §1.10・§2.9。
- 試験: `tests/tste/test_decisions.py`、`tests/dfi/test_service.py`、`tests/tci/`、`tests/journal/`、`tests/growth/`

### 2.4 同意・公開範囲・本人の記録

### NFR-PRV-14 スキルは既定で非公開、絞り込みはサーバーで
- 要件: スキルは既定で非公開（新しく足したものも）。非公開のスキルは推薦・検索・スカウト・共通のスキル・ビジネスネットワーキングに、名前・存在・件数・並び・理由のどれにも出ない。サーバーで `is_public` で絞る。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: v7 AT-009・AT-011 を満たす。
- 根拠: 基本設計 06 §2.3。
- 試験: `tests/api/test_skill_visibility.py`

### NFR-PRV-15 人物ページの閲覧の共有は両方の同意があるときだけ
- 要件: 閲覧は**両方が同意しているときだけ**記録し、同じ相手は 1 時間に 1 回、表示は 30 日・50 件まで。同意をやめると本人が見た・見られた記録をすべて消す。同意の仕組みの前の記録はマイグレーション 0018 で消した。
- 優先度: Must ／ 充足状況: **充足**（注: `/settings` のチェックは押した瞬間に保存して記録を消す（確認なし）。ACC-09）
- 受入基準: v7 AT-015 を満たす。
- 根拠: 基本設計 06 §2.3。
- 試験: `tests/api/test_profile_view_sharing.py`

### NFR-PRV-16 活動の公開範囲を守る
- 要件: 活動は本人が PRIVATE・NETWORK・ORGANIZATION を選ぶ。PRIVATE は推薦・関係の文脈に使わず、NETWORK は隣接する人、ORGANIZATION は同じ主組織の人にだけ見せる。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: PRIVATE の活動が他人の応答に出ない。
- 根拠: 基本設計 06 §2.3、AGENTS.md の Privacy invariants。
- 試験: `tests/api/test_api_v01.py`

### NFR-PRV-17 本人だけの記録
- 要件: 学びのジャーナル・成長のスタジオ・TCI への反応と表示の選び方と 30 日計画は、本人だけが読み書きする。保存も読み出しも確かめた本人の ID で絞る。ツールは中身を読まず、点数・要約・集計をしない。`admin` は監査のコードだけ読める。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: v7 AT-020・AT-044 を満たす（別人・管理者で読めない）。
- 根拠: 基本設計 06 §2.4、v7 仕様 §7.2。
- 試験: `tests/journal/test_journal_boundary.py`、`tests/growth/test_growth_boundary.py`、`tests/tci/`

### NFR-PRV-18 本人のデータの書き出しと削除
- 要件: 本人が自分のデータを書き出し・削除できる。
- 優先度: Should ／ 充足状況: **一部**（ジャーナル・成長は JSON の書き出しと削除、TCI の反応・30 日計画は削除、スキルは 1 件ずつ削除、閲覧の記録は同意をやめると全削除。**中核の交流の記録と関係は、書き出しも削除も手段が無い**）
- 受入基準: 中核の交流の記録・関係について、要否を Privacy と決め、必要なら本人が書き出し・削除できる。
- 根拠: 基本設計 06 §2.5・§9 #12。
- 試験: `tests/journal/`、`tests/growth/`、`tests/tci/`（中核はなし）

### 2.5 保存期間

### NFR-PRV-19 仮置きの保存期間で消せる
- 要件: 次の仮置きの期間で、運用者がコマンドで消せる。ジャーナル 365 日・成長のスタジオ 365 日（どちらも最後に更新した日から）・TCI の反応 90 日。IRA は PoV の終わりに `ira_measurement purge`。目安の頻度は月 1 回（仮置き）。
- 優先度: Must（期間の値は承認待ち） ／ 充足状況: **承認待ち**（コマンドはある。期間はデータの持ち主の決定待ち（DEC-05・DEC-07）。定期実行の仕組みは無い）
- 受入基準: 期間が決まり、手順書に載り、定期に流れている。
- 根拠: `services/api/app/journal/domain/entry.py:18`、`growth/domain/profile.py:16`、`tci/domain/preferences.py:17`。基本設計 06 §2.6。
- 試験: `tests/commands/`

### NFR-PRV-20 期間が決まっていないデータの保存期間を決める
- 要件: 中核の交流・関係・推薦への反応、TSTE・DFI の記録、すべての監査、閲覧の記録の古い行について、保存期間と消し方を決める。
- 優先度: Should ／ 充足状況: **未充足**（期間も消す手段も無い。閲覧の記録は表示で 30 日に絞るだけ）
- 受入基準: 期間・基準日・消し方が決まり、実装されている。
- 根拠: 基本設計 06 §2.6・§9 #10・#11。
- 試験: なし

### NFR-PRV-21 少人数の集計を伏せる
- 要件: DFI の集計で、少人数の組と補完計算からの再識別を防ぐ下限（`NETWORK_COMPASS_DFI_MIN_CELL`）を設定する。
- 優先度: Must（実データの前） ／ 充足状況: **承認待ち**（未設定なら何も伏せず、画面に「下限は未決」と出す。DEC-08）
- 受入基準: v7 AT-039 を満たす。
- 根拠: `services/api/app/settings.py:97-98,199`。基本設計 06 §2.1 注。
- 試験: `tests/dfi/test_analytics.py`（設定したときの伏せ方）

### 2.6 取り込まないデータと外部への送信

### NFR-PRV-22 本文・文字起こし・位置を取り込まない
- 要件: チャット・メールの本文、文字起こし、私的な音声、GPS、Bluetooth の近さを、取り込まず保存しない。交流は本人が申告するアナログの交流のメタデータだけ。交流の記録のスキーマは本文・位置の項目を持たず、送られても拒む。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 合成データの検査で `messagebody`・`emailbody`・`transcript`・`gpslocation` などの鍵が無い。交流の記録に余分な項目を送ると 422。
- 根拠: `tools/synthetic-data/network_compass_synthetic/validation.py:711`（`PRIVACY_FIELDS`）。基本設計 06 §2.7、privacy-security.md。
- 試験: 合成データの道具の試験（`tools/synthetic-data/tool_tests`）、`tests/api/test_interaction_capture.py`

### NFR-PRV-23 外部へデータを送らない
- 要件: 承認前は、外部の API・人事・配置・Teams・メール・Webhook へ送信・書き込みしない。
- 優先度: Must ／ 充足状況: **一部**（送る経路は無く、DFI の境界の試験が外部送信の語の不在を確かめる。ただし合成データのアバター画像を外部サービス `api.dicebear.com` から読み、ブラウザから外部への通信が起きる。扱いは決定待ち）
- 受入基準: v7 AT-056 を満たす。アバターの扱いが決まっている。
- 根拠: 基本設計 06 §2.7、`apps/web/next.config.ts`（dicebear）。
- 試験: `tests/dfi/test_boundary.py`

### NFR-PRV-24 欠けたデータを弱さの証拠にしない
- 要件: データが無いこと・少ないことを、弱い関係・能力不足として扱わず、「未確認」「履歴が限られる」と書く。0 で埋めない。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 空・未確認の表示が評価の言葉を含まない（基本設計 03 §1.5・§1.6）。
- 根拠: AGENTS.md の Product invariants、v7 仕様 §3.1。
- 試験: `apps/web/tests/` の空状態の試験、E2E `tests/e2e/v7-*.spec.ts`

### 2.7 AI の設計原則

### NFR-PRV-25 原則 1: AI は選択肢を出すだけ
- 要件: 推薦は少なくとも 2 つの道（「外す」「今は見ない」など）を持ち、メッセージ送信・会議設定などの取り消せない自動の操作を持たない。TSTE は案を出すだけ。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: ワンクリックで送信・予定作成をする経路が無い。
- 根拠: [ai-design-principles.md](../product/ai-design-principles.md) 原則 1、基本設計 06 §2.8。
- 試験: `apps/web/tests/`（推薦のカード）、`tests/api/test_recommendations.py`

### NFR-PRV-26 原則 2: 個人を評価・予測しない
- 要件: 人に点数・順位・割合・段階を付けない。推薦は種類ごとに分け、種類をまたいで並べない。関係の強さを数値や段階で画面に出さない。
- 優先度: Must ／ 充足状況: **一部**（部門別の分布の横棒、TSTE の目的別の横棒、ネットワーク状況の 3 段の表示が残る。どれも人に付く値ではないが v7 の方針と照らして要確認。ビジネスネットワーキングは公開スキルの数で並べる（ADR-020 R-1 と揃っていない）。「関係を深める」の英語の文に「ranked」が残る）
- 受入基準: プロダクトオーナーが残す表示を決め、残さないものを除いている。
- 根拠: 基本設計 06 §2.8 注・§9 #15、詳細設計 06 §8 #9・#11、07 §8 #25。
- 試験: 禁止語の試験（`apps/web/tests/`、`tests/e2e/v7-*.spec.ts`）

### NFR-PRV-27 原則 3: 不確実性と根拠を示す
- 要件: 推薦のカードは「根拠：」と理由を必ず出す。RECONNECT は「約{n}ヶ月ぶり」などの時期、DISCOVER は新しい出会いの提案であることを出す。TSTE は未確認を「確認待ち」、期待効果を「仮説」と書く。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 根拠の無いカードが出ない。
- 根拠: ai-design-principles.md 原則 3、基本設計 06 §2.8。
- 試験: `tests/api/test_recommendations.py`、`apps/web/tests/`

### NFR-PRV-28 原則 4: 軽い行動から順に出す
- 要件: 行動の提案は「軽い → 中 → 重」の順に出し、重い行動だけ・重い行動を先に出さない。出した行動のボタンは何かが起きる。
- 優先度: Should ／ 充足状況: **一部**（段の順は実装済み。人物のドロワーの「メッセージ」「コーヒーに誘う」「紹介を依頼」は押しても何も起きない。v7 仕様 §3.3「全てのボタンに機能、または明確な無効理由」に反する）
- 受入基準: 各ボタンに機能か無効の理由がある。
- 根拠: ai-design-principles.md 原則 4、基本設計 06 §2.8 注。
- 試験: `apps/web/tests/`（段の順）

---

## 3. 性能・拡張性（NFR-PRF）

> 性能は一度も測っていない（[08_test_report.md](../redesign-v7/08_test_report.md) §4）。この章の数値は上限値・設定値・試験の条件で、測った値ではない。

### NFR-PRF-01 グラフの初期の投影の上限
- 要件: 初期の投影は、本人 1 人・1-hop 24 人まで・2-hop の予告 12 人まで。2-hop の経路は 1 人あたり 3 本まで。設定でもこれより増やせない。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 投影の `meta` で 1-hop ≤ 24、予告 ≤ 12。CI の投影の成果物と一致する。
- 根拠: `services/api/app/domain/network_projection.py:34-39,59-68`、AGENTS.md の Graph UX invariants。
- 試験: `tests/domain/`（投影）、CI の `projection_review` の比較（`.github/workflows/ci.yml:71-76`）

### NFR-PRF-02 展開は 1 回 8 人まで
- 要件: 展開 1 回で足すノードは 8 人まで。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 展開の応答の新しいノードが 8 以下。
- 根拠: `network_projection.py:36,63-64`。
- 試験: `tests/domain/`（投影）、`tests/api/test_api_v01.py`

### NFR-PRF-03 表示の人数は目安 60・絶対 80
- 要件: 画面に見えるノードは目安 60 人、絶対 80 人まで。
- 優先度: Must ／ 充足状況: **一部**（API は守る。画面の検索で足すノードは API を通らないので 80 を超えうる。詳細設計 06 §8 #4）
- 受入基準: どの操作の順でも、画面のノード数が 80 を超えない。
- 根拠: `network_projection.py:38-39,66-67`、`services/api/app/commands/projection_review.py:151-153`。
- 試験: `tests/domain/`（API 側）。画面側はなし

### NFR-PRF-04 一覧・応答の大きさの上限
- 要件: 推薦は種類ごとに 1〜6 件（既定 3）。人の検索は 1〜50 件（既定 20）、検索語 100 文字、カーソル方式。人物の詳細は共通の文脈 各 8 件・タイムライン 12 件。交流の記録は相手 1〜5 人・30 日より前は不可。監査の一覧は 1〜200 件（既定 100）。ジャーナルは 1 人 500 件まで。運用コマンドの CSV は 10,000 行・2 MiB まで。
- 優先度: Must ／ 充足状況: **充足**（注: ジャーナルの 500 件は数えてから書くので、同時に書くと少し超えうる。スカウトは並びと件数の上限が無い）
- 受入基準: 範囲外の値で 422、上限を超えて返さない。
- 根拠: `services/api/app/api/routes/recommendations.py:86`、`people.py:106`、`tste.py:449`、`dfi.py:326`、`tci.py:228`、`journal.py:173`、`growth.py:136`、`journal/domain/entry.py:15`。基本設計 06 §3.1。
- 試験: 各 API の試験

### NFR-PRF-05 TSTE の探索は時間と節点の予算で打ち切る
- 要件: TSTE のシナリオ探索は、節点の予算 40,000、目的ごとの解 8 件、打ち切り 10 秒で止め、打ち切ったときは「暫定」と示す。
- 優先度: Must ／ 充足状況: **充足**（上限の仕組みとして。10 秒以内に終わるかは PRF-09）
- 受入基準: 予算・時間を超えると暫定の結果が返り、その印が付く。
- 根拠: `services/api/app/tste/domain/scenario.py:63,65`。
- 試験: `tests/tste/test_generation.py`

### NFR-PRF-06 規模の前提は約 500 人
- 要件: 中核のつながりは、社員 約 500 人まで動く前提で作る。500 人を超える実データを入れる前に、scaling.md の Phase 1（組織で絞るクエリ、索引、推薦の絞り込みを SQL へ）を行う。
- 優先度: Must（前提の明示として） ／ 充足状況: **一部**（`SqlAlchemyFactRepository` は要求のたびに全員・全プロファイルを読む。本人の解決も毎回全員を読む。合成データは 250 人。500 人での振る舞いは未計測）
- 受入基準: 500 人を超えるデータを入れる判断の前に Phase 1 が済んでいる。CON-08 を守っている。
- 根拠: AGENTS.md「スケーリング制約」、[scaling.md](../architecture/scaling.md)、基本設計 06 §3.2。
- 試験: なし

### NFR-PRF-07 応答時間の目標
- 要件: 初期画面・検索・グラフの応答時間の目標値（SLO）を決め、合成データで変更前後を測る。
- 優先度: Should ／ 充足状況: **未計測**（目標値も無い。scaling.md の遅延の表（300 人で 100ms 未満など）は見積もりで、測った値ではない）
- 受入基準: 目標値があり、測った結果が記録されている（v7 仕様 §9「性能」）。
- 根拠: 基本設計 06 §3.3。
- 試験: なし

### NFR-PRF-08 同時接続とスループット
- 要件: 同時接続数・スループット・メモリの使い方を測り、上限を決める。scaling.md は同時接続 50 人超を対応のきっかけとする。
- 優先度: Should ／ 充足状況: **未計測**（API は 1 プロセスでワーカー数の指定なし）
- 受入基準: 負荷の試験の結果がある。
- 根拠: 基本設計 06 §3.3、scaling.md。
- 試験: なし

### NFR-PRF-09 TSTE の探索が PoV の規模で 10 秒以内
- 要件: PoV の規模の入力で、TSTE の探索が本番相当の機械で 10 秒以内に終わる。
- 優先度: Should ／ 充足状況: **未計測**（単体試験の条件として確かめているだけ。v7 仕様 §9「10 秒の目標は実測するまで達成と書かない」）
- 受入基準: 本番相当の機械で測った時間が記録されている。
- 根拠: 基本設計 06 §3.3。
- 試験: なし（測定として）

### NFR-PRF-10 グラフの描画の速さ
- 要件: グラフに 80 人を出したときの描画・操作の速さを測る。
- 優先度: Could ／ 充足状況: **未計測**
- 受入基準: 測った結果が記録されている。
- 根拠: 基本設計 06 §3.3。
- 試験: なし

---

## 4. 可用性・信頼性（NFR-AVL）

### NFR-AVL-01 ヘルスチェックが依存先を見る
- 要件: API のヘルスチェックは、生きていること（liveness）に加えて、データベースに届くか（readiness）を返す。
- 優先度: Should ／ 充足状況: **一部**（`/health` は決まった応答を返すだけで DB を見ない。Compose のヘルスチェックはこれを使うので、DB が落ちていても healthy になる。DB の確認は別コマンド `python -m app.infrastructure.database`（`SELECT 1`）で、CI でも流す）
- 受入基準: DB を止めると準備状態の確認が失敗する。
- 根拠: `services/api/app/api/routes/health.py:8-15`、`.github/workflows/ci.yml:79`。基本設計 06 §4.2。
- 試験: `tests/test_health.py`（liveness だけ）

### NFR-AVL-02 データベースの接続を保つ
- 要件: PostgreSQL の接続は `pool_pre_ping` で切れた接続を捨てる。SQLite のファイルは接続待ち 30 秒。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 設定のとおりにエンジンが作られる。
- 根拠: `services/api/app/infrastructure/database.py:46`。詳細設計 02 §6.1。
- 試験: `tests/infrastructure/`

### NFR-AVL-03 中継は API に届かないことを利用者に伝える
- 要件: 中継が API に届かないときは 502 `NETWORK_UNAVAILABLE` を返し、画面はその部分だけ失敗を出す。1 つのカードの失敗でホーム全体を落とさない。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: API を止めて画面を開くと、失敗の文と「再試行」が出て、ほかのカードは動く（v7 AT-058）。
- 根拠: 詳細設計 02 §5.5、基本設計 03 §1.5。v7 仕様 §9「可用性」。
- 試験: `apps/web/tests/`（各画面の失敗の状態）

### NFR-AVL-04 1 要求 1 トランザクション
- 要件: 1 つの要求で書く変更は、1 つのトランザクションで確定する。
- 優先度: Should ／ 充足状況: **一部**（中核は `transaction_boundary` で 1 要求 1 トランザクション。文脈は 1 呼び出し 1 commit で、DFI の依頼と状態の履歴、TSTE の判断と自動の確認が別々に commit される。間で失敗すると不整合な記録が残りうる）
- 受入基準: DFI・TSTE の 2 回の commit が 1 回にまとまっている。
- 根拠: 基本設計 06 §4.3・§9 #20、詳細設計 02 §6.2。
- 試験: 中核は `tests/application/`。文脈の途中失敗の試験はなし

### NFR-AVL-05 交流の記録と推薦への反応は冪等
- 要件: 交流の記録は `client_request_id` で冪等（同じキー・同じ内容の再送は 200 で同じ結果、内容が違えば 409）。推薦への反応は `(本人, client_request_id)` で冪等。
- 優先度: Must ／ 充足状況: **一部**（交流の照合が `context_tag`・`business_context_ref` を見ない）
- 受入基準: v7 AT-018 を満たし、上の 2 項目が違う再送も 409 になる。
- 根拠: 基本設計 06 §4.4。
- 試験: `tests/api/test_interaction_capture.py`、`tests/api/test_recommendations.py`

### NFR-AVL-06 同時の再送で 500 にしない
- 要件: 同じキーの要求が同時に来ても、一意制約の違反を再送として扱い、500 にしない。
- 優先度: Should ／ 充足状況: **未充足**（「探してから書く」ので、後の書き込みが一意制約で失敗し 500 になりうる）
- 受入基準: 同時の再送の試験で 200 か 409 が返る。
- 根拠: 基本設計 06 §4.4・§9 #21。
- 試験: なし

### NFR-AVL-07 派生データを決定的に作り直せる
- 要件: 関係の状態・推薦・グラフの投影・Ramp は決まった式だけで作り、同じ事実・同じ時刻なら同じ結果になる。関係のプロファイルは事実から作り直せる派生データとし、合成の `RelationshipState` を正本にしない。
- 優先度: Must ／ 充足状況: **一部**（式と再計算は決定的。交流を記録したとき本人と各相手の組だけを再計算し、**相手どうしの組は全件の再計算まで古いまま**。時間の経過では状態が変わらない。全件の再計算を定期に流す仕組みは無い）
- 受入基準: `demo_reset` を 2 回流して同じ結果。投影の成果物が一致する。定期の全件の再計算の要否が決まっている。
- 根拠: AGENTS.md の Source-of-truth model、基本設計 06 §4.5・§9 #24。
- 試験: CI の `demo_reset` 2 回と投影の比較（`.github/workflows/ci.yml:69-76`）

### NFR-AVL-08 メンタリングの交流を保存できる
- 要件: 交流の種類 `MENTORING_SESSION` を、マイグレーションで作ったデータベースでも保存できる。
- 優先度: Must ／ 充足状況: **一部**（2026-12-28 にマイグレーション 0023 で `interaction_type` の制約に足した。SQLite で確認、PostgreSQL では未確認）
- 受入基準: PostgreSQL で `alembic upgrade head` した DB にメンタリングを記録でき、制約の差を見る試験がある。
- 根拠: `services/api/migrations/versions/20261228_0023_mentoring_interaction_type.py`、`services/api/app/domain/enums.py`。基本設計 06 §4.6・§9 #22。
- 試験: `tests/migrations/test_migrations_match_models.py`

### NFR-AVL-09 開発のデータベースでも参照整合を保つ
- 要件: SQLite でも外部キーを有効にし、`ON DELETE CASCADE` を効かせる。
- 優先度: Could ／ 充足状況: **一部**（PostgreSQL では効く。SQLite では `PRAGMA foreign_keys` を設定していない）
- 受入基準: SQLite で親を消すと子も消える。
- 根拠: 基本設計 06 §4.6。
- 試験: なし

### NFR-AVL-10 冗長化とバックアップ
- 要件: 本番の基盤では、API・Web の複数のプロセスと、データベースの複製・バックアップ・復元の手順を持つ。
- 優先度: Should（G3 の前） ／ 充足状況: **未充足**（API・Web は 1 プロセスずつ。複製・バックアップの手順は無い。本番の基盤が決まっていない）
- 受入基準: 手順書があり、復元を一度試している。
- 根拠: 基本設計 06 §4.1・§9 #18。
- 試験: なし

---

## 5. 運用（NFR-OPS）

### NFR-OPS-01 設定は環境変数で、API は起動時に検査する
- 要件: 設定はすべて環境変数で渡す。API は起動時に `ApiSettings` で検査し、外れた値なら起動しない。Web は要求のたびに読む。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 不正な値（環境名、空のペルソナ、空の CORS、範囲外の IRA の割合など）で起動しない。
- 根拠: `services/api/app/settings.py:158-231`。詳細設計 02 §2。
- 試験: `tests/auth/test_hardening.py`、`tests/test_health.py`

### NFR-OPS-02 7 つの機能のスイッチ
- 要件: `NETWORK_COMPASS_TCI`・`_DFI`・`_DFI_ANALYTICS`・`_JOURNAL`・`_GROWTH`・`_TSTE_CAPABILITY_GRAPH`・`_TSTE_V3_SCENARIOS` の 7 つは既定で無効。真は `1`・`true`・`yes`・`on`（大小無視）。無効のとき API は経路を登録せず（404）、画面は「この環境では有効になっていません」と出し、データは消えない。API と Web に同じ値を渡す。状態は `/admin`・`/governance` で読めて、画面からは変えられない。
- 優先度: Must ／ 充足状況: **一部**（片方だけ有効にしたときの見え方は試していない）
- 受入基準: v7 AT-002・AT-059 を満たす。片方だけ有効の組み合わせの振る舞いを確かめている。
- 根拠: `services/api/app/settings.py:89-107,187-206`、`main.py:212-225`、`docker-compose.yml:38-44,73-79`。基本設計 06 §5.2。
- 試験: `tests/dfi/`・`tests/tci/` ほかのスイッチの試験、E2E `tests/e2e/v7-flagged.spec.ts`

### NFR-OPS-03 Web と API の方式の設定を揃える
- 要件: `NETWORK_COMPASS_<文脈>_AUTH` を Web と API に同じ値で渡す。
- 優先度: Should ／ 充足状況: **一部**（Web は `oidc` 以外の値（綴り違いを含む）をすべて `demo` とみなす。片方だけ `oidc` だと分かりにくい 401 になる）
- 受入基準: 配置の手順で両方の値を確かめる段がある。
- 根拠: `apps/web/lib/server/identity-forward.ts:13-21`。基本設計 06 §1.12 S7。
- 試験: なし

### NFR-OPS-04 合成データを入れ直せる
- 要件: `python -m app.commands.demo_reset [--family demo|edge_cases|accenture] [--seed N]`（既定 `demo` 250 人、seed `20260809`）で、合成データを検査してから 1 トランザクションで中核の事実を入れ直し、関係を再計算する。検査で `FAIL` が 1 つでもあれば止まる。文脈の表には触れない。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 2 回流して同じ結果になる。
- 根拠: 基本設計 06 §5.4。
- 試験: CI `make demo-reset-host` を 2 回（`.github/workflows/ci.yml:69-70`）

### NFR-OPS-05 運用コマンドは既定が予行
- 要件: 書き込む運用コマンドは既定が予行で、`--commit --operator <id>` のときだけ書く。1 回の実行 = 1 トランザクション。終了コードは 0（成功）・1（使い方の誤り）・2（拒否）。出力に個人の識別子を出さない。入力ファイルはリポジトリの外・2 MiB まで・UTF-8 だけ・1 行でも不正なら何も書かない。
- 優先度: Must ／ 充足状況: **充足**（注: `tste_identity_links list` は仮名の先頭 8 文字を出す）
- 受入基準: `--commit` 無しで DB が変わらない。
- 根拠: 基本設計 06 §5.5、[offline-commands.md](../operations/offline-commands.md)。
- 試験: `tests/commands/`

### NFR-OPS-06 保存期間の削除を定期に流す
- 要件: 保存期間の削除（`journal_retention`・`growth_retention`・`tci_feedback_retention`）を定期に流し、手順書に書く。
- 優先度: Should ／ 充足状況: **一部**（コマンドはある。定期実行の仕組みは無い。手順書は TCI の反応と IRA だけで、ジャーナル・成長の手順が無い。実際に残る最長は「期間＋実行の間隔」）
- 受入基準: 手順書に 3 つの削除が載り、定期実行の基盤が決まっている。
- 根拠: 基本設計 06 §5.5。
- 試験: `tests/commands/`（コマンド単体）

### NFR-OPS-07 要求 ID で追える
- 要件: すべての要求に `req_` ＋ UUID の要求 ID を付け、応答ヘッダー `X-Request-ID` とエラーの本文の `requestId` に入れ、予期しない例外は要求 ID 付きでログに出す。
- 優先度: Must ／ 充足状況: **一部**（中継が API の応答ヘッダーを捨てるので、ブラウザに `X-Request-ID` が届かない。本文の `requestId` は届く）
- 受入基準: ブラウザで受けた応答から、サーバーのログの行を引ける。
- 根拠: `services/api/app/main.py:34-36,136-144,197-203`。基本設計 06 §5.6。
- 試験: `tests/test_health.py`

### NFR-OPS-08 ログを構造化し、中身を出さない
- 要件: ログは構造化（JSON など）し、出力先・集約・保存期間を決める。個人のグラフの中身・秘密・本文を出さない。
- 優先度: Should ／ 充足状況: **未充足**（Python 標準の `logging` で、形式・出力先の設定が無い（uvicorn の既定のまま）。privacy-security.md の「structured logs」は実装されていない。中身を出すコードは見当たらないが網羅的には確かめていない）
- 受入基準: ログの形式と方針が決まり、ログに個人の中身が出ないことを検査している（v7 AT-014）。
- 根拠: 基本設計 06 §5.6・§9 #25。
- 試験: なし

### NFR-OPS-09 監視とアラート
- 要件: メトリクス・アラート・トレースを持つ。
- 優先度: Should（G3 の前） ／ 充足状況: **未充足**
- 受入基準: 本番の基盤を決めるときに監視の項目と通知先が決まっている。
- 根拠: 基本設計 06 §5.7。
- 試験: なし

### NFR-OPS-10 合成環境の復旧手順
- 要件: 合成環境で起きる症状ごとに、原因と戻し方の手順を持つ（数がずれた→`demo_reset`、中核が 401→本人を `P001`、DB の形が古い→`alembic upgrade head` など）。
- 優先度: Must ／ 充足状況: **充足**（合成環境の範囲。実運用の手順は承認が先）
- 受入基準: [10_release_and_rollback.md](../redesign-v7/10_release_and_rollback.md) §2 の表のとおりに戻せる。
- 根拠: 基本設計 06 §5.3。
- 試験: なし（手順書）

---

## 6. 保守性（NFR-MNT）

### NFR-MNT-01 文脈どうしの境界を試験で守る
- 要件: TSTE・DFI・TCI・ジャーナル・成長の本体は、自分の文脈と外部ライブラリだけを import し、組み立ての根（`main.py`・`router.py`）は文脈の本体を直接 import しない。IRA は import できる場所と渡せる値（人の ID だけ）を限る。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: AST で全ファイルを走査する試験が通る。
- 根拠: 基本設計 06 §6.1。
- 試験: `tests/test_context_boundaries.py`、`tests/test_ira_boundary.py`、各文脈の `test_boundary.py`

### NFR-MNT-02 層を守る
- 要件: バックエンドは `api → application → domain → infrastructure`。業務の計算はルーターと React の部品に置かない。
- 優先度: Must ／ 充足状況: **一部**（`network_health`・`action_outcomes`・`business_networking`・`scout` のルーターが application を通さず集計・分類している。層の規則そのものを確かめる試験は無い。Web では 1 か所だけ画面の部品が直接 `fetch` する）
- 受入基準: 上の 4 本が application に移り、層の規則の試験がある。
- 根拠: AGENTS.md の Layering、`services/api/AGENTS.md`、基本設計 06 §6.2、詳細設計 01 §12 #6。
- 試験: なし（層として）

### NFR-MNT-03 API の契約と生成した型を一致させる
- 要件: FastAPI が出す OpenAPI を `packages/contracts/openapi.json` に保存し（UTF-8・LF）、Web の型をそこから作る。CI で契約とコード、生成型と契約が一致することを確かめる。
- 優先度: Must ／ 充足状況: **一部**（保存済みの契約は書き出したときのスイッチで登録された経路だけを含み、DFI・TCI・ジャーナル・成長・根拠ネットワークの経路が無い。それらの画面は手書きの型。開発者の `.env.local` でスイッチを立てたまま書き出すと CI と食い違う）
- 受入基準: スイッチの要る経路も契約と生成型に入っている（または入れない方針が決まっている）。
- 根拠: ADR-009、基本設計 06 §6.3・§9 #26。
- 試験: CI `make openapi-check`、`pnpm api-types:check`（`.github/workflows/ci.yml:26,66`）

### NFR-MNT-04 文書を正本とし、食い違いは報告する
- 要件: `docs/` を設計の正本とし、作業の前に索引・issue・仕様・ADR を読む。仕様・ADR とコードが食い違うときは黙って直さず報告する。
- 優先度: Must ／ 充足状況: **充足**（詳細設計の各章の末尾に、読み取れない点・不整合を約 210 件残している）
- 受入基準: 食い違いが文書に記録されている。
- 根拠: AGENTS.md の「Before any implementation」、基本設計 06 §6.5。
- 試験: なし（作業の規則）

### NFR-MNT-05 デザイントークンで色を決める
- 要件: 色は意味のあるトークン（`--text`・`--muted`・`--accent` など）で決め、色の直書きを散らさない。
- 優先度: Should ／ 充足状況: **充足**
- 受入基準: トークンのコントラストの試験が通る。
- 根拠: `apps/web/AGENTS.md`、`apps/web/app/globals.css:1-20`。
- 試験: `apps/web/tests/design-tokens-contrast.test.ts`、`apps/web/tests/network-dark-areas.test.ts`

---

## 7. 移行・リリース（NFR-MIG）

### NFR-MIG-01 マイグレーションは一本道で、すべて戻せる
- 要件: スキーマは Alembic で一本道に管理し（今の head は `20261228_0023`、23 本）、すべてに `downgrade` を持つ。`alembic upgrade head` は何回流してもよい。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 空の DB → head → 0018 → head が通る。`alembic check` で差分なし。
- 根拠: `services/api/migrations/versions/`、基本設計 06 §8.2。
- 試験: CI `alembic upgrade head`・`alembic check`（`.github/workflows/ci.yml:68,77`）。戻しは手元の SQLite で 2026-12-22 に確認

### NFR-MIG-02 v7 のマイグレーションは表を足すだけ
- 要件: v7 で足した 0019〜0022 は、表を足すだけで既存の表を変えない。中身を消す移行（0018: 同意の前の閲覧の記録を全削除。戻しても戻らない）は明示する。
- 優先度: Must ／ 充足状況: **充足**（注: 0019〜0022 を戻すとその表の中身が消え、`demo_reset` では作り直せない）
- 受入基準: 0019〜0022 に既存の表の変更が無い。
- 根拠: `services/api/migrations/versions/20261202_0019_tci_onboarding.py:16`（`down_revision = "20261201_0018"`）、基本設計 06 §8.2。
- 試験: 同上

### NFR-MIG-03 スキーマを作る経路を 1 つにする
- 要件: スキーマは Alembic だけで作る。
- 優先度: Should ／ 充足状況: **未充足**（起動のたびに `create_all` と、`person_skills.is_public` を足す `ALTER TABLE` が本番でも走り、失敗は警告のログだけで飲み込む。`dev.ps1` は Alembic を使わない。モデルとマイグレーションの差が生まれた原因（0017）になり、AVL-08 を隠した）
- 受入基準: 起動時のスキーマ操作が無く、開発も Alembic で DB を作る。
- 根拠: `services/api/app/main.py:54-69,105-112`。基本設計 06 §5.3・§9 #23。
- 試験: なし

### NFR-MIG-04 戻し方の第一は機能のスイッチ
- 要件: スイッチのある 7 機能は、環境変数を外して再起動すれば止まり、画面は「有効になっていません」、API は 404 になり、データは消えない。API と Web の両方で切る。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: v7 AT-059（既存の動作に戻り、データが消えない）。
- 根拠: 10_release_and_rollback.md §3、基本設計 06 §8.3。
- 試験: E2E `tests/e2e/v7-flagged.spec.ts`、各文脈のスイッチの試験

### NFR-MIG-05 v7 の前の版に全体を戻せる
- 要件: 戻り先はタグ `pre-ui-redesign`（コミット 1443194）。データベースは先に `alembic downgrade 20261201_0018` まで戻し、その版を `git switch --detach pre-ui-redesign` で配る。
- 優先度: Must ／ 充足状況: **一部**（SQLite で戻しと上げ直しを確かめた。PostgreSQL では未確認）
- 受入基準: PostgreSQL で head → 0018 → head が通り、戻した版で既存の画面が開く。
- 根拠: 10_release_and_rollback.md §4.1・§4.3・§5、基本設計 06 §8.1・§8.3。
- 試験: 手元の手順の確認（2026-12-22、Windows、SQLite）

### NFR-MIG-06 v7 の前のコードが v7 の記録を読める
- 要件: v7 で DFI の依頼と TSTE の支援の依頼に足した省略できる項目（目的・影響・必要な日・取り消した日時）を使った記録も、v7 の前のコードで読めるか、読めないときの扱いを決める。
- 優先度: Should ／ 充足状況: **一部**（827213c で、空の新しい項目は保存しないようにした。新しい項目を**使っていない**依頼は読める。**使った**依頼と **827213c より前に保存した**依頼は読めない。今の方針は「全体を戻すときは DB を作り直す」で、合成データなので失っても困らない前提）
- 受入基準: 実データを入れる前に、戻し方の方針（作り直す・変換する）が決まっている。
- 根拠: 基本設計 06 §8.3、コミット 827213c・cb01011。
- 試験: 2026-12-24 の手元の確認（自動の試験はなし）

### NFR-MIG-07 画面を 1 つだけ戻せる
- 要件: スイッチの無い画面（7 本）は、その画面を足したコミットを `git revert` するか、ナビの項目を手で消して戻せる。
- 優先度: Could ／ 充足状況: **一部**（競合しないのは UI-08（b78c966）だけ。ほかの 6 本はナビの 3〜6 ファイルで競合する。手で消す方法は UI-36 で型検査と試験が通った。残り 5 本は未試行）
- 受入基準: 7 本すべてで戻し方が試されている、または画面にスイッチを足している。
- 根拠: 10_release_and_rollback.md §4.2、基本設計 06 §8.3・§9 #30。
- 試験: なし

### NFR-MIG-08 リリースの手順と版の番号
- 要件: リリースの手順・版の番号の付け方・配布先を決める。
- 優先度: Could ／ 充足状況: **未充足**（本番が無い。API の版は `0.1.0` のまま。GitHub に送るのは頼まれたときだけ）
- 受入基準: 手順書がある。
- 根拠: `services/api/app/main.py:119-124`、基本設計 06 §8.1。
- 試験: なし

---

## 8. 環境（NFR-ENV）

### NFR-ENV-01 ホストで直接動かせる
- 要件: Docker の無い PC で、`uvicorn --reload` と `next dev`（`dev.ps1` か手で起動）、SQLite のファイル、開発用の本人 `P001`、文脈は demo で動かせる。
- 優先度: Must ／ 充足状況: **充足**（注: API の既定のペルソナは `A001`。`P001` を付けないと中核の数がずれる。`dev.ps1` は Alembic を使わない（MIG-03））
- 受入基準: 10_release_and_rollback.md §1「ホストで直接」の手順で画面が開く。
- 根拠: `services/api/app/settings.py:87,170`、基本設計 06 §5.1。
- 試験: 手元の E2E（新しい SQLite、スイッチ 7 つ有効、P001）で 62 passed（2026-12-24）

### NFR-ENV-02 Docker Compose で CI と同じ形を作れる
- 要件: Compose は `db`（PostgreSQL 17）・`api`（開発モード、本人 `P001`）・`web`（本番ビルド）で起動し、`alembic upgrade head` と `demo_reset` の後に E2E を流せる。
- 優先度: Must ／ 充足状況: **一部**（Web が本番ビルドなので、(1) チーム設計の画面は設計どおり 401 になり、その E2E は通らない（自分で飛ばす変更は**未コミット**）、(2) `127.0.0.1` で開くと書き込みが 403 になる（許す Origin を足す変更は**未コミット**）。手元に Docker が無く、Compose は CI でしか流れない）
- 受入基準: 未コミットの変更をコミットし、CI の compose-e2e が通る。
- 根拠: `docker-compose.yml:35-44,68-80`、`.github/workflows/ci.yml:95-104`、基本設計 06 §7.4。
- 試験: CI compose-e2e

### NFR-ENV-03 CI は pull request と main への push で流れる
- 要件: GitHub Actions で frontend・backend・compose-e2e の 3 ジョブを、すべての pull request と `main` への push で流す。
- 優先度: Must ／ 充足状況: **一部**（定義はある。緑になるかは未確認（TST-10））
- 受入基準: 3 ジョブが緑。
- 根拠: `.github/workflows/ci.yml:1-6,14-104`。
- 試験: CI そのもの

### NFR-ENV-04 本番の環境
- 要件: 本番の基盤（実行環境・IdP・データベース・ネットワークの前段）を決める。
- 優先度: Should（G3 の前） ／ 充足状況: **承認待ち**（決まっていない。DEC-10、G3）
- 受入基準: G3 の承認で基盤が決まっている。
- 根拠: 基本設計 06 §5.1、v7 仕様 §13。
- 試験: なし

### NFR-ENV-05 データベースは PostgreSQL 17 を正とする
- 要件: CI・Compose・本番想定は PostgreSQL 17 とし、開発の SQLite との差（外部キー、CHECK 制約、型）で起きる失敗を PostgreSQL の試験で拾う。
- 優先度: Must ／ 充足状況: **一部**（手元の `alembic check`・戻し・統合試験は SQLite。PostgreSQL 用の 8 件は `POSTGRES_TEST_URL` が無いと飛ぶ。PostgreSQL は CI で上げる向きだけ）
- 受入基準: CI で PostgreSQL の統合試験 8 件が流れ、戻しも PostgreSQL で確かめている。
- 根拠: 基本設計 06 §4.6・§7.4。
- 試験: CI backend（PostgreSQL 17 のサービス）

---

## 9. 試験（NFR-TST）

試験の件数は [08_test_report.md](../redesign-v7/08_test_report.md) の実測（2026-12-24、Windows 11、合成データ）。過去の件数を新しい結果として流用しない。

### NFR-TST-01 Web の品質のゲート
- 要件: prettier（`format:check:js`）、eslint（警告 0 件）、`tsc --noEmit`、vitest、`next build`、API の型の生成の確認がすべて通る。
- 優先度: Must ／ 充足状況: **一部**（手元ではすべて通った。vitest 1076 passed（3a5fca6 の後）。CI で緑かは未確認）
- 受入基準: CI の frontend ジョブが緑。
- 根拠: `.github/workflows/ci.yml:25-31`。
- 試験: CI frontend、`make check`

### NFR-TST-02 バックエンドの整形・lint・型
- 要件: `ruff format --check`・`ruff check`（合成データの道具を含む）と、mypy strict を **CI と同じ範囲**（`app`・`tests`・`tools/synthetic-data/network_compass_synthetic`・`tools/synthetic-data/tool_tests`）で流し、問題 0。
- 優先度: Must ／ 充足状況: **一部**（手元で 347 ファイル問題なし。以前は `mypy app` だけを流して CI とずれ、2026-12-24 に 66 件を直した。CI で緑かは未確認）
- 受入基準: CI の backend ジョブの該当の段が緑。
- 根拠: `.github/workflows/ci.yml:62-64`、基本設計 06 §6.4。
- 試験: CI backend、`make check`

### NFR-TST-03 バックエンドの試験
- 要件: pytest がすべて通り、PostgreSQL 用の試験も PostgreSQL のある環境で流れる。
- 優先度: Must ／ 充足状況: **一部**（手元で 2988 passed・8 skipped（c7e881a 時点）。8 件は PostgreSQL 用。827213c で 4 件足した後の合計は報告に無い）
- 受入基準: CI で skip 0 で通る。
- 根拠: `.github/workflows/ci.yml:65`、08_test_report.md §1。
- 試験: CI backend

### NFR-TST-04 契約の確認
- 要件: `make openapi-check`（契約がコードと一致）と `pnpm api-types:check`（生成型が契約と一致）が通る。
- 優先度: Must ／ 充足状況: **充足**（手元で一致。対象の範囲の抜けは MNT-03）
- 受入基準: CI の該当の段が緑。
- 根拠: `.github/workflows/ci.yml:26,66`。
- 試験: CI frontend・backend

### NFR-TST-05 マイグレーションとモデルの一致
- 要件: PostgreSQL で `alembic upgrade head` の後に `alembic check` が差分なし。CHECK 制約の差も拾う。
- 優先度: Must ／ 充足状況: **一部**（`alembic check` は CHECK 制約の差を見ない。2026-12-28 に SQLite で CHECK 制約を比べる試験を足した。PostgreSQL での比較は無い）
- 受入基準: CHECK 制約の差を見る試験がある。
- 根拠: `.github/workflows/ci.yml:68,77-78`、基本設計 06 §4.6。
- 試験: CI backend

### NFR-TST-06 グラフの投影の成果物
- 要件: P001 のグラフの投影を `projection_review` で書き出し、保存済みの `docs/review-artifacts/NC-006-p001-graph-projection.json` と一致する。
- 優先度: Must ／ 充足状況: **充足**（手元で一致）
- 受入基準: CI の `diff -u` が差分なし。
- 根拠: `.github/workflows/ci.yml:71-76`。
- 試験: CI backend

### NFR-TST-07 E2E（Playwright）
- 要件: 全 12 ファイルの E2E が、手元（新しい SQLite、スイッチ 7 つ有効、本人 P001）と CI の compose-e2e（スイッチはすべて無効、スイッチの要る E2E は自分で飛ばす）で通る。
- 優先度: Must ／ 充足状況: **一部**（手元で 62 passed。compose-e2e は本番ビルドの Web のため、チーム設計の E2E が 401 で落ち、`127.0.0.1` での書き込みが 403 になる見込み。直す変更（`tests/e2e/tste-demo.spec.ts`、`tests/e2e/v7-flagged.spec.ts`、`docker-compose.yml`）は**未コミット**）
- 受入基準: CI の compose-e2e が緑。
- 根拠: `.github/workflows/ci.yml:93-104`、08_test_report.md §1、基本設計 06 §7.4。
- 試験: `tests/e2e/*.spec.ts`

### NFR-TST-08 不変条件と境界の試験
- 要件: 文脈の境界（AST）、TSTE の関係データ遮断・禁止の項目名、IRA の境界、画面の禁止語（点数・順位・割合など）の試験を持ち、通る。
- 優先度: Must ／ 充足状況: **充足**（注: TSTE の禁止語の試験の対象から外れているモジュールが 7 つある。PRV-05）
- 受入基準: v7 仕様 §11.1 の「既存不変条件テストの失敗」が 0。
- 根拠: 基本設計 06 §6.1。
- 試験: `tests/test_context_boundaries.py`、`tests/tste/test_boundary.py`、`tests/tste/test_schema_forbidden_fields.py`、`tests/test_ira_boundary.py`、`apps/web/tests/`、`tests/e2e/v7-*.spec.ts`

### NFR-TST-09 振る舞いの試験の抜けを埋める
- 要件: 振る舞いの試験が無い API と中継に試験を足す。
- 優先度: Should ／ 充足状況: **未充足**（API: `/scout/search`、`/me/action-outcomes`、`/me/collaboration-outcomes`、`/me/skills` の追加・公開の切り替え・削除、`/people/locations`、`/people/me`、`/skills`。中継: TSTE の許可リスト、`/api/tste/audit`、書き出しのルート、一部のスイッチのルート）
- 受入基準: 上の各経路に、許可と拒否の両方の試験がある（v7 仕様 §10.1 の 4）。
- 根拠: 基本設計 06 §7.2。
- 試験: なし

### NFR-TST-10 CI が緑であることを確かめる
- 要件: GitHub の CI が `main` と作業ブランチで緑である。
- 優先度: Must ／ 充足状況: **未充足**（`main` の CI は 2026-12-11 から 7 回続けて失敗していた（最後に通ったのは 2026-08-10）。原因 7 つを直したが、まだ GitHub に送っていない。このクローンにはリモートの設定が無く、ブランチは `main` より 110 コミット先（2026-12-28 に確認））
- 受入基準: 送ったうえで 3 ジョブが緑になったことを記録する（送るのは頼まれたとき）。
- 根拠: 基本設計 06 §7.4・§9 #27。
- 試験: CI そのもの

### NFR-TST-11 Critical Gate の違反 0 を人が確かめる
- 要件: v7 仕様 §11.1 の Critical Gate（非公開情報の漏えい、関係グラフや内省の第三者アクセス、TSTE への禁止データ流入、自動人事決定・無権限承認・L4 委任・未承諾工数の確定、未承認の実データ接続・外部送信・資格情報の露出、人物スコア・架空 ROI の実装や HOLD の稼働表示、不変条件の試験の失敗・既存機能の退行・無効化できない変更）に 1 件も違反しないことを、所管部門が確かめてから次の Phase・G2 へ進む。
- 優先度: Must ／ 充足状況: **承認待ち**（この文書で分かる要確認の点: PRV-01（ビジネスネットワーキングの関係の強さ）、PRV-26（棒・段階の表示）、TST-10（CI 未確認））
- 受入基準: G2 の判断の記録がある。Claude Code はこの判断をしない（CON-07）。
- 根拠: v7 仕様 §11.1・§13。
- 試験: TST-08 ほか（判断そのものは人）

---

## 10. アクセシビリティ・使い勝手（NFR-ACC）

### NFR-ACC-01 日本語の UI と合成データの表示
- 要件: 新規の既定は日本語（`<html lang="ja">`）。すべての画面に「合成データ / Shadow Mode / 正式な社内システム未接続」の帯（`role="note"`）を出す。文言は利用者に向けた平易な日本語。
- 優先度: Must ／ 充足状況: **充足**
- 受入基準: 各画面に帯がある。
- 根拠: `apps/web/app/layout.tsx:28`、`features/shared/synthetic-banner.tsx:7-14`、`lib/i18n/translations.ts:52-57`。v7 仕様 §3.1。
- 試験: `apps/web/tests/`、E2E `tests/e2e/shell-smoke.spec.ts`

### NFR-ACC-02 日英の切り替え
- 要件: JP / EN を切り替えると、すべての画面の文言が切り替わり、`lang` も変わる。既存の言語の設定を上書きしない。
- 優先度: Should ／ 充足状況: **一部**（`translations.ts` を読む部品は 12 本だけ。DFI・TCI・チーム設計・ジャーナル・成長・監査・管理・協働・探索・おすすめ・人物ページは日本語を直接書き、英語にしても日本語のまま。`lang="ja"` は固定）
- 受入基準: v7 AT-008 を満たす（文言の欠落なし）。
- 根拠: 詳細設計 05 §6・`:85`、基本設計 03 §1.6。
- 試験: `apps/web/tests/`（12 本の部品）

### NFR-ACC-03 ラベルと読み上げ
- 要件: ナビは `aria-label="メインナビゲーション"`、グループは `role="group"` ＋ `aria-labelledby`、今のページの `aria-current="page"` は 1 つだけ。アイコンは `aria-hidden`。失敗は `role="alert"`、読み込み中・結果は `role="status"`、注意書きは `role="note"`。切り替えは `aria-pressed`、開閉は `aria-expanded`。表は caption と列見出しを持つ。
- 優先度: Must ／ 充足状況: **一部**（人物のドロワーのタブの ARIA が不完全。詳細設計 06 §8 #23）
- 受入基準: 画面ごとに上の属性があり、ドロワーのタブが tablist の作法に合う。
- 根拠: 詳細設計 05 §8.4、基本設計 03 §1.4。
- 試験: `apps/web/tests/`（React Testing Library の role での取得）

### NFR-ACC-04 グラフ以外のキーボードの道
- 要件: キャンバス上の人はキーボードで選べないので、人の検索（combobox）を代わりの道として持つ。大事な選択・検索はすべてキーボードでできる。狭い画面のメニューは Escape で閉じてフォーカスを戻す。
- 優先度: Must ／ 充足状況: **一部**（人の検索は矢印キーと Enter で選べる。スカウトのスキル候補と設定のスキル追加は `onMouseDown` だけで選び、キーボードで選べない。シナリオ比較のタブは矢印キーで移れない）
- 受入基準: v7 AT-007 を満たす。上の 3 か所がキーボードで操作できる。
- 根拠: `apps/web/AGENTS.md`「Preserve keyboard-accessible non-graph paths」、`features/scout/scout-view.tsx:146-151`、`features/settings/settings-view.tsx:277-282`。詳細設計 06 §8 #17、07 §8 #23。
- 試験: `tests/e2e/smoke.spec.ts:61-62,84`、`tests/e2e/shell-smoke.spec.ts:69`

### NFR-ACC-05 文字のコントラスト
- 要件: 通常の文字は背景に対してコントラスト比 4.5:1 以上。淡い紫の文字を白に多用しない。グラフの暗い領域も同じ。
- 優先度: Must ／ 充足状況: **一部**（基本のテーマの文字のトークンは試験で 4.5:1 以上を確かめる。アクセシビリティの検査器は依存に無く、画面全体を実ブラウザで検査していない）
- 受入基準: トークンの試験が通り、主な画面を実ブラウザで検査している（v7 AT-008）。
- 根拠: `apps/web/app/globals.css:1-20,22-45`、v7 仕様 §3.2。
- 試験: `apps/web/tests/design-tokens-contrast.test.ts`、`apps/web/tests/network-dark-areas.test.ts`

### NFR-ACC-06 狭い画面で横にはみ出さない
- 要件: 幅 1440・1024・768・390px で、ページが横にスクロールしない（表は専用のスクロール）。390px では縦に積む。
- 優先度: Must ／ 充足状況: **一部**（1440・1024・768・390 は E2E で確かめる。v7 AT-006 の 1600・1920 は試験に無い）
- 受入基準: 上の各幅で `scrollWidth - innerWidth` が 0。1600・1920 も含む。
- 根拠: v7 仕様 §3.3・AT-006。
- 試験: `tests/e2e/shell-smoke.spec.ts:77-86`、`tests/e2e/v7-screens.spec.ts:29,47,134`

### NFR-ACC-07 状態を色だけで伝えない・動きを減らす
- 要件: 状態は色だけでなく文字で書く。動きを減らす設定を尊重する。フォーカスリングは `:focus-visible` に 2px。タップ領域 44px。JavaScript が無いときは赤い帯で伝える。
- 優先度: Should ／ 充足状況: **一部**（CSS とコメントで約束しているが、試験で確かめていない）
- 受入基準: 主な状態の表示に文字があることを試験で確かめる。
- 根拠: 詳細設計 05 §8.4（`app/privacy.css`、`app/recommendations.css`、`app/work-hub.css`、`app/shell.css:119-126`）。
- 試験: なし

### NFR-ACC-08 空・読み込み中・失敗・権限の状態を正直に出す
- 要件: 読み込み中・空・情報が無い・失敗・スイッチ OFF・401・403 を画面ごとに区別して出す。空の理由を書き、少ないことを評価しない。虚偽の成功・実績の表示を出さない。失敗はその部分だけで「再試行」を出す。
- 優先度: Must ／ 充足状況: **一部**（本番の中継で止まった 401 が文の対応表に無く、操作者 ID を促す文になる。人のつながりの画面は 401 を区別しない）
- 受入基準: v7 AT-005 を満たす。
- 根拠: 基本設計 03 §1.5。
- 試験: `apps/web/tests/`（各画面の状態）、E2E `tests/e2e/v7-screens.spec.ts`

### NFR-ACC-09 取り消せない操作は 2 段階
- 要件: すべて削除・同意の取り消し・やり直しなど取り消せない操作は、確認を挟み、対象・取り消せるか・期限を示す。
- 優先度: Must ／ 充足状況: **一部**（`/settings` の閲覧の共有のチェックは、押した瞬間に保存して記録を消す（確認なし）。`/settings/privacy` は確認を挟む）
- 受入基準: 取り消せない操作すべてに確認がある。
- 根拠: 基本設計 03 §1.4、06 §2.3、詳細設計 06 §8 #16。v7 仕様 §3.3。
- 試験: `apps/web/tests/`（`/settings/privacy`）

### NFR-ACC-10 人に点数・順位・バーを付けない文言
- 要件: 人に点数・順位・百分率・バー・段階を付けない。比は「m / n」の文字で出す。判断の道具では「承認」「確定」と言わない。AI を使っていない処理に「AI」と付けない。
- 優先度: Must ／ 充足状況: **一部**（PRV-26 の棒・段階の表示の確認待ち）
- 受入基準: 禁止語の試験が通り、PRV-26 の決定が反映されている。
- 根拠: 基本設計 03 §1.6。
- 試験: 禁止語の試験（`apps/web/tests/`、`tests/e2e/v7-*.spec.ts`）

---

## 11. 制約条件（CON）

制約条件は、設計・実装の選択を縛る前提である。満たしているかを「遵守状況」に書く（印は 0.3 と同じ）。

### CON-01 承認済みの技術だけを使う
- 制約: v0.1 の技術は、Web が Next.js・React・TypeScript・Sigma.js・Graphology・TanStack Query、API が FastAPI・Python・Pydantic・SQLAlchemy 2.x、データが PostgreSQL・Alembic、グラフ計算が NetworkX、試験が Vitest・React Testing Library・pytest・Playwright、手元が Docker Compose、契約が FastAPI の OpenAPI。
- 優先度: Must ／ 遵守状況: **充足**
- 確かめ方: `apps/web/package.json`・`services/api/pyproject.toml` の依存が上の範囲に入る。
- 根拠: AGENTS.md「Approved v0.1 stack」。

### CON-02 ADR 無しに入れない技術
- 制約: Neo4j・Redis・Kafka/RabbitMQ・Kubernetes・GraphQL・ベクトルデータベース・エージェントのフレームワーク・マイクロサービスへの分割は、承認された ADR が無ければ入れない。scaling.md の Phase 3 の Redis の案も同じ。
- 優先度: Must ／ 遵守状況: **充足**
- 確かめ方: 依存とコードにそれらが無い。
- 根拠: AGENTS.md、基本設計 06 §3.2 注。

### CON-03 決定的で説明できる計算だけ
- 制約: 推薦と関係の状態は決まった式で作り、説明できる。中身の見えない ML の順位付けを入れない。中心性・関係の数・ネットワークの点・影響力・年次で人を並べない。
- 優先度: Must ／ 遵守状況: **充足**
- 確かめ方: AVL-07 の再計算が同じ結果になる。PRV-26 の確認が済む。
- 根拠: AGENTS.md の Product invariants、ADR-020 R-1。

### CON-04 TSTE に OR-Tools と LLM を使わない
- 制約: TSTE のシナリオ探索は決定的な純粋 Python で行い、OR-Tools/CP-SAT は承認されていない（ADR-012）。TSTE の説明に LLM の生成文を使わない（定型文だけ）。
- 優先度: Must ／ 遵守状況: **充足**
- 確かめ方: `app/tste/` の import が標準ライブラリ・pydantic・`app.tste` だけ（PRV-06 の試験）。
- 根拠: AGENTS.md、ADR-012。

### CON-05 外部の API・課金・新しい依存を前提にしない
- 制約: 追加の LLM API の課金・SaaS の契約・外部 API への接続・新しい依存を、承認なしに前提にしない。既存の承認済みの環境を優先する。
- 優先度: Must ／ 遵守状況: **一部**（外部への送信の経路は無い。合成データのアバター画像だけ外部のサービスから読む（PRV-23））
- 確かめ方: v7 AT-056。依存の追加に承認の記録がある。
- 根拠: v7 仕様 §9「コスト」・§10 HOLD（外部 API 連携・通知）。

### CON-06 G3 までは合成データだけ
- 制約: MVP0・v7 は 100% 合成データ。HR・Privacy・Legal・Security・データの持ち主の承認（G3、D15、DEC-10）まで、実在の社員・顧客・案件のデータを入れない。画面の参照画像の実名・実案件名・未検証の数値を流用しない。
- 優先度: Must ／ 遵守状況: **充足**（合成データは `tools/synthetic-data` が seed と版から作る。名前は「メンバーA」「サンプル案件01」など）
- 確かめ方: v7 AT-057。データベースに合成のデータだけがある。
- 根拠: AGENTS.md、ADR-011、v7 仕様 §13。

### CON-07 Claude Code は承認者にならない
- 制約: Claude Code は承認・判断（G0〜G4、DEC-01〜10、Critical Gate の通過）をしない。案と記録を出すだけ。この文書も承認ではない。
- 優先度: Must ／ 遵守状況: **充足**
- 確かめ方: 承認の記録に人の判断者がいる。
- 根拠: v7 仕様 §13「Claude Code 自身が承認者にならない」。

### CON-08 全行を読む作りの規模の制約
- 制約: 今の `SqlAlchemyFactRepository` は全行を読む作りで、社員 約 500 人までを想定する。新しいリポジトリのメソッドを足すときは「全行を SELECT していないか」を確かめ、必要なら `WHERE`・`LIMIT` を SQL に入れる。全社展開が決まったら scaling.md の Phase 1〜3 を行う。
- 優先度: Must ／ 遵守状況: **一部**（制約として守る規則はある。既存のメソッドは全行を読む。PRF-06）
- 確かめ方: 新しいメソッドの変更の記録に上の確認がある。
- 根拠: AGENTS.md「スケーリング制約」、scaling.md。

### CON-09 層と正本のモデル
- 制約: バックエンドは `api → application → domain → infrastructure`。関係の計算・推薦の順位付け・Ramp の段階・グラフの候補・ネットワークの健康の計算は、バックエンドの domain・application に置く。事実（`InteractionEvent` など）を正本、`RelationshipProfile`・`Recommendation`・`NetworkHealthProfile` を作り直せる派生データとする。
- 優先度: Must ／ 遵守状況: **一部**（MNT-02 の 4 本のルーター）
- 確かめ方: MNT-02・AVL-07。
- 根拠: AGENTS.md の Layering・Source-of-truth model。

### CON-10 HOLD の機能を先に作らない
- 制約: UI-31 People Support・Career Partner、Re:Work、公式の評価制度、外部 API 連携・通知、IRA の例外は HOLD。承認の前に、個人データのスキーマや経路を先に作らない。チームで共有する記録と目的ごとの公開（ADR-023）も承認待ち。
- 優先度: Must ／ 遵守状況: **充足**
- 確かめ方: v7 AT-054。それらの経路・表が無い。
- 根拠: v7 仕様 §10・§13、基本設計 06 §2.3。

### CON-11 グラフの見せ方の不変条件
- 制約: 利用者の頭の中の地図を保ち、クリックのたびに全体を並べ直さない。ノードの大きさは今の関わりで、職位にしない。エッジの太さは関係の強さ、濃さは今の活性。休眠は破線・薄く、2-hop は点線・抑えめ。詳細はキャンバスではなく人物のドロワーに置く。
- 優先度: Must ／ 遵守状況: **充足**
- 確かめ方: 画面の試験と投影の成果物。
- 根拠: AGENTS.md の Graph UX invariants。

### CON-12 送るのは頼まれたときだけ
- 制約: 作業はローカルでコミットし、GitHub に送る（push）のは頼まれたときだけ。Git が整っていなくても勝手に初期化・リモートへ送らない。
- 優先度: Must ／ 遵守状況: **充足**（この制約のため、TST-10 の CI の確認が止まっている）
- 確かめ方: 送った記録に依頼がある。
- 根拠: v7 仕様 §10.1 の 6、基本設計 06 §8.1。

---

## 12. 既知の穴と要件の対応

依頼の時点で挙がっていた既知の穴が、どの要件で扱われているかの対応表。

| 既知の穴 | 要件 | 充足状況 |
|---|---|---|
| demo はヘッダーを信じる | SEC-14 | 一部 |
| 監査の画面が自分で `admin` を名乗る | SEC-15 | 一部 |
| 中核のつながりに本番の本人確認が無い | SEC-06 | 未充足 |
| Web のログインの入口が TSTE・DFI の oidc のときだけ | SEC-09 | 一部 |
| TSTE の書き出しの中継が本番でも本人なしで送る | SEC-08 | 充足（2026-12-28 に解消） |
| 本番ビルドで Origin のホストが `localhost` になる | SEC-16、ENV-02 | 一部 |
| CORS のメソッド・ヘッダーが API と合わない | SEC-17 | 一部 |
| `/health` が DB を見ない | AVL-01 | 一部 |
| 起動時の `create_all`・`ALTER TABLE` | MIG-03 | 未充足 |
| `MENTORING_SESSION` が CHECK 制約に無い | AVL-08、TST-05 | 一部（2026-12-28 に 0023 で直した。PostgreSQL では未確認） |
| OpenAPI にスイッチの要る文脈が無い | MNT-03 | 一部 |
| CI が緑か未確認 | TST-10、ENV-03 | 未充足、一部 |
| ログが構造化されていない | OPS-08 | 未充足 |

---

## 13. 非機能要件の集計表

### 13.1 区分 × 充足状況（NFR）

| 区分 | 件数 | 充足 | 一部 | 未充足 | 未計測 | 承認待ち |
|---|---:|---:|---:|---:|---:|---:|
| SEC セキュリティ | 26 | 9 | 12 | 5 | 0 | 0 |
| PRV プライバシー | 28 | 17 | 8 | 1 | 0 | 2 |
| PRF 性能・拡張性 | 10 | 4 | 2 | 0 | 4 | 0 |
| AVL 可用性・信頼性 | 10 | 2 | 5 | 3 | 0 | 0 |
| OPS 運用 | 10 | 4 | 4 | 2 | 0 | 0 |
| MNT 保守性 | 5 | 3 | 2 | 0 | 0 | 0 |
| MIG 移行・リリース | 8 | 3 | 3 | 2 | 0 | 0 |
| ENV 環境 | 5 | 1 | 3 | 0 | 0 | 1 |
| TST 試験 | 11 | 3 | 5 | 2 | 0 | 1 |
| ACC アクセシビリティ・使い勝手 | 10 | 1 | 9 | 0 | 0 | 0 |
| **合計** | **123** | **47** | **53** | **15** | **4** | **4** |

### 13.2 制約条件（CON）

| 件数 | 充足 | 一部 | 未充足 | 未計測 | 承認待ち |
|---:|---:|---:|---:|---:|---:|
| 12 | 9 | 3 | 0 | 0 | 0 |

### 13.3 読み方

- **充足は約 4 割**で、多くは不変条件（HC-R・HC-T）・上限値・境界の試験。合成データの範囲で守るべきものは概ね揃っている。
- **一部・未充足は本番と実データの前に要るもの**に集まっている: 中核の本人確認（SEC-06）、保存期間（PRV-19・20）、少人数の集計（PRV-21）、ログ・監視（OPS-08・09）、冗長化（AVL-10）、CI の確認（TST-10）。
- **性能はすべて未計測**。上限値はあるが、応答時間・同時接続・TSTE の 10 秒・描画は一度も測っていない。
- 承認待ちの 4 件（PRV-19・PRV-21・ENV-04・TST-11）は、所管部門の決定が無いと進められない。Claude Code はこれらを決めない（CON-07）。

---

## 関連文書

- [../basic-design/06_non_functional.md](../basic-design/06_non_functional.md) — 非機能・セキュリティ・運用（基本設計）
- [../basic-design/03_screens.md](../basic-design/03_screens.md) — 画面の共通の約束（アクセシビリティ・状態・文言）
- [../detailed-design/02_platform_and_data.md](../detailed-design/02_platform_and_data.md) — 設定・起動・本人確認・中継・データベース・運用コマンド・CI
- [../redesign-v7/05_permissions_and_privacy.md](../redesign-v7/05_permissions_and_privacy.md) — 権限とプライバシー
- [../redesign-v7/08_test_report.md](../redesign-v7/08_test_report.md) — 試験の報告
- [../redesign-v7/10_release_and_rollback.md](../redesign-v7/10_release_and_rollback.md) — 起動・復旧・戻し方
- [../architecture/scaling.md](../architecture/scaling.md)、[../architecture/privacy-security.md](../architecture/privacy-security.md)、[../product/ai-design-principles.md](../product/ai-design-principles.md)
- [../requirements/Network_Compass_v7_Claude_Code_Implementation.md](../requirements/Network_Compass_v7_Claude_Code_Implementation.md) — v7 仕様（§7・§9・§11）
- [../../AGENTS.md](../../AGENTS.md) — リポジトリの指示と不変条件
