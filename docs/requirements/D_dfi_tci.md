# D. DFI / TCI 仕様要求（コードからの逆引き）

対象: `services/api/app/dfi/**`, `services/api/app/api/routes/dfi.py`, `services/api/app/tci/**`, `services/api/app/api/routes/tci.py`, `services/api/app/infrastructure/persistence/tci.py`（関連: `app/settings.py`, `app/main.py`, `app/api/auth_gate.py`, `app/auth/modes.py`, `app/commands/tci_feedback_retention.py`）。
根拠表記は `path:line`（`services/api/` 起点）。テストのみが根拠のものは `tests/...` と明記。コードを正とした。

共通前提（両コンテキスト）
- 両コンテキストとも合成データ専用・Shadow Mode（`data_class="synthetic"`, `mode="shadow"`）。
- 両コンテキストは相互に、また TSTE / Network 本体のドメイン・DB 層を import しない（境界テストで担保）。

---

# Part 1. DFI（Decision Flow Intelligence）

## 1.1 有効化・フラグ・認証

- **DFI-001** [制約・不変条件] DFI ルータは環境変数 `NETWORK_COMPASS_DFI` が `1/true/yes/on`（大文字小文字・前後空白を無視）のときだけ `/api/v1/dfi/*` に登録されなければならない。フラグ OFF 時は DFI ルートは存在しない。 — `app/settings.py:178-179`, `app/main.py:205-206`
- **DFI-002** [制約・不変条件] 分析ルート `GET /api/v1/dfi/analytics` は、`NETWORK_COMPASS_DFI` が ON かつ `NETWORK_COMPASS_DFI_ANALYTICS` が ON のときだけ登録されなければならない。分析フラグ単独では DFI 全体は有効にならない。既定は両方 OFF。 — `app/settings.py:94-96,180-181`, `app/main.py:205-208`
- **DFI-003** [API] 呼び出し元は HTTP ヘッダ `X-DFI-Role`（最大16文字）と `X-DFI-Actor`（最大64文字）でデモ用の役割と匿名化済み actor id を申告できる（デモ認証モードのみ）。 — `app/api/routes/dfi.py:53-67`
- **DFI-004** [権限] 認証モードは `NETWORK_COMPASS_DFI_AUTH`（`demo` または `oidc`、それ以外は起動時エラー）で決まる。未設定の場合、非本番では `demo`、本番では「未構成」（全拒否）としなければならない。 — `app/auth/modes.py:58-62`, `app/settings.py:53-63`
- **DFI-005** [エラー処理] 認証モードが未構成（本番で未設定）の場合、全 DFI 呼び出しは 401 `DFI_AUTH_NOT_CONFIGURED` を返さなければならない。 — `app/api/routes/dfi.py:71-77`
- **DFI-006** [制約・不変条件] 本番環境で `DFI_AUTH=demo` を設定してはならない（設定生成時に `ValueError`）。 — `app/settings.py:127-131`
- **DFI-007** [エラー処理] デモモードで `X-DFI-Role` または `X-DFI-Actor` が欠けている場合は 401 `DFI_IDENTITY_REQUIRED`。役割を仮定してはならない（既定ロールなし）。 — `app/api/routes/dfi.py:88-93`
- **DFI-008** [エラー処理] デモモードで役割が `member/pl/peer_reviewer/sponsor/admin` 以外、または actor id が `^[A-Za-z0-9_.:@\-]{1,64}$` に合わない場合は 400 `DFI_ROLE_INVALID`。 — `app/api/routes/dfi.py:94-99`, `app/dfi/domain/governance.py:15,19-24`
- **DFI-009** [権限] `oidc` モードでは actor id は検証済み ID の `subject` のみから決まり、呼び出し元が名乗る値は使ってはならない。役割は IdP が付与したグループ→役割マップ（`NETWORK_COMPASS_DFI_ROLE_MAP`, `group=role,...`）の中からのみ選べる。 — `app/api/routes/dfi.py:78-87`, `app/api/auth_gate.py:17-52`, `app/auth/identity.py:44-62`, `app/settings.py:66-75`
- **DFI-010** [エラー処理] oidc モードのエラー: 認証器未構成 401 `DFI_AUTH_NOT_CONFIGURED`／認証失敗 401 `AUTHENTICATION_REQUIRED`（理由は返さない）／付与されていない役割 403 `DFI_ROLE_NOT_GRANTED`／複数役割が付与され未選択 400 `DFI_ROLE_REQUIRED`／付与された役割が DfiRole として無効 403 `DFI_ROLE_NOT_GRANTED`。 — `app/api/auth_gate.py:20-52`, `app/api/routes/dfi.py:81-86`
- **DFI-011** [非機能] 本番で `oidc` を設定しつつ署名検証器（JWKS URL）がない場合、アプリは起動してはならない（`RuntimeError`）。 — `app/main.py:78-90`
- **DFI-012** [データ] 最小セルサイズ `NETWORK_COMPASS_DFI_MIN_CELL` は未設定（None）または 2 以上の整数でなければならず、それ以外は設定読込時にエラー。 — `app/settings.py:24-34,98,182`

## 1.2 ロールと権限

- **DFI-013** [権限] 役割は `member / pl / peer_reviewer / sponsor / admin` の5種、アクションは `create_request / view_request / edit_own_request / review_request / view_audit / view_analysis` の6種。 — `app/dfi/domain/governance.py:19-33`
- **DFI-014** [権限] 権限は最小権限で次のとおり固定: member = {作成, 閲覧, 自分の編集}／pl = member + {レビュー, 分析閲覧}／peer_reviewer = member + {レビュー}／sponsor = member + {レビュー, 分析閲覧}／admin = {監査閲覧}のみ。 — `app/dfi/domain/governance.py:36-48`
- **DFI-015** [権限] 管理者は監査証跡のみ閲覧でき、判断リクエスト本体・出典・タスク・履歴を閲覧できてはならない。 — `app/dfi/domain/governance.py:41,47`
- **DFI-016** [権限] 「操作してよい」ことは「見てよい」ことを意味しない。見えるリクエストはデータに基づき service 層が決定する。 — `app/dfi/domain/governance.py:3-5`, `app/dfi/application/service.py:1-6`
- **DFI-017** [エラー処理] 役割の権限不足は 403 `DFI_FORBIDDEN`（"This role is not allowed to perform this action."）で返さなければならない。 — `app/api/routes/dfi.py:143-148,165-168`

### 権限マトリクス（DFI アクション × 役割）

| アクション | member | pl | peer_reviewer | sponsor | admin |
|---|---|---|---|---|---|
| create_request | ○ | ○ | ○ | ○ | × |
| view_request | ○ | ○ | ○ | ○ | × |
| edit_own_request | ○ | ○ | ○ | ○ | × |
| review_request | × | ○ | ○ | ○ | × |
| view_analysis | × | ○ | × | ○ | × |
| view_audit | × | × | × | × | ○ |

### エンドポイント × 必要アクション

| メソッド パス | 必要アクション | 追加条件 |
|---|---|---|
| POST /dfi/requests | create_request | 添付出典を自分の役割が読める |
| GET /dfi/requests | view_request | 見えるものだけ（1.8） |
| GET /dfi/requests/{id} | view_request | 見える請求のみ（無ければ404） |
| GET /dfi/requests/{id}/history | view_request | 同上 |
| POST …/submit, /withdraw, /cancel, /resubmit | edit_own_request | 起票者本人のみ |
| POST …/request-info, /record-agreement, /record-decline | review_request | レビュー権限判定（1.6） |
| POST …/escalate | view_request | 見える請求のみ |
| GET /dfi/tasks, /dfi/sources | view_request | — |
| GET /dfi/analytics | view_analysis | 分析フラグ ON |
| GET /dfi/audit | view_audit | limit 1..200（既定100） |

## 1.3 入力モデルと値制約

- **DFI-018** [データ] 全 DFI モデルは frozen・未知フィールド禁止（`extra=forbid`）で、API 上は camelCase エイリアスを用い、snake_case 名でも受け付ける。 — `app/dfi/domain/base.py:10-18`
- **DFI-019** [データ] `Identifier` は前後空白除去後 1〜64 文字、`Text` は前後空白除去後 1〜500 文字でなければならない。 — `app/dfi/domain/base.py:6-7`
- **DFI-020** [データ] 判断リクエストは `request_id, project_ref, task_ref(任意), requester_ref, question, decision_type, risk_flags, options, source_refs, due_at(タイムゾーン付き必須), revision(>=1, 既定1), status(既定draft), classification(任意), review_note(任意)` を持つ。`data_class` は `"synthetic"`、`mode` は `"shadow"` のリテラル固定。 — `app/dfi/domain/request.py:22-42`
- **DFI-021** [データ] `options`（選択肢）は最大5件・重複不可、`source_refs` は最大10件・重複不可でなければならない。違反は 422。 — `app/dfi/domain/request.py:11-19`, `tests/dfi/test_api.py:343`
- **DFI-022** [データ] `risk_flags` は `contract / budget / personnel / personal_data / security` のいずれかの列でなければならない。 — `app/dfi/domain/enums.py:39-46`
- **DFI-023** [データ] 新規作成入力 `NewJudgment` は `project_ref, task_ref?, question, decision_type, risk_flags, options, source_refs, due_at` のみを受け付ける（requester_ref・status・id は入力できない）。 — `app/dfi/application/views.py:14-22`
- **DFI-024** [機能] 作成時、`request_id` は `jdg-` + UUID16進先頭12桁で採番し、`requester_ref` は呼び出し者の actor id、status は `draft` で保存する。作成は履歴イベントを生成しない。 — `app/dfi/application/service.py:77,212-228`
- **DFI-025** [データ] 再提出入力 `RevisionContent` は `question, decision_type, risk_flags, options, source_refs, due_at` のみ。 — `app/dfi/domain/request.py:52-60`
- **DFI-026** [データ] レビュー系ボディ: 情報要求 `{reason: Text}`、合意記録 `{expectedRevision: int}`、辞退記録 `{expectedRevision: int, reason: Text}`、エスカレーション `{reason: "due_date_passed" | "authority_not_found"}`。 — `app/dfi/application/views.py:25-42`
- **DFI-027** [データ] 判断レベルは `l1`（承認済みポリシー内の自己完結）, `l2`（ピアレビュー）, `l3`（リード判断）, `l4`（他所の正式承認。本ツールは案内のみ）。 — `app/dfi/domain/enums.py:4-10`
- **DFI-028** [データ] ステータスは `draft, pending_review, needs_information, escalation_requested, agreed_on_record, declined_on_record, withdrawn, cancelled` の8種。どれも正式承認ではなく「記録」である。 — `app/dfi/domain/enums.py:13-23`
- **DFI-029** [データ] 「未決（OPEN）」= {pending_review, needs_information, escalation_requested}、「レビュー可能（REVIEWABLE）」= {pending_review, escalation_requested}。 — `app/dfi/domain/enums.py:26-36`
- **DFI-030** [データ] 理由コードは `policy_undefined, policy_conflict, authority_not_found, due_date_passed, security_or_contract_gate, request_revised, actor_not_permitted, invalid_transition`。 — `app/dfi/domain/enums.py:54-62`
- **DFI-031** [制約・不変条件] レスポンスの `RequestView` には常に免責 "合成データ・Shadow Mode。これは判断の記録であり、正式な承認ではありません。" を付けなければならない。 — `app/dfi/application/views.py:11,45-55`

## 1.4 分類（ポリシー）

- **DFI-032** [機能] 提出時（および再提出時）、判断種別 `decision_type` とリスクフラグからポリシーに基づき分類（Classification）を求め、リクエストに記録しなければならない。分類は人が確認するための「候補」である。 — `app/dfi/domain/policy.py:1-5,71-114`
- **DFI-033** [制約・不変条件] `risk_flags` が1つでもあれば、ルールに関わらず `classified / proposed_level=l4 / policy_rule_id=formal_gate_rule_id / reason=security_or_contract_gate` とし、owner_role は持たない（より厳しい方が勝つ）。 — `app/dfi/domain/policy.py:78-86`
- **DFI-034** [機能] リスクフラグがなく、`decision_type` が一致し有効期間内のルールが1件もない場合、`needs_policy_review` / `policy_undefined` としなければならない（最低レベルとみなしてはならない）。 — `app/dfi/domain/policy.py:88-96`
- **DFI-035** [機能] 一致ルールが複数あり `(level, owner_role, escalation_owner_role)` の組が2種類以上ある場合は `needs_policy_review` / `policy_conflict`。組が同一なら競合ではなく、`rule_id` 昇順で先頭のルールを採用する。 — `app/dfi/domain/policy.py:88-114`
- **DFI-036** [機能] 採用ルールがある場合、分類は `classified` で `proposed_level, policy_rule_id, owner_role, escalation_owner_role, unresolved_conditions(=ルールの confirm_conditions)` を持ち、`review_required` は level が l1 以外のとき true。 — `app/dfi/domain/policy.py:104-114`
- **DFI-037** [データ] ルールの有効性は `valid_from <= 判定日 <= valid_until(あれば)`。判定日は提出/再提出時刻のUTC日付。 — `app/dfi/domain/policy.py:36-41`, `app/dfi/domain/flow.py:83-85`
- **DFI-038** [制約・不変条件] ポリシールールは、`valid_until < valid_from` 不可／l4 は owner_role を持てない／l1〜l3 は owner_role 必須。 — `app/dfi/domain/policy.py:26-34`
- **DFI-039** [制約・不変条件] ポリシーセット内で `rule_id` は一意、かつ正式ゲートルール id は通常ルールと重複してはならない。 — `app/dfi/domain/policy.py:49-56`
- **DFI-040** [データ] 合成ポリシー `dfi-policy-v1`（2026-01-01〜）: `internal_doc_structure`=L1(owner `requester`), `peer_design_review`=L2(owner `peer_reviewer`), `verification_scope_change`=L3(owner `pl`, escalation `sponsor`, 確認条件「利用条件を確認すること」), `priority_change`=L3(owner `pl`, escalation なし)。正式ゲート rule id は `synthetic-gate-l4`。 — `app/dfi/domain/fixtures.py:11-48`
- **DFI-041** [制約・不変条件] 同じ入力・同じ日付の分類結果は常に同じでなければならない（時刻は引数、純関数、ルール順は rule_id 昇順）。 — `app/dfi/domain/policy.py:88-91`, `app/dfi/domain/flow.py:3`

## 1.5 状態遷移

- **DFI-042** [制約・不変条件] 状態遷移は次の表のみ許可され、それ以外は `invalid_transition` でなければならない。
  draft→(submit)→pending_review／draft→(cancel)→cancelled／pending_review→(request_information)→needs_information／pending_review→(escalate)→escalation_requested／pending_review→(record_agreement)→agreed_on_record／pending_review→(record_decline)→declined_on_record／pending_review→(withdraw)→withdrawn／needs_information→(resubmit)→pending_review／needs_information→(withdraw)→withdrawn／escalation_requested→(request_information)→needs_information／escalation_requested→(record_agreement)→agreed_on_record／escalation_requested→(record_decline)→declined_on_record／escalation_requested→(withdraw)→withdrawn。 — `app/dfi/domain/flow.py:29-43,95-101`
- **DFI-043** [制約・不変条件] agreed_on_record, declined_on_record, withdrawn, cancelled からの遷移はない（終端）。 — `app/dfi/domain/flow.py:29-43`
- **DFI-044** [制約・不変条件] 期限（`due_at`）超過は状態を変えてはならない。「期限超過」は `status ∈ OPEN かつ 現在時刻 > due_at` から都度導出し、保存せず、ステータスにもしない。 — `app/dfi/domain/flow.py:1-4,72-75`
- **DFI-045** [制約・不変条件] 時刻引数はタイムゾーン付きでなければならない（なければ `ValueError`）。 — `app/dfi/domain/flow.py:78-80`
- **DFI-046** [機能] 各遷移はリクエスト（新ステータス）と1件の `JudgmentEvent` を生成する。イベントは `event_type, old_status, new_status, actor_ref, revision, policy_version(分類があれば), reason_code, occurred_at, delegation_id` のみ（構造化項目のみ）。 — `app/dfi/domain/flow.py:52-64,104-132`
- **DFI-047** [プライバシー] イベントに質問文・理由テキスト・作業名・委任の根拠(basis)を含めてはならない。 — `app/dfi/domain/flow.py:52-53`, `app/dfi/domain/delegation.py:24`
- **DFI-048** [機能] `event_type` は `submit, request_information, resubmit, escalate, record_agreement, record_decline, withdraw, cancel`。 — `app/dfi/domain/enums.py:65-73`

## 1.6 起票者の操作（提出・取下・キャンセル・再提出）

- **DFI-049** [権限] 提出・取下げ・キャンセル・再提出は起票者本人（`actor_ref == requester_ref`）のみ可能で、他者は 403 `DFI_ACTOR_NOT_PERMITTED`。 — `app/dfi/domain/flow.py:135-137,158`
- **DFI-050** [機能] 提出（draft→pending_review）は分類を計算して保存し、イベントの reason_code は付けない。 — `app/dfi/domain/flow.py:224-236`
- **DFI-051** [機能] キャンセルは draft のみ、取下げは pending_review / needs_information / escalation_requested のみ可能。 — `app/dfi/domain/flow.py:29-43,239-246`
- **DFI-052** [機能] 再提出は needs_information のみ可能で、question/decision_type/risk_flags/options/source_refs/due_at を差し替え、`revision` を +1、分類を再計算し、`review_note` を消去し、status を pending_review にし、イベントの reason_code を `request_revised` にする。以前のリビジョンに対する判断は引き継がない。 — `app/dfi/domain/flow.py:266-300`
- **DFI-053** [機能] 再提出時、`project_ref`、`task_ref`、`requester_ref`、`request_id` は変更されない。 — `app/dfi/domain/flow.py:289-298`

## 1.7 レビュー（情報要求・合意記録・辞退記録）

- **DFI-054** [権限] レビュー行為は `review_request` 権限（pl / peer_reviewer / sponsor）を持つ役割のみが行え、それ以外は 403 `DFI_FORBIDDEN`。 — `app/dfi/application/service.py:150-152`, `app/dfi/domain/governance.py:42-48`
- **DFI-055** [権限] レビュー可否は、(a) 分類が `classified` かつ l4 でなく owner_role がある、(b) レビュー者が起票者ではない、(c) レビュー者の役割が owner_role（ステータスが escalation_requested かつ escalation_owner_role があればそれも）に含まれる、または有効な委任がある、の全てを満たすときのみ。 — `app/dfi/domain/flow.py:140-166,195-211`
- **DFI-056** [制約・不変条件] 分類が `needs_policy_review` のとき、誰もレビューしてはならない。エラーは分類の最初の reason_code（`policy_undefined` / `policy_conflict`）で 409。 — `app/dfi/domain/flow.py:147-150`
- **DFI-057** [制約・不変条件] 分類が l4（正式ルート）のとき、本ツール上でレビュー・記録してはならない。エラーは `security_or_contract_gate`（409）で、「正式承認ルートが必要で、ここには記録されない」旨を返す。 — `app/dfi/domain/flow.py:151-155`
- **DFI-058** [制約・不変条件] 起票者は自分のリクエストをレビューしてはならない（403 `DFI_ACTOR_NOT_PERMITTED`、状態競合の 409 ではない）。 — `app/dfi/domain/flow.py:156-159`, `tests/dfi/test_api.py:276`
- **DFI-059** [制約・不変条件] 分類が無い（未提出）リクエストのレビューは `invalid_transition`。 — `app/dfi/domain/flow.py:144-146`
- **DFI-060** [機能] 情報要求（`request-info`）は pending_review / escalation_requested から可能で、理由必須。理由（trim）は `review_note` に保存され起票者に表示されるが、イベントには保存されない。status は needs_information。 — `app/dfi/domain/flow.py:249-263`
- **DFI-061** [機能] 合意記録（`record-agreement`）は status が pending_review / escalation_requested のとき可能で、`expected_revision` が現在の revision と一致しなければ 409 `request_revised`（「見た後に変更された。見直すこと」）。成功時 status は agreed_on_record。 — `app/dfi/domain/flow.py:326-359`
- **DFI-062** [機能] 辞退記録（`record-decline`）は合意記録と同条件に加え理由必須。理由（trim）は `review_note` に保存され起票者に表示されるが、イベントには保存されない。status は declined_on_record。 — `app/dfi/domain/flow.py:362-379`
- **DFI-063** [エラー処理] 理由が空/空白のみ、または trim 後 500 文字超は `invalid_transition`（409）。 — `app/dfi/domain/flow.py:88-92`
- **DFI-064** [制約・不変条件] 判定順序: 合意/辞退は「ステータス→リビジョン一致→権限」、情報要求は「理由→遷移可否→権限」の順に検査する。 — `app/dfi/domain/flow.py:253-255,335-343`
- **DFI-065** [制約・不変条件] 合意/辞退は「正式な承認」ではなく、名前のある人が行った記録でなければならない。ツールは通知・承認・他システム書込みを行ってはならない。 — `app/dfi/domain/enums.py:14`, `app/api/routes/dfi.py:1-5`

## 1.8 エスカレーション

- **DFI-066** [機能] エスカレーションは理由 `due_date_passed` または `authority_not_found` のいずれかを必須とし、pending_review から escalation_requested にする。 — `app/dfi/domain/flow.py:303-323`, `app/dfi/application/views.py:38`
- **DFI-067** [制約・不変条件] 分類が無い／`classified` でない／`escalation_owner_role` が登録されていない場合、エスカレーションは 409 `authority_not_found`（保留のまま）。登録された次の担当のみが対象であり、推測してはならない。 — `app/dfi/domain/flow.py:310-320`
- **DFI-068** [制約・不変条件] 理由 `due_date_passed` は、現在時刻が `due_at` を過ぎていない場合 `invalid_transition`（「期限が過ぎていない」）。`authority_not_found` には期限検査はない。 — `app/dfi/domain/flow.py:321-322`
- **DFI-069** [権限] エスカレーションは `view_request` 権限と該当リクエストの可視性があれば依頼者・レビュー側のどちらでも要求できる（記録できるのは登録済み次担当のみ）。 — `app/dfi/application/service.py:290-296`
- **DFI-070** [機能] エスカレーション後は、owner_role に加え escalation_owner_role の役割もレビュー可能となり、可視となる。 — `app/dfi/domain/flow.py:205-211`

## 1.9 委任（Delegation）

- **DFI-071** [データ] 委任は `delegation_id, delegator_role, delegate_ref, project_ref, max_level(l1〜l3), valid_from, valid_until, basis, revoked(既定false)` を持つ。 — `app/dfi/domain/delegation.py:16-25`
- **DFI-072** [制約・不変条件] 委任の `max_level` に l4 を指定してはならない。`valid_until` は `valid_from` より後でなければならない。 — `app/dfi/domain/delegation.py:27-40`
- **DFI-073** [制約・不変条件] 委任は、次の全てを満たすときのみ適用される: 取消されていない／`delegate_ref` がレビュー者本人／レビュー者≠起票者／`project_ref` が一致／`delegator_role` がそのリクエストの reviewing_roles に含まれる／分類レベルが l1〜l3 で `max_level` 以下／`valid_from <= now < valid_until`。一つでも欠ければ適用しない。 — `app/dfi/domain/delegation.py:43-64`
- **DFI-074** [権限] 委任は権限の追加（スコープ）に過ぎず、`review_request` 権限のない役割（member/admin）は委任を利用できない。上位者・同僚であることは委任にならない。 — `app/dfi/application/service.py:96-100`, `app/dfi/domain/delegation.py:3-6`
- **DFI-075** [機能] 委任のもとでレビューした場合、イベントに `delegation_id`（id のみ）が記録されなければならない。ビューには、自分の役割がオーナーでない場合に限り `via_delegation` が付く。 — `app/dfi/domain/flow.py:256-263,343-351`, `app/dfi/application/service.py:132-136`
- **DFI-076** [データ] 合成委任 `del-demo-1`: delegator_role=`pl`, delegate=`demo-peer-reviewer`, project=`project-demo-a`, max_level=l3, 有効期間 2026-11-01〜2030-12-31 UTC。 — `app/dfi/domain/fixtures.py:89-100`
- **DFI-077** [非機能] 委任の有効性はレビューの瞬間に再確認されなければならない（失効・取消は即時に効く）。 — `app/dfi/domain/request.py:48`, `app/dfi/application/service.py:96-107`

## 1.10 可視性

- **DFI-078** [権限] ある actor がリクエストを見られるのは、(a) 自分が起票者、または (b) status が OPEN かつ（自分の役割が reviewing_roles に含まれる、または利用可能な委任がある）場合のみ。レビュー者は draft・終端状態（agreed/declined/withdrawn/cancelled）を見られない。 — `app/dfi/application/service.py:109-117`
- **DFI-079** [制約・不変条件] 不存在と不可視は区別せず、404 `DFI_REQUEST_NOT_FOUND`（"The judgment request was not found."）で返さなければならない。不可視の試行は監査に denied/`not_visible` で記録する。 — `app/dfi/application/service.py:139-144`, `app/dfi/application/access.py:68-72`, `app/api/routes/dfi.py:151-154`
- **DFI-080** [機能] 一覧（inbox）は見えるリクエストのみを `(due_at, request_id)` 昇順で返す。 — `app/dfi/application/service.py:165-171`
- **DFI-081** [機能] 各 `RequestView` は `overdue`（導出）、`is_mine`、`can_review`（現在そのレビュー者がレビュー可能か）、閲覧者が読める `sources`、`via_delegation`、`disclaimer` を含む。 — `app/dfi/application/service.py:123-137`, `app/dfi/application/views.py:45-55`
- **DFI-082** [機能] 履歴 `GET …/history` は見えるリクエストのイベントを `(occurred_at, event_id)` 昇順で返す。 — `app/dfi/application/service.py:173-176`, `app/infrastructure/persistence/dfi.py:57-63`

## 1.11 出典（Sources）

- **DFI-083** [データ] リクエストは出典の不透明 id のみ保持し、タイトル・存在・件数は表示のたびにカタログと閲覧者の役割から決める。出典は `source_id, title, readers(役割), revoked` を持つ。 — `app/dfi/domain/sources.py:1-8,19-23`
- **DFI-084** [権限] 閲覧者が読める出典 = 取消されておらず、`readers` に閲覧者の役割を含むもの。読めない出典は id・タイトル・件数ともにレスポンスから除外する（`request.source_refs` も読めるものだけに絞る）。 — `app/dfi/domain/sources.py:34-39,60-65`, `app/dfi/application/service.py:123-137`
- **DFI-085** [制約・不変条件] 作成・再提出時、添付する全出典が自分の役割で読めなければならない。「存在しない」と「読めない」は同一の 422 `DFI_SOURCE_NOT_AVAILABLE`（"A source is not available to you."）で返す。 — `app/dfi/domain/sources.py:12-16,68-70`, `app/api/routes/dfi.py:173-178`
- **DFI-086** [機能] `GET /dfi/sources` は呼び出し役割が読める出典（id・タイトル）の一覧を返す。出典の取消・読者除外は即時に反映される。 — `app/dfi/application/service.py:208-210`, `app/dfi/domain/sources.py:41-57`
- **DFI-087** [データ] 合成出典: `src-demo-procedure`（読者 member/pl/peer_reviewer/sponsor）、`src-demo-risk-memo`（pl, sponsor）、`src-demo-sponsor-note`（sponsor）。 — `app/dfi/domain/fixtures.py:51-67`

## 1.12 作業継続（タスク）

- **DFI-088** [機能] `GET /dfi/tasks[?project_ref=]` は、各タスクについて継続状態 `continuation` と `blocked` を返す。`project_ref` 指定で絞り込める。読み取り専用。 — `app/dfi/application/service.py:180-199`, `app/api/routes/dfi.py:197-200`
- **DFI-089** [制約・不変条件] 継続判定: `work_kind` 未設定 → `unknown_dependency`／当該タスクに紐づく未決リクエスト（task_ref & project_ref 一致 かつ status ∈ OPEN）が無い → `no_pending_judgment`／`preparation` かつ未決あり → `safe_preparation`／`dependent` かつ未決あり → `waits_for_judgment`。安全性を推測してはならない。 — `app/dfi/domain/work.py:1-5,47-55`
- **DFI-090** [制約・不変条件] `blocked` は `waits_for_judgment` または `unknown_dependency` のとき true。 — `app/dfi/domain/work.py:29`, `app/dfi/application/service.py:195`
- **DFI-091** [制約・不変条件] 継続判定は閲覧者の可視性に影響されず全リクエストから決める。`pending_request_id` は閲覧者がそのリクエストを見られるときのみ返す。 — `app/dfi/domain/work.py:48`, `app/dfi/application/service.py:183-197`
- **DFI-092** [データ] 合成タスク: task-01（preparation）, task-02（dependent）, task-03（work_kind 未設定）。いずれも project-demo-a。 — `app/dfi/domain/fixtures.py:71-85`

## 1.13 分析（プロセスレベル）

- **DFI-093** [権限] 分析は pl と sponsor のみ閲覧でき、他役割は 403。 — `app/dfi/application/service.py:201-203`, `app/dfi/domain/governance.py:44,46`
- **DFI-094** [制約・不変条件] 分析の次元は判断種別（decision_type）のみ。人・役割・レビュー者を出力に含めてはならず、個人のランキング・所要時間比較ができてはならない。 — `app/dfi/domain/analytics.py:1-6`
- **DFI-095** [機能] 集計対象は提出済み（open + recorded + withdrawn）のみで、draft と cancelled は判断として数えない。セルは `decision_type` 昇順。 — `app/dfi/domain/analytics.py:20-25,81-87`
- **DFI-096** [機能] 各セルは `submitted, open, recorded(agreed+declined), withdrawn, overdue(openのうち期限超過), escalated(ESCALATEイベントを持つ件数), median_hours_to_record` を持つ。 — `app/dfi/domain/analytics.py:32-42,89-123`
- **DFI-097** [機能] `median_hours_to_record` = 各 recorded リクエストの「最初の submit イベント→最初の record_agreement/record_decline イベント」の時間（時）の中央値、小数2桁丸め。開始・終了が揃わない、または終了が開始より前のものは除外し、該当が無ければ null。 — `app/dfi/domain/analytics.py:52-65,104-122`
- **DFI-098** [プライバシー] 少数セル抑制: 最小セルサイズ `min_cell` が設定されている場合、`(submitted, open, recorded, withdrawn)` のいずれかが「0 でなく `min_cell` 未満」のとき、セル全体を `suppressed=true`（全数値 null）にしなければならない（一部だけ隠すと残りから逆算できるため）。 — `app/dfi/domain/analytics.py:68-69,92-97`
- **DFI-099** [プライバシー] 非抑制セルでも、`overdue`/`escalated` が 0 でなく `min_cell` 未満なら null、`median_hours_to_record` は元件数 < `min_cell` なら null。null は「非表示」であり 0 ではない（表示される 0 は実際の 0）。 — `app/dfi/domain/analytics.py:36,115-120`
- **DFI-100** [制約・不変条件] `min_cell` は None または 2 以上でなければならない（2 未満は `ValueError`）。 — `app/dfi/domain/analytics.py:79-80`
- **DFI-101** [制約・不変条件] `min_cell` 未設定の間は全数値を表示し、`threshold_decided=false` と注意文「少数セルの閾値が未決定です（DR-29）。この表示は合成データ専用で、実データには使えません。」を `notice` に返す。設定済みなら `notice=null`。 — `app/dfi/domain/analytics.py:27-29,124-129`

## 1.14 監査

- **DFI-102** [プライバシー] 監査イベントは構造化コードのみで、人が書いた内容を保存してはならない。項目: `event_id, occurred_at, actor_role, actor_id, action, outcome(allowed|denied), target_id?, detail?`。`detail` は `^[A-Za-z0-9_:.\-]{1,80}$`。 — `app/dfi/domain/governance.py:16,60-75`
- **DFI-103** [機能] 権限が要求される呼び出しは、許可・拒否を問わず、まず監査に記録してから拒否判定しなければならない。ID は `dfi-audit-` + UUID16進。 — `app/dfi/application/access.py:34,57-66`
- **DFI-104** [機能] 役割上は可能だが当該対象が見えない場合は `denied` + detail `not_visible` で記録する。 — `app/dfi/application/access.py:68-72`
- **DFI-105** [機能] `GET /dfi/audit` は admin のみ可、新しい順（`occurred_at` 降順、同値は `event_id` 降順）で `limit`（1〜200、既定100）件を返す。範囲外は検証エラー。 — `app/api/routes/dfi.py:269-275`, `app/infrastructure/persistence/dfi.py:81-87`
- **DFI-106** [機能] 監査の `detail` として、レビュー系は `request_information / record_agreement / record_decline`、他は `inbox / tasks / sources / analytics / history / escalate / audit` が記録される。 — `app/dfi/application/service.py:150-151,166,174,182,203,209,292`

## 1.15 エラー応答・API

- **DFI-107** [API] エンドポイント: `POST /dfi/requests`（201）, `GET /dfi/requests`, `GET /dfi/requests/{id}`, `GET …/history`, `POST …/submit|withdraw|cancel|resubmit|request-info|record-agreement|record-decline|escalate`, `GET /dfi/tasks`, `GET /dfi/sources`, `GET /dfi/audit`, `GET /dfi/analytics`（分析フラグ時のみ）。プレフィックスは `/api/v1`。 — `app/api/routes/dfi.py:185-281`, `app/main.py:205-208`
- **DFI-108** [エラー処理] FlowError は、理由コード `actor_not_permitted` のとき 403、それ以外は 409 とし、コードは `DFI_<REASON_CODE_NAME>`（例 `DFI_INVALID_TRANSITION`, `DFI_REQUEST_REVISED`, `DFI_POLICY_UNDEFINED`, `DFI_SECURITY_OR_CONTRACT_GATE`, `DFI_AUTHORITY_NOT_FOUND`）、メッセージは最大200文字。 — `app/api/routes/dfi.py:157-159`
- **DFI-109** [エラー処理] その他の `ValueError` は 422 `DFI_INVALID_REQUEST`（メッセージ最大200文字）。 — `app/api/routes/dfi.py:179-182`
- **DFI-110** [制約・不変条件] 拒否応答は「権限なし／存在しない／この状態では不可」のコード以上の情報を含めてはならない。 — `app/api/routes/dfi.py:162-164`, `tests/dfi/test_api.py:232`
- **DFI-111** [プライバシー] レスポンスにスコア・ランク・関係性に関する語彙を含めてはならない。 — `tests/dfi/test_api.py:255`, `tests/dfi/test_schema_forbidden_fields.py:15-33`

## 1.16 永続化

- **DFI-112** [データ] 判断リクエストは `dfi_requests`（request_id, requester_ref, status, updated_at, payload=JSON）に保存し、保存は `merge`（上書き）で行う。 — `app/infrastructure/persistence/dfi.py:17-35`
- **DFI-113** [データ] 履歴イベントは `dfi_events`（`dfi-ev-`+UUID, request_id, occurred_at, payload）に追記のみ。監査は `dfi_audit_events`（event_id, occurred_at, actor_id, payload）に追記のみ。 — `app/infrastructure/persistence/dfi.py:42-87`, `app/infrastructure/persistence/models.py:627-650`
- **DFI-114** [制約・不変条件] 遷移結果の保存順序は「リクエスト保存→イベント追記」で、それぞれ即コミットされる（1トランザクションではない）。 — `app/dfi/application/service.py:154-157`, `app/infrastructure/persistence/dfi.py:35,55`

## 1.17 境界・禁止事項

- **DFI-115** [制約・不変条件] `app/dfi` は標準ライブラリ・pydantic・`app.dfi` 自身以外を import してはならず、動的 import も禁止（TSTE/Network/DB 層から独立）。 — `tests/dfi/test_boundary.py:1-50`
- **DFI-116** [制約・不変条件] DFI のスキーマ（フィールド名・列挙値）に、保護属性（age, gender, nationality, health, family …）、人格・感情推定、人物スコア/順位/速度（rank, score, speed, responsiveness, latency …）、関係性指標（relationship, strength, centrality, influence …）、ツール自身による承認（approved/approval/approve）を含めてはならない。 — `tests/dfi/test_schema_forbidden_fields.py:15-33,50-70`
- **DFI-117** [制約・不変条件] 合成ポリシーは Accenture の実際の権限体系ではなく、実在の承認限度額ではない。データクラスは `synthetic` 固定。 — `app/dfi/domain/fixtures.py:1`, `app/dfi/domain/enums.py:5`, `app/dfi/domain/request.py:41`
- **DFI-118** [制約・不変条件] 判断リクエストはツール内で承認・通知・他システムへの書込みを行ってはならない。 — `app/api/routes/dfi.py:1-5`
- **DFI-119** [非機能] 時刻はすべて引数として注入可能（`clock`/`now`）で、ドメインは純粋・決定論的でなければならない。 — `app/dfi/domain/flow.py:3`, `app/dfi/application/service.py:76-77`

---

# Part 2. TCI（Team Context Intelligence）

## 2.1 有効化・認証

- **TCI-001** [制約・不変条件] TCI ルータは環境変数 `NETWORK_COMPASS_TCI` が `1/true/yes/on` のときだけ `/api/v1/tci/*` に登録されなければならない。OFF の場合ルートは存在せず（404）、他の機能には影響しない。既定 OFF。 — `app/settings.py:99-100,183-184`, `app/main.py:209-210`, `tests/tci/test_api.py:61-90`
- **TCI-002** [API] デモ認証ではヘッダ `X-TCI-Role`（最大16文字、`member`/`admin`）と `X-TCI-Actor`（最大64文字、匿名化 actor id）で申告する。 — `app/api/routes/tci.py:34-48`
- **TCI-003** [権限] 認証モードは `NETWORK_COMPASS_TCI_AUTH`（`demo`/`oidc`）で決まり、未設定の場合、非本番は demo、本番は「未構成」。 — `app/auth/modes.py:58-62`, `app/settings.py:106,187`
- **TCI-004** [エラー処理] 認証モードが未構成の場合は 401 `TCI_AUTH_NOT_CONFIGURED`（"TCI authentication is not configured for this environment."）。 — `app/api/routes/tci.py:52-58`
- **TCI-005** [エラー処理] デモモードで role または actor ヘッダが欠ける場合は 401 `TCI_IDENTITY_REQUIRED`（"A role and an actor id are required."）。役割は仮定しない。 — `app/api/routes/tci.py:69-74`
- **TCI-006** [エラー処理] デモモードで role が `member`/`admin` 以外、または actor id が `^[A-Za-z0-9_.:@\-]{1,64}$` 外なら 400 `TCI_ROLE_INVALID`。 — `app/api/routes/tci.py:75-80`, `app/tci/domain/governance.py:15,19-21`
- **TCI-007** [権限] `oidc` モードでは actor id は検証済み ID の subject のみ、役割は `NETWORK_COMPASS_TCI_ROLE_MAP` で IdP グループから付与された範囲内でのみ選べる。エラー: 401 `TCI_AUTH_NOT_CONFIGURED`（認証器なし）／401 `AUTHENTICATION_REQUIRED`／403 `TCI_ROLE_NOT_GRANTED`／400 `TCI_ROLE_REQUIRED`／付与役割が TciRole でない場合 403 `TCI_ROLE_NOT_GRANTED`。 — `app/api/routes/tci.py:59-68`, `app/api/auth_gate.py:17-52`
- **TCI-008** [制約・不変条件] 本番で `TCI_AUTH=demo` は設定不可、本番で oidc かつ検証器なしは起動不可。 — `app/settings.py:127-131`, `app/main.py:78-90`

## 2.2 ロールと権限

- **TCI-009** [権限] 役割は `member`、`admin` の2種。アクションは `view_projects, view_brief, view_recommendations, view_explanation, submit_feedback, view_feedback, view_settings, edit_settings, view_audit`。 — `app/tci/domain/governance.py:19-33`
- **TCI-010** [権限] member は `view_audit` 以外の全アクション、admin は `view_audit` のみ。管理者は証跡以外（案件・ブリーフ・推薦・フィードバック・設定）を見られてはならない。 — `app/tci/domain/governance.py:4-6,36-52`
- **TCI-011** [権限] 「尋ねてよい」ことは「見てよい」ことではない。member が見られる範囲は、自分が所属する案件のデータから決まる。 — `app/tci/domain/governance.py:3-5`
- **TCI-012** [エラー処理] 役割による拒否は 403 `TCI_FORBIDDEN`（"This role is not allowed to perform this action."）、データ上の不可視は 404 `TCI_NOT_FOUND`（"Nothing was found."）で返す。 — `app/api/routes/tci.py:103-112`

### 権限マトリクス（TCI アクション × 役割）

| アクション | member | admin |
|---|---|---|
| view_projects | ○ | × |
| view_brief | ○（所属案件のみ） | × |
| view_recommendations | ○（所属案件のみ） | × |
| view_explanation | ○（自分に表示される推薦のみ） | × |
| submit_feedback（付与・撤回・全撤回） | ○（自分に表示される推薦のみ／全撤回は自分の分のみ） | × |
| view_feedback | ○（所属案件・自分の分のみ） | × |
| view_settings / edit_settings | ○（自分の分のみ） | × |
| view_audit | × | ○ |

### 11 オペレーション × 役割

| # | メソッド パス | member | admin |
|---|---|---|---|
| 1 | GET /tci/me/projects | 200 | 403 TCI_FORBIDDEN |
| 2 | GET /tci/projects/{pid}/brief | 200 / 所属外・不存在は 404 | 403 |
| 3 | GET /tci/projects/{pid}/recommendations | 200 / 404 | 403 |
| 4 | GET /tci/recommendations/{rid}/explanation | 200 / 404 | 403 |
| 5 | GET /tci/projects/{pid}/feedback | 200 / 404 | 403 |
| 6 | PUT /tci/recommendations/{rid}/feedback | 200 / 404 | 403 |
| 7 | DELETE /tci/recommendations/{rid}/feedback | 204 / 404 | 403 |
| 8 | DELETE /tci/me/feedback | 204 | 403 |
| 9 | GET /tci/me/settings | 200 | 403 |
| 10 | PUT /tci/me/settings | 200 | 403 |
| 11 | GET /tci/audit | 403 | 200 |

## 2.3 データモデル（合成）

- **TCI-013** [データ] 全 TCI モデルは frozen・未知フィールド禁止・camelCase エイリアス。`Identifier` は trim 後 1〜64、`Text` は trim 後 1〜500 文字。 — `app/tci/domain/base.py:6-18`
- **TCI-014** [データ] 出典（Source）は `source_ref, project_id, title, version, updated_at, valid_until?, revoked`。出典が「使える」のは取消されておらず、かつ `valid_until` が無いか `valid_until >= as_of` のとき。 — `app/tci/domain/models.py:9-21`
- **TCI-015** [データ] 資産（Asset）は `asset_id, project_id, name, kind(document|template|agent), task_ids, skill_ids, reuse_rights, purposes, valid_until?, source_ref` を持ち、所有者（owner）はモデルに含まない。 — `app/tci/domain/models.py:73-84`, `app/tci/domain/enums.py:19-22`
- **TCI-016** [データ] 再利用権利 `reuse_rights` は `permitted / requires_approval / not_permitted / unknown`。目的 `purposes` は `team_context` のみ（TSTE の目的とは別物で代用不可）。 — `app/tci/domain/enums.py:4-16`
- **TCI-017** [制約・不変条件] 資産が表示対象になれるのは、`reuse_rights == permitted` かつ `purposes` に `team_context` を含み、かつ `valid_until` が無いか `>= as_of` のときのみ。「存在が見える」ことは「再利用可」とは別。 — `app/tci/domain/models.py:87-92`, `app/tci/domain/enums.py:5`
- **TCI-018** [データ] データセットは `policy_version, as_of, projects, roles, tasks, members, sources, assets` で、現在日時ではなく固定の `as_of` を基準日とする。合成データ: `policy_version="tci-policy-1"`, `as_of=2026-11-17`。 — `app/tci/domain/models.py:95-103`, `app/tci/domain/fixtures.py:22-23`
- **TCI-019** [データ] 案件（Project）は `goal/context/review_method` それぞれに対応する出典参照、`decisions(decision_id,text,source_ref)`、`must_read_refs` を持つ。メンバーは案件ごとの所属（`joined_on, role_ids, task_ids`）を持つ。タスクは `role_id, review_role_id?, skill_ids, source_ref` を持つ。 — `app/tci/domain/models.py:24-69`
- **TCI-020** [データ] 合成データ: 案件2件（project-demo-a / project-demo-b）、メンバー4名（member-demo-01〜04。01=A案件/task-a-1,3、02=A案件/task-a-2、03=A案件/task-a-4/参画2026-11-10、04=B案件）、資産10件（権利・用途・期限・出典取消のエッジケースを含む）。すべて架空。 — `app/tci/domain/fixtures.py:92-373`
- **TCI-021** [制約・不変条件] TCI は TSTE と実行時にデータを共有しない（スキル ID の綴りが一致する点のみ許容）。TCI のメンバー ID は TSTE の人物 ID と衝突せず、資産 ID も TSTE 資産と重ならない。 — `app/tci/domain/fixtures.py:1-4`, `tests/tci/test_tste_alignment.py:1-40`

## 2.4 案件一覧

- **TCI-022** [機能] `GET /tci/me/projects` は呼び出し者が所属する案件（`project_id`, `name`）を `project_id` 昇順で返す。未知の actor は空リスト（エラーにしない）。 — `app/tci/domain/context.py:76-88`
- **TCI-023** [機能] 応答は `data_class="synthetic"`, `mode="shadow"` と免責文「これは架空データです。実在の人物・案件・資料の評価ではありません。Shadow Mode: 画面に出すだけで、配置・評価・承認には使いません。」を含む。 — `app/tci/domain/views.py:8-9,19-23`

## 2.5 案件キャッチアップ（ブリーフ）

- **TCI-024** [制約・不変条件] 案件の閲覧可否は「所属の確認→使える出典/資産→文言と出典」の順で決める。所属外の案件・存在しない案件・未知 actor は区別なく同一応答（404 `TCI_NOT_FOUND`）とする。 — `app/tci/domain/context.py:1-7,64-73`, `app/tci/application/service.py:60-65`, `tests/tci/test_api.py:159`
- **TCI-025** [機能] ブリーフは固定順の5ブロック `goal_and_context`（目的・背景）, `my_assignments`（あなたの担当）, `decisions`（決まっていること）, `must_read`（必読資料）, `review_method`（レビューの方法）で構成される。 — `app/tci/domain/enums.py:25-32`, `app/tci/domain/context.py:38-44,147-168`
- **TCI-026** [制約・不変条件] 各項目は出典（`EvidenceRef`: source_ref, title, version, updated_at）を必ず持ち、使える出典のない文言は表示してはならない。出典は同一案件内・取消なし・期限内のものに限る。 — `app/tci/domain/context.py:91-110`, `app/tci/domain/views.py:26-36`
- **TCI-027** [機能] 表示項目が1つもないブロックは `unknown=true` とし、`note` に `情報未確認（<理由>）` を入れる（空欄を埋めない）。理由文: 目的背景「出典のある目的・背景がありません」／担当「担当の出典がありません」／決定「出典のある決定がありません」／必読「有効な必読資料がありません」／レビュー方法「出典のあるレビュー方法がありません」。`unknown_fields` は unknown ブロックの kind 一覧。 — `app/tci/domain/context.py:113-121,148-176`, `app/tci/domain/views.py:11`
- **TCI-028** [機能] 「あなたの担当」ブロックは、(1) 所属ロール（所属 `role_ids` の順）を `「<ロール名>: <責務>」`、(2) 担当タスク（所属 `task_ids` の順、同案件のもののみ）を `「担当タスク: <タイトル>」`＋レビュー担当ロールがあれば `（レビュー担当: <ロール名>）`、の順に並べ、各々のロール/タスクの出典が使えるものだけを含める。 — `app/tci/domain/context.py:124-141`
- **TCI-029** [機能] 「必読資料」ブロックは案件の `must_read_refs` の順に、使える出典のみを項目（テキスト=出典タイトル）として含める。「目的・背景」は目的→背景の順。「決まっていること」は案件の決定の記載順。 — `app/tci/domain/context.py:142-166`
- **TCI-030** [制約・不変条件] ブリーフに人のランキング・スコア付けを含めてはならず、順序はデータ（割当順→識別子）で固定する。 — `app/tci/domain/context.py:5-7`, `app/tci/domain/views.py:1`
- **TCI-031** [データ] `BriefView` は `project_id, project_name, blocks, unknown_fields, policy_version, as_of, access_scope="same_project_member", data_class, mode, disclaimer`、各項目は `access_scope="same_project_member"` を持つ。 — `app/tci/domain/views.py:10,33-57`
- **TCI-032** [制約・不変条件] 同じリクエストは常に同じ本文を返す（時計に依存せず `as_of` と固定データのみで決定）。 — `tests/tci/test_api.py:150`, `app/tci/domain/fixtures.py:22`

## 2.6 推薦（資産・必読資料）

- **TCI-033** [機能] 推薦は2種類: `knowledge`（再利用可能な資産）と `work`（案件オンボーディングの必読資料）。ItemKind は `knowledge`, `work`。 — `app/tci/domain/enums.py:35-37`, `app/tci/domain/context.py:199-270`
- **TCI-034** [機能] 推薦の理由コードは `KNOWLEDGE_REUSE`, `TASK_SKILL_RELEVANCE`, `PROJECT_ONBOARDING`。理由文: KNOWLEDGE_REUSE「担当タスク「{task}」で使える、再利用が承認済みの資料です。」／TASK_SKILL_RELEVANCE「担当タスク「{task}」に必要なスキルに関連します。」／PROJECT_ONBOARDING「案件に新しく参画したため、まず読む資料です。」 — `app/tci/domain/enums.py:40-45`, `app/tci/domain/context.py:46-50`
- **TCI-035** [機能] knowledge 推薦の候補は、`asset_id` 昇順に走査し、(a) 資産が表示対象（TCI-017）で案件が一致、(b) 資産の出典が同案件内で使える、(c) 自分の担当タスクとタスク ID で一致、またはスキル ID が交差、のいずれかを満たすものに限る。 — `app/tci/domain/context.py:187-216`
- **TCI-036** [機能] knowledge 推薦の理由コードは、タスク ID 一致なら `KNOWLEDGE_REUSE`、スキル交差なら `TASK_SKILL_RELEVANCE`（両方該当なら両方、この順）。理由文中のタスクは「ID 一致タスク、無ければスキル一致タスク」（担当タスク順で最初）で、理由文は各コード文を半角スペースで連結する。 — `app/tci/domain/context.py:206-232`
- **TCI-037** [機能] knowledge 推薦の並びは「担当タスクの割当順（採用タスクの添字）→`target_ref`（asset_id）昇順」。 — `app/tci/domain/context.py:239-240`
- **TCI-038** [機能] work 推薦は、`joined_on <= as_of <= joined_on + 30日`（`ONBOARDING_DAYS=30`、両端含む）の間だけ、案件の `must_read_refs`（使える出典のみ）から、`item_label="必読資料"`, `reuse_status=null`, 理由 `PROJECT_ONBOARDING`, `task_id/task_title=null` で生成する。 — `app/tci/domain/context.py:243-270`, `app/tci/domain/fixtures.py:24`
- **TCI-039** [機能] 全推薦の連結順は「work（オンボーディング）→knowledge」で、表示上限の適用前の全候補を `all_recommendations` が返す。 — `app/tci/domain/context.py:273-276`
- **TCI-040** [データ] 各推薦は `recommendation_id, item_kind, project_id, target_ref, title, item_label(資料/テンプレート/Agent/必読資料), reuse_status, reason_codes, reason_text, task_id, task_title, evidence, permission_scope="same_project_member", expires_at` を持つ。 — `app/tci/domain/views.py:60-74`, `app/tci/domain/context.py:52`
- **TCI-041** [データ] `expires_at` は、knowledge は資産と出典の `valid_until` のうち早い方（両方無ければ null）、work は出典の `valid_until`。 — `app/tci/domain/context.py:194-196,236,267`
- **TCI-042** [制約・不変条件] 推薦 ID は決定論的でなければならず、`"tci-rec-" + sha256("<policy_version>|<actor_id>|<project_id>|<target_ref>") の先頭16桁(hex)` とする。同じ actor・案件・対象・ポリシー版なら同じ ID。秘密ではない。 — `app/tci/domain/context.py:179-184`
- **TCI-043** [制約・不変条件] 権利が `requires_approval / not_permitted / unknown`、用途未設定、期限切れ、出典が取消/期限切れ/別案件、他案件の資産は推薦に含めてはならない。 — `app/tci/domain/models.py:87-92`, `app/tci/domain/context.py:187-191`, `app/tci/domain/fixtures.py:304-361`
- **TCI-044** [機能] `GET /tci/projects/{pid}/recommendations` は、候補をメンバー自身の「表示種別設定」（既定: knowledge と work の両方）で絞り、自分が `wrong_info` とマークした項目を `items` から除いて `hidden` に入れ、`items` は最大5件（`MAX_SHOWN=5`）に切り詰め、`has_more` は除外後件数が5を超えるとき true。 — `app/tci/application/service.py:92-112`, `app/tci/domain/context.py:36`
- **TCI-045** [プライバシー] `hidden` は呼び出し者本人がマークしたものだけで、他者のマークには影響せず、取り戻せる（フィードバック撤回で復帰）。`hidden` は5件上限の対象外。 — `app/tci/domain/views.py:83-84`, `app/tci/application/service.py:100-104`
- **TCI-046** [データ] `RecommendationList` は `project_id, items, has_more, hidden, policy_version, as_of, data_class, mode, disclaimer`。 — `app/tci/domain/views.py:77-87`
- **TCI-047** [制約・不変条件] 推薦は人のスコア・ランクを含まず、「誰が／何を」でなく担当・出典に基づく決定論的ルールのみで生成する（不透明な ML ランキング禁止）。 — `app/tci/domain/views.py:1`, `app/tci/domain/context.py:5-7`, `tests/tci/test_schema_forbidden_fields.py:15-33`

## 2.7 推薦の説明（Explanation）

- **TCI-048** [機能] `GET /tci/recommendations/{rid}/explanation` は、呼び出し者の全所属案件の全推薦（表示種別設定・非表示の影響を受けない）の中から ID 一致するものについて説明を返す。他人の ID・不存在 ID は区別せず 404 `TCI_NOT_FOUND`。 — `app/tci/application/service.py:71-82,114-117`, `tests/tci/test_api.py:171`
- **TCI-049** [機能] `why` は固定5行: 「何が: <ラベル>「<タイトル>」」「なぜ: <理由文>」「誰に: あなた（この案件の参加者）に、あなたの担当から」「いつ: <as_of ISO> 時点」「どの情報に基づいて: <出典タイトル>（版 <version>）…（、区切り）」。 — `app/tci/domain/context.py:279-286`
- **TCI-050** [機能] `unknown_fields` は knowledge 推薦のとき「資料の中身が今の作業に合うかは、出典を開いて確認してください。」を含み、work 推薦では空。 — `app/tci/domain/context.py:287-292`
- **TCI-051** [データ] `Explanation` は `recommendation, why, unknown_fields, policy_version, as_of, data_class, mode, disclaimer`。 — `app/tci/domain/views.py:90-98`

## 2.8 フィードバック（反応）

- **TCI-052** [データ] フィードバックラベルは `useful`, `not_needed`, `wrong_info` の3種。 — `app/tci/domain/preferences.py:20-23`
- **TCI-053** [機能] `PUT /tci/recommendations/{rid}/feedback`（ボディ `{label}`）は、自分に表示される推薦に対してのみ、本人分として保存し、同じ項目への以前の反応を置き換える（upsert。`updated_at` 更新）。応答は `{recommendationId, label}`。 — `app/tci/application/service.py:119-126`, `app/infrastructure/persistence/tci.py:260-276`
- **TCI-054** [機能] `DELETE /tci/recommendations/{rid}/feedback` は 204 で、撤回対象が無くてもエラーにしない（冪等）。自分に表示されない推薦 ID は 404。 — `app/tci/application/service.py:128-134`, `app/api/routes/tci.py:173-182`, `app/infrastructure/persistence/tci.py:278-282`
- **TCI-055** [機能] `DELETE /tci/me/feedback` は呼び出し者本人の全フィードバックを削除し 204。項目 ID を指定しない。 — `app/tci/application/service.py:136-139`, `app/infrastructure/persistence/tci.py:284-288`
- **TCI-056** [機能] `GET /tci/projects/{pid}/feedback` は、その案件で本人に表示される推薦のうち本人が反応したものを `recommendation_id` 昇順で返す（`entries`, `data_class`）。所属外案件は 404。 — `app/tci/application/service.py:141-152`, `app/tci/domain/preferences.py:30-38`
- **TCI-057** [プライバシー] フィードバックは「作業情報に対する評価」であり人に対する評価ではない。本人のためだけに保存し、人ごとの合計・メンバー横断の一覧・他ロールによる閲覧手段を持ってはならない。 — `app/tci/domain/preferences.py:1-7`, `app/infrastructure/persistence/models.py:673-681`
- **TCI-058** [プライバシー] フィードバックの読み取りは常に `actor_id` を条件とし、他者の反応を返してはならない。 — `app/infrastructure/persistence/tci.py:307-318`
- **TCI-059** [データ] フィードバック記録 `tci_feedback`: 主キー `(actor_id[64], recommendation_id[64])`, `label[16]`, `updated_at`（タイムゾーン付き）。 — `app/infrastructure/persistence/models.py:673-681`
- **TCI-060** [制約・不変条件] 画面上の操作（クリック・閲覧・開封・既読 等）を本人に関する信号として保存してはならない。スキーマにこれらの語を含めてはならない。 — `tests/tci/test_schema_forbidden_fields.py:28-30`

## 2.9 表示種別設定（display-kind preferences）

- **TCI-061** [機能] `GET /tci/me/settings` は本人の `shownKinds` を返す。未設定時は既定（`knowledge` と `work` の両方）。 — `app/tci/application/service.py:67-69,154-156`, `app/tci/domain/preferences.py:41-53`
- **TCI-062** [機能] `PUT /tci/me/settings`（ボディ `{shownKinds: [...]}`）は本人の設定のみ保存し、保存後の設定を返す。他人を指名する手段はない。 — `app/tci/application/service.py:158-162`, `app/api/routes/tci.py:201-206`
- **TCI-063** [データ] `shownKinds` は正規化される: 重複を除き、`knowledge`→`work` の固定順に並べる。同じ選択は常に同じ形で保存される。 — `app/tci/domain/preferences.py:41-47,55-58`
- **TCI-064** [データ] 設定は本人の推薦リストの表示だけを変え、何も他所へ送らない。設定記録 `tci_preferences`: 主キー `actor_id[64]`, `shown_kinds[64]`（カンマ区切り）, `updated_at`。 — `app/tci/domain/preferences.py:5-7`, `app/infrastructure/persistence/models.py:684-691`, `app/infrastructure/persistence/tci.py:321-341`

## 2.10 保持期間・削除（retention）

- **TCI-065** [プライバシー] フィードバックは最終更新から `RETENTION_DAYS = 90` 日を超えたら削除対象（暫定値。Privacy の決定まで暫定）。 — `app/tci/domain/preferences.py:16-17`
- **TCI-066** [機能] 運用コマンド `python -m app.commands.tci_feedback_retention purge [--days N] [--commit --operator ID]` が `updated_at < now - N日` のフィードバックを削除する。`--days` 既定は 90、1 未満は終了コード 1（usage エラー）。 — `app/commands/tci_feedback_retention.py:30-52`
- **TCI-067** [制約・不変条件] 既定は dry run（削除せず件数のみ表示）で、`--commit` を付けたときだけ削除する。`--commit` には `--operator`（1〜64文字、英数字と `_.:@-`）が必須で、不足は終了コード 1。 — `app/commands/tci_feedback_retention.py:25,47-61`
- **TCI-068** [制約・不変条件] 削除は年齢のみで決め、誰が何について言ったかを読まず、件数のみを出力する。1回の `--commit` は1トランザクションで、失敗時はロールバックして終了コード 2 とする。削除件数 0 なら「nothing to delete.」。操作者 ID と件数をログに残す。 — `app/commands/tci_feedback_retention.py:5-8,62-76`, `app/infrastructure/persistence/tci.py:290-305`
- **TCI-069** [機能] 本人は期間に関わらず自分の全反応をいつでも削除できる（TCI-055）。 — `app/tci/application/service.py:136-139`

## 2.11 監査

- **TCI-070** [プライバシー] 監査イベントは構造化コードのみ（`event_id, occurred_at, actor_role, actor_id, action, outcome, target_id?, detail?`）で、人に見せた内容を保存してはならない。`detail` は `^[A-Za-z0-9_:.\-]{1,80}$`。 — `app/tci/domain/governance.py:16,64-79`
- **TCI-071** [機能] 各サービス呼び出しは、データを引く前に認可され監査（allowed/denied）に記録されなければならない。ID は `tci-audit-` + UUID16進。 — `app/tci/application/service.py:1`, `app/tci/application/access.py:34,57-66`
- **TCI-072** [機能] 役割は許可されるが対象が見えない場合（所属外案件、他人の推薦 ID）は `denied` + detail `not_visible` で記録する。 — `app/tci/application/access.py:68-72`, `app/tci/application/service.py:60-65,81`
- **TCI-073** [機能] 監査の `detail` として `feedback`（付与・参照）, `feedback_withdrawn`, `feedback_withdrawn_all`, `settings`, `audit` が記録される（他は null）。 — `app/tci/application/service.py:121-143,155,160`, `app/api/routes/tci.py:212`
- **TCI-074** [機能] `GET /tci/audit` は admin のみ、新しい順（`occurred_at` 降順、`event_id` 降順）で `limit`（1〜200、既定100）件を返す。 — `app/api/routes/tci.py:209-215`, `app/infrastructure/persistence/tci.py:247-253`
- **TCI-075** [データ] 監査記録 `tci_audit_events`: `event_id[80]` 主キー, `occurred_at`（索引）, `actor_id[64]`（索引）, `payload`(JSON)。 — `app/infrastructure/persistence/models.py:660-670`

## 2.12 エラー・API 全般・非機能

- **TCI-076** [API] エンドポイントは 2.2 の 11 オペレーション（プレフィックス `/api/v1/tci`）。PUT/DELETE を含む。 — `app/api/routes/tci.py:115-215`
- **TCI-077** [エラー処理] 不可視（不存在・所属外・他人の ID）は常に 404 `TCI_NOT_FOUND` で、どの案件が存在するかを応答から推測できてはならない。権限不足の 403 とは別。 — `app/api/routes/tci.py:1-7,111-112`, `tests/tci/test_api.py:159-211`
- **TCI-078** [プライバシー] どの応答も、メンバーが見てはならない資産・案件の名前を含んではならない。 — `tests/tci/test_api.py:189`
- **TCI-079** [制約・不変条件] 推薦説明・ブリーフ・推薦は、メンバーが所属しない案件のデータ（出典・資産・ロール・タスク）を使ってはならない（出典の `project_id` と資産の `project_id` を案件と照合する）。 — `app/tci/domain/context.py:91-96,187-191`
- **TCI-080** [制約・不変条件] `app/tci` は標準ライブラリ・pydantic・`app.tci` 以外を import してはならず、動的 import 禁止、`relationship_strength`, `two_hop`, `contact_history`, `social_memory` の語を含めてはならない。 — `tests/tci/test_boundary.py:1-80`
- **TCI-081** [制約・不変条件] TCI スキーマに、保護属性・人格/感情推定・人物スコア/順位/人気（rank, score, popularity, best, match …）・関係性指標・画面上の行動（click/viewed/opened/seen/unread）を表すフィールド名・列挙値を含めてはならない。 — `tests/tci/test_schema_forbidden_fields.py:13-30,50-70`
- **TCI-082** [非機能] 時刻（フィードバック/設定の `updated_at`）はサービスに注入でき、既定は現在 UTC。推薦・ブリーフの内容は時刻に依存しない。 — `app/tci/application/service.py:48,125,161`

---

# コードから読み取れない／曖昧な点

DFI
1. **L1 の owner_role**: 合成ポリシーの L1 ルールは `owner_role="requester"` だが、`DfiRole` に `requester` は存在しない。そのため L1（`internal_doc_structure`）は提出後 pending_review になっても、通常の役割ではレビュー者に一致しない（委任の `delegator_role` が `requester` の場合のみ可能）。`review_required=false` の意味（自己完結＝レビュー不要なのに pending_review に遷移する点）の意図は不明。 — `app/dfi/domain/fixtures.py:17-23`, `app/dfi/domain/policy.py:112`, `tests/dfi/test_delegation.py:157`
2. **終端後のレビュー者の可視性**: レビュー者は status が OPEN の間だけ見え、合意/辞退を記録した直後に自分の記録を参照できなくなる（見えるのは起票者のみ）。意図的か不明。 — `app/dfi/application/service.py:109-117`
3. **情報要求にリビジョン照合がない**: `request-info` は `expected_revision` を取らないが、合意/辞退は取る。非対称の理由は不明。 — `app/dfi/domain/flow.py:249-263`
4. **needs_information からのエスカレーション不可**、期限超過の needs_information にも `due_date_passed` エスカレーション不可（遷移表に無い）。仕様か漏れか不明。 — `app/dfi/domain/flow.py:29-43`
5. **合意/辞退後の `review_note`**: 合意記録は `review_note` を更新しない。直前の note の扱い（通常は再提出で消えるため null）は暗黙。 — `app/dfi/domain/flow.py:349`
6. **ID 長超過時の挙動**: パスの `request_id` が 64 文字超だと監査イベント（`target_id: Identifier`）の生成で検証エラーとなり、DFI は 422 `DFI_INVALID_REQUEST`、TCI は未捕捉で 500 の可能性。意図的な仕様か不明。 — `app/dfi/domain/governance.py:74`, `app/api/routes/dfi.py:179-182`, `app/api/routes/tci.py:115-215`
7. **FastAPI の本文検証エラー形式**（422）は `ApiError` ではなく FastAPI 既定になる可能性があり、コード体系（`DFI_*`）との整合は main.py 側に依存。
8. **リクエスト保存とイベント追記が別トランザクション**で、片方失敗時の整合性は未規定。 — `app/dfi/application/service.py:154-157`
9. **分析の最小セルサイズ**（DR-29）は Privacy/Data Owner の決定待ちで、本番値が未定。
10. **委任台帳の正本**（OQ-DFI-02）は未決定（合成のみ）。 — `app/dfi/domain/delegation.py:5`
11. **ポリシー競合の判定粒度**: `(level, owner, escalation)` が同一なら複数ルールが一致しても競合扱いしない（`confirm_conditions` の違いは無視され、rule_id 先頭のみ採用）。 — `app/dfi/domain/policy.py:97-114`
12. **分析閲覧は可視性に関係なく全リクエストを対象**に集計する（役割のみで制御）。 — `app/dfi/application/service.py:201-206`
13. **DFI の CORS**: `allow_methods` は GET/POST/OPTIONS のみ（TCI の PUT/DELETE は別オリジンからの直接呼び出し不可。フロントのプロキシ前提と思われるが不明）。 — `app/main.py:122-127`

TCI
14. **基準日 `as_of` の固定**: 推薦・期限判定・オンボーディング期間（30日）が現在日付ではなく固定 `2026-11-17` に基づく。本番で実データ化する際の基準日の取り方は未規定。 — `app/tci/domain/fixtures.py:22`
15. **`shownKinds` が空配列でも保存可能**（推薦が全く表示されない）。最小件数制約がない。コード上は検証なし。 — `app/tci/domain/preferences.py:55-58`
16. **保持期間は暫定 90 日**。Privacy 決定待ち。**監査証跡・設定記録には保持期間の定めも削除コマンドもない**。 — `app/tci/domain/preferences.py:16`
17. **説明/フィードバックは表示種別設定・非表示（wrong_info）を無視**して全所属案件の推薦に対して可能（設定で隠した種別にも反応できる）。意図か不明。 — `app/tci/application/service.py:71-82`
18. **フィードバック一覧は表示種別設定で絞らない**（推薦一覧とは異なる）。 — `app/tci/application/service.py:141-152`
19. **推薦の理由コード付与で `task` が「ID 一致優先」**となり、理由文のタスクと並び順のタスクは一致タスクのみ。複数タスクが一致する場合は最初の1件のみ。 — `app/tci/domain/context.py:206-218`
20. **ブリーフの `must_read` / `work` 推薦の `expires_at`** は出典の期限のみで、資産には期限がない。
21. **TCI の `view_settings`/`edit_settings` は actor が案件に未所属でも成功**する（未知 actor でも設定を保存できる）。 — `app/tci/application/service.py:154-162`
22. **IRA（効果測定）の比較群への推薦保留ゲート**は TCI のコードからは参照されていない（`measurement_gate` は TCI を import しない）。TCI 推薦が IRA ゲートの対象かは本領域のコードからは不明。 — `app/application/measurement_gate.py`（TCI 参照なし）
23. **フィードバックの 90 日基準は `updated_at`**（最終更新）で、再付与のたびに延長される。上限総保持期間は未規定。 — `app/infrastructure/persistence/tci.py:260-276,300-305`
