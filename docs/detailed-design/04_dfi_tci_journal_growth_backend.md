# 04 DFI・TCI・Learning Journal・Growth Studio バックエンド詳細設計

この章は、コードから逆に起こした詳細設計です。正しいのはコードで、ドキュメント（ADR・仕様書）に書かれた「あるべき姿」ではありません。
出典は `services/api/` からの相対パスで `path:line` と書きます。値・制限・列挙値・エラーコードはコードにある実際の値です。読み取れないことは「要確認」と書きます。

対象の 4 つの境界づけられたコンテキスト（bounded context）:

| 部 | コンテキスト | パッケージ | ルート | 永続化 | 有効化フラグ |
|---|---|---|---|---|---|
| 第1部 | DFI（Decision Flow Intelligence。判断依頼） | `app/dfi/**` | `app/api/routes/dfi.py` | `app/infrastructure/persistence/dfi.py` | `NETWORK_COMPASS_DFI`（分析は追加で `NETWORK_COMPASS_DFI_ANALYTICS`） |
| 第2部 | TCI（Team Context Intelligence。案件の文脈） | `app/tci/**` | `app/api/routes/tci.py` | `app/infrastructure/persistence/tci.py` | `NETWORK_COMPASS_TCI` |
| 第3部 | Learning Journal | `app/journal/**` | `app/api/routes/journal.py` | `app/infrastructure/persistence/journal.py` | `NETWORK_COMPASS_JOURNAL` |
| 第4部 | Growth Studio | `app/growth/**` | `app/api/routes/growth.py` | `app/infrastructure/persistence/growth.py` | `NETWORK_COMPASS_GROWTH` |

## 第0部 4 つに共通すること

### 0.1 ルーターの登録

`create_app` は、フラグが立っているときだけルーターを `/api/v1` の下に登録します（`app/main.py:214-225`）。フラグが無いときは、ルートそのものが存在しません（404 `NOT_FOUND`、`app/main.py:179-195` の共通ハンドラ）。

- フラグの値は `"1" / "true" / "yes" / "on"`（前後の空白を除き小文字にして比較）のどれかなら真（`app/settings.py:195-206`）。
- DFI は登録の直前に、方針（ポリシー）の写しを読み込みます: `application.state.dfi_policy_copy = policy_copy_for(settings.dfi_policy_file)`（`app/main.py:216`）。読めない・検証に失敗したファイルは例外になり、API が起動しません。
- DFI の分析ルーター（`analytics_router`）は、`dfi` と `dfi_analytics` の両方が真のときだけ登録されます（`app/main.py:218-219`）。

### 0.2 認証モード（demo / oidc）

4 つとも同じ形の `get_gate` 依存関数を持ちます（DFI: `app/api/routes/dfi.py:64-111`、TCI: `app/api/routes/tci.py:43-90`、Journal: `app/api/routes/journal.py:37-84`、Growth: `app/api/routes/growth.py:31-78`）。

1. `effective_auth_mode(settings, settings.<ctx>_auth)`（`app/auth/modes.py:6-10`）でモードを決める。
   - 設定値（`NETWORK_COMPASS_<CTX>_AUTH`、`demo` か `oidc`）があればそれ。
   - 無ければ、`environment` が `production` なら `None`、それ以外なら `"demo"`。
   - `production` で `demo` を設定すると、`ApiSettings.__post_init__` が起動時に例外を出す（`app/settings.py:137-147`）。
   - `production` で `oidc` を設定し、署名検証器（`NETWORK_COMPASS_OIDC_JWKS_URL`）が無いと `create_app` が `RuntimeError`（`app/main.py:80-95`）。
2. モードが `None` → 401 `<PREFIX>_AUTH_NOT_CONFIGURED`。
3. `oidc` のとき:
   - `authenticate(request, prefix=...)`（`app/api/auth_gate.py:17-32`）。認証器が無ければ 401 `<PREFIX>_AUTH_NOT_CONFIGURED`、トークンが通らなければ 401 `AUTHENTICATION_REQUIRED`。
   - `pick_role(identity, dict(settings.<ctx>_role_map), role_header, prefix=...)`（`app/api/auth_gate.py:35-52`）。ロールの対応表は `NETWORK_COMPASS_<CTX>_ROLE_MAP`（`group=role,group=role` 形式、`app/settings.py:66-75`）。付与されたロールが無い／ヘッダーで頼んだロールが付与されていない → 403 `<PREFIX>_ROLE_NOT_GRANTED`。付与が複数でヘッダーが無い → 400 `<PREFIX>_ROLE_REQUIRED`。
   - `Actor(role=<Ctx>Role(granted), actor_id=identity.subject)` を作る。ロール名が列挙に無い、または subject が ActorId の正規表現に合わない → 403 `<PREFIX>_ROLE_NOT_GRANTED`（文言 "That role is not available."）。
4. `demo` のとき:
   - ロールのヘッダーと actor のヘッダーのどちらかが無い／空 → 401 `<PREFIX>_IDENTITY_REQUIRED`。
   - `Actor(...)` の検証失敗（未知のロール、ActorId の正規表現 `^[A-Za-z0-9_.:@\-]{1,64}$` に合わない）→ 400 `<PREFIX>_ROLE_INVALID`。
   - ヘッダーの長さ上限はロール 16 文字、actor 64 文字（FastAPI の `Header(max_length=...)`）。超えると FastAPI の検証エラーになり、共通ハンドラで 422 `INVALID_REQUEST`（`app/main.py:167-177`）。

| コンテキスト | ロールヘッダー | actor ヘッダー | PREFIX |
|---|---|---|---|
| DFI | `X-DFI-Role` | `X-DFI-Actor` | `DFI` |
| TCI | `X-TCI-Role` | `X-TCI-Actor` | `TCI` |
| Journal | `X-Journal-Role` | `X-Journal-Actor` | `JOURNAL` |
| Growth | `X-Growth-Role` | `X-Growth-Actor` | `GROWTH` |

### 0.3 AccessGate（認可と監査を 1 か所で）

4 つとも `application/access.py` に同じ形の `AccessGate` を持ちます（DFI: `app/dfi/application/access.py:27-75`）。

- `require(action, *, target_id=None, detail=None)`: ロールの権限表を引き、**先に** 監査イベントを 1 件書き（許可なら `allowed`、拒否なら `denied`）、拒否なら `AccessDeniedError(action.value)` を投げる。
- `hidden(action, ...)`: ロールとしては許されるが、対象がその人のものではない／存在しないときに `denied` を 1 件書く（例外は投げない。呼び出し側が投げる）。DFI と TCI は `target_id` 必須・`detail="not_visible"` 既定、Journal と Growth は `target_id` なし・`detail="not_found"` 既定。
- `recent(limit)`: 監査ストアの新しい順 `limit` 件。
- 監査イベントの id: DFI `dfi-audit-{uuid4().hex}`、TCI `tci-audit-{...}`、Journal `journal-audit-{...}`、Growth `growth-audit-{...}`。時刻は `datetime.now(UTC)`。
- 監査ストアは 1 件ごとに `commit` する。つまり、後続の処理が失敗しても監査の行は残る。

監査イベントのモデルは 4 つとも同じ形です（DFI: `app/dfi/domain/governance.py:76-86`）。

| フィールド | 型・制約 | 意味 |
|---|---|---|
| `event_id` | Identifier（前後空白除去、1〜64 文字） | 上記の id |
| `occurred_at` | AwareDatetime | 記録時刻（UTC） |
| `actor_role` | ロール列挙 | 操作したロール |
| `actor_id` | ActorId `^[A-Za-z0-9_.:@\-]{1,64}$` | 操作した人（仮名 id） |
| `action` | アクション列挙 | 操作の種類 |
| `outcome` | `allowed` / `denied` | 結果 |
| `target_id` | Identifier または None | 対象（依頼 id・案件 id など） |
| `detail` | AuditDetail `^[A-Za-z0-9_:.\-]{1,80}$` または None | 固定のコード語だけ。自由記述は入らない |

### 0.4 モデルの共通設定

4 つとも、基底モデル（`DfiModel` / `TciModel` / `JournalModel` / `GrowthModel`）は `alias_generator=to_camel, extra="forbid", frozen=True, populate_by_name=True`（`app/dfi/domain/base.py:10-18` ほか）。

- 応答の JSON は camelCase（FastAPI の `response_model` は既定で alias を使う）。
- 要求の本文は camelCase でも snake_case でも受け付ける（`populate_by_name=True`）。知らないフィールドは拒否（`extra="forbid"`）→ 422 `INVALID_REQUEST`。
- `Identifier` = 前後空白除去・1〜64 文字、`Text` = 前後空白除去・1〜500 文字（DFI・TCI の `base.py:6-7`）。Journal・Growth は `Identifier` だけを持つ。

### 0.5 エラー応答の形

`ApiError(status_code, code, safe_message)`（`app/api/errors.py:1-6`）は共通ハンドラで次の形になります（`app/main.py:39-51`）。

```json
{ "error": { "code": "DFI_FORBIDDEN", "message": "...", "requestId": "..." } }
```

ヘッダー `X-Request-ID` にも同じ id が入ります。本文の検証失敗は 422 `INVALID_REQUEST`、未処理例外は 500 `INTERNAL_ERROR`。

---

# 第1部 DFI（Decision Flow Intelligence）

## 1.1 範囲と構成

判断を人に依頼し、その結果を「記録」するための機能です。どの結果も正式な承認ではありません（`app/dfi/domain/enums.py:13-14` の docstring、`DISCLAIMER` `app/dfi/application/views.py:12`）。データは合成データ（`data_class="synthetic"`）、モードは Shadow Mode（`mode="shadow"`）に固定されています（`app/dfi/domain/request.py:47-48`）。

### ファイルと責務

| ファイル | 層 | 責務 |
|---|---|---|
| `app/dfi/domain/base.py` | domain | `DfiModel`、`Identifier`、`Text` |
| `app/dfi/domain/enums.py` | domain | 段階（L1〜L4）、状態、リスクフラグ、分類状態、理由コード、イベント種別 |
| `app/dfi/domain/governance.py` | domain | ロール・アクション・権限表・監査イベント |
| `app/dfi/domain/policy.py` | domain | 方針の規則・規則集合・分類結果・`classify` |
| `app/dfi/domain/policy_copy.py` | domain | 方針と委任台帳の「写し」と出どころ |
| `app/dfi/domain/delegation.py` | domain | 委任と、その委任が今使えるかの判定 |
| `app/dfi/domain/request.py` | domain | 判断依頼、レビュアー、再提出の内容 |
| `app/dfi/domain/sources.py` | domain | 資料カタログと、ロールごとの読める範囲 |
| `app/dfi/domain/flow.py` | domain | 状態遷移表と、遷移の関数（提出・差し戻し・記録など） |
| `app/dfi/domain/work.py` | domain | タスク、作業の種類、続行可否、PL の計画、「今できるか」の判定 |
| `app/dfi/domain/analytics.py` | domain | 判断の種類ごとの集計と少数セルの秘匿 |
| `app/dfi/domain/fixtures.py` | domain | 合成の方針・資料・タスク・委任・写し |
| `app/dfi/application/access.py` | application | `AccessGate`（認可＋監査） |
| `app/dfi/application/service.py` | application | `JudgmentService`（見える範囲の決定と、各操作） |
| `app/dfi/application/views.py` | application | API の入出力モデル |
| `app/dfi/application/policy_views.py` | application | 方針と委任台帳の読み取り専用ビュー |
| `app/dfi/application/policy_copy_loader.py` | application | 方針の写しファイルの読み込みと検証 |
| `app/api/routes/dfi.py` | api | ルーター 2 本（`router`、`analytics_router`）、ID の確立、例外の翻訳 |
| `app/infrastructure/persistence/dfi.py` | infrastructure | SQLAlchemy のストア 4 つ |
| `app/infrastructure/persistence/models.py:638-685` | infrastructure | テーブル 4 つ |
| `app/commands/dfi_policy_copy.py` | command | 写しファイルの検査（変更はしない） |

### 層の図

```mermaid
flowchart TD
  R["api: routes/dfi.py<br/>get_gate / get_service / translated"] --> S["application: JudgmentService"]
  R --> PV["application: policy_views<br/>policy_view / delegation_list"]
  R --> L["application: policy_copy_loader"]
  S --> G["application: AccessGate"]
  S --> F["domain: flow (TRANSITIONS, submit, ...)"]
  S --> W["domain: work (classify_task, assess_readiness)"]
  S --> A["domain: analytics.summarize"]
  S --> SRC["domain: sources"]
  F --> P["domain: policy.classify"]
  F --> D["domain: delegation_applies"]
  G --> GOV["domain: governance (PERMISSIONS)"]
  S -. Protocol .-> ST["infrastructure: SqlAlchemyDfi*Store"]
  G -. Protocol .-> AU["infrastructure: SqlAlchemyDfiAuditStore"]
  ST --> DB[("dfi_requests / dfi_events / dfi_task_plans")]
  AU --> DB2[("dfi_audit_events")]
```

方針（`PolicySet`）、委任（`Delegation`）、資料カタログ（`SourceCatalog`）、タスク（`Task`）はデータベースではなくメモリ上の値です。方針と委任は起動時に読んだ写し（`app.state.dfi_policy_copy`）、資料とタスクは常に `fixtures.py` の合成データです（`app/api/routes/dfi.py:125-138`）。

## 1.2 権限

### ロール × アクション（`app/dfi/domain/governance.py:41-59`）

| アクション \ ロール | member | pl | peer_reviewer | sponsor | admin |
|---|---|---|---|---|---|
| `create_request` | ○ | ○ | ○ | ○ | × |
| `view_request` | ○ | ○ | ○ | ○ | × |
| `edit_own_request` | ○ | ○ | ○ | ○ | × |
| `view_policy` | ○ | ○ | ○ | ○ | × |
| `review_request` | × | ○ | ○ | ○ | × |
| `view_delegations` | × | ○ | ○ | ○ | × |
| `view_analysis` | × | ○ | × | ○ | × |
| `plan_task` | × | ○ | × | × | × |
| `view_audit` | × | × | × | × | ○ |

admin は監査の閲覧だけで、依頼そのものは見られません。

### エンドポイント × アクション

| エンドポイント | `require` するアクション | detail | target_id |
|---|---|---|---|
| `POST /dfi/requests` | `create_request` | なし | なし |
| `GET /dfi/requests` | `view_request` | `inbox` | なし |
| `GET /dfi/tasks` | `view_request` | `tasks` | なし |
| `POST /dfi/tasks/{task_id}/plan` | `plan_task`（続けて `view_request`/`tasks` も記録） | `plan` | task_id |
| `POST /dfi/tasks/{task_id}/plan/clear` | `plan_task`（同上） | `clear` | task_id |
| `GET /dfi/sources` | `view_request` | `sources` | なし |
| `GET /dfi/requests/{id}` | `view_request` | なし | id |
| `GET /dfi/requests/{id}/history` | `view_request` | `history` | id |
| `POST /dfi/requests/{id}/submit` | `edit_own_request` | なし | id |
| `POST /dfi/requests/{id}/withdraw` | `edit_own_request` | なし | id |
| `POST /dfi/requests/{id}/cancel` | `edit_own_request` | なし | id |
| `POST /dfi/requests/{id}/resubmit` | `edit_own_request` | なし | id |
| `POST /dfi/requests/{id}/request-info` | `review_request` | `request_information` | id |
| `POST /dfi/requests/{id}/record-agreement` | `review_request` | `record_agreement` | id |
| `POST /dfi/requests/{id}/record-decline` | `review_request` | `record_decline` | id |
| `POST /dfi/requests/{id}/escalate` | `view_request` | `escalate` | id |
| `GET /dfi/policies` | `view_policy` | `policy` | なし |
| `GET /dfi/delegations` | `view_delegations` | `delegations` | なし |
| `GET /dfi/audit` | `view_audit` | `audit` | なし |
| `GET /dfi/analytics` | `view_analysis` | `analytics` | なし |

### 見える範囲（データで決まる。`JudgmentService._visible`、`app/dfi/application/service.py:133-141`）

1. 依頼者本人（`requester_ref == actor_id`）なら、状態にかかわらず見える（下書きも、記録済みも）。
2. 本人でなければ、状態が「開いている」（`pending_review` / `needs_information` / `escalation_requested`、`app/dfi/domain/enums.py:26-32`）ときだけ候補。
3. そのうえで、actor のロール値が `reviewing_roles(request)` に入る、または使える委任がある（`_delegation_for`）ときだけ見える。
   - `reviewing_roles`（`app/dfi/domain/flow.py:195-211`）: 分類済み（`classified`）で、L4 でなく、`owner_role` があるとき `{owner_role}`。状態が `escalation_requested` で `escalation_owner_role` があれば、それも加える。それ以外は空集合。
   - `_delegation_for`（`service.py:120-124`）: actor のロールが `review_request` を持つときだけ、`usable_delegation`（`flow.py:184-192`）で最初に当てはまる委任を返す。

結果として、レビュアーは自分の担当の依頼を「開いている間だけ」見られます。記録が済んだ依頼（`agreed_on_record` など）は、記録したレビュアー本人からも見えなくなります（`GET` は 404）。

### 404 と 403 の分かれ方

| 状況 | 応答 |
|---|---|
| ロールの権限表にアクションが無い（例: admin が依頼を見る、member がレビューする） | 403 `DFI_FORBIDDEN`。監査は `denied` |
| アクションは持つが、依頼が存在しない／見えない | 404 `DFI_REQUEST_NOT_FOUND`。監査は `allowed`（require）と `denied`/`not_visible`（hidden）の 2 件 |
| 見えるが、依頼者でない人が依頼者の操作をした（例: PL が提出・取り下げ） | 403 `DFI_ACTOR_NOT_PERMITTED`（`FlowError`） |
| 見えるが、自分の依頼をレビューしようとした／担当ロールでなく委任も無い | 403 `DFI_ACTOR_NOT_PERMITTED` |
| `plan_task` で知らない task_id | 404 `DFI_TASK_NOT_FOUND`（「The task was not found.」。2026-12-29 に分けた） |

## 1.3 モジュール設計

### 1.3.1 domain/policy.py

- `PolicyRule.applies(decision_type: str, on: date) -> bool`（`policy.py:36-41`）: 種類が一致し、`valid_from <= on` かつ（`valid_until` が無いか `on <= valid_until`）。
- `classify(*, decision_type: str, risk_flags: tuple[RiskFlag, ...], policy: PolicySet, on: date) -> Classification`（`policy.py:71-114`）。手順は 1.6.1。

### 1.3.2 domain/delegation.py

- `delegation_applies(delegation, *, reviewer_ref, requester_ref, project_ref, level, owning_roles, now) -> bool`（`delegation.py:43-64`）。条件は 1.6.4。

### 1.3.3 domain/sources.py

- `SourceCatalog.readable_by(role: str) -> tuple[SourceView, ...]`（`sources.py:34-39`）: 取り消されておらず、`readers` に role が入っている資料。
- `SourceCatalog.revoke(source_id) -> SourceCatalog`、`without_reader(source_id, role) -> SourceCatalog`（`sources.py:41-57`）: 新しいカタログを返す（試験用。API からは呼ばれない）。
- `visible_sources(catalog, role, source_ids) -> tuple[SourceView, ...]`（`sources.py:60-65`）: 添付順を保って、読めるものだけ。
- `require_readable(catalog, role, source_ids) -> None`（`sources.py:68-70`）: 1 つでも読めなければ `SourceNotAvailableError`（「無い」と「あなたのではない」を区別しない）。

### 1.3.4 domain/flow.py

| 関数 | シグネチャ | 出力 | 主なエラー |
|---|---|---|---|
| `is_overdue` | `(request, now) -> bool` | 開いていて `now > due_at` | `now` にタイムゾーンが無いと `ValueError` |
| `reviewing_roles` | `(request) -> frozenset[str]` | 今レビューできるロール | なし |
| `may_review` | `(request, reviewer, now) -> bool` | `pending_review` / `escalation_requested` で、`_authorize_review` が通るか | なし（例外は握りつぶして False） |
| `usable_delegation` | `(request, delegations, reviewer_ref, now) -> Delegation \| None` | 最初に当てはまる委任 | なし |
| `submit` | `(request, *, actor_ref, policy, now) -> Transition` | 分類を付けて `pending_review` | `ACTOR_NOT_PERMITTED`、`INVALID_TRANSITION` |
| `cancel` | `(request, *, actor_ref, now) -> Transition` | `cancelled` | 同上 |
| `withdraw` | `(request, *, actor_ref, now) -> Transition` | `withdrawn` | 同上 |
| `request_information` | `(request, *, reviewer, reason, now) -> Transition` | `needs_information`、`review_note` に理由 | `INVALID_TRANSITION`、`_authorize_review` の各コード |
| `resubmit` | `(request, *, actor_ref, content, policy, now) -> Transition` | 版を 1 上げ、分類し直し `pending_review` | `ACTOR_NOT_PERMITTED`、`INVALID_TRANSITION` |
| `escalate` | `(request, *, actor_ref, reason, now) -> Transition` | `escalation_requested` | `INVALID_TRANSITION`、`AUTHORITY_NOT_FOUND` |
| `record_agreement` | `(request, *, reviewer, expected_revision, now) -> Transition` | `agreed_on_record` | `INVALID_TRANSITION`、`REQUEST_REVISED`、`_authorize_review` の各コード |
| `record_decline` | `(request, *, reviewer, expected_revision, reason, now) -> Transition` | `declined_on_record`、`review_note` に理由 | 同上 |

内部関数:

- `_clock(now)`（`flow.py:78-80`）: タイムゾーンの無い時刻は `ValueError`。
- `_today(now)`（`flow.py:83-85`）: UTC に直した日付。分類の基準日。
- `_need_reason(reason)`（`flow.py:88-92`）: 空・空白だけ → `INVALID_TRANSITION`「a reason is required」、前後空白を除いて 500 文字超 → `INVALID_TRANSITION`。
- `_next(request, event_type)`（`flow.py:95-101`）: 遷移表に無ければ `INVALID_TRANSITION`。
- `_done(...)`（`flow.py:104-132`）: 依頼をコピーして状態を変え、`JudgmentEvent` を作る。`policy_version` は変更後の分類の版、分類が無ければ None。
- `_only_requester(request, actor_ref)`（`flow.py:135-137`）: 依頼者でなければ `ACTOR_NOT_PERMITTED`。
- `_authorize_review(request, reviewer, now) -> Delegation | None`（`flow.py:140-166`）: 1.6.3。
- `_record(...)`（`flow.py:328-353`）: 記録の共通処理。

`FlowError(code: ReasonCode, message: str)`（`flow.py:46-49`）は `ValueError` の派生で、`code` を持ちます。

### 1.3.5 domain/work.py

| 関数 | シグネチャ | 内容 |
|---|---|---|
| `is_pending_for` | `(task, request) -> bool` | `request.task_ref == task.task_id` かつ同じ案件かつ開いている |
| `classify_task` | `(task, requests) -> Continuation` | 1.6.6 |
| `pending_request` | `(task, requests) -> JudgmentRequest \| None` | 最初の開いている依頼 |
| `would_cycle` | `(task_id, depends_on, plans) -> bool` | `depends_on` から保存済みの依存をたどって `task_id` に戻るか |
| `leads_into_loop` | `(task_id, plans) -> bool` | タスク自身か、たどれる依存のどれかが輪の一部か |
| `assess_readiness` | `(task, *, tasks, plans, requests, today) -> TaskReadiness` | 1.6.7 |

### 1.3.6 domain/analytics.py

- `summarize(requests, events, *, now, min_cell) -> AnalyticsReport`（`analytics.py:104-181`）。`min_cell` が 2 未満なら `ValueError("a minimum cell size below 2 hides nobody")`。手順は 1.6.8。
- 内部: `_hours_to_record(events)`（66-79）、`_submitted_on(events)`（82-84）、`_attention(overdue, returned, escalated)`（87-97）、`_shown(value, min_cell)`（100-101）。

### 1.3.7 application/service.py — `JudgmentService`

コンストラクタ（`service.py:87-112`）:

```python
JudgmentService(
    requests: RequestStore, events: EventStore, policy: PolicySet, gate: AccessGate,
    sources: SourceCatalog | None = None, tasks: tuple[Task, ...] = (),
    delegations: tuple[Delegation, ...] = (), min_cell: int | None = None,
    plans: PlanStore | None = None, *,
    clock=lambda: datetime.now(UTC), new_id=lambda: f"jdg-{uuid4().hex[:12]}",
)
```

ルートでは `SqlAlchemyDfiRequestStore`・`SqlAlchemyDfiEventStore`・写しの `policy`・`SYNTHETIC_SOURCES_V1`・`SYNTHETIC_TASKS_V1`・写しの `delegations`・`settings.dfi_min_cell`・`SqlAlchemyDfiTaskPlanStore` を渡します（`app/api/routes/dfi.py:125-138`）。

ストアの Protocol（`service.py:64-83`）:

| Protocol | メソッド |
|---|---|
| `RequestStore` | `get(request_id) -> JudgmentRequest \| None`、`save(request) -> None`、`list_all() -> tuple[JudgmentRequest, ...]` |
| `EventStore` | `append(request_id, event) -> None`、`list_for(request_id) -> tuple[JudgmentEvent, ...]` |
| `PlanStore` | `list_all() -> tuple[TaskPlan, ...]`、`save(plan) -> None`、`delete(task_id) -> None` |

公開メソッド:

| メソッド | 認可 | 処理 | 戻り値 | 例外 |
|---|---|---|---|---|
| `get(request_id)` | `view_request` | `_find` → `_view` | `RequestView` | `AccessDeniedError`、`UnknownRequestError` |
| `inbox()` | `view_request`/`inbox` | 全件から見えるものを `(due_at, request_id)` 昇順 | `tuple[RequestView, ...]` | `AccessDeniedError` |
| `history(request_id)` | `view_request`/`history` | `_find` のあと、イベントを時刻順 | `tuple[JudgmentEvent, ...]` | 同上＋`UnknownRequestError` |
| `tasks(project_ref=None)` | `view_request`/`tasks` | 1.6.6・1.6.7 | `tuple[TaskView, ...]` | `AccessDeniedError` |
| `plan_task(task_id, data: PlanBody)` | `plan_task`/`plan` | 1.6.7 | `TaskView` | `AccessDeniedError`、`UnknownRequestError`、`ValueError`（輪・`TaskPlan` の検証）、`RuntimeError`（PlanStore 無し） |
| `clear_plan(task_id)` | `plan_task`/`clear` | 計画を消す | `TaskView` | 同上（輪以外） |
| `analytics()` | `view_analysis`/`analytics` | 全依頼と全イベントで `summarize` | `AnalyticsReport` | `AccessDeniedError`、`ValueError` |
| `readable_sources()` | `view_request`/`sources` | `readable_by(role)` | `tuple[SourceView, ...]` | `AccessDeniedError` |
| `create(data: NewJudgment)` | `create_request` | 資料の読み取り可を確かめ、下書きを保存 | `RequestView` | `AccessDeniedError`、`SourceNotAvailableError` |
| `submit(request_id)` | `edit_own_request` | `flow.submit` | `RequestView` | `FlowError` ほか |
| `withdraw(request_id)` | `edit_own_request` | `flow.withdraw` | `RequestView` | 同上 |
| `cancel(request_id)` | `edit_own_request` | `flow.cancel` | `RequestView` | 同上 |
| `resubmit(request_id, content: RevisionContent)` | `edit_own_request` | 資料の確認＋`flow.resubmit` | `RequestView` | 同上＋`SourceNotAvailableError` |
| `request_information(request_id, reason)` | `review_request`/`request_information` | `flow.request_information` | `RequestView` | 同上 |
| `record_agreement(request_id, expected_revision)` | `review_request`/`record_agreement` | `flow.record_agreement` | `RequestView` | 同上 |
| `record_decline(request_id, expected_revision, reason)` | `review_request`/`record_decline` | `flow.record_decline` | `RequestView` | 同上 |
| `escalate(request_id, reason)` | `view_request`/`escalate` | `flow.escalate` | `RequestView` | 同上 |

内部メソッド:

- `_reviewer(request) -> Reviewer`（126-131）: `reviewer_ref=actor_id`、`role=ロール値`、`delegation=_delegation_for(request)`。
- `_view(request) -> RequestView`（147-161）: 読める資料だけを `sources` に入れ、`request.source_refs` も読める id だけに置き換える。`overdue`、`is_mine`、`can_review`（`may_review`）、`via_delegation`（委任があり、かつ自分のロールが担当ロールでないときの委任 id）。
- `_find(request_id, action)`（163-168）: 無い・見えない → `hidden(action, target_id=request_id)` を書いて `UnknownRequestError`。
- `_own` / `_review`（170-176）: `require` してから `_find`。`_review` は `_find` の action も `review_request`。
- `_commit(moved)`（178-181）: 依頼を保存 → イベントを追加 → `_view`。保存とイベントは別々に commit される（12 章）。
- `_task(task_id)`（231-236）: 固定のタスク一覧に無ければ `hidden(plan_task, target_id=task_id)` と `UnknownRequestError`。
- `_task_view(task_id)`（266-267）: `tasks()` を呼び直して該当行を返す（このため監査に `view_request`/`tasks` がもう 1 件残る）。

### 1.3.8 application/policy_views.py

- `policy_view(policy: PolicySet, on: date, source: CopySource) -> PolicyView`（111-146）。
- `delegation_list(delegations, now, source) -> DelegationList`（159-180）。
- 内部 `_standing(rule, on)`（103-108）、`_delegation_standing(d, now)`（149-156）。

### 1.3.9 application/policy_copy_loader.py

- `parse_policy_copy(raw: bytes) -> PolicyCopy`（22-33）、`load_policy_copy(path: Path) -> PolicyCopy`（36-41）。失敗はすべて `PolicyCopyError`（`ValueError` の派生）。手順は 1.6.9。

### 1.3.10 api/routes/dfi.py

- `get_gate`（64-111）: 0.2 の手順。
- `policy_copy_for(path: str) -> PolicyCopy`（117-122）: path が空なら `SYNTHETIC_COPY_V1`、あればファイルを読む。
- `get_service`（125-138）。
- `translated()`（183-203）: 例外を `ApiError` に直すコンテキストマネージャ（9 章）。
- `_flow(error)`（178-180）: `ACTOR_NOT_PERMITTED` なら 403、それ以外は 409。コードは `f"DFI_{error.code.name}"`、文言は `str(error)[:200]`。

## 1.4 データ設計

### 1.4.1 列挙

| 列挙 | 値 | 出典 |
|---|---|---|
| `JudgmentLevel` | `l1`（方針内の自己判断）、`l2`（同僚レビュー）、`l3`（リード判断）、`l4`（別の場所での正式承認。このツールは指し示すだけ） | `enums.py:4-10` |
| `JudgmentStatus` | `draft`、`pending_review`、`needs_information`、`escalation_requested`、`agreed_on_record`、`declined_on_record`、`withdrawn`、`cancelled` | `enums.py:13-23` |
| `OPEN_STATUSES` | `pending_review`、`needs_information`、`escalation_requested` | `enums.py:26-32` |
| `REVIEWABLE_STATUSES` | `pending_review`、`escalation_requested` | `enums.py:34-36` |
| `RiskFlag` | `contract`、`budget`、`personnel`、`personal_data`、`security` | `enums.py:39-46` |
| `ClassificationState` | `classified`、`needs_policy_review` | `enums.py:49-51` |
| `ReasonCode` | `policy_undefined`、`policy_conflict`、`authority_not_found`、`due_date_passed`、`security_or_contract_gate`、`request_revised`、`actor_not_permitted`、`invalid_transition` | `enums.py:54-62` |
| `EventType` | `submit`、`request_information`、`resubmit`、`escalate`、`record_agreement`、`record_decline`、`withdraw`、`cancel` | `enums.py:65-73` |
| `DfiRole` | `member`、`pl`、`peer_reviewer`、`sponsor`、`admin` | `governance.py:19-24` |
| `DfiAction` | `create_request`、`view_request`、`edit_own_request`、`review_request`、`view_audit`、`view_analysis`、`view_policy`、`view_delegations`、`plan_task` | `governance.py:27-36` |
| `AuditOutcome` | `allowed`、`denied` | `governance.py:71-73` |
| `WorkKind` | `preparation`、`dependent`（既定値なし） | `work.py:18-22` |
| `Continuation` | `safe_preparation`、`waits_for_judgment`、`unknown_dependency`、`no_pending_judgment` | `work.py:25-29` |
| `BLOCKED` | `waits_for_judgment`、`unknown_dependency` | `work.py:32` |
| `Readiness` | `ready`、`blocked`、`unknown` | `work.py:98-101` |
| `ReadinessReason` | `plan_missing`、`kind_unknown`、`waits_for_judgment`、`dependency_unknown`、`dependency_waiting`、`dependency_cycle`、`past_due` | `work.py:104-111` |
| `RuleStanding` | `in_force`、`not_yet`、`ended` | `policy_views.py:23-26` |
| `DelegationStanding` | `active`、`not_started`、`ended`、`revoked` | `policy_views.py:62-66` |
| `Attention`（Literal） | `overdue`、`returned`、`escalated` | `analytics.py:37` |

### 1.4.2 判断依頼 `JudgmentRequest`（`request.py:22-48`）

| フィールド | 型・制約 | 既定 | 意味 |
|---|---|---|---|
| `request_id` | Identifier | 必須 | `jdg-` ＋ 12 桁 16 進（サービスが採番） |
| `project_ref` | Identifier | 必須 | 案件 |
| `task_ref` | Identifier \| None | None | 関係するタスク |
| `requester_ref` | Identifier | 必須 | 依頼者（作成時の actor_id） |
| `question` | Text（1〜500） | 必須 | 問い |
| `decision_type` | Identifier | 必須 | 判断の種類（方針の規則と照合） |
| `risk_flags` | tuple[RiskFlag] | `()` | 1 つでもあれば L4 |
| `options` | tuple[Text]、最大 5 件、重複不可 | `()` | 選択肢（推奨の印は持たない） |
| `source_refs` | tuple[Identifier]、最大 10 件、重複不可 | `()` | 資料 id |
| `purpose` | Text \| None | None | 判断の目的（v7 で追加） |
| `impact_if_undecided` | Text \| None | None | 決まらないときの影響（v7 で追加） |
| `due_at` | AwareDatetime | 必須 | 期限（過去でも拒否しない） |
| `revision` | int、`>= 1` | 1 | 版。再提出で +1 |
| `status` | JudgmentStatus | `draft` | 状態 |
| `classification` | Classification \| None | None | 提出・再提出時に付く |
| `review_note` | Text \| None | None | 差し戻し・記録拒否の理由。再提出で None に戻る。イベントには写さない |
| `data_class` | Literal `"synthetic"` | `"synthetic"` | 固定 |
| `mode` | Literal `"shadow"` | `"shadow"` | 固定 |

`_distinct`（`request.py:11-14`）は重複があれば `ValueError("entries must be distinct")`。

### 1.4.3 その他のドメインモデル

`Reviewer`（`request.py:51-55`）: `reviewer_ref: Identifier`、`role: Identifier`、`delegation: Delegation | None = None`。

`RevisionContent`（`request.py:58-68`。再提出の本文）: `question`、`decision_type`、`risk_flags=()`、`options=()`、`source_refs=()`、`purpose=None`、`impact_if_undecided=None`、`due_at`。制約は `JudgmentRequest` と同じ。

`PolicyRule`（`policy.py:16-41`）:

| フィールド | 型 | 既定 | 制約 |
|---|---|---|---|
| `rule_id` | Identifier | 必須 | 集合内で一意 |
| `decision_type` | Identifier | 必須 | |
| `level` | JudgmentLevel | 必須 | |
| `owner_role` | Identifier \| None | None | L4 なら None 必須、L1〜L3 なら必須 |
| `escalation_owner_role` | Identifier \| None | None | |
| `confirm_conditions` | tuple[Text] | `()` | 分類結果の `unresolved_conditions` に写る |
| `valid_from` | date | 必須 | |
| `valid_until` | date \| None | None | `valid_from` 以上 |

`PolicySet`（`policy.py:44-56`）: `version: Identifier`、`rules: tuple[PolicyRule, ...]`、`formal_gate_rule_id: Identifier`。`rule_id` の重複は拒否、`formal_gate_rule_id` が通常の規則の id と同じなら拒否。

`Classification`（`policy.py:59-68`）:

| フィールド | 型 | 既定 |
|---|---|---|
| `state` | ClassificationState | 必須 |
| `policy_version` | Identifier | 必須 |
| `proposed_level` | JudgmentLevel \| None | None |
| `policy_rule_id` | Identifier \| None | None |
| `owner_role` | Identifier \| None | None |
| `escalation_owner_role` | Identifier \| None | None |
| `review_required` | bool | True（L1 だけ False） |
| `reason_codes` | tuple[ReasonCode] | `()` |
| `unresolved_conditions` | tuple[Text] | `()` |

`Delegation`（`delegation.py:16-40`）:

| フィールド | 型 | 既定 | 制約・意味 |
|---|---|---|---|
| `delegation_id` | Identifier | 必須 | 写しの中で一意 |
| `delegator_role` | Identifier | 必須 | 委任元のロール |
| `delegate_ref` | Identifier | 必須 | 代わりにレビューできる人（actor_id と照合） |
| `project_ref` | Identifier | 必須 | 対象案件 |
| `max_level` | JudgmentLevel | 必須 | L1〜L3 のみ。L4 は拒否 |
| `valid_from` | AwareDatetime | 必須 | |
| `valid_until` | AwareDatetime | 必須 | `valid_from` より後 |
| `basis` | Text | 必須 | 委任の根拠（イベントには写さない） |
| `revoked` | bool | False | |

`CopySource`（`policy_copy.py:19-33`）: `source_label: Text`、`source_version: Identifier`、`source_updated_on: date`、`copied_on: date`（`source_updated_on` 以上）、`data_class: Literal["synthetic"]`。
`PolicyCopy`（`policy_copy.py:36-46`）: `source: CopySource`、`policy: PolicySet`、`delegations: tuple[Delegation, ...] = ()`（`delegation_id` 重複不可）。

`SourceEntry`（`sources.py:19-23`）: `source_id`、`title: Text`、`readers: tuple[Identifier]=()`（ロール名）、`revoked=False`。`SourceView`（26-28）: `source_id`、`title`。`SourceCatalog`（31-57）: `entries=()`。

`JudgmentEvent`（`flow.py:52-64`。append-only の履歴）:

| フィールド | 型 | 意味 |
|---|---|---|
| `event_type` | EventType | |
| `old_status` / `new_status` | JudgmentStatus | |
| `actor_ref` | Identifier | 操作した人 |
| `revision` | int | 変更後の版 |
| `policy_version` | Identifier \| None | 変更後の分類の版 |
| `reason_code` | ReasonCode \| None | 再提出は `request_revised`、エスカレーションは指定の理由、他は None |
| `occurred_at` | AwareDatetime | |
| `delegation_id` | Identifier \| None（既定 None） | 委任を使ってレビューしたときの委任 id |

`Transition`（`flow.py:67-69`）: `request`、`event`。

`Task`（`work.py:35-39`）: `task_id`、`project_ref`、`title: Text`、`work_kind: WorkKind | None = None`。

`TaskPlan`（`work.py:71-95`）:

| フィールド | 型 | 制約 |
|---|---|---|
| `task_id` | Identifier | |
| `project_ref` | Identifier | タスクから取る（呼び出し側は指定できない） |
| `depends_on` | tuple[Identifier] = `()` | 最大 `MAX_DEPENDENCIES = 10`、重複不可、自分自身不可 |
| `required_level` | JudgmentLevel | L1〜L3 のみ |
| `due_on` | date | |

`TaskReadiness`（`work.py:114-116`）: `state: Readiness`、`reasons: tuple[ReadinessReason, ...] = ()`。

`Actor`（`governance.py:66-68`）: `role: DfiRole`、`actor_id: ActorId`。

### 1.4.4 API 用モデル（`app/dfi/application/views.py`）

| モデル | フィールド | 出典 |
|---|---|---|
| `NewJudgment` | `project_ref`、`task_ref=None`、`question`、`decision_type`、`risk_flags=()`、`options=()`、`source_refs=()`、`purpose=None`、`impact_if_undecided=None`、`due_at` | 15-25 |
| `ReasonBody` | `reason: Text` | 28-29 |
| `AgreementBody` | `expected_revision: int` | 32-33 |
| `DeclineBody` | `expected_revision: int`、`reason: Text` | 36-38 |
| `EscalationBody` | `reason: Literal[due_date_passed, authority_not_found]` | 41-45 |
| `RequestView` | `request: JudgmentRequest`、`overdue: bool`、`is_mine: bool`、`can_review: bool`、`sources: tuple[SourceView]=()`、`via_delegation: Identifier \| None = None`、`disclaimer: str = DISCLAIMER` | 48-58 |
| `PlanBody` | `depends_on: tuple[Identifier]=()`、`required_level: JudgmentLevel`、`due_on: date` | 61-66 |
| `TaskView` | `task`、`continuation`、`blocked: bool`、`pending_request_id=None`、`plan: TaskPlan \| None`、`readiness: TaskReadiness` | 69-77 |

ルート内の応答の入れ物（`app/api/routes/dfi.py:144-161`。素の `BaseModel`）: `RequestListResponse{requests}`、`TaskListResponse{tasks}`、`SourceListResponse{sources}`、`HistoryResponse{events}`、`AuditResponse{events}`。

### 1.4.5 方針ビュー（`policy_views.py`）

| モデル | フィールド |
|---|---|
| `RuleView`（29-39） | `rule_id`、`decision_type`、`level`、`owner_role`、`escalation_owner_role`、`confirm_conditions`、`valid_from`、`valid_until`、`standing`、`delegable`（L4 以外 True） |
| `FormalRouteView`（42-46） | `rule_id`（`formal_gate_rule_id`）、`level`（常に `l4`）、`delegable`（常に False）、`triggers`（`RiskFlag` の全値） |
| `PolicyView`（49-59） | `policy_version`、`as_of`、`rules`、`formal_route`、`needs_review`（効力中の規則が食い違う種類）、`source`、`note`（`POLICY_NOTE`）、`data_class="synthetic"`、`mode="shadow"`、`disclaimer` |
| `DelegationView`（69-78） | `delegation_id`、`delegator_role`、`delegate_ref`、`project_ref`、`max_level`、`valid_from`、`valid_until`、`basis`、`standing` |
| `DelegationList`（81-88） | `delegations`、`as_of`、`source`、`note`（`DELEGATION_NOTE`）、`data_class`、`mode`、`disclaimer` |

### 1.4.6 分析セル（`analytics.py:40-63`）

`AnalyticsCell`:

| フィールド | 型 | 意味 |
|---|---|---|
| `decision_type` | Identifier | 唯一の切り口（人・ロール・レビュアーは無い） |
| `suppressed` | bool | セル全体を隠したか |
| `submitted` / `open` / `recorded` / `withdrawn` | int \| None | 提出済み総数と内訳（None は「出さない」。0 は本当の 0） |
| `overdue` | int \| None | 開いていて期限切れの数 |
| `escalated` | int \| None | エスカレーションが 1 回でもあった数 |
| `returned` | int \| None | 差し戻し（情報要求）が 1 回でもあった数 |
| `median_hours_to_record` | float \| None | 提出から記録までの時間の中央値（小数 2 桁） |
| `attention` | tuple[Attention] \| None | 見るべき点。隠したセルでは None |

`AnalyticsReport`: `min_cell: int | None`、`threshold_decided: bool`、`notice: str | None`、`cells`、`period_start: date | None = None`、`period_end: date | None = None`。

### 1.4.7 テーブル（`app/infrastructure/persistence/models.py`）

| テーブル | 列 | 出典 |
|---|---|---|
| `dfi_requests` | `request_id` String(64) PK、`requester_ref` String(64) 索引、`status` String(32) 索引、`updated_at` timestamptz、`payload` Text（`JudgmentRequest` の JSON） | 638-647 |
| `dfi_task_plans` | `task_id` String(64) PK、`project_ref` String(64) 索引、`updated_at`、`payload`（`TaskPlan` の JSON） | 650-661 |
| `dfi_events` | `event_id` String(80) PK（`dfi-ev-{uuid4 hex}`）、`request_id` String(64) 索引、`occurred_at`、`payload`（`JudgmentEvent` の JSON） | 664-672 |
| `dfi_audit_events` | `event_id` String(80) PK、`occurred_at` 索引、`actor_id` String(64) 索引、`payload`（`DfiAuditEvent` の JSON） | 675-685 |

外部キーはありません。マイグレーションは `migrations/versions/20261117_0011_dfi_requests.py`、`20261203_0020_dfi_task_plans.py`。

payload の書き方（`persistence/dfi.py:31-43`）: `purpose` と `impact_if_undecided`（`ADDED_IN_V7_REQUEST`、`persistence/dfi.py:20`）が None のときは JSON から外します。v7 より前のコード（未知フィールドを拒否する）が読めるようにするためです。payload は snake_case（`model_dump_json` は alias を使わない）。

### 1.4.8 合成データ（`app/dfi/domain/fixtures.py`）

方針 `SYNTHETIC_POLICY_V1`（14-49）: 版 `dfi-policy-v1`、正式ルート `synthetic-gate-l4`、有効開始はすべて 2026-01-01。

| rule_id | decision_type | level | owner_role | escalation_owner_role | confirm_conditions |
|---|---|---|---|---|---|
| `synthetic-policy-l1-01` | `internal_doc_structure` | l1 | `requester` | なし | なし |
| `synthetic-policy-l2-01` | `peer_design_review` | l2 | `peer_reviewer` | なし | なし |
| `synthetic-policy-l3-01` | `verification_scope_change` | l3 | `pl` | `sponsor` | 「利用条件を確認すること」 |
| `synthetic-policy-l3-02` | `priority_change` | l3 | `pl` | なし | なし |

資料 `SYNTHETIC_SOURCES_V1`（54-68）: `src-demo-procedure`（全ロール: member, pl, peer_reviewer, sponsor）、`src-demo-risk-memo`（pl, sponsor）、`src-demo-sponsor-note`（sponsor）。

タスク `SYNTHETIC_TASKS_V1`（72-86。すべて `project-demo-a`）: `task-01`（preparation）、`task-02`（dependent）、`task-03`（種類未設定）。

委任 `SYNTHETIC_DELEGATIONS_V1`（90-101）: `del-demo-1`、委任元 `pl`、委任先 `demo-peer-reviewer`、案件 `project-demo-a`、上限 L3、2026-11-01〜2030-12-31（UTC）。

写し `SYNTHETIC_COPY_V1`（104-114）: ラベル「合成データ（組織の正本の写しではありません）」、版 `synthetic-v1`、更新日・写した日とも 2026-11-01。

### 1.4.9 方針の写しファイル（`NETWORK_COMPASS_DFI_POLICY_FILE`）

- 置き場所: 環境変数 `NETWORK_COMPASS_DFI_POLICY_FILE` に書いたパス（前後空白除去、`app/settings.py:200`）。空なら合成の写し。リポジトリに実ファイルの見本は見当たりません（要確認）。
- 形式: UTF-8 の JSON 1 つ、256 KiB（`MAX_BYTES = 256 * 1024`）以下。中身は `PolicyCopy` のスキーマ。キーは snake_case でも camelCase でもよく、余計なキーは拒否。
- `source.data_class` は `"synthetic"` しか通りません。

```json
{
  "source": {
    "source_label": "合成データ（組織の正本の写しではありません）",
    "source_version": "synthetic-v1",
    "source_updated_on": "2026-11-01",
    "copied_on": "2026-11-01",
    "data_class": "synthetic"
  },
  "policy": {
    "version": "dfi-policy-v1",
    "formal_gate_rule_id": "synthetic-gate-l4",
    "rules": [
      { "rule_id": "synthetic-policy-l3-01", "decision_type": "verification_scope_change",
        "level": "l3", "owner_role": "pl", "escalation_owner_role": "sponsor",
        "confirm_conditions": ["利用条件を確認すること"], "valid_from": "2026-01-01" }
    ]
  },
  "delegations": [
    { "delegation_id": "del-demo-1", "delegator_role": "pl", "delegate_ref": "demo-peer-reviewer",
      "project_ref": "project-demo-a", "max_level": "l3",
      "valid_from": "2026-11-01T00:00:00Z", "valid_until": "2030-12-31T00:00:00Z",
      "basis": "PL 不在期間の代理（合成）" }
  ]
}
```

（上の JSON は `fixtures.py` の値を写した例で、コード中にこのファイルがあるわけではありません。）

検査コマンド: `python -m app.commands.dfi_policy_copy check FILE`（`app/commands/dfi_policy_copy.py:22-44`）。通れば `ok: ...`、出典・版・規則数・委任数を表示し終了コード 0。拒否は `refused: <理由>` で終了コード 2。データベースには触れず、API の設定も変えません。

## 1.5 API 設計

すべて `/api/v1` の下です。認証ヘッダーは 0.2 のとおり。ルート関数は `app/api/routes/dfi.py` にあり、`/policies`・`/delegations`・`/audit` 以外は `translated()` で例外を翻訳します。

### 1.5.1 一覧

| # | メソッド | パス | 権限 | 要求本文 | 応答（成功） | 出典 |
|---|---|---|---|---|---|---|
| 1 | POST | `/dfi/requests` | `create_request` | `NewJudgment` | 201 `RequestView` | 206-209 |
| 2 | GET | `/dfi/requests` | `view_request` | なし | 200 `{requests: RequestView[]}` | 212-215 |
| 3 | GET | `/dfi/tasks?project_ref=` | `view_request` | なし | 200 `{tasks: TaskView[]}` | 218-221 |
| 4 | POST | `/dfi/tasks/{task_id}/plan` | `plan_task` | `PlanBody` | 200 `TaskView` | 224-228 |
| 5 | POST | `/dfi/tasks/{task_id}/plan/clear` | `plan_task` | なし | 200 `TaskView` | 231-234 |
| 6 | GET | `/dfi/sources` | `view_request` | なし | 200 `{sources: SourceView[]}` | 237-240 |
| 7 | GET | `/dfi/requests/{request_id}` | `view_request` | なし | 200 `RequestView` | 243-246 |
| 8 | GET | `/dfi/requests/{request_id}/history` | `view_request` | なし | 200 `{events: JudgmentEvent[]}` | 249-252 |
| 9 | POST | `/dfi/requests/{request_id}/submit` | `edit_own_request` | なし | 200 `RequestView` | 255-258 |
| 10 | POST | `/dfi/requests/{request_id}/withdraw` | `edit_own_request` | なし | 200 `RequestView` | 261-264 |
| 11 | POST | `/dfi/requests/{request_id}/cancel` | `edit_own_request` | なし | 200 `RequestView` | 267-270 |
| 12 | POST | `/dfi/requests/{request_id}/resubmit` | `edit_own_request` | `RevisionContent` | 200 `RequestView` | 273-276 |
| 13 | POST | `/dfi/requests/{request_id}/request-info` | `review_request` | `ReasonBody` | 200 `RequestView` | 279-282 |
| 14 | POST | `/dfi/requests/{request_id}/record-agreement` | `review_request` | `AgreementBody` | 200 `RequestView` | 285-288 |
| 15 | POST | `/dfi/requests/{request_id}/record-decline` | `review_request` | `DeclineBody` | 200 `RequestView` | 291-294 |
| 16 | POST | `/dfi/requests/{request_id}/escalate` | `view_request` | `EscalationBody` | 200 `RequestView` | 297-300 |
| 17 | GET | `/dfi/policies` | `view_policy` | なし | 200 `PolicyView` | 303-311 |
| 18 | GET | `/dfi/delegations` | `view_delegations` | なし | 200 `DelegationList` | 314-322 |
| 19 | GET | `/dfi/audit?limit=` | `view_audit` | なし | 200 `{events: DfiAuditEvent[]}` | 325-331 |
| 20 | GET | `/dfi/analytics` | `view_analysis` | なし | 200 `AnalyticsReport` | 334-337（`analytics_router`） |

計 20 本（分析 1 本を含む）。

### 1.5.2 各エンドポイントの詳細

**#1 POST /dfi/requests**
- 本文: `NewJudgment`。例（camelCase）: `{"projectRef":"project-demo-a","taskRef":"task-02","question":"...","decisionType":"verification_scope_change","options":["A","B"],"sourceRefs":["src-demo-procedure"],"dueAt":"2026-12-31T09:00:00+09:00"}`。
- 処理: `require(create_request)` → `require_readable(sources, role, source_refs)` → `JudgmentRequest` を `draft`・版 1 で作り保存。イベントは作らない。
- 応答: 201 `RequestView`（`isMine: true`、`canReview: false`）。
- エラー: 403 `DFI_FORBIDDEN`（admin）、422 `DFI_SOURCE_NOT_AVAILABLE`（読めない資料 id、存在しない id）、422 `INVALID_REQUEST`（本文の検証）。
- 副作用: `dfi_requests` に 1 行。監査 1 件（`create_request`/allowed、target・detail なし）。

**#2 GET /dfi/requests**
- 見える依頼を `(due_at, request_id)` 昇順で返す。依頼者本人の全状態の依頼＋担当の開いている依頼。
- エラー: 403（admin）。監査 `view_request`/`inbox`。

**#3 GET /dfi/tasks**
- クエリ `project_ref`（任意、検証なしの文字列）で固定のタスク一覧を絞る。
- 各行: `continuation`、`blocked`、`pendingRequestId`（その依頼が自分に見えるときだけ）、`plan`、`readiness`。
- 判定はすべての依頼から行う（見える依頼だけではない）。見る人によって答えが変わらないため（`work.py:50-51`）。
- エラー: 403（admin）。監査 `view_request`/`tasks`。

**#4 POST /dfi/tasks/{task_id}/plan**（PL のみ）
- 本文: `{"dependsOn":["task-01"],"requiredLevel":"l3","dueOn":"2026-12-20"}`。
- 処理: 1.6.7。保存は上書き（`merge`）。
- 応答: そのタスクの `TaskView`。
- エラー: 403（PL 以外）、404 `DFI_TASK_NOT_FOUND`（固定一覧に無い task_id）、422 `DFI_INVALID_REQUEST`（輪になる「the dependencies make a loop」、自分自身への依存、重複、11 件以上、`required_level` が `l4`）。
- 監査: `plan_task`/`plan`（allowed）＋ `_task_view` 内の `view_request`/`tasks`（allowed）。知らない task_id なら `plan_task`/`not_visible`（denied）。

**#5 POST /dfi/tasks/{task_id}/plan/clear**（PL のみ）
- 計画を消す（無くてもエラーにしない）。消えたタスクは `readiness.state = unknown`（`plan_missing`）。
- エラー: 403、404。監査 `plan_task`/`clear`＋`view_request`/`tasks`。

**#6 GET /dfi/sources**
- 自分のロールが読める資料（`sourceId`、`title`）。監査 `view_request`/`sources`。

**#7 GET /dfi/requests/{request_id}**
- エラー: 403（admin）、404 `DFI_REQUEST_NOT_FOUND`（無い・見えない）。
- `request.sourceRefs` は読める id だけに絞られる。読めない資料は題名も id も件数も出ない（`views.py:53-55`）。

**#8 GET /dfi/requests/{request_id}/history**
- `dfi_events` を `(occurred_at, event_id)` 昇順。イベントには理由の文章は入らない。
- エラー: 403、404。

**#9 submit / #10 withdraw / #11 cancel**
- 依頼者だけ。見えない依頼は 404、見えるが依頼者でない（担当レビュアーなど）は 403 `DFI_ACTOR_NOT_PERMITTED`。
- 遷移表に無い状態からは 409 `DFI_INVALID_TRANSITION`（例: `pending_review` から `cancel`、`draft` から `withdraw`）。
- submit は分類を付ける（1.6.1）。
- 副作用: 依頼を上書き保存、イベント 1 件追加。

**#12 resubmit**
- 本文: `RevisionContent`。`needs_information` のときだけ（それ以外は 409 `DFI_INVALID_TRANSITION`）。
- 新しい資料 id も読めるか確かめる（422 `DFI_SOURCE_NOT_AVAILABLE`）。資料の確認は遷移の確認より先（`service.py:315-317`）。
- 版 +1、分類し直し、`review_note` を消す。イベントの `reasonCode` は `request_revised`。

**#13 request-info**
- 本文: `{"reason": "..."}`（1〜500 文字）。担当レビュアーだけ。
- `pending_review` / `escalation_requested` から `needs_information` へ。理由は `request.reviewNote` に入り、依頼者に見える。イベントには入らない。
- エラー: 403 `DFI_FORBIDDEN`（member・admin）、404、403 `DFI_ACTOR_NOT_PERMITTED`、409 `DFI_INVALID_TRANSITION`、409 `DFI_POLICY_UNDEFINED` / `DFI_POLICY_CONFLICT` / `DFI_SECURITY_OR_CONTRACT_GATE`（1.6.3）。

**#14 record-agreement / #15 record-decline**
- 本文: `{"expectedRevision": 1}`（decline は `reason` も必須）。
- `expectedRevision` が今の版と違えば 409 `DFI_REQUEST_REVISED`（見たあとに依頼が変わった）。
- decline の理由は `reviewNote` に入る。
- 委任を使ったときはイベントに `delegationId` が入り、応答の `viaDelegation` にも出る。

**#16 escalate**
- 本文: `{"reason": "due_date_passed"}` または `{"reason": "authority_not_found"}`。それ以外の値は 422 `INVALID_REQUEST`。
- 見える人なら誰でも（依頼者・担当レビュアー・委任先）。admin は 403。
- 条件は 1.6.5。

**#17 GET /dfi/policies**
- 写しの方針を、`datetime.now(UTC).date()` を基準日にして返す（1.6.10）。サービスを通らず、gate だけで認可。
- エラー: 403（admin）。

**#18 GET /dfi/delegations**
- 委任台帳。`basis` も返す。基準時刻は `datetime.now(UTC)`。
- エラー: 403（member・admin）。

**#19 GET /dfi/audit**
- `limit` は 1〜200、既定 100（範囲外は 422 `INVALID_REQUEST`）。新しい順。
- エラー: 403（admin 以外）。監査の閲覧自体も 1 件記録される（`view_audit`/`audit`）。

**#20 GET /dfi/analytics**
- `NETWORK_COMPASS_DFI_ANALYTICS` も真のときだけ存在。PL と sponsor だけ。
- エラー: 403、404（ルート未登録）。

## 1.6 処理設計

### 1.6.1 方針による分類（`classify`、`policy.py:71-114`）

入力: `decision_type`、`risk_flags`、`policy`、基準日 `on`（提出時刻を UTC にした日付、`flow.py:83-85`）。

1. `risk_flags` が 1 つでもあれば、規則に関係なく次を返す（厳しい方が勝つ）:
   `state=classified`、`proposed_level=l4`、`policy_rule_id=formal_gate_rule_id`、`reason_codes=(security_or_contract_gate,)`、`owner_role=None`、`review_required=True`。
2. `decision_type` と基準日に当てはまる規則（`applies`）を `rule_id` 昇順で集める。
3. 0 件 → `state=needs_policy_review`、`reason_codes=(policy_undefined,)`。いちばん低い段階とは読まない。
4. `(level, owner_role, escalation_owner_role)` の組が 2 種類以上 → `state=needs_policy_review`、`reason_codes=(policy_conflict,)`。
5. 1 種類なら、先頭の規則から `state=classified`、`proposed_level=rule.level`、`policy_rule_id`、`owner_role`、`escalation_owner_role`、`review_required = (level != l1)`、`unresolved_conditions = rule.confirm_conditions`。

### 1.6.2 L レベルの意味（コード上の扱い）

| レベル | 規則の owner_role | レビューできるか | 委任できるか | タスク計画で指定できるか |
|---|---|---|---|---|
| l1 | 必須 | `owner_role` のロール（合成方針では `requester`。DfiRole に無いので実際には誰もレビューできない。12 章） | 可 | 可 |
| l2 | 必須 | `owner_role` のロール | 可 | 可 |
| l3 | 必須 | `owner_role`。エスカレーション中は `escalation_owner_role` も | 可 | 可 |
| l4 | 持てない | 誰もできない（`_authorize_review` が `security_or_contract_gate`） | 不可（`Delegation` の検証で拒否） | 不可（`TaskPlan` の検証で拒否） |

### 1.6.3 レビュー権の判定（`_authorize_review`、`flow.py:140-166`）

順に確かめ、最初に当たったもので止まります。

1. 分類が無い → `INVALID_TRANSITION`（「提出されていない」）。
2. `state = needs_policy_review` → `reason_codes[0]`（`policy_undefined` か `policy_conflict`）。
3. `proposed_level = l4` → `security_or_contract_gate`。
4. レビュアーが依頼者本人 → `actor_not_permitted`。
5. レビュアーのロールが `reviewing_roles(request)` に入る → 許可（委任なし、戻り値 None）。
6. レビュアーが委任を持ち、`_delegation_covers` が真 → 許可（その委任を返す）。
7. それ以外 → `actor_not_permitted`。

### 1.6.4 委任（`delegation_applies`、`delegation.py:43-64`）

次のすべてが真のときだけ使えます。1 つでも欠ければ使えません。

1. 依頼のレベルが l1〜l3（None・l4 は不可）。
2. `revoked` が False。
3. `delegate_ref == reviewer_ref`（actor_id と完全一致）。
4. `reviewer_ref != requester_ref`。
5. `delegation.project_ref == request.project_ref`。
6. `delegator_role` が今の担当ロール（`reviewing_roles`）に入る。
7. レベルの順序 `l1=1, l2=2, l3=3` で、依頼のレベル ≤ `max_level`。
8. `valid_from <= now < valid_until`。

サービスでは、actor のロールが `review_request` を持つときだけ委任を探します（`service.py:120-124`）。`usable_delegation` は写しの委任を順に見て、最初に当たったものを使います。委任は「見える範囲」も広げます（`_visible`）。

### 1.6.5 状態機械（`TRANSITIONS`、`flow.py:29-43`）

| 現在 \ イベント | submit | cancel | request_information | escalate | record_agreement | record_decline | withdraw | resubmit |
|---|---|---|---|---|---|---|---|---|
| draft | pending_review | cancelled | | | | | | |
| pending_review | | | needs_information | escalation_requested | agreed_on_record | declined_on_record | withdrawn | |
| needs_information | | | | | | | withdrawn | pending_review |
| escalation_requested | | | needs_information | | agreed_on_record | declined_on_record | withdrawn | |

空欄は 409 `DFI_INVALID_TRANSITION`。`agreed_on_record`・`declined_on_record`・`withdrawn`・`cancelled` は終わりの状態です。期限が過ぎても状態は変わりません（`is_overdue` は保存しない派生値、`flow.py:72-75`）。

各遷移の追加の条件（ガード）:

| 操作 | 確かめる順番 |
|---|---|
| submit / cancel / withdraw | 依頼者か → 遷移表（submit は先に分類を計算） |
| resubmit | 依頼者か → 遷移表 → 分類し直し |
| request_information | 理由（空・500 超）→ 遷移表 → `_authorize_review` |
| record_agreement / record_decline | （decline は理由）→ 状態が `REVIEWABLE_STATUSES` か（`INVALID_TRANSITION`）→ `expected_revision == revision`（`REQUEST_REVISED`）→ `_authorize_review` |
| escalate | 遷移表（`pending_review` からだけ）→ 分類済みで `escalation_owner_role` があるか（無ければ `AUTHORITY_NOT_FOUND`）→ 理由が `due_date_passed` なら期限切れか（でなければ `INVALID_TRANSITION`「the deadline has not passed」） |

エスカレーションは理由 `authority_not_found` を選べば期限前でも通ります（登録された次の担当がいる場合）。

### 1.6.6 タスクの続行可否（`classify_task`、`work.py:50-58`）

1. `work_kind` が None → `unknown_dependency`。
2. そのタスクに開いている依頼（`is_pending_for`）が 1 件も無い → `no_pending_judgment`。
3. `preparation` → `safe_preparation`。
4. `dependent` → `waits_for_judgment`。

`blocked = continuation in {waits_for_judgment, unknown_dependency}`。

### 1.6.7 タスク計画と「今できる」の判定

計画の保存（`JudgmentService.plan_task`、`service.py:238-255`）:

1. `require(plan_task, target_id=task_id, detail="plan")`。
2. PlanStore が無ければ `RuntimeError`（ルートでは常にある）。
3. 固定のタスク一覧から探す。無ければ 404。
4. `TaskPlan(task_id, project_ref=タスクの案件, depends_on, required_level, due_on)` を作る。ここで依存 11 件以上・重複・自己依存・l4 は `ValidationError`（→ 422 `DFI_INVALID_REQUEST`）。
5. 自分以外の保存済み計画を使って `would_cycle` → 輪なら `ValueError("the dependencies make a loop")`（→ 422）。
6. 保存（上書き）。存在しないタスク id への依存は拒否せず保存し、判定で止める。
7. `_task_view` で結果を返す。

判定（`assess_readiness`、`work.py:154-193`）。理由を集め、重複を除いて順序を保ちます。

1. 計画が無い → `plan_missing`。
2. `work_kind` が None → `kind_unknown`。
3. `classify_task` が `waits_for_judgment` → `waits_for_judgment`。
4. 計画があるとき:
   1. `leads_into_loop` が真 → `dependency_cycle`。
   2. 各依存について、同じ案件のタスクに無い、または計画が無い → `dependency_unknown`。依存先に開いている依頼がある → `dependency_waiting`。
   3. `today > due_on` → `past_due`（`today` は `clock().date()`、UTC）。
5. 理由に `plan_missing` か `kind_unknown` があれば `unknown`。他の理由があれば `blocked`。無ければ `ready`（理由は空）。

「今できる（ready）」になるのは、計画があり、種類が決まっていて、自分に待ちの判断が無く、依存がすべて計画済み・待ち無し・輪無しで、期限内のときだけです。依存先の作業が「終わったか」は見ません（`work.py:164-165`）。

合成データでは、`task-03` は種類未設定なので常に `unknown` です。

### 1.6.8 分析の集計と少数セルの秘匿（`summarize`、`analytics.py:104-181`）

設定: `NETWORK_COMPASS_DFI_MIN_CELL`。空なら None。整数でない、または 2 未満なら起動時に `ValueError("... must be an integer of 2 or more")`（`app/settings.py:24-34`）。

1. `min_cell` が 2 未満なら `ValueError`。
2. 状態が `SUBMITTED`（開いている 3 つ＋記録済み 2 つ＋`withdrawn`。`draft` と `cancelled` は数えない）の依頼を `decision_type` ごとにまとめる。
3. 種類の昇順に、各グループで:
   1. `submitted = 件数`、`open`、`recorded`、`withdrawn` を数える。
   2. 4 つの数のどれかが「出せない」（`_shown`: `min_cell` が None、または 0、または `min_cell` 以上なら出せる）なら、セル全体を `suppressed=true` にして中身を出さない（部分から残りを逆算されないため）。
   3. `overdue` = 開いている依頼のうち期限切れ（`is_overdue(r, now)`）。
   4. `escalated` = `escalate` イベントが 1 件でもある依頼の数（全状態）。
   5. `returned` = `request_information` イベントが 1 件でもある依頼の数。
   6. 3〜5 はそれぞれ `_shown` で個別に判定し、出せなければ None。
   7. `median_hours_to_record`: 記録済みの依頼ごとに、最初の `submit` から最初の `record_agreement` / `record_decline` までの時間（時間単位）。中央値を小数 2 桁に丸める。値が 1 件も無い、または `min_cell` があり件数が `min_cell` 未満なら None。
   8. `attention`: 出した値だけから、`overdue` > 0 → `"overdue"`、`returned` > 0 → `"returned"`、`escalated` > 0 → `"escalated"` の順。
4. `period_start` / `period_end`: 数えた依頼の最初の `submit` の日付（UTC の `date()`）の最小・最大。無ければ None。
5. `threshold_decided = (min_cell is not None)`。未決定のときは `notice = UNDECIDED_NOTICE`（「少数セルの閾値が未決定です（DR-29）。この表示は合成データ専用で、実データには使えません。」）。

イベントは依頼ごとに `list_for` で読みます（依頼の数だけクエリが出ます）。

### 1.6.9 方針の写しの読み込み（`policy_copy_loader.py`）

1. `path.read_bytes()`。`OSError` → `PolicyCopyError("the file cannot be read")`。
2. 256 × 1024 バイト超 → `PolicyCopyError("the file is larger than 262144 bytes")`。
3. UTF-8 で読めない、JSON でない → `PolicyCopyError("the file is not UTF-8 JSON")`。
4. `PolicyCopy.model_validate` が失敗 → 失敗した場所（`loc` を `.` でつないだもの、無ければ `(root)`）を重複なく昇順に並べ `"the file is not a valid copy at: ..."`。中身の値はメッセージに入れない。
5. 部分的な読み込みや、合成データへの切り替えはしない。起動時に失敗すれば API は起動しない（`app/main.py:215-216`）。

### 1.6.10 方針ビュー・委任ビュー

`policy_view`（`policy_views.py:111-146`）:
1. 規則を `(level の値, rule_id)` 昇順に並べ、各規則に `standing`（基準日 < 開始 → `not_yet`、終了日 < 基準日 → `ended`、他 → `in_force`）と `delegable`（l4 以外 True）を付ける。
2. 効力中の規則を種類ごとにまとめ、`(level, owner_role, escalation_owner_role)` が 2 種類以上の種類名を `needs_review` に昇順で入れる。
3. `formal_route` は `formal_gate_rule_id`、l4、委任不可、`RiskFlag` の全 5 値。

`delegation_list`（`policy_views.py:159-180`）: `delegation_id` 昇順。`standing` は `revoked` → `revoked`、`now < valid_from` → `not_started`、`now >= valid_until` → `ended`、他 → `active`。

### 1.6.11 RequestView の組み立て（`_view`）

1. 閲覧者として `Reviewer` を作る（委任を探す）。
2. `visible_sources(catalog, role, request.source_refs)` で読める資料だけ。
3. `request` の `source_refs` を読める id に差し替えたコピー。
4. `overdue = is_overdue(request, clock())`、`is_mine`、`can_review = may_review(...)`。
5. `via_delegation`: 委任があり、自分のロールが担当ロールに入っていないときだけ委任 id。

## 1.7 シーケンス

### 1.7.1 作成 → 提出 → レビュー（差し戻し・再提出）→ 記録

```mermaid
sequenceDiagram
  autonumber
  actor M as 依頼者 (member)
  actor P as レビュアー (pl)
  participant R as routes/dfi.py
  participant S as JudgmentService
  participant G as AccessGate
  participant F as domain/flow
  participant DB as DB

  M->>R: POST /dfi/requests (NewJudgment)
  R->>S: create(body)
  S->>G: require(create_request)
  G->>DB: 監査 allowed
  S->>S: require_readable(sources, role, sourceRefs)
  S->>DB: dfi_requests に draft を保存
  R-->>M: 201 RequestView (status=draft)

  M->>R: POST /dfi/requests/{id}/submit
  R->>S: submit(id)
  S->>G: require(edit_own_request, target=id)
  S->>DB: get(id) → 見えるか確認
  S->>F: submit(request, actor_ref, policy, now)
  F->>F: classify(decisionType, riskFlags, policy, 今日UTC)
  F-->>S: Transition(pending_review, event=submit)
  S->>DB: 依頼を保存 / イベントを追加
  R-->>M: 200 RequestView

  P->>R: GET /dfi/requests
  R->>S: inbox()
  S->>G: require(view_request, detail=inbox)
  S->>DB: list_all → _visible で絞る
  R-->>P: 200 {requests}

  P->>R: POST /dfi/requests/{id}/request-info {reason}
  R->>S: request_information(id, reason)
  S->>G: require(review_request, detail=request_information)
  S->>F: request_information(request, reviewer, reason, now)
  F->>F: _need_reason → _next → _authorize_review
  F-->>S: needs_information (reviewNote=reason)
  S->>DB: 保存 / イベント
  R-->>P: 200 RequestView

  M->>R: POST /dfi/requests/{id}/resubmit (RevisionContent)
  R->>S: resubmit(id, content)
  S->>F: resubmit(...) 版+1・分類し直し・reviewNote=None
  S->>DB: 保存 / イベント(reasonCode=request_revised)
  R-->>M: 200 RequestView (revision=2)

  P->>R: POST /dfi/requests/{id}/record-agreement {expectedRevision:2}
  R->>S: record_agreement(id, 2)
  S->>G: require(review_request, detail=record_agreement)
  S->>F: record_agreement(request, reviewer, 2, now)
  F->>F: 状態確認 → 版確認 → _authorize_review
  F-->>S: agreed_on_record
  S->>DB: 保存 / イベント
  R-->>P: 200 RequestView
```

### 1.7.2 エスカレーションと、委任によるレビュー

```mermaid
sequenceDiagram
  autonumber
  actor M as 依頼者
  actor D as 委任先 (peer_reviewer, demo-peer-reviewer)
  actor SP as sponsor
  participant S as JudgmentService
  participant F as domain/flow

  M->>S: escalate(id, due_date_passed)
  S->>F: escalate(request, actor_ref, reason, now)
  F->>F: _next(pending_review→escalation_requested)
  F->>F: escalation_owner_role があるか / 期限切れか
  F-->>S: escalation_requested
  Note over SP: reviewing_roles = {pl, sponsor}<br/>sponsor から見えるようになる
  D->>S: record_decline(id, rev, reason)
  S->>S: _delegation_for: usable_delegation(del-demo-1)
  S->>F: _record → _authorize_review
  F->>F: role peer_reviewer は担当外 → delegation_applies
  F-->>S: declined_on_record (event.delegationId=del-demo-1)
```

### 1.7.3 タスク計画

```mermaid
sequenceDiagram
  actor PL as pl
  participant S as JudgmentService
  participant W as domain/work
  participant DB as dfi_task_plans
  PL->>S: plan_task(task-02, PlanBody)
  S->>S: require(plan_task) / _task(task-02)
  S->>W: TaskPlan(...) の検証
  S->>DB: list_all（自分以外）
  S->>W: would_cycle(task-02, dependsOn, others)
  alt 輪になる
    S-->>PL: 422 DFI_INVALID_REQUEST
  else
    S->>DB: save(plan)
    S->>S: tasks() → assess_readiness
    S-->>PL: 200 TaskView
  end
```

## 1.8 状態遷移

```mermaid
stateDiagram-v2
  [*] --> draft: create
  draft --> pending_review: submit（依頼者。分類を付ける）
  draft --> cancelled: cancel（依頼者）
  pending_review --> needs_information: request_information（担当。理由必須）
  pending_review --> escalation_requested: escalate（見える人。次の担当が登録済み）
  pending_review --> agreed_on_record: record_agreement（担当。版一致）
  pending_review --> declined_on_record: record_decline（担当。版一致・理由必須）
  pending_review --> withdrawn: withdraw（依頼者）
  needs_information --> pending_review: resubmit（依頼者。版+1・分類し直し）
  needs_information --> withdrawn: withdraw（依頼者）
  escalation_requested --> needs_information: request_information
  escalation_requested --> agreed_on_record: record_agreement（担当＋エスカレーション先）
  escalation_requested --> declined_on_record: record_decline
  escalation_requested --> withdrawn: withdraw
  agreed_on_record --> [*]
  declined_on_record --> [*]
  withdrawn --> [*]
  cancelled --> [*]
```

`needs_policy_review` の依頼や L4 の依頼は `pending_review` に入りますが、担当ロールが空なので誰もレビューできず、エスカレーションもできません（`AUTHORITY_NOT_FOUND`）。依頼者の取り下げだけが出口です。

## 1.9 監査とエラー処理

### 1.9.1 監査

- 保存先 `dfi_audit_events`（1.4.7）。`require` のたびに 1 件、`hidden` のたびに 1 件。
- 記録するのは役割・actor・アクション・結果・対象 id・detail だけ。問い・理由・目的などの文章は入らない。
- detail の値（コードにあるもの）: `inbox`、`history`、`tasks`、`plan`、`clear`、`analytics`、`sources`、`request_information`、`record_agreement`、`record_decline`、`escalate`、`policy`、`delegations`、`audit`、`not_visible`。`create`・`get`・`submit`・`withdraw`・`cancel`・`resubmit` は detail なし。
- 正規表現: ActorId `^[A-Za-z0-9_.:@\-]{1,64}$`、AuditDetail `^[A-Za-z0-9_:.\-]{1,80}$`（`governance.py:15-16`）。

### 1.9.2 例外の翻訳（`translated()`、`app/api/routes/dfi.py:183-203`）

| 例外 | HTTP | code |
|---|---|---|
| `AccessDeniedError` | 403 | `DFI_FORBIDDEN` |
| `UnknownRequestError` | 404 | `DFI_REQUEST_NOT_FOUND` |
| `UnknownTaskError` | 404 | `DFI_TASK_NOT_FOUND` |
| `FlowError`（`actor_not_permitted`） | 403 | `DFI_ACTOR_NOT_PERMITTED` |
| `FlowError`（その他） | 409 | `DFI_` ＋ 理由コードの列挙名（大文字） |
| `SourceNotAvailableError` | 422 | `DFI_SOURCE_NOT_AVAILABLE` |
| その他の `ValueError`（pydantic の `ValidationError` を含む） | 422 | `DFI_INVALID_REQUEST`（文言は例外文字列の先頭 200 文字） |

### 1.9.3 DFI のエラーコード一覧

| code | HTTP | 発生箇所 |
|---|---|---|
| `DFI_AUTH_NOT_CONFIGURED` | 401 | 本番で認証未設定、または oidc で認証器無し |
| `AUTHENTICATION_REQUIRED` | 401 | oidc でトークン不正 |
| `DFI_ROLE_NOT_GRANTED` | 403 | oidc でロール未付与・不正 |
| `DFI_ROLE_REQUIRED` | 400 | oidc で複数ロール付与・ヘッダー無し |
| `DFI_IDENTITY_REQUIRED` | 401 | demo でヘッダー欠落 |
| `DFI_ROLE_INVALID` | 400 | demo でロール・actor が不正 |
| `DFI_FORBIDDEN` | 403 | 権限表に無いアクション |
| `DFI_REQUEST_NOT_FOUND` | 404 | 依頼が無い・見えない |
| `DFI_TASK_NOT_FOUND` | 404 | タスクが無い |
| `DFI_ACTOR_NOT_PERMITTED` | 403 | 依頼者でない・自分の依頼のレビュー・担当外 |
| `DFI_INVALID_TRANSITION` | 409 | 遷移表に無い、理由不足、提出前、期限前の `due_date_passed` |
| `DFI_REQUEST_REVISED` | 409 | `expectedRevision` の不一致 |
| `DFI_AUTHORITY_NOT_FOUND` | 409 | エスカレーション先が無い |
| `DFI_SECURITY_OR_CONTRACT_GATE` | 409 | L4 をレビューしようとした |
| `DFI_POLICY_UNDEFINED` | 409 | 方針未定義の依頼をレビューしようとした |
| `DFI_POLICY_CONFLICT` | 409 | 方針が食い違う依頼をレビューしようとした |
| `DFI_DUE_DATE_PASSED` | （409） | 列挙上は作れるが、`FlowError` のコードとして使う箇所は無い |
| `DFI_SOURCE_NOT_AVAILABLE` | 422 | 読めない資料 id |
| `DFI_INVALID_REQUEST` | 422 | 計画の輪・検証エラーなど |
| `INVALID_REQUEST` | 422 | 本文・クエリ・ヘッダー長の検証（共通ハンドラ） |
| `NOT_FOUND` | 404 | フラグ off でルートが無い |
| `INTERNAL_ERROR` | 500 | 未処理例外 |

## 1.10 定数・設定値

| 名前 | 値 | 出典 |
|---|---|---|
| `NETWORK_COMPASS_DFI` | 真偽（既定 off） | `app/settings.py:195` |
| `NETWORK_COMPASS_DFI_ANALYTICS` | 真偽（既定 off） | `app/settings.py:197` |
| `NETWORK_COMPASS_DFI_MIN_CELL` | 2 以上の整数、既定 None（未決定） | `app/settings.py:199`、24-34 |
| `NETWORK_COMPASS_DFI_POLICY_FILE` | パス、既定 ""（合成の写し） | `app/settings.py:200` |
| `NETWORK_COMPASS_DFI_AUTH` | `demo` / `oidc` / 未設定 | `app/settings.py:212` |
| `NETWORK_COMPASS_DFI_ROLE_MAP` | `group=role,...` | `app/settings.py:229` |
| `MAX_BYTES`（写しファイル） | 262144（256 KiB） | `policy_copy_loader.py:15` |
| `MAX_DEPENDENCIES` | 10 | `work.py:67` |
| 選択肢の最大数 | 5 | `request.py:18` |
| 資料 id の最大数 | 10 | `request.py:19` |
| `Identifier` / `Text` | 1〜64 / 1〜500 文字 | `base.py:6-7` |
| 理由の最大長 | 500 | `flow.py:91` |
| 依頼 id | `jdg-` ＋ 12 桁 16 進 | `service.py:100` |
| イベント id | `dfi-ev-` ＋ 32 桁 16 進 | `persistence/dfi.py:83` |
| 監査 id | `dfi-audit-` ＋ 32 桁 16 進 | `access.py:34` |
| 監査の `limit` | 1〜200、既定 100 | `routes/dfi.py:326` |
| `FlowError` の文言の切り詰め | 200 文字 | `routes/dfi.py:180` |
| `DISCLAIMER` | 「合成データ・Shadow Mode。これは判断の記録であり、正式な承認ではありません。」 | `views.py:12` |
| `UNDECIDED_NOTICE` | 1.6.8 参照 | `analytics.py:30-32` |
| `POLICY_NOTE` / `DELEGATION_NOTE` | 固定の日本語文 | `policy_views.py:91-100` |
| `UNCONFIRMED` | 「情報未確認」（定義のみ、使用箇所なし） | `policy_views.py:20` |
| ヘッダー長 | ロール 16、actor 64 | `routes/dfi.py:72,77` |

## 1.11 試験との対応（`services/api/tests/dfi/`）

| ファイル | 試験数 | 主に確かめていること |
|---|---|---|
| `test_flow.py` | 32 | 遷移表・ガード・理由・版・期限 |
| `test_policy.py` | 12 | `classify`（リスクフラグ・未定義・食い違い・有効期間） |
| `test_delegation.py` | 27 | 委任の各条件、L4 不可、見える範囲 |
| `test_service.py` | 21 | 見える範囲・404 と 403・監査 |
| `test_api.py` | 27 | ルート・フラグ・ID ヘッダー・エラーコード |
| `test_analytics.py` | 30 | 集計・少数セル秘匿・中央値・期間 |
| `test_work.py` | 18 | 続行可否 |
| `test_task_plans.py` | 22 | 計画・輪・`readiness` |
| `test_sources.py` | 15 | 資料の読める範囲 |
| `test_brief_fields.py` | 8 | `purpose` / `impact_if_undecided` |
| `test_policy_views.py` | 17 | 方針・委任ビュー |
| `test_policy_copy.py` | 15 | 写しの読み込み・検査コマンド |
| `test_settings.py` | 4 | 分析フラグ・`min_cell` |
| `test_schema_forbidden_fields.py` | 5 | 保護属性・スコアのフィールドが無いこと |
| `test_boundary.py` | 6 | 他コンテキストを import しないこと |
| `test_acceptance_traceability.py` | 5 | 受け入れ表が実在する試験を指すこと |
| `fakes.py`、`support.py` | — | メモリ上のストア・補助 |
| `tests/infrastructure/test_records_readable_before_v7.py` | 4 | v7 前のコードが記録を読めること |

（試験数は `def test_` の数。パラメータ化は数えていません。）

## 1.12 コードから読み取れない点・気づいた不整合

1. **L1 の依頼は誰もレビューできない。** 合成方針の L1 規則の `owner_role` は `requester` で、`DfiRole` に無い値です。担当ロールに一致する人がおらず、依頼者本人のレビューは禁止なので、L1 の依頼は `pending_review` のまま止まります。`Classification.review_required`（L1 で False）はどこからも読まれていません。L1 を「自己判断」として扱う処理はコードにありません。
2. **`review_required` は未使用**（`policy.py:66,112` で設定されるだけ）。
3. **`DUE_DATE_PASSED` は `FlowError` のコードとして使われない**ので、`DFI_DUE_DATE_PASSED` は実際には返りません（期限前の指定は `DFI_INVALID_TRANSITION`）。
4. ~~**`plan_task` / `clear_plan` で知らないタスクは 404 `DFI_REQUEST_NOT_FOUND`**（文言「The judgment request was not found.」）。タスクなのに「判断依頼」と言っています。~~ 2026-12-29 に `DFI_TASK_NOT_FOUND`（「The task was not found.」）に分けた。
5. **依頼の保存とイベントの追加が別トランザクション**（`_commit` → `save` と `append` がそれぞれ commit、`persistence/dfi.py:43,89`）。間で失敗すると、状態だけ変わって履歴が無い依頼ができえます。
6. **記録が済んだ依頼はレビュアーから見えなくなる。** 記録した本人も、その後 `GET` すると 404 です（`_visible` が開いている状態だけを許す）。意図かどうかはコードからは分かりません。
7. **`plan_task` と `clear_plan` は監査を 2 件残す**（`plan_task` と、`_task_view` → `tasks()` の `view_request`/`tasks`）。
8. **path の `request_id` / `task_id` が 64 文字を超えると、監査イベントの `target_id`（Identifier ≤64）の検証で `ValidationError` になり、422 `DFI_INVALID_REQUEST` になる見込み**です。文言に pydantic のエラー文（入力値を含む）が 200 文字まで入る可能性があります（実行して確かめてはいません。要確認）。
9. **`DFI_INVALID_REQUEST` の文言は例外文字列そのもの**（`str(error)[:200]`）。`TaskPlan` の検証エラーなどでは pydantic の文が出ます。
10. **`GET /dfi/tasks` は案件の所属を見ない。** VIEW_REQUEST を持つ全員が全タスクを見られます（依頼 id は見える場合だけ）。
11. **期限（`due_at`）が過去の依頼も作成・再提出できる。** 検証はありません。
12. **oidc で subject が ActorId の形に合わないとき、`DFI_ROLE_NOT_GRANTED`（「That role is not available.」）になる。** 原因はロールではありません（TCI・Journal・Growth も同じ）。
13. **`/policies` と `/delegations` の基準時刻は `datetime.now(UTC)` を直接使う**（サービスの clock と別）。試験で時刻を固定しにくい形です。
14. **資料カタログとタスクは常に合成の固定値**で、方針の写しファイルのように差し替える手段はありません。
15. **`UNCONFIRMED`（`policy_views.py:20`）は定義だけで未使用。**
16. **ヘッダー長の超過は `DFI_ROLE_INVALID` ではなく共通の 422 `INVALID_REQUEST`** になります。
17. **エスカレーションの理由 `authority_not_found` は、エスカレーション先が「登録されている」ときにしか通らない**（登録が無いと `AUTHORITY_NOT_FOUND` で拒否）。名前と働きが逆に読めます。

---

# 第2部 TCI（Team Context Intelligence）

## 2.1 範囲と構成

案件（プロジェクト）に参加しているメンバーに、その案件の要点（キャッチアップ）、使える資料のおすすめとその理由、再利用できる資産、最初の 30 日のチェックリストを見せます。データは TCI 専用の合成データ（`SYNTHETIC_TCI_V1`）で、TSTE や Network からは読みません（`app/tci/domain/models.py:1`）。メンバーが書き込めるのは、自分のフィードバック、表示設定、自分の 30 日プランのチェックと自分で足した項目だけです。

### ファイルと責務

| ファイル | 層 | 責務 |
|---|---|---|
| `app/tci/domain/base.py` | domain | `TciModel`、`Identifier`、`Text` |
| `app/tci/domain/enums.py` | domain | 再利用権・目的・資産種別・ブロック種別・おすすめ種別・理由コード |
| `app/tci/domain/governance.py` | domain | ロール・アクション・権限表・監査イベント |
| `app/tci/domain/models.py` | domain | 出典・決定・役割・タスク・案件・所属・メンバー・資産・データセット |
| `app/tci/domain/views.py` | domain | 画面に返すモデル（キャッチアップ・おすすめ・説明・資産ライブラリ） |
| `app/tci/domain/context.py` | domain | 所属の確認、キャッチアップ・おすすめ・説明・資産ライブラリの組み立て |
| `app/tci/domain/preferences.py` | domain | フィードバック・表示設定、保持日数 |
| `app/tci/domain/onboarding.py` | domain | 30 日プランの組み立て |
| `app/tci/domain/fixtures.py` | domain | 合成データ |
| `app/tci/application/access.py` | application | `AccessGate` |
| `app/tci/application/stores.py` | application | フィードバック・設定ストアの Protocol |
| `app/tci/application/service.py` | application | `ContextService` |
| `app/tci/application/onboarding.py` | application | `OnboardingService` |
| `app/api/routes/tci.py` | api | ルーター、ID、例外の翻訳 |
| `app/infrastructure/persistence/tci.py` | infrastructure | 監査・フィードバック・設定・オンボーディングのストア |
| `app/infrastructure/persistence/models.py:754-809` | infrastructure | テーブル 5 つ |
| `app/commands/tci_feedback_retention.py` | command | 古いフィードバックの削除 |

### 層の図

```mermaid
flowchart TD
  R["api: routes/tci.py<br/>get_gate / get_service / get_onboarding_service"] --> CS["application: ContextService"]
  R --> OS["application: OnboardingService"]
  CS --> G["application: AccessGate"]
  OS --> G
  CS --> CTX["domain: context<br/>find_context / build_brief / all_recommendations / explain / asset_library"]
  OS --> ON["domain: onboarding.build_plan"]
  ON --> CTX
  CTX --> FX["domain: fixtures.SYNTHETIC_TCI_V1（メモリ）"]
  CS -. Protocol .-> FS["infrastructure: SqlAlchemyTciFeedbackStore / PreferenceStore"]
  OS -. Protocol .-> OST["infrastructure: SqlAlchemyTciOnboardingStore"]
  G -. Protocol .-> AS["infrastructure: SqlAlchemyTciAuditStore"]
  FS --> DB[("tci_feedback / tci_preferences")]
  OST --> DB2[("tci_onboarding_own_items / tci_onboarding_checks")]
  AS --> DB3[("tci_audit_events")]
```

## 2.2 権限

### ロール × アクション（`app/tci/domain/governance.py:39-58`）

| アクション | member | admin |
|---|---|---|
| `view_projects` | ○ | × |
| `view_brief` | ○ | × |
| `view_recommendations` | ○ | × |
| `view_explanation` | ○ | × |
| `submit_feedback` | ○ | × |
| `view_feedback` | ○ | × |
| `view_settings` | ○ | × |
| `edit_settings` | ○ | × |
| `view_onboarding` | ○ | × |
| `edit_onboarding` | ○ | × |
| `view_assets` | ○ | × |
| `view_audit` | × | ○ |

ロールは `member` と `admin` の 2 つだけです（`governance.py:19-21`）。PL・リードのロールはありません。

### 所属の規則（データで決まる）

- `find_context(dataset, actor_id, project_id)`（`context.py:66-75`）: actor_id と同じ `member_id` のメンバーがいて、その所属にその案件があり、案件がデータセットにあるときだけ `MemberContext` を返す。それ以外（知らない人・知らない案件・所属していない案件）はすべて None で、区別しません。
- None のとき、サービスは `hidden(action, target_id=project_id)`（`denied`/`not_visible`）を書いて `NotVisibleError` → 404 `TCI_NOT_FOUND`。
- おすすめ id で指す操作（説明・フィードバック）は、自分の全所属案件のおすすめの中から id を探します（`_find_recommendation`、`service.py:73-84`）。他人のおすすめ id は「無い」と同じ扱い。
- 書き込みはすべて actor_id をキーにします。他人を指定する口はありません。

### エンドポイント × アクションと 404 / 403

| エンドポイント | アクション | detail | 404 になる条件 |
|---|---|---|---|
| `GET /tci/me/assets` | `view_assets` | `asset_library` | なし |
| `GET /tci/me/projects` | `view_projects` | なし | なし |
| `GET /tci/projects/{project_id}/brief` | `view_brief` | なし | 所属していない・無い |
| `GET /tci/projects/{project_id}/recommendations` | `view_recommendations` | なし | 同上 |
| `GET /tci/recommendations/{id}/explanation` | `view_explanation` | なし | 自分に出るおすすめに無い |
| `GET /tci/projects/{project_id}/feedback` | `view_feedback` | `feedback` | 所属していない・無い |
| `PUT /tci/recommendations/{id}/feedback` | `submit_feedback` | `feedback` | 自分に出るおすすめに無い |
| `DELETE /tci/recommendations/{id}/feedback` | `submit_feedback` | `feedback_withdrawn` | 同上 |
| `DELETE /tci/me/feedback` | `submit_feedback` | `feedback_withdrawn_all` | なし |
| `GET /tci/me/settings` | `view_settings` | `settings` | なし |
| `PUT /tci/me/settings` | `edit_settings` | `settings` | なし |
| `GET /tci/audit` | `view_audit` | `audit` | なし |
| `GET /tci/projects/{project_id}/onboarding` | `view_onboarding` | `onboarding` | 所属していない・無い |
| `PUT /tci/projects/{project_id}/onboarding/items/{item_id}` | `edit_onboarding` | `onboarding_check` | 所属していない、または item_id がプランに無い |
| `PUT /tci/projects/{project_id}/onboarding/own-items/{item_id}` | `edit_onboarding` | `onboarding_own_saved` | 所属していない |
| `DELETE /tci/projects/{project_id}/onboarding/own-items/{item_id}` | `edit_onboarding` | `onboarding_own_removed` | 所属していない、または自分の項目に無い |
| `DELETE /tci/projects/{project_id}/onboarding` | `edit_onboarding` | `onboarding_reset` | 所属していない |

403 `TCI_FORBIDDEN` は、ロールの権限表に無いとき（admin が member 用の操作、member が監査）だけです。所属の外は常に 404 で、「案件が存在するか」は応答から分かりません。

## 2.3 モジュール設計

### 2.3.1 domain/context.py

| 関数 | シグネチャ | 内容 |
|---|---|---|
| `find_context` | `(dataset, actor_id, project_id) -> MemberContext \| None` | 所属の確認 |
| `projects_of` | `(dataset, actor_id) -> ProjectList` | 自分の所属案件（`project_id` 昇順）。知らない人は空 |
| `usable_source` | `(dataset, source_ref, project_id) -> Source \| None` | 同じ案件の、取り消されておらず期限内の出典だけ |
| `build_brief` | `(dataset, ctx) -> BriefView` | 2.6.2 |
| `recommendation_id` | `(dataset, actor_id, project_id, target) -> str` | `tci-rec-` ＋ SHA-256 の先頭 16 桁 |
| `all_recommendations` | `(dataset, ctx) -> tuple[Recommendation, ...]` | オンボーディング分＋知識分（表示上限の前） |
| `explain` | `(dataset, rec) -> Explanation` | 2.6.4 |
| `asset_library` | `(dataset, actor_id) -> AssetLibrary` | 2.6.5 |

内部: `_evidence(source)`、`_item(dataset, project_id, text, source_ref)`（出典が使えなければ None）、`_block(kind, items, note)`、`_my_tasks(dataset, ctx)`（所属の `task_ids` の順）、`_asset_usable_for(dataset, asset, project_id)`、`_expiry(*dates)`（None 以外の最小）、`_knowledge(...)`、`_onboarding(...)`。

`MemberContext`（`context.py:57-63`。frozen dataclass）: `member`、`membership`、`project`。

### 2.3.2 domain/onboarding.py

| 関数 | シグネチャ | 内容 |
|---|---|---|
| `current_phase` | `(day_number: int \| None) -> PhaseId \| None` | 日数が入る期間 |
| `build_plan` | `(dataset, ctx, own: Sequence[OwnItem], checked: Collection[str]) -> OnboardingPlan` | 2.6.7 |
| `item_ids` | `(plan) -> frozenset[str]` | プランの全項目 id |

内部: `_digest(prefix, record_id)` = `f"{prefix}-{sha256(record_id)[:12]}"`、`_evidence(dataset, project_id, source_ref)`、`_project_items(dataset, ctx)`。

### 2.3.3 domain/preferences.py

- `normalised(kinds) -> tuple[ItemKind, ...]`（`preferences.py:45-47`）: 重複を除き、`ItemKind` の定義順（`knowledge`、`work`）に並べる。

### 2.3.4 application/service.py — `ContextService`

コンストラクタ: `ContextService(dataset: TciDataset, gate: AccessGate, feedback: FeedbackStore, preferences: PreferenceStore, *, now=lambda: datetime.now(UTC))`（`service.py:43-56`）。ルートは `SYNTHETIC_TCI_V1` と SQLAlchemy のストアを渡します（`routes/tci.py:96-102`）。

| メソッド | 認可 | 戻り値 | 例外 |
|---|---|---|---|
| `assets()` | `view_assets`/`asset_library` | `AssetLibrary` | `AccessDeniedError` |
| `projects()` | `view_projects` | `ProjectList` | 同上 |
| `brief(project_id)` | `view_brief`（target=project_id） | `BriefView` | 同上＋`NotVisibleError` |
| `recommendations(project_id)` | `view_recommendations`（target） | `RecommendationList` | 同上 |
| `explanation(recommendation_id)` | `view_explanation`（target） | `Explanation` | 同上 |
| `give_feedback(recommendation_id, label)` | `submit_feedback`/`feedback` | `FeedbackEntry` | 同上 |
| `withdraw_feedback(recommendation_id)` | `submit_feedback`/`feedback_withdrawn` | None | 同上 |
| `withdraw_all_feedback()` | `submit_feedback`/`feedback_withdrawn_all` | None | `AccessDeniedError` |
| `feedback(project_id)` | `view_feedback`/`feedback` | `FeedbackList` | 同上＋`NotVisibleError` |
| `settings()` | `view_settings`/`settings` | `Settings` | `AccessDeniedError` |
| `save_settings(settings)` | `edit_settings`/`settings` | `Settings` | 同上 |

内部: `_visible(action, project_id)`、`_shown_kinds()`（保存が無ければ既定の両方）、`_find_recommendation(action, recommendation_id)`。

`NotVisibleError(LookupError)`（`service.py:38-39`）: 「無い」と「あなたのではない」を区別しない。

### 2.3.5 application/onboarding.py — `OnboardingService`

コンストラクタ: `OnboardingService(dataset, gate, store: OnboardingStore, *, now=...)`（`onboarding.py:48-59`）。

| メソッド | 認可（detail） | 処理 | 例外 |
|---|---|---|---|
| `plan(project_id)` | `view_onboarding`（`onboarding`） | プランを組む | `AccessDeniedError`、`NotVisibleError` |
| `tick(project_id, item_id, done)` | `edit_onboarding`（`onboarding_check`） | プランにある id か確かめ、チェックを付ける／外す | 同上（id がプランに無いと `hidden`＋`NotVisibleError`） |
| `put_own(project_id, item_id, body)` | `edit_onboarding`（`onboarding_own_saved`） | 自分の項目を追加・変更 | 同上＋`OwnItemLimitError` |
| `remove_own(project_id, item_id)` | `edit_onboarding`（`onboarding_own_removed`） | 自分の項目とそのチェックを消す | 同上 |
| `reset(project_id)` | `edit_onboarding`（`onboarding_reset`） | その案件のチェックと自分の項目を全部消す | 同上 |

`OwnItemLimitError(ValueError)`（`onboarding.py:27-28`）。

### 2.3.6 ストアの Protocol

`FeedbackStore`（`stores.py:11-22`）: `put(actor_id, recommendation_id, label, at)`、`remove(actor_id, recommendation_id)`、`remove_all(actor_id)`、`given_by(actor_id, recommendation_ids) -> dict[str, FeedbackLabel]`。
`PreferenceStore`（`stores.py:25-28`）: `shown_kinds(actor_id) -> tuple[ItemKind, ...] | None`、`put_shown_kinds(actor_id, kinds, at)`。
`OnboardingStore`（`onboarding.py:31-44`）: `own_items(actor_id, project_id)`、`checked(actor_id, project_id) -> frozenset[str]`、`put_own(actor_id, project_id, item, at)`、`remove_own(actor_id, project_id, item_id)`、`set_checked(actor_id, project_id, item_id, checked, at)`、`clear(actor_id, project_id)`。

SQLAlchemy の実装（`app/infrastructure/persistence/tci.py`）:

| クラス | メソッドと動き |
|---|---|
| `SqlAlchemyTciAuditStore`（20-41） | `append`（1 件 commit）、`list_recent(limit)`（`occurred_at` 降順、`event_id` 降順） |
| `SqlAlchemyTciFeedbackStore`（44-106） | `put`（あれば上書き＋`updated_at` 更新）、`remove`（無ければ何もしない）、`remove_all`（actor の全行）、`count_older_than(cutoff)`、`delete_older_than(cutoff)`（commit しない。コマンドが commit）、`given_by`（id 一覧で絞る。空なら DB に問い合わせない） |
| `SqlAlchemyTciPreferenceStore`（109-129） | `shown_kinds`（行が無ければ None。`","` 区切りを分解し `normalised`）、`put_shown_kinds`（`normalised` して `","` で連結、上書き） |
| `SqlAlchemyTciOnboardingStore`（132-212） | `own_items`（`created_at`、`item_id` 昇順）、`checked`、`put_own`（あれば `phase`・`text` を更新。`created_at` は変えない）、`remove_own`（項目とそのチェックを消す）、`set_checked`（真で行を作り、偽で行を消す。冪等）、`clear`（案件のチェックと自分の項目を全部消す） |

## 2.4 データ設計

### 2.4.1 列挙

| 列挙 | 値 | 出典 |
|---|---|---|
| `ReuseRights` | `permitted`、`requires_approval`、`not_permitted`、`unknown` | `enums.py:4-10` |
| `Purpose` | `team_context` | `enums.py:13-16` |
| `AssetKind` | `document`、`template`、`agent` | `enums.py:19-22` |
| `BlockKind` | `goal_and_context`、`my_assignments`、`decisions`、`must_read`、`review_method`（この順に表示） | `enums.py:25-32` |
| `ItemKind` | `knowledge`、`work` | `enums.py:35-37` |
| `ReasonCode` | `KNOWLEDGE_REUSE`、`TASK_SKILL_RELEVANCE`、`PROJECT_ONBOARDING`（値も大文字） | `enums.py:40-45` |
| `TciRole` | `member`、`admin` | `governance.py:19-21` |
| `TciAction` | `view_projects`、`view_brief`、`view_recommendations`、`view_explanation`、`submit_feedback`、`view_feedback`、`view_settings`、`edit_settings`、`view_onboarding`、`edit_onboarding`、`view_assets`、`view_audit` | `governance.py:24-36` |
| `FeedbackLabel` | `useful`、`not_needed`、`wrong_info` | `preferences.py:20-23` |
| `PhaseId` | `days_1_3`、`days_4_7`、`days_8_14`、`days_15_30` | `onboarding.py:38-42` |
| `ItemOrigin` | `project`、`own` | `onboarding.py:59-61` |

### 2.4.2 文脈データ（`models.py`）

| モデル | フィールド（型・既定） | 補足 |
|---|---|---|
| `Source`（9-21） | `source_ref`、`project_id`、`title: Text`、`version: Identifier`、`updated_at: date`、`valid_until: date \| None = None`、`revoked=False` | `is_usable(as_of)`: 取り消し無し、かつ期限が無いか `valid_until >= as_of` |
| `Decision`（24-27） | `decision_id`、`text: Text`、`source_ref` | |
| `Role`（30-35） | `role_id`、`project_id`、`title`、`responsibility`、`source_ref` | |
| `Task`（38-45） | `task_id`、`project_id`、`title`、`role_id`、`review_role_id=None`、`skill_ids=()`、`source_ref` | |
| `Project`（48-58） | `project_id`、`name`、`goal`、`goal_source_ref`、`context`、`context_source_ref`、`review_method`、`review_source_ref`、`decisions=()`、`must_read_refs=()` | |
| `Membership`（61-65） | `project_id`、`joined_on: date`、`role_ids=()`、`task_ids=()` | |
| `Member`（68-70） | `member_id`、`memberships=()` | |
| `Asset`（73-92） | `asset_id`、`project_id`、`name`、`kind: AssetKind`、`task_ids=()`、`skill_ids=()`、`reuse_rights`、`purposes=()`、`valid_until=None`、`source_ref` | 所有者は持たない。`is_usable(as_of)`: `permitted` かつ `team_context` を含み期限内 |
| `TciDataset`（95-103） | `policy_version`、`as_of: date`、`projects`、`roles`、`tasks`、`members`、`sources`、`assets` | |

### 2.4.3 画面モデル（`views.py`）

| モデル | フィールド |
|---|---|
| `ProjectLabel`（14-16） | `project_id`、`name` |
| `ProjectList`（19-23） | `projects`、`data_class="synthetic"`、`mode="shadow"`、`disclaimer` |
| `EvidenceRef`（26-30） | `source_ref`、`title`、`version`、`updated_at` |
| `BriefItem`（33-36） | `text`、`evidence`、`access_scope="same_project_member"` |
| `BriefBlock`（39-44） | `kind`、`title`、`items`、`unknown: bool`、`note: str \| None = None` |
| `BriefView`（47-57） | `project_id`、`project_name`、`blocks`、`unknown_fields: tuple[BlockKind]`、`policy_version`、`as_of`、`access_scope`、`data_class`、`mode`、`disclaimer` |
| `Recommendation`（60-74） | `recommendation_id`、`item_kind`、`project_id`、`target_ref`、`title`、`item_label`、`reuse_status: str \| None`、`reason_codes`、`reason_text`、`task_id: \| None`、`task_title: \| None`、`evidence`、`permission_scope="same_project_member"`、`expires_at: date \| None`（既定値なし。必須） |
| `RecommendationList`（77-87） | `project_id`、`items`、`has_more: bool`、`policy_version`、`as_of`、`hidden=()`、`data_class`、`mode`、`disclaimer` |
| `Explanation`（90-98） | `recommendation`、`why: tuple[Text]`、`unknown_fields: tuple[Text]`、`policy_version`、`as_of`、`data_class`、`mode`、`disclaimer` |
| `LibraryAsset`（101-113） | `asset_id`、`project_id`、`project_name`、`name`、`kind`、`item_label`、`reuse_status`（常に `permitted`）、`evidence`、`expires_at`、`permission_scope` |
| `AssetLibrary`（116-124） | `items`、`policy_version`、`as_of`、`data_class`、`mode`、`disclaimer` |

`disclaimer` の既定値は `SYNTHETIC_DISCLAIMER + SHADOW_DISCLAIMER` =「これは架空データです。実在の人物・案件・資料の評価ではありません。Shadow Mode: 画面に出すだけで、配置・評価・承認には使いません。」（`views.py:8-9`）。

### 2.4.4 フィードバック・設定（`preferences.py`）

| モデル | フィールド |
|---|---|
| `FeedbackBody`（26-27） | `label: FeedbackLabel` |
| `FeedbackEntry`（30-32） | `recommendation_id`、`label` |
| `FeedbackList`（35-38） | `project_id`、`entries`、`data_class="synthetic"` |
| `Settings`（50-58） | `shown_kinds: tuple[ItemKind] = (knowledge, work)`。検証時に `normalised`。空の組も通る |

### 2.4.5 30 日プラン（`onboarding.py`）

| 型・モデル | 内容 |
|---|---|
| `ItemId` | 正規表現 `^[a-z]+(-[0-9a-f]{12,16})?$` |
| `OwnItemId` | 正規表現 `^own-[0-9a-f]{16}$` |
| `OwnText` | 前後空白除去・1〜80 文字 |
| `OwnItem`（64-67） | `item_id: OwnItemId`、`phase: PhaseId`、`text: OwnText` |
| `OwnItemBody`（70-72） | `phase`、`text` |
| `CheckBody`（75-76） | `done: bool` |
| `PlanItem`（79-85） | `item_id: ItemId`、`origin`、`label: Text`、`detail: Text \| None = None`、`evidence=()`、`done=False` |
| `PlanPhase`（88-94） | `phase`、`first_day`、`last_day`、`current: bool`、`items`、`note=None` |
| `OnboardingPlan`（97-111） | `project_id`、`project_name`、`joined_on`、`day_number: int \| None`、`within_window: bool`、`phases`、`own_items_left: int`、`policy_version`、`as_of`、`note=PRIVATE_NOTE`、`access_scope="self_only"`、`data_class`、`mode`、`disclaimer` |

### 2.4.6 監査イベント

`TciAuditEvent`（`governance.py:75-85`）。形は 0.3 のとおり。

### 2.4.7 テーブル（`models.py:754-809`）

| テーブル | 主キー | 列 |
|---|---|---|
| `tci_audit_events` | `event_id` String(80) | `occurred_at`（索引）、`actor_id` String(64)（索引）、`payload` Text |
| `tci_feedback` | (`actor_id` String(64), `recommendation_id` String(64)) | `label` String(16)、`updated_at` |
| `tci_preferences` | `actor_id` String(64) | `shown_kinds` String(64)（`knowledge,work` のような連結）、`updated_at` |
| `tci_onboarding_own_items` | (`actor_id` 64, `project_id` 64, `item_id` String(80)) | `phase` String(16)、`text` String(80)、`created_at` |
| `tci_onboarding_checks` | (`actor_id`, `project_id`, `item_id` 80) | `checked_at`。行がある＝チェック済み |

マイグレーション: `20261127_0014_tci_audit_events.py`、`20261128_0015_tci_feedback_and_preferences.py`、`20261202_0019_tci_onboarding.py`。

### 2.4.8 合成データ（`fixtures.py`）

- `AS_OF = 2026-11-17`、`POLICY_VERSION = "tci-policy-1"`、`ONBOARDING_DAYS = 30`（22-24）。基準日は実際の今日ではなく固定です。
- 案件: `project-demo-a`（AI 設計プロジェクト（架空））、`project-demo-b`（別案件（架空））。
- メンバー（204-249）:

| member_id | 案件 | 参加日 | 役割 | タスク |
|---|---|---|---|---|
| `member-demo-01` | a | 2026-06-01 | `role-a-design` | `task-a-1`、`task-a-3` |
| `member-demo-02` | a | 2026-08-01 | `role-a-review` | `task-a-2` |
| `member-demo-03` | a | 2026-11-10 | `role-a-customer` | `task-a-4` |
| `member-demo-04` | b | 2026-09-01 | `role-b-1` | `task-b-1` |

- 出典の例外: `src-a-dec-2` と `src-asset-revoked` は取り消し、`src-a-must-2` は 2026-10-31 で期限切れ。
- 資産（279-362）: 使えるのは `asset-design-template`（期限 2027-03-31）、`asset-review-checklist`、`asset-customer-faq`、`asset-b-memo`。使えないもの: `asset-restricted-deck`（not_permitted）、`asset-draft-agent`（requires_approval）、`asset-old-guide`（期限切れ）、`asset-no-purpose`（目的なし）、`asset-unknown-rights`（unknown）、`asset-revoked-source`（出典取り消し）。

## 2.5 API 設計

すべて `/api/v1` の下。例外は各ルートで個別に捕まえます（`AccessDeniedError` → 403 `TCI_FORBIDDEN`、`NotVisibleError` → 404 `TCI_NOT_FOUND`、`OwnItemLimitError` → 409 `TCI_ONBOARDING_LIMIT`）。

| # | メソッド | パス | 権限 | 要求本文 | 応答 | エラー | 出典 |
|---|---|---|---|---|---|---|---|
| 1 | GET | `/tci/me/assets` | `view_assets` | なし | 200 `AssetLibrary` | 403 | 124-130 |
| 2 | GET | `/tci/me/projects` | `view_projects` | なし | 200 `ProjectList` | 403 | 133-138 |
| 3 | GET | `/tci/projects/{project_id}/brief` | `view_brief` | なし | 200 `BriefView` | 403、404 | 141-148 |
| 4 | GET | `/tci/projects/{project_id}/recommendations` | `view_recommendations` | なし | 200 `RecommendationList` | 403、404 | 151-158 |
| 5 | GET | `/tci/recommendations/{recommendation_id}/explanation` | `view_explanation` | なし | 200 `Explanation` | 403、404 | 161-168 |
| 6 | GET | `/tci/projects/{project_id}/feedback` | `view_feedback` | なし | 200 `FeedbackList` | 403、404 | 171-178 |
| 7 | PUT | `/tci/recommendations/{recommendation_id}/feedback` | `submit_feedback` | `{"label":"useful"}` | 200 `FeedbackEntry` | 403、404、422 | 181-188 |
| 8 | DELETE | `/tci/recommendations/{recommendation_id}/feedback` | `submit_feedback` | なし | 204 | 403、404 | 191-200 |
| 9 | DELETE | `/tci/me/feedback` | `submit_feedback` | なし | 204 | 403 | 203-208 |
| 10 | GET | `/tci/me/settings` | `view_settings` | なし | 200 `Settings` | 403 | 211-216 |
| 11 | PUT | `/tci/me/settings` | `edit_settings` | `{"shownKinds":["knowledge"]}` | 200 `Settings` | 403、422 | 219-224 |
| 12 | GET | `/tci/audit?limit=` | `view_audit` | なし | 200 `{events}` | 403、422 | 227-233 |
| 13 | GET | `/tci/projects/{project_id}/onboarding` | `view_onboarding` | なし | 200 `OnboardingPlan` | 403、404 | 252-259 |
| 14 | PUT | `/tci/projects/{project_id}/onboarding/items/{item_id}` | `edit_onboarding` | `{"done":true}` | 200 `OnboardingPlan` | 403、404、422 | 262-271 |
| 15 | PUT | `/tci/projects/{project_id}/onboarding/own-items/{item_id}` | `edit_onboarding` | `{"phase":"days_1_3","text":"..."}` | 200 `OnboardingPlan` | 403、404、409、422 | 274-285 |
| 16 | DELETE | `/tci/projects/{project_id}/onboarding/own-items/{item_id}` | `edit_onboarding` | なし | 204 | 403、404、422 | 288-298 |
| 17 | DELETE | `/tci/projects/{project_id}/onboarding` | `edit_onboarding` | なし | 204 | 403、404 | 301-308 |

計 17 本。

補足:
- #7 は同じ人・同じおすすめへの 2 回目以降は上書き（ラベルと `updated_at`）。応答はおすすめ id とラベル。
- #8 は「無いものの取り消し」でもエラーにしない（おすすめ自体が見えなければ 404）。
- #9 はその人のフィードバックを全案件分消す。
- #11 は自分の設定だけ。空の配列も保存でき、そのときおすすめは 0 件になる。
- #12 の `limit` は 1〜200、既定 100。
- #15・#16 の `item_id` は path で `^own-[0-9a-f]{16}$`（`routes/tci.py:241`）。合わなければ 422 `INVALID_REQUEST`。id はクライアントが決める。#14 の `item_id` には path の制約が無く、プランにあるかどうかだけで判定。
- #15 は同じ id なら変更（数は増えない）。新しい id で既に 10 件あれば 409 `TCI_ONBOARDING_LIMIT`（「You can add up to 10 items of your own to one project.」）。
- #14・#15 の応答は、変更後のプラン全体。

## 2.6 処理設計

### 2.6.1 所属の解決

1. `require(action, ...)` で監査（allowed / denied）。denied なら 403。
2. `find_context(dataset, actor_id, project_id)`:
   1. `member_id == actor_id` のメンバーを探す。無ければ None。
   2. 所属の中から `project_id` が一致するものを探す。
   3. データセットの案件から同じ id を探す。
   4. 所属と案件の両方があれば `MemberContext`、なければ None。
3. None なら `hidden`（denied/`not_visible`、target は project_id）→ 404。

### 2.6.2 キャッチアップ（brief）の組み立て（`build_brief`、`context.py:131-178`）

文はすべて「同じ案件の、使える出典」があるときだけ出します。出典の無い文は出しません。

1. `goal_and_context`（目的・背景）: 案件の `goal`（出典 `goal_source_ref`）と `context`（出典 `context_source_ref`）。
2. `my_assignments`（あなたの担当）:
   1. 所属の `role_ids` の順に、同じ案件の役割があれば「`{title}: {responsibility}`」（出典 = 役割の出典）。
   2. `_my_tasks`（所属の `task_ids` の順、同じ案件のタスクだけ）ごとに「担当タスク: `{title}`」。レビュー役割があれば「（レビュー担当: `{役割の title}`）」を付ける。
3. `decisions`（決まっていること）: 案件の決定ごとに文。取り消された出典の決定は出ない（合成データでは `dec-a-2`）。
4. `must_read`（必読資料）: `must_read_refs` のうち使える出典の題名。期限切れ（`src-a-must-2`）は出ない。
5. `review_method`（レビューの方法）: `review_method`（出典 `review_source_ref`）。
6. 各ブロックで項目が 0 件なら `unknown=true`、`note = "情報未確認（<理由>）"`。理由の文: 目的・背景「出典のある目的・背景がありません」、担当「担当の出典がありません」、決定「出典のある決定がありません」、必読「有効な必読資料がありません」、レビュー「出典のあるレビュー方法がありません」。
7. `unknown_fields` = `unknown` のブロックの種類。`policy_version`・`as_of` はデータセットの値。

ブロックの題名（`BLOCK_TITLE`、`context.py:40-46`）: 目的・背景、あなたの担当、決まっていること、必読資料、レビューの方法。

### 2.6.3 おすすめの組み立て（`all_recommendations`、`context.py:275-278`）

順番は「オンボーディング分」→「知識分」です。並べ替えに点数は使いません。

オンボーディング分（`_onboarding`、245-272）:
1. `joined_on <= as_of <= joined_on + 30 日`（`ONBOARDING_DAYS`）のときだけ。
2. `must_read_refs` の順に、使える出典ごとに 1 件: `item_kind=work`、`item_label="必読資料"`、`reuse_status=None`、`reason_codes=(PROJECT_ONBOARDING,)`、`reason_text`「案件に新しく参画したため、まず読む資料です。」、タスクなし、`expires_at = 出典の valid_until`。

知識分（`_knowledge`、201-242）:
1. 資産を `asset_id` 昇順に見る。
2. 資産がこの案件のもので、`is_usable`（permitted・team_context・期限内）で、資産の出典が使えるときだけ候補。
3. 自分のタスクのうち、資産の `task_ids` に入る最初のタスク（`by_task`）と、スキルが重なる最初のタスク（`by_skill`）を探す。どちらも無ければ出さない。
4. 理由コード: `by_task` があれば `KNOWLEDGE_REUSE`、`by_skill` があれば `TASK_SKILL_RELEVANCE`（両方なら両方）。
5. 表示に使うタスクは `by_task`、無ければ `by_skill`。`reason_text` は理由ごとの文（`REASON_TEXT`、48-52）をタスク名で埋め、空白でつなぐ。
6. `item_kind=knowledge`、`item_label`（`document`→「資料」、`template`→「テンプレート」、`agent`→「Agent」）、`reuse_status=permitted`、`expires_at` = 資産と出典の期限の早い方。
7. 自分のタスクの順（所属の `task_ids` の順）、同じなら `target_ref`（資産 id）昇順。

おすすめ id（`recommendation_id`、181-186）: `sha256("{policy_version}|{actor_id}|{project_id}|{target}")` の先頭 16 桁に `tci-rec-` を付ける。同じ人・案件・対象・方針版なら同じ id。秘密ではありません。

一覧（`ContextService.recommendations`、`service.py:99-119`）:
1. `require`、所属の解決。
2. 表示設定の種類（無ければ `knowledge, work` の両方）に入るものだけを候補にする。
3. 自分が付けたフィードバックを読む。`wrong_info` を付けたものは `items` から外し、`hidden` に入れる（自分の一覧からだけ外れる。取り消せば戻る）。
4. `items` は先頭 `MAX_SHOWN = 5` 件。`has_more = (外す前ではなく wrong_info を除いた件数) > 5`。`hidden` は件数制限なし。

### 2.6.4 説明（`explain`、`context.py:281-296`）

`why` は 5 行の固定書式:
1. 「何が: `{item_label}`「`{title}`」」
2. 「なぜ: `{reason_text}`」
3. 「誰に: あなた（この案件の参加者）に、あなたの担当から」
4. 「いつ: `{as_of の ISO 日付}` 時点」
5. 「どの情報に基づいて: `{出典の題名}`（版 `{version}`）」を「、」でつなぐ。

`unknown_fields` は知識分だけ「資料の中身が今の作業に合うかは、出典を開いて確認してください。」、オンボーディング分は空。

おすすめは id で探します。自分の全所属案件の `all_recommendations`（表示設定や `wrong_info` の除外の前）から探すので、表示設定で隠した種類のおすすめも説明・フィードバックの対象になります。

### 2.6.5 資産ライブラリ（`asset_library`、`context.py:299-333`）

1. 自分の所属案件の集合を作る。
2. 資産ごとに、所属案件のもので、案件がデータセットにあり、`_asset_usable_for` が出典を返すものだけ残す。
3. `LibraryAsset` を作る（`expires_at` は資産と出典の期限の早い方）。
4. `(project_id, kind, name, asset_id)` で並べる。使えないものは数も含めて一切出さない。

### 2.6.6 フィードバックと保持

- 保存: `(actor_id, recommendation_id)` を主キーに 1 行。上書き。
- 一覧（`feedback(project_id)`）: その案件の全おすすめ id（表示設定の前）で絞り、自分の分だけを id 昇順で返す。
- 個別の取り消し・全部の取り消し: 自分の分だけ消す。
- 保持: `RETENTION_DAYS = 90`（暫定、`preferences.py:17`）。API は期限で消さない。運用者のコマンドで消す:
  - `python -m app.commands.tci_feedback_retention purge [--days N] [--commit --operator ID]`（`app/commands/tci_feedback_retention.py`）。
  - 既定は試行（dry run）。`cutoff = 今 - N 日`、`updated_at < cutoff` の件数を表示するだけ。
  - `--days` が 1 未満 → 終了コード 1。`--commit` には `--operator`（1〜64 文字、英数字と `_.:@-`）が必要。無ければ 1。
  - 対象 0 件なら何もしない。消すときは 1 トランザクションで消し commit。DB が拒否したら rollback して終了コード 2。
  - ログには operator・件数・日数だけ。誰の何への反応かは読まない。
- 表示設定・30 日プランのチェックや自分の項目には保持期間の処理がありません（12 章）。

### 2.6.7 30 日プランの組み立て（`build_plan`、`onboarding.py:201-256`）

日数:
1. `day_number = (dataset.as_of - joined_on).days + 1`。1 未満（参加日より前）なら None。基準日は合成データの `AS_OF`（2026-11-17）で、実際の今日ではない。
2. `current_phase(day_number)`: `PHASE_DAYS` の範囲に入る期間。31 日目以降や None なら None（どの期間も `current=false`）。
3. `within_window = day_number が None でなく 30 以下`。

期間（`PHASE_DAYS`、45-50）:

| PhaseId | 日 |
|---|---|
| `days_1_3` | 1〜3 |
| `days_4_7` | 4〜7 |
| `days_8_14` | 8〜14 |
| `days_15_30` | 15〜30 |

案件由来の項目（`_project_items`、132-189）。出典が使えないものは載せません。

| 期間 | item_id | label | detail | 出典 |
|---|---|---|---|---|
| 1〜3 日 | `goal` | 案件の目的を読む | なし | `goal_source_ref` |
| 1〜3 日 | `context` | 案件の背景を読む | なし | `context_source_ref` |
| 1〜3 日 | `must-<12桁>` | 必読資料を読む | 資料の題名 | 必読の出典 |
| 1〜3 日 | `role-<12桁>` | 自分の役割を確認する | 役割名 | 役割の出典 |
| 4〜7 日 | `task-<12桁>` | 担当タスクを確認する | タスク名 | タスクの出典 |
| 4〜7 日 | `review` | レビューの方法を確認する | なし | `review_source_ref` |
| 8〜14 日 | `decision-<12桁>` | 決まっていることを確認する | 決定の文 | 決定の出典 |
| 15〜30 日 | （案件由来の項目なし） | | | |

`<12桁>` は元の id（出典 ref・役割 id・タスク id・決定 id）の SHA-256 の先頭 12 桁。元の id そのものは載りません。

組み立て:
1. 期間ごとに、案件由来の項目（上の順）→ 自分で足した項目（保存順 = `created_at`、`item_id`）を並べる。
2. 各項目の `done` は、チェック済みの id 集合に入っているか。
3. 項目が 0 件の期間には `note = EMPTY_PHASE`（「この期間の項目は、あなたが決めます。下から足せます。」）。15〜30 日は自分の項目が無ければ必ずこの文になる。
4. `own_items_left = max(0, 10 - 自分の項目数)`。

「期限（due date）」という値はありません。各期間の日の範囲（`first_day`・`last_day`）と、今日がどの期間か（`current`）だけを返します。

### 2.6.8 チェック・自分の項目の操作

- チェック（`tick`）: プランを組み直し、`item_ids(plan)` に無い id は `hidden`＋404。あれば `set_checked`（真で行を作る、偽で消す）。
- 自分の項目の保存（`put_own`）: 既にある id なら変更。無い id で既に `MAX_OWN_ITEMS = 10` 件あれば 409。監査は allowed のあとに上限で拒否されるので、上限超過は監査上「allowed」に見える。
- 自分の項目の削除（`remove_own`）: 自分の項目に無ければ `hidden`＋404。あれば項目とそのチェックを消す。
- やり直し（`reset`）: その案件の自分のチェックと自分の項目を全部消す。案件由来の項目は消えない（データから毎回組み立てるため）。

## 2.7 シーケンス

### 2.7.1 キャッチアップを開き、おすすめにフィードバックする

```mermaid
sequenceDiagram
  autonumber
  actor M as member (member-demo-01)
  participant R as routes/tci.py
  participant CS as ContextService
  participant G as AccessGate
  participant C as domain/context
  participant FB as SqlAlchemyTciFeedbackStore
  participant PR as SqlAlchemyTciPreferenceStore

  M->>R: GET /tci/me/projects
  R->>CS: projects()
  CS->>G: require(view_projects)
  CS->>C: projects_of(dataset, actor)
  R-->>M: 200 ProjectList

  M->>R: GET /tci/projects/project-demo-a/brief
  R->>CS: brief(project_id)
  CS->>G: require(view_brief, target)
  CS->>C: find_context
  alt 所属していない／無い
    CS->>G: hidden(view_brief, not_visible)
    R-->>M: 404 TCI_NOT_FOUND
  else
    CS->>C: build_brief（出典の使える文だけ）
    R-->>M: 200 BriefView
  end

  M->>R: GET /tci/projects/project-demo-a/recommendations
  R->>CS: recommendations(project_id)
  CS->>PR: shown_kinds(actor)
  CS->>C: all_recommendations(dataset, ctx)
  CS->>FB: given_by(actor, ids)
  CS->>CS: wrong_info を hidden へ、items は先頭 5 件
  R-->>M: 200 RecommendationList

  M->>R: GET /tci/recommendations/{recId}/explanation
  R->>CS: explanation(recId)
  CS->>C: 全所属案件のおすすめから id を探す → explain
  R-->>M: 200 Explanation

  M->>R: PUT /tci/recommendations/{recId}/feedback {label: wrong_info}
  R->>CS: give_feedback(recId, wrong_info)
  CS->>G: require(submit_feedback, detail=feedback)
  CS->>CS: _find_recommendation
  CS->>FB: put(actor, recId, wrong_info, now)
  R-->>M: 200 FeedbackEntry
  Note over M,CS: 次の一覧では hidden に移る
```

### 2.7.2 30 日プランのチェック

```mermaid
sequenceDiagram
  autonumber
  actor M as member (member-demo-03)
  participant R as routes/tci.py
  participant OS as OnboardingService
  participant G as AccessGate
  participant ON as domain/onboarding
  participant ST as SqlAlchemyTciOnboardingStore

  M->>R: GET /tci/projects/project-demo-a/onboarding
  R->>OS: plan(project_id)
  OS->>G: require(view_onboarding, detail=onboarding)
  OS->>ST: own_items / checked
  OS->>ON: build_plan（day_number = as_of - joined + 1 = 8 → days_8_14）
  R-->>M: 200 OnboardingPlan

  M->>R: PUT .../onboarding/items/goal {done: true}
  R->>OS: tick(project_id, "goal", true)
  OS->>G: require(edit_onboarding, detail=onboarding_check)
  OS->>ON: build_plan → item_ids
  alt id がプランに無い
    OS->>G: hidden(edit_onboarding)
    R-->>M: 404 TCI_NOT_FOUND
  else
    OS->>ST: set_checked(actor, project, "goal", true, now)
    OS->>ON: build_plan
    R-->>M: 200 OnboardingPlan (goal.done = true)
  end

  M->>R: PUT .../onboarding/own-items/own-0123456789abcdef {phase, text}
  R->>OS: put_own(...)
  alt 新しい id で既に 10 件
    R-->>M: 409 TCI_ONBOARDING_LIMIT
  else
    OS->>ST: put_own
    R-->>M: 200 OnboardingPlan
  end
```

## 2.8 状態遷移（30 日プランの項目）

案件由来の項目の「有無」はデータで決まり、メンバーが変えられるのはチェックだけです。自分の項目は作成・変更・削除ができます。

```mermaid
stateDiagram-v2
  state "案件由来の項目" as P {
    [*] --> 未チェック: 出典が使える（プランに載る）
    未チェック --> チェック済み: PUT items/{id} done=true（行を作る）
    チェック済み --> 未チェック: PUT items/{id} done=false（行を消す）
    チェック済み --> 未チェック: DELETE onboarding（やり直し）
  }
  state "自分の項目" as O {
    [*] --> 未チェック_own: PUT own-items/{id}（10 件まで）
    未チェック_own --> 未チェック_own: PUT own-items/{id}（phase・text の変更）
    未チェック_own --> チェック済み_own: PUT items/{id} done=true
    チェック済み_own --> 未チェック_own: PUT items/{id} done=false
    未チェック_own --> [*]: DELETE own-items/{id} / DELETE onboarding
    チェック済み_own --> [*]: DELETE own-items/{id}（チェックも消える） / DELETE onboarding
  }
```

注意: 出典が取り消されて案件由来の項目がプランから消えても、`tci_onboarding_checks` の行は残ります（表示には出ない）。同じ id の項目がプランに戻れば、チェック済みとして表示されます。

## 2.9 監査とエラー処理

### 2.9.1 監査

- 保存先 `tci_audit_events`。形は 0.3。見せた内容・項目の文・チェックの有無は入りません。
- detail の値: `asset_library`、`feedback`（`give_feedback` と `feedback` の両方）、`feedback_withdrawn`、`feedback_withdrawn_all`、`settings`（閲覧と保存の両方）、`audit`、`onboarding`、`onboarding_check`、`onboarding_own_saved`、`onboarding_own_removed`、`onboarding_reset`、`not_visible`。`projects`・`brief`・`recommendations`・`explanation` は detail なし。
- target_id: 案件 id かおすすめ id。オンボーディングの `hidden` の target は案件 id（項目 id は入れない）。

### 2.9.2 エラーコード

| code | HTTP | 発生箇所 |
|---|---|---|
| `TCI_AUTH_NOT_CONFIGURED` | 401 | 本番で認証未設定、oidc で認証器無し |
| `AUTHENTICATION_REQUIRED` | 401 | oidc でトークン不正 |
| `TCI_ROLE_NOT_GRANTED` | 403 | oidc でロール未付与・不正 |
| `TCI_ROLE_REQUIRED` | 400 | oidc で複数ロール・ヘッダー無し |
| `TCI_IDENTITY_REQUIRED` | 401 | demo でヘッダー欠落 |
| `TCI_ROLE_INVALID` | 400 | demo でロール・actor が不正 |
| `TCI_FORBIDDEN` | 403 | 権限表に無いアクション |
| `TCI_NOT_FOUND` | 404 | 所属外・無い案件、自分に出ないおすすめ、プランに無い項目、自分の項目に無い id |
| `TCI_ONBOARDING_LIMIT` | 409 | 自分の項目が 10 件を超える |
| `INVALID_REQUEST` | 422 | 本文・path（own-item id）・`limit`・ヘッダー長の検証 |
| `NOT_FOUND` | 404 | フラグ off |
| `INTERNAL_ERROR` | 500 | 未処理例外 |

## 2.10 定数・設定値

| 名前 | 値 | 出典 |
|---|---|---|
| `NETWORK_COMPASS_TCI` | 真偽（既定 off） | `app/settings.py:201` |
| `NETWORK_COMPASS_TCI_AUTH` / `_ROLE_MAP` | `demo`/`oidc` / `group=role,...` | `app/settings.py:213,230` |
| `MAX_SHOWN` | 5 | `context.py:38` |
| `ONBOARDING_DAYS` | 30（おすすめのオンボーディング期間） | `fixtures.py:24` |
| `WINDOW_DAYS` | 30（プランの期間） | `onboarding.py:29` |
| `MAX_OWN_ITEMS` | 10（1 案件あたり） | `onboarding.py:28` |
| `OwnText` の長さ | 1〜80 | `onboarding.py:56` |
| `RETENTION_DAYS`（フィードバック） | 90（暫定） | `preferences.py:17` |
| `AS_OF` / `POLICY_VERSION` | 2026-11-17 / `tci-policy-1` | `fixtures.py:22-23` |
| `ACCESS_SCOPE` | `same_project_member` | `views.py:10` |
| `UNKNOWN_TEXT` | 情報未確認 | `views.py:11` |
| `PRIVATE_NOTE` | 「このチェックは、あなただけのものです。PL・管理者を含め、ほかの人には見えず、評価や配置には使われません。」 | `onboarding.py:31-34` |
| おすすめ id | `tci-rec-` ＋ 16 桁 | `context.py:181-186` |
| 項目 id の digest | 12 桁 | `onboarding.py:114-115` |
| 監査 id | `tci-audit-` ＋ 32 桁 | `access.py:34` |
| 監査の `limit` | 1〜200、既定 100 | `routes/tci.py:228` |
| 保持コマンドの終了コード | 0 正常、1 使い方、2 DB 拒否。`MIN_DAYS = 1` | `tci_feedback_retention.py:23-25` |

## 2.11 試験との対応（`services/api/tests/tci/`）

| ファイル | 試験数 | 内容 |
|---|---|---|
| `test_context.py` | 38 | 所属・キャッチアップ・おすすめ・説明 |
| `test_member_state.py` | 52 | フィードバック・表示設定（本人だけ） |
| `test_onboarding.py` | 40 | 30 日プラン・チェック・自分の項目 |
| `test_api.py` | 18 | フラグ・ID・存在の秘匿・監査・JSON の形 |
| `test_service.py` | 6 | 表示上限・監査 |
| `test_asset_library.py` | 8 | 資産ライブラリ |
| `test_tci_feedback_retention.py` | 10 | 保持コマンド |
| `test_settings.py` | 7 | 設定 |
| `test_schema_forbidden_fields.py` | 6 | 禁止フィールドが無いこと |
| `test_boundary.py` | 4 | 他コンテキストを読まないこと |
| `test_tste_alignment.py` | 4 | TSTE デモとの id の整合 |
| `test_acceptance_traceability.py` | 6 | 受け入れ表 |
| `memory.py` | — | メモリ上のストア |

## 2.12 コードから読み取れない点・気づいた不整合

1. **おすすめのオンボーディング期間と 30 日プランの期間が 1 日ずれる。** おすすめは `joined <= as_of <= joined + 30 日`（31 日目まで）、プランの `within_window` は `day_number <= 30`。定数も `ONBOARDING_DAYS`（fixtures）と `WINDOW_DAYS`（onboarding）に分かれています。
2. **基準日が固定（`AS_OF = 2026-11-17`）。** 「今日がどの期間か」も期限切れの判定も、実際の日付ではなくデータセットの日付で決まります。
3. **path の `project_id` が 64 文字を超えると、監査イベントの `target_id` の検証で `ValidationError` になり、TCI のルートはこれを捕まえないので 500 `INTERNAL_ERROR` になる見込み**です（DFI では 422）。実行しての確認はしていません（要確認）。おすすめ id でも同じ。
4. **`PUT .../onboarding/items/{item_id}` には path の形の制約が無い**（own-items には `^own-...$` がある）。長い id は 3 と同じ扱いになりえますが、監査の target は案件 id なので項目 id の長さでは落ちないはずです（要確認）。
5. **保持期間の処理はフィードバックだけ。** 表示設定（`tci_preferences`）・プランのチェック・自分の項目には期限による削除がありません。
6. ~~**取り消された出典の項目のチェック行が残る**（2.8 の注意）。~~ 2026-12-29 に直した。計画を組むとき、計画に無い項目のチェックを消す（`forget_checks`）。出典が戻っても、項目はチェック無しで出る。
7. **自分の項目の上限超過（409）は、監査では `allowed` として残る**（`require` が先に記録するため）。
8. **`has_more` は表示設定と `wrong_info` を除いたあとの件数で判断し、`hidden` は上限なしで全件返す。**
9. ~~**説明・フィードバックは、表示設定で隠した種類のおすすめにも使える**（id 検索が設定の前の全件を見るため）。~~ 2026-12-29 に直した。隠した種類は説明も新しい反応も 404（`TCI_NOT_FOUND`）。すでにした反応の取り消しはできる。
10. **admin も含め、案件横断のフィードバックの集計手段はない**（意図どおりと思われるが、運用で件数を知る手段は保持コマンドの件数表示だけ）。
11. **フィードバックの一覧 `FeedbackList` には `mode`・`disclaimer` が無い**（他の応答モデルには有る）。

---

# 第3部 Learning Journal

## 3.1 範囲と構成

メンバーが自分のために書く「学んだこと」と「次の一歩」の記録です。本人以外（リード・メンター・チーム・管理者）は読めません。ツールは中身を読まず、点数・要約・集計もしません（`app/journal/domain/entry.py:1-6`）。

| ファイル | 層 | 責務 |
|---|---|---|
| `app/journal/domain/base.py` | domain | `JournalModel`、`Identifier` |
| `app/journal/domain/entry.py` | domain | 記録・一覧・書き出しのモデルと定数 |
| `app/journal/domain/governance.py` | domain | ロール・アクション・権限表・監査イベント |
| `app/journal/application/access.py` | application | `AccessGate` |
| `app/journal/application/service.py` | application | `JournalService` |
| `app/api/routes/journal.py` | api | ルーター、ID、例外の翻訳 |
| `app/infrastructure/persistence/journal.py` | infrastructure | 記録ストア・監査ストア |
| `app/infrastructure/persistence/models.py:688-718` | infrastructure | テーブル 2 つ |
| `app/commands/journal_retention.py` | command | 古い記録の削除 |

```mermaid
flowchart TD
  R["api: routes/journal.py"] --> S["application: JournalService"]
  S --> G["application: AccessGate"]
  S --> E["domain: entry (EntryBody, JournalEntry, ...)"]
  G --> GOV["domain: governance"]
  S -. Protocol .-> ST["infrastructure: SqlAlchemyJournalEntryStore"]
  G -. Protocol .-> AU["infrastructure: SqlAlchemyJournalAuditStore"]
  ST --> DB[("journal_entries")]
  AU --> DB2[("journal_audit_events")]
  CMD["command: journal_retention"] --> ST
```

## 3.2 権限

| アクション | member | admin |
|---|---|---|
| `view_own` | ○ | × |
| `write_own` | ○ | × |
| `export_own` | ○ | × |
| `delete_own` | ○ | × |
| `view_audit` | × | ○ |

（`app/journal/domain/governance.py:33-45`）

- 本人限定: すべてのストア呼び出しが actor_id を名指しします。他人の記録を読む口も、全員分を読む口もありません（`service.py:1-5`）。
- 403 `JOURNAL_FORBIDDEN`: ロールの権限表に無い（admin が記録を見る・書く、member が監査を見る）。
- 404 `JOURNAL_NOT_FOUND`: 更新・削除で、自分の記録にその id が無い。他人の記録の id も同じ扱い。
- demo / oidc は 0.2 のとおり（ヘッダー `X-Journal-Role`、`X-Journal-Actor`）。

| エンドポイント | アクション | detail |
|---|---|---|
| `GET /journal/me/entries` | `view_own` | `journal_list` |
| `POST /journal/me/entries` | `write_own` | `journal_created` |
| `PUT /journal/me/entries/{entry_id}` | `write_own` | `journal_updated` |
| `DELETE /journal/me/entries/{entry_id}` | `delete_own` | `journal_removed` |
| `DELETE /journal/me/entries` | `delete_own` | `journal_removed_all` |
| `GET /journal/me/export` | `export_own` | `journal_export` |
| `GET /journal/audit` | `view_audit` | `audit` |

## 3.3 モジュール設計

`JournalService(gate: AccessGate, store: EntryStore, *, now=lambda: datetime.now(UTC), new_id=lambda: f"jr-{uuid4().hex[:16]}")`（`service.py:44-56`）

| メソッド | 認可 | 処理 | 戻り値 | 例外 |
|---|---|---|---|---|
| `entries()` | `view_own`/`journal_list` | 自分の全記録を並べる | `JournalList` | `AccessDeniedError` |
| `create(body: EntryBody)` | `write_own`/`journal_created` | 500 件以上なら拒否。id・時刻を付けて保存 | `JournalEntry` | 同上＋`EntryLimitError` |
| `update(entry_id, body)` | `write_own`/`journal_updated` | 自分の記録を取り、`entry_on`・`learned`・`next_step`・`updated_at` を置き換え | `JournalEntry` | 同上＋`EntryNotFoundError` |
| `delete(entry_id)` | `delete_own`/`journal_removed` | 1 件消す | None | 同上＋`EntryNotFoundError` |
| `delete_all()` | `delete_own`/`journal_removed_all` | 自分の全記録を消す（0 件でもエラーなし） | None | `AccessDeniedError` |
| `export()` | `export_own`/`journal_export` | 自分の全記録を 1 つの文書に | `JournalExport` | 同上 |

- `_own()`（62-70）: `(entry_on, created_at, entry_id)` の降順。新しい日が先、同じ日は後に書いたものが先。
- `EntryNotFoundError(LookupError)`、`EntryLimitError(ValueError)`（24-29）。
- `EntryStore` Protocol（32-41）: `list_for(actor_id)`、`get(actor_id, entry_id)`、`put(actor_id, entry)`、`remove(actor_id, entry_id) -> bool`、`clear(actor_id) -> int`。
- `AccessGate.hidden(action, *, detail="not_found")`（`access.py:72-74`）: target なしで denied を記録。

SQLAlchemy の実装（`app/infrastructure/persistence/journal.py`）:

| メソッド | 動き |
|---|---|
| `list_for(actor_id)` | `actor_id` で絞る（順序指定なし。並べ替えはサービス） |
| `get(actor_id, entry_id)` | 複合主キーで取得 |
| `put(actor_id, entry)` | 無ければ追加、あれば `entry_on`・`learned`・`next_step`・`updated_at` を更新。commit |
| `remove(actor_id, entry_id)` | 無ければ False。あれば消して True |
| `clear(actor_id)` | actor の全行を消し、消した件数 |
| `count_older_than(cutoff)` / `delete_older_than(cutoff)` | `updated_at < cutoff` で数える・消す（後者は commit しない） |
| `_utc(value)` | タイムゾーンの無い時刻（SQLite）に UTC を付ける |

## 3.4 データ設計

| モデル | フィールド（型・制約・既定） | 出典 |
|---|---|---|
| `EntryBody` | `entry_on: date`（本人が選ぶ日。未来も可）、`learned: str`（前後空白除去・1〜1000 文字）、`next_step: str \| None`（1〜500 文字、既定 None） | `entry.py:21-26` |
| `JournalEntry` | `entry_id: Identifier`、`entry_on`、`learned`、`next_step=None`、`created_at: AwareDatetime`、`updated_at: AwareDatetime` | `entry.py:29-35` |
| `JournalList` | `entries`、`max_entries=500`、`retention_days=365`、`note`（固定の日本語文） | `entry.py:38-45` |
| `JournalExport` | `format: Literal["journal-export-v1"]`、`exported_at`、`entries` | `entry.py:48-51` |
| `JournalRole` | `member`、`admin` | `governance.py:20-22` |
| `JournalAction` | `view_own`、`write_own`、`export_own`、`delete_own`、`view_audit` | `governance.py:25-30` |
| `JournalAuditEvent` | 0.3 の形 | `governance.py:62-72` |

`JournalList.note`:「自分だけが読める記録です。上司・メンター・チーム・管理者には見えず、評価・配置・集計にも使いません。いつでも書き出し・削除ができます。」

テーブル（`models.py:688-718`、マイグレーション `20261204_0021_learning_journal.py`）:

| テーブル | 列 |
|---|---|
| `journal_entries` | `actor_id` String(64) PK、`entry_id` String(64) PK、`entry_on` Date、`learned` Text、`next_step` Text NULL、`created_at`、`updated_at`（索引） |
| `journal_audit_events` | `event_id` String(80) PK、`occurred_at`（索引）、`actor_id` String(64)（索引）、`payload` Text |

## 3.5 API 設計

| # | メソッド | パス | 権限 | 要求本文 | 応答 | エラー | 出典 |
|---|---|---|---|---|---|---|---|
| 1 | GET | `/journal/me/entries` | `view_own` | なし | 200 `JournalList` | 403 | 114-119 |
| 2 | POST | `/journal/me/entries` | `write_own` | `EntryBody` | 201 `JournalEntry` | 403、409 `JOURNAL_LIMIT_REACHED`、422 | 122-133 |
| 3 | PUT | `/journal/me/entries/{entry_id}` | `write_own` | `EntryBody` | 200 `JournalEntry` | 403、404、422 | 136-143 |
| 4 | DELETE | `/journal/me/entries/{entry_id}` | `delete_own` | なし | 204 | 403、404、422 | 146-153 |
| 5 | DELETE | `/journal/me/entries` | `delete_own` | なし | 204 | 403 | 156-161 |
| 6 | GET | `/journal/me/export` | `export_own` | なし | 200 `JournalExport` | 403 | 164-169 |
| 7 | GET | `/journal/audit?limit=` | `view_audit` | なし | 200 `{events}` | 403、422 | 172-178 |

計 7 本。

- `entry_id` の path は `^jr-[0-9a-f]{16}$`（`routes/journal.py:95`）。合わなければ 422 `INVALID_REQUEST`。
- 本文例: `{"entryOn":"2026-12-28","learned":"...","nextStep":"..."}`。
- #2 の 409 の文言:「At most 500 entries are kept. Delete some to write more.」
- #3 は全置き換え（`next_step` を省くと None になる）。`created_at` は変わらない。
- #6 は JSON をそのまま返す（ダウンロード用のヘッダーは付けない）。
- #7 の `limit` は 1〜200、既定 100。
- ページングはありません。一覧は最大 500 件を 1 回で返します。

## 3.6 処理設計

### 3.6.1 書く（作成）

1. `require(write_own, detail="journal_created")`。
2. 自分の記録の件数が `MAX_ENTRIES = 500` 以上なら `EntryLimitError` → 409。
3. `at = now()`。`entry_id = "jr-" + uuid4 の 16 桁`、`created_at = updated_at = at`。
4. `put` で保存（commit）。保存した記録を返す。

### 3.6.2 更新

1. `require(write_own, detail="journal_updated")`。
2. `get(actor_id, entry_id)`。無ければ `hidden(write_own)`（denied/`not_found`、target なし）→ 404。
3. 3 項目を置き換え、`updated_at = now()`。保存して返す。

### 3.6.3 削除・全部削除

- 1 件: `require(delete_own, "journal_removed")` → `remove` が False なら `hidden(delete_own)` → 404。
- 全部: `require(delete_own, "journal_removed_all")` → `clear(actor_id)`。件数は返さない（204）。

### 3.6.4 書き出し

1. `require(export_own, "journal_export")`。
2. `JournalExport(format="journal-export-v1", exported_at=now(), entries=_own())`。

### 3.6.5 保持期間による削除（運用者のコマンド）

`python -m app.commands.journal_retention purge [--days N] [--commit --operator ID]`（`app/commands/journal_retention.py`）

1. `--days` 既定は `RETENTION_DAYS = 365`（暫定）。1 未満なら終了コード 1。
2. `--commit` のときは `--operator`（1〜64 文字、英数字と `_.:@-`）が必須。無ければ終了コード 1。
3. `cutoff = now - days`。`updated_at < cutoff` の件数を表示（誰の・何の記録かは読まない）。
4. `--commit` が無ければ「nothing deleted (dry run)...」で終了コード 0。
5. 対象 0 件なら「nothing to delete.」で 0。
6. `delete_older_than` → `commit`。例外なら rollback、「nothing deleted: the database refused the change.」で終了コード 2。
7. ログに operator・件数・日数を残し、「deleted: N entries.」で 0。

## 3.7 シーケンス（書く・書き出す・全部消す）

```mermaid
sequenceDiagram
  autonumber
  actor M as member
  participant R as routes/journal.py
  participant S as JournalService
  participant G as AccessGate
  participant ST as SqlAlchemyJournalEntryStore

  M->>R: POST /journal/me/entries {entryOn, learned, nextStep}
  R->>S: create(body)
  S->>G: require(write_own, journal_created)
  S->>ST: list_for(actor) で件数確認
  alt 500 件以上
    R-->>M: 409 JOURNAL_LIMIT_REACHED
  else
    S->>ST: put(actor, entry)
    R-->>M: 201 JournalEntry
  end

  M->>R: GET /journal/me/export
  R->>S: export()
  S->>G: require(export_own, journal_export)
  S->>ST: list_for(actor) → 降順に並べる
  R-->>M: 200 JournalExport (format=journal-export-v1)

  M->>R: DELETE /journal/me/entries
  R->>S: delete_all()
  S->>G: require(delete_own, journal_removed_all)
  S->>ST: clear(actor)
  R-->>M: 204
```

## 3.8 状態遷移（記録 1 件）

```mermaid
stateDiagram-v2
  [*] --> 保存済み: POST（500 件未満）
  保存済み --> 保存済み: PUT（updated_at 更新）
  保存済み --> [*]: DELETE 1 件 / DELETE 全部
  保存済み --> [*]: 保持コマンド（updated_at が 365 日より前、--commit）
```

## 3.9 監査とエラー処理

- 監査は `journal_audit_events`。記録の id・日付・中身は入らない（`hidden` は target なし）。
- detail の値: `journal_list`、`journal_created`、`journal_updated`、`journal_removed`、`journal_removed_all`、`journal_export`、`audit`、`not_found`。

| code | HTTP | 発生箇所 |
|---|---|---|
| `JOURNAL_AUTH_NOT_CONFIGURED` | 401 | 本番で認証未設定、oidc で認証器無し |
| `AUTHENTICATION_REQUIRED` | 401 | oidc でトークン不正 |
| `JOURNAL_ROLE_NOT_GRANTED` | 403 | oidc |
| `JOURNAL_ROLE_REQUIRED` | 400 | oidc |
| `JOURNAL_IDENTITY_REQUIRED` | 401 | demo でヘッダー欠落 |
| `JOURNAL_ROLE_INVALID` | 400 | demo でロール・actor が不正 |
| `JOURNAL_FORBIDDEN` | 403 | 権限表に無いアクション |
| `JOURNAL_NOT_FOUND` | 404 | 自分の記録に無い id |
| `JOURNAL_LIMIT_REACHED` | 409 | 500 件の上限 |
| `INVALID_REQUEST` | 422 | 本文・path・`limit` の検証 |

## 3.10 定数・設定値

| 名前 | 値 | 出典 |
|---|---|---|
| `NETWORK_COMPASS_JOURNAL` | 真偽（既定 off） | `app/settings.py:203` |
| `NETWORK_COMPASS_JOURNAL_AUTH` / `_ROLE_MAP` | | `app/settings.py:209-210` |
| `MAX_ENTRIES` | 500（1 人あたり） | `entry.py:15` |
| `learned` の長さ | 1〜1000 | `entry.py:16` |
| `next_step` の長さ | 1〜500 | `entry.py:17` |
| `RETENTION_DAYS` | 365（暫定） | `entry.py:18` |
| 記録 id | `jr-` ＋ 16 桁 16 進 | `service.py:51`、`routes/journal.py:95` |
| 書き出し形式 | `journal-export-v1` | `entry.py:49` |
| 監査 id | `journal-audit-` ＋ 32 桁 | `access.py:34` |
| 監査の `limit` | 1〜200、既定 100 | `routes/journal.py:173` |

## 3.11 試験との対応（`services/api/tests/journal/`）

| ファイル | 試験数 | 内容 |
|---|---|---|
| `test_journal_api.py` | 16 | ルート・本人限定・上限・書き出し・削除・監査 |
| `test_journal_boundary.py` | 5 | 他コンテキストと切り離されていること |
| `test_journal_retention.py` | 5 | 保持コマンド |
| `test_journal_settings.py` | 4 | フラグ・認証設定 |
| `support.py` | — | 補助 |
| `tests/test_context_boundaries.py` | 4 | コンテキスト間の境界（横断） |

## 3.12 コードから読み取れない点・気づいた不整合

1. **上限（500 件）での拒否は、監査では `allowed` として残る**（`require` が先に記録）。
2. **`now_utc()`（`entry.py:54-55`）は定義だけで未使用。**
3. **件数の確認と保存が別の処理**なので、同時に書くと 500 件を少し超えうる（排他なし）。
4. **保持期間の基準は `updated_at`。** 書き直すたびに期限が延びます。
5. **更新は全置き換え**で、`next_step` を送らないと消えます（部分更新はない）。
6. ~~**書き出しは JSON の応答そのもの**で、`Content-Disposition` などは付きません（ファイルとしての保存はクライアント任せ）。~~ 2026-12-29 に、Journal と成長のスタジオの書き出しに `Content-Disposition: attachment; filename="journal-export.json"`（`growth-export.json`）を付けた。画面は今も自分で保存する。

---

# 第4部 Growth Studio

## 4.1 範囲と構成

メンバーが自分のために書く 1 枚のプロフィールです。取り組みたいこと（focus）、経験（experiences）、今ほしい支援のモード（support_mode）、自分で選んだ学びの機会（chosen_opportunities）。本人以外は読めず、ツールは中身を読まず、点数・照合・比較もしません（`app/growth/domain/profile.py:1-8`）。

| ファイル | 層 | 責務 |
|---|---|---|
| `app/growth/domain/base.py` | domain | `GrowthModel`、`Identifier` |
| `app/growth/domain/profile.py` | domain | プロフィール・表示・書き出しのモデルと定数 |
| `app/growth/domain/governance.py` | domain | ロール・アクション・権限表・監査イベント |
| `app/growth/application/access.py` | application | `AccessGate`（Journal と同じ形） |
| `app/growth/application/service.py` | application | `GrowthService` |
| `app/api/routes/growth.py` | api | ルーター、ID、例外の翻訳 |
| `app/infrastructure/persistence/growth.py` | infrastructure | プロフィールストア・監査ストア |
| `app/infrastructure/persistence/models.py:721-751` | infrastructure | テーブル 2 つ |
| `app/commands/growth_retention.py` | command | 古いプロフィールの削除 |

```mermaid
flowchart TD
  R["api: routes/growth.py"] --> S["application: GrowthService"]
  S --> G["application: AccessGate"]
  S --> P["domain: profile (ProfileBody, GrowthProfile, ...)"]
  S -. Protocol .-> ST["infrastructure: SqlAlchemyGrowthProfileStore"]
  G -. Protocol .-> AU["infrastructure: SqlAlchemyGrowthAuditStore"]
  ST --> DB[("growth_profiles")]
  AU --> DB2[("growth_audit_events")]
  CMD["command: growth_retention"] --> ST
```

## 4.2 権限

| アクション | member | admin |
|---|---|---|
| `view_own` | ○ | × |
| `write_own` | ○ | × |
| `export_own` | ○ | × |
| `delete_own` | ○ | × |
| `view_audit` | × | ○ |

（`app/growth/domain/governance.py:33-45`）

- 1 人 1 行で、キーは actor_id。他人を指定する口はありません。
- 404 になる操作はありません（プロフィールが無いときは `profile: null` を返す、削除は冪等）。
- 403 `GROWTH_FORBIDDEN` はロールの権限表に無いときだけ。
- ヘッダー `X-Growth-Role`、`X-Growth-Actor`（0.2）。

| エンドポイント | アクション | detail |
|---|---|---|
| `GET /growth/me/profile` | `view_own` | `growth_view` |
| `PUT /growth/me/profile` | `write_own` | `growth_saved` |
| `DELETE /growth/me/profile` | `delete_own` | `growth_removed` |
| `GET /growth/me/export` | `export_own` | `growth_export` |
| `GET /growth/audit` | `view_audit` | `audit` |

## 4.3 モジュール設計

`GrowthService(gate: AccessGate, store: ProfileStore, *, now=lambda: datetime.now(UTC))`（`service.py:25-35`）

| メソッド | 認可 | 処理 | 戻り値 |
|---|---|---|---|
| `view()` | `view_own`/`growth_view` | 自分のプロフィール（無ければ None） | `GrowthView` |
| `save(body: ProfileBody)` | `write_own`/`growth_saved` | 初回は作成、以後は全置き換え。`created_at` は初回の値を保つ | `GrowthProfile` |
| `delete()` | `delete_own`/`growth_removed` | 消す。無くてもエラーなし | None |
| `export()` | `export_own`/`growth_export` | `GrowthExport` | `GrowthExport` |

例外は `AccessDeniedError` だけです。`AccessGate.hidden` は定義されていますが、Growth では使われていません。

`ProfileStore` Protocol（17-22）: `get(actor_id)`、`put(actor_id, profile)`、`remove(actor_id) -> bool`。

SQLAlchemy の実装（`persistence/growth.py:47-104`）:
- `put`: 行が無ければ `created_at` 付きで作る。`support_mode` と、3 つの一覧を `json.dumps(..., ensure_ascii=False)` した文字列、`updated_at` を書く。commit。
- `_profile(row)`: JSON 文字列を tuple に戻し、時刻に UTC を補う。
- `remove`: 無ければ False。
- `count_older_than` / `delete_older_than`: `updated_at < cutoff`（後者は commit しない）。

## 4.4 データ設計

| モデル | フィールド（型・制約・既定） | 出典 |
|---|---|---|
| `ProfileBody` | `support_mode: Literal["challenge","structured_support"] \| None = None`、`focus: tuple[Line] = ()`（最大 5）、`experiences: tuple[Line] = ()`（最大 10）、`chosen_opportunities: tuple[Line] = ()`（最大 10）。各一覧は重複不可 | `profile.py:31-58` |
| `Line` | 前後空白除去・1〜200 文字 | `profile.py:21` |
| `GrowthProfile` | `ProfileBody` ＋ `created_at`、`updated_at`（AwareDatetime） | `profile.py:61-63` |
| `GrowthView` | `profile: GrowthProfile \| None`、`retention_days=365`、`note`（固定文） | `profile.py:66-73` |
| `GrowthExport` | `format: Literal["growth-export-v1"]`、`exported_at`、`profile: GrowthProfile \| None` | `profile.py:76-79` |
| `GrowthRole` | `member`、`admin` | `governance.py:20-22` |
| `GrowthAction` | `view_own`、`write_own`、`export_own`、`delete_own`、`view_audit` | `governance.py:25-30` |
| `GrowthAuditEvent` | 0.3 の形 | `governance.py:62-72` |

`support_mode` が None なのは「選んでいない」で、弱い信号ではありません（`profile.py:34`）。

`GrowthView.note`:「自分だけが読める記録です。上司・メンター・チーム・管理者には見えず、評価・配置・集計にも使いません。支援のモードはいつでも変えられ、書かなくても何も不利になりません。いつでも書き出し・削除ができます。」

検証のエラー文: 件数超過「at most N」、重複「the same line twice」（いずれも 422 `INVALID_REQUEST` に包まれ、本文には出ない）。

テーブル（`models.py:721-751`、マイグレーション `20261205_0022_growth_studio.py`）:

| テーブル | 列 |
|---|---|
| `growth_profiles` | `actor_id` String(64) PK、`support_mode` String(32) NULL、`focus` Text（JSON 配列）、`experiences` Text（JSON 配列）、`chosen_opportunities` Text（JSON 配列）、`created_at`、`updated_at`（索引） |
| `growth_audit_events` | `event_id` String(80) PK、`occurred_at`（索引）、`actor_id` String(64)（索引）、`payload` Text |

## 4.5 API 設計

| # | メソッド | パス | 権限 | 要求本文 | 応答 | エラー | 出典 |
|---|---|---|---|---|---|---|---|
| 1 | GET | `/growth/me/profile` | `view_own` | なし | 200 `GrowthView` | 403 | 103-108 |
| 2 | PUT | `/growth/me/profile` | `write_own` | `ProfileBody` | 200 `GrowthProfile` | 403、422 | 111-116 |
| 3 | DELETE | `/growth/me/profile` | `delete_own` | なし | 204 | 403 | 119-124 |
| 4 | GET | `/growth/me/export` | `export_own` | なし | 200 `GrowthExport` | 403 | 127-132 |
| 5 | GET | `/growth/audit?limit=` | `view_audit` | なし | 200 `{events}` | 403、422 | 135-141 |

計 5 本。本文例: `{"supportMode":"challenge","focus":["..."],"experiences":[],"chosenOpportunities":["..."]}`。PUT は全置き換えで、省いた一覧は空になります。

## 4.6 処理設計

### 4.6.1 保存

1. `require(write_own, "growth_saved")`。
2. `at = now()`、今のプロフィールを読む。
3. `GrowthProfile(**body, created_at = 初回なら at／以後は今の created_at, updated_at = at)`。
4. `put` で保存（commit）。保存したプロフィールを返す。

### 4.6.2 表示・書き出し・削除

- 表示: `GrowthView(profile=get(actor))`。
- 書き出し: `GrowthExport(format="growth-export-v1", exported_at=now(), profile=get(actor))`。
- 削除: `remove(actor)`。結果にかかわらず 204。

### 4.6.3 保持期間による削除

`python -m app.commands.growth_retention purge [--days N] [--commit --operator ID]`（`app/commands/growth_retention.py`）。手順は 3.6.5 と同じで、既定は `RETENTION_DAYS = 365`（暫定）、対象は `updated_at < cutoff` のプロフィール、表示の語は「profiles」。

## 4.7 シーケンス

```mermaid
sequenceDiagram
  autonumber
  actor M as member
  participant R as routes/growth.py
  participant S as GrowthService
  participant G as AccessGate
  participant ST as SqlAlchemyGrowthProfileStore

  M->>R: PUT /growth/me/profile {supportMode, focus, ...}
  R->>S: save(body)
  S->>G: require(write_own, growth_saved)
  S->>ST: get(actor)
  S->>ST: put(actor, profile)（created_at は初回の値）
  R-->>M: 200 GrowthProfile
  M->>R: GET /growth/me/export
  R->>S: export()
  S->>ST: get(actor)
  R-->>M: 200 GrowthExport (format=growth-export-v1)
  M->>R: DELETE /growth/me/profile
  R->>S: delete()
  S->>ST: remove(actor)
  R-->>M: 204
```

## 4.8 状態遷移（プロフィール）

```mermaid
stateDiagram-v2
  [*] --> 未作成
  未作成 --> 保存済み: PUT（created_at = updated_at = 今）
  保存済み --> 保存済み: PUT（全置き換え、updated_at 更新）
  保存済み --> 未作成: DELETE / 保持コマンド（updated_at が 365 日より前、--commit）
  未作成 --> 未作成: DELETE（何もしない、204）
```

## 4.9 監査とエラー処理

- 監査は `growth_audit_events`。中身は入らない。detail の値: `growth_view`、`growth_saved`、`growth_removed`、`growth_export`、`audit`。

| code | HTTP | 発生箇所 |
|---|---|---|
| `GROWTH_AUTH_NOT_CONFIGURED` | 401 | 本番で認証未設定、oidc で認証器無し |
| `AUTHENTICATION_REQUIRED` | 401 | oidc でトークン不正 |
| `GROWTH_ROLE_NOT_GRANTED` | 403 | oidc |
| `GROWTH_ROLE_REQUIRED` | 400 | oidc |
| `GROWTH_IDENTITY_REQUIRED` | 401 | demo でヘッダー欠落 |
| `GROWTH_ROLE_INVALID` | 400 | demo でロール・actor が不正 |
| `GROWTH_FORBIDDEN` | 403 | 権限表に無いアクション |
| `INVALID_REQUEST` | 422 | 本文・`limit` の検証 |

## 4.10 定数・設定値

| 名前 | 値 | 出典 |
|---|---|---|
| `NETWORK_COMPASS_GROWTH` | 真偽（既定 off） | `app/settings.py:205` |
| `NETWORK_COMPASS_GROWTH_AUTH` / `_ROLE_MAP` | | `app/settings.py:207-208` |
| `RETENTION_DAYS` | 365（暫定） | `profile.py:16` |
| `MAX_FOCUS` / `MAX_EXPERIENCES` / `MAX_OPPORTUNITIES` | 5 / 10 / 10 | `profile.py:17-19` |
| `Line` の長さ | 1〜200 | `profile.py:21` |
| `SupportMode` | `challenge`、`structured_support` | `profile.py:22` |
| 書き出し形式 | `growth-export-v1` | `profile.py:77` |
| 監査 id | `growth-audit-` ＋ 32 桁 | `access.py:34` |
| 監査の `limit` | 1〜200、既定 100 | `routes/growth.py:136` |

## 4.11 試験との対応（`services/api/tests/growth/`）

| ファイル | 試験数 | 内容 |
|---|---|---|
| `test_growth_api.py` | 16 | ルート・本人限定・置き換え・書き出し・削除・監査 |
| `test_growth_boundary.py` | 5 | 他コンテキストと切り離されていること |
| `test_growth_retention.py` | 6 | 保持コマンド |
| `test_growth_settings.py` | 4 | フラグ・認証設定 |
| `support.py` | — | 補助 |

## 4.12 コードから読み取れない点・気づいた不整合

1. **`AccessGate.hidden`（`app/growth/application/access.py:72-74`）は定義だけで未使用**（404 になる操作が無いため）。
2. ~~**`support_mode` を読み戻すときに型の確認をしていない**（`# type: ignore[arg-type]`、`persistence/growth.py:56`）。DB に想定外の値があると `GrowthProfile` の検証で 500 になりうる（要確認）。~~ 2026-12-29 に、知らない値は「選んでいない」（null）として読むようにした（`tests/infrastructure/test_growth_store_unknown_mode.py`）。
3. **保持期間の基準は `updated_at`**（Journal と同じ）。保存し直すと期限が延びる。
4. **`MAX_EXPERIENCES` などの件数超過は `field_validator` で検出する**ため、エラー文は共通の 422 `INVALID_REQUEST` に置き換わり、どの上限に当たったかは応答から分かりません。2026-12-29 に、画面が保存の前に、どの欄の件数か、何行目が何字かを示すようにした（API の応答は今も共通の 422）。
5. ~~**`GrowthView` には `data_class`・`mode`・`disclaimer` が無い**（DFI・TCI の応答にはある）。Journal も同様です。~~ 2026-12-29 に、`GrowthView`・`GrowthExport`・`JournalList`・`JournalExport` と TCI の `FeedbackList` に付けた（`tests/api/test_shadow_labels.py`）。

---

# 付録 A エンドポイント数・モデル数のまとめ

| コンテキスト | エンドポイント | pydantic モデル（列挙を除く） | 列挙（StrEnum・Literal 型エイリアス） |
|---|---|---|---|
| DFI | 20（分析 1 を含む） | 34（domain 21、application/views 8、policy_views 5）。ルート内の応答の入れ物 5 を加えると 39 | 15 |
| TCI | 17 | 33（models 9、views 11、preferences 4、onboarding 6、governance 2、ルート内 1） | 12 |
| Journal | 7 | 7（`EntryBody`、`JournalEntry`、`JournalList`、`JournalExport`、`Actor`、`JournalAuditEvent`、ルート内 `AuditResponse`） | 3 |
| Growth | 5 | 7（`ProfileBody`、`GrowthProfile`、`GrowthView`、`GrowthExport`、`Actor`、`GrowthAuditEvent`、ルート内 `AuditResponse`） | 3＋Literal 1 |

（基底モデルと列挙は数えていません。）
