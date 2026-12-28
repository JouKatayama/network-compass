# 05 インターフェース設計

この章は、Network Compass が**外に向けて約束している口**をまとめます。画面が呼ぶ中継（BFF）、中継が呼ぶ API、外部の本人確認（IdP）、運用者が使うコマンドです。

- 各 API の要求・応答の項目、エラーコードの全部は詳細設計にあります: [01 バックエンド中核](../detailed-design/01_backend_core.md) 4 章、[03 TSTE](../detailed-design/03_tste_backend.md) 5 章、[04 DFI・TCI・Journal・Growth](../detailed-design/04_dfi_tci_journal_growth_backend.md) の各「API 設計」節、[05 Web の基盤](../detailed-design/05_web_foundation.md) 3 章（BFF）、[02 基盤とデータ](../detailed-design/02_platform_and_data.md) 3〜5 章・8 章（共通処理・認証・運用コマンド）。
- 上位の方針は [api-contracts.md](../architecture/api-contracts.md) と [ADR-009（OpenAPI を契約にする）](../architecture/adr/ADR-009-openapi-contract.md)、本人確認は [ADR-016](../architecture/adr/ADR-016-tste-verified-identity.md) です。
- 根拠の優先順位は「コード → 詳細設計 → architecture 文書」です。食い違いは本文中に「注」として書き、直してはいません。

読み手: プロダクトオーナー、レビュアー、開発者、運用者。

---

## 1. 方針

### 1.1 OpenAPI が契約

- API の契約の正本は **FastAPI が出す OpenAPI** です（ADR-009）。手で書いた型は持たず、画面の型は OpenAPI から生成します（`apps/web/lib/api/generated`）。
- コミットした成果物は `packages/contracts/openapi.json` です。CI の `make openapi-check` がコードとの差を、`pnpm api-types:check` が生成型との差を拒否します。

**いまの `openapi.json` が含むもの・含まないもの**

| | 含む | 含まない |
|---|---|---|
| 範囲 | 常に登録される口: `/health`、Network 本体の 27 本、TSTE の 27 本（計 **55 操作・50 パス**） | スイッチで登録される口: DFI 20 本、TCI 17 本、Learning Journal 7 本、Growth Studio 5 本、TSTE の Capability Graph 3 本（計 **52 操作**） |
| 理由 | `export_openapi` は、実行した時点の環境変数で登録されたルートだけを書く | 既定ではスイッチが切れているので出ない |

- そのため、**スイッチつきの文脈の契約は、OpenAPI の成果物にはなく、詳細設計とコード（pydantic モデル）が担っています**。画面側のこれらの型は生成型ではなく、`apps/web/lib/api/{dfi,tci,journal,growth}.ts` などに手で書かれています。
- 注: 開発者の `services/api/.env.local` でスイッチを立てたまま `make openapi` を実行すると成果物の中身が変わり、CI と食い違います（[02 詳細設計](../detailed-design/02_platform_and_data.md) 12 章 #8）。スイッチつきの口を契約に入れるなら、「全部のスイッチを立てて出す」か「文脈ごとに別ファイルにする」かを決める必要があります（未決）。

### 1.2 ブラウザの入口は BFF だけ

```mermaid
flowchart LR
  B["ブラウザ（画面）"] -- "同じオリジンの /api/**<br/>Cookie nc_session" --> W["中継 BFF<br/>Next.js Route Handler"]
  W -- "サーバー間 HTTP<br/>/health・/api/v1/**" --> A["API<br/>FastAPI"]
  A --> D[("DB")]
  W -. "ログイン時だけ<br/>認可・トークン" .-> I["IdP（OIDC）<br/>※未接続"]
  A -. "鍵の取得<br/>JWKS" .-> I
  O["運用者"] -- "python -m app.commands.*" --> D
```

- ブラウザは API を直接呼びません。画面は同じオリジンの `/api/**`（BFF）を呼び、BFF がサーバー側から API に転送します。
- BFF は**許可した経路だけ**を通します（4 章）。API にある口でも、BFF に経路がなければ画面からは届きません。
- API の CORS 設定は、ブラウザから API を直接呼んだときだけ効きます（ふだんの経路では使われません）。

### 1.3 外部とのつなぎ

- 外部のシステムとつなぐ予定があるのは、**本人確認の提供者（IdP、OIDC）だけ**です。設計と実装はありますが、まだどの IdP にもつないでいません（5 章）。
- メール、Teams、カレンダー、人事・評価・配置のシステム、タスク管理とは**つなぎません**。データを外に送る口もありません（5.2 節）。

---

## 2. API 共通規約

### 2.1 パスと版

| 項目 | 決まり |
|---|---|
| 版つきの接頭辞 | `/api/v1`（`/health` だけは接頭辞なし） |
| 本人の操作 | `/me` を使う。呼び手が「誰として」を ID で指定する口は作らない（Network 本体、TSTE・TCI・Journal・Growth の `me/**`） |
| 文脈の接頭辞 | `/api/v1/tste`、`/api/v1/dfi`、`/api/v1/tci`、`/api/v1/journal`、`/api/v1/growth` |
| スイッチが切れた口 | ルートそのものが登録されない。呼ぶと 404 `NOT_FOUND`（「無い」のと同じ） |

### 2.2 JSON の名前と形

- 応答の項目名は **camelCase** です（すべてのモデルが `alias_generator=to_camel`）。例: `relationshipState`、`runId`、`entryOn`。
- 要求の本文は camelCase でも snake_case でも受け付けます（`populate_by_name=True`）。**知らない項目は拒否**します（`extra="forbid"` → 422）。
- クエリ名も原則 camelCase の別名を持ちます（`personId`、`skillId`、`datasetId`、`scenarioId`、`fromRunId` など）。注: ビジネスネットワーキングだけ `skill_id`（別名なし）で、スカウトの `skillId` と揃っていません。
- 時刻は ISO 8601 のタイムゾーンつき（UTC）。タイムゾーンのない時刻は拒否します（`AwareDatetime`）。
- ID は、Network 本体は UUID、文脈は文字列（1〜64 文字、前後の空白を除く）です。
- 書き出し（Journal・Growth・TSTE）は形式名つきの JSON（`journal-export-v1`、`growth-export-v1`）か CSV です。

### 2.3 エラーの形

すべてのエラーは同じ形です。

```json
{ "error": { "code": "PERSON_NOT_FOUND", "message": "The requested person was not found.", "requestId": "req_0123…" } }
```

- `code` は機械が読む固定の語、`message` は利用者に見せてよい固定の英文です。**入力値や内部の情報、どの項目が悪いかは入れません**。
- BFF が自分で作るエラー（`ORIGIN_NOT_ALLOWED`、`AUTH_NOT_CONFIGURED`、許可外の `NOT_FOUND` など）は `{"error":{"code":"…"}}` だけのことがあります。

### 2.4 状態コードの使い分け

| コード | いつ | 例 |
|---|---|---|
| 200 / 201 / 204 | 成功。作成は 201、本文なしの削除は 204 | 交流の記録 201、学びの記録の削除 204 |
| 400 | 要求の意味が通らない（形は正しい） | `INVALID_INTERACTION`、`INVALID_CURSOR`、`<P>_ROLE_REQUIRED`、`<P>_ROLE_INVALID`、`TSTE_ACTOR_REQUIRED` |
| 401 | 本人が分からない | `AUTHENTICATION_REQUIRED`（トークン不合格、本番の Network 本体）、`<P>_AUTH_NOT_CONFIGURED`、`<P>_IDENTITY_REQUIRED`、`INVALID_DEVELOPMENT_PERSONA` |
| 403 | **ロールとしてその操作が許されていない** | `TSTE_FORBIDDEN`、`DFI_FORBIDDEN`、`TCI_FORBIDDEN`、`JOURNAL_FORBIDDEN`、`GROWTH_FORBIDDEN`、`<P>_ROLE_NOT_GRANTED`、DFI で依頼者でない人が依頼者の操作をしたとき `DFI_ACTOR_NOT_PERMITTED` |
| 404 | **無い、または見えない**（区別しない） | 他人の記録・所属していない案件・閉じた依頼は「無い」と同じ 404。`TCI_NOT_FOUND`、`DFI_REQUEST_NOT_FOUND`、`JOURNAL_NOT_FOUND`、`TSTE_OFFER_NOT_FOUND` |
| 409 | いまの状態とぶつかる | `IDEMPOTENCY_CONFLICT`（同じ要求 ID で中身が違う）、`JOURNAL_LIMIT_REACHED`（500 件）、`TCI_ONBOARDING_LIMIT`（10 件）、DFI の状態遷移の違反（`DFI_<理由>`） |
| 422 | 要求の形が違う | `INVALID_REQUEST`（型・長さ・未知の項目）、`TSTE_INVALID_REQUEST`、`TSTE_DECISION_BLOCKED`、`DFI_INVALID_REQUEST` |
| 500 | 想定外 | `INTERNAL_ERROR`（ログに要求 ID とスタック。応答には出さない） |
| 502 | BFF が API に届かない | `NETWORK_UNAVAILABLE` |

決まりごと:

- **見えないものは 404 にする**。存在するかどうかを拒否の応答から推測させません。認可はデータを探す前に行います。
- **403 はロールの権限表で決まるときだけ**に使います（所属・持ち主の違いは 404）。
- 文脈の API は、許可・拒否のどちらでも**監査を 1 件書いてから**応答します。

### 2.5 冪等性

| 口 | 鍵 | 動き |
|---|---|---|
| `POST /api/v1/interactions` | 本人 × `clientRequestId`（UUID） | 初回 201。同じ鍵・同じ中身は 200 と `replayed: true`。同じ鍵で中身が違えば 409 `IDEMPOTENCY_CONFLICT` |
| `POST /api/v1/me/recommendations/feedback` | 本人 × `clientRequestId` | 同上 |
| `PUT` の各口（TSTE の希望・申し出・Role Card、TCI の反応・設定・30 日計画、Journal の記録、Growth のプロフィール） | パスの ID と本人 | 置き換え（upsert）なので、同じ要求を繰り返しても結果は同じ |

注: 冪等の 2 つは「探してから書く」作りなので、同じ鍵の同時要求は片方が 500 になりえます（[01 詳細設計](../detailed-design/01_backend_core.md) 12 章 #22）。

### 2.6 件数とページ送り

| 口 | 方法 |
|---|---|
| `GET /api/v1/people/search` | `limit`（1〜50、既定 20）と、中身の見えない `cursor`（検索条件に結び付く。不正なら 400 `INVALID_CURSOR`） |
| `GET /api/v1/me/recommendations` | `limit`（種類ごとに 1〜6、既定 3） |
| 各文脈の `GET …/audit` | `limit`（1〜200、既定 100）、新しい順 |
| `GET /api/v1/tste/me/activity` | `limit`（1〜100、既定 50） |
| そのほか | ページ送りなし。上限つきで一度に返す（例: 学びの記録は最大 500 件、グラフは可視 80 人まで、展開は 1 回 8 人まで） |

### 2.7 要求 ID

- API はすべての応答のヘッダー `X-Request-ID` に `req_<32 桁の 16 進>` を入れ、エラーの本文の `requestId` にも同じ値を入れます。
- 問い合わせのときは、この ID で API のログを探します。
- 注: BFF は API の応答ヘッダーを引き継がないので、ブラウザにはヘッダーの `X-Request-ID` が届きません（本文の `requestId` は届きます）。

### 2.8 CORS と Origin の確認

| 項目 | 決まり |
|---|---|
| API の CORS | 許すオリジンは `NETWORK_COMPASS_CORS_ORIGINS`（既定 `http://localhost:3000`）。メソッドは `GET`・`POST`・`OPTIONS`、ヘッダーは `Accept`・`Content-Type`・`X-Network-Compass-Persona` |
| BFF の Origin の確認 | `GET`・`HEAD`・`OPTIONS` 以外の要求は、`Origin` ヘッダーが「要求 URL のオリジン」か `NETWORK_COMPASS_ALLOWED_ORIGINS` に**完全一致**しなければ 403 `ORIGIN_NOT_ALLOWED`。`Origin` がない要求も拒否 |

注: API の CORS は PUT・PATCH・DELETE と `Authorization`・`X-<文脈>-Role` を許していません。BFF 経由では影響しませんが、ブラウザから API を直接呼ぶと止まります。

### 2.9 本人の伝え方

本人の決め方は、Network 本体と文脈で**系統が違います**。

| 対象 | 開発・試験（demo） | 本番（OIDC） |
|---|---|---|
| Network 本体（`/api/v1/me/**`、`/people/**`、`/interactions` など） | ヘッダー `X-Network-Compass-Persona`（合成の外部 ID、例 `P001`）。なければ設定の既定（コードは `A001`、Compose は `P001`）。BFF はこのヘッダーを送らないので、画面からは常に既定の人になる | **口がない**。本番では常に 401 `AUTHENTICATION_REQUIRED`（SSO の実装待ち） |
| TSTE・DFI・TCI・Journal・Growth | ヘッダー `X-<文脈>-Role`（ロール）と `X-<文脈>-Actor`（操作者 ID）をそのまま信じる。TSTE だけはロールがなければ `pl`、操作者がなくても通す | BFF が Cookie `nc_session` のトークンを `Authorization: Bearer` で送る。API が署名・発行者・宛先・期限を確かめ、`sub` を仮名 `u-<32 桁>` に変える。ロールは IdP のグループを対応表（`NETWORK_COMPASS_<文脈>_ROLE_MAP`）で引く。複数あれば `X-<文脈>-Role` で選ぶ。`X-<文脈>-Actor` は使わない |
| 本番で demo | API は起動しない（設定で拒否）。BFF は 401 `AUTH_NOT_CONFIGURED` | — |
| 本番で方式が未設定 | — | 401 `<P>_AUTH_NOT_CONFIGURED` |

ロールの種類:

| 文脈 | ロール |
|---|---|
| TSTE | `pl`、`staffing`、`member`、`tno_hr`、`admin` |
| DFI | `member`、`pl`、`peer_reviewer`、`sponsor`、`admin` |
| TCI・Journal・Growth | `member`、`admin` |

`admin` はどの文脈でも**監査を読むだけ**で、業務データ・本人の記録には触れません（403）。

### 2.10 要求の流れ（文脈の書き込みの例）

学びの記録を書く要求（`POST /api/journal/me/entries`）を例に、共通規約がどの順に効くかを示します。ほかの文脈も同じ順です。

```mermaid
sequenceDiagram
  autonumber
  participant B as ブラウザ
  participant W as BFF
  participant A as API
  participant D as DB

  B->>W: POST /api/journal/me/entries<br/>Origin, Cookie nc_session（OIDC）または X-Journal-Role/Actor（demo）
  W->>W: 許可リスト（経路とメソッド）→ 外れたら 404
  W->>W: Origin の確認 → 外れたら 403 ORIGIN_NOT_ALLOWED
  W->>W: 本人のヘッダーを組む（本番で demo なら 401 AUTH_NOT_CONFIGURED）
  W->>A: POST /api/v1/journal/me/entries<br/>Authorization: Bearer … / x-journal-role（demo は x-journal-actor も）
  A->>A: 方式の決定 → 本人の確認（401）→ ロールの選択（403・400）
  A->>A: 本文の検査（未知の項目・長さ → 422 INVALID_REQUEST）
  A->>D: 監査を 1 件書く（許可・拒否とも、先に）
  alt ロールに権限がない
    A-->>W: 403 JOURNAL_FORBIDDEN
  else 権限がある
    A->>D: 本人の ID で記録を書く（500 件を超えるなら 409）
    A-->>W: 201 記録（camelCase）、X-Request-ID
  end
  W-->>B: 同じ状態コードと本文（content-type: application/json）
```

Network 本体の口では、⑥ の代わりに開発用ペルソナで本人を決め（本番は 401）、監査は書きません。

---

## 3. API 一覧

表の見方:

- **利用者・ロール**: その口を呼べるロール。Network 本体は「本人」（ロールなし）。
- **書き込み**: 業務データ・本人の記録を書くか。文脈の口は、これとは別に**すべて監査を 1 件書きます**。
- **スイッチ**: 登録の条件となる環境変数（`NETWORK_COMPASS_` を省略）。「常時」は常に登録。
- パスは `/api/v1` を省いて書きます（`/health` を除く）。

### 3.1 Network 本体（28 本、すべて常時）

| # | メソッド | パス | 概要 | 利用者・ロール | 書き込み |
|---|---|---|---|---|---|
| 1 | GET | `/health` | 死活の確認（DB は見ない） | だれでも（監視・Compose） | なし |
| 2 | GET | `/me` | 本人の基本情報 | 本人 | なし |
| 3 | GET | `/me/network-gaps` | 本人のつながりの偏り（ギャップ） | 本人 | なし |
| 4 | GET | `/me/insights` | 本人向けの気づき | 本人 | なし |
| 5 | GET | `/me/skills` | 本人が宣言したスキルの一覧 | 本人 | なし |
| 6 | POST | `/me/skills` | スキルを宣言する（既定は非公開） | 本人 | あり |
| 7 | PATCH | `/me/skills/{skill_id}` | スキルの公開・非公開を切り替える | 本人 | あり |
| 8 | DELETE | `/me/skills/{skill_id}` | スキルの宣言を外す | 本人 | あり |
| 9 | GET | `/me/profile-views` | 自分の人物詳細を見た人（双方が同意した分、直近 30 日・50 件） | 本人 | なし |
| 10 | GET | `/me/profile-view-sharing` | 閲覧共有の同意の状態 | 本人 | なし |
| 11 | PUT | `/me/profile-view-sharing` | 閲覧共有に同意する・外す（外すと本人の閲覧記録を消す） | 本人 | あり |
| 12 | POST | `/me/collaboration-outcomes` | 協働の成果を記録する | 本人 | あり |
| 13 | GET | `/me/network` | 本人中心のグラフ（1-hop 24 人・2-hop 12 人まで） | 本人 | なし |
| 14 | POST | `/me/network/expand` | 選んだ人の周りを広げる（1 回 8 人まで、可視 80 人まで） | 本人 | なし |
| 15 | GET | `/people/locations` | 勤務地の一覧（検索の絞り込み用） | 本人 | なし |
| 16 | GET | `/people/me` | 本人の人物情報（#2 と同じ内容） | 本人 | なし |
| 17 | GET | `/people/search` | 人を探す（名前・組織・コミュニティ・活動・スキル。カーソル送り） | 本人 | なし |
| 18 | GET | `/people/{personId}` | 人物詳細（本人から見たつながり・共通の文脈・事実の時系列） | 本人 | 条件つき（双方同意のとき閲覧を記録） |
| 19 | POST | `/interactions` | 交流を記録する（冪等） | 本人 | あり（交流・関係の再計算・測定の窓） |
| 20 | GET | `/me/recommendations` | 再会・発見の推薦（`type=investment` で投資の推薦） | 本人 | 条件つき（測定の窓） |
| 21 | POST | `/me/recommendations/feedback` | 推薦への反応を記録する（冪等） | 本人 | あり |
| 22 | GET | `/me/home-feed` | ホームの提案 | 本人 | なし |
| 23 | GET | `/me/network-health` | 本人のつながりの状態の内訳 | 本人 | なし |
| 24 | GET | `/me/network-ramp` | 新しく入った人の段階と次の一歩 | 本人 | なし |
| 25 | GET | `/scout/search` | あるスキルを公開している人を探す | 本人 | なし |
| 26 | GET | `/skills` | スキルの辞書 | 本人 | なし |
| 27 | GET | `/me/action-outcomes` | 価値台帳（本人の協働の成果のまとめ） | 本人 | なし |
| 28 | GET | `/me/business-networking-candidates` | あるスキル領域で紹介してもらえそうな人 | 本人 | なし |

本番ではこの 27 本（`/health` を除く）が常に 401 です（2.9 節）。

### 3.2 TSTE（チーム設計、30 本）

| # | メソッド | パス | 概要 | 利用者・ロール | 書き込み | スイッチ |
|---|---|---|---|---|---|---|
| 1 | GET | `/tste/datasets` | データセットの一覧 | 全ロール | なし | 常時 |
| 2 | GET | `/tste/datasets/{dataset_id}/overview` | 案件の概要（本人の申告と Role Card を反映） | pl・staffing・tno_hr | なし | 常時 |
| 3 | GET | `/tste/datasets/{dataset_id}/kpi` | 案件の指標 | pl・staffing・tno_hr | なし | 常時 |
| 4 | PUT | `/tste/datasets/{dataset_id}/roles/{role_id}` | Role Card を編集する | pl・staffing | あり | 常時 |
| 5 | GET | `/tste/datasets/{dataset_id}/export` | データセットを書き出す（`json`・`roles_csv`・`evidence_csv`） | pl・staffing | なし | 常時 |
| 6 | POST | `/tste/datasets/{dataset_id}/scenarios` | シナリオを作る（入力の写し・版・シードを保存） | pl・staffing | あり | 常時（S4〜S6 は `TSTE_V3_SCENARIOS`） |
| 7 | GET | `/tste/scenarios/{run_id}` | 保存したシナリオの実行を読む | pl・staffing | なし | 常時 |
| 8 | POST | `/tste/scenarios/{run_id}/recompute` | 変更を入れて再計算する（新しい実行として保存） | pl・staffing | あり | 常時 |
| 9 | POST | `/tste/scenarios/{run_id}/evaluate-team` | 手で直したチームを評価する（保存しない） | pl・staffing | なし | 常時 |
| 10 | GET | `/tste/scenarios/{run_id}/capacity` | 週ごとの需要と許された時間（Role ごと。人ごとは出さない） | pl・staffing | なし | 常時 |
| 11 | GET | `/tste/scenarios/{run_id}/decisions` | 決定の一覧 | pl・staffing | なし | 常時 |
| 12 | POST | `/tste/scenarios/{run_id}/decisions` | 決定を記録する（AI 案と違えば理由が必須） | pl・staffing | あり | 常時 |
| 13 | POST | `/tste/decisions/{decision_id}/confirmations` | 決定を確認・辞退する（自分の枠だけ） | pl・staffing・member | あり | 常時 |
| 14 | GET | `/tste/audit` | 監査の一覧 | admin | なし | 常時 |
| 15 | GET | `/tste/me/profile` | 自分の申告の一覧 | member | なし | 常時 |
| 16 | PUT | `/tste/me/preferences` | 希望を公開・更新する | member | あり | 常時 |
| 17 | POST | `/tste/me/preferences/revoke` | 希望を撤回する | member | あり | 常時 |
| 18 | POST | `/tste/me/support-offers` | 支援の申し出をする | member | あり | 常時 |
| 19 | PUT | `/tste/me/support-offers/{offer_id}` | 申し出を直す | member | あり | 常時 |
| 20 | POST | `/tste/me/support-offers/{offer_id}/revoke` | 申し出を撤回する | member | あり | 常時 |
| 21 | GET | `/tste/me/support-requests` | 自分宛ての支援の依頼 | member | なし | 常時 |
| 22 | POST | `/tste/me/support-requests/{request_id}/answer` | 依頼を承諾・辞退する | member | あり | 常時 |
| 23 | GET | `/tste/me/decisions` | 自分が関わる決定 | member | なし | 常時 |
| 24 | GET | `/tste/me/activity` | 自分の操作の記録（監査のうち自分の分） | member | なし | 常時 |
| 25 | GET | `/tste/scenarios/{run_id}/support-requests` | その実行から送った支援の依頼 | pl・staffing | なし | 常時 |
| 26 | POST | `/tste/scenarios/{run_id}/support-requests` | 支援の申し出に依頼を送る | pl・staffing | あり | 常時 |
| 27 | POST | `/tste/scenarios/{run_id}/support-requests/{request_id}/withdraw` | 送った依頼を取り下げる（送った人だけ） | pl・staffing | あり | 常時 |
| 28 | GET | `/tste/capability-graph/diff` | 2 つのシナリオの能力の図の差 | pl・staffing | なし | `TSTE_CAPABILITY_GRAPH` |
| 29 | GET | `/tste/scenarios/{run_id}/capability-graph/complements` | 足りない能力の補い方の案 | pl・staffing | なし | `TSTE_CAPABILITY_GRAPH` |
| 30 | GET | `/tste/scenarios/{run_id}/capability-graph` | シナリオの能力の図 | pl・staffing | なし | `TSTE_CAPABILITY_GRAPH` |

- OIDC の `member` は、ログインの対応（`tste_identity_links`）でデータセット上の本人に結び付いているときだけ `me/**` を使えます（ないと 403 `TSTE_PERSON_NOT_LINKED`）。
- 「配置を確定する」口はありません（HC-T5）。決定は記録で、どのシステムにも書きません。

### 3.3 DFI（判断の流れ、20 本）

| # | メソッド | パス | 概要 | 利用者・ロール | 書き込み | スイッチ |
|---|---|---|---|---|---|---|
| 1 | POST | `/dfi/requests` | 判断の依頼を作る（下書き） | member・pl・peer_reviewer・sponsor | あり | `DFI` |
| 2 | GET | `/dfi/requests` | 自分に見える依頼の一覧（受信箱） | member・pl・peer_reviewer・sponsor | なし | `DFI` |
| 3 | GET | `/dfi/tasks` | 案件の作業と「今できるか」 | member・pl・peer_reviewer・sponsor | なし | `DFI` |
| 4 | POST | `/dfi/tasks/{task_id}/plan` | 作業の依存・権限の段階・期限を宣言する | pl | あり | `DFI` |
| 5 | POST | `/dfi/tasks/{task_id}/plan/clear` | 作業の計画を消す | pl | あり | `DFI` |
| 6 | GET | `/dfi/sources` | 根拠に使える出典の目録 | member・pl・peer_reviewer・sponsor | なし | `DFI` |
| 7 | GET | `/dfi/requests/{request_id}` | 依頼を読む | member・pl・peer_reviewer・sponsor（依頼者本人か、開いている間の担当レビュアー） | なし | `DFI` |
| 8 | GET | `/dfi/requests/{request_id}/history` | 依頼の履歴 | 同上 | なし | `DFI` |
| 9 | POST | `/dfi/requests/{request_id}/submit` | 提出する | 依頼者本人 | あり | `DFI` |
| 10 | POST | `/dfi/requests/{request_id}/withdraw` | 取り下げる | 依頼者本人 | あり | `DFI` |
| 11 | POST | `/dfi/requests/{request_id}/cancel` | 取り消す | 依頼者本人 | あり | `DFI` |
| 12 | POST | `/dfi/requests/{request_id}/resubmit` | 直して出し直す | 依頼者本人 | あり | `DFI` |
| 13 | POST | `/dfi/requests/{request_id}/request-info` | 情報を求めて差し戻す | pl・peer_reviewer・sponsor（担当か委任） | あり | `DFI` |
| 14 | POST | `/dfi/requests/{request_id}/record-agreement` | 合意を記録する | 同上 | あり | `DFI` |
| 15 | POST | `/dfi/requests/{request_id}/record-decline` | 見送りを記録する | 同上 | あり | `DFI` |
| 16 | POST | `/dfi/requests/{request_id}/escalate` | 上の担当に上げるよう求める | member・pl・peer_reviewer・sponsor | あり | `DFI` |
| 17 | GET | `/dfi/policies` | 規則の写し（読み取りのみ） | member・pl・peer_reviewer・sponsor | なし | `DFI` |
| 18 | GET | `/dfi/delegations` | 委任の写し（読み取りのみ） | pl・peer_reviewer・sponsor | なし | `DFI` |
| 19 | GET | `/dfi/audit` | 監査の一覧 | admin | なし | `DFI` |
| 20 | GET | `/dfi/analytics` | 状態・段階ごとの件数（少数のセルは隠す） | pl・sponsor | なし | `DFI` かつ `DFI_ANALYTICS` |

規則と委任を変える口はありません（読み取り専用の写し。ADR-021 S-3b）。

### 3.4 TCI（チーム文脈、17 本、スイッチ `TCI`）

| # | メソッド | パス | 概要 | 利用者・ロール | 書き込み |
|---|---|---|---|---|---|
| 1 | GET | `/tci/me/assets` | 自分の案件で再利用できる資産（情報だけ、ファイルなし） | member | なし |
| 2 | GET | `/tci/me/projects` | 自分が所属する案件 | member | なし |
| 3 | GET | `/tci/projects/{project_id}/brief` | 案件のキャッチアップ | member（所属のみ） | なし |
| 4 | GET | `/tci/projects/{project_id}/recommendations` | 案件で見ておくとよいもの | member（所属のみ） | なし |
| 5 | GET | `/tci/recommendations/{recommendation_id}/explanation` | おすすめの理由 | member（自分に出るものだけ） | なし |
| 6 | GET | `/tci/projects/{project_id}/feedback` | 自分が付けた反応 | member（所属のみ） | なし |
| 7 | PUT | `/tci/recommendations/{recommendation_id}/feedback` | 反応を付ける | member | あり |
| 8 | DELETE | `/tci/recommendations/{recommendation_id}/feedback` | 反応を取り下げる | member | あり |
| 9 | DELETE | `/tci/me/feedback` | 反応を全部取り下げる | member | あり |
| 10 | GET | `/tci/me/settings` | 表示の設定 | member | なし |
| 11 | PUT | `/tci/me/settings` | 表示の設定を保存する | member | あり |
| 12 | GET | `/tci/audit` | 監査の一覧 | admin | なし |
| 13 | GET | `/tci/projects/{project_id}/onboarding` | 30 日計画 | member（所属のみ） | なし |
| 14 | PUT | `/tci/projects/{project_id}/onboarding/items/{item_id}` | 計画の項目に印を付ける・外す | member（所属のみ） | あり |
| 15 | PUT | `/tci/projects/{project_id}/onboarding/own-items/{item_id}` | 自分の項目を保存する（1 案件 10 件まで） | member（所属のみ） | あり |
| 16 | DELETE | `/tci/projects/{project_id}/onboarding/own-items/{item_id}` | 自分の項目を消す | member（所属のみ） | あり |
| 17 | DELETE | `/tci/projects/{project_id}/onboarding` | 30 日計画をリセットする | member（所属のみ） | あり |

### 3.5 Learning Journal（7 本、スイッチ `JOURNAL`）

| # | メソッド | パス | 概要 | 利用者・ロール | 書き込み |
|---|---|---|---|---|---|
| 1 | GET | `/journal/me/entries` | 自分の記録の一覧（最大 500 件） | member | なし |
| 2 | POST | `/journal/me/entries` | 記録を書く | member | あり |
| 3 | PUT | `/journal/me/entries/{entry_id}` | 記録を直す（全部置き換え） | member | あり |
| 4 | DELETE | `/journal/me/entries/{entry_id}` | 記録を 1 件消す | member | あり |
| 5 | DELETE | `/journal/me/entries` | 記録を全部消す | member | あり |
| 6 | GET | `/journal/me/export` | 記録を全部書き出す（`journal-export-v1`） | member | なし |
| 7 | GET | `/journal/audit` | 監査の一覧（操作のコード語だけ） | admin | なし |

### 3.6 Growth Studio（5 本、スイッチ `GROWTH`）

| # | メソッド | パス | 概要 | 利用者・ロール | 書き込み |
|---|---|---|---|---|---|
| 1 | GET | `/growth/me/profile` | 自分のプロフィール | member | なし |
| 2 | PUT | `/growth/me/profile` | プロフィールを保存する | member | あり |
| 3 | DELETE | `/growth/me/profile` | プロフィールを消す | member | あり |
| 4 | GET | `/growth/me/export` | 書き出す（`growth-export-v1`） | member | なし |
| 5 | GET | `/growth/audit` | 監査の一覧 | admin | なし |

### 3.7 数のまとめ

| 文脈 | 本数 | うち書き込み | スイッチ | OpenAPI の成果物に |
|---|---|---|---|---|
| Network 本体 | 28（`/health` を含む） | 9（条件つき 2 を含む） | 常時 | ある |
| TSTE | 30 | 13 | 常時（3 本は `TSTE_CAPABILITY_GRAPH`） | 27 本ある・3 本ない |
| DFI | 20 | 11 | `DFI`（1 本は `DFI_ANALYTICS` も） | ない |
| TCI | 17 | 8 | `TCI` | ない |
| Learning Journal | 7 | 4 | `JOURNAL` | ない |
| Growth Studio | 5 | 2 | `GROWTH` | ない |
| 合計 | **107** | **47** | | 55 ある・52 ない |

---

## 4. 中継（BFF）一覧

### 4.1 決まりごと

- BFF の口は `apps/web/app/api/**/route.ts` の **59 本**です。ブラウザに見えるのはこれだけです。
- 転送は 1 つの関数（`proxyNetworkCompassApi`）に集め、API の状態コードと本文をそのまま返します。ヘッダーは `content-type: application/json` だけにします。API に届かないときは 502 `NETWORK_UNAVAILABLE`。
- 状態を変える要求（GET・HEAD・OPTIONS 以外）は、すべて Origin を確かめます（2.8 節）。
- **許可リストの規則**: 文脈の口は、明示した経路（とメソッド）だけを通し、それ以外は 404 `{"error":{"code":"NOT_FOUND"}}` を返します。API に口があっても、BFF の許可リストになければ画面からは呼べません。
- Network 本体の口は、本人を示すヘッダーを API に送りません（2.9 節）。文脈の口は、方式に応じて本人のヘッダー（demo のロールと操作者、または OIDC の Bearer）を付けます。
- キャッシュはしません（`force-dynamic`、`no-store`）。

### 4.2 文脈ごとのまとめ

| 文脈 | BFF の口 | 転送のしかた | 許可リスト・入力の検査 |
|---|---|---|---|
| Network 本体 | 25 本（`/api/network`、`/api/people/[personId]`、`/api/interactions` など。`/health` 以外の 27 本すべてに対応する口があり、同じパスのメソッドは 1 本にまとめる） | GET はそのまま、書き込み 7 種（交流、協働の成果、スキルの追加・切替・削除、閲覧共有、展開、推薦への反応）は Origin を確かめて本文をそのまま | 人の検索はクエリを `q, limit, cursor, organizationId, communityId, activityId, skillId` に限る。推薦の `limit` は 1〜6 のときだけ付ける。`/api/recommendations/investment` は `type=investment` を付ける |
| TSTE | 17 本（専用 15 本、`features`、catch-all） | すべて本人のヘッダーつき | catch-all はパスだけで判定（`me/**`、支援の依頼、Role Card）。書き出しは `format` を 3 種に限り、ファイル名のヘッダーを引き継ぐ。監査の `limit` は検査しない |
| DFI | 2 本（catch-all、`features`） | 本人のヘッダーつき | catch-all がメソッドと経路を両方見る（依頼・作業・出典・規則・委任・分析・監査） |
| TCI | 3 本（catch-all、`audit`、`features`） | 本人のヘッダーつき | catch-all がメソッドと経路を見る。自分の項目の ID は `own-<16 桁>` に限る。監査の `limit` は 1〜200 |
| Learning Journal | 3 本（catch-all、`audit`、`features`） | 本人のヘッダーつき | 記録の ID は `jr-<16 桁>` に限る。監査の `limit` は 1〜200 |
| Growth Studio | 3 本（catch-all、`audit`、`features`） | 本人のヘッダーつき | `me/profile`（GET・PUT・DELETE）と `me/export` だけ。監査の `limit` は 1〜200 |
| セッション | 4 本（`/api/session/login`・`callback`・`status`・`logout`） | API を呼ばない | ログインの設定がなければ `login`・`callback` は 404 `LOGIN_NOT_CONFIGURED` |
| 開発用の診断 | 2 本（`/api/debug-js`、`/script`） | API を呼ばない | 本番（`NODE_ENV=production`）では 404 |
| 合計 | **59 本** | | |

### 4.3 機能のスイッチの口（`features`）

画面は、この口で「その文脈を出すか」を決めます。**API には問い合わせず、Web サーバーの環境変数だけを読みます**。API と Web の両方に同じスイッチを設定する運用です。

| BFF の口 | 応答 | 読む環境変数 |
|---|---|---|
| `GET /api/tste/features` | `{ capabilityGraph, v3Scenarios }` | `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`、`NETWORK_COMPASS_TSTE_V3_SCENARIOS` |
| `GET /api/dfi/features` | `{ dfi, analytics }` | `NETWORK_COMPASS_DFI`、`NETWORK_COMPASS_DFI_ANALYTICS` |
| `GET /api/tci/features` | `{ tci }` | `NETWORK_COMPASS_TCI` |
| `GET /api/journal/features` | `{ journal }` | `NETWORK_COMPASS_JOURNAL` |
| `GET /api/growth/features` | `{ growth }` | `NETWORK_COMPASS_GROWTH` |

値は `1`・`true`・`yes`・`on`（大小・前後の空白を無視）のどれかなら真です（API と同じ読み方）。

### 4.4 BFF が自分で返すエラー

| 状況 | 応答 |
|---|---|
| Origin が合わない | 403 `ORIGIN_NOT_ALLOWED` |
| 本番で文脈の方式が demo | 401 `AUTH_NOT_CONFIGURED` |
| 許可リストの外 | 404 `NOT_FOUND` |
| 監査の `limit` が範囲外（TCI・Journal・Growth） | 400 `INVALID_LIMIT` |
| TSTE の書き出しの `format` が範囲外 | 400 `TSTE_EXPORT_FORMAT_INVALID` |
| ログインの設定がない | 404 `LOGIN_NOT_CONFIGURED` |
| API に届かない | 502 `NETWORK_UNAVAILABLE` |

各ルートの細部は [05 Web の基盤](../detailed-design/05_web_foundation.md) 3.3 節にあります。

---

## 5. 外部インターフェース

### 5.1 本人確認の提供者（IdP、OIDC）— 設計済み・未接続

いまつなぐ予定がある外部は、これだけです。**実装はありますが、どの IdP にもつないでいません**。Compose と開発環境は demo 方式で動きます。

| 項目 | 設計 |
|---|---|
| 方式 | OpenID Connect の認可コードフロー＋ PKCE（S256） |
| ログインの入口 | BFF の `GET /api/session/login?returnTo=<パス>` → IdP の認可 URL へ 302 |
| 戻り先 | BFF の `GET /api/session/callback`。`state` を定時間で比べ、サーバー側でコードをトークンに交換する（リダイレクトを追わない、5 秒、応答 16 KiB まで） |
| セッション | アクセストークンを httpOnly の Cookie `nc_session` に入れる（`SameSite=Lax`、本番は `Secure`、寿命は 60 秒〜8 時間）。ブラウザのスクリプトにはトークンを渡さない。リフレッシュトークンは扱わない |
| ログアウト | `POST /api/session/logout` で Cookie を消す。IdP での失効はしない |
| API 側の検査 | `Authorization: Bearer` の JWT を、IdP の JWKS（https の固定 URL、1 時間キャッシュ、鍵の回転は最短 60 秒で取り直す）で検証。許す署名方式は RS・PS・ES 系だけ（`none` と共有鍵の HS 系は不可）。`iss`・`aud`・`exp`・`nbf`・`iat`・`sub`・グループを確かめる |
| 本人の ID | IdP の `sub` は API の認証部品の外に出さず、HMAC で仮名 `u-<32 桁>` に変えて使う（鍵は `NETWORK_COMPASS_OIDC_PSEUDONYM_KEY`、32 バイト以上） |
| ロール | IdP のグループ → 文脈のロールの対応表を、文脈ごとに環境変数で持つ |
| 本番の閉じ方 | OIDC を設定したのに JWKS の URL がなければ API は起動しない。方式が未設定の文脈は 401 |

Web 側の設定（`NETWORK_COMPASS_OIDC_AUTHORIZE_URL`・`TOKEN_URL`・`CLIENT_ID`・`REDIRECT_URI`・`SCOPE`・`CLIENT_SECRET`）と API 側の設定（`ISSUER`・`AUDIENCE`・`JWKS_URL`・`ALGORITHMS`・`GROUPS_CLAIM`・`PSEUDONYM_KEY`・`<文脈>_ROLE_MAP`）の一覧は [02 詳細設計](../detailed-design/02_platform_and_data.md) 2 章にあります。

つなぐ前に決めること・直すこと（コードで確認した穴）:

| # | 内容 |
|---|---|
| 1 | Network 本体には OIDC の口がない。本番では本体の全部の口が 401 になる（認証の決定 DR-06 待ち） |
| 2 | Web のログインの入口は、TSTE か DFI が `oidc` のときだけ有効。TCI・Journal・Growth だけを `oidc` にするとログインできない |
| 3 | Web は `oidc` 以外の値をすべて demo とみなし、API は不正な値で起動しない。両方の `*_AUTH` を揃えて設定する必要がある |
| 4 | OIDC の TSTE の `member` は、決定の確認で自分の枠と照合できない可能性が高い（[03 詳細設計](../detailed-design/03_tste_backend.md) 13 章 #1） |
| 5 | ログインの対応表の保存期間・管理者が未決（ADR-016 の DR-06c） |

### 5.2 つながないもの

次のものとは、いまもこれからも（別の承認なしには）つなぎません。

| 相手 | つながない理由・根拠 |
|---|---|
| メール（送信・受信・本文） | 本文を取り込まない（プライバシー不変条件）。DFI の境界試験が `smtplib` などを禁止 |
| Teams（チャット・会議・通知・Webhook） | 本文・文字起こしを取り込まない。DFI の境界試験が `teams`・`webhook`・`power_automate` を禁止 |
| Outlook・カレンダー | 同上（`outlook` を禁止） |
| 人事・評価・配置のシステム | HC-R3（評価への流用の遮断）、HC-T5（配置を確定しない、書き込みの道を作らない） |
| タスク管理（実際の作業の状態） | DFI の作業の計画は PL の宣言だけ。取り込みは別の承認（ADR-021 S-2c） |
| 組織の権限の正本 | DFI の規則・委任は読み取り専用の写しを持つだけ。取り込みの方法は未決（S-3b） |
| 位置情報・Bluetooth・音声 | プライバシー不変条件 |
| 外部の AI・LLM | TSTE の説明文は決まった規則で作る。LLM の説明は承認されていない（AGENTS.md） |
| 分析・広告の外部サービス | Web は `NEXT_TELEMETRY_DISABLED=1`。外部への送信の口はない |

外へ出ていく通信は、IdP（ログインのときの BFF、鍵を取るときの API）だけです。

---

## 6. 運用インターフェース

運用者が使う口は、**API ではなくオフラインのコマンド**です。いずれも `services/api` で `python -m app.commands.<名前>` として実行します（Docker では `docker compose exec api …`）。

共通の作法（書き込むコマンド）:

- 既定は予行（何も変えない）。`--commit` のときだけ書く。`--commit` には実行者 `--operator <ID>` が必須。
- 1 回の実行は 1 トランザクション。失敗したら何も変えない。
- 終了コードは 0 成功・1 使い方の誤り・2 拒否。
- 画面や出力に、個人の識別子・仮名を出さない（件数・行番号・コードだけ）。
- 識別子を含む入力ファイルは、リポジトリの外に置く（中にあると拒否）。2 MiB まで、UTF-8。

| コマンド | 目的 | 書き込み | 実行する人 |
|---|---|---|---|
| `demo_reset [--family demo\|edge_cases\|accenture] [--seed N]` | 合成データを入れ直し、関係を作り直す（Network の事実 15 表と関係だけ。文脈の表には触れない） | あり（予行なし。実行すると必ず置き換える） | 開発者・デモの準備をする人・CI |
| `export_openapi [--output PATH] [--check]` | OpenAPI の成果物を書く・差を確かめる | ファイルだけ | 開発者・CI |
| `projection_review [--source-system synthetic] [--external-id P001]` | グラフ投影の審査用の JSON を出す（件数の上限・第三者の値がないこと） | なし | 開発者・CI |
| `journal_retention purge [--days N] [--commit --operator ID]` | 古い学びの記録を消す（既定 365 日、仮置き） | あり | 運用者 |
| `growth_retention purge [--days N] [--commit --operator ID]` | 古い成長のプロフィールを消す（既定 365 日、仮置き） | あり | 運用者 |
| `tci_feedback_retention purge [--days N] [--commit --operator ID]` | 古い TCI の反応を消す（既定 90 日、仮置き） | あり | 運用者 |
| `dfi_policy_copy check FILE` | DFI の規則・委任の写しのファイルを検査する（反映は環境変数を設定して API を再起動） | なし | 規則の写しを管理する人 |
| `ira_measurement register\|revoke\|status\|close\|report\|purge` | 推薦の効果測定: 参加者の登録・取り下げ、状態、窓の締め切り、報告（10 人未満は隠す）、PoV の終わりの削除 | あり（status・report を除く） | PoV の運用者 |
| `tste_identity_links apply\|revoke\|list` | ログイン（IdP の `sub`）と TSTE の人を結ぶ・外す・数える | あり（list を除く） | データの持ち主 |

そのほかの運用の口:

| 口 | 目的 | 実行する人 |
|---|---|---|
| `alembic upgrade head` / `alembic downgrade <版>` / `alembic current` | DB の形を上げる・戻す・確かめる（[04 データ設計](04_data.md) 6 章） | 運用者・CI |
| `python -m app.infrastructure.database` | DB に接続できるかを確かめる（`SELECT 1`） | 運用者・CI |
| `python -m network_compass_synthetic --family demo\|edge_cases --output DIR` | 合成データをファイルに出して検査する（DB には入れない） | 開発者・CI |
| `GET /health` | API の死活（DB は見ない。Compose のヘルスチェックが使う） | 監視 |
| 各文脈の `GET /api/v1/<文脈>/audit` | 監査を読む（`admin` ロール） | 監査の担当 |

各コマンドの引数・出力・エラーは [02 詳細設計](../detailed-design/02_platform_and_data.md) 8 章にあります。

注:

- `/health` は DB を見ないので、DB が落ちていても正常と答えます。
- 保持期間による削除は自動では走りません。定期実行の仕組み（いつ・誰が）は未決です。
