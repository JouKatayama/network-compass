# C. Team Design module (TSTE) 逆引き要件（コード由来）

対象: `services/api/app/tste/`（domain / application / fixtures）、`services/api/app/api/routes/tste.py`、`tste_graph.py`、TSTE が使う認証・本人確認（`app/api/auth_gate.py`, `app/auth/modes.py`, `app/auth/identity.py`, `app/settings.py`）、永続化（`app/infrastructure/persistence/tste_*.py`）、本人リンク CLI（`app/commands/tste_identity_links.py`, `app/application/identity_link_admin.py`）。
パスはすべて `services/api/` 起点。コードを真実とし、docs は参照していない。
API ベースパスは `/api/v1/tste`（`app/api/router.py:32`）。JSON は camelCase（`TsteModel` の alias_generator、`domain/base.py:8-13`）、`extra="forbid"`・`frozen=True`。

型タグ: [機能][データ][API][制約・不変条件][非機能][エラー処理][プライバシー][権限]

---

## 0. 権限マトリクス（コードから確定）

### 0.1 Action × Role（`app/tste/domain/governance.py:44-77`）

| Action | pl | staffing | member | tno_hr | admin |
|---|---|---|---|---|---|
| view_datasets | ○ | ○ | ○ | ○ | ○ |
| view_project（overview） | ○ | ○ | – | ○ | – |
| export_data | ○ | ○ | – | – | – |
| run_scenarios（生成/recompute/evaluate-team） | ○ | ○ | – | – | – |
| view_run | ○ | ○ | – | – | – |
| record_decision | ○ | ○ | – | – | – |
| confirm_decision | ○ | ○ | ○ | – | – |
| view_decisions | ○ | ○ | – | – | – |
| request_support（Expert への支援依頼送信） | ○ | ○ | – | – | – |
| view_support_requests（run 単位） | ○ | ○ | – | – | – |
| edit_role_card | ○ | ○ | – | – | – |
| view_kpi | ○ | ○ | – | ○ | – |
| manage_own_inputs（/me/*） | – | – | ○ | – | – |
| answer_support | – | – | ○ | – | – |
| view_audit | – | – | – | – | ○ |
| manage_identity_links | – | – | – | – | –（API からは誰も不可。オフライン CLI のみ） |

### 0.2 エンドポイント × Action

| Method Path | Action | 備考 |
|---|---|---|
| GET /datasets | view_datasets | |
| GET /datasets/{id}/overview | view_project | |
| GET /datasets/{id}/kpi | view_kpi | |
| PUT /datasets/{id}/roles/{roleId} | edit_role_card | |
| GET /datasets/{id}/export?format= | export_data | |
| POST /datasets/{id}/scenarios | run_scenarios | 201 |
| GET /scenarios/{runId} | view_run | |
| POST /scenarios/{runId}/recompute | run_scenarios | 201 |
| POST /scenarios/{runId}/evaluate-team | run_scenarios | 保存しない |
| GET /scenarios/{runId}/decisions | view_decisions | |
| POST /scenarios/{runId}/decisions | record_decision | 201 |
| POST /decisions/{decisionId}/confirmations | confirm_decision | slot と役割の一致が別途必要 |
| GET /audit?limit= | view_audit | |
| GET /me/profile ほか /me/* | manage_own_inputs | 本人確認必須 |
| POST /me/support-requests/{id}/answer | answer_support | |
| GET/POST /scenarios/{runId}/support-requests | view_support_requests / request_support | |
| GET /scenarios/{runId}/capability-graph | view_run | フラグ ON 時のみ存在 |
| GET /scenarios/{runId}/capability-graph/complements | view_run | 同上 |
| GET /capability-graph/diff | view_run（2 run とも） | 同上 |

---

## 1. 境界・不変条件（HC-T1〜T7 の実装形）

- **TSTE-001** [制約・不変条件] `app/tste/` 配下のコードは、標準ライブラリ・pydantic・`app.tste` 以外を import してはならず、`__import__`/`import_module` による動的 import も禁止（関係データ・推薦・DB への依存を遮断。HC-T2）。アーキテクチャテストで強制。 根拠: `app/tste/__init__.py:1-5`, `tests/tste/test_boundary.py:12-67`
- **TSTE-002** [制約・不変条件] `app/tste/` のソースに文字列 `relationship_strength` を含めてはならない。 根拠: `tests/tste/test_boundary.py:86-88`
- **TSTE-003** [制約・不変条件] TSTE のドメインモデル（models/dataset/proposal/evaluation/reason_codes/scenario/decision/governance/kpi/capability_*）のフィールド名および `enums.py` の全 enum 値は、保護属性・性格感情推定・個人スコア/順位・関係性指標を表すトークン（age, gender, health, personality, rank, rating, overall, aptitude, potential, probability, relationship, strength, interaction, centrality, influence, contact, hop, introducer, memory 等）を含んではならない。 根拠: `tests/tste/test_schema_forbidden_fields.py:23-98`
- **TSTE-004** [制約・不変条件] 総合人物スコア・人物間ランキングを出力してはならない。評価は Role ごとの Evidence 充足（SkillCoverage）と、シナリオごとの目的別指標（ObjectiveMetrics）を並列提示するのみで、単一スコアに合成しない。 根拠: `app/tste/domain/scenario.py:68-82`（"Deliberately never combined into one score"）, `app/tste/domain/pareto.py:6-24`
- **TSTE-005** [制約・不変条件] Hard 制約違反（FAILED）を他の何かで相殺してはならない。実行可否（feasibility）は制約結果のステータス件数のみから導出する。 根拠: `app/tste/domain/constraints.py:1-6,381-388`
- **TSTE-006** [制約・不変条件] Evidence が unknown / 未登録 / 期限切れ / 未検証の場合は「充足」でも「不足」でもなく「確認待ち（pending_confirmation）」としなければならない（能力不足と断定しない）。 根拠: `app/tste/domain/constraints.py:106-135,239-243`
- **TSTE-007** [制約・不変条件] 生成物は常に「案」であり、`human_decision_required` の既定は `true`。TSTE は人事/配置システムへの書込経路・「配置確定」操作を持ってはならない。決定レコードには `no_external_write=true` を持つ。 根拠: `app/tste/domain/scenario.py:179`, `app/tste/domain/decision.py:101`, `app/tste/application/decision_service.py:56-57`, `app/tste/application/scenario_service.py:55-56`
- **TSTE-008** [制約・不変条件] 説明文はルールテンプレートのみで生成し、LLM を用いてはならない。各文は計算済みデータに由来する。 根拠: `app/tste/domain/explain.py:1`
- **TSTE-009** [制約・不変条件] 探索は決定論的な純 Python（深さ優先・上限付き）で、最適性を主張してはならない（説明に「探索範囲は限定的です。全体最適や将来の成果は保証しません」を必ず含める）。 根拠: `app/tste/domain/search.py:1-6`, `app/tste/domain/explain.py:107`
- **TSTE-010** [データ] 提供データは 100% 架空（synthetic）。KPI の `dataClass` 既定は `"synthetic"`、データセット概要の `isFictitious` 既定は `true`、Capability Graph / Complement Plan の `dataClass` も `"synthetic"` 固定。 根拠: `app/tste/domain/kpi.py:96`, `app/tste/application/views.py:31`, `app/tste/domain/capability_graph.py:196`, `app/tste/domain/capability_plan.py:88`
- **TSTE-011** [制約・不変条件] 本人が開示していない Will/Career/Stretch/働き方データは、探索・評価・説明のいずれにも影響してはならない。非開示は不利益にしてはならない。 根拠: `app/tste/domain/models.py:171-189`, `app/tste/domain/constraints.py:97-103`, `app/tste/domain/reason_codes.py:47-54`
- **TSTE-012** [制約・不変条件] Expert/Mentor 候補は本人が宣言した `SupportOffer` のみから得る（関係データから導かない）。支援は ACCEPTED になって初めて確定工数に数える。 根拠: `app/tste/domain/models.py:192-219`, `app/tste/domain/constraints.py:470-477`
- **TSTE-013** [制約・不変条件] 実行（run）・閲覧・エクスポート・Override・決定・確認の各操作は監査ログに記録しなければならない（HC-T7）。 根拠: `app/api/routes/tste.py:188-203`, `app/tste/application/access.py:70-99`
- **TSTE-014** [制約・不変条件] 永続化テーブルは独立テーブルで、関係データへの外部キーを持たない。 根拠: `app/infrastructure/persistence/tste_person.py:21-24`, `app/infrastructure/persistence/models.py:541-616`

---

## 2. 認証・本人確認・ロール解決

- **TSTE-020** [権限] ロールは `pl` / `staffing` / `member` / `tno_hr` / `admin` の 5 種のみ。 根拠: `app/tste/domain/governance.py:16-21`
- **TSTE-021** [権限] 呼び出し元の認証方式は `settings.tste_auth`（`demo` / `oidc` / 未設定）と環境で決まる。`tste_auth` が設定済みならそれを使い、未設定なら production では「None（全拒否）」、それ以外では `demo`。 根拠: `app/auth/modes.py:6-10`, `app/settings.py:104`
- **TSTE-022** [エラー処理] 認証方式が None（production で未設定）の場合、全 TSTE ガード付き呼び出しは HTTP 401 `TSTE_AUTH_NOT_CONFIGURED` で拒否する。ヘッダで主張されたロールは何の証明にもならない。 根拠: `app/api/routes/tste.py:129-136`
- **TSTE-023** [制約・不変条件] production 環境で `tste_auth=demo` を設定してはならない（設定生成時に `ValueError`）。許容値は `demo`/`oidc` のみ。 根拠: `app/settings.py:127-131`, `app/settings.py:62-69`
- **TSTE-024** [制約・不変条件] production で `oidc` が指定され署名検証器（JWKS URL）が無い場合、アプリ起動を `RuntimeError` で失敗させる。JWKS URL は https のみ。 根拠: `app/main.py:79-88`, `app/settings.py:132-133`
- **TSTE-025** [権限] demo モードでは `X-TSTE-Role`（最大16文字）でロールを切り替え、`X-TSTE-Actor`（最大64文字、擬似 ID）で行為者 ID を渡す。ロール未指定は `pl` とする。 根拠: `app/api/routes/tste.py:111-125,157-158`
- **TSTE-026** [エラー処理] demo モードでロール値が不正、または actor が `^[A-Za-z0-9_.:@\-]{1,64}$` に合致しない場合は HTTP 400 `TSTE_ROLE_INVALID`。 根拠: `app/api/routes/tste.py:159-164`, `app/tste/domain/governance.py:13`
- **TSTE-027** [権限] oidc モードでは、ID は認証器（トークン）のみから得て、呼び出し側が名乗る値は使わない。トークンの groups を `tste_role_map`（`group=role,...` 形式、不正エントリは起動失敗）でロールへ変換する。 根拠: `app/api/auth_gate.py:17-32`, `app/settings.py:122,_role_map`, `app/auth/identity.py:34-49`
- **TSTE-028** [権限] oidc で付与ロールが複数ある場合、`X-TSTE-Role` で選択が必要。付与されていないロールを指定、または付与ゼロの場合は 403 `TSTE_ROLE_NOT_GRANTED`、複数付与で未指定は 400 `TSTE_ROLE_REQUIRED`。 根拠: `app/api/auth_gate.py:35-52`, `app/auth/identity.py:38-49`
- **TSTE-029** [エラー処理] oidc で認証器が未構成なら 401 `TSTE_AUTH_NOT_CONFIGURED`、トークン不正は一般化された 401 `AUTHENTICATION_REQUIRED`（拒否理由は報告しない）。 根拠: `app/api/auth_gate.py:17-32`, `app/auth/identity.py:12-13`
- **TSTE-030** [エラー処理] oidc で解決したロール文字列が `TsteRole` に無い場合は 403 `TSTE_ROLE_NOT_GRANTED`。 根拠: `app/api/routes/tste.py:140-145`
- **TSTE-031** [権限][プライバシー] oidc の行為者 ID は擬似化された subject（`u-` + HMAC-SHA256(key, issuer\nsubject) 先頭32桁hex、鍵は32バイト以上）で、実 ID は TSTE に保存されない。 根拠: `app/auth/pseudonym.py:1-26`, `app/auth/identity.py:16-19`
- **TSTE-032** [権限] oidc の `member` ロールは、本人リンク（`tste_identity_links`: actor 擬似 ID → person_id）で解決した person_id のみを「自分」として扱う（`person_linked_only=True`）。リンクは `member` ロールのときだけ参照する。 根拠: `app/api/routes/tste.py:146-156`, `app/infrastructure/persistence/tste_identity.py:15-17`
- **TSTE-033** [エラー処理] oidc の member にリンクされた person が無い場合、/me 系は 403 `TSTE_PERSON_NOT_LINKED`。 根拠: `app/api/routes/tste.py:459-468`
- **TSTE-034** [エラー処理] demo の /me 系で actor ID 未指定は 400 `TSTE_ACTOR_REQUIRED`（行為者 ID が person_id として使われる）。 根拠: `app/api/routes/tste.py:470-476`
- **TSTE-035** [権限] member は常に自分自身としてのみ行動できる（/me 系は `me(gate)` が返す ID のみ使用し、リクエストが名指す他人の ID は使わない）。 根拠: `app/api/routes/tste.py:459-476`
- **TSTE-036** [機能] ヘッダ値の長さ超過（Role>16, Actor>64）は FastAPI の検証で 422 `INVALID_REQUEST`。 根拠: `app/api/routes/tste.py:116-124`, `app/main.py:155-165`

---

## 3. 監査（AccessGate / AuditEvent）

- **TSTE-040** [制約・不変条件] 認可チェック（`require`）は、許可・拒否にかかわらず先に監査イベントを追記し、その後で権限が無ければ拒否（`AccessDeniedError`→ HTTP 403 `TSTE_FORBIDDEN`）する。 根拠: `app/tste/application/access.py:70-88`, `app/api/routes/tste.py:188-203`
- **TSTE-041** [データ] AuditEvent は `event_id`(`audit-{uuid4hex}`), `occurred_at`(UTC), `actor_role`, `actor_id?`, `action`, `outcome`(`allowed`/`denied`), `run_id?`, `target_id?`, `detail?` を持つ。 根拠: `app/tste/domain/governance.py:89-107`, `app/tste/application/access.py:34-36,48-68`
- **TSTE-042** [制約・不変条件][プライバシー] `detail` は構造化コードのみ（`^[A-Za-z0-9_:.\-]{1,80}$`）で、人が書いた自由文を監査ログに保存してはならない。 根拠: `app/tste/domain/governance.py:94-95`
- **TSTE-043** [機能] 承認済み呼び出しの後続事実は `note` で `allowed` として追記できる。decision 記録後は `detail` を Override があれば `override`、なければ `recorded` とする。 根拠: `app/tste/application/access.py:90-99`, `app/api/routes/tste.py:395-400`
- **TSTE-044** [機能] 監査 detail の約束コード: `generate`, `recompute`, `evaluate_team`, `edit_role`, `format:{json|roles_csv|evidence_csv}`, `kind:{recommend|hold|reject|request_change}`, `{confirm|decline}:{slot}`（80文字で切詰め）, `view_profile`, `save_preference`, `revoke_preference`, `create_offer`, `update_offer`, `revoke_offer`, `view_requests`, `view_my_decisions`, `view_activity`, `answer:{accept|decline}`, `send_request`, `capability_graph`, `capability_complements`, `capability_graph_diff`。 根拠: `app/api/routes/tste.py:260,282,312,341,356,382,412,513-620,642`, `app/api/routes/tste_graph.py:41,67,85`
- **TSTE-045** [API] `GET /audit` は `limit`（1〜200、既定100）件を新しい順（occurred_at 降順、event_id 降順）で返す。閲覧自体も監査される（view_audit）。 根拠: `app/api/routes/tste.py:422-427`, `app/infrastructure/persistence/tste_decisions.py:83-89`
- **TSTE-046** [API][プライバシー] `GET /me/activity` は `limit`（1〜100、既定50）件で、行為者本人の操作のみ（actor_id 一致）を返す。actor_id が無ければ空配列。他人の操作は返さない。 根拠: `app/api/routes/tste.py:618-622`, `app/tste/application/access.py:104-108`
- **TSTE-047** [制約・不変条件] 監査 target_id は 64 文字に切り詰めて保存する（role_id/offer_id/request_id）。 根拠: `app/api/routes/tste.py:260,559,575,600`
- **TSTE-048** [機能] 本人リンク CLI は `manage_identity_links` を `admin` ロールで監査追記する（件数のみ、`added-N_changed-N_revoked-N`、識別子は含めない）。 根拠: `app/commands/tste_identity_links.py:118-135`

---

## 4. データセット・概要・エクスポート

- **TSTE-050** [データ] 利用可能データセットは 2 つ: `demo-five`（5人デモ、大阪3・名古屋1・東京1、現行チーム DISTRIBUTED_TEAM を持つ）と `demo-extended`（PoV 規模、15名・3案件・12 Role、Stretch 許可 Role なし、現行チームなし）。 根拠: `app/tste/application/catalog.py:23-50`
- **TSTE-051** [データ] 基準日 `as_of` はデータセット固定値（`AS_OF = 2026-11-09`）で、実時刻ではない。Evidence の期限判定・Offer の有効期限判定はこの日付で行う。 根拠: `app/tste/fixtures/demo.py:34`, `app/tste/application/catalog.py:19`
- **TSTE-052** [API] `GET /datasets` は `datasets[]`（datasetId, name, description, asOf, projectCount, roleCount, personCount, isFictitious）を返す。 根拠: `app/api/routes/tste.py:232-235`, `app/tste/application/views.py:23-31`
- **TSTE-053** [API] `GET /datasets/{id}/overview` は dataset サマリ・projects・roles（Role カード全体）・tasks のみを返し、persons/evidence 等の個人情報は返さない。 根拠: `app/tste/application/views.py:34-38`, `app/tste/application/scenario_service.py:105-112`
- **TSTE-054** [エラー処理] 未知 dataset は 404 `TSTE_DATASET_NOT_FOUND`。 根拠: `app/api/routes/tste.py:226-229`
- **TSTE-055** [API] `GET /datasets/{id}/export?format=` は `json`（既定）/`roles_csv`/`evidence_csv` のみ受け付け（正規表現 `^(json|roles_csv|evidence_csv)$`、違反は 422 `INVALID_REQUEST`）。`Content-Disposition: attachment; filename="{datasetId}.json|{id}-roles.csv|{id}-evidence.csv"`、`text/csv` または `application/json`（charset=utf-8）。 根拠: `app/api/routes/tste.py:273-298`, `app/tste/application/scenario_service.py:114-136`
- **TSTE-056** [プライバシー] JSON エクスポートでは `preferences` を常に空にする（本人の希望・Career Goals は出力しない）。 根拠: `app/tste/application/scenario_service.py:116-123`
- **TSTE-057** [プライバシー] JSON エクスポートの `assets` は availability が `usable` のものだけを含める（blocked / requires_approval / pending は出さない）。 根拠: `app/tste/application/scenario_service.py:124-128`
- **TSTE-058** [データ] roles CSV 列: role_id, project_id, title, objective, start, end, capacity_hours_per_week, required_review_touchpoints_per_week, is_critical, allows_stretch, required_skills(JSON), hard_rules(JSON)。evidence CSV 列: evidence_id, person_id, skill_id, level, provenance, verified_by, verified_at, valid_until, allowed_purposes(`|` 区切り)。改行は LF。 根拠: `app/tste/domain/io.py:16-40,55-128`
- **TSTE-059** [エラー処理] export サービスの未知形式は `UnknownExportFormatError`→ 400 `TSTE_EXPORT_FORMAT_INVALID`（ただしルートの正規表現で通常は 422 が先に出る）。 根拠: `app/api/routes/tste.py:287-292`

---

## 5. ドメイン入力モデルと検証

- **TSTE-060** [データ] 共通型: `Identifier` は trim 後 1〜64 文字、`Text` は trim 後 1〜500 文字、`SkillId` は `^(IND|FNC|TEC|ROL|BEH)-[A-Z0-9]+(-[A-Z0-9]+)*$`。 根拠: `app/tste/domain/models.py:22-26`
- **TSTE-061** [データ] `Period` は end ≥ start でなければならない（`overlaps` は両端含む）。 根拠: `app/tste/domain/models.py:29-44`
- **TSTE-062** [データ] `EvidenceLevel` は `unknown`,`L1`〜`L5`。`unknown` は順序を持たず（ordinal=None）、レベル比較の対象にならない。 根拠: `app/tste/domain/enums.py:4-17`
- **TSTE-063** [データ] `SkillRequirement` は `min_evidence_level` に `unknown` を指定できない。`must_verify` 既定 true、`severity` 既定 hard。 根拠: `app/tste/domain/models.py:62-72`
- **TSTE-064** [データ] `RoleRequirement`: `required_skills` 1件以上、`capacity_hours_per_week` は 0 超〜60、`required_review_touchpoints_per_week` は 0〜20（既定0）、`is_critical` 既定 true、`allows_stretch` 既定 false、同一 skill_id の重複は不可。 根拠: `app/tste/domain/models.py:75-93`
- **TSTE-065** [データ] `HardRule`: `rule_type`(client_access/qualification/approval/confidentiality/contract)、`severity` 既定 hard、`requires_approval` 既定 false。 根拠: `app/tste/domain/enums.py:69-74`, `app/tste/domain/models.py:55-59`
- **TSTE-066** [データ] `Task`: `human_ai_mode`(human_only 既定/human_with_ai/ai_with_human_review)、`dependency_ids`、`reviewer_role_id?`。 根拠: `app/tste/domain/models.py:96-102`, `app/tste/domain/enums.py:77-80`
- **TSTE-067** [データ] `TstePerson`: person_id, pseudonym, current_role, grade_ref?, `approved_scope` 既定 `(scenario_comparison)`, `can_serve_as_approver` 既定 false。保護属性・性格フィールドを持たない。 根拠: `app/tste/domain/models.py:105-113`
- **TSTE-068** [データ] `CapabilityEvidence`: level が unknown 以外なら `provenance` 必須。`verified_at ≤ valid_until`。`allowed_purposes` 既定 `(scenario_comparison)`。`is_expired(as_of)` は `valid_until < as_of`。`is_verified(as_of)` は level≠unknown かつ `verified_by` あり、かつ未期限切れ。 根拠: `app/tste/domain/models.py:116-143`
- **TSTE-069** [データ] `Purpose` は `scenario_comparison`/`role_matching`/`growth_support`/`expert_support`（目的限定。HC-T6）。 根拠: `app/tste/domain/enums.py:25-31`
- **TSTE-070** [データ] `WorkContext`: location, `work_mode`(remote/onsite/hybrid), `utc_offset_hours`（既定9、-12〜14）, `core_hours_start`（既定10、0〜23）, `core_hours_end`（既定17、1〜24、start より後）, `channels`(chat/meeting/in_person/written_spec)。 根拠: `app/tste/domain/models.py:146-160`, `app/tste/domain/enums.py:56-66`
- **TSTE-071** [データ] `CapacityWindow.available_hours_per_week` は 0〜60。 根拠: `app/tste/domain/models.py:163-168`
- **TSTE-072** [データ] `SharedPreference`: `disclosure_scope`（既定空＝非開示）, `career_goals`, `stretch_skill_ids`, `collaboration_needs`（self-declared の閉集合: sync_meeting_needed / written_spec_preferred / frequent_review_preferred / onsite_preferred）, `review_touchpoints_per_week`(0〜20), `expires_at?`, `revoked`。利用可否 `is_usable_for(purpose, as_of)` = 未撤回 ∧ 目的が scope に含まれる ∧ (期限なし or `expires_at ≥ as_of`)。 根拠: `app/tste/domain/models.py:171-189`, `app/tste/domain/enums.py:89-95`, `tests/tste/test_schema_forbidden_fields.py:101-109`
- **TSTE-073** [データ] `SupportOffer`: expert_person_id, `skill_ids` 1件以上, `support_type`(review/mentor/knowledge_transfer), `max_hours_per_week` 0超〜20, `disclosure_scope` 既定 `(expert_support)`, `expires_at?`, `revoked`。`is_usable(as_of)` = 未撤回 ∧ scope に expert_support ∧ 未期限切れ。 根拠: `app/tste/domain/models.py:192-209`, `app/tste/domain/enums.py:83-86`
- **TSTE-074** [データ] `SupportRequest`: offer_id, role_id, `hours_per_week` 0超〜20, `acceptance_status`(pending 既定/accepted/declined)。 根拠: `app/tste/domain/models.py:212-219`, `app/tste/domain/enums.py:50-53`
- **TSTE-075** [データ] `AssetRef`: kind(agent/knowledge/ip/template), `capability_ids` 1〜10件, owner_ref, maturity(既定 validated), `reuse_rights`(permitted/requires_approval/not_permitted/unknown), classification(既定 internal), allowed_purposes(既定 scenario_comparison), approved_at?, expires_at?（approved_at ≤ expires_at）。資産は人の資格の代替にならない。 根拠: `app/tste/domain/models.py:222-244`, `app/tste/domain/enums.py:34-47`
- **TSTE-076** [制約・不変条件] `TsteDataset` は参照整合性を検証する: project/role/task/person/evidence/capacity/preference/offer/request/asset の ID 重複不可、role→project、task→role/reviewer_role/dependency、evidence/capacity/preference→person、offer→expert person、request→offer/role の存在を要求する。 根拠: `app/tste/domain/dataset.py:21-84`
- **TSTE-077** [制約・不変条件] `TeamProposal` は 1 Role に複数担当者を置けない（`a role can have only one assignee in a proposal`）。`Assignment.hours_per_week` は null か 0超〜60、`is_stretch` 既定 false。`Backup`（Role/Person）は「副担当案」で平常時稼働に数えない。`RuleConfirmation` は (role_id, rule_index≥0, person_id)。 根拠: `app/tste/domain/proposal.py:9-46`

---

## 6. 制約評価（Evaluation）

- **TSTE-080** [機能] 評価は `ConstraintStatus` = `passed`/`pending_confirmation`/`requires_approval`/`failed` の 4 値で、`Feasibility` = `infeasible`/`awaiting_approval`/`feasible_with_confirmations`/`feasible`。 根拠: `app/tste/domain/evaluation.py:8-20`
- **TSTE-081** [機能] feasibility 判定順: `failed>0`→infeasible、`requires_approval>0`→awaiting_approval、`pending_confirmation>0`→feasible_with_confirmations、他→feasible。 根拠: `app/tste/domain/constraints.py:381-388`
- **TSTE-082** [制約・不変条件] 「実行可能（`is_executable`／`can_mark_executable`）」は feasibility が `feasible` のときのみ true。 根拠: `app/tste/domain/evaluation.py:71-74`, `app/tste/domain/edit.py:22,39`
- **TSTE-083** [機能] Evidence は `allowed_purposes` に `scenario_comparison` を含むものだけを評価に使う。 根拠: `app/tste/domain/constraints.py:42,74-76`
- **TSTE-084** [機能] スキル判定（SkillCoverageStatus）: ①`counts`=level≠unknown ∧ 未期限切れ ∧（verified_by あり ∨ `must_verify=false`）で level ≥ 要求水準なら `met`、②未達だが (level=unknown) または (水準以上だが counts でない=未検証/期限切れ) の記録がある、または記録が全く無い → `unconfirmed`、③それ以外（検証済みだが水準未満のみ）→ `below_required`。担当なしは `not_assigned`。 根拠: `app/tste/domain/constraints.py:106-135`, `app/tste/domain/evaluation.py:22-27`
- **TSTE-085** [データ] `verified_level` は、担当者の現在有効（検証者あり・未期限切れ）な Evidence の最高レベル。無ければ null（「ゼロ」ではなく不明）。 根拠: `app/tste/domain/constraints.py:89-95`, `app/tste/domain/evaluation.py:46-47`
- **TSTE-086** [機能] Hard スキル要求ごとに制約 `skill:{roleId}:{skillId}` を生成する。`met` は passed、`unconfirmed` は pending_confirmation（reason `INSUFFICIENT_EVIDENCE`）、`below_required` は failed（reason `INSUFFICIENT_EVIDENCE`）。Soft スキルは coverage にのみ現れ制約結果に含めない。 根拠: `app/tste/domain/constraints.py:193-249,444-445`, `tests/tste/test_constraints.py:193`
- **TSTE-087** [機能] Stretch 適用条件: 担当割当が `is_stretch` ∧ Role が `allows_stretch` ∧ 本人が当該スキルを `stretch_skill_ids` に開示し `scenario_comparison` で利用可。条件を満たす未達スキルは支援者要件で判定する。 根拠: `app/tste/domain/constraints.py:97-103,206-237`
- **TSTE-088** [機能] Stretch の適格支援者: Offer が当該スキルを含み、`support_type` が mentor/review、支援者自身が当該スキルで要求水準以上の検証済み Evidence を持つ。Role 宛 SupportRequest のうち DECLINED と非適格を除き、ACCEPTED（かつ Offer 利用可）が1件でもあれば passed（`supported_stretch`）、無く PENDING があれば pending_confirmation（reason `SUPPORT_ACCEPTANCE_PENDING`）、Offer が利用不可（撤回/期限/scope外）のみなら failed（`NETWORK_ACCESS_DENIED`）、何も無ければ failed（`MENTOR_UNAVAILABLE`）。 根拠: `app/tste/domain/constraints.py:138-165,211-237`
- **TSTE-089** [機能] 担当者が Role の目的で利用許可されていない（`approved_scope` に scenario_comparison が無い）場合、制約 `scope:{roleId}` を failed（`INFEASIBLE_HARD_CONSTRAINT`）にする。 根拠: `app/tste/domain/constraints.py:429-440`
- **TSTE-090** [機能] 稼働制約 `capacity:{roleId}`: 担当者の Capacity 記録が無い→pending_confirmation、Role 期間全体を覆う窓が無い→failed、覆う窓の最大空き時間を、同一人物の期間が重なる全担当の必要時間（`Assignment.hours_per_week` 優先、無ければ Role の `capacity_hours_per_week`）合計が超えたら failed、他は passed。理由コードは非 passed 時 `INFEASIBLE_HARD_CONSTRAINT`。 根拠: `app/tste/domain/constraints.py:252-297`
- **TSTE-091** [機能] Hard ルール制約 `rule:{roleId}:{index}`: 提案の `confirmations` に (role, rule_index, person) があれば passed、無く `requires_approval=true` なら `requires_approval`、それ以外は pending_confirmation。severity が hard でないルールは対象外。 根拠: `app/tste/domain/constraints.py:300-336`
- **TSTE-092** [機能] レビュー者制約 `reviewer:{taskId}`: Task に `reviewer_role_id` があるとき、その Role の担当者が `can_serve_as_approver=true` なら passed。そうでなければ、権限者（`can_serve_as_approver`）かつ mentor/review の Offer による ACCEPTED 支援で passed、PENDING で pending_confirmation、無ければ failed（メッセージ「…最終レビューを行う権限者がいない」）。 根拠: `app/tste/domain/constraints.py:339-378`
- **TSTE-093** [機能] 担当者が居ない必須（`is_critical`）Role は制約 `fill:{roleId}` を failed とし、`unfilled_critical_role_ids` に含める。必須でない Role の未担当は許容する。 根拠: `app/tste/domain/constraints.py:397-427`
- **TSTE-094** [機能] 提案が未知の role_id/person_id を含む場合は `ValueError`（HTTP 層では 422 `TSTE_INVALID_REQUEST`）。 根拠: `app/tste/domain/constraints.py:80-84`
- **TSTE-095** [機能] 非 passed かつ reason_code を持つ制約結果には、`REASON_CATALOG` の safe_alternatives を remedies として付与する（承認待ちには「権限者に承認を依頼する」、確認待ちには「条件を満たすことを担当者・管理者が確認する」を追加）。 根拠: `app/tste/domain/constraints.py:168-190,317-334`
- **TSTE-096** [データ] ReasonCode は 9 種: `INFEASIBLE_HARD_CONSTRAINT`, `INSUFFICIENT_EVIDENCE`, `NO_CONSENTED_PREFERENCE`, `MENTOR_UNAVAILABLE`, `NETWORK_ACCESS_DENIED`, `SOLVER_TIMEOUT`, `SUPPORT_ACCEPTANCE_PENDING`, `NO_BASELINE_TEAM`, `ASSET_NOT_PERMITTED`。各コードに意味文と safe_alternatives を持つ（全コードがカタログに存在すること）。 根拠: `app/tste/domain/reason_codes.py:6-92`, `tests/tste/test_constraints.py:339`
- **TSTE-097** [機能] 確定支援工数 `confirmed_support_hours_by_role` は、担当済み Role ごとに ACCEPTED かつ Offer 利用可の SupportRequest の時間合計。PENDING は含めない。 根拠: `app/tste/domain/constraints.py:470-477`
- **TSTE-098** [機能] 探索の枝刈り用に `assess_candidate`（scope_ok, capacity_ok, available_hours, hard スキルの状態と Stretch 同意）を提供する。完全チームの可否は常に `evaluate` が決める。 根拠: `app/tste/domain/constraints.py:488-554`

---

## 7. 目的別指標（ObjectiveMetrics）

- **TSTE-100** [データ] ObjectiveMetrics の項目: critical_role_coverage, verified_skill_coverage, unconfirmed_items, peak_utilization, multi_role_people, stretch_roles, disclosed_stretch_wishes, support_hours_confirmed, support_hours_pending, cross_location_dependencies, distinct_locations, min_core_overlap_hours（null 可）。 根拠: `app/tste/domain/scenario.py:68-82`
- **TSTE-101** [機能] `critical_role_coverage` = 必須 Role が無ければ 1.0、あれば `1 − 未充足必須Role数/必須Role数`（小数4桁丸め）。 根拠: `app/tste/domain/metrics.py:111-115`
- **TSTE-102** [機能] `verified_skill_coverage` = 担当済み Role の Hard スキルのうち `met` または `supported_stretch` の割合（小数4桁）。分母0なら 0.0。 根拠: `app/tste/domain/metrics.py:51-58,116-118`
- **TSTE-103** [機能] `unconfirmed_items` = pending_confirmation 件数 + requires_approval 件数。 根拠: `app/tste/domain/metrics.py:119-120`
- **TSTE-104** [機能] `peak_utilization` = 各担当について（同一人物の期間重複担当の合計必要時間 ÷ 担当期間を覆う窓の空き時間）の最大値（4桁丸め）。覆う窓が無ければ最初の窓にフォールバック、空き0は除外。 根拠: `app/tste/domain/metrics.py:15-24,60-74`
- **TSTE-105** [機能] `multi_role_people` = 2 Role 以上を担う人数、`stretch_roles` = `is_stretch` 担当数、`disclosed_stretch_wishes` = scenario_comparison で利用可かつ Stretch スキルを開示している Preference 数。 根拠: `app/tste/domain/metrics.py:76,98-102,122-124`
- **TSTE-106** [機能] `support_hours_pending` = 担当済み Role 宛の PENDING かつ Offer 利用可の SupportRequest 時間合計。 `support_hours_confirmed` は TSTE-097 の合計。 根拠: `app/tste/domain/metrics.py:103-109,125`
- **TSTE-107** [機能] `cross_location_dependencies` = 担当済みの Task 依存のうち、上流/下流の担当者の拠点（location）が異なる数。`distinct_locations` = 担当者の拠点の種類数。 根拠: `app/tste/domain/metrics.py:78-95,128`
- **TSTE-108** [機能] `min_core_overlap_hours` = 担当者の組合せごとのコアタイム（UTC換算、`core_hours − utc_offset_hours`）重複時間の最小値（2桁丸め）。担当者が2人未満（組合せなし）は null。 根拠: `app/tste/domain/metrics.py:27-36,97,129`
- **TSTE-109** [制約・不変条件] 説明で指標を比較する際、各指標の良し悪しの向き（検証済みスキル充足率↑、確認待ち件数↓、ピーク稼働率↓、拠点跨ぎ依存↓、兼務人数↓、Stretch Role 数↑、承諾待ち支援工数↓）を示すのみで、合成スコアは作らない。 根拠: `app/tste/domain/explain.py:21-30,115-127`

---

## 8. シナリオ生成・探索

- **TSTE-110** [機能] 生成対象の基本目的は `delivery` / `balanced` / `growth` の3つ。フラグ ON 時に `opportunity`(S4) / `resilience`(S5) / `realign`(S6) が加わる。 根拠: `app/tste/domain/generate.py:41-45`, `app/tste/domain/scenario.py:16-23`, `app/tste/domain/diff.py:8-15`
- **TSTE-111** [機能] 各 Role の候補（Option）は、人（person_id 昇順）ごとに「scope_ok ∧ capacity_ok」のうえ、(a) 通常: Hard スキルに `below_required` が無い、(b) Stretch: Role が `allows_stretch` ∧ 未達の Hard スキルすべてに本人の Stretch 開示がある（かつ未達スキルが1つ以上）∧ 未達スキルすべてに「本人以外の」適格 Offer 保有者が存在する、のいずれかを満たすもの。 根拠: `app/tste/domain/search.py:71-146`, `app/tste/domain/constraints.py:501-522`
- **TSTE-112** [機能] Option の `pending_skills` は未達 Hard スキル数、`available_hours` は Role 期間を覆う窓の最大空き時間（窓が無ければ 0）。 根拠: `app/tste/domain/constraints.py:534-554`
- **TSTE-113** [機能] 探索順: 必須 Role を先、次に候補数の少ない Role、最後に role_id 昇順（fail-first）。 根拠: `app/tste/domain/search.py:163-167`
- **TSTE-114** [機能] 3 本の重みベクトルで探索する: delivery(pending=3, stretch=4, load=0.5, location=1, multirole=0.5)、balanced(1,2,3,2,3)、growth(pending=1, stretch=-3, load=1, location=1, multirole=1)、skip=6.0。ユーザーポリシーの重み（TSTE-122）を各項に乗算する。 根拠: `app/tste/domain/search.py:30-45,175-184`
- **TSTE-115** [機能] 候補コスト = `pending×pending_skills + (stretch if Stretch) + load×(合計必要時間/空き時間) + location×(既選択チームの拠点に無ければ1) + multirole×(その人の既担当Role数)`。コスト昇順（同点は seeded RNG の乱数）で試行。任意（非必須かつ非 pin）Role は skip コスト 6.0 で未担当にもできる。 根拠: `app/tste/domain/search.py:258-281`
- **TSTE-116** [機能] 枝刈り: 同一人物の期間が重なる Role の必要時間合計（Role の `capacity_hours_per_week`）が、担当ごとの空き時間を超える候補は採用しない。`max_peak_utilization` 指定時は 合計/空き がその値を超える候補も採用しない。 根拠: `app/tste/domain/search.py:223-247`
- **TSTE-117** [非機能] 打切り: 全体 `node_budget`（既定 40,000、下限100）を3ベクトルで均等割（`max(1, budget//3)`）、ベクトルあたり解数 `solutions_per_vector`（既定8、1〜64）、`time_limit_seconds`（既定10.0秒、0超）。時間切れは以降のベクトルを探索せず `timed_out`。解数/ノード上限到達は `stopped`。 根拠: `app/tste/domain/scenario.py:56-65`, `app/tste/domain/search.py:168-203,281-302`
- **TSTE-118** [非機能] 乱数は `random.Random(f"{seed}:{vectorName}")` で初期化し、同一スナップショット＋seed なら同一のチームを探索する。 根拠: `app/tste/domain/search.py:185`, `app/tste/domain/generate.py:1-3`
- **TSTE-119** [機能] 探索結果の各チームは `assemble` で支援依頼ドラフトを補い評価され、FAILED を1件でも含むチームは破棄する。同一構成（role→person の組）は重複排除する。 根拠: `app/tste/domain/generate.py:182-205`
- **TSTE-120** [エラー処理] 必須 Role または pin された Role に候補が1つも無い場合は、シナリオ0件で `failure`（`INFEASIBLE_HARD_CONSTRAINT`、`blocking_role_ids` に該当 Role、必要なら「固定・除外・必須基準の設定も候補を絞っています」を付記）を返す。 根拠: `app/tste/domain/generate.py:160-177`
- **TSTE-121** [エラー処理] 探索後に有効チームが0件なら、時間切れなら `SOLVER_TIMEOUT`、そうでなければ `INFEASIBLE_HARD_CONSTRAINT` の failure を返す。 根拠: `app/tste/domain/generate.py:208-225`
- **TSTE-122** [データ] `ObjectivePolicy`: `pending_weight`/`stretch_weight`/`load_weight`/`location_weight`/`multirole_weight` は 0〜5（既定1.0）、`verified_only`（既定false）、`max_peak_utilization`（null または 0超〜1.5）。重みは探索の優先度のみに影響し、`verified_only` と `max_peak_utilization` は必須基準（満たさない候補は考慮しない）。 根拠: `app/tste/domain/scenario.py:26-39`
- **TSTE-123** [機能] `verified_only=true` のとき、未達スキルが1つでもある Option と Stretch Option を除外する。 根拠: `app/tste/domain/search.py:116-117`
- **TSTE-124** [機能] 固定（Pin）= 全シナリオでその Role にその人を置く。除外（Exclusion）= その人を（role_id 指定時はその Role のみ、無指定なら全 Role で）候補にしない。 根拠: `app/tste/domain/scenario.py:42-53`, `app/tste/domain/search.py:108-129`
- **TSTE-125** [エラー処理] 未知の role/person を含む pin・exclusion、および同一 Role への複数 pin は `ValueError`→ 422 `TSTE_INVALID_REQUEST`。 根拠: `app/tste/domain/generate.py:110-122`
- **TSTE-126** [機能] `keep_team_fixed=true` は現行チームの各担当を pin に変換する。現行チームが無ければ `ValueError("keep_team_fixed requires a current team")`、既存 pin が現行チームと食い違えば `pin conflicts with keep_team_fixed: {roleId}`。 根拠: `app/tste/domain/generate.py:95-107`
- **TSTE-127** [機能] 選定: 有効チーム候補（構成キー昇順）から Pareto 非支配集合（TSTE-128）を求め、delivery/balanced は各目的の選好キー最小を選ぶ。growth は非支配集合のうち `stretch_roles>0` の中から選び、無ければ `UnavailablePurpose` を返す。複数目的が同一チームを指す場合は1つの Scenario に `purposes` を併記する。 根拠: `app/tste/domain/generate.py:227-241,253-254`
- **TSTE-128** [機能] Pareto 判定の目的ベクトル（大きいほど良い向きに揃えた8成分）: critical_role_coverage, verified_skill_coverage, −unconfirmed_items, −peak_utilization, −multi_role_people, −cross_location_dependencies, −support_hours_pending, (disclosed_stretch_wishes があれば stretch_roles、無ければ0)。全成分 ≥ かつ1成分 > で支配。 根拠: `app/tste/domain/pareto.py:6-34`
- **TSTE-129** [機能] 目的別の選好キー（小さいほど優先、辞書式）: delivery=(−verified_skill_coverage, unconfirmed_items, cross_location_dependencies, support_hours_pending, stretch_roles)、balanced=(peak_utilization, cross_location_dependencies, multi_role_people, −verified_skill_coverage, unconfirmed_items)、growth=(−stretch_roles, −verified_skill_coverage, unconfirmed_items, peak_utilization)。同点は構成キー昇順。 根拠: `app/tste/domain/pareto.py:37-62`, `app/tste/domain/generate.py:240`
- **TSTE-130** [データ] Scenario ID は `S-` + sha256("role=person|…"(role_id順))の先頭8桁大文字hex。同じ構成は同じ ID。 根拠: `app/tste/domain/generate.py:57-63`
- **TSTE-131** [データ] Growth が不可の理由コード: Stretch 開示者が0人→`NO_CONSENTED_PREFERENCE`（中立案のみ作成と明記）、Stretch 許可 Role が無い→`INFEASIBLE_HARD_CONSTRAINT`、それ以外→`MENTOR_UNAVAILABLE`。 根拠: `app/tste/domain/generate.py:66-81`
- **TSTE-132** [機能] 時間切れで得た案は `provisional=true`（暫定案）とし、説明に「探索が時間内に完了していないため暫定案です（最適性は保証されません）」を加える。 根拠: `app/tste/domain/generate.py:289`, `app/tste/domain/explain.py:105-106`
- **TSTE-133** [非機能] PoV 規模データセットの生成・再計画は 10 秒の目標内に収まる。 根拠: `tests/tste/test_generation.py:352`, `tests/tste/test_replan.py:226`, `app/tste/domain/scenario.py:65`
- **TSTE-134** [機能] 探索戦略は差し替え可能（`ScenarioSearch` プロトコル）で、差し替えても Hard 制約違反のチームは必ず破棄される。 根拠: `app/tste/domain/search.py:65-68`, `app/tste/domain/generate.py:130,193-195`

### 8.1 支援依頼ドラフト（assemble）

- **TSTE-135** [機能] 評価で `MENTOR_UNAVAILABLE` による failed があれば、`qualified_skill_offers`（スキル適格）または `qualified_review_offers`（権限者）から、対象本人以外の Offer で `SupportRequest` をドラフトする（ID `draft-{roleId}-{offerId}`、常に `pending`）。ドラフトは確定工数に数えない。 根拠: `app/tste/domain/assemble.py:1-4,46-89`
- **TSTE-136** [機能] ドラフト時間 = `min(Offer 上限 − 既使用(非DECLINED), max(1.0, Role の required_review_touchpoints_per_week))`。1.0h 未満なら次の Offer へ。同一 (Role, Offer) の既存依頼があれば追加しない。 根拠: `app/tste/domain/assemble.py:18-19,46-68`
- **TSTE-137** [機能] ドラフト追加後は拡張データセットで再評価し、ドラフトを `support_plan` に含める（既存の非 DECLINED 依頼＋ドラフト）。 根拠: `app/tste/domain/assemble.py:91-100`
- **TSTE-138** [機能] 適格 Offer: スキル単位は Offer が利用可 ∧ スキルを含む ∧ mentor/review ∧ 支援者が要求水準以上の検証済み Evidence を持つ。レビュー単位は Offer 利用可 ∧ 支援者が `can_serve_as_approver` ∧ mentor/review。いずれも offer_id 昇順。 根拠: `app/tste/domain/constraints.py:557-584`

### 8.2 説明（Explanation）

- **TSTE-139** [データ] Explanation: why_selected, benefits, tradeoffs, uncertainties, differences_from_other_scenarios, evidence_refs, data_as_of。各目的ごとのテンプレート文とトレードオフ表（6目的）を持つ。 根拠: `app/tste/domain/scenario.py:85-92`, `app/tste/domain/explain.py:12-19,33-84`
- **TSTE-140** [機能] uncertainties には、pending/requires_approval 制約のメッセージ、承諾未取得の支援（支援者の仮名・時間、「確定工数に含めない」）、暫定案の注記、探索限定の注記を重複なく含める。 根拠: `app/tste/domain/explain.py:86-108`
- **TSTE-141** [機能] tradeoffs には、目的別トレードオフに加え、`support_hours_pending>0` なら追加レビュー工数、`distinct_locations>1` なら拠点数と同期調整の必要を加える。 根拠: `app/tste/domain/explain.py:140-144`
- **TSTE-142** [機能] 他シナリオとの差異は「{他ID} と比べて{指標}が有利/不利（自/他）」の形式で、差が無い場合は「指標上の差はありません（担当者の組合せのみが異なります）」。 根拠: `app/tste/domain/explain.py:115-127`

---

## 9. 再現性・スナップショット（HC-T7）

- **TSTE-150** [データ] 実行メタデータ: snapshot_hash, rules_version=`tste-rules-3`, search_version=`tste-search-1`, seed, as_of, node_budget, nodes_examined, candidate_teams_examined, exhausted, timed_out, elapsed_ms。 根拠: `app/tste/domain/scenario.py:12-13,201-212`
- **TSTE-151** [非機能] `snapshot_hash` = SHA-256（データセット・as_of・設定（`time_limit_seconds` を除く）・rules_version・search_version を、キーソート・ASCII非エスケープ・最小区切りの JSON に正規化したもの）。時間制限はハッシュに含めない。 根拠: `app/tste/domain/snapshot.py:9-23`
- **TSTE-152** [非機能] 同一スナップショット＋seed なら elapsed_ms を除いて同一内容を再現できなければならない（NFR-08）。 根拠: `app/tste/domain/scenario.py:237-241`, `tests/tste/test_api.py:93`
- **TSTE-153** [データ] 保存 Run（StoredRun）は run_id（`run-{uuid4hex}`）, dataset_id, created_at, project, people（person_id・仮名・current_role のみ）, roles（role_id/project_id/title/capacity/is_critical）, offers（当該 Run で使用された Offer のみ）, assets（blocked でないもの）, run, parent_run_id, applied_events, config, person_inputs（redact 済み）を持ち、JSON として永続化する。 根拠: `app/tste/application/views.py:72-85`, `app/tste/application/scenario_service.py:138-200`, `app/infrastructure/persistence/tste_runs.py:14-24`
- **TSTE-154** [プライバシー] 保存 Run の `people` には仮名と現職ロールのみを含め、グレードや Evidence 詳細・個人属性を含めない。 根拠: `app/tste/application/views.py:41-47`
- **TSTE-155** [プライバシー] 保存 Run に入る本人入力は `redact_for_snapshot` を通す: Career Goals は全削除、撤回済み・未開示の Preference は「使えない事実」（preference_id, person_id, 空 scope, revoked）のみ残す。 根拠: `app/tste/domain/personal.py:82-107`
- **TSTE-156** [機能] Run は、作成時点の Role Card 編集と本人入力を保持し、後続の変更に影響されない（Run を再構成する `dataset_for_run` は、保存された person_inputs と applied_events を適用）。 根拠: `app/tste/application/scenario_service.py:215-222`, `tests/tste/test_role_cards.py:218`

---

## 10. シナリオ実行 API・再計算・What-if

- **TSTE-160** [API] `POST /datasets/{id}/scenarios`（本文省略可）は `RunRequest`（seed 0〜2^31−1 既定0, policy?, pins[], exclusions[], keep_team_fixed）を受け、201 で `StoredRun` を返す。未知フィールドは 422。 根拠: `app/api/routes/tste.py:301-318`, `app/tste/application/views.py:88-93`
- **TSTE-161** [API] `GET /scenarios/{runId}` は保存 Run を返す。未知 Run は 404 `TSTE_RUN_NOT_FOUND`。 根拠: `app/api/routes/tste.py:321-327`
- **TSTE-162** [機能] 新規 Run は、基底データセットに「人が宣言した最新の入力（Preference/Offer/Request/Role Card）」を重ねて作る。 根拠: `app/tste/application/scenario_service.py:81-88,202-213`, `app/tste/domain/personal.py:43-68`
- **TSTE-163** [機能] S4/S5/S6（Opportunity/Resilience/Realign）は、設定 `NETWORK_COMPASS_TSTE_V3_SCENARIOS`（`1/true/yes/on`、既定オフ）が有効なときだけ生成する。オフ時は従来の3目的のみで内容は変わらない。 根拠: `app/api/routes/tste.py:74-80`, `app/settings.py:89-90,170-173`, `app/tste/application/scenario_service.py:147-154`
- **TSTE-164** [API] `POST /scenarios/{runId}/recompute`（`RecomputeRequest`: seed?, policy?, pins?, exclusions?, keep_team_fixed?, events[]）は 201 で `RecomputeResult`（base_run_id, after=新StoredRun, diff, impact?）を返す。 根拠: `app/api/routes/tste.py:330-349`, `app/tste/application/views.py:96-111`
- **TSTE-165** [機能] 再計算は、省略（null）した設定を元 Run から引き継ぎ（`policy` は falsy なら元を継続）、イベントは元 Run の applied_events に追記して累積する。新 Run は `parent_run_id` に元 Run を持ち、最新の本人入力（撤回を含む）を反映する。 根拠: `app/tste/application/scenario_service.py:224-260`
- **TSTE-166** [機能] 再計算結果の `diff` は常に出力し、`impact` はイベントが1件以上あるときのみ出力する。 根拠: `app/tste/application/scenario_service.py:248-260`
- **TSTE-167** [機能] RunDiff は目的ごと（delivery/balanced/growth/opportunity/resilience/realign）に before/after のシナリオを比べ、`unchanged`/`changed`/`appeared`/`disappeared`、担当の変更、ObjectiveMetrics の数値差を返す。`snapshot_changed` はスナップショットハッシュの差異。 根拠: `app/tste/domain/diff.py:8-112`
- **TSTE-168** [機能] What-if イベント種別（10種）: `member_unavailable`, `demand_surge`, `location_change`, `stretch_wish`, `coordination_issue`, `reviewer_unavailable`, `synchronous_window`, `skill_evidence_stale`, `mentor_pending`, `asset_reuse_permission_missing`。 根拠: `app/tste/domain/replan.py:39-50`
- **TSTE-169** [エラー処理] イベント入力検証（ValueError→422 `TSTE_INVALID_REQUEST`）: person_id 必須=member_unavailable/location_change/stretch_wish/reviewer_unavailable/skill_evidence_stale。demand_surge は role_id 必須かつ extra_hours/extra_skill_id/extra_review_touchpoints のいずれか必須。location_change は new_location 必須。stretch_wish/skill_evidence_stale は skill_ids 必須。mentor_pending は offer_id 必須。asset_reuse_permission_missing は asset_id 必須。synchronous_window は core_hours_start/end 必須で end>start。`extra_skill_min_level` は unknown 不可（既定 L2）。数値範囲: extra_hours 0〜60, extra_review_touchpoints 0〜20, core_hours_start 0〜23, core_hours_end 1〜24。 根拠: `app/tste/domain/replan.py:53-103`
- **TSTE-170** [エラー処理] イベントが未知の person/role/offer/asset を指す場合は `unknown … in event` の ValueError（422）。利用不可（blocked）の資産は存在しない資産と同一に扱う。 根拠: `app/tste/domain/replan.py:110-123`
- **TSTE-171** [機能] `member_unavailable`: 該当者の全 Capacity を 0 時間にし、その人の全 SupportOffer を撤回扱いにする。 根拠: `app/tste/domain/replan.py:128-144`
- **TSTE-172** [機能] `demand_surge`: 対象 Role の稼働に extra_hours を加算（上限60）、レビュー接点に加算（上限20）、`extra_skill_id` が未登録なら Hard スキル要求（最低水準 extra_skill_min_level）を追加。 根拠: `app/tste/domain/replan.py:145-176`
- **TSTE-173** [機能] `location_change`: 該当者の全 Capacity の勤務地を new_location に変更（指標のみ影響）。`synchronous_window`: person_id 指定時はその人、無指定は全員のコアタイムを置換。 根拠: `app/tste/domain/replan.py:177-193,228-247`
- **TSTE-174** [機能] `stretch_wish`: 本人が scenario_comparison 目的で Stretch 希望を開示した状態を作る（既存の Preference に scope を追加・skill_ids をマージ、撤回を解除）。 根拠: `app/tste/domain/replan.py:194-215`
- **TSTE-175** [機能] `reviewer_unavailable`: 該当者の `can_serve_as_approver` を false にする（オンチーム審査者も外部 Expert も承認不可）。 根拠: `app/tste/domain/replan.py:216-227`
- **TSTE-176** [機能] `skill_evidence_stale`: 該当者×指定スキルの Evidence の `valid_until` を 2000-01-01（STALE_SINCE）にする。期限切れは「未確認」であり「能力不足」ではない。 根拠: `app/tste/domain/replan.py:106-107,248-259`
- **TSTE-177** [機能] `asset_reuse_permission_missing`: 対象資産の reuse_rights を `unknown` にする（許可とはみなさない）。`mentor_pending`: 対象 Offer の ACCEPTED 依頼を PENDING に戻す（他は不変）。`coordination_issue`: データを変更せず運営改善案のみ出す。 根拠: `app/tste/domain/replan.py:260-284`
- **TSTE-178** [機能] 影響分析 `ReplanImpact`: events, team_before/team_after（現行チームの評価）, affected_role_ids, reasons（イベントの日本語説明）, constraint_changes（ID単位の before/after ステータス差）, expert_options, additional_review_requirements, uncovered_needs, operating_improvement。現行チームが無ければ理由のみで他は空。 根拠: `app/tste/domain/replan.py:313-332,370-393,521-532`
- **TSTE-179** [機能] 影響の導出: 変化した制約の Role、不在者の担当 Role、demand_surge 対象 Role、skill_evidence_stale 対象者の担当 Role が影響対象。影響 Role の未達または不在者の Hard スキルについて、利用可の適格 Expert（不在者・担当者本人を除く）を候補に挙げ、いなければ `uncovered_needs` に「…支援できる Expert が登録されていない」を記す。レビュー制約が未達/レビュー担当が不在の Task には権限者 Expert を候補に挙げる。 根拠: `app/tste/domain/replan.py:416-508`
- **TSTE-180** [機能] `coordination_issue` または `synchronous_window` を含む場合のみ `operating_improvement` を付与する。 根拠: `app/tste/domain/replan.py:513-520`
- **TSTE-181** [制約・不変条件] イベント適用は元のデータセットを破壊しない（コピーで適用）。 根拠: `app/tste/domain/replan.py:129,146,178`, `tests/tste/test_replan.py:93`
- **TSTE-182** [API] `POST /scenarios/{runId}/evaluate-team`（`{assignments: Assignment[]}`）は、その Run のデータセット（本人入力・イベント適用後）で手動編集チームを即時評価し、`TeamEditResult`（proposal, support_plan, evaluation, metrics, can_mark_executable, blocking[]）を返す。何も保存・確定しない。 根拠: `app/api/routes/tste.py:352-362`, `app/tste/domain/edit.py:15-41`, `app/tste/application/scenario_service.py:262-266`
- **TSTE-183** [エラー処理] evaluate-team で未知の person/role、または同一 Role に複数担当を指定すると 422 `TSTE_INVALID_REQUEST`、未知 Run は 404。 根拠: `app/api/routes/tste.py:358-362`, `tests/tste/test_api.py:303`

---

## 11. S4 Opportunity / S5 Resilience（拡張シナリオ）

- **TSTE-190** [機能] S4 `opportunity`: Pareto 非支配チームのうち、`external_support_count`（支援計画のうちチーム外 Expert の Offer 数）＋`asset_reuse_count`（未達スキルに適合する非 blocked 資産数）が1以上のものから、(−外部支援+資産の合計, −verified_skill_coverage, unconfirmed_items, 構成キー) の最小を選ぶ。無ければ `UnavailablePurpose(opportunity, NETWORK_ACCESS_DENIED)`。 根拠: `app/tste/domain/extended.py:29-39,98-133`
- **TSTE-191** [機能] S5 `resilience`: 各 Role に副担当（Backup）を選ぶ。候補は同 Role の必要条件を満たす Option のうち本人以外で、(Stretch でない, pending_skills 少, すでに負う副担当+担当数 少, person_id) の最小。選んだ人の負担カウントを加算して分散させる。 根拠: `app/tste/domain/extended.py:42-63`
- **TSTE-192** [データ] ResilienceMetrics: `single_points_of_failure`（副担当が無い必須 Role の数）, `backup_coverage`（副担当のある担当Role／担当Role、Role 無しは 0.0）, `max_roles_per_person`。 根拠: `app/tste/domain/extended.py:66-77`, `app/tste/domain/scenario.py:162-167`
- **TSTE-193** [機能] S5 の選定は `backup_coverage>0` のチームから (single_points_of_failure 小, backup_coverage 大, max_roles_per_person 小, unconfirmed_items 小, verified_skill_coverage 大, 構成キー) の最小。該当無しなら `UnavailablePurpose(resilience, INFEASIBLE_HARD_CONSTRAINT)`。 根拠: `app/tste/domain/extended.py:135-162`
- **TSTE-194** [制約・不変条件] 副担当は「案」にすぎず、合意は未取得（`agreement="pending"`）。評価・稼働に数えず、説明の不確実性に「副担当の合意が未取得（平常時の稼働には数えません）」を追加する。副担当候補の探索では pin を外すが、除外は維持する。 根拠: `app/tste/domain/generate.py:243-249,270-279`, `app/tste/domain/capability_graph.py:148-154`
- **TSTE-195** [機能] 拡張を有効にしても、先の3シナリオで使う人の選定は変えない（S4/S5 は非支配集合から追加選定）。 根拠: `app/tste/domain/generate.py:243-252`, `tests/tste/test_extended.py:60`

---

## 12. S6 Re:Align First（現行チーム維持＋運営改善）と資産

- **TSTE-200** [機能] S6 `realign`: 現行チームのメンバーを変えず、役割・完了条件・レビュー・決定記録など「進め方」の見直し案（`interventions`）を提示する。S6 は他シナリオと同メンバーでも統合しない。 根拠: `app/tste/domain/realign.py:1-2,290-301`, `tests/tste/test_realign.py:77`
- **TSTE-201** [エラー処理] S6 が作れない場合は `UnavailablePurpose(realign, …)`: 現行チーム無し→`NO_BASELINE_TEAM`、除外指定に現行メンバーがいる→`INFEASIBLE_HARD_CONSTRAINT`、現行チームの評価に failed がある→`INFEASIBLE_HARD_CONSTRAINT`、`max_peak_utilization` を現行チームのピーク稼働率が超える→`INFEASIBLE_HARD_CONSTRAINT`。 根拠: `app/tste/domain/realign.py:227-261`
- **TSTE-202** [データ] 介入種別 `InterventionKind`: assign_reviewer, definition_of_done, decision_log, review_cadence, sync_window, mentor_review, approved_agent, asset_reuse。状態 `InterventionStatus`: proposed, pending_acceptance, pending_approval, confirmed。担当 `InterventionOwner`: pl, team, reviewer, expert。 根拠: `app/tste/domain/scenario.py:95-118`
- **TSTE-203** [機能] 運営改善案の生成規則: 拠点が2つ以上→同期時間（コアタイム重複が0より大なら「重なる時間帯を週次同期に固定」、0または重複なしなら「文書中心の非同期運用＋短い定例」）＋決定の記録、Task 依存が拠点跨ぎ→「依存関係」（引き継ぎ条件とレビュー期限）、Role のレビュー接点>0→「レビュー枠」（週N回固定枠）、本人が `sync_meeting_needed` を開示（利用可）しチーム所属→「本人申告の働き方」、レビュー必要メンバーに権限者メンバーが同チームにいる→「支援関係」（レビュー相手の明示）。 根拠: `app/tste/domain/operating.py:14-132`
- **TSTE-204** [機能] 運営改善案→介入への対応: 同期時間/本人申告の働き方→sync_window(team)、決定の記録→decision_log(pl)、依存関係→definition_of_done(pl)、レビュー枠→review_cadence(reviewer)、支援関係→assign_reviewer(reviewer, 状態 pending_acceptance)。決定記録が無ければ追加し、担当 Role ごとに完了条件（DoD）文書化を追加、支援依頼ごとに mentor_review（ACCEPTED→confirmed、他→pending_acceptance、`effort_hours_per_week` 付き）を追加する。 根拠: `app/tste/domain/realign.py:36-43,98-147`
- **TSTE-205** [データ] 期待効果 `ExpectedEffect` は metric と direction（improve/neutral/worsen/unknown）のみで数値を持たず、`confidence="hypothesis"`。介入種別→指標: decision_log・definition_of_done→rework_hours↓、sync_window→coordination_wait↓、review_cadence・assign_reviewer→review_wait_time↓、mentor_review→skill_gap_risk↓、approved_agent・asset_reuse→duplicate_work_hours↓。レビュー系があれば reviewer_time_commitment を worsen として追加。 根拠: `app/tste/domain/scenario.py:133-145`, `app/tste/domain/realign.py:46-56,193-205`
- **TSTE-206** [データ] S6 の Scenario ID は `S-` + sha256("realign|担当構成|介入(kind:role:status:summary)")先頭8桁。 根拠: `app/tste/domain/realign.py:208-216`
- **TSTE-207** [機能] 資産の可用性 `availability`: `expires_at < as_of`→blocked、`allowed_purposes` に scenario_comparison が無い→blocked、`not_permitted`→blocked、`requires_approval`→requires_approval、`unknown`→pending_confirmation、`permitted` は `approved_at ≤ as_of` のとき usable、他は pending_confirmation。unknown を許可と読んではならない。 根拠: `app/tste/domain/assets.py:18-38`
- **TSTE-208** [制約・不変条件][プライバシー] blocked 資産は名称・内容・所有者はもちろん存在そのものを示してはならない。出力できるのは匿名参照 `asset-ref-{sha256(asset_id)[:8]}` と理由コード `ASSET_NOT_PERMITTED` のみ。 Run の `assets`、Capability Graph、Diff、エクスポートに出さない。 根拠: `app/tste/domain/assets.py:41-47`, `app/tste/domain/scenario.py:148-152`, `app/tste/application/scenario_service.py:188-192`
- **TSTE-209** [機能] 資産は、担当者が未確認（`unconfirmed`/`below_required`/`supported_stretch`）の Hard/Soft スキルに `capability_ids` が一致するとき、(Role, 資産) 単位で1回だけ「適合」として提案する。資産は制約を passed に変えない（助言のみ）。agent は「下書きのみ。内容は担当者がレビューする」と明記し kind=approved_agent、他は asset_reuse。可用性が usable でなければ状態 pending_approval、理由に「承認前は使えない」/「可否が未確認で、確認前は使えない」を付記。 根拠: `app/tste/domain/assets.py:58-84`, `app/tste/domain/realign.py:150-190`
- **TSTE-210** [機能] 未許可の資産が存在する場合、説明に「再利用が許可されていない資産が N 件あり、利用できません（ASSET_NOT_PERMITTED）」を追加する。pending_approval の資産には「再利用権限が未確認（承認前は使えません）」を追加する。 根拠: `app/tste/domain/realign.py:276-289`

---

## 13. 決定・Override・確認（FR-050〜052）

- **TSTE-220** [データ] DecisionKind: `recommend`/`hold`/`reject`/`request_change`。DecisionStatus: `recorded`/`awaiting_confirmations`/`agreed_on_record`/`declined`。SlotState: `pending`/`confirmed`/`declined`。ConfirmationResponse: `confirm`/`decline`。 根拠: `app/tste/domain/decision.py:28-50`
- **TSTE-221** [API] `POST /scenarios/{runId}/decisions` は 201 で `DecisionView`（decision, status, slots[], has_open_conditions, no_external_write）を返す。 根拠: `app/api/routes/tste.py:374-401`
- **TSTE-222** [エラー処理] `DecisionRequest` 検証: `recommend` は `scenario_id` 必須、それ以外（hold/reject/request_change）は `rationale` 必須で `assignments` を持てない。理由 `Rationale` は trim 後 1〜1000 文字、`assignments` は最大40件。違反は 422。 根拠: `app/tste/domain/decision.py:20,104-120`
- **TSTE-223** [エラー処理] 指定 `scenario_id` が当該 Run に無い場合は 422 `TSTE_INVALID_REQUEST`（`unknown scenario for this run`）。未知 Run は 404。 根拠: `app/tste/application/decision_service.py:93-98`
- **TSTE-224** [制約・不変条件] 推奨（recommend）するチームは、提案そのもの、または `assignments` で変更した最終チームを、Run のデータセットで再評価する。Hard 制約違反（failed 結果）があれば記録してはならず、HTTP 422 `TSTE_DECISION_BLOCKED`（メッセージ「This team breaks required conditions and cannot be recommended: …」300文字まで）で拒否し、何も保存しない。 根拠: `app/tste/application/decision_service.py:106-111`, `app/api/routes/tste.py:387-392`
- **TSTE-225** [機能] 推奨時に `feasibility_at_decision` と `open_conditions`（passed 以外の制約メッセージ）を記録する。全員が合意しても open_conditions は消えず、`has_open_conditions` で見える。 根拠: `app/tste/application/decision_service.py:112-116`, `app/tste/domain/decision.py:183`
- **TSTE-226** [制約・不変条件] 最終チームが AI 案と異なる（`team_key` 比較: role・person・is_stretch の集合）場合は Override とし、`rationale` 必須（無ければ 422 `a team that differs from the AI proposal needs a rationale`）。`OverrideRecord` に before/after/changes（Role 単位の前後担当）/feasibility を保存する。同一チームは Override ではない。 根拠: `app/tste/application/decision_service.py:118-138`, `app/tste/domain/decision.py:53-59,145-146`
- **TSTE-227** [機能] 必要スロット = `pl`, `staffing`, および最終チームの全担当者ごとの `member:{personId}`（person_id 昇順）。recommend 以外はスロット無し・状態 `recorded`。 根拠: `app/tste/domain/decision.py:21,132-134,171-172`
- **TSTE-228** [機能] 推奨者が PL または Staffing の場合、自分のスロットは記録と同時に `confirm` 済みとする。 根拠: `app/tste/application/decision_service.py:158-165`
- **TSTE-229** [機能] ステータス導出: recommend かつ全スロット confirmed→`agreed_on_record`、いずれか declined→`declined`、それ以外→`awaiting_confirmations`。スロットごとに最新の応答が有効で、全応答は保持する（上書きしない）。 根拠: `app/tste/domain/decision.py:149-184`
- **TSTE-230** [API] `POST /decisions/{decisionId}/confirmations`（`{slot, response(既定 confirm)}`）は 200 で `DecisionView` を返す。slot は `^(pl|staffing|member:[A-Za-z0-9_\-]{1,64})$`。 根拠: `app/api/routes/tste.py:404-419`, `app/tste/domain/decision.py:21,123-125`
- **TSTE-231** [エラー処理] 確認の拒否: 未知の decision→404 `TSTE_DECISION_NOT_FOUND`、決定が要求しないスロット（`this decision does not need that confirmation`）、スロットが自ロールのもので無い（PL スロットは pl ロールのみ、staffing は staffing のみ、member:* は member のみ）、member が自分以外のスロットに回答、はいずれも 422 `TSTE_INVALID_REQUEST`。 根拠: `app/tste/application/decision_service.py:168-179`
- **TSTE-232** [API] `GET /scenarios/{runId}/decisions` は作成日時・decision_id 昇順で決定一覧を返す。未知 Run は 404。 根拠: `app/api/routes/tste.py:365-371`, `app/infrastructure/persistence/tste_decisions.py:43-49`
- **TSTE-233** [データ] DecisionRecord: decision_id(`dec-{uuid4hex}`), run_id, scenario_id?, kind, rationale?, decided_by_role, decided_by_id?, created_at, snapshot_hash, final_assignments, feasibility_at_decision?, open_conditions, required_slots, override?。ConfirmationRecord: confirmation_id(`conf-…`), decision_id, slot, response, by_role, by_id, created_at。 根拠: `app/tste/domain/decision.py:62-86`, `app/tste/application/decision_service.py:75-88,141-156`
- **TSTE-234** [制約・不変条件] 決定は配置・人事システムを一切書換えず、「合意」は関係者が同意した記録にすぎない。実際の配置は既存の配置プロセスで行う。配置確定・外部書込のルートは存在しない。 根拠: `app/tste/domain/decision.py:1-5`, `tests/tste/test_decisions.py:463`

---

## 14. 本人画面（/me）— 希望・Offer・依頼・決定

### 14.1 希望（Preference）

- **TSTE-240** [API] `GET /me/profile?datasetId=` は本人のプロファイル（dataset_id, person_id, pseudonym, as_of, preference?, preference_in_effect, offers[], skill_options[]）を返す。`datasetId` は 1〜64 文字。 根拠: `app/api/routes/tste.py:432,511-517`, `app/tste/application/personal_views.py:12-26`
- **TSTE-241** [API] `PUT /me/preferences` は `{datasetId, useForComparison(既定false), careerGoals(最大5件、各1〜500文字), stretchSkillIds(最大10), collaborationNeeds[], reviewTouchpointsPerWeek(0〜20), expiresAt}` を受け、本人の Preference を保存して最新プロファイルを返す。 根拠: `app/api/routes/tste.py:439-441,520-530`, `app/tste/domain/personal.py:71-79`
- **TSTE-242** [機能][プライバシー] 開示は本人が `useForComparison=true` にしたときだけ有効（scope=`scenario_comparison`）で、既定は非開示（scope 空）。非開示でも保存でき、シナリオには影響しない。 根拠: `app/tste/domain/personal.py:110-121`
- **TSTE-243** [エラー処理] Preference 保存は、未知スキル（Role 要求または既存 Evidence に存在しない skill_id）→ 422 `unknown skill`、`expires_at` が基準日より過去→ 422 `expires_at must not be in the past`。 根拠: `app/tste/application/personal_service.py:104-117,147-152`
- **TSTE-244** [機能][プライバシー] `POST /me/preferences/revoke` は撤回: レコードは残すが `revoked=true`・scope 空にし、以後使わない。保存済み Preference が無い場合は何もしない。 根拠: `app/tste/domain/personal.py:124-126`, `app/tste/application/personal_service.py:154-159`
- **TSTE-245** [機能] 撤回・期限切れ・再開示は次回 Run から反映され、再計算の diff に現れる。 `preference_in_effect` は、いずれかの scope 目的で利用可なら true。 根拠: `app/tste/application/personal_service.py:121-145`, `tests/tste/test_personal.py:160-197`

### 14.2 支援 Offer

- **TSTE-246** [API] `POST /me/support-offers`（201）は `{datasetId, skillIds(1〜10), supportType, maxHoursPerWeek(0超〜20), expiresAt?}` で本人の Offer を作成（ID `offer-{personId}-{uuid4hex[:12]}`、scope=`expert_support`、skill 重複除去）。 根拠: `app/api/routes/tste.py:542-552`, `app/tste/domain/personal.py:129-145`, `app/tste/application/personal_service.py:163-169`
- **TSTE-247** [API] `PUT /me/support-offers/{offerId}` は本人の Offer のみ更新可能。上限時間が、すでに約束済み（ACCEPTED または PENDING）の合計時間未満になる更新は 422 `the limit is below hours already promised on this offer`。撤回状態は維持。 根拠: `app/api/routes/tste.py:555-568`, `app/tste/application/personal_service.py:177-190`
- **TSTE-248** [API] `POST /me/support-offers/{offerId}/revoke` は本人の Offer を撤回（`revoked=true`）する。他人の Offer／未知 Offer は 404 `TSTE_OFFER_NOT_FOUND`。 根拠: `app/api/routes/tste.py:571-579`, `app/tste/application/personal_service.py:171-196`
- **TSTE-249** [機能] 約束済み時間 `committed_hours` = 当該 Offer の DECLINED 以外の依頼の時間合計。プロファイルの Offer ごとに in_effect（利用可）と committed_hours を返す。 根拠: `app/tste/domain/personal.py:175-181`, `app/tste/application/personal_service.py:135-143`
- **TSTE-250** [エラー処理] 本人入力の ValueError は 422 `TSTE_INVALID_REQUEST`、本人がデータセットの person でない場合は 404 `TSTE_PERSON_NOT_FOUND`、未知データセット 404。 根拠: `app/api/routes/tste.py:479-498`

### 14.3 依頼（Support Request）

- **TSTE-251** [API] `GET /me/support-requests?datasetId=` は自分の Offer 宛の依頼（request_id, offer_id, role_id, role_title, project_name, hours_per_week, acceptance_status, requested_by_role, created_at, answered_at）のみを返す。 根拠: `app/api/routes/tste.py:582-590`, `app/tste/application/personal_service.py:216-223`
- **TSTE-252** [API] `POST /me/support-requests/{requestId}/answer`（`{response: accept|decline}`）は、本人の Offer 宛の依頼にのみ回答できる（他人宛/未知は 404 `TSTE_REQUEST_NOT_FOUND`）。回答は1回のみ（PENDING 以外は 422 `this request has already been answered`）。受諾は Offer が利用可のときのみ（撤回・期限切れ等は 422 `this support offer is no longer available`）。回答時刻 `answered_at` を記録。承諾は本人のみの権限。 根拠: `app/api/routes/tste.py:593-606`, `app/tste/application/personal_service.py:225-255`, `app/tste/domain/personal.py:154-171`
- **TSTE-253** [API] `POST /scenarios/{runId}/support-requests`（201、PL/Staffing）は `{offerId, roleId, hoursPerWeek(0超〜20)}` で支援依頼を送る。依頼は常に PENDING で作成（ID `req-{uuid4hex[:12]}`）、依頼者ロール/ID/作成時刻を保存。 根拠: `app/api/routes/tste.py:634-646`, `app/tste/application/personal_service.py:259-296`
- **TSTE-254** [エラー処理] 依頼送信の拒否（422）: Offer が無い/利用不可（`this support offer is not available`）、Role が不明（`unknown role`）、同一 (Offer, Role) に非 DECLINED の依頼が既にある（`a request for this role and expert already exists`）、時間が Offer の残枠（上限−約束済み）を超える（`the expert's declared limit would be exceeded`）。 根拠: `app/tste/application/personal_service.py:262-280`
- **TSTE-255** [API] `GET /scenarios/{runId}/support-requests` は当該 Run から送った依頼のみ（Expert は仮名、role_title、時間、acceptance_status、日時）を返す。 根拠: `app/api/routes/tste.py:625-631`, `app/tste/application/personal_service.py:298-321`
- **TSTE-256** [制約・不変条件] 承諾前の支援は確定工数に数えない（PENDING 依頼は評価で pending_confirmation のまま）。DECLINED は工数を解放し他に影響しない。 根拠: `app/tste/domain/constraints.py:151-154,470-477`, `tests/tste/test_personal.py:373-405`

### 14.4 自分に関わる決定

- **TSTE-257** [API][プライバシー] `GET /me/decisions?datasetId=` は、自分の `member:{personId}` スロットを持つ決定のみ（decision_id, created_at, kind, status, my_slot, my_state, my_roles[role_id/title/is_stretch], has_open_conditions, decided_by_role）を返す。他者の情報と理由（rationale）は含めない。 根拠: `app/api/routes/tste.py:609-615`, `app/tste/application/personal_views.py:62-73`, `app/tste/application/personal_service.py:325-361`
- **TSTE-258** [機能] 本人は `POST /decisions/{id}/confirmations` で自スロットにのみ回答できる（TSTE-231）。 根拠: `app/tste/application/decision_service.py:176-177`

### 14.5 入力反映

- **TSTE-259** [機能] 本人入力の重ね方: 同じキーの本人宣言が基底レコードを置換し（Preference は person_id、Offer は offer_id、Request は request_id）、残りは追加される。Role Card は同 role_id で置換。 根拠: `app/tste/domain/personal.py:43-68`, `app/tste/domain/role_cards.py:29-35`

---

## 15. Role Card 編集（FR-002）

- **TSTE-260** [API] `PUT /datasets/{id}/roles/{roleId}`（PL/Staffing）は `RoleCardInput`（title, objective, capacityHoursPerWeek(0超〜60), requiredReviewTouchpointsPerWeek(0〜20), isCritical, allowsStretch, requiredSkills(1〜10件)）で編集し、更新後の `ProjectOverview` を返す。 根拠: `app/api/routes/tste.py:256-270`, `app/tste/domain/role_cards.py:14-21`
- **TSTE-261** [制約・不変条件] 編集できるのは上記フィールドのみで、Role の ID・期間・project・hard_rules は変更しない（承認や契約条件はこの画面で決めない）。編集後は Role を再検証（スキル重複不可等）する。 根拠: `app/tste/domain/role_cards.py:1-4,24-26`
- **TSTE-262** [エラー処理] 未知 Role→404 `TSTE_ROLE_NOT_FOUND`、未知データセット→404、未知スキル（データセットに存在しない skill_id）は 422 `unknown skill`。 根拠: `app/tste/application/project_service.py:24-35`, `app/api/routes/tste.py:261-270`
- **TSTE-263** [機能] 編集は (dataset, role) 単位で1枚のみ保持（キー `{datasetId}:{roleId}`）し、次回 Run から反映される。既存 Run は作成時のカードを保持する。他データセットには影響しない。 根拠: `app/infrastructure/persistence/tste_person.py:59-67`, `tests/tste/test_role_cards.py:211-258`
- **TSTE-264** [プライバシー] Role Card は職務要件のみで個人情報を含まない（人についての記述を持たない）。 根拠: `app/tste/domain/role_cards.py:1`

---

## 16. Executive Overview（KPI）

- **TSTE-270** [API] `GET /datasets/{id}/kpi`（PL/Staffing/T&O・HR）は `KpiOverview`（dataset_id, generated_at, data_class="synthetic", based_on_run_id?, based_on_run_at?, runs_recorded, indicators[]）を返す。未知データセットは 404。 根拠: `app/api/routes/tste.py:247-253`, `app/tste/domain/kpi.py:93-100`, `app/tste/application/kpi_service.py:50-71`
- **TSTE-271** [データ] 指標は15種で kind が固定: computed(5) = scenarios_offered, purposes_covered, verified_skill_coverage(範囲), unconfirmed_items(範囲), scenarios_with_unfilled_critical_role。 recorded(4) = decision_lead_time_seconds, decisions_recorded, support_acceptance_share, support_response_time_seconds。 not_measured(6) = time_to_staff, rework, time_to_productivity, member_buy_in, usefulness_share, financial_benefit。 根拠: `app/tste/domain/kpi.py:30-64`
- **TSTE-272** [制約・不変条件] `not_measured` 指標は数値（value/minimum/maximum/sample_size）を持ってはならない。min と max は同時に設定、min≤max、単値と範囲の併用不可、kind は指標固定の kind に一致すること。推定・外挿・補完をしない。 根拠: `app/tste/domain/kpi.py:77-90,1-7`
- **TSTE-273** [機能] computed は最新 Run のシナリオのみから算出（件数、目的の種類数、シナリオごとの検証済みスキル充足率・未確認件数の最小〜最大、必須 Role 未充足シナリオ数）。Run が無い場合は 0 ではなく値なし。 根拠: `app/tste/domain/kpi.py:125-153`
- **TSTE-274** [機能] recorded: 決定リードタイム = Run ごとの最初の決定時刻 − Run 作成時刻（負は 0）の中央値（標本数付き、標本なしは値なし）、決定件数（0 も実測値）、支援承諾率 = 回答済み（PENDING 以外）に占める ACCEPTED の割合（回答済み 0 は値なし）、支援応答時間 = 回答済み依頼の (answered_at − created_at) の中央値。対象はそのデータセットの Run に属する決定・依頼のみ。タイムスタンプの tz 無しは UTC として扱う。 根拠: `app/tste/domain/kpi.py:103-105,156-199`, `tests/tste/test_kpi.py:165-215`
- **TSTE-275** [プライバシー] KPI は集計値のみで、個人・Role・シナリオ詳細を結果に含めない。 根拠: `app/tste/application/kpi_service.py:33`, `tests/tste/test_kpi.py:322`

---

## 17. Capability Graph（ADR-015／要フラグ）

- **TSTE-280** [制約・不変条件] Capability Graph 系ルートは `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`（`1/true/yes/on`、既定オフ）が有効なときのみ登録される。オフ時はルート自体が存在しない（404）。 根拠: `app/main.py:203-204`, `app/settings.py:91-92,174-177`, `app/api/routes/tste_graph.py:1`
- **TSTE-281** [API] `GET /scenarios/{runId}/capability-graph?scenarioId=` は1シナリオの投影 `GraphProjection` を返す。`scenarioId` は 1〜64 文字必須。 根拠: `app/api/routes/tste_graph.py:28,80-95`
- **TSTE-282** [データ] GraphProjection: projection_version=`capgraph-2`, taxonomy_version, rules_version, snapshot_hash, data_class, run_id, scenario_id, feasibility, nodes, edges, roles, warnings, interventions, expected_effects, blocked_asset_refs, opportunity, resilience。 根拠: `app/tste/domain/capability_graph.py:40,191-208`
- **TSTE-283** [データ] ノード型 9 種: project, role, task, skill, evidence, person, support_offer, asset, intervention。エッジ型 11 種: PROJECT_HAS_ROLE, ROLE_NEEDS_SKILL, TASK_REQUIRES_ROLE, PERSON_ASSIGNED_TO_ROLE, PERSON_HAS_VERIFIED_EVIDENCE, EVIDENCE_SUPPORTS_SKILL, OFFER_SUPPORTS_SKILL, ROLE_NEEDS_SUPPORT, ASSET_SUPPORTS_SKILL, INTERVENTION_MODIFIES_TASK_OR_REVIEW, BACKUP_FOR_ROLE。 根拠: `app/tste/domain/capability_graph.py:49-72`
- **TSTE-284** [制約・不変条件] 投影の各ステータスはシナリオ自身の評価からコピーし、制約エンジンを再実装しない。人と人を結ぶエッジを持たず（人は自分の Role・Evidence とだけ結ばれる）、個人を採点しない。 根拠: `app/tste/domain/capability_graph.py:1-7,296-310`, `tests/tste/test_capability_graph.py:99,296`
- **TSTE-285** [機能] Evidence 状態: unknown（level=unknown）、expired（期限切れ）、verified（検証済み）、unverified（その他）。`PERSON_HAS_VERIFIED_EVIDENCE` は verified のときのみ張る。Evidence は目的 `scenario_comparison` が許可されたものだけが対象で、許可外は痕跡も残さない。 根拠: `app/tste/domain/capability_graph.py:75-79,211-216,247-250,339-340`
- **TSTE-286** [機能] Role ノードの状態は、その Role の制約結果の最悪値（failed > requires_approval > pending_confirmation > passed）。担当がいない Role は未担当として表示し、充足とは表示しない。 根拠: `app/tste/domain/capability_graph.py:83-88,219-224,351-357`
- **TSTE-287** [機能] 支援は、その Role 宛で Offer が利用可のものだけ表示し（撤回済み Offer は表示しない）、承諾されていない支援を承諾済みとして表示しない。 根拠: `app/tste/domain/capability_graph.py:397-432`
- **TSTE-288** [機能] 資産は、シナリオが opportunity を持つか資産系介入（asset_reuse/approved_agent）を持つときだけ、非 blocked のものを Role の未達スキルに紐づけて表示し、可用性を実際以上に利用可として見せない。blocked は `blocked_asset_refs`（匿名参照のみ）。 根拠: `app/tste/domain/capability_graph.py:46,256-273,434-440,521`
- **TSTE-289** [機能] 副担当は「別名の人物ノード＋BACKUP_FOR_ROLE エッジ」で表示し、`agreement="pending"`、副担当の Evidence は検証済みのものについてのみ補完候補として使う。副担当を Role 保持者として表示しない。 根拠: `app/tste/domain/capability_graph.py:442-458`, `tests/tste/test_capability_graph.py:654-707`
- **TSTE-290** [機能] スキル辞書（`skill-map-v1`）は別名（同一意味）のみ正規化し、関連はするが別のスキルを統合・充足扱いしない。同梱辞書は空（OQ-04 待ち）。別名・自己別名・別名の連鎖は辞書検証で拒否。別名で結んだ Evidence 表示は判定に使わず、`ALIAS_WARNING` を警告に加える。 根拠: `app/tste/domain/skill_map.py:1-38`, `app/tste/domain/capability_graph.py:44,489-490`
- **TSTE-291** [機能] 警告（warnings）: 常に「これは架空データであり、実際の配置・人事判断ではありません。」、別名使用時は ALIAS_WARNING、副担当案があれば「副担当は案にすぎません。本人の合意はまだ取っていません。」。 根拠: `app/tste/domain/capability_graph.py:43-45,488-492`
- **TSTE-292** [非機能] 同じ入力で同じ投影・同じ順序を返す（ノードは型順→ID、エッジは型→source→target、サポートは request_id 順、資産は asset_id/skill 順）。 根拠: `app/tste/domain/capability_graph.py:82,434-436,469,500-501`
- **TSTE-293** [権限] 投影の閲覧は `view_run` を要する。認可は Run の存在確認より前に行い、拒否された場合は Run の存在を漏らさない。 根拠: `app/api/routes/tste_graph.py:84-85`
- **TSTE-294** [エラー処理] 未知 Run→404 `TSTE_RUN_NOT_FOUND`、Run 内に無いシナリオ→404 `TSTE_SCENARIO_NOT_FOUND`、`scenarioId` 欠落/長さ違反→422 `INVALID_REQUEST`。 根拠: `app/api/routes/tste_graph.py:86-95`, `app/api/routes/tste.py:214-217`

### 17.1 補完プラン（CG-05）

- **TSTE-300** [API] `GET /scenarios/{runId}/capability-graph/complements?scenarioId=` は `ComplementPlan` を返す（plan_version=`complements-1`, projection_version, taxonomy_version, rules_version, snapshot_hash, data_class, run_id, scenario_id, feasibility, gaps[], gaps_without_any_complement, warnings[]）。 根拠: `app/api/routes/tste_graph.py:62-77`, `app/tste/domain/capability_plan.py:27,82-94`
- **TSTE-301** [機能] ギャップ = 対象シナリオ内で coverage が `met` 以外の Role×スキル。各ギャップは `here`（当該シナリオが既に保持する補完）と `elsewhere`（同 Run の他シナリオが保持し、当該シナリオにまだ無い補完）を持つ。 根拠: `app/tste/domain/capability_plan.py:170-223`
- **TSTE-302** [データ] 補完種別 `ComplementKind`: support / asset / backup / review。 各補完は kind, ref, label, status, hours_per_week?。 根拠: `app/tste/domain/capability_plan.py:42-60`
- **TSTE-303** [機能] 補完の導出: support=当該 Role の支援のうち Offer が当該スキルを支援するもの、asset=当該スキルに適合する非 blocked 資産、backup=当該 Role の副担当で当該スキルに対し「現在検証済み」の Evidence を持つ者、review=Role の介入のうち assign_reviewer/mentor_review/review_cadence で、当該 Role またはチーム全体（role_id なし）のもの。他 Role・他スキル向けの補完は出さない。 根拠: `app/tste/domain/capability_plan.py:35-39,97-167`
- **TSTE-304** [制約・不変条件] プランは新しい支援依頼・副担当・資産利用を創作せず、判定を変えず、どの補完が最良かも言わず、スコア化しない。判定に数えるのは承諾済み支援のみ。補完は kind 順→ref 順で固定順に並べる。`gaps_without_any_complement` は here・elsewhere とも空のギャップ数。警告に架空データ注意と `NOT_JUDGED_WARNING` を含める。 根拠: `app/tste/domain/capability_plan.py:1-8,29-34,167,233-234`
- **TSTE-305** [権限] 補完プランの閲覧は `view_run`。認可は Run の存在確認前。他シナリオ（同 Run）の補完は他シナリオ ID を付けて示す。 根拠: `app/api/routes/tste_graph.py:66-67`, `app/tste/application/capability_service.py:38-44`

### 17.2 投影の差分

- **TSTE-310** [API] `GET /capability-graph/diff?fromRunId&fromScenarioId&toRunId&toScenarioId`（各 1〜64 文字必須）は2つの投影の差分 `ProjectionDiff` を返す。 根拠: `app/api/routes/tste_graph.py:31-59`
- **TSTE-311** [権限] 差分は両 Run について `view_run` を認可（同一 Run なら1回）してから、いずれの Run も参照する。 根拠: `app/api/routes/tste_graph.py:40-43`
- **TSTE-312** [エラー処理] 2つの Run のデータセットが異なる場合は 422 `TSTE_GRAPH_DIFF_MISMATCH`（"The two runs belong to different datasets."）。未知 Run/シナリオは 404。 根拠: `app/tste/application/capability_service.py:25-36`, `app/api/routes/tste_graph.py:44-59`
- **TSTE-313** [データ] ProjectionDiff: from/to の run・scenario ID, feasibility_before/after, 変更のあった Role（担当前後ラベル、制約前後、スキル変更、支援変更 added/removed/changed、資産変更、副担当変更）, unchanged_roles, skill_status_counts（変化のある coverage 種別の前後件数）, pending_support_before/after, interventions_before/after。 根拠: `app/tste/domain/capability_diff.py:37-99,206-260`
- **TSTE-314** [制約・不変条件] 差分は変更のみを報告し、どちらが良いかの判定やスコア化をしない。同一シナリオ同士の差分は変更なし。 根拠: `app/tste/domain/capability_diff.py:1-6`, `tests/tste/test_capability_diff.py:48`

---

## 18. 本人リンク（ADR-016、オフライン運用）

- **TSTE-320** [機能] ログイン（擬似 actor）と person_id の対応は、データ管理者がオフラインコマンド `python -m app.commands.tste_identity_links {apply|revoke|list}` でのみ登録・変更・失効する。API からは書込不可（読み取りのみ）。 根拠: `app/infrastructure/persistence/tste_identity.py:9-17`, `app/tste/domain/governance.py:40-41`
- **TSTE-321** [機能] `apply --file CSV --dataset ID`: CSV 列は `subject,person_id`。subject は API と同じ HMAC で擬似化し、元 subject は保存・表示・ログしない。`--commit` を付けない限り書込まない（dry run）。`--commit` には `--operator`（`^[A-Za-z0-9_.:@\-]{1,64}$`）が必須。1トランザクション。`--allow-change` が無ければ既存ログインの付替えは拒否。 根拠: `app/commands/tste_identity_links.py:1-7,45-70,104-110,118-135`
- **TSTE-322** [制約・不変条件] リンク入力の検証: 最大 10,000 行、subject 最大 256 文字・前後空白/制御文字不可・空不可、person_id は `^[A-Za-z0-9_.:@\-]{1,64}$`、データセットに存在する person のみ、同一 subject/同一 person の重複不可、1 person に1ログインのみ（`person_already_linked`）、ヘッダは厳密一致。問題は行番号とコードのみで報告し、データを引用しない。入力ファイルは 2 MiB 以下の UTF-8 で、リポジトリ/アプリフォルダ外に置く。 根拠: `app/application/identity_link_admin.py:19-120`, `app/commands/tste_identity_links.py:36,73-91`
- **TSTE-323** [機能] 擬似化には `NETWORK_COMPASS_OIDC_ISSUER` と 32 バイト以上の `NETWORK_COMPASS_OIDC_PSEUDONYM_KEY` が必須。`revoke` は `--person-id`（複数可）と/または subject CSV で失効。`list` は person_id・actor 先頭8文字＋省略・登録日のみ表示（ログイン識別子は出さない）。終了コード: 0 成功、1 使用法エラー、2 拒否（問題あり/DB拒否）。 根拠: `app/commands/tste_identity_links.py:37,94-101,225-231`

---

## 19. 永続化・設定

- **TSTE-330** [データ] 永続化テーブル（JSON ペイロード方式）: `tste_scenario_runs`（run_id, dataset_id, snapshot_hash, created_at, payload）、`tste_decisions`、`tste_decision_confirmations`、`tste_audit_events`（actor_id で絞込）、`tste_person_preferences`（キー `{dataset}:{person}`）、`tste_support_offers`（offer_id）、`tste_role_cards`（`{dataset}:{role}`）、`tste_support_requests`（request_id）、`tste_identity_links`（actor_id→person_id, created_at）。各書込は都度 commit。 根拠: `app/infrastructure/persistence/models.py:541-616,732-735`, `app/infrastructure/persistence/tste_*.py`
- **TSTE-331** [機能] 設定: `NETWORK_COMPASS_TSTE_V3_SCENARIOS`, `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`, `NETWORK_COMPASS_TSTE_AUTH`(`demo`/`oidc`), `NETWORK_COMPASS_TSTE_ROLE_MAP`(`group=role,…`)、OIDC 系（ISSUER, AUDIENCE, JWKS_URL(https), ALGORITHMS(既定 RS256,ES256), GROUPS_CLAIM(既定 `groups`、1〜64文字), PSEUDONYM_KEY）。 根拠: `app/settings.py:84-140,170-204`
- **TSTE-332** [エラー処理] 共通エラー封筒: ApiError は `{code, safe_message}` を HTTP ステータス付きで返す。リクエスト検証失敗は 422 `INVALID_REQUEST`。TSTE のドメイン検証（ValueError）は 422 `TSTE_INVALID_REQUEST`（メッセージ200文字まで）。 根拠: `app/api/routes/tste.py:206-211`, `app/main.py:134-186`
- **TSTE-333** [API] エラーコード一覧: 400 `TSTE_ROLE_INVALID`/`TSTE_ROLE_REQUIRED`/`TSTE_ACTOR_REQUIRED`/`TSTE_EXPORT_FORMAT_INVALID`; 401 `TSTE_AUTH_NOT_CONFIGURED`/`AUTHENTICATION_REQUIRED`; 403 `TSTE_FORBIDDEN`/`TSTE_ROLE_NOT_GRANTED`/`TSTE_PERSON_NOT_LINKED`; 404 `TSTE_DATASET_NOT_FOUND`/`TSTE_RUN_NOT_FOUND`/`TSTE_DECISION_NOT_FOUND`/`TSTE_ROLE_NOT_FOUND`/`TSTE_SCENARIO_NOT_FOUND`/`TSTE_PERSON_NOT_FOUND`/`TSTE_OFFER_NOT_FOUND`/`TSTE_REQUEST_NOT_FOUND`; 422 `TSTE_INVALID_REQUEST`/`TSTE_DECISION_BLOCKED`/`TSTE_GRAPH_DIFF_MISMATCH`/`INVALID_REQUEST`。 根拠: `app/api/routes/tste.py`, `app/api/routes/tste_graph.py`, `app/api/auth_gate.py`
- **TSTE-334** [制約・不変条件] 運営改善（OperatingImprovement）は「人員は変更しません。運営ルールの見直し案です。」を既定の注記に持ち、現行チームが与えられたとき（`current_team` あり）の Run に付与される。 根拠: `app/tste/domain/scenario.py:221-227`, `app/tste/domain/generate.py:156-158`

---

## 20. 架空データ（Fixtures）

- **TSTE-340** [データ] `demo-five`: プロジェクト `pov-demo-001`（期間 2026-11-16〜2027-01-31）、5 Role（顧客調整 L3/AI設計 L3/要件定義 L2/QA L2/知識移転 L3 非必須・must_verify=false・稼働4h）、5人（A,B シニア=権限者、C,D,E ジュニア）、期限切れ Evidence（B の AI 設計）・unknown Evidence（D 要件、E AI）を含む。C は Stretch(AI設計) を scenario_comparison で開示、D は非開示の Preference を持つ。Offer 2件（B mentor 3h/週、A review 3h/週）、資産4件（permitted / unknown / requires_approval / not_permitted の各1）、AI設計 Role は顧客環境アクセス承認が必要（requires_approval）で Stretch 許可。 根拠: `app/tste/fixtures/demo.py:34-308`
- **TSTE-341** [データ] `demo-extended`: 15名・3案件・12 Role（`role-ext-{n}-{k}`、稼働 6+4k h/週）、評価期間は案件ごと、Evidence は人×3 件（(i+j)%7==0 は unknown 未登録）、空き時間 10〜40h/週、拠点4種、権限者は5人に1人、Preference は3人に1人（偶数のみ開示）、Offer 3件。 根拠: `app/tste/fixtures/extended.py:21-146`

---

## コードから読み取れない／曖昧な点

1. **OIDC 運用での member 決定確認の整合性**: `DecisionService.confirm` は member スロットを `member_slot(actor.actor_id)` と比較する（`app/tste/application/decision_service.py:176`）。oidc では `actor_id` は擬似 subject（`u-…`）で person_id ではなく、リンク済み person_id（`gate.person_id`）は使われていない。このままでは oidc の member が決定に確認できない可能性があるが、挙動を保証するテストは確認していない（未確定）。
2. **CORS 設定とルートの不一致**: CORS は `allow_methods=[GET, POST, OPTIONS]`・`allow_headers=[Accept, Content-Type, X-Network-Compass-Persona]`（`app/main.py:117-123`）で、TSTE の PUT ルートや `X-TSTE-Role`/`X-TSTE-Actor`/Authorization ヘッダはブラウザ直接のクロスオリジン呼出しでは許可されない。フロント側プロキシ前提かは不明。
3. **容量未登録の扱いの不一致**: 評価では Capacity 未登録は `pending_confirmation`（TSTE-090）だが、探索では空き時間 0 として稼働超過（`concurrent > 0`）で枝刈りされ候補から外れる（`app/tste/domain/search.py:223-247`）。意図的な仕様かは不明。
4. **`exhausted` の意味**: 解数上限（`solutions_per_vector`）到達でも `stopped` となり `exhausted=false` になる。「網羅完了」の厳密な定義は不明。
5. **API で調整できない探索パラメータ**: `node_budget`（既定40,000）・`solutions_per_vector`（8）・`time_limit_seconds`（10.0）は `RunRequest` から指定できず固定。pins/exclusions の件数上限も未設定。
6. **監査 ID 長の扱い**: `run_id`/`target_id`（dataset_id 等）は `AuditEvent` で最大64文字。パスパラメータが64文字超の場合の動作（検証エラー→500 の可能性）はコード上明示されない（role_id/offer_id/request_id は `[:64]` 切詰め済み）。
7. **`TSTE_EXPORT_FORMAT_INVALID`（400）の到達性**: ルートの正規表現が先に 422 `INVALID_REQUEST` を返すため、実運用ではほぼ到達しない。
8. **基準日 `as_of` の固定**: Evidence/Offer/資産の期限判定が実時刻ではなくデータセット固定日（2026-11-09）。実データ導入時の基準日の決め方は未定。
9. **未使用/未参照の属性**: `Purpose.ROLE_MATCHING`/`GROWTH_SUPPORT`、`DISCLOSABLE_PURPOSES`（growth_support を含む）、`HardRuleType` の種別、`Task.human_ai_mode`、`TstePerson.grade_ref`、`WorkContext.work_mode`/`channels` は、評価・探索・指標のロジックで参照されていない（データとして保持・出力のみ）。`Preference.review_touchpoints_per_week` と `collaboration_needs` のうち `sync_meeting_needed` 以外は運営改善にも使われない。
10. **支援時間の暫定ルール**: ドラフト支援時間の最小 1.0h は「OQ-06 が決まるまでの暫定」と明記（`assemble.py:18`）。スキル辞書の別名（OQ-04）も未決定のため空。
11. **自己レビュー**: `demo-five` では `task-design-review` のレビュー担当 Role が同 Role 自身（`reviewer_role_id="role-ai-design"`）であり、担当者本人が権限者ならレビュー制約が passed になる。自己レビューを許すか否かの方針はコード上不明。
12. **Scenario ID の安定性**: S6 の ID は介入の summary 文面を含むハッシュのため、文面変更で ID が変わる。
13. **保持期間・削除**: Run・決定・監査・撤回済み Preference は削除手段・保持期間を持たない（撤回は「記録を残して使わない」のみ）。Run 一覧 API もない。
14. **スケール**: `my_decisions`・KPI の `decisions.list_all()` は全決定を読み込む全行ロード方式（AGENTS.md のスケーリング制約に抵触し得る）。
15. **demo モードの本人性**: demo では `X-TSTE-Actor` が自己申告のため、member ロールで任意の person_id を名乗れる（production では不可）。
16. **ID 採番の衝突処理**: 依頼 ID（`req-{uuid4hex[:12]}`）・Offer ID（`offer-{person}-{uuid4hex[:12]}`）の衝突時の扱いは未実装（確率的にのみ回避）。
17. **`DecisionBlocked` の閾値**: 推奨のブロックは「failed 結果の有無」で判定し、`requires_approval`/`pending_confirmation` はブロックせず `open_conditions` として記録する（承認待ちのまま推奨できる）。この線引きは意図どおりかを確認推奨。
18. **MEMBER が見る dataset 一覧**: member/admin も `view_datasets` で件数サマリ（project/role/person 数）を見られる。意図的なら明記が必要。
