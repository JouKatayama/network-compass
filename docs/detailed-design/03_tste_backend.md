# 03 TSTE（チーム設計モジュール）バックエンド 詳細設計

本章は `services/api/app/tste/` 以下、ルート `app/api/routes/tste.py`・`app/api/routes/tste_graph.py`、TSTE の永続化アダプタ（`app/infrastructure/persistence/tste*.py`）の実装を、コードから逆起こしした詳細設計である。仕様書ではなくコードを正とする。出典は `services/api/` からの相対パスで `path:line` と書く。テーブル定義そのものは別章（永続化）に譲り、ここでは「どう使われているか」だけを書く。

---

## 1. 範囲と構成

### 1.1 ファイル一覧と責務

#### ドメイン層 `app/tste/domain/`（純粋関数・pydantic のみ。FastAPI/SQLAlchemy に依存しない）

| ファイル | 行数 | 責務 |
|---|---|---|
| `base.py` | 13 | 全モデルの基底 `TsteModel`（frozen、extra=forbid、camelCase エイリアス） |
| `enums.py` | 95 | 共通列挙（EvidenceLevel, Severity, Purpose, AssetKind, ReuseRights, AcceptanceStatus, WorkMode, CommunicationChannel, HardRuleType, HumanAiMode, SupportType, CollaborationNeed） |
| `models.py` | 244 | 入力モデル（Project, RoleRequirement, SkillRequirement, HardRule, Task, TstePerson, CapabilityEvidence, WorkContext, CapacityWindow, SharedPreference, SupportOffer, SupportRequest, AssetRef, Period）と型（Identifier, Text, SkillId） |
| `dataset.py` | 84 | `TsteDataset`（1 分析分の入力一式）と参照整合性検査 |
| `proposal.py` | 46 | `Assignment`, `RuleConfirmation`, `Backup`, `TeamProposal` |
| `evaluation.py` | 78 | 制約評価の出力型（ConstraintStatus, Feasibility, SkillCoverageStatus, ConstraintResult, Evaluation ほか） |
| `reason_codes.py` | 92 | 理由コード `ReasonCode` と安全な代替案のカタログ `REASON_CATALOG` |
| `constraints.py` | 584 | Hard 制約の決定的評価 `evaluate`、候補の必要条件判定 `assess_candidate`、適格な支援 Offer 抽出 |
| `assemble.py` | 100 | チームを評価し、必要なら支援依頼の下書き（PENDING）を起こして再評価 |
| `metrics.py` | 130 | 目的別指標 `ObjectiveMetrics` の算出（総合点にしない） |
| `pareto.py` | 62 | 非劣解（パレート）フィルタと目的別の並べ替えキー |
| `search.py` | 302 | 決定的な有界 DFS 探索 `BoundedDfsSearch`、候補（Option）導出、固定・除外の適用 |
| `generate.py` | 305 | シナリオ生成パイプライン `generate_scenarios`（S1〜S3、拡張 S4/S5、S6） |
| `explain.py` | 154 | ルールテンプレートによる説明文 `build_explanation`（LLM なし） |
| `extended.py` | 163 | S4 Opportunity / S5 Resilience の選定と指標、副担当の選定 |
| `realign.py` | 301 | S6 Re:Align（人員を変えず運営を見直す案）の構築 |
| `operating.py` | 132 | 現行チームの協働改善アクション `improve_work_context` |
| `assets.py` | 84 | 再利用資産の利用可否判定、匿名参照、未充足スキルへの適合 |
| `replan.py` | 532 | What-if イベント（10 種）の適用 `apply_events` と影響分析 `compute_impact` |
| `diff.py` | 112 | 2 つの run の目的別差分 `diff_runs` |
| `edit.py` | 41 | 手動編集チームの即時評価 `evaluate_team` |
| `decision.py` | 184 | 人の決定・確認（スロット）・Override のモデルと状態算出 `build_view` |
| `governance.py` | 107 | ロール・アクション・権限表・監査イベント |
| `personal.py` | 198 | 本人申告（希望・支援 Offer・支援依頼）の入力モデル、データセットへの重ね合わせ、スナップショット用の秘匿化 |
| `role_cards.py` | 35 | Role Card 編集入力と適用 |
| `snapshot.py` | 23 | 再現性のためのスナップショットハッシュ |
| `io.py` | 148 | JSON / CSV 入出力 |
| `kpi.py` | 207 | Executive Overview の指標（computed / recorded / not_measured） |
| `capacity_plan.py` | 160 | 週 × Role の需要と許可時間（UI-29） |
| `capability_graph.py` | 524 | Capability Graph 投影 `build_projection`（読み取り専用） |
| `capability_diff.py` | 260 | 2 投影の差分 `diff_projections` |
| `capability_plan.py` | 235 | 不足スキルごとの補完候補 `plan_complements` |
| `skill_map.py` | 38 | スキル別名辞書（出荷時は空） |

#### アプリケーション層 `app/tste/application/`

| ファイル | 責務 |
|---|---|
| `access.py` | `AccessGate`：認可と監査を 1 か所で行う（許可・拒否とも記録） |
| `catalog.py` | 架空データセットのカタログ `DEFAULT_CATALOG`（`demo-five`, `demo-extended`）と現行チーム |
| `scenario_service.py` | `ScenarioService`：データセット一覧・概要・エクスポート・run 生成・再計算・チーム評価 |
| `decision_service.py` | `DecisionService`：決定・確認の記録 |
| `personal_service.py` | `PersonalService`：本人の希望・Offer・受信依頼・送信依頼・自分に関わる決定 |
| `personal_views.py` | 本人画面向けの読み取りモデル |
| `views.py` | API 読み取りモデル（StoredRun, RunRequest など） |
| `project_service.py` | `ProjectService`：Role Card 編集 |
| `kpi_service.py` | `KpiService`：KPI 概要 |
| `capability_service.py` | `CapabilityGraphService`：投影・差分・補完計画 |
| `capacity_service.py` | `CapacityPlanService`：週次キャパシティ |

#### フィクスチャ `app/tste/fixtures/`

| ファイル | 内容 |
|---|---|
| `demo.py` | 5 人デモ（`AS_OF = 2026-11-09`、`PERIOD = 2026-11-16〜2027-01-31`、5 Role、3 Task、4 資産、2 Offer） `app/tste/fixtures/demo.py:34-35` |
| `extended.py` | PoV 規模（15 人・3 案件・12 Role・3 Offer、資産なし、現行チームなし） |

#### API・永続化

| ファイル | 責務 |
|---|---|
| `app/api/routes/tste.py` | `/api/v1/tste/*` の 27 エンドポイント、認証・ロール解決（`get_gate`）、エラー変換 |
| `app/api/routes/tste_graph.py` | Capability Graph の 3 エンドポイント（フラグ ON 時のみ登録） |
| `app/infrastructure/persistence/tste_runs.py` | `SqlAlchemyTsteRunStore`（run の JSON ペイロード保存） |
| `app/infrastructure/persistence/tste_decisions.py` | `SqlAlchemyTsteDecisionStore`, `SqlAlchemyTsteAuditStore` |
| `app/infrastructure/persistence/tste_person.py` | `SqlAlchemyTstePersonStore`（希望・Offer・依頼・Role Card） |
| `app/infrastructure/persistence/tste_identity.py` | `SqlAlchemyTsteIdentityLinkStore`（ログイン→人の対応。API は読むだけ） |

ルータ登録：`tste` ルータは常に `/api/v1` で登録（`app/api/router.py:32`）。`tste_graph` ルータは `settings.tste_capability_graph` が真のときだけ登録（`app/main.py:212-213`）。

### 1.2 層構成図

```mermaid
flowchart TD
  subgraph API["api 層 (app/api/routes)"]
    R1[tste.py<br/>get_gate / allow / 27 endpoints]
    R2[tste_graph.py<br/>3 endpoints, flag]
  end
  subgraph APP["application 層 (app/tste/application)"]
    G[AccessGate]
    SS[ScenarioService]
    DS[DecisionService]
    PS[PersonalService]
    PJ[ProjectService]
    KS[KpiService]
    CG[CapabilityGraphService]
    CP[CapacityPlanService]
    CAT[catalog.DEFAULT_CATALOG]
  end
  subgraph DOM["domain 層 (app/tste/domain) 純粋関数"]
    GEN[generate] --> SRCH[search]
    GEN --> ASM[assemble] --> CON[constraints]
    GEN --> MET[metrics]
    GEN --> PAR[pareto]
    GEN --> EXP[explain]
    GEN --> EXT[extended]
    GEN --> RAL[realign]
    GEN --> OPS[operating]
    GEN --> SNP[snapshot]
    RPL[replan] --> EDT[edit] --> ASM
    DIF[diff]
    DEC[decision]
    PER[personal]
    GOV[governance]
    KPI[kpi]
    CAPP[capacity_plan]
    CGR[capability_graph] --> CDF[capability_diff]
    CGR --> CPL[capability_plan]
    AST[assets]
  end
  subgraph INF["infrastructure 層"]
    RS[SqlAlchemyTsteRunStore]
    DST[SqlAlchemyTsteDecisionStore]
    AU[SqlAlchemyTsteAuditStore]
    PST[SqlAlchemyTstePersonStore]
    IL[SqlAlchemyTsteIdentityLinkStore]
  end
  R1 --> G & SS & DS & PS & PJ & KS & CP
  R2 --> G & CG
  SS --> CAT
  SS --> GEN & RPL & DIF & PER & EDT
  DS --> DEC
  PS --> PER & DEC
  KS --> KPI
  CG --> CGR & CDF & CPL
  CP --> CAPP
  G --> GOV
  R1 -. 生成して注入 .-> RS & DST & AU & PST & IL
```

依存方向の制約：`app/tste/` 配下は標準ライブラリ、`pydantic`、`app.tste.*` 以外を import してはならない（`app/tste/__init__.py:1-4`）。これは `tests/tste/test_boundary.py:17-54` が AST で検査する（動的 import `__import__` / `import_module` も禁止）。永続化アダプタは `app/infrastructure/` 側にあり、アプリケーション層は Protocol（`RunStore`, `DecisionStore`, `PersonStore`, `AuditStore` など）経由でだけ使う。

---

## 2. 権限

### 2.1 ロール × アクション表

ロール（`TsteRole`、`app/tste/domain/governance.py:16-21`）：`pl`, `staffing`, `member`, `tno_hr`, `admin`。
アクション（`Action`、`governance.py:24-41`）は 16 種。権限表は `PERMISSIONS`（`governance.py:64-77`）。`pl` と `staffing` は同じ集合 `_DECIDERS`（`governance.py:44-59`）。

| Action | pl | staffing | member | tno_hr | admin |
|---|:-:|:-:|:-:|:-:|:-:|
| `view_datasets` | ○ | ○ | ○ | ○ | ○ |
| `view_project` | ○ | ○ | - | ○ | - |
| `export_data` | ○ | ○ | - | - | - |
| `run_scenarios` | ○ | ○ | - | - | - |
| `view_run` | ○ | ○ | - | - | - |
| `record_decision` | ○ | ○ | - | - | - |
| `confirm_decision` | ○ | ○ | ○ | - | - |
| `view_decisions` | ○ | ○ | - | - | - |
| `view_audit` | - | - | - | - | ○ |
| `manage_own_inputs` | - | - | ○ | - | - |
| `answer_support` | - | - | ○ | - | - |
| `request_support` | ○ | ○ | - | - | - |
| `view_support_requests` | ○ | ○ | - | - | - |
| `edit_role_card` | ○ | ○ | - | - | - |
| `view_kpi` | ○ | ○ | - | ○ | - |
| `manage_identity_links` | - | - | - | - | - |

`manage_identity_links` はどのロールにも与えられていない。オフラインコマンド `app/commands/tste_identity_links.py` が監査イベントの action として使うだけ（`governance.py:40-41`）。

判定は `is_allowed(role, action) = action in PERMISSIONS[role]`（`governance.py:80-81`）。

### 2.2 エンドポイント × アクション

`allow()`（`app/api/routes/tste.py:191-206`）が `AccessGate.require` を呼び、拒否なら 403 `TSTE_FORBIDDEN`。認可はどのエンドポイントでも **データの検索より前** に行う（存在の有無を拒否応答から推測させないため。例：`tste.py:376`, `tste_graph.py:66`）。

| # | メソッド・パス（`/api/v1/tste` 以下） | Action | 監査 detail / target |
|---|---|---|---|
| 1 | GET `/datasets` | view_datasets | なし |
| 2 | GET `/datasets/{dataset_id}/overview` | view_project | target=dataset_id |
| 3 | GET `/datasets/{dataset_id}/kpi` | view_kpi | target=dataset_id |
| 4 | PUT `/datasets/{dataset_id}/roles/{role_id}` | edit_role_card | target=role_id[:64], detail=`edit_role` |
| 5 | GET `/datasets/{dataset_id}/export` | export_data | target=dataset_id, detail=`format:{format}` |
| 6 | POST `/datasets/{dataset_id}/scenarios` | run_scenarios | target=dataset_id, detail=`generate` |
| 7 | GET `/scenarios/{run_id}` | view_run | run_id |
| 8 | POST `/scenarios/{run_id}/recompute` | run_scenarios | run_id, detail=`recompute` |
| 9 | POST `/scenarios/{run_id}/evaluate-team` | run_scenarios | run_id, detail=`evaluate_team` |
| 10 | GET `/scenarios/{run_id}/capacity` | view_run | run_id, detail=`capacity_plan` |
| 11 | GET `/scenarios/{run_id}/decisions` | view_decisions | run_id |
| 12 | POST `/scenarios/{run_id}/decisions` | record_decision | run_id, detail=`kind:{kind}`；成功後 `note` で detail=`override` または `recorded` |
| 13 | POST `/decisions/{decision_id}/confirmations` | confirm_decision | target=decision_id, detail=`{response}:{slot}`[:80] |
| 14 | GET `/audit` | view_audit | なし |
| 15 | GET `/me/profile` | manage_own_inputs | target=datasetId, detail=`view_profile` |
| 16 | PUT `/me/preferences` | manage_own_inputs | target=dataset_id, detail=`save_preference` |
| 17 | POST `/me/preferences/revoke` | manage_own_inputs | target=dataset_id, detail=`revoke_preference` |
| 18 | POST `/me/support-offers` | manage_own_inputs | target=dataset_id, detail=`create_offer` |
| 19 | PUT `/me/support-offers/{offer_id}` | manage_own_inputs | target=offer_id[:64], detail=`update_offer` |
| 20 | POST `/me/support-offers/{offer_id}/revoke` | manage_own_inputs | target=offer_id[:64], detail=`revoke_offer` |
| 21 | GET `/me/support-requests` | manage_own_inputs | target=datasetId, detail=`view_requests` |
| 22 | POST `/me/support-requests/{request_id}/answer` | answer_support | target=request_id[:64], detail=`answer:{response}` |
| 23 | GET `/me/decisions` | manage_own_inputs | target=datasetId, detail=`view_my_decisions` |
| 24 | GET `/me/activity` | manage_own_inputs | detail=`view_activity` |
| 25 | GET `/scenarios/{run_id}/support-requests` | view_support_requests | run_id |
| 26 | POST `/scenarios/{run_id}/support-requests` | request_support | run_id, detail=`send_request` |
| 27 | POST `/scenarios/{run_id}/support-requests/{request_id}/withdraw` | request_support | run_id, target=request_id[:64], detail=`withdraw_request` |
| 28 | GET `/capability-graph/diff` | view_run（from と to の両 run。同一なら 1 回） | detail=`capability_graph_diff` |
| 29 | GET `/scenarios/{run_id}/capability-graph/complements` | view_run | detail=`capability_complements` |
| 30 | GET `/scenarios/{run_id}/capability-graph` | view_run | detail=`capability_graph` |

### 2.3 呼び出し者の解決（demo と OIDC）

依存関数 `get_gate`（`tste.py:114-168`）が要求ごとに `AccessGate` を作る。

1. モード決定：`effective_auth_mode(settings, settings.tste_auth)`（`app/auth/modes.py:6-10`）。設定値（`NETWORK_COMPASS_TSTE_AUTH`：`demo` / `oidc`）があればそれ、無ければ本番以外は `demo`、本番は `None`。本番で `demo` は設定時点で拒否（`app/settings.py:144-145`）。
2. `None`（本番・未設定）→ 401 `TSTE_AUTH_NOT_CONFIGURED`（`tste.py:133-139`）。ヘッダでロールを名乗っても通らない。
3. `oidc`：
   - `authenticate(request, prefix="TSTE")`（`app/api/auth_gate.py:17-32`）。認証器が無ければ 401 `TSTE_AUTH_NOT_CONFIGURED`、トークン不正は 401 `AUTHENTICATION_REQUIRED`。`Identity.subject` は IdP の `sub` を HMAC-SHA256 で仮名化した `u-<32 hex>`（`app/auth/pseudonym.py:13-19`）。
   - `pick_role(identity, settings.tste_role_map, X-TSTE-Role, prefix="TSTE")`（`auth_gate.py:35-53`）。IdP グループ→ロールの対応表（`NETWORK_COMPASS_TSTE_ROLE_MAP`）で付与されたロールの中からだけ選べる。付与なし／付与外の指定は 403 `TSTE_ROLE_NOT_GRANTED`、複数付与で未指定は 400 `TSTE_ROLE_REQUIRED`。
   - 得たロール名が `TsteRole` に無ければ 403 `TSTE_ROLE_NOT_GRANTED`（`tste.py:143-148`）。
   - ロールが `member` のときだけ、`SqlAlchemyTsteIdentityLinkStore.person_for(subject)` でデータセット上の person_id を引く（`tste.py:149-153`）。
   - `AccessGate(audit_store, Actor(role, actor_id=subject), person_id=person, person_linked_only=True)`。
4. `demo`：
   - `X-TSTE-Role`（最大 16 文字）が無ければ `pl` 扱い（`tste.py:160-161`）。
   - `X-TSTE-Actor`（最大 64 文字、空文字は None）を `ActorId` 正規表現 `^[A-Za-z0-9_.:@\-]{1,64}$`（`governance.py:13`）で検査。ロール名不正・Actor 不正は 400 `TSTE_ROLE_INVALID`（`tste.py:162-167`）。
   - `AccessGate(audit_store, actor)`（`person_linked_only=False`）。

### 2.4 本人の特定（`me()`）と identity link

`me(gate)`（`tste.py:484-501`）が本人画面（#15〜#24）の「本人」を決める。

- `person_linked_only=True`（OIDC）：`gate.person_id` が None なら 403 `TSTE_PERSON_NOT_LINKED`。あればそれを使う。リクエストで名乗った値は使わない。
- demo：`actor_id` が None なら 400 `TSTE_ACTOR_REQUIRED`。あれば actor_id をそのまま person_id として使う。

identity link（`tste_identity_links` テーブル）：主キー actor_id（仮名）→ person_id。API が使うのは `person_for(actor_id)` だけ（`app/infrastructure/persistence/tste_identity.py:15-17`）。書き込み（`put` / `remove` / `all_links` / `links_with_time`）はオフラインコマンド `python -m app.commands.tste_identity_links` 専用（`tste_identity.py:19-47`）。リンクにはデータセットの列が無い。person_id がそのデータセットに居なければ、後段で 404 `TSTE_PERSON_NOT_FOUND` になる。

---

## 3. モジュール設計

記法：`関数(引数) -> 戻り値`。「例外」は送出される例外と、それがルータで何になるか。

### 3.1 application/access.py — `AccessGate`

| 要素 | シグネチャ | 責務・入出力・例外 |
|---|---|---|
| `AccessDeniedError` | `PermissionError` 派生（`access.py:17`） | 拒否。ルータで 403 `TSTE_FORBIDDEN` |
| `AuditStore`（Protocol） | `append(event)`, `list_recent(limit)`, `list_by_actor(actor_id, limit)`（`access.py:21-26`） | 監査ストア |
| `AccessGate.__init__` | `(store, actor, *, now=UTC現在, new_id=lambda: f"audit-{uuid4().hex}", person_id=None, person_linked_only=False)`（`access.py:30-46`） | `person_id` は OIDC 検証済みのときだけ設定 |
| `require` | `(action, *, run_id=None, target_id=None, detail=None) -> None`（`access.py:70-88`） | **先に監査を書き**、許可なら ALLOWED、不許可なら DENIED を記録して `AccessDeniedError(action.value)` |
| `note` | 同上（`access.py:90-99`） | 認可済み呼び出しの追記（ALLOWED 固定）。現在は決定記録の後だけで使用 |
| `recent` | `(limit) -> tuple[AuditEvent,...]`（`access.py:101-102`） | 新しい順 |
| `own_events` | `(limit)`（`access.py:104-108`） | actor_id が None なら空。自分の行為だけ |

### 3.2 application/scenario_service.py — `ScenarioService`

| メソッド | シグネチャ | 内容 | 例外 |
|---|---|---|---|
| `__init__` | `(store: RunStore, catalog=None, inputs: InputSource\|None=None, *, realign_enabled=False, now, new_id=lambda: f"run-{uuid4().hex}")`（`scenario_service.py:58-73`） | ルータでは `realign_enabled=settings.tste_v3_scenarios`（`tste.py:82`） | - |
| `_entry` | `(dataset_id) -> CatalogEntry`（`:75-79`） | カタログ参照 | `UnknownDatasetError` → 404 `TSTE_DATASET_NOT_FOUND` |
| `current_dataset` | `(dataset_id) -> (entry, TsteDataset, PersonInputs)`（`:84-88`） | `entry.build()` に DB の本人申告・Role Card を重ねる | 同上 |
| `list_datasets` | `() -> tuple[DatasetSummary]`（`:102-103`） | 本人申告を重ねない素のデータセットで件数を数える | - |
| `overview` | `(dataset_id) -> ProjectOverview`（`:105-112`） | projects / roles / tasks のみ。persons・evidence は返さない | 同上 |
| `export` | `(dataset_id, export_format) -> (filename, text)`（`:114-136`） | `json`：preferences を空にし、資産は `USABLE` のみ。`roles_csv` / `evidence_csv` | `UnknownExportFormatError`（ルータの Query 正規表現が先に弾くので実質到達しない） |
| `_build_run` | `(entry, dataset, config, events, parent_run_id, inputs) -> StoredRun`（`:138-200`） | `generate_scenarios` を呼び、ラベル類・秘匿化済み入力を付けて保存 | 生成中の `ValueError` |
| `run` | `(dataset_id, request: RunRequest\|None) -> StoredRun`（`:202-213`） | RunRequest → SearchConfig | `UnknownDatasetError`, `ValueError` → 422 `TSTE_INVALID_REQUEST` |
| `dataset_for_run` / `_dataset_of` | `(stored) -> (entry, dataset)`（`:215-222`） | run が見たデータセットを再構成（base + 秘匿化済み入力 + 適用済みイベント） | `UnknownDatasetError` |
| `recompute` | `(base_run_id, RecomputeRequest) -> RecomputeResult`（`:224-260`） | 設定変更・イベント追加で再生成し差分と影響を返す | `UnknownRunError` → 404、`ValueError` → 422 |
| `evaluate_team` | `(run_id, assignments) -> TeamEditResult`（`:262-266`） | run のデータセットで即時評価。保存しない | `UnknownRunError`, `ValueError` |
| `get_run` | `(run_id) -> StoredRun`（`:268-272`） | | `UnknownRunError` → 404 `TSTE_RUN_NOT_FOUND` |

定数 `EXPORT_FORMATS = ("json", "roles_csv", "evidence_csv")`（`:30`）。Protocol：`InputSource.load_inputs`、`RunStore.save/get`（`:45-52`）。

### 3.3 application/decision_service.py — `DecisionService`

| メソッド | シグネチャ | 内容 | 例外 |
|---|---|---|---|
| `__init__` | `(scenarios, store: DecisionStore, *, now, new_id=lambda: uuid4().hex)`（`:59-70`） | | |
| `record` | `(run_id, actor, DecisionRequest) -> DecisionView`（`:90-166`） | 6.10 参照 | `UnknownRunError`→404、`InvalidDecisionError`(ValueError)→422 `TSTE_INVALID_REQUEST`、`DecisionBlockedError`→422 `TSTE_DECISION_BLOCKED` |
| `confirm` | `(decision_id, actor, ConfirmationRequest) -> DecisionView`（`:168-179`） | スロット検査後に確認を追記 | `UnknownDecisionError`→404 `TSTE_DECISION_NOT_FOUND`、`InvalidDecisionError`→422 |
| `list` | `(run_id) -> tuple[DecisionView]`（`:181-183`） | run の存在確認後に一覧 | `UnknownRunError` |
| `get` | `(decision_id) -> DecisionView`（`:185-189`） | ルータからは未使用 | `UnknownDecisionError` |

`DecisionBlockedError.__init__(blocking)`：メッセージは blocking の message を `"; "` で連結し 300 文字で切る（`:39-41`）。

### 3.4 application/personal_service.py — `PersonalService`

`__init__(scenarios, store: PersonStore, decisions: DecisionSource, *, now, new_id=lambda: uuid4().hex[:12])`（`:81-94`）。例外：`UnknownPersonError`（`:42`）→404 `TSTE_PERSON_NOT_FOUND`、`UnknownOfferError`→404 `TSTE_OFFER_NOT_FOUND`、`UnknownRequestError`→404 `TSTE_REQUEST_NOT_FOUND`、`ValueError`→422 `TSTE_INVALID_REQUEST`（変換は `own_data_errors`、`tste.py:504-523`）。

| メソッド | シグネチャ | 内容 |
|---|---|---|
| `_context` | `(dataset_id, person_id) -> (as_of, dataset)`（`:98-102`） | 人がデータセットに居なければ `UnknownPersonError` |
| `_known_skills` / `_check_skills` | （`:104-112`） | 既知スキル＝全 Role の必須スキル ∪ 全 evidence のスキル。未知なら `ValueError("unknown skill: …")` |
| `_check_expiry` | （`:114-117`） | `expires_at < as_of` なら `ValueError` |
| `profile` | `(dataset_id, person_id) -> MyProfile`（`:121-145`） | 自分の希望・効力・自分の Offer（約束済み時間つき）・スキル選択肢 |
| `save_preference` | `(dataset_id, person_id, PreferenceInput) -> MyProfile`（`:147-152`） | stretch スキル・期限を検査し `build_preference` で上書き保存 |
| `revoke_preference` | `(dataset_id, person_id)`（`:154-159`） | 現在の希望があれば `revoke_preference` して保存。無ければ何もしない |
| `create_offer` | `(dataset_id, person_id, OfferInput)`（`:163-169`） | offer_id=`offer-{person_id}-{12hex}` |
| `update_offer` | `(dataset_id, person_id, offer_id, OfferInput)`（`:177-190`） | 自分の Offer でなければ `UnknownOfferError`。上限が約束済み時間未満なら `ValueError`。revoked は維持 |
| `revoke_offer` | `(dataset_id, person_id, offer_id)`（`:192-196`） | `revoked=True` で保存 |
| `incoming_requests` | `(dataset_id, person_id) -> tuple[IncomingRequest]`（`:219-226`） | 自分の Offer 宛ての依頼（取り下げ済みも含む） |
| `answer_request` | `(request_id, person_id, AnswerResponse) -> IncomingRequest`（`:228-260`） | 6.4 参照 |
| `request_support` | `(run_id, actor, SupportRequestInput) -> RunSupportRequest`（`:264-305`） | 6.4 参照 |
| `withdraw_request` | `(run_id, request_id, actor) -> RunSupportRequest`（`:307-327`） | 6.4 参照 |
| `run_requests` | `(run_id) -> tuple[RunSupportRequest]`（`:348-355`） | その run から送られた依頼 |
| `my_decisions` | `(dataset_id, person_id) -> tuple[MyDecision]`（`:359-395`） | `member:{person_id}` スロットを含む決定のうち、run の dataset_id が一致するもの |

### 3.5 application/project_service.py・kpi_service.py・capability_service.py・capacity_service.py・catalog.py

| 要素 | シグネチャ | 内容・例外 |
|---|---|---|
| `ProjectService.edit_role` | `(dataset_id, role_id, RoleCardInput) -> ProjectOverview`（`project_service.py:24-35`） | 現在のデータセットに role が無ければ `UnknownRoleError`→404 `TSTE_ROLE_NOT_FOUND`。必須スキルに未知スキルがあれば `ValueError`→422。`build_role_card` して `save_role_card`、更新後の overview を返す |
| `KpiService.overview` | `(dataset_id) -> KpiOverview`（`kpi_service.py:50-71`） | カタログに無ければ `UnknownDatasetError`。最新 run、run の作成時刻、全決定、データセットの依頼から算出 |
| `CapabilityGraphService.projection` | `(run_id, scenario_id) -> GraphProjection`（`capability_service.py:46-60`） | シナリオが無ければ `UnknownScenarioError`→404 `TSTE_SCENARIO_NOT_FOUND` |
| `CapabilityGraphService.diff` | `(from_run_id, from_scenario_id, to_run_id, to_scenario_id) -> ProjectionDiff`（`:25-36`） | dataset_id が異なれば `DatasetMismatchError`→422 `TSTE_GRAPH_DIFF_MISMATCH` |
| `CapabilityGraphService.complements` | `(run_id, scenario_id) -> ComplementPlan`（`:38-44`） | run 内全シナリオを投影し補完計画 |
| `CapacityPlanService.plan` | `(run_id, scenario_id) -> CapacityPlan`（`capacity_service.py:15-21`） | 期間は `stored.project.period`（run の先頭プロジェクト） |
| `CatalogEntry` | `dataset_id, name, description, build, as_of=AS_OF, current_team=None`（`catalog.py:13-20`） | |
| `DEFAULT_CATALOG` | （`catalog.py:33-50`） | `demo-five`（現行チーム `DISTRIBUTED_TEAM`：role-customer=p-c, role-ai-design=p-a, role-requirements=p-b, role-qa=p-d, role-knowledge=p-e）、`demo-extended`（現行チームなし） |

### 3.6 domain/constraints.py

| 関数 | シグネチャ | 内容 |
|---|---|---|
| `_at_least` | `(level, minimum) -> bool`（`:60-62`） | どちらかが UNKNOWN なら False |
| `_Index` | `(dataset, proposal, as_of)`（`:65-84`） | 目的 `scenario_comparison` が許可された evidence だけを (person, skill) で索引。提案に未知の role/person があれば `ValueError` |
| `_Index.hours` | `(assignment)`（`:86-87`） | `assignment.hours_per_week` が無ければ Role の `capacity_hours_per_week` |
| `_Index.best_verified_level` | `(person_id, skill_id)`（`:89-95`） | 検証済み（UNKNOWN でない・verified_by あり・期限内）の最大レベル |
| `_Index.stretch_consented` | `(person_id, skill_id)`（`:97-103`） | 本人の希望に stretch スキルとして挙がり、かつ `scenario_comparison` に公開・有効 |
| `_assess_skill` | `(ix, person_id, req) -> _Skill`（`:106-135`） | MET / UNCONFIRMED / BELOW_REQUIRED を判定（6.1） |
| `_support` | `(ix, role_id, qualifies) -> _Support`（`:138-165`） | Role への支援依頼の状態集約 |
| `_skill_result`, `_capacity_result`, `_rule_results`, `_reviewer_results` | （`:193-378`） | 制約ごとの結果生成 |
| `_feasibility` | `(counts) -> Feasibility`（`:381-388`） | failed>0→INFEASIBLE、requires_approval>0→AWAITING_APPROVAL、pending>0→FEASIBLE_WITH_CONFIRMATIONS、それ以外 FEASIBLE |
| `evaluate` | `(dataset, proposal, as_of) -> Evaluation`（`:391-485`） | 全 Role の制約評価 |
| `CandidateFit` | dataclass（`:488-522`） | 探索の枝刈り用の必要条件 |
| `assess_candidate` | `(dataset, role_id, person_id, as_of) -> CandidateFit`（`:525-554`） | 単独配置時の範囲・稼働・Hard スキル状態・同意 |
| `qualified_skill_offers` | `(dataset, as_of, skill_id, min_level) -> list[SupportOffer]`（`:557-573`） | 利用可能・スキルを含む・MENTOR/REVIEW・専門家が要求水準以上の検証済み evidence。offer_id 昇順 |
| `qualified_review_offers` | `(dataset, as_of)`（`:576-584`） | 利用可能・専門家が `can_serve_as_approver`・MENTOR/REVIEW。offer_id 昇順 |

### 3.7 domain/generate.py・search.py・assemble.py・metrics.py・pareto.py・explain.py・snapshot.py

| 関数 | シグネチャ | 内容 |
|---|---|---|
| `generate_scenarios` | `(dataset, as_of, config=None, *, search=None, clock=time.monotonic, current_team=None, realign=False, extended=False) -> ScenarioRun`（`generate.py:125-305`） | 6.3 |
| `_with_fixed_team` | `(config, team) -> SearchConfig`（`generate.py:95-107`） | keep_team_fixed を現行チームの pin に展開。現行チームなし→`ValueError("keep_team_fixed requires a current team")`、食い違う pin→`ValueError("pin conflicts with keep_team_fixed: …")` |
| `_validate_config` | `(dataset, config)`（`generate.py:110-122`） | pin/除外の role・person 実在、同一 Role への複数 pin を禁止 |
| `_scenario_id` | `(composition) -> str`（`generate.py:61-63`） | `S-` + sha256("role=person|…") 先頭 8 桁を大文字 |
| `derive_options` | `(dataset, as_of) -> dict[role_id, list[Option]]`（`search.py:71-105`） | Role・人を ID 昇順に走査 |
| `constrain_options` | `(options, config) -> (options, pinned_role_ids)`（`search.py:108-129`） | verified_only・除外・pin を適用 |
| `person_locations` | `(dataset) -> dict`（`search.py:149-153`） | capacity_id 昇順で最初の窓の勤務地 |
| `BoundedDfsSearch.search` | `(problem, config, clock) -> SearchOutcome`（`search.py:157-203`） | 3 つの重みベクトルで DFS |
| `assemble` | `(dataset, proposal, as_of) -> Assembled`（`assemble.py:30-100`） | 6.5 |
| `compute_metrics` | `(dataset, proposal, requests, evaluation, as_of) -> ObjectiveMetrics`（`metrics.py:39-130`） | 6.2 |
| `covering_window` | `(dataset, person_id, role)`（`metrics.py:15-24`） | Role 期間を覆う最初の窓、無ければ capacity_id 最小の窓、無ければ None |
| `objective_vector` / `dominates` / `pareto_front` / `purpose_preference` | （`pareto.py:6-62`） | 6.3 |
| `build_explanation` | `(purposes, metrics, evaluation, support_plan, dataset, as_of, provisional, others) -> Explanation`（`explain.py:130-154`） | 6.6 |
| `snapshot_hash` | `(dataset, as_of, config) -> str`（`snapshot.py:9-23`） | 6.15 |

### 3.8 domain/extended.py・realign.py・operating.py・assets.py

| 関数 | シグネチャ | 内容 |
|---|---|---|
| `opportunity_metrics` | `(assembled, as_of) -> OpportunityMetrics`（`extended.py:29-39`） | チーム外専門家の Offer 数と、BLOCKED でない適合資産数 |
| `choose_backups` | `(team, options, roles=None) -> tuple[Backup]`（`extended.py`） | Role ごとに副担当 1 名。`roles` を渡すと、その案で既に担う時間に足しても稼働の上限に収まる人だけ（ADR-025、v10 AT-R09） |
| `resilience_metrics` | `(team, backups, critical) -> ResilienceMetrics`（`extended.py:66-77`） | |
| `pick_extended` | `(pool, dataset, as_of, backup_options) -> ExtendedPicks`（`extended.py`） | S4・S5 の選定。`pool` は S1〜S3 の前線ではなく、必須条件を満たした候補すべて。S4・S5 向けの探索（`EXTENDED_VECTORS`、別の予算）で見つけた候補も含む。S1〜S3 の前線には入れない（ADR-025） |
| `build_realign` | `(dataset, team, improvement, as_of, config, others) -> Scenario \| UnavailablePurpose`（`realign.py:219-301`） | S6 |
| `improve_work_context` | `(dataset, team, as_of) -> OperatingImprovement`（`operating.py:14-132`） | 協働改善アクション |
| `availability` | `(asset, as_of) -> AssetAvailability`（`assets.py:25-38`） | |
| `is_visible` | `(asset, as_of) -> bool`（`assets.py:41-43`） | BLOCKED 以外 |
| `blocked_ref` | `(asset_id) -> str`（`assets.py:46-47`） | `asset-ref-` + sha256 先頭 8 桁 |
| `fits_for_open_skills` | `(dataset, evaluation, as_of) -> tuple[AssetFit]`（`assets.py:65-84`） | 未充足スキル（UNCONFIRMED/BELOW_REQUIRED/SUPPORTED_STRETCH）に capability が合う資産。(role_id, asset_id) で一意・昇順 |

### 3.9 domain/replan.py・diff.py・edit.py

| 関数 | シグネチャ | 内容 |
|---|---|---|
| `apply_events` | `(dataset, events, as_of=None) -> TsteDataset`（`replan.py:287-292`） | 順に `_apply`。元データは変更しない（frozen） |
| `_require` | `(dataset, event, as_of=None)`（`replan.py:110-123`） | 未知の person/role/offer、見えない資産は `ValueError("unknown … in event: …")` |
| `compute_impact` | `(before, after, current_team, events, as_of) -> ReplanImpact`（`replan.py:370-532`） | 6.7 |
| `diff_runs` | `(before, after) -> RunDiff`（`diff.py:62-112`） | 6.7 |
| `evaluate_team` | `(dataset, proposal, as_of) -> TeamEditResult`（`edit.py:26-41`） | assemble → metrics。`can_mark_executable = feasibility is FEASIBLE`、`blocking = failures` |

### 3.10 domain/decision.py・personal.py・role_cards.py・kpi.py・capacity_plan.py・capability_*.py・io.py

| 関数 | シグネチャ | 内容 |
|---|---|---|
| `member_slot` | `(person_id) -> "member:{person_id}"`（`decision.py:128-129`） | |
| `required_slots_for` | `(assignments) -> ("pl","staffing", member:… 昇順)`（`decision.py:132-134`） | backups は含まない |
| `role_for_slot` | `(slot) -> TsteRole`（`decision.py:137-142`） | `pl`→PL、`staffing`→STAFFING、他は MEMBER |
| `team_key` | `(assignments)`（`decision.py:145-146`） | (role_id, person_id, is_stretch) の昇順タプル |
| `build_view` | `(decision, confirmations) -> DecisionView`（`decision.py:149-184`） | 6.10 |
| `apply_person_inputs` | `(dataset, inputs) -> TsteDataset`（`personal.py:43-68`） | 希望は person_id、Offer は offer_id、依頼は request_id で置換し残りを追加。Role Card は `apply_role_cards` |
| `redact_for_snapshot` | `(inputs) -> PersonInputs`（`personal.py:82-107`） | 6.15 |
| `build_preference` | `(person_id, PreferenceInput) -> SharedPreference`（`personal.py:110-121`） | preference_id=`pref-{person_id}`、`use_for_comparison` が真なら scope=(scenario_comparison,) |
| `revoke_preference` | `(preference)`（`personal.py:124-126`） | `revoked=True, disclosure_scope=()` |
| `build_offer` | `(offer_id, person_id, OfferInput, *, revoked)`（`personal.py:136-145`） | skill_ids は順序保持で重複除去。disclosure_scope は既定 (expert_support,) |
| `committed_hours` | `(requests, offer_id) -> float`（`personal.py:192-198`） | DECLINED 以外（PENDING+ACCEPTED）の時間合計 |
| `build_role_card` | `(existing, RoleCardInput) -> RoleRequirement`（`role_cards.py:24-26`） | 既存を dump して入力で上書きし再検証 |
| `apply_role_cards` | `(dataset, cards)`（`role_cards.py:29-35`） | 同 role_id を置換のみ（追加・削除なし） |
| `computed_indicators` / `recorded_indicators` / `not_measured_indicators` | （`kpi.py:125-207`） | 6.13 |
| `capacity_plan` | `(dataset, scenario, period) -> CapacityPlan`（`capacity_plan.py:85-160`） | 6.11 |
| `build_projection` | `(*, dataset, scenario, as_of, run_id, snapshot_hash, rules_version, dictionary=SKILL_MAP_V1)`（`capability_graph.py:226-524`） | 6.12 |
| `diff_projections` | `(before, after) -> ProjectionDiff`（`capability_diff.py:206-260`） | 6.12 |
| `plan_complements` | `(focal, others) -> ComplementPlan`（`capability_plan.py:170-235`） | 6.12 |
| `dataset_to_json` / `dataset_from_json` / `roles_to_csv` / `roles_from_csv` / `evidence_to_csv` / `evidence_from_csv` | （`io.py:43-148`） | JSON は indent=2。CSV は改行 `\n`、Role の skills/hard_rules は JSON 文字列セル、evidence の purposes は `|` 区切り。`*_from_*` はアプリからは未使用（試験のみ） |

### 3.11 永続化アダプタの使われ方

| クラス・メソッド | 使い方 |
|---|---|
| `SqlAlchemyTsteRunStore.save` （`tste_runs.py:14-24`） | `tste_scenario_runs` に run_id, dataset_id, snapshot_hash, created_at, payload(StoredRun JSON) を追加しコミット |
| `.get` （`:26-28`） | 主キー取得→`StoredRun.model_validate_json` |
| `.latest_for_dataset` （`:30-37`） | created_at 降順・run_id 降順で 1 件（KPI 用） |
| `.created_times` （`:39-46`） | run_id→created_at のみ（payload は読まない） |
| `SqlAlchemyTsteDecisionStore` （`tste_decisions.py:13-65`） | `tste_decisions`（decision_id, run_id, created_at, payload）、`tste_decision_confirmations`（confirmation_id, decision_id, created_at, payload）。追記のみで更新はない。一覧は created_at, id 昇順 |
| `SqlAlchemyTsteAuditStore` （`tste_decisions.py:68-98`） | `tste_audit_events`（event_id, occurred_at, actor_id, payload）。`list_recent`・`list_by_actor` は occurred_at 降順・event_id 降順で limit 件 |
| `SqlAlchemyTstePersonStore.load_inputs` （`tste_person.py:31-54`） | 希望（record_key 昇順）、Offer（offer_id 昇順）、Role Card（record_key 昇順）、依頼（request_id 昇順、**withdrawn_at が None のものだけ**）を `PersonInputs` に |
| `.save_preference` （`:56-64`） | キー `{dataset_id}:{person_id}` で upsert |
| `.save_role_card` （`:66-74`） | キー `{dataset_id}:{role_id}` で upsert |
| `.save_offer` （`:76-83`） | キー offer_id で upsert |
| `.save_request` （`:85-96`） | キー request_id で upsert。`purpose`/`needed_by`/`withdrawn_at` が None のときは JSON から省く（v7 以前のコードが読めるように。`ADDED_IN_V7_REQUEST`、`:22`） |
| `.get_request` / `.list_requests` （`:98-108`） | list は取り下げ済みも含む |
| `SqlAlchemyTsteIdentityLinkStore.person_for` （`tste_identity.py:15-17`） | 主キー actor_id で person_id |

各 save は個別に `commit()` する。1 リクエスト内の複数書き込み（監査 + 業務データ）は別トランザクション。

---

## 4. データ設計

### 4.0 共通規約

- すべての TSTE モデルは `TsteModel` を継承（`base.py:5-13`）：`frozen=True`（不変）、`extra="forbid"`（未知フィールドは検証エラー）、`alias_generator=to_camel`、`populate_by_name=True`。API の JSON は camelCase（例：`runId`）、入力は snake_case・camelCase どちらも可。
- 共通型（`models.py:22-26`）：
  - `Identifier`：前後空白除去、1〜64 文字。
  - `Text`：前後空白除去、1〜500 文字。
  - `SkillId`：正規表現 `^(IND|FNC|TEC|ROL|BEH)-[A-Z0-9]+(-[A-Z0-9]+)*$`。
  - `ActorId`：`^[A-Za-z0-9_.:@\-]{1,64}$`（`governance.py:13`）。
  - `AuditDetail`：`^[A-Za-z0-9_:.\-]{1,80}$`（`governance.py:95`）。
  - `Rationale`：前後空白除去、1〜1000 文字（`decision.py:20`）。
  - `Slot`：`^(pl|staffing|member:[A-Za-z0-9_\-]{1,64})$`（`decision.py:21`）。

### 4.1 列挙型

| 列挙 | 値 | 出典 |
|---|---|---|
| EvidenceLevel | `unknown`, `L1`〜`L5`（`ordinal`：L1〜L5 は 1〜5、unknown は None） | `enums.py:4-17` |
| Severity | `hard`, `soft` | `enums.py:20-22` |
| Purpose | `scenario_comparison`, `role_matching`, `growth_support`, `expert_support` | `enums.py:25-31` |
| AssetKind | `agent`, `knowledge`, `ip`, `template` | `enums.py:34-38` |
| ReuseRights | `permitted`, `requires_approval`, `not_permitted`, `unknown` | `enums.py:41-47` |
| AcceptanceStatus | `pending`, `accepted`, `declined` | `enums.py:50-53` |
| WorkMode | `remote`, `onsite`, `hybrid` | `enums.py:56-59` |
| CommunicationChannel | `chat`, `meeting`, `in_person`, `written_spec` | `enums.py:62-66` |
| HardRuleType | `client_access`, `qualification`, `approval`, `confidentiality`, `contract` | `enums.py:69-74` |
| HumanAiMode | `human_only`, `human_with_ai`, `ai_with_human_review` | `enums.py:77-80` |
| SupportType | `review`, `mentor`, `knowledge_transfer` | `enums.py:83-86` |
| CollaborationNeed | `sync_meeting_needed`, `written_spec_preferred`, `frequent_review_preferred`, `onsite_preferred` | `enums.py:89-95` |
| ConstraintStatus | `passed`, `pending_confirmation`, `requires_approval`, `failed` | `evaluation.py:8-12` |
| Feasibility | `infeasible`, `awaiting_approval`, `feasible_with_confirmations`, `feasible` | `evaluation.py:15-19` |
| SkillCoverageStatus | `met`, `supported_stretch`, `unconfirmed`, `below_required`, `not_assigned` | `evaluation.py:22-27` |
| ReasonCode | `INFEASIBLE_HARD_CONSTRAINT`, `INSUFFICIENT_EVIDENCE`, `NO_CONSENTED_PREFERENCE`, `MENTOR_UNAVAILABLE`, `NETWORK_ACCESS_DENIED`, `SOLVER_TIMEOUT`, `SUPPORT_ACCEPTANCE_PENDING`, `NO_BASELINE_TEAM`, `ASSET_NOT_PERMITTED` | `reason_codes.py:6-18` |
| ScenarioPurpose | `delivery`, `balanced`, `growth`, `opportunity`, `resilience`, `realign` | `scenario.py:16-23` |
| InterventionKind | `assign_reviewer`, `definition_of_done`, `decision_log`, `review_cadence`, `sync_window`, `mentor_review`, `approved_agent`, `asset_reuse` | `scenario.py:95-103` |
| InterventionStatus | `proposed`, `pending_acceptance`, `pending_approval`, `confirmed` | `scenario.py:106-110` |
| InterventionOwner | `pl`, `team`, `reviewer`, `expert` | `scenario.py:113-117` |
| EffectDirection | `improve`, `neutral`, `worsen`, `unknown` | `scenario.py:133-137` |
| AssetAvailability | `usable`, `requires_approval`, `pending_confirmation`, `blocked` | `assets.py:18-22` |
| EventType | `member_unavailable`, `demand_surge`, `location_change`, `stretch_wish`, `coordination_issue`, `reviewer_unavailable`, `synchronous_window`, `skill_evidence_stale`, `mentor_pending`, `asset_reuse_permission_missing` | `replan.py:39-50` |
| ChangeStatus（run 差分） | `unchanged`, `changed`, `appeared`, `disappeared` | `diff.py:18-22` |
| TsteRole | `pl`, `staffing`, `member`, `tno_hr`, `admin` | `governance.py:16-21` |
| AuditOutcome | `allowed`, `denied` | `governance.py:89-91` |
| DecisionKind | `recommend`, `hold`, `reject`, `request_change` | `decision.py:28-32` |
| ConfirmationResponse | `confirm`, `decline` | `decision.py:35-37` |
| DecisionStatus | `recorded`, `awaiting_confirmations`, `agreed_on_record`, `declined` | `decision.py:40-44` |
| SlotState | `pending`, `confirmed`, `declined` | `decision.py:47-50` |
| SupportPurpose | `review`, `design_advice`, `kickoff`, `knowledge_transfer` | `personal.py:148-155` |
| AnswerResponse | `accept`, `decline` | `personal.py:166-168` |
| IndicatorKind | `computed`, `recorded`, `not_measured` | `kpi.py:24-27` |
| IndicatorId | 15 種（4.10 参照） | `kpi.py:30-45` |
| NodeType | `project`, `role`, `task`, `skill`, `evidence`, `person`, `support_offer`, `asset`, `intervention`（この順が表示順） | `capability_graph.py:49-58` |
| EdgeType | `PROJECT_HAS_ROLE`, `ROLE_NEEDS_SKILL`, `TASK_REQUIRES_ROLE`, `PERSON_ASSIGNED_TO_ROLE`, `PERSON_HAS_VERIFIED_EVIDENCE`, `EVIDENCE_SUPPORTS_SKILL`, `OFFER_SUPPORTS_SKILL`, `ROLE_NEEDS_SUPPORT`, `ASSET_SUPPORTS_SKILL`, `INTERVENTION_MODIFIES_TASK_OR_REVIEW`, `BACKUP_FOR_ROLE` | `capability_graph.py:61-72` |
| EvidenceStatus | `verified`, `unknown`, `expired`, `unverified` | `capability_graph.py:75-79` |
| ChangeKind（投影差分） | `added`, `removed`, `changed` | `capability_diff.py:31-34` |
| ComplementKind | `support`, `asset`, `backup`, `review`（この順が表示順） | `capability_plan.py:42-46` |

### 4.2 入力モデル（`models.py`）

**Period**（`:34-44`）：`start: date`, `end: date`。`end < start` は検証エラー。`overlaps(other)`：`start <= other.end and other.start <= end`。

**Project**（`:47-52`）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| project_id | Identifier | 必須 | |
| name | Text | 必須 | |
| outcome | Text | 必須 | 目的とする成果 |
| period | Period | 必須 | |
| work_locations | tuple[Text] | `()` | 勤務地 |

**HardRule**（`:55-59`）：`rule_type: HardRuleType`、`description: Text`、`severity: Severity = hard`、`requires_approval: bool = False`。

**SkillRequirement**（`:62-72`）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| skill_id | SkillId | 必須 | |
| min_evidence_level | EvidenceLevel | `unknown` は検証エラー | 要求水準 |
| must_verify | bool | True | False なら verified_by なしの evidence も数える |
| severity | Severity | hard | soft は coverage にのみ出て制約結果にならない |

**RoleRequirement**（`:75-93`）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| role_id | Identifier | 必須 | |
| project_id | Identifier | 必須（dataset で実在検査） | |
| title / objective | Text | 必須 | |
| period | Period | 必須 | |
| required_skills | tuple[SkillRequirement] | 1 件以上、skill_id 重複不可 | |
| capacity_hours_per_week | float | 0 < x ≤ 60 | 必要稼働 |
| hard_rules | tuple[HardRule] | `()` | |
| required_review_touchpoints_per_week | int | 0〜20、既定 0 | |
| is_critical | bool | True | 必須 Role |
| allows_stretch | bool | False | |

**Task**（`:96-102`）：`task_id`、`role_id`、`title: Text`、`dependency_ids: tuple[Identifier] = ()`、`human_ai_mode = human_only`、`reviewer_role_id: Identifier|None = None`。

**TstePerson**（`:105-113`）：`person_id`、`pseudonym: Text`、`current_role: Text`、`grade_ref: Identifier|None = None`、`approved_scope: tuple[Purpose] = (scenario_comparison,)`、`can_serve_as_approver: bool = False`。保護属性・性格のフィールドは持たない。

**CapabilityEvidence**（`:116-143`）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| evidence_id / person_id | Identifier | 必須 | |
| skill_id | SkillId | 必須 | |
| level | EvidenceLevel | 必須 | |
| provenance | Text\|None | None。`unknown` 以外は必須 | 出所 |
| verified_by | Identifier\|None | None | 検証者 |
| verified_at / valid_until | date\|None | 両方あれば valid_until ≥ verified_at | |
| allowed_purposes | tuple[Purpose] | `(scenario_comparison,)` | |

メソッド：`is_expired(as_of)` = valid_until < as_of、`is_verified(as_of)` = 非 unknown かつ verified_by あり かつ期限内。

**WorkContext**（`:146-160`）：`location: Text`、`work_mode: WorkMode`、`utc_offset_hours: float = 9`（-12〜14）、`core_hours_start: int = 10`（0〜23）、`core_hours_end: int = 17`（1〜24、start より後）、`channels: tuple[CommunicationChannel] = ()`。

**CapacityWindow**（`:163-168`）：`capacity_id`、`person_id`、`period`、`available_hours_per_week: float`（0〜60）、`work_context`。

**SharedPreference**（`:171-189`）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| preference_id / person_id | Identifier | 必須 | |
| disclosure_scope | tuple[Purpose] | `()` | 公開した目的 |
| career_goals | tuple[Text] | `()` | 自由記述（エンジンは読まない） |
| stretch_skill_ids | tuple[SkillId] | `()` | |
| collaboration_needs | tuple[CollaborationNeed] | `()` | |
| review_touchpoints_per_week | int\|None | 0〜20 | |
| expires_at | date\|None | None | |
| revoked | bool | False | |

`is_usable_for(purpose, as_of)` = 未撤回 かつ purpose ∈ scope かつ（期限なし or expires_at ≥ as_of）。

**SupportOffer**（`:192-209`）：`offer_id`、`expert_person_id`、`skill_ids: tuple[SkillId]`（1 件以上）、`support_type`、`max_hours_per_week: float`（0 < x ≤ 20）、`disclosure_scope = (expert_support,)`、`expires_at = None`、`revoked = False`。`is_usable(as_of)` = 未撤回 かつ expert_support ∈ scope かつ期限内。

**SupportRequest**（`:212-219`）：`request_id`、`offer_id`、`role_id`、`hours_per_week: float`（0 < x ≤ 20）、`acceptance_status = pending`。

**AssetRef**（`:222-244`）

| フィールド | 型 | 制約・既定 |
|---|---|---|
| asset_id | Identifier | 必須 |
| name | Text | 必須 |
| kind | AssetKind | 必須 |
| capability_ids | tuple[SkillId] | 1〜10 件 |
| owner_ref | Text | 必須 |
| maturity | Text | `"validated"` |
| reuse_rights | ReuseRights | 必須 |
| classification | Text | `"internal"` |
| allowed_purposes | tuple[Purpose] | `(scenario_comparison,)` |
| approved_at / expires_at | date\|None | 両方あれば expires_at ≥ approved_at |

**TsteDataset**（`dataset.py:30-84`）：`projects, roles, tasks, persons, evidence, capacity, preferences, support_offers, support_requests, assets`（すべて tuple、既定 `()`）。検証：各 ID の一意性（project/role/task/person/evidence/capacity/preference/offer/request/asset）、Role→Project、Task→Role・reviewer Role・依存 Task、evidence/capacity/preference→Person、Offer→expert Person、Request→Offer・Role の実在。違反は `ValueError`（`duplicate …` / `unknown …`）。

### 4.3 提案・評価

**Assignment**（`proposal.py:9-13`）：`role_id`、`person_id`、`hours_per_week: float|None`（0 < x ≤ 60、None は Role の値）、`is_stretch: bool = False`。
**RuleConfirmation**（`:16-21`）：`role_id`、`rule_index: int ≥ 0`、`person_id`。
**Backup**（`:24-28`）：`role_id`、`person_id`。
**TeamProposal**（`:31-46`）：`assignments`, `confirmations`, `backups`（既定 `()`）。同じ Role に 2 人は検証エラー。`assignee_of(role_id)`。

**ConstraintResult**（`evaluation.py:30-38`）：`constraint_id: str`、`role_id`、`person_id`、`status`、`message: str`、`reason_code: ReasonCode|None`（passed 時は常に None）、`evidence_refs`、`remedies`。
**SkillCoverage**（`:41-47`）：`skill_id`、`required_level`、`severity`、`status`、`verified_level: EvidenceLevel|None`（None＝未検証。「ゼロ」ではない）。
**RoleCoverage**（`:50-53`）：`role_id`、`assignee_id|None`、`skills`。
**ConstraintCounts**（`:56-60`）：`passed`、`pending_confirmation`、`requires_approval`、`failed`。
**Evaluation**（`:63-78`）：`feasibility`、`counts`、`results`、`coverage`、`unfilled_critical_role_ids`、`confirmed_support_hours_by_role: dict[str, float]`。プロパティ `is_executable`（FEASIBLE のみ）、`failures`。
**ReasonInfo**（`reason_codes.py:21-24`）：`code`、`meaning`、`safe_alternatives`。

### 4.4 探索設定・指標・シナリオ（`scenario.py`）

**ObjectivePolicy**（`:26-39`）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| pending_weight / stretch_weight / load_weight / location_weight / multirole_weight | float | 0〜5、既定 1.0 | 重みベクトルへの倍率 |
| verified_only | bool | False | 必須基準：未確認スキル・Stretch の候補を使わない |
| max_peak_utilization | float\|None | 0 < x ≤ 1.5 | 必須基準：稼働率上限 |

**Pin**（`:42-46`）：`role_id: str`、`person_id: str`。**Exclusion**（`:49-53`）：`person_id: str`、`role_id: str|None = None`（None は全 Role）。

**SearchConfig**（`:56-65`）

| フィールド | 型 | 既定 | 制約 |
|---|---|---|---|
| seed | int | 0 | （RunRequest 側で 0〜2^31-1） |
| keep_team_fixed | bool | False | |
| policy | ObjectivePolicy | 既定値 | |
| pins / exclusions | tuple | `()` | |
| node_budget | int | 40,000 | ≥ 100 |
| solutions_per_vector | int | 8 | 1〜64 |
| time_limit_seconds | float | 10.0 | > 0 |

node_budget・solutions_per_vector・time_limit_seconds は API から指定できない（`RunRequest` に無い）。

**ObjectiveMetrics**（`:68-82`）：`critical_role_coverage: float`、`verified_skill_coverage: float`、`unconfirmed_items: int`、`peak_utilization: float`、`multi_role_people: int`、`stretch_roles: int`、`disclosed_stretch_wishes: int`、`support_hours_confirmed: float`、`support_hours_pending: float`、`cross_location_dependencies: int`、`distinct_locations: int`、`min_core_overlap_hours: float|None`。総合点に合成しない。

**Explanation**（`:85-92`）：`why_selected`、`benefits`、`tradeoffs`、`uncertainties`、`differences_from_other_scenarios`、`evidence_refs`（すべて tuple[str]）、`data_as_of: date`。

**Intervention**（`:120-130`）：`intervention_id`、`kind`、`summary`、`rationale`、`owner`、`status`、`role_id|None`、`effort_hours_per_week|None`。
**ExpectedEffect**（`:140-145`）：`metric: str`、`direction`、`confidence: str = "hypothesis"`。
**BlockedAsset**（`:148-152`）：`ref: str`、`reason_code = ASSET_NOT_PERMITTED`。
**OpportunityMetrics**（`:155-159`）：`external_support_count: int`、`asset_reuse_count: int`。
**ResilienceMetrics**（`:162-167`）：`single_points_of_failure: int`、`backup_coverage: float`、`max_roles_per_person: int`。

**Scenario**（`:170-184`）

| フィールド | 型 | 既定 |
|---|---|---|
| scenario_id | str | |
| purposes | tuple[ScenarioPurpose] | |
| proposal | TeamProposal | |
| support_plan | tuple[SupportRequest] | |
| evaluation | Evaluation | |
| metrics | ObjectiveMetrics | |
| explanation | Explanation | |
| provisional | bool | False（タイムアウト時 True） |
| human_decision_required | bool | True（常に） |
| interventions | tuple[Intervention] | `()`（S6 のみ） |
| expected_effects | tuple[ExpectedEffect] | `()`（S6 のみ） |
| blocked_assets | tuple[BlockedAsset] | `()`（S6 のみ） |
| opportunity | OpportunityMetrics\|None | None（S4 のみ） |
| resilience | ResilienceMetrics\|None | None（S5 のみ） |

**UnavailablePurpose**（`:187-191`）：`purpose`、`reason_code`、`detail`、`safe_alternatives`。
**GenerationFailure**（`:194-198`）：`reason_code`、`detail`、`blocking_role_ids = ()`、`safe_alternatives = ()`。
**RunMetadata**（`:201-212`）：`snapshot_hash`、`rules_version`、`search_version`、`seed`、`as_of`、`node_budget`、`nodes_examined`、`candidate_teams_examined`、`exhausted`、`timed_out`、`elapsed_ms`。
**WorkContextAction**（`:215-218`）：`topic`、`action`、`rationale`。
**OperatingImprovement**（`:221-227`）：`base_assignments`、`friction: ObjectiveMetrics`、`actions`、`note = "人員は変更しません。運営ルールの見直し案です。"`。
**ScenarioRun**（`:230-241`）：`metadata`、`scenarios`、`unavailable_purposes = ()`、`failure = None`、`operating_improvement = None`。`without_timing()` は elapsed_ms を 0 にした複製（再現性比較用）。

### 4.5 run・再計算・編集（`views.py`, `replan.py`, `diff.py`, `edit.py`）

**DatasetSummary**（`views.py:23-31`）：`dataset_id, name, description, as_of, project_count, role_count, person_count`、`is_fictitious: bool = True`（固定）。
**ProjectOverview**（`:34-38`）：`dataset`、`projects`、`roles`、`tasks`。
**PersonLabel**（`:41-46`）：`person_id`、`pseudonym`、`current_role`（grade_ref・evidence は出さない）。
**RoleLabel**（`:49-54`）：`role_id`、`project_id`、`title`、`capacity_hours_per_week`、`is_critical`。
**OfferLabel**（`:57-61`）：`offer_id`、`expert_person_id`、`skill_ids`、`support_type`。
**AssetLabel**（`:64-69`）：`asset_id`、`name`、`kind`。

**StoredRun**（`:72-85`）

| フィールド | 型 | 既定 | 意味 |
|---|---|---|---|
| run_id | str | | `run-{uuid hex}` |
| dataset_id | str | | |
| created_at | datetime | | UTC |
| project | Project | | `dataset.projects[0]` |
| people | tuple[PersonLabel] | | 全員 |
| roles | tuple[RoleLabel] | | |
| offers | tuple[OfferLabel] | | シナリオの support_plan またはデータセットの依頼で使われた Offer だけ |
| assets | tuple[AssetLabel] | `()` | BLOCKED 以外 |
| run | ScenarioRun | | |
| parent_run_id | str\|None | None | 再計算元 |
| applied_events | tuple[ReplanEvent] | `()` | 累積イベント |
| config | SearchConfig | 既定 | keep_team_fixed 展開**前**の設定 |
| person_inputs | PersonInputs | 空 | `redact_for_snapshot` 済み |

**RunRequest**（`:88-93`）：`seed: int = 0`（0〜2^31-1）、`policy: ObjectivePolicy|None`、`pins = ()`、`exclusions = ()`、`keep_team_fixed = False`。
**RecomputeRequest**（`:96-104`）：`seed: int|None`（0〜2^31-1）、`policy|None`、`pins|None`、`exclusions|None`、`keep_team_fixed|None`、`events: tuple[ReplanEvent] = ()`。None は前回値を維持。
**RecomputeResult**（`:107-111`）：`base_run_id`、`after: StoredRun`、`diff: RunDiff`、`impact: ReplanImpact|None`。
**TeamEditRequest**（`:114-115`）：`assignments: tuple[Assignment]`。

**ReplanEvent**（`replan.py:53-103`）

| フィールド | 型 | 制約・既定 |
|---|---|---|
| event_type | EventType | 必須 |
| person_id | Identifier\|None | member_unavailable / location_change / stretch_wish / reviewer_unavailable / skill_evidence_stale で必須 |
| role_id | Identifier\|None | demand_surge で必須 |
| extra_hours_per_week | float | 0〜60、既定 0 |
| extra_skill_id | SkillId\|None | |
| extra_skill_min_level | EvidenceLevel | 既定 L2、unknown 不可 |
| extra_review_touchpoints | int | 0〜20、既定 0 |
| new_location | Text\|None | location_change で必須 |
| skill_ids | tuple[SkillId] | stretch_wish / skill_evidence_stale で 1 件以上 |
| offer_id | Identifier\|None | mentor_pending で必須 |
| asset_id | Identifier\|None | asset_reuse_permission_missing で必須 |
| core_hours_start | int\|None | 0〜23。synchronous_window で必須 |
| core_hours_end | int\|None | 1〜24。synchronous_window で必須、start より後 |

demand_surge は hours・skill・touchpoints のどれか 1 つ以上が必要。

**ConstraintChange**（`replan.py:295-300`）：`constraint_id`、`role_id`、`before|None`、`after|None`、`message`。
**ExpertOption**（`:303-310`）：`role_id`、`skill_id|None`、`offer_id`、`expert_person_id`、`support_type`。
**ReplanImpact**（`:313-323`）：`events`、`team_before/after: TeamEditResult|None`、`affected_role_ids`、`reasons`、`constraint_changes`、`expert_options`、`additional_review_requirements`、`uncovered_needs`、`operating_improvement|None`。
**MetricDelta**（`diff.py:25-28`）：`metric`、`before|None`、`after|None`。**AssignmentChange**（`:31-34`）：`role_id`、`before_person_id|None`、`after_person_id|None`。**PurposeChange**（`:37-43`）：`purpose`、`status`、`before_scenario_id`、`after_scenario_id`、`assignment_changes = ()`、`metric_deltas = ()`。**RunDiff**（`:46-48`）：`snapshot_changed: bool`、`purposes`。
**TeamEditResult**（`edit.py:15-23`）：`proposal`、`support_plan`、`evaluation`、`metrics`、`can_mark_executable: bool`、`blocking: tuple[ConstraintResult]`。

### 4.6 決定・確認（`decision.py`）

**DecisionRequest**（`:104-120`）：`kind`、`scenario_id: Identifier|None`、`rationale: Rationale|None`、`assignments: tuple[Assignment]|None`（最大 40 件）。検証：recommend は scenario_id 必須／hold・reject・request_change は rationale 必須で assignments 不可。
**ConfirmationRequest**（`:123-125`）：`slot: Slot`、`response = confirm`。

**DecisionRecord**（`:62-76`）

| フィールド | 型 | 既定 | 意味 |
|---|---|---|---|
| decision_id | Identifier | | `dec-{uuid hex}` |
| run_id | Identifier | | |
| scenario_id | Identifier\|None | | |
| kind | DecisionKind | | |
| rationale | Rationale\|None | | |
| decided_by_role | TsteRole | | |
| decided_by_id | ActorId\|None | | |
| created_at | datetime | | |
| snapshot_hash | str | | run の snapshot_hash |
| final_assignments | tuple[Assignment] | `()` | recommend のみ |
| feasibility_at_decision | Feasibility\|None | None | |
| open_conditions | tuple[str] | `()` | passed 以外の制約メッセージ |
| required_slots | tuple[Slot] | `()` | recommend のみ |
| override | OverrideRecord\|None | None | AI 案から変えたとき |

**OverrideRecord**（`:53-59`）：`before`、`after`、`changes: tuple[AssignmentChange]`、`feasibility`。
**ConfirmationRecord**（`:79-86`）：`confirmation_id`（`conf-{uuid hex}`）、`decision_id`、`slot`、`response`、`by_role`、`by_id|None`、`created_at`。
**SlotStatus**（`:89-93`）：`slot`、`state`、`responded_by_role|None`、`responded_at|None`。
**DecisionView**（`:96-101`）：`decision`、`status`、`slots`、`has_open_conditions: bool`、`no_external_write: bool = True`（固定）。

### 4.7 監査（`governance.py`）

**Actor**（`:84-86`）：`role: TsteRole`、`actor_id: ActorId|None = None`。
**AuditEvent**（`:98-107`）

| フィールド | 型 | 意味 |
|---|---|---|
| event_id | Identifier | `audit-{uuid hex}` |
| occurred_at | datetime | |
| actor_role | TsteRole | |
| actor_id | ActorId\|None | demo の Actor ヘッダ、または OIDC 仮名 |
| action | Action | |
| outcome | AuditOutcome | allowed / denied |
| run_id | Identifier\|None | |
| target_id | Identifier\|None | |
| detail | AuditDetail\|None | 構造化コードのみ（自由文なし） |

### 4.8 本人申告（`personal.py`, `personal_views.py`）

**PersonInputs**（`personal.py:35-40`）：`preferences`、`offers`、`requests: tuple[SupportRequest]`、`roles: tuple[RoleRequirement]`（Role Card）。すべて既定 `()`。
**PreferenceInput**（`:71-79`）：`use_for_comparison = False`、`career_goals: tuple[Text]`（最大 5）、`stretch_skill_ids: tuple[SkillId]`（最大 10）、`collaboration_needs = ()`、`review_touchpoints_per_week: int|None`（0〜20）、`expires_at: date|None`。
**OfferInput**（`:129-133`）：`skill_ids`（1〜10）、`support_type`、`max_hours_per_week`（0 < x ≤ 20）、`expires_at|None`。
**SupportRequestInput**（`:158-163`）：`offer_id`、`role_id`、`hours_per_week`（0 < x ≤ 20）、`purpose: SupportPurpose|None`、`needed_by: date|None`。自由記述欄はない。
**AnswerInput**（`:171-172`）：`response: AnswerResponse`。
**StoredSupportRequest**（`:175-189`）：`request: SupportRequest`、`dataset_id`、`run_id|None`、`requested_by_role`、`requested_by_id: ActorId|None`、`created_at`、`answered_at|None`、`purpose|None`、`needed_by|None`、`withdrawn_at|None`。
ルータ専用：`PreferenceRequest`＝PreferenceInput＋`dataset_id`、`OfferRequest`＝OfferInput＋`dataset_id`、`DatasetRef`＝`dataset_id`（`tste.py:460-469`）。

| 読み取りモデル | フィールド | 出典 |
|---|---|---|
| MyOffer | `offer: SupportOffer`, `in_effect`, `committed_hours` | `personal_views.py:13-16` |
| MyProfile | `dataset_id, person_id, pseudonym, as_of, preference|None, preference_in_effect, offers, skill_options` | `:19-27` |
| IncomingRequest | `request_id, offer_id, role_id, role_title, project_name, hours_per_week, acceptance_status, requested_by_role, created_at, answered_at, purpose, needed_by, withdrawn_at` | `:30-43` |
| RunSupportRequest | `request_id, offer_id, expert_pseudonym, role_id, role_title, hours_per_week, acceptance_status, created_at, answered_at, purpose, needed_by, withdrawn_at` | `:46-60` |
| MyRole | `role_id, role_title, is_stretch` | `:63-66` |
| MyDecision | `decision_id, created_at, kind, status, my_slot, my_state, my_roles, has_open_conditions, decided_by_role`（rationale・他人の情報なし） | `:69-80` |
| MyActivity | `events: tuple[AuditEvent]` | `:83-84` |

**RoleCardInput**（`role_cards.py:14-21`）：`title: Text`、`objective: Text`、`capacity_hours_per_week`（0 < x ≤ 60）、`required_review_touchpoints_per_week`（0〜20）、`is_critical`、`allows_stretch`、`required_skills`（1〜10 件）。role_id・project_id・period・hard_rules は編集対象外（extra=forbid のため送ると 422）。

### 4.9 Capability Graph（`capability_graph.py`, `capability_diff.py`, `capability_plan.py`, `skill_map.py`）

| モデル | フィールド | 出典 |
|---|---|---|
| SkillDictionary | `version: str`, `aliases: dict[SkillId, SkillId] = {}`（自己別名・連鎖は不可） | `skill_map.py:18-35` |
| EvidenceDetail | `level, status, verified_at, valid_until, provenance, allowed_purposes` | `capability_graph.py:91-97` |
| GraphNode | `id, type, label, status: str|None, evidence|None` | `:100-105` |
| GraphEdge | `source, target, type, coverage, required_level, severity, verified_level, support_status, hours_per_week`（後ろ 6 つは None 可） | `:108-117` |
| SkillCoverageView | `skill_id, required_level, severity, coverage, verified_level, evidence_ids` | `:120-126` |
| SupportView | `request_id, offer_id, expert_label, support_type, hours_per_week, status` | `:129-135` |
| AssetView | `asset_id, name, kind, availability, skill_id` | `:138-145` |
| BackupView | `person_id, label, agreement, evidence_ids`（agreement は常に `"pending"`） | `:148-154` |
| RoleCoverageView | `role_id, title, is_critical, assignee_id, assignee_label, constraint_status, skills, support, assets=(), backups=()` | `:157-167` |
| InterventionView | Intervention と同じ 8 項目 | `:170-180` |
| EffectView | `metric, direction, confidence` | `:183-188` |
| GraphProjection | `projection_version="capgraph-2", taxonomy_version, rules_version, snapshot_hash, data_class="synthetic", run_id, scenario_id, feasibility: str, nodes, edges, roles, warnings, interventions=(), expected_effects=(), blocked_asset_refs=(), opportunity, resilience` | `:191-208` |
| SkillChange | `skill_id, coverage_before/after, verified_level_before/after` | `capability_diff.py:37-42` |
| SupportChange | `offer_id, expert_label, change, status_before/after` | `:45-50` |
| AssetChange | `asset_id, name, change, availability_before/after: str|None` | `:53-58` |
| BackupChange | `person_id, label, change` | `:61-64` |
| RoleChange | `role_id, title, assignee_before/after（表示名）, constraint_before/after, skills, support, assets, backups` | `:67-77` |
| StatusCount | `coverage, before, after` | `:80-83` |
| ProjectionDiff | `from_run_id, from_scenario_id, to_run_id, to_scenario_id, feasibility_before/after, roles, unchanged_roles, skill_status_counts, pending_support_before/after, interventions_before/after` | `:86-99` |
| Complement | `kind, ref, label, status: str, hours_per_week|None` | `capability_plan.py:52-59` |
| ComplementElsewhere | `scenario_id, complement` | `:62-67` |
| GapPlan | `role_id, role_title, skill_id, coverage, required_level, severity, verified_level, here, elsewhere` | `:70-79` |
| ComplementPlan | `plan_version="complements-1", projection_version, taxonomy_version, rules_version, snapshot_hash, data_class="synthetic", run_id, scenario_id, feasibility, gaps, gaps_without_any_complement, warnings` | `:82-94` |

### 4.10 キャパシティ計画・KPI

| モデル | フィールド | 出典 |
|---|---|---|
| WeekLoad | `week_start, week_end, demand_hours, permitted_hours, unmeasured_people, unassigned_roles, state: "within"|"peak"|"unknown"` | `capacity_plan.py:27-38` |
| RoleLoad | `role_id, role_title, period, demand_hours_per_week, allocated_hours_per_week|None, support_confirmed_hours, support_pending_hours` | `:41-48` |
| AdjustmentCandidate | `week_start, role_ids, kinds = ("shift_timing","split_review","accepted_support")` | `:51-54` |
| CapacityPlan | `scenario_id, weeks, roles, candidates, peak_weeks, unknown_weeks` | `:57-63` |
| Indicator | `indicator_id, kind, value|None, minimum|None, maximum|None, sample_size|None` | `kpi.py:67-90` |
| KpiOverview | `dataset_id, generated_at, data_class="synthetic", based_on_run_id|None, based_on_run_at|None, runs_recorded, indicators` | `kpi.py:93-100` |

Indicator の検証（`kpi.py:77-90`）：kind は `KIND_OF[indicator_id]` と一致、`not_measured` は数値を一切持たない、min/max は両方そろう・min ≤ max、value と範囲は同時に持たない。

IndicatorId と種別（`kpi.py:48-64`）：
- computed：`scenarios_offered`, `purposes_covered`, `verified_skill_coverage`（範囲）, `unconfirmed_items`（範囲）, `scenarios_with_unfilled_critical_role`
- recorded：`decision_lead_time_seconds`, `decisions_recorded`, `support_acceptance_share`, `support_response_time_seconds`
- not_measured：`time_to_staff`, `rework`, `time_to_productivity`, `member_buy_in`, `usefulness_share`, `financial_benefit`

---

## 5. API 設計

### 5.0 共通

- ベースパス：`/api/v1/tste`。タグは `tste`（#1〜#27）、`tste-capability-graph`（#28〜#30）。
- リクエストヘッダ：`X-TSTE-Role`（最大 16 文字。demo ではロール指定、OIDC では付与ロールからの選択）、`X-TSTE-Actor`（最大 64 文字。demo のみ意味を持つ）。OIDC ではトークン（ヘッダの扱いは認証器による）。
- エラー応答の形（`app/main.py:39-51`）：`{"error": {"code", "message", "requestId"}}`、ヘッダ `X-Request-ID`。
- 全エンドポイント共通で起こりうるエラー：401 `TSTE_AUTH_NOT_CONFIGURED` / 401 `AUTHENTICATION_REQUIRED` / 403 `TSTE_ROLE_NOT_GRANTED` / 400 `TSTE_ROLE_REQUIRED` / 400 `TSTE_ROLE_INVALID`（2.3）、403 `TSTE_FORBIDDEN`（権限なし）、422 `INVALID_REQUEST`（FastAPI の入力検証。pydantic の model_validator で落ちた場合もこれ。`app/main.py:166-176`）、500 `INTERNAL_ERROR`。
- 応答 JSON は camelCase（TsteModel のエイリアス）。

以下「権限」は Action 名、「監査」は 2.2 の表の内容。

#### #1 GET `/datasets`（`tste.py:235-238`）
- 権限 view_datasets。応答 200 `{datasets: DatasetSummary[]}`。副作用：監査 1 件。

#### #2 GET `/datasets/{dataset_id}/overview`（`:241-247`）
- 権限 view_project。応答 200 `ProjectOverview`（本人申告と Role Card を反映した現在値）。404 `TSTE_DATASET_NOT_FOUND`。

#### #3 GET `/datasets/{dataset_id}/kpi`（`:250-256`）
- 権限 view_kpi（tno_hr も可）。応答 200 `KpiOverview`。404 `TSTE_DATASET_NOT_FOUND`。

#### #4 PUT `/datasets/{dataset_id}/roles/{role_id}`（`:259-273`）
- 権限 edit_role_card。本文 `RoleCardInput`。応答 200 `ProjectOverview`（更新後）。
- エラー：404 `TSTE_DATASET_NOT_FOUND`、404 `TSTE_ROLE_NOT_FOUND`、422 `TSTE_INVALID_REQUEST`（未知スキル、再検証失敗）。
- 副作用：`tste_role_cards` に upsert。以後の run と概要・エクスポートに反映。既存 run は自分のスナップショットを保持。

#### #5 GET `/datasets/{dataset_id}/export?format=json|roles_csv|evidence_csv`（`:276-301`）
- 権限 export_data。`format` は Query 正規表現 `^(json|roles_csv|evidence_csv)$`、既定 `json`。
- 応答 200 `PlainTextResponse`。`Content-Type`：csv 系は `text/csv; charset=utf-8`、json は `application/json; charset=utf-8`。`Content-Disposition: attachment; filename="{dataset_id}.json"`／`"{dataset_id}-roles.csv"`／`"{dataset_id}-evidence.csv"`。
- json は preferences を空にし、資産は USABLE のみ（6.13）。
- エラー：404 `TSTE_DATASET_NOT_FOUND`。不正 format は Query 検証で 422 `INVALID_REQUEST`（試験 `tests/tste/test_api.py:150-151` は 422 を期待）。400 `TSTE_EXPORT_FORMAT_INVALID` は実質到達しない。

#### #6 POST `/datasets/{dataset_id}/scenarios`（`:304-321`）
- 権限 run_scenarios。本文 `RunRequest`（省略可）。応答 201 `StoredRun`。
- エラー：404 `TSTE_DATASET_NOT_FOUND`、422 `TSTE_INVALID_REQUEST`（未知の pin/除外、同一 Role への複数 pin、現行チームなしの keep_team_fixed、keep_team_fixed と食い違う pin）。
- 副作用：`tste_scenario_runs` に 1 行。

#### #7 GET `/scenarios/{run_id}`（`:324-330`）
- 権限 view_run。応答 200 `StoredRun`。404 `TSTE_RUN_NOT_FOUND`。

#### #8 POST `/scenarios/{run_id}/recompute`（`:333-352`）
- 権限 run_scenarios。本文 `RecomputeRequest`（必須。`{}` 可）。応答 201 `RecomputeResult`。
- エラー：404 `TSTE_RUN_NOT_FOUND`、404 `TSTE_DATASET_NOT_FOUND`、422 `TSTE_INVALID_REQUEST`（未知の person/role/offer/資産を指すイベント等）。
- 副作用：新しい run を保存（`parent_run_id` に元 run）。

#### #9 POST `/scenarios/{run_id}/evaluate-team`（`:355-365`）
- 権限 run_scenarios。本文 `TeamEditRequest`。応答 200 `TeamEditResult`。何も保存しない。
- エラー：404 `TSTE_RUN_NOT_FOUND`、422 `TSTE_INVALID_REQUEST`（未知 role/person）。同一 Role の重複は `TeamProposal` 検証で 422 `TSTE_INVALID_REQUEST`（サービス内で生成するため ValueError 扱い）。

#### #10 GET `/scenarios/{run_id}/capacity?scenarioId=`（`:368-387`）
- 権限 view_run。`scenarioId` 1〜64 文字必須。応答 200 `CapacityPlan`。
- エラー：404 `TSTE_RUN_NOT_FOUND`、404 `TSTE_SCENARIO_NOT_FOUND`。

#### #11 GET `/scenarios/{run_id}/decisions`（`:390-396`）
- 権限 view_decisions。応答 200 `{decisions: DecisionView[]}`（created_at 昇順）。404 `TSTE_RUN_NOT_FOUND`。

#### #12 POST `/scenarios/{run_id}/decisions`（`:399-426`）
- 権限 record_decision。本文 `DecisionRequest`。応答 201 `DecisionView`。
- エラー：404 `TSTE_RUN_NOT_FOUND`、422 `TSTE_DECISION_BLOCKED`（メッセージ "This team breaks required conditions and cannot be recommended: …" を 300 文字で切る）、422 `TSTE_INVALID_REQUEST`（存在しないシナリオ、AI 案と違うのに rationale なし、未知 role/person）、422 `INVALID_REQUEST`（DecisionRequest の形の検証）。
- 副作用：`tste_decisions` に 1 行。recommend かつ actor が pl/staffing なら自分のスロットの CONFIRM を `tste_decision_confirmations` に 1 行。監査は allow の 1 件＋成功後 `note` の 1 件（detail `override`／`recorded`、target=decision_id）。

#### #13 POST `/decisions/{decision_id}/confirmations`（`:429-444`）
- 権限 confirm_decision（pl / staffing / member）。本文 `ConfirmationRequest`。応答 200 `DecisionView`。
- エラー：404 `TSTE_DECISION_NOT_FOUND`、422 `TSTE_INVALID_REQUEST`（不要なスロット、他ロールのスロット、member が他人のスロット）。
- 副作用：確認 1 行を追記（上書きしない）。

#### #14 GET `/audit?limit=`（`:447-452`）
- 権限 view_audit（admin のみ）。`limit` 1〜200、既定 100。応答 200 `{events: AuditEvent[]}`（新しい順）。閲覧自体も監査される。

#### #15 GET `/me/profile?datasetId=`（`:536-542`）
- 権限 manage_own_inputs。`datasetId` 1〜64 文字。応答 200 `MyProfile`。
- エラー：403 `TSTE_PERSON_NOT_LINKED`（OIDC）、400 `TSTE_ACTOR_REQUIRED`（demo）、404 `TSTE_DATASET_NOT_FOUND`、404 `TSTE_PERSON_NOT_FOUND`。

#### #16 PUT `/me/preferences`（`:545-555`）
- 本文 `PreferenceRequest`（PreferenceInput＋datasetId）。応答 200 `MyProfile`。
- エラー：#15 と同じ＋422 `TSTE_INVALID_REQUEST`（未知スキル、過去の expires_at）。副作用：`tste_person_preferences` upsert。

#### #17 POST `/me/preferences/revoke`（`:558-564`）
- 本文 `DatasetRef`。応答 200 `MyProfile`。希望が無ければ何も書かない。

#### #18 POST `/me/support-offers`（`:567-577`）
- 本文 `OfferRequest`。応答 **201** `MyProfile`。エラーは #16 と同じ。副作用：`tste_support_offers` に追加。

#### #19 PUT `/me/support-offers/{offer_id}`（`:580-593`）
- 本文 `OfferRequest`。応答 200 `MyProfile`。
- エラー：404 `TSTE_OFFER_NOT_FOUND`（他人の Offer も同じ扱い）、422 `TSTE_INVALID_REQUEST`（上限が約束済み時間未満、未知スキル、過去期限）。

#### #20 POST `/me/support-offers/{offer_id}/revoke`（`:596-604`）
- 本文 `DatasetRef`。応答 200 `MyProfile`。404 `TSTE_OFFER_NOT_FOUND`。

#### #21 GET `/me/support-requests?datasetId=`（`:607-615`）
- 応答 200 `{requests: IncomingRequest[]}`（自分の Offer 宛て、取り下げ済みも含む）。

#### #22 POST `/me/support-requests/{request_id}/answer`（`:618-631`）
- 権限 answer_support。本文 `AnswerInput`。応答 200 `IncomingRequest`。
- エラー：404 `TSTE_REQUEST_NOT_FOUND`（存在しない・他人の Offer 宛て）、422 `TSTE_INVALID_REQUEST`（取り下げ済み、回答済み、承諾時に Offer が利用不可）、404 `TSTE_PERSON_NOT_FOUND`。

#### #23 GET `/me/decisions?datasetId=`（`:634-640`）
- 応答 200 `{decisions: MyDecision[]}`。

#### #24 GET `/me/activity?limit=`（`:643-647`）
- `limit` 1〜100、既定 50。応答 200 `MyActivity`（自分の actor_id の監査イベント、新しい順）。`me()` を呼ぶので本人未特定なら 400/403。

#### #25 GET `/scenarios/{run_id}/support-requests`（`:650-656`）
- 権限 view_support_requests。応答 200 `{requests: RunSupportRequest[]}`。404 `TSTE_RUN_NOT_FOUND`。

#### #26 POST `/scenarios/{run_id}/support-requests`（`:659-671`）
- 権限 request_support。本文 `SupportRequestInput`。応答 201 `RunSupportRequest`。
- エラー：404 `TSTE_RUN_NOT_FOUND`、422 `TSTE_INVALID_REQUEST`（Offer 利用不可、未知 Role、同じ Role×Offer の有効依頼が既にある、上限超過、needed_by が過去）。
- 副作用：`tste_support_requests` に PENDING で 1 行。

#### #27 POST `/scenarios/{run_id}/support-requests/{request_id}/withdraw`（`:674-692`）
- 権限 request_support。本文は任意の `WithdrawInput{expectedRevision?}`。ヘッダー `Idempotency-Key` は任意（ADR-024 Q-5）。応答 200 `RunSupportRequest`。
- エラー：404 `TSTE_REQUEST_NOT_FOUND`（送信者以外・別 run）、409 `TSTE_STALE_REVISION`（読んだ後に回答などで版が進んだ）、409 `TSTE_RETRY_KEY_REUSED`（同じキーで別の内容）、422 `TSTE_INVALID_REQUEST`（取り下げ済み、辞退済み）。
- 同じキーと同じ内容の再送は、最初の結果を返す（「取り下げ済み」にはしない）。
- 副作用：`withdrawn_at` を設定し、版を 1 つ進めて保存（版の比較つき）。再送のキーの記録も同じコミットで残す。

#### #28 GET `/capability-graph/diff?fromRunId&fromScenarioId&toRunId&toScenarioId`（`tste_graph.py:31-59`）
- 4 つとも 1〜64 文字必須。権限 view_run（両 run）。応答 200 `ProjectionDiff`。
- エラー：404 `TSTE_RUN_NOT_FOUND`、404 `TSTE_SCENARIO_NOT_FOUND`、422 `TSTE_GRAPH_DIFF_MISMATCH`。

#### #29 GET `/scenarios/{run_id}/capability-graph/complements?scenarioId=`（`tste_graph.py:62-77`）
- 権限 view_run。応答 200 `ComplementPlan`。404 `TSTE_RUN_NOT_FOUND` / `TSTE_SCENARIO_NOT_FOUND`。

#### #30 GET `/scenarios/{run_id}/capability-graph?scenarioId=`（`tste_graph.py:80-95`）
- 権限 view_run。応答 200 `GraphProjection`。404 `TSTE_RUN_NOT_FOUND` / `TSTE_SCENARIO_NOT_FOUND`。
- #28〜#30 はフラグ OFF なら未登録で、FastAPI の 404 `NOT_FOUND`。

---

## 6. 処理設計

### 6.1 制約評価 `evaluate`（HC-T4）

入力：dataset、proposal、as_of。目的は固定で `PURPOSE = scenario_comparison`（`constraints.py:42`）。

1. 索引作成（`constraints.py:65-84`）。evidence は `allowed_purposes` に scenario_comparison を含むものだけ使う。提案中の未知 role / person は `ValueError`。
2. Role ごと（データセットの Role 順）に（`:397-460`）：
   1. 担当者なし：
      - `is_critical` なら `fill:{role_id}` を FAILED（「必須 Role「…」に担当者がいない」、INFEASIBLE_HARD_CONSTRAINT）、`unfilled` に追加。
      - 必須でなければ制約結果なし。どちらも coverage は全スキル NOT_ASSIGNED。
   2. 担当者あり：
      - `scope:{role_id}`：本人の `approved_scope` に scenario_comparison が無ければ FAILED（「この目的での本人情報の利用が許可されていない」）。許可なら結果は出さない。
      - 必須スキルごとに `_skill_result`。**Hard のスキルだけ** 制約結果に入れる。Soft は coverage にのみ載る（`:444-445`）。
      - `_capacity_result`、`_rule_results`、`_reviewer_results` を追加。
3. スキル判定 `_assess_skill`（`:106-135`）：
   - 「数える evidence」＝ level が UNKNOWN でない・期限切れでない・（verified_by あり または `must_verify=False`）。
   - 数える evidence で要求水準以上があれば **MET**（「充足」）。
   - それ以外で、UNKNOWN の evidence がある、要求水準以上だが数えられない（未検証・期限切れ）evidence がある、または evidence が 1 件も無い → **UNCONFIRMED**（「Evidence が未登録（能力不足とは断定しない）」／「Evidence が未確認または期限切れ（能力不足とは断定しない）」）。
   - 残り（数える evidence はあるがすべて要求水準未満）→ **BELOW_REQUIRED**（「検証済み Evidence が要求水準未満」）。
4. `_skill_result`（`:193-249`）。constraint_id は `skill:{role_id}:{skill_id}`。
   - MET → PASSED。
   - MET でなく、`assignment.is_stretch` かつ `role.allows_stretch` かつ本人がそのスキルを stretch として公開済み → Stretch 判定：
     - 支援者の条件：Offer がそのスキルを含み、種別が MENTOR/REVIEW、専門家が要求水準以上の検証済み evidence を持つ。
     - `_support` の結果で、PASSED は「Stretch（承諾済みの適格な支援者によるレビュー付き）」で coverage SUPPORTED_STRETCH。PENDING_CONFIRMATION は「Stretch: 支援者の承諾待ち」、FAILED は「Stretch に必要な適格な支援者が確保できていない」で、どちらも coverage は元の判定のまま。
   - それ以外：UNCONFIRMED は **PENDING_CONFIRMATION**、BELOW_REQUIRED は **FAILED**。理由コードはどちらも INSUFFICIENT_EVIDENCE。
5. 支援集約 `_support`（`:138-165`）。Role 宛ての依頼について：DECLINED・条件不適合は無視。Offer が利用不可なら blocked、ACCEPTED なら accepted、他は pending。判定は accepted→PASSED、pending→PENDING_CONFIRMATION（SUPPORT_ACCEPTANCE_PENDING）、blocked→FAILED（NETWORK_ACCESS_DENIED）、何もなし→FAILED（MENTOR_UNAVAILABLE）。
6. 稼働 `_capacity_result`（`:252-297`）。constraint_id は `capacity:{role_id}`。
   - 本人の窓が無い → PENDING_CONFIRMATION（「Capacity が未登録（空き状況を確認できない）」）。
   - Role 期間全体を覆う窓が無い → FAILED。
   - available ＝覆う窓の最大値、concurrent ＝同じ人の割当のうち Role 期間が重なるものの時間合計（`hours()`）。concurrent > available なら FAILED（「兼務を含む必要稼働 Xh/週が空き Yh/週を超過」）、それ以外 PASSED。
7. Hard rule `_rule_results`（`:300-336`）。`severity=hard` のルールのみ。constraint_id は `rule:{role_id}:{index}`。
   - proposal.confirmations に (role, index, person) があれば PASSED（「確認済み: …」）。
   - `requires_approval` なら REQUIRES_APPROVAL（「承認待ち: …」、追加代替「権限者に承認を依頼する」）。
   - それ以外は PENDING_CONFIRMATION（「確認待ち: …」、追加代替「条件を満たすことを担当者・管理者が確認する」）。
8. レビュー担当 `_reviewer_results`（`:339-378`）。その Role の Task で `reviewer_role_id` を持つものごとに、constraint_id は `reviewer:{task_id}`。
   - レビュー Role の担当者が `can_serve_as_approver` なら PASSED。
   - そうでなければ、レビュー Role 宛ての依頼のうち「専門家が approver かつ REVIEW/MENTOR」を `_support` で集約。PASSED なら「承諾済みの権限者がレビューする」。他は「レビュー担当の承諾待ち」または「タスク「…」の最終レビューを行う権限者がいない」。
9. `_result`（`:168-190`）：passed 以外で理由コードがあれば、remedies ＝追加代替 ＋ `REASON_CATALOG[code].safe_alternatives`。passed のとき reason_code は None。
10. 件数を数え、`_feasibility`：failed＞0 → infeasible、requires_approval＞0 → awaiting_approval、pending＞0 → feasible_with_confirmations、それ以外 feasible（`:381-388`）。**合否は件数だけで決まり、スコアで相殺する経路は無い。**
11. `confirmed_support_hours_by_role`：割当 Role ごとに、ACCEPTED かつ Offer 利用可能な依頼の時間合計（`:470-477`）。PENDING は数えない。

### 6.2 目的別指標 `compute_metrics`（`metrics.py:39-130`）

| 指標 | 算出 |
|---|---|
| critical_role_coverage | 必須 Role が無ければ 1.0、あれば `round(1 - 未充足必須数/必須数, 4)` |
| verified_skill_coverage | 担当者ありの Role の Hard スキルのうち MET または SUPPORTED_STRETCH の割合（`round(…,4)`）。対象 0 件なら 0.0 |
| unconfirmed_items | counts.pending_confirmation ＋ counts.requires_approval |
| peak_utilization | 割当ごとに（同じ人の期間重複割当の時間合計）÷（covering_window の available）の最大、`round(…,4)`。available 0 は除外 |
| multi_role_people | 2 Role 以上を持つ人数 |
| stretch_roles | `is_stretch` の割当数 |
| disclosed_stretch_wishes | stretch_skill_ids があり scenario_comparison に公開・有効な希望の数（データセット全体） |
| support_hours_confirmed | `confirmed_support_hours_by_role` の合計 |
| support_hours_pending | 割当 Role 宛て・PENDING・Offer 利用可能な依頼の時間合計 |
| cross_location_dependencies | 割当 Role の Task が依存する上流 Task の担当者と勤務地が違う件数 |
| distinct_locations | 担当者の勤務地の種類数 |
| min_core_overlap_hours | 担当者ペアごとのコアタイム（UTC 換算）重複時間の最小、`round(…,2)`。ペアが無ければ None |

勤務地とコアタイムは `covering_window`（Role 期間を覆う最初の窓。無ければ capacity_id 最小の窓）の work_context を人ごとに最初の 1 つ使う。

### 6.3 シナリオ生成 `generate_scenarios`（`generate.py:125-305`）

決定性：乱数は `random.Random(f"{seed}:{vector.name}")`（`search.py:185`）だけ。走査はすべて ID 順か明示的な並べ替え。

1. `config` 既定化、開始時刻を取る。
2. `snapshot = snapshot_hash(dataset, as_of, config)`（keep_team_fixed の展開**前**の config で計算）。
3. `_with_fixed_team`：keep_team_fixed なら現行チームの割当を pin に追加（role_id 昇順）。
4. `improvement`：現行チームがあれば `improve_work_context`（6.9）。
5. `_validate_config`（ValueError で中断）。
6. 候補導出 `derive_options`（`search.py:71-105`）：Role・人を ID 昇順で、`assess_candidate` の `scope_ok` と `capacity_ok`（稼働結果が FAILED でない）を満たす人について：
   - `plain_viable`（Hard スキルに BELOW_REQUIRED が無い）→ 通常 Option（is_stretch=False）。
   - Role が Stretch 可、未 MET の Hard スキルすべてに本人の stretch 公開があり（未 MET が 1 件以上）、各スキルに本人以外の適格な支援 Offer がある（`_has_support`）→ Stretch Option（is_stretch=True）。
   - Option は `pending_skills`（MET 以外の Hard スキル数）と `available_hours`（Role 期間を覆う窓の最大、無ければ 0）を持つ。
7. `constrain_options`（`search.py:108-129`）：verified_only なら `pending_skills == 0` かつ非 Stretch のみ。除外（全 Role または該当 Role）を外す。pin がある Role はその人だけ。
8. 必須 Role または pin のある Role で候補 0 → 失敗 `INFEASIBLE_HARD_CONSTRAINT`（「必須 Role に、必須条件（稼働・期間・水準・利用許可）を満たす候補がいません」＋条件がある場合「。固定・除外・必須基準の設定も候補を絞っています」）、`blocking_role_ids` 付きで返す。メタデータは nodes 0、exhausted True。
9. 探索 `BoundedDfsSearch.search`（`search.py:157-203`）：
   - Role 順：(必須でない, 候補数, role_id) の昇順＝必須を先に・候補の少ない Role から（fail-first）。
   - 期限 ＝ 開始 ＋ `time_limit_seconds`（既定 10 秒）。ベクトルごとの節点予算 ＝ `max(1, node_budget // 3)`（既定 13,333）。
   - 重みベクトル（`search.py:41-45`）。各成分に ObjectivePolicy の倍率を掛ける。

     | name | pending | stretch | load | location | multirole | skip |
     |---|---|---|---|---|---|---|
     | delivery | 3 | 4 | 0.5 | 1 | 0.5 | 6.0 |
     | balanced | 1 | 2 | 3 | 2 | 3 | 6.0 |
     | growth | 1 | -3 | 1 | 1 | 1 | 6.0 |

   - `_run`（`:205-302`）の DFS：各 Role で候補ごとに `utilization` を計算。同じ人の既存割当と合わせ、期間の重なる Role の capacity 合計が各 Role の available を超える、または `max_peak_utilization` を超えるなら枝刈り。
   - コストは次の和で、(コスト, rng.random()) の昇順に試す。乱数は同点の並びを決めるだけ。
     - pending × pending_skills
     - Stretch なら stretch
     - load × util
     - location × (チームの勤務地に無い場所なら 1)
     - multirole × 既存担当数
   - 必須でなく pin も無い Role には「空ける」選択（コスト skip=6.0）を加える。
   - 節点ごとに数え、予算超過で停止、期限超過で停止＋timed_out。解が `solutions_per_vector`（既定 8）に達したら停止。
   - タイムアウトしたら残りのベクトルは回さない。`exhausted` は全ベクトルが停止せず完走した場合のみ True。
10. 各解を `TeamProposal` にし、構成キー（(role, person) の昇順。is_stretch は含まない）で重複除去。`assemble`（6.5）で評価し、**FAILED が 1 件でもあれば捨てる**。残りは指標を計算する。
11. 候補 0 → 失敗。タイムアウトなら SOLVER_TIMEOUT（「探索が時間内に完了せず、候補を得られませんでした」）、それ以外 INFEASIBLE_HARD_CONSTRAINT（「各 Role の候補はいますが、稼働・支援・権限の組合せで成立するチームがありません」＋条件注記）。
12. 構成キー昇順に並べ、`pareto_front`（`pareto.py:27-34`）で非劣解を残す。比較ベクトル（大きいほど良い）は次の 8 成分（`pareto.py:6-17`）。
    - critical_role_coverage
    - verified_skill_coverage
    - −unconfirmed_items
    - −peak_utilization
    - −multi_role_people
    - −cross_location_dependencies
    - −support_hours_pending
    - stretch_roles（公開希望が 0 なら 0）
13. 目的 S1〜S3（`GENERATED_PURPOSES = delivery, balanced, growth`）ごとに、`(purpose_preference, 構成キー)` 最小を選ぶ（`generate.py:233-241`）。同じチームが複数目的に選ばれたら purposes を束ねる。
    - delivery：(−verified_skill_coverage, unconfirmed_items, cross_location_dependencies, support_hours_pending, stretch_roles)
    - balanced：(peak_utilization, cross_location_dependencies, multi_role_people, −verified_skill_coverage, unconfirmed_items)
    - growth：対象は `stretch_roles > 0` の解のみ。キーは (−stretch_roles, −verified_skill_coverage, unconfirmed_items, peak_utilization)。対象が無ければ `UnavailablePurpose`。
      - 公開希望 0 → NO_CONSENTED_PREFERENCE
      - Stretch 可 Role なし → INFEASIBLE_HARD_CONSTRAINT
      - それ以外 → MENTOR_UNAVAILABLE（`generate.py:66-81`）
14. `extended`（＝`realign_enabled`）なら S4/S5（6.8）。副担当候補は pin を外した制約で導出する（`generate.py:245-247`）。
15. scenario_id ＝ `_scenario_id(構成キー)`。説明を作る（6.6）。S5 に選ばれたチームは proposal に backups を付け、不確実性に「副担当の合意が未取得（平常時の稼働には数えません）」を追加。`provisional = timed_out`。
16. `realign` なら S6 を構築（6.8）し、Scenario なら末尾に追加、だめなら unavailable に追加。
17. `ScenarioRun(metadata, scenarios, unavailable_purposes, operating_improvement)` を返す。

### 6.4 支援依頼（送信・回答・取り下げ）と本人申告

送信 `request_support`（`personal_service.py:264-305`）：
1. run を取得（無ければ 404）。データセットは run のスナップショットではなく **現在** のもの（`current_dataset`）。
2. Offer が存在し `is_usable(as_of)` でなければ「this support offer is not available」。
3. Role が無ければ「unknown role: …」。
4. 同じ Offer×Role で DECLINED 以外の依頼がある（取り下げ済みは `load_inputs` で除かれているので数えない）→「a request for this role and expert already exists」。
5. `remaining = max_hours_per_week − committed_hours`（PENDING+ACCEPTED）。`hours_per_week > remaining` →「the expert's declared limit would be exceeded」。
6. `needed_by < as_of` →「the date it is needed by has already passed」。
7. `StoredSupportRequest`（request_id=`req-{12hex}`、PENDING、requested_by_role/id、created_at、purpose、needed_by）を保存し、`RunSupportRequest`（専門家は仮名）を返す。

回答 `answer_request`（`:228-260`）：
1. 依頼が無い → UnknownRequest。
2. 依頼のデータセットに本人が居ない → UnknownPerson。
3. Offer が無い、または専門家が本人でない → UnknownRequest（他人には「存在しない」）。
4. 取り下げ済み →「the requester has withdrawn this request」。
5. PENDING でない →「this request has already been answered」。
6. accept で Offer 利用不可 →「this support offer is no longer available」。
7. ACCEPTED／DECLINED と answered_at を設定して保存。

取り下げ `withdraw_request`（`:307-327`）：
1. 依頼が無い、run_id 不一致、`(requested_by_id, requested_by_role) != (actor.actor_id, actor.role)` → UnknownRequest。demo で actor_id なしの PL は、ロールだけで一致する。
2. 取り下げ済み →「this request has already been withdrawn」。DECLINED →「a declined request cannot be withdrawn」。ACCEPTED は取り下げ可。
3. `withdrawn_at = now` で保存。以後 `load_inputs` から外れるので時間を確保せず、同じ Role×Offer の再依頼を妨げない。

希望：
- `save_preference`：stretch スキルが既知か、expires_at が過去でないかを検査し、`build_preference`（preference_id は `pref-{person_id}`）で上書き。
- `revoke_preference`：`revoked=True`・scope 空で上書き。記録は残る。

Offer：
- 作成：`offer-{person_id}-{12hex}`。
- 更新：本人の Offer に限る。上限 ≥ 約束済み時間。revoked 状態は維持。
- 撤回：`revoked=True`。
- 撤回後も `incoming_requests` には出る。新規依頼・承諾はできない。

### 6.5 支援依頼の下書き `assemble`（`assemble.py:30-100`）

1. `first = evaluate(dataset, proposal)`。
2. Offer ごとの使用時間 `used` ＝ DECLINED 以外の既存依頼の時間合計。
3. `first` の FAILED かつ理由 MENTOR_UNAVAILABLE かつ person_id ありの結果ごとに：
   - `skill:{role}:{skill}`：`qualified_skill_offers(skill, 要求水準)` から下書き。
   - `reviewer:{task}`：Task の `reviewer_role_id` に対し `qualified_review_offers` から下書き。
4. `draft(role_id, offers, excluded_person)`：offer_id 昇順で、本人の Offer は飛ばす。
   - 同じ Role×Offer の依頼（既存・下書き）があれば終了。
   - `hours = min(max_hours − used, max(MIN_DRAFT_HOURS=1.0, Role の required_review_touchpoints_per_week))`。`hours < 1.0` なら次の Offer へ。
   - 採用したら `draft-{role_id}-{offer_id}`（PENDING）を 1 件作って終了。
5. `existing` ＝割当 Role 宛て・DECLINED 以外の既存依頼。
6. 下書きが無ければ `Assembled(proposal, existing, first, dataset)`。あれば、下書きを加えたデータセットで再評価する。下書きは PENDING なので、該当制約は FAILED から PENDING_CONFIRMATION に変わるが、確定時間には入らない。

### 6.6 説明文 `build_explanation`（`explain.py:130-154`）

- `why_selected`：目的ごとの定型文に指標値を埋め込む（`_why`、`:33-66`）。
- `benefits`：目的ごとの定型（`_benefits`、`:69-83`）を重複除去。
- `tradeoffs`：
  - `"想定されるトレードオフ: " + TRADEOFF_TABLE[purpose]`（`:12-19`）。
  - support_hours_pending＞0 なら「支援者の追加レビュー工数 Xh/週が必要」。
  - distinct_locations＞1 なら「N 拠点にまたがるため同期の調整が必要」。
- `uncertainties`（`:86-108`）：
  - 確認待ち・承認待ちの制約メッセージ。
  - 担当 Role 宛ての PENDING 依頼ごとの「{仮名} の支援承諾が未取得（Xh/週は確定工数に含めない）」。
  - provisional なら「探索が時間内に完了していないため暫定案です（最適性は保証されません）」。
  - 常に「探索範囲は限定的です。全体最適や将来の成果は保証しません」。重複除去。
- `differences_from_other_scenarios`（`:115-127`）：他シナリオごとに `_COMPARED` の 7 指標（`:22-30`）を比べ、「{ID} と比べて{指標}が有利/不利（自分 / 相手）」。差が 1 つも無いときは「指標上の差はありません（担当者の組合せのみが異なります）」。
- `evidence_refs`：全制約結果の evidence_refs の重複なし昇順。
- `data_as_of = as_of`。LLM は使わない。

### 6.7 再計算・What-if `recompute`（`scenario_service.py:224-260`）と差分

1. 元 run を取得。`dataset_before` ＝元 run の再構成（base ＋元 run の秘匿化済み入力 ＋元 run のイベント）。
2. `events` ＝元 run のイベント ＋ 今回のイベント（累積）。
3. `dataset_after` ＝ **現在** の本人申告を重ねたデータセットに全イベントを適用（撤回などが差分に出る）。
4. config は元 run のものを基に、RecomputeRequest で None でない項目だけ置換。policy は `request.policy or base.policy`。
5. `_build_run(entry, dataset_after, config, events, parent_run_id=base.run_id, inputs)` で新 run を保存。
6. `impact`：今回のイベントがあれば `compute_impact(dataset_before, dataset_after, 現行チーム, 今回のイベント, as_of)`、無ければ None。
7. `diff = diff_runs(base.run, after.run)`。

イベント適用 `_apply`（`replan.py:126-284`）。最初に `_require` で参照先を検査する。資産は as_of 指定時は `is_visible`、未指定時は NOT_PERMITTED 以外のものだけを「存在する」とみなす。

| EventType | データの変更 |
|---|---|
| member_unavailable | 本人の全 capacity の available を 0.0、本人が専門家の Offer を revoked |
| demand_surge | 対象 Role の capacity を `min(60, +extra_hours)`、touchpoints を `min(20, +extra)`、未保持の extra_skill を Hard 要件として追加 |
| location_change | 本人の全 capacity の勤務地を new_location に |
| stretch_wish | 本人の希望に scenario_comparison を加え stretch スキルを追加（無ければ `pref-event-{person_id}` を新規）、revoked=False |
| reviewer_unavailable | 本人の `can_serve_as_approver=False` |
| synchronous_window | person_id 指定ならその人、無ければ全員の capacity のコアタイムを置換 |
| skill_evidence_stale | 本人の指定スキルの evidence の valid_until を `STALE_SINCE = 2000-01-01` に（＝期限切れ＝未確認） |
| asset_reuse_permission_missing | 資産の reuse_rights を UNKNOWN に |
| mentor_pending | 指定 Offer の ACCEPTED 依頼を PENDING に |
| coordination_issue | データ変更なし（影響分析で協働改善を出す） |

影響分析 `compute_impact`（`replan.py:370-532`）：
1. `reasons`：各イベントの日本語説明（`_describe`）。
2. 現行チームが無ければ、空の影響（reasons のみ）を返す。
3. `team_before/after` ＝変更前後のデータで現行チームを `evaluate_team`。
4. `constraint_changes`：constraint_id の和集合を昇順に見て、状態が変わったもの・片側にしか無いもの。
5. `affected`：
   - 変化のあった Role
   - 不在者が担当する Role
   - demand_surge の Role
   - skill_evidence_stale の人の Role
   - 最後に現行チームの Role と積を取る。
6. 影響 Role の Hard スキルで未充足（MET/SUPPORTED_STRETCH 以外）または担当者不在のもの：本人・不在者以外の `qualified_skill_offers` を `expert_options` に入れる。無ければ `uncovered_needs` に「{Role}: {skill}（{level} 以上）を支援できる Expert が登録されていない」。
7. レビュー Task で、レビュー担当が不在、または `reviewer:` 結果が PASSED でないもの：`additional_review_requirements` に追加し、不在者を除く `qualified_review_offers` を候補にする。候補が無ければ uncovered_needs に追加。
8. demand_surge の追加 touchpoints を review 要件に追加。
9. coordination_issue または synchronous_window があれば、変更後データで `improve_work_context`。
10. 各リストは順序を保って重複除去。

run 差分 `diff_runs`（`diff.py:62-112`）：目的は `delivery, balanced, growth, opportunity, resilience, realign` の順。両方無ければ省略。片方だけなら APPEARED／DISAPPEARED。両方あれば、Role ごとの担当者変化と、ObjectiveMetrics の全数値項目の変化を出し、変化かシナリオ ID 違いがあれば CHANGED、無ければ UNCHANGED。`snapshot_changed` はハッシュ比較。

### 6.8 S4 / S5 / S6

**S4 Opportunity**（`extended.py:98-133`）：
1. 非劣解ごとに `opportunity_metrics` を出す。
   - external_support_count：support_plan のうち専門家がチーム外の Offer の種類数。
   - asset_reuse_count：未充足スキルに合う BLOCKED 以外の資産の種類数。
2. 合計 0 しか無ければ unavailable（NETWORK_ACCESS_DENIED、「チーム外の支援（Expert・再利用できる資産）を取り込める組合せがありません」）。
3. それ以外は (−合計, −verified_skill_coverage, unconfirmed_items, 構成キー) 最小を選ぶ。

**S5 Resilience**（`extended.py:42-77, 135-162`）：
1. `choose_backups`：Role を ID 昇順に見て、その Role の候補（pin なしの制約で導出）から担当者以外を選ぶ。キーは (is_stretch, pending_skills, 既に負った担当数, person_id) の最小。選ばれた人の担当数を +1 する。
2. `resilience_metrics`：
   - single_points_of_failure ＝副担当の無い必須 Role 数
   - backup_coverage ＝副担当のいる Role 割合
   - max_roles_per_person
3. backup_coverage＞0 の非劣解から (SPOF, −coverage, max_roles, unconfirmed_items, −verified_skill_coverage, 構成キー) 最小を選ぶ。
4. 該当が無ければ unavailable（INFEASIBLE_HARD_CONSTRAINT、「必須条件を満たす副担当を置ける Role がありません」）。
5. 副担当は評価・稼働に数えない。

**S6 Re:Align**（`realign.py:219-301`）。
1. 次の場合は UnavailablePurpose を返す。
   - 現行チームなし → NO_BASELINE_TEAM
   - 現行メンバーが除外に含まれる → INFEASIBLE_HARD_CONSTRAINT
   - 現行チームの assemble に FAILED → INFEASIBLE_HARD_CONSTRAINT
   - peak_utilization が max_peak_utilization 超 → INFEASIBLE_HARD_CONSTRAINT
2. 介入 `_interventions`（`:68-147`）：
   - 協働改善アクションの topic を `_TOPIC_KIND`（`:36-43`）で種別に写す。
     - 同期時間・本人申告の働き方 → SYNC_WINDOW / TEAM
     - 決定の記録 → DECISION_LOG / PL
     - 依存関係 → DEFINITION_OF_DONE / PL
     - レビュー枠 → REVIEW_CADENCE / REVIEWER
     - 支援関係 → ASSIGN_REVIEWER / REVIEWER（状態 PENDING_ACCEPTANCE、他は PROPOSED）
   - DECISION_LOG が無ければ 1 件追加。
   - 現行の各割当に DEFINITION_OF_DONE を追加。
   - support_plan の依頼ごとに MENTOR_REVIEW（ACCEPTED なら CONFIRMED、他は PENDING_ACCEPTANCE、effort ＝依頼時間）。
   - intervention_id は `{kind}-{連番}`。
3. 資産介入 `_asset_interventions`（`:150-190`）：
   - BLOCKED の資産は `BlockedAsset(ref=blocked_ref(asset_id))` だけを残す（名前・所有者は出さない）。
   - それ以外は、AGENT なら APPROVED_AGENT（「（下書きのみ。内容は担当者がレビューする）」）、他は ASSET_REUSE。
   - USABLE なら PROPOSED、それ以外は PENDING_APPROVAL。
4. 期待効果 `_effects`（`:193-205`）：種別ごとの (metric, IMPROVE) を metric で重複除去する。REVIEW_CADENCE か ASSIGN_REVIEWER があれば `reviewer_time_commitment`/WORSEN を追加。confidence は常に `"hypothesis"`、数値なし。
5. 説明：目的 REALIGN、provisional=False。不確実性に、承認待ち資産ごとの「{名前} の再利用権限が未確認（承認前は使えません）」と、BLOCKED があれば「再利用が許可されていない資産が N 件あり、利用できません（ASSET_NOT_PERMITTED）」を追加。
6. scenario_id ＝ `S-` + sha256(`realign|{people}|{works}`) 先頭 8 桁大文字（`:208-216`）。同じメンバーの S1〜S3 とは別 ID になる。

### 6.9 協働改善 `improve_work_context`（`operating.py:14-132`）

現行チームを assemble し、摩擦指標を計算する。アクションは次の順で追加する。

1. 勤務地が 2 種以上のとき：
   - 同期時間：コア重複があれば「週次同期に固定」、無ければ「文書中心の非同期運用と短い定例」。
   - 決定の記録。
2. 依存関係：拠点をまたぐ Task 依存ごと。
3. レビュー枠：touchpoints＞0 の Role ごと。
4. 本人申告の働き方：scenario_comparison に公開した希望に `sync_meeting_needed` がある在籍者ごと。
5. 支援関係：touchpoints＞0 の Role の非 approver 担当者ごとに、チーム内の最初の approver（割当順）をレビュー相手として明示。

### 6.10 決定・Override・確認

`record`（`decision_service.py:90-166`）：
1. run を取得。scenario_id 指定があり run に無ければ InvalidDecision（「unknown scenario for this run: …」）。
2. kind=recommend かつシナリオあり：
   1. `final` ＝指定 assignments、無ければ AI 案の assignments。
   2. `evaluate_team(run_id, final)`（run のスナップショットのデータで評価）。blocking（FAILED）があれば `DecisionBlockedError`。何も保存しない。
   3. `feasibility_at_decision` と、passed 以外の制約メッセージを `open_conditions` に保存。
   4. `team_key(final) != team_key(original)` なら Override。rationale が無ければ InvalidDecision（「a team that differs from the AI proposal needs a rationale」）。`OverrideRecord(before, after, changes, feasibility)` を作る。
   5. `required_slots = ("pl","staffing", member:{人}… 昇順)`。
3. `DecisionRecord` を保存（`dec-{uuid}`、snapshot_hash は run のもの）。
4. recommend かつ actor が pl/staffing なら、自分のロールのスロット（`pl`／`staffing`）に CONFIRM を自動記録。
5. `build_view` を返す。hold/reject/request_change は required_slots が空で、状態は常に `recorded`。

`confirm`（`:168-179`）：
1. 決定が無い → UnknownDecision。
2. スロットが required_slots に無い →「this decision does not need that confirmation」。
3. `role_for_slot(slot)` が actor のロールと違う →「this confirmation belongs to a different role」。
4. member で `slot != member:{actor_id}` →「a member can only answer for themselves」。
5. 確認を追記（`conf-{uuid}`）。

`build_view`（`decision.py:149-184`）：
- 確認を (created_at, confirmation_id) 昇順に見て、スロットごとに **最新の回答が勝つ**。過去の回答も保存は残る。
- 非 recommend → RECORDED。いずれか DECLINED → DECLINED。全 CONFIRMED → AGREED_ON_RECORD。それ以外 → AWAITING_CONFIRMATIONS。
- `has_open_conditions = bool(open_conditions)`。全員合意後も open_conditions は残り表示される。`no_external_write=True`。

### 6.11 週次キャパシティ `capacity_plan`（`capacity_plan.py:85-160`）

1. `period` ＝ run の先頭プロジェクトの期間。対象 Role ＝期間が重なる Role。
2. 週 ＝ period.start から 7 日刻み。各週の終わりは `min(start+6日, period.end)`。最大 `MAX_WEEKS = 60` 週。
3. 週ごとに：
   - active ＝週と期間が重なる Role。
   - people ＝ active Role の担当者（重複なし、昇順）。
   - 各人は capacity_id 昇順で最初に週と重なる窓の available を `permitted` に 1 回だけ加える。窓が無ければ `unmeasured` に数える。
   - `demand` ＝ active Role の `capacity_hours_per_week` 合計（担当の有無を問わない）。
   - state：demand ≤ permitted なら `within`。超えるとき、unmeasured＞0 なら `unknown`（ピークと断定しない）、0 なら `peak`。
   - 数値は小数 2 桁に丸める。`unassigned_roles` ＝ active のうち未割当の数。
   - peak の週は `AdjustmentCandidate(week_start, active Role 昇順, kinds=("shift_timing","split_review","accepted_support"))`。
4. Role 別（期間開始, role_id 昇順）：
   - demand ＝ Role の時間。
   - allocated ＝担当者の `hours_per_week or Role 時間` の合計（担当なしは None）。
   - support_plan のうちその Role の依頼を ACCEPTED／PENDING 別に合計。
5. `peak_weeks`・`unknown_weeks` を数える。個人別の稼働率は出さない。

### 6.12 Capability Graph 投影・差分・補完

`build_projection`（`capability_graph.py:226-524`）。すべての状態はシナリオの evaluation から写し、制約は再計算しない。
1. Role ごとの制約状態 ＝その Role の結果の最悪値。順序は failed > requires_approval > pending_confirmation > passed（`_CONSTRAINT_ORDER`、`:83-88`）。
2. evidence は scenario_comparison 許可のものを (person, 正準スキル) で引く。辞書 `SKILL_MAP_V1` は別名なし（`skill_map.py:38`）。
3. 資産：シナリオが opportunity を持つか、ASSET_REUSE/APPROVED_AGENT の介入を持つときだけ、`fits_for_open_skills` の BLOCKED 以外を Role に付ける。
4. ノード：
   - `project:{id}`
   - `role:{id}`（status ＝最悪制約）
   - 担当者 `person:{id}`（ラベルは仮名）
   - `skill:{正準ID}`
   - 担当者・副担当の evidence `evidence:{id}`（EvidenceDetail 付き。ラベルは「Lx の根拠」／「未確認の根拠」）
   - support_plan のうち利用可能な Offer `offer:{id}`（status ＝依頼状態）
   - `asset:{id}`、`task:{id}`、`intervention:{id}`
5. エッジ：
   - PROJECT_HAS_ROLE
   - PERSON_ASSIGNED_TO_ROLE
   - ROLE_NEEDS_SKILL（coverage・必要水準・severity・検証済みレベル）
   - EVIDENCE_SUPPORTS_SKILL
   - PERSON_HAS_VERIFIED_EVIDENCE（evidence 状態が VERIFIED のときだけ）
   - ROLE_NEEDS_SUPPORT（受諾状態・時間）
   - OFFER_SUPPORTS_SKILL（その Role の必須スキルに限る）
   - ASSET_SUPPORTS_SKILL
   - BACKUP_FOR_ROLE
   - TASK_REQUIRES_ROLE
   - INTERVENTION_MODIFIES_TASK_OR_REVIEW（role_id が無ければ先頭プロジェクトへ）
   - 人と人を結ぶエッジは無い。
6. evidence 状態 `evidence_status`（`:211-216`）：unknown → UNKNOWN、期限切れ → EXPIRED、検証済み → VERIFIED、それ以外 → UNVERIFIED。
7. warnings：常に SYNTHETIC_WARNING。別名で結んだ evidence があれば ALIAS_WARNING、backups があれば BACKUP_WARNING。
8. ノードは (NodeType 順, id)、エッジは (type, source, target) で整列。`blocked_asset_refs` は ref の昇順。

`diff_projections`（`capability_diff.py:206-260`）：
- Role 順は after の Role、続いて before にしか無い Role。
- 担当者（表示名）・制約状態・スキル（coverage か検証済みレベルが違う）・支援（offer 単位で状態違い／追加／削除）・資産（availability 違い／追加／削除）・副担当（追加／削除）を比べる。どれも同じ Role は `unchanged_roles` に数える。
- `skill_status_counts` は before/after どちらかで 1 以上の SkillCoverageStatus のみ。
- 他に pending 支援数と介入数の前後を出す。優劣は判定しない。

`plan_complements`（`capability_plan.py:170-235`）：
1. focal の Role×スキルのうち MET 以外を gap とする（SUPPORTED_STRETCH・NOT_ASSIGNED・Soft も含む）。
2. `complements_for`（`:120-167`）で、その投影が持つ補完を集める。
   - SUPPORT：OFFER_SUPPORTS_SKILL エッジのある支援。
   - ASSET：同スキル・BLOCKED 以外の資産。
   - BACKUP：そのスキルの VERIFIED evidence を持つ副担当。
   - REVIEW：種別 assign_reviewer / mentor_review / review_cadence で、role_id がその Role か None の介入。
   - (種別順, ref) で並べる。
3. 同じ run の他シナリオ（scenario_id 昇順）で同じ Role・スキルの補完のうち、focal に無いものを `elsewhere` に入れる。
4. `gaps_without_any_complement` を数える。warnings は SYNTHETIC と NOT_JUDGED の 2 つ。新しい依頼や副担当は作らず、判定も変えない。

### 6.13 KPI・概要・エクスポート

KPI（`kpi_service.py:50-71`, `kpi.py:125-207`）：
- computed（最新 run のみ）：
  - 提案シナリオ数
  - 目的の種類数
  - verified_skill_coverage の範囲（min〜max）
  - unconfirmed_items の範囲
  - 必須 Role 未充足シナリオ数
  - run が無ければ全部 None（ゼロにしない）。シナリオ 0 件なら件数は 0、範囲は None。
- recorded：
  - 決定はこのデータセットの run に属するものだけ。
  - decision_lead_time_seconds ＝ run ごとの最初の決定時刻 − run 作成時刻（負は 0）の中央値。sample_size ＝標本数。
  - decisions_recorded ＝件数（0 は本当の 0）。
  - support_acceptance_share ＝ ACCEPTED ÷ 回答済み（PENDING 以外）。回答済み 0 なら None。
  - support_response_time_seconds ＝ answered_at − created_at（負は 0）の中央値。
  - naive な時刻は UTC とみなす（`_utc`）。
- not_measured：6 指標を数値なしで並べる。
- `runs_recorded` ＝データセットの run 数。

概要 `overview`：projects・roles・tasks と DatasetSummary（人数は件数のみ）。

エクスポート `export`（`scenario_service.py:114-136`）：
- json は `dataset_to_json`（indent=2）。preferences は空、資産は `availability == USABLE` のものだけ。
- roles_csv は `ROLE_COLUMNS` 12 列（`io.py:16-29`）、evidence_csv は `EVIDENCE_COLUMNS` 9 列（`io.py:30-40`）。
- evidence には person_id が入る（PL/Staffing のみ取得可能）。

### 6.14 Role Card 編集（`project_service.py:24-35`, `role_cards.py`）

1. 現在のデータセット（既存の Card 反映済み）から Role を探す。
2. 必須スキルが既知（全 Role の必須スキル ∪ 全 evidence スキル）か検査する。
3. `build_role_card`：既存 Role の dump に入力を上書きして `RoleRequirement` として再検証する。重複スキル・unknown 水準は ValueError。role_id・project_id・period・hard_rules は既存のまま。
4. `{dataset_id}:{role_id}` で upsert（同じ Role への 2 回目の編集は上書き）。
5. 更新後の概要を返す。run は `person_inputs.roles` に Card を持つので、過去の run は作成時の Card で再構成される。

### 6.15 再現性スナップショット（HC-T7）

- `snapshot_hash`（`snapshot.py:9-23`）：次の 5 項目を `json.dumps(sort_keys=True, ensure_ascii=False, separators=(",",":"))` にし、SHA-256 の 16 進。
  - dataset（本人申告・Card・イベント適用後の全内容）
  - as_of
  - config（`time_limit_seconds` を除く）
  - `RULES_VERSION = "tste-rules-3"`
  - `SEARCH_VERSION = "tste-search-2"`（2026-12-28、ADR-025 で S4・S5 の探索を足した）
- `RunMetadata` に snapshot_hash・規則版・探索版・seed・as_of・node_budget・探索節点数・候補数・exhausted・timed_out・elapsed_ms を保存する。`without_timing()` で elapsed_ms を除けば、同じ入力と seed から同じ内容になる（試験 `test_reproducible_for_same_snapshot_and_seed`）。
- `StoredRun` は config（展開前）・applied_events・parent_run_id・`redact_for_snapshot(inputs)` を保存する。
- `redact_for_snapshot`（`personal.py:82-107`）：
  - 撤回済み・未公開の希望は preference_id・person_id・`disclosure_scope=()`・revoked だけを残す。
  - 公開中の希望は career_goals を空にする。
  - Offer・依頼・Card はそのまま。
- run の再構成（`_dataset_of`）は、カタログの `build()` ＋秘匿化済み入力 ＋適用済みイベント。グラフ・キャパシティ・決定評価・再計算の before はこれを使う。

---

## 7. シーケンス

### 7.1 シナリオ生成（#6）

```mermaid
sequenceDiagram
  participant C as Client
  participant R as routes/tste.py
  participant G as AccessGate
  participant A as AuditStore
  participant S as ScenarioService
  participant P as PersonStore
  participant D as domain.generate
  participant RS as RunStore
  C->>R: POST /datasets/{id}/scenarios (RunRequest?)
  R->>R: get_gate (demo/oidc でロール解決)
  R->>G: require(RUN_SCENARIOS, target=id, detail=generate)
  G->>A: append(AuditEvent allowed/denied)
  alt 拒否
    R-->>C: 403 TSTE_FORBIDDEN
  end
  R->>S: run(id, request)
  S->>S: _entry(id) / SearchConfig 作成
  S->>P: load_inputs(id)（取り下げ済み依頼は除く）
  S->>S: apply_person_inputs(entry.build(), inputs)
  S->>D: generate_scenarios(dataset, as_of, config, current_team, realign, extended)
  D->>D: snapshot_hash → options → DFS(3 vectors) → assemble/evaluate → pareto → 目的別選択 → S4/S5/S6 → explanation
  D-->>S: ScenarioRun
  S->>S: StoredRun(ラベル, redact_for_snapshot(inputs))
  S->>RS: save(StoredRun) commit
  S-->>R: StoredRun
  R-->>C: 201 StoredRun
```

### 7.2 決定の記録と確認（#12, #13）

```mermaid
sequenceDiagram
  participant PL as PL
  participant M as Member
  participant R as routes
  participant G as AccessGate
  participant DS as DecisionService
  participant SS as ScenarioService
  participant ST as DecisionStore
  PL->>R: POST /scenarios/{run}/decisions {kind:recommend, scenarioId, assignments?, rationale?}
  R->>G: require(RECORD_DECISION, detail=kind:recommend)
  R->>DS: record(run, actor, req)
  DS->>SS: get_run(run)
  DS->>SS: evaluate_team(run, final)（run のスナップショットで評価）
  alt FAILED あり
    DS-->>R: DecisionBlockedError
    R-->>PL: 422 TSTE_DECISION_BLOCKED（保存なし）
  end
  DS->>DS: open_conditions / override 判定（差分ありで rationale 必須）
  DS->>ST: save_decision(DecisionRecord)
  DS->>ST: save_confirmation(slot=pl, confirm)（自動）
  DS-->>R: DecisionView(awaiting_confirmations)
  R->>G: note(RECORD_DECISION, target=decision_id, detail=override|recorded)
  R-->>PL: 201 DecisionView
  M->>R: POST /decisions/{id}/confirmations {slot: member:p-x, response}
  R->>G: require(CONFIRM_DECISION, detail=confirm:member:p-x)
  R->>DS: confirm(id, actor, req)
  DS->>ST: get_decision
  DS->>DS: スロット必要か・ロール一致か・本人か
  DS->>ST: save_confirmation（追記）
  DS->>ST: list_confirmations → build_view（最新回答が勝つ）
  R-->>M: 200 DecisionView
```

### 7.3 支援依頼：送信・回答・取り下げ（#26, #22, #27）

```mermaid
sequenceDiagram
  participant PL as PL/Staffing
  participant E as Expert(member)
  participant R as routes
  participant PS as PersonalService
  participant SS as ScenarioService
  participant P as PersonStore
  PL->>R: POST /scenarios/{run}/support-requests {offerId, roleId, hoursPerWeek, purpose?, neededBy?}
  R->>PS: request_support(run, actor, input)
  PS->>SS: get_run / current_dataset
  PS->>PS: Offer 利用可・Role 実在・重複なし・上限内・neededBy ≥ as_of
  PS->>P: save_request(PENDING)
  R-->>PL: 201 RunSupportRequest
  E->>R: POST /me/support-requests/{req}/answer {response: accept}
  R->>R: me(gate) → person_id
  R->>PS: answer_request(req, person, accept)
  PS->>P: get_request
  PS->>PS: 本人の Offer か・未取り下げ・PENDING・Offer 利用可
  PS->>P: save_request(ACCEPTED, answeredAt)
  R-->>E: 200 IncomingRequest
  PL->>R: POST /scenarios/{run}/support-requests/{req}/withdraw
  R->>PS: withdraw_request(run, req, actor)
  PS->>P: get_request
  PS->>PS: 送信者（actor_id, role）一致・run 一致・未取り下げ・未辞退
  PS->>P: save_request(withdrawnAt=now)
  R-->>PL: 200 RunSupportRequest
  Note over P: 以後 load_inputs から除外（時間を確保しない）
```

### 7.4 変更つき再計算（#8）

```mermaid
sequenceDiagram
  participant C as PL
  participant R as routes
  participant S as ScenarioService
  participant D as domain
  participant RS as RunStore
  C->>R: POST /scenarios/{run}/recompute {events:[member_unavailable p-a], seed?}
  R->>S: recompute(run, req)
  S->>RS: get(run)
  S->>D: dataset_before = apply_events(base+redacted inputs, base.events)
  S->>S: current_dataset（現在の本人申告）
  S->>D: dataset_after = apply_events(current, base.events + req.events)
  S->>S: config を部分置換
  S->>D: generate_scenarios(dataset_after, ...)
  S->>RS: save(新 StoredRun, parent_run_id=run)
  S->>D: compute_impact(before, after, 現行チーム, req.events)
  S->>D: diff_runs(base.run, after.run)
  R-->>C: 201 RecomputeResult{after, diff, impact}
```

### 7.5 キャパシティ表示（#10）

```mermaid
sequenceDiagram
  participant C as PL/Staffing
  participant R as routes
  participant G as AccessGate
  participant CP as CapacityPlanService
  participant S as ScenarioService
  participant D as domain.capacity_plan
  C->>R: GET /scenarios/{run}/capacity?scenarioId=S-XXXX
  R->>G: require(VIEW_RUN, run, detail=capacity_plan)（検索より前）
  R->>CP: plan(run, scenarioId)
  CP->>S: get_run(run)
  CP->>CP: シナリオ検索（無ければ UnknownScenarioError → 404）
  CP->>S: dataset_for_run(stored)
  CP->>D: capacity_plan(dataset, scenario, stored.project.period)
  D-->>CP: CapacityPlan(weeks, roles, candidates, peak_weeks, unknown_weeks)
  R-->>C: 200 CapacityPlan
```

---

## 8. 状態遷移

### 8.1 支援依頼

`acceptance_status`（pending / accepted / declined）と `withdrawn_at` の組み合わせ。

```mermaid
stateDiagram-v2
  [*] --> pending: request_support（PL/Staffing）
  pending --> accepted: answer accept（専門家、Offer 利用可）
  pending --> declined: answer decline（専門家）
  pending --> withdrawn_pending: withdraw（送信者）
  accepted --> withdrawn_accepted: withdraw（送信者）
  declined --> [*]: 取り下げ不可・再回答不可
  withdrawn_pending --> [*]: 回答不可・再取り下げ不可
  withdrawn_accepted --> [*]
  state "pending + withdrawn_at" as withdrawn_pending
  state "accepted + withdrawn_at" as withdrawn_accepted
```

- accepted / declined は再回答できない（「this request has already been answered」）。
- 取り下げ後は `load_inputs` から外れるので、エンジン・重複検査・約束時間に影響しない。declined も約束時間・重複検査の対象外（`committed_hours` と重複検査が DECLINED を除くため）。
- What-if `mentor_pending` は run 内のデータだけを accepted → pending に戻す（DB は変えない）。

### 8.2 決定と確認

```mermaid
stateDiagram-v2
  [*] --> recorded: hold / reject / request_change（スロットなし）
  [*] --> awaiting_confirmations: recommend（pl/staffing は自スロット自動 confirm）
  awaiting_confirmations --> awaiting_confirmations: confirm（未回答スロットが残る）
  awaiting_confirmations --> agreed_on_record: 全スロット confirm
  awaiting_confirmations --> declined: どれかのスロットが decline
  declined --> awaiting_confirmations: 同スロットが後で confirm（最新回答が勝つ）
  agreed_on_record --> declined: 後で decline
  declined --> agreed_on_record: decline を confirm で上書きし全員 confirm
```

スロット状態は pending → confirmed / declined。confirmed と declined は、同じスロットの新しい回答で何度でも入れ替わる。保存は追記で、状態は導出値（`build_view`）。agreed_on_record になっても配置は行われない（`no_external_write=True`）。

### 8.3 希望・Offer の撤回

```mermaid
stateDiagram-v2
  state 希望 {
    [*] --> 未公開: save(use_for_comparison=false)
    [*] --> 公開中: save(use_for_comparison=true)
    未公開 --> 公開中: save(true)
    公開中 --> 未公開: save(false)
    公開中 --> 期限切れ: as_of > expires_at
    公開中 --> 撤回: revoke（revoked=true, scope=()）
    未公開 --> 撤回: revoke
    撤回 --> 公開中: save(true)（revoked=false で上書き）
  }
  state Offer {
    [*] --> 有効: create
    有効 --> 有効: update（上限 ≥ 約束済み）
    有効 --> 期限切れ_O: as_of > expires_at
    有効 --> 撤回_O: revoke（revoked=true）
    撤回_O --> 撤回_O: update（revoked は維持）
  }
```

撤回した Offer を有効に戻す API は無い（`update_offer` は `revoked=current.revoked` を維持する。`personal_service.py:187-189`）。希望は再保存で `revoked=False` になる（`build_preference`）。撤回は次の run から効き、過去の run は作成時のスナップショットを保持する。

---

## 9. 監査とエラー処理

### 9.1 監査イベント

- 記録の契機：
  - `allow()` → `AccessGate.require` は、許可でも拒否でも業務処理の **前** に 1 件書く（`access.py:70-88`）。
  - 決定記録の成功後だけ `note()` でもう 1 件（`tste.py:420-425`）。
- 項目は 4.7 の AuditEvent。`actor_id` は demo では `X-TSTE-Actor`、OIDC では仮名 subject。
- detail の値は 2.2 表のとおり固定コード、または `kind:{DecisionKind}`、`format:{format}`、`{response}:{slot}`、`answer:{response}` の組み立て。正規表現 `^[A-Za-z0-9_:.\-]{1,80}$` に合わないと AuditEvent の生成で検証エラーになる。
- 自由記述（rationale、purpose の文面等）は監査に入れない。
- 閲覧：
  - `GET /audit`（admin、新しい順、1〜200 件）。
  - `GET /me/activity`（本人の actor_id 分のみ、1〜100 件）。
- 保存：`tste_audit_events` へ 1 件ごとにコミット。
- オフラインの identity link コマンドも同じストアに `manage_identity_links` を書く（`app/commands/tste_identity_links.py:30-34` で import）。

### 9.2 エラーコード一覧

| HTTP | code | 発生箇所 | 条件 |
|---|---|---|---|
| 401 | TSTE_AUTH_NOT_CONFIGURED | `tste.py:133-139`, `auth_gate.py:20-25` | 本番で TSTE 認証未設定／OIDC で認証器なし |
| 401 | AUTHENTICATION_REQUIRED | `auth_gate.py:28-31` | トークン検証失敗 |
| 403 | TSTE_ROLE_NOT_GRANTED | `auth_gate.py:41-46`, `tste.py:145-148` | 付与されていないロール／TsteRole に無い名前 |
| 400 | TSTE_ROLE_REQUIRED | `auth_gate.py:47-52` | 複数ロール付与でロール未指定 |
| 400 | TSTE_ROLE_INVALID | `tste.py:164-167` | demo でロール名・Actor が不正 |
| 403 | TSTE_FORBIDDEN | `tste.py:199-206` | 権限表で不許可 |
| 403 | TSTE_PERSON_NOT_LINKED | `tste.py:486-493` | OIDC で本人リンクなし（member） |
| 400 | TSTE_ACTOR_REQUIRED | `tste.py:495-500` | demo で Actor なし（本人画面） |
| 404 | TSTE_DATASET_NOT_FOUND | `tste.py:229-232` | カタログに無い |
| 404 | TSTE_RUN_NOT_FOUND | `tste.py:217-220` | run が無い |
| 404 | TSTE_DECISION_NOT_FOUND | `tste.py:223-226` | 決定が無い |
| 404 | TSTE_ROLE_NOT_FOUND | `tste.py:268-271` | Role Card 編集で Role が無い |
| 404 | TSTE_SCENARIO_NOT_FOUND | `tste.py:382-387`, `tste_graph.py:48-53, 72-77, 90-95` | run にシナリオが無い |
| 404 | TSTE_PERSON_NOT_FOUND | `tste.py:507-512` | 本人がデータセットに居ない |
| 404 | TSTE_OFFER_NOT_FOUND | `tste.py:513-516` | Offer が無い／本人のものでない |
| 404 | TSTE_REQUEST_NOT_FOUND | `tste.py:517-520` | 依頼が無い／本人宛てでない／送信者でない |
| 400 | TSTE_EXPORT_FORMAT_INVALID | `tste.py:290-295` | 実質到達しない（Query 検証が先） |
| 422 | TSTE_INVALID_REQUEST | `tste.py:209-214` | サービスの ValueError（メッセージ先頭 200 文字） |
| 422 | TSTE_DECISION_BLOCKED | `tste.py:412-417` | Hard 制約違反チームの recommend |
| 422 | TSTE_GRAPH_DIFF_MISMATCH | `tste_graph.py:54-59` | 異なるデータセットの run の比較 |
| 422 | INVALID_REQUEST | `app/main.py:166-176` | FastAPI の入力検証（未知フィールド、範囲外、model_validator） |
| 404 | NOT_FOUND | `app/main.py:178-194` | ルート無し（グラフのフラグ OFF など） |
| 500 | INTERNAL_ERROR | `app/main.py:196-209` | 未処理例外 |

`TSTE_INVALID_REQUEST` の主なメッセージ：
- 生成・再計算：「unknown role or person in pin: …」「a role can be pinned to only one person」「unknown role or person in exclusion: …」「keep_team_fixed requires a current team」「pin conflicts with keep_team_fixed: …」「unknown person_id/role_id/offer_id/asset_id in event: …」
- 提案の検証：「unknown role_id in proposal: …」「unknown person_id in proposal: …」「a role can have only one assignee in a proposal」
- 決定：「unknown scenario for this run: …」「a team that differs from the AI proposal needs a rationale」「this decision does not need that confirmation」「this confirmation belongs to a different role」「a member can only answer for themselves」
- 本人申告：「unknown skill: …」「expires_at must not be in the past」「the limit is below hours already promised on this offer」
- 支援依頼：「this support offer is not available」「unknown role: …」「a request for this role and expert already exists」「the expert's declared limit would be exceeded」「the date it is needed by has already passed」「the requester has withdrawn this request」「this request has already been answered」「this support offer is no longer available」「this request has already been withdrawn」「a declined request cannot be withdrawn」

---

## 10. 不変条件の実装

| 条件 | 実装箇所と方法 | 確認する試験 |
|---|---|---|
| **HC-T1** 総合人物スコア禁止 | ・`ObjectiveMetrics` は 12 項目を並べるだけで合成しない（`scenario.py:68-82`）。<br>・パレートは支配関係による選別のみ（`pareto.py`）。<br>・目的別の選択は辞書式キーで、チーム単位。<br>・`ExpectedEffect` は方向と `"hypothesis"` のみで数値なし（`scenario.py:140-145`）。<br>・KPI は集計値と範囲のみで、not_measured は数値禁止（`kpi.py:77-90`）。<br>・グラフ・差分・補完は優劣やランクを付けない（`capability_diff.py:1-6`, `capability_plan.py:1-8`）。<br>・PersonLabel は仮名と現職のみ。 | `test_generation.py::test_output_has_no_person_score_ranking_or_relationship_fields`、`test_api.py::test_responses_carry_no_person_scores_rankings_or_relationship_fields`、`test_replan_responses_carry_no_…`、`test_capability_graph.py::test_the_projection_has_no_score_rank_or_relationship_vocabulary`、`test_capability_diff.py::test_a_difference_carries_no_verdict_score_or_rank`、`test_capability_plan.py::test_the_plan_has_no_score_rank_best_or_compatibility_vocabulary`、`test_kpi.py::test_indicator_names_carry_no_person_scoring_vocabulary`、`test_extended.py::test_the_new_scenarios_carry_no_scores_or_rankings`、`test_realign.py::test_effects_are_directions_labelled_as_hypotheses_never_numbers`、`test_schema_forbidden_fields.py` |
| **HC-T2** 関係データ遮断 | ・`app/tste/` は標準ライブラリ・pydantic・`app.tste.*` のみ import（`app/tste/__init__.py`）。<br>・Expert/Mentor は本人が申告した `SupportOffer` だけが情報源（`models.py:192-209`、`qualified_*_offers`）。<br>・TSTE テーブルに関係データへの外部キーは無い（`tste_person.py:26` の docstring）。<br>・グラフに人と人のエッジは無い。 | `test_boundary.py`（AST の import 許可リスト、動的 import 検出、`relationship_strength` 文字列の不在）、`test_schema_forbidden_fields.py`（relationship/interaction/centrality 等の語）、`test_capability_graph.py::test_people_are_only_linked_to_their_role_and_their_evidence` |
| **HC-T3** 保護属性・推定禁止 | ・`TstePerson` は職務参照のみ（`models.py:105-113`）。<br>・`CollaborationNeed` は本人申告の閉じた 4 値（`enums.py:89-95`）。<br>・支援依頼の目的は固定 4 値で自由記述なし（`personal.py:148-163`）。<br>・career_goals（自由記述）はエンジンが読まず、run スナップショットからも除く（`personal.py:82-107`）。<br>・説明はテンプレートで LLM なし。 | `test_schema_forbidden_fields.py::test_no_forbidden_field_names / test_no_forbidden_enum_values / test_collaboration_needs_are_a_closed_self_declared_list`、`test_support_request_details.py::test_an_unknown_purpose_a_past_date_or_free_text_is_refused`、`test_personal.py::test_what_a_person_writes_never_reaches_anyone_else`、`test_a_stored_run_carries_nothing_that_was_not_disclosed` |
| **HC-T4** Hard は相殺しない／未確認は保留 | ・feasibility は制約件数だけで決まる（`constraints.py:381-388`）。<br>・UNKNOWN・未検証・期限切れの evidence は UNCONFIRMED → PENDING_CONFIRMATION（`constraints.py:120-131, 239-241`）。<br>・`SkillRequirement` は unknown 水準を要求にできない（`models.py:68-72`）。<br>・`verified_level=None` は「未検証」。<br>・FAILED のある候補チームは捨てる（`generate.py:194-195`）。<br>・決定で FAILED は記録不可（`decision_service.py:110-111`）。<br>・`can_mark_executable` は FEASIBLE のみ。<br>・資産は UNKNOWN を許可扱いしない（`assets.py:25-38`）し、制約を通さない。<br>・skill_evidence_stale は「期限切れ＝未確認」にする。<br>・キャパシティは未測定の人がいれば unknown（`capacity_plan.py:107-109`）。 | `test_constraints.py::test_no_evidence_record_is_pending_not_failed / test_unknown_evidence_is_pending_and_never_called_lacking / test_expired_evidence_is_pending_reconfirmation / test_no_failure_is_ever_offset_by_anything_else`、`test_domain.py::test_requirement_cannot_demand_unknown_level`、`test_generation.py::test_teams_violating_hard_constraints_are_discarded_even_if_search_returns_them`、`test_decisions.py::test_an_override_that_breaks_required_conditions_is_refused_and_not_stored`、`test_assets.py::test_unknown_is_never_read_as_permitted / test_an_asset_never_makes_a_constraint_pass`、`test_whatif_extension.py::test_stale_evidence_reads_as_unconfirmed_never_as_unable`、`test_capacity_plan.py::test_unmeasured_hours_make_a_week_unknown_not_a_peak`、`test_capability_graph.py::test_an_unknown_level_is_shown_as_unknown_and_never_as_a_shortfall` |
| **HC-T5** 人間決裁・Shadow Mode | ・人事・配置システムへの書き込み経路は無い（ScenarioService・DecisionService の docstring、`scenario_service.py:56`, `decision_service.py:57`）。<br>・`Scenario.human_decision_required=True`、`DecisionView.no_external_write=True`。<br>・「合意」は記録で、配置確定ではない（`decision.py:1-5`）。<br>・Override は差分（before/after/changes/feasibility）と rationale を保存（`decision_service.py:118-138`）。<br>・`evaluate-team` は保存しない。<br>・副担当・資産・介入は提案状態（pending/proposed）で返す。 | `test_decisions.py::test_no_route_can_write_to_staffing_or_confirm_a_placement / test_override_stores_the_diff_and_requires_a_reason / test_recommendation_waits_for_every_required_confirmation`、`test_api.py::test_evaluate_team_blocks_a_violating_edit_and_never_saves_anything`、`test_generation.py::test_every_scenario_is_hard_constraint_clean_and_needs_a_human`、`test_realign.py::test_a_person_can_be_asked_about_s6_but_nothing_is_placed` |
| **HC-T6** 同意と公開範囲 | ・希望は `is_usable_for(scenario_comparison)` のときだけ使う（`models.py:184-189`）。<br>・既定は非公開（`PreferenceInput.use_for_comparison=False`）。<br>・非公開は growth が出ないだけで、他の案は作る（`NO_CONSENTED_PREFERENCE`）。<br>・撤回は記録を残し使わない（`personal.py:124-126`）。<br>・エクスポートに preferences を出さない（`scenario_service.py:117-121`）。<br>・Expert の支援は ACCEPTED のみ確定時間に数える（`constraints.py:151-156, 470-477`）。<br>・下書きは必ず PENDING（`assemble.py:59-67`）。<br>・承諾は専門家本人のみ（`personal_service.py:235-239`）。<br>・Offer は `expert_support` の公開範囲が必要。 | `test_personal.py`（`test_not_disclosing_never_blocks_a_scenario`、`test_withdrawing_stops_use_from_the_next_run_and_shows_in_the_diff`、`test_support_counts_only_after_the_expert_accepts`、`test_only_the_expert_can_answer_and_only_once` ほか）、`test_generation.py::test_growth_needs_a_disclosed_wish_but_neutral_scenarios_still_exist / test_undisclosed_preference_content_does_not_change_results`、`test_api.py::test_export_never_includes_person_preferences / test_support_plan_is_pending_and_not_counted_as_confirmed`、`test_constraints.py::test_stretch_requires_the_persons_own_disclosure` |
| **HC-T7** 再現性・監査 | ・`snapshot_hash`・`RULES_VERSION`・`SEARCH_VERSION`・seed・config・applied_events・parent_run_id・秘匿化済み入力を run に保存（`generate.py:141-154`, `views.py:72-85`）。<br>・乱数は seed とベクトル名で初期化。<br>・全アクセス（許可・拒否）を監査（`access.py:70-88`）。<br>・決定と確認は追記のみ。<br>・投影・補完計画に snapshot_hash・規則版・投影版を載せる。 | `test_generation.py::test_reproducible_for_same_snapshot_and_seed / test_snapshot_changes_when_inputs_or_seed_change / test_time_limit_is_excluded_from_snapshot`、`test_api.py::test_same_seed_gives_the_same_snapshot_and_scenarios`、`test_decisions.py::test_denied_attempts_are_audited_with_the_actor / test_runs_views_and_exports_are_audited / test_every_audit_event_is_structured_and_has_no_free_text / test_confirmations_are_kept_not_overwritten`、`test_role_cards.py::test_a_run_keeps_the_cards_it_was_made_with`、`test_personal.py::test_each_run_keeps_the_declarations_it_was_made_with` |

架空データ限定（MVP0）：カタログは架空データ 2 件のみ（`catalog.py:1`）。`DatasetSummary.is_fictitious=True`、グラフ・補完・KPI は `data_class="synthetic"` と架空データの警告を返す。

---

## 11. 定数・設定値一覧

| 名前 | 値 | 出典 |
|---|---|---|
| RULES_VERSION | `"tste-rules-3"` | `app/tste/domain/scenario.py:12` |
| SEARCH_VERSION | `"tste-search-2"` | `scenario.py:13` |
| SearchConfig.node_budget | 40,000（≥100） | `scenario.py:63` |
| SearchConfig.solutions_per_vector | 8（1〜64） | `scenario.py:64` |
| SearchConfig.time_limit_seconds | 10.0（>0） | `scenario.py:65` |
| ベクトルごとの節点予算 | `max(1, node_budget // 3)` ＝ 13,333 | `search.py:169` |
| 重みベクトル | delivery(3,4,0.5,1,0.5)、balanced(1,2,3,2,3)、growth(1,-3,1,1,1)、skip=6.0 | `search.py:31-45` |
| 乱数シード | `f"{seed}:{vector.name}"` | `search.py:185` |
| ObjectivePolicy 重み | 既定 1.0、0〜5 | `scenario.py:33-37` |
| max_peak_utilization | 0 < x ≤ 1.5 | `scenario.py:39` |
| RunRequest.seed | 0〜2^31-1、既定 0 | `views.py:89` |
| GENERATED_PURPOSES | delivery, balanced, growth | `generate.py:41-45` |
| scenario_id | `S-` + sha256 先頭 8 桁大文字 | `generate.py:61-63`, `realign.py:208-216` |
| MIN_DRAFT_HOURS | 1.0 | `assemble.py:19` |
| 下書き依頼 ID | `draft-{role_id}-{offer_id}` | `assemble.py:61` |
| STALE_SINCE | 2000-01-01 | `replan.py:107` |
| demand_surge 上限 | capacity 60、touchpoints 20 | `replan.py:164-171` |
| PROJECTION_VERSION | `"capgraph-2"` | `capability_graph.py:40` |
| PLAN_VERSION | `"complements-1"` | `capability_plan.py:27` |
| SKILL_MAP_VERSION | `"skill-map-v1"`（別名 0 件） | `skill_map.py:15, 38` |
| MAX_WEEKS | 60 | `capacity_plan.py:24` |
| CANDIDATE_KINDS | shift_timing, split_review, accepted_support | `capacity_plan.py:23` |
| EXPORT_FORMATS | json, roles_csv, evidence_csv | `scenario_service.py:30` |
| 監査一覧 limit | 1〜200、既定 100 | `tste.py:449` |
| 本人活動 limit | 1〜100、既定 50 | `tste.py:644` |
| X-TSTE-Role / X-TSTE-Actor 長さ | 16 / 64 | `tste.py:122, 127` |
| DecisionRequest.assignments | 最大 40 | `decision.py:108` |
| Rationale | 1〜1000 文字 | `decision.py:20` |
| PreferenceInput | career_goals ≤5、stretch ≤10、touchpoints 0〜20 | `personal.py:75-78` |
| Offer / Request 時間 | 0 < x ≤ 20 | `models.py:199, 218`, `personal.py:132, 161` |
| 監査 ID 書式 | `audit-{uuid hex}` | `access.py:36` |
| run / decision / confirmation / request / offer ID | `run-{uuid}` / `dec-{uuid}` / `conf-{uuid}` / `req-{12hex}` / `offer-{person}-{12hex}` | `scenario_service.py:66`, `decision_service.py:142, 80`, `personal_service.py:290, 167` |
| 資産匿名参照 | `asset-ref-` + sha256 先頭 8 桁 | `assets.py:46-47` |
| 架空データの基準日 | AS_OF=2026-11-09、PERIOD=2026-11-16〜2027-01-31 | `fixtures/demo.py:34-35` |
| 環境変数 | `NETWORK_COMPASS_TSTE_V3_SCENARIOS`（S4/S5/S6、既定 OFF）、`NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`（グラフ API、既定 OFF）、`NETWORK_COMPASS_TSTE_AUTH`（demo/oidc）、`NETWORK_COMPASS_TSTE_ROLE_MAP`（`group=role,…`）。真と読む値は `1/true/yes/on` | `app/settings.py:90, 92, 111, 131, 187-228` |

---

## 12. 試験との対応（`tests/tste/`）

| ファイル | 対象 | 主な確認内容 |
|---|---|---|
| `test_domain.py` | models, dataset, io | evidence の unknown・期限切れ、要件水準、SkillId 形式、参照整合性、ID 重複、デモの形、JSON/CSV の往復、frozen・未知フィールド拒否 |
| `test_constraints.py` | constraints | 保留と失敗の区別、承認待ち、兼務超過、Capacity 未登録・期間外、必須 Role 未充足、目的外 evidence、Soft、Stretch（承諾済み／承諾待ち／支援なし／同意なし／不許可 Role）、レビュー権限、代替案、決定性、相殺なし |
| `test_generation.py` | generate, search, pareto, explain, operating | 3 目的の網羅または理由、重複チーム排除、growth と同意、非公開情報の不影響、名前が結果に影響しないこと、説明、再現性、snapshot、タイムアウト（SOLVER_TIMEOUT・provisional）、候補なしの理由、協働改善、探索の差し替え、違反チームの破棄、パレート、PoV 規模 10 秒以内 |
| `test_policy_and_edit.py` | policy, pin/除外, diff, edit | verified_only、ピーク上限、重みの効き、pin・除外、run 差分、手動編集の判定 |
| `test_api.py` | ルータ全般 | データセット・概要・run・エクスポート・再計算・evaluate-team・スコア語の不在 |
| `test_decisions.py` | governance, access, decision | 権限表どおりの応答、本番 401、ロール不正 400、監査（拒否・構造化・新しい順・閲覧自体）、確認・辞退・スロット・Override・ブロック・外部書き込みなし |
| `test_personal.py` | personal | 重ね合わせ、撤回、本人画面の権限・本人特定、希望の効果と撤回の差分、スナップショット秘匿化、Offer の登録・変更・撤回、依頼の上限・一意・回答、受信・送信一覧、自分の決定、活動、監査 |
| `test_support_request_details.py` | 依頼の purpose・needed_by・取り下げ | 任意項目、不正値、時間の解放、受諾後の取り下げ、取り下げ後の回答不可、辞退の取り下げ不可、送信者以外には存在しない扱い、監査 |
| `test_replan.py` | replan（5 イベント） | 不在・需要増・勤務地・Stretch 公開・協働課題、元データ不変、未知参照、再現性、10 秒 |
| `test_whatif_extension.py` | replan（追加 5 イベント）, keep_team_fixed | レビュー不能、期限切れ evidence、同期時間、mentor_pending、keep_team_fixed と pin の整合、API での再計算 |
| `test_realign.py` | S6, フラグ | OFF 時に不変、現行メンバー固定、別シナリオ扱い、介入のみ、効果は仮説、現行チームなし・除外・違反・ピーク上限で不可、再現性、差分、環境変数 |
| `test_extended.py` | S4/S5 | フラグ OFF で不変、外部支援、未承諾を数えない、副担当の条件と分散、除外者を副担当にしない、選定順、再現性、決定スロットに副担当を含めない |
| `test_assets.py` | assets, S6 資産, エクスポート | 利用可否、UNKNOWN は不許可、匿名参照、制約を通さない、BLOCKED の非露出（API・エクスポート・監査）、許可喪失イベント |
| `test_capacity_plan.py` | capacity_plan, #10 | 週の区切り、需要と許可時間、peak と unknown、Role 別、候補に数値なし、個人情報なし、権限と監査 |
| `test_capability_graph.py` | capability_graph, #30 | 辞書、評価からの写し、最悪状態、未割当、検証済み evidence のみ人と結ぶ、撤回 Offer 非表示、語彙、別名、フラグ、権限・監査、全シナリオ種、資産・副担当 |
| `test_capability_diff.py` | capability_diff, #28 | 同一で差分なし、逆転、網羅、合計、各種変化、制限資産、フラグ、データセット不一致 |
| `test_capability_plan.py` | capability_plan, #29 | gap 抽出、here/elsewhere、未補完の計数、状態保持、スキル単位の対応、決定性、語彙、フラグ、権限 |
| `test_kpi.py` | kpi, #3 | 種別の一意性、not_measured に数値なし、run なしで数値なし、中央値、負時間の 0 扱い、naive 時刻、受諾率、権限・監査、データセット分離 |
| `test_role_cards.py` | role_cards, #4 | 編集可能項目、検証、未知スキル、権限、run のスナップショット、再計算差分、データセット分離、監査 |
| `test_boundary.py` | HC-T2 | import 許可リスト |
| `test_schema_forbidden_fields.py` | HC-T1/T2/T3 | 禁止語（モデルのフィールド名・列挙値）。対象は models, dataset, proposal, evaluation, reason_codes, scenario, decision, governance, kpi, capability_graph, capability_diff, capability_plan |
| `test_acceptance_traceability.py` | 受入マトリクス | マトリクスが参照する試験（backend/web/e2e）が実在すること |

OIDC でのロール選択・本人リンクは `tests/auth/test_gates.py`、`tests/commands/test_tste_identity_links.py` が扱う（本章の範囲外）。

---

## 13. コードから読み取れない点・気づいた不整合

修正はしていない。指摘のみ。

1. **OIDC の member は決定を確認できない可能性が高い。** `DecisionService.confirm` は member の本人スロットを `member_slot(actor.actor_id)` で照合する（`decision_service.py:176`）。OIDC では `actor_id` が仮名 subject（`u-…`）で、スロットは `member:{person_id}`（`decision.py:132-134`）。一方 `me()` と `/me/decisions` は link 経由の `gate.person_id` を使う（`tste.py:486-494`）。このため OIDC の member には自分の決定が見えるのに、確認は「a member can only answer for themselves」で拒否されると読める。OIDC × 確認の試験は見当たらない。
2. **パスの run_id / dataset_id を監査に切り詰めずに渡している。** `allow()` は target_id / run_id を `Identifier`（最大 64 文字）として `AuditEvent` に入れる。offer_id・request_id・role_id は `[:64]` で切っているが、run_id（#7〜#12, #25〜#30）と dataset_id（#2, #3, #5, #6）は切っていない（`tste.py:243, 326` など）。65 文字以上や空白だけの値では AuditEvent の検証エラーが未処理例外になり、500 になると読める（未検証）。
3. **`TSTE_EXPORT_FORMAT_INVALID` に到達しない。** Query の正規表現が先に弾くので、不正 format は 422 `INVALID_REQUEST` になる（`tste.py:281-283, 290-295`）。試験も 422 を期待している（`test_api.py:150-151`）。
4. **スナップショットハッシュは保存データから再計算できない。** ハッシュは秘匿化前の重ね合わせ済みデータセット（未公開・撤回済みの希望の中身や career_goals を含む）で計算される（`generate.py:138`）。run に保存されるのは `redact_for_snapshot` 後の入力（`scenario_service.py:197`）。`_dataset_of` で再構成したデータセットから同じハッシュは得られないと読める（エンジンの結果は同じになる設計）。
5. **run の再構成はカタログの現在のコードに依存する。** `_dataset_of` は `entry.build()` を毎回呼ぶ（`scenario_service.py:215-218`）。フィクスチャを変えると、過去 run の再構成（グラフ・キャパシティ・決定の評価・再計算の before）が作成時と食い違う。この食い違いはハッシュでも検出しない。
6. **キャパシティは先頭プロジェクトの期間しか見ない。** `StoredRun.project = dataset.projects[0]`（`scenario_service.py:161`）を期間に使う（`capacity_service.py:21`）。`demo-extended`（3 案件）では、案件 2・3 の期間の大半が週表に出ない。
7. **構成キーに is_stretch を含めない。** 生成時の重複除去と scenario_id は (role, person) だけで決まる（`generate.py:57-63, 190-192`）。同じ組合せが通常配置と Stretch 配置の両方で見つかると、先に見つかった方だけが残る。一方、決定の Override 判定 `team_key` は is_stretch を含む（`decision.py:145-146`）ので、両者の基準が違う。
8. **`RunMetadata.exhausted` は「全探索した」という意味ではない。** 解が `solutions_per_vector` に達して止まった場合も False になる（`search.py:253-255, 301`）。名前からは「予算切れ」と区別できない。
9. **1 つのフラグが S4・S5・S6 をまとめて切り替える。** `realign_enabled` が `realign` と `extended` の両方に渡る（`scenario_service.py:152-153`）。設定のコメントは「S6 first」（`app/settings.py:89`）で、個別の切り替えは無い。
10. **決定時の評価は run 作成時のデータで行う。** `record` は `evaluate_team`（run のスナップショット）を使う（`decision_service.py:109`）。run 作成後に承諾された支援は `feasibility_at_decision` / `open_conditions` に反映されない。
11. **支援依頼の送信は「現在」のデータセットで検査し、run のスナップショットとは照合しない。** `request_support` は run の存在しか見ない（`personal_service.py:267-268`）。どのシナリオの下書きに対応するかの記録は無い。
12. **KPI の受諾率に取り下げ済み依頼が入る。** `list_requests` は取り下げ済みも返し（`tste_person.py:102-108`）、`recorded_indicators` は `withdrawn_at` を見ない（`kpi.py:174-180`）。承諾後に取り下げた依頼も「承諾」に数える。
13. **identity link にデータセットの区別が無い。** `person_for(actor_id)` は 1 人だけを返す（`tste_identity.py:15-17`）。別データセットに同じ person_id が無ければ 404 `TSTE_PERSON_NOT_FOUND` になる。複数データセットでの本人特定の方針はコードから読み取れない。
14. **demo で actor_id なしの PL どうしは送信者が区別されない。** `withdraw_request` は (None, pl) を同一人物とみなす（`personal_service.py:311-318`。コメントで意図と明記）。
15. **禁止語の試験の対象外になっているモジュールがある。** `test_schema_forbidden_fields.py` の対象に `personal.py`・`capacity_plan.py`・`replan.py`・`edit.py`・`assets.py`・`application/views.py`・`personal_views.py` が含まれない（`test_schema_forbidden_fields.py:43-66`）。
16. **未使用のコードがある。** `DISCLOSABLE_PURPOSES`（`personal.py:32`、growth_support を含む）はどこからも使われず、`PreferenceInput` で公開できる目的は scenario_comparison だけ。`DecisionService.get`・`SkillDictionary.is_alias`・`io.*_from_*` もアプリからは未使用。
17. **StoredRun の応答に全員分の本人申告が入る。** `views.py` は「画面に必要なものだけ」とうたう（`views.py:1`）。しかし `GET /scenarios/{run_id}` の応答 `person_inputs` には、秘匿化済みとはいえ公開中の希望（stretch スキル、協働条件、レビュー頻度）と、全 Offer・全依頼が含まれる（`views.py:85`）。PL/Staffing に限られるが、最小化の観点で意図どおりかは読み取れない。
18. **1 リクエストの書き込みが 1 トランザクションではない。** 各 save が個別に `commit()` する（例 `tste_person.py:64`、`tste_decisions.py:26, 37, 81`）。決定の保存と自動確認の保存の間で失敗すると、確認の無い決定が残りうる。
19. **TsteRole に無いロール名と未付与ロールが同じ扱いになる。** OIDC でマップ上のロール名が TsteRole に無い場合も 403 `TSTE_ROLE_NOT_GRANTED` になり（`tste.py:143-148`）、未付与と区別されない。メッセージも `auth_gate` 側（"This identity has not been granted that role."）と異なる（"That role is not available."）。

