# ADR-013: TSTE を 6 案（S4 Opportunity・S5 Resilience・S6 Re:Align）・AssetRef・What-if 拡張へ広げる

**Status:** Accepted（2026-11-16 ユーザー承認。DR-01〜04 の推奨を確定）
**Date:** 2026-11-16
**Relates to:** ADR-011（TSTE の隔離）、ADR-012（決定論的探索）、ADR-004（Rule-based first）
**Partially supersedes (採択時):** ADR-011「5 案」、`tste-requirements-v1.md` §5.1（標準シナリオ 5 種）
**Source:** `Accenture_People_Reinvention_OS_Claude_Code_Integration_v3.0.md`（3.0-draft・未承認）§3、§3.5、§7.2、§8（PROS-FR-014/018/020/024/030）、`docs/people-reinvention/01_fit_gap_matrix.md`、`09_decision_required.md`（DR-01〜04）

## Context

現行の TSTE は S1〜S3（Delivery / Balanced / Growth）を生成する。S4・S5 は enum の予約のみで、人員固定の運営改善は各案に付く `OperatingImprovement`（Work Context の提案文）にとどまる。v3.0 は次を求める。

- 配置を変えない **S6（Re:Align First）** を、S1〜S5 と同じ比較単位・同じ画面で扱う。
- **仕事・人・AI/既存資産・支援・協働ルール**の組合せを比較単位にする（人だけでなく Agent / Asset も）。
- What-if を 10 種に拡張する（現行は 5 種）。

Asset / Agent は TSTE に存在せず（`app/tste/` に該当 0 件）、S4・S6 の中身が表現できない。一方で次は動かせない。

- **HC-T2（関係データ遮断）。** v3.0 は Network の経路を入力にするが、本 ADR は DR-01 の推奨（HC-T2 維持）に従い、Network 由来の入力を増やさない。
- **HC-T5（Shadow Mode）。** 書込み経路を作らない。
- **ADR-012。** 探索は決定論的な純 Python。LLM・OR-Tools は導入しない。

## Decision

### 1. 6 案にする（DR-02）

`ScenarioPurpose` に `REALIGN`（S6）を追加し、予約中の `OPPORTUNITY`（S4）・`RESILIENCE`（S5）を生成対象にする。**案は最大 6 つ。「同じ案を別名で水増ししない」（要件 §7.3）は維持する。**

### 2. S6 は「現行メンバー固定 + 介入の組合せ」を持つ案にする

- `proposal` は**現行チームと完全に同一**。人は 1 人も入れ替えない。`current_team` が無い場合は S6 を作らず、新しい理由コード `NO_BASELINE_TEAM` を `UnavailablePurpose` で返す。
- 人の代わりに `interventions` を持つ。各介入は `kind`・`owner_role`（人が担う役割）・`status`（`proposed` / `pending_acceptance` / `confirmed`）・`effort_hours_per_week` を持つ。

| `kind` | 内容 |
|---|---|
| `assign_reviewer` | レビュー担当の指定（承諾が要る） |
| `definition_of_done` | Role ごとの DoD |
| `decision_log` | 決定の記録ルール |
| `review_cadence` | レビュー頻度 |
| `sync_window` | 同期時間の固定 |
| `approved_agent` / `asset_reuse` | 承認済み Agent・Asset の利用（§4） |
| `mentor_review` | `SupportOffer` に基づく支援（承諾が要る） |

- **シナリオ ID に介入のダイジェストを含める。** 現行の ID は「Role→人」の組合せだけから決まり、同じ人員の案は 1 枚に統合される。S6 は人員が S1〜S5 のいずれかと一致しうるので、介入が違うのに統合されてしまう。S6 のみ、人員 + 介入で ID を決める。
- **効果は数値で出さない。** 各介入と案全体に `ExpectedEffect(metric, direction, confidence)` を付け、`direction ∈ {improve, neutral, worsen, unknown}`、`confidence = hypothesis` とする（v3.0 §3.3、HC-T1）。メトリクス（`ObjectiveMetrics`）は同じ計算で出し、S6 だけ別の尺度を持たない。
- 承諾が必要な介入が `pending_acceptance` の間は、案は `feasible_with_confirmations` までとし、`feasible` にしない（DR-04。語彙は現行維持）。
- 現行の `OperatingImprovement` は S6 の `Work Context` 介入（`sync_window` ほか）として取り込む。**非 S6 の案に付く運営改善の提案は残す。**

### 3. S4 Opportunity・S5 Resilience の定義

| 案 | 選び方（決定論的） | 追加メトリクス |
|---|---|---|
| S4 | Pareto 前線から、`SupportOffer` と承認済み Asset による**チーム外の支援**が確定・待ちのいずれにも多く入る案を選ぶ。支援は承諾前は確定扱いにしない | `external_support_count`、`asset_reuse_count` |
| S5 | 単一依存を減らす案。Role ごとに**副担当**を置ける案を優先し、欠員時の影響 Role 数が少ない案を選ぶ | `single_points_of_failure`、`backup_coverage` |

S5 の副担当は `TeamProposal.backups`（`role_id → person_id`、任意）で表す。副担当も Hard 制約（稼働・資格・権限）を通す。探索は ADR-012 のまま（`ScenarioSearch` の背後、同一の `ConstraintEvaluator`）。

### 4. `AssetRef` を TSTE のドメインに追加する

| 項目 | 内容 |
|---|---|
| 項目 | `asset_id`、`kind`（`agent` / `knowledge` / `ip` / `template`）、`capability_ids`（5 軸スキル ID）、`owner_ref`、`maturity`、`reuse_rights`、`classification`、`allowed_purposes`、`approved_at`、`expires_at` |
| `reuse_rights` | `permitted` / `requires_approval` / `not_permitted` / `unknown` |
| 供給源 | **合成フィクスチャのみ。** Knowledge PF / Copilot CoE の実 API は接続しない（PROS-FR-034 は P2・Data Owner 承認後）。Adapter は read-only のインターフェースだけ置く |

規則（いずれも決定論的・テスト可能）:

- 利用できるのは `permitted` かつ承認済みかつ期限内のみ。`requires_approval` は `requires_approval`、`unknown` は `pending_confirmation`、`not_permitted` と期限切れは使えない。**未確認を自動で使えることにしない**（HC-T4）。
- **Asset は人の資格を代替しない。** 資格・契約・承認の Hard 条件は人が満たす。Asset が補えるのは**支援度（Soft）**だけで、`human_ai_mode` が `human_with_ai` / `ai_with_human_review` の Task に限り、人のレビュー責任を併記する。
- **`not_permitted` の Asset は中身を返さない。** 応答に出すのは `asset_id` の代わりに匿名化した参照と理由コード `ASSET_NOT_PERMITTED` のみで、名称・説明・所有者を含めない（PROS-AT-17）。検索・推薦・Export にも出さない。
- Asset は**人でも関係データでもない**ため HC-T2 の範囲外だが、TSTE の import 境界（`test_boundary.py` の許可リスト）は変えない。Asset はすべて `app/tste/` の内側に置く。

### 5. What-if を 10 種へ拡張する（既存名は変えない）

既存の `EventType`（`member_unavailable`、`demand_surge`、`location_change`、`stretch_wish`、`coordination_issue`）は **API 互換のため名称を維持**し、v3.0 の名称との対応を文書化する。追加するのは次の 5 種。

| 追加 | 効果 |
|---|---|
| `reviewer_unavailable` | 指定レビュー担当が不可になる。S3・S6 の支援可用性を再検証 |
| `synchronous_window` | 同期時間の変更。Work Context とレビュー可用性を再評価 |
| `skill_evidence_stale` | 特定 Evidence を期限切れとして扱う（`unknown` 側に倒れ、能力不足とは表示しない） |
| `asset_reuse_permission_missing` | 特定 Asset の再利用許可を欠く（§4 の `unknown` に落ちる） |
| `mentor_pending` | 特定 `SupportOffer` の承諾を保留に戻す |

`keep_team_fixed` はイベントではなく **`SearchConfig` の設定**にする（全 Role を現行メンバーに `Pin` する）。結果として S6 のみが意味を持つ。`senior_absent` は `member_unavailable` と同一の仕組みなので追加しない。再計算の Before/After 差分・影響 Role は現行の `diff.py` を拡張する。

### 6. 理由コードと語彙

- 追加: `NO_BASELINE_TEAM`、`ASSET_NOT_PERMITTED`。既存の `ReasonCode` は変えない。
- Feasibility の語彙は変えない（DR-04）。v3.0 の `pending_validation` は `feasible_with_confirmations`、`requires_approval` は `awaiting_approval` に対応するものとして文書化する。

### 7. 版・再現性・互換

- `RULES_VERSION` を `tste-rules-1` → `tste-rules-2` に上げる。**保存済みの run は旧版のまま**読み出せる（メタデータに版が残る）。旧 run の再計算は新版で行われ、再計算差分に「ルール版が変わった」と表示する。
- 同一入力・版・seed で同一結果（PROS-NFR-01）。S4〜S6 の選択規則にも seed を使わない（辞書順のタイブレーク）。
- OpenAPI は**追加のみ**（列挙値とオプション項目の追加）。既存クライアントを壊さない。`packages/contracts/openapi.json` を再生成する。
- DR-08 の Feature Flag が決まるまでは、新しい案の生成を**設定で無効にできる**ようにする（既定は無効）。無効時は現行の S1〜S3 と同じ出力に戻る。

## Consequences

- S6 を含む比較が可能になり、「人を替えずに改善する」選択肢が同じ尺度で並ぶ。
- Asset / Agent が TSTE の入力になるが、人の資格は代替されず、権限のない Asset は存在すら漏れない。
- 案が最大 6 つになり、画面の比較表・タブ・Decision Log の選択肢（`scenarioId`）が増える。要件書・画面仕様（`docs/screens/tste-scenario-studio.md`）の「5 案」を更新する。
- 探索コストは Pareto 前線からの選択なので、PoV 規模では増えない見込み。**計測して確認する**（NFR-04/05、現時点で計測値なし）。
- 効果を数値で出さないため、PoV の効果検証は PROS-FR-031 / 032（Outcome 入力・Baseline 比較）に依存する。**本 ADR では実装しない。**

## 受入テスト（先に書く）

| テスト | 内容 |
|---|---|
| PROS-AT-13 | 各案に Feasibility・根拠・Trade-off・欠損・Human Gate がある（S1〜S6） |
| PROS-AT-14 | S6 は `proposal` が現行と完全一致し、介入だけが違う。S1〜S5 と人員が一致しても統合されない |
| PROS-AT-15 | レビュー担当を欠員にすると、S3・S6 の支援可用性が再検証され可否が変わる |
| PROS-AT-17 | `not_permitted` の Asset は応答・検索・Export・監査のどこにも名称が出ない |
| PROS-AT-28 | Work / Asset の条件変更で再計算され、変更理由が出る |
| PROS-AT-24 | タイムアウト時の暫定表示は S4〜S6 でも維持 |
| 退行 | 既存の S1〜S3・再現性・禁止フィールド・import 境界のテストが変更なしで通る |
| 新規 | Asset が人の Hard 資格を満たさない／`unknown` を自動採用しない／介入の承諾待ちを確定扱いしない |

## Alternatives considered

- **S6 を各案に付く提案のままにする。** 実装は最小だが、比較表・メトリクス・Decision Log の対象にならず、v3.0 の「同じ比較単位」を満たさない。
- **Asset を別の bounded context にする。** 現時点の Asset は合成データで、TSTE の内部モデルとして十分。実 Registry を接続する段階で再検討する。
- **効果を数値で予測する。** 検証済みモデルが無く、HC-T1・要件 FR-044 に反する。
- **Network の経路を S4 の入力にする。** HC-T2 に反するため採らない（DR-01）。

## Reconsider when

- DR-01 で HC-T2 を緩める決定が出た場合。
- 実在の Asset Registry・Skills Engine と接続する場合（Adapter 契約・権限の別 ADR）。
- PoV で S4〜S6 の有用性が示されず、案数を減らす判断になった場合。

## 実装状況

| 範囲 | 状態 |
|---|---|
| Slice 1: Feature Flag・S6（Re:Align）・`NO_BASELINE_TEAM`・`RULES_VERSION` を `tste-rules-2` へ・差分への反映・画面（タブと「見直す内容」パネル） | **完了 2026-11-16**。`NETWORK_COMPASS_TSTE_V3_SCENARIOS=1` のときだけ S6 を生成する（既定は無効で、出力は S1〜S3 のまま） |
| Slice 2: What-if の追加（`reviewer_unavailable`、`synchronous_window`、`skill_evidence_stale`、`mentor_pending`）と `keep_team_fixed` の設定 | **完了 2026-11-16**。`asset_reuse_permission_missing` のみ Slice 3 に残る |
| Slice 3: `AssetRef`・`asset_reuse_permission_missing`・`ASSET_NOT_PERMITTED` | **完了 2026-11-16**（What-if は v3.0 の 10 種すべてが揃った） |
| Slice 4: S4 Opportunity・S5 Resilience | **完了 2026-11-16**（Flag 配下） |

Slice 3 の判断メモ:

- **資産は補助であり、判定に影響しない。** 資産が根拠不足・未確認のスキルに合致するとき、S6 に「Agent による下書き支援」または「既存資産の再利用」の介入として表示する。`ConstraintResult` と Feasibility・指標は、資産の有無で変わらない（テストで保証）。ADR 本文の「`requires_approval` は承認待ち、`unknown` は確認待ち」は、**介入の状態**（`pending_approval`）として表し、制約判定には混ぜない。承認前の資産が案の実行可否を悪化させると、提案を足すほど不利になるため。
- 利用できるのは、`permitted`・承認日が基準日以前・有効期限内・シナリオ比較の目的を許可、のすべてを満たす資産だけ。それ以外で `not_permitted`・期限切れ・目的外は遮断する。
- **遮断した資産は、件数と匿名の参照（`asset-ref-…`）と理由コード `ASSET_NOT_PERMITTED` だけを返す。** 名称・説明・所有者・ID は、API 応答・保存済み run・エクスポート・再計算・監査のどこにも出さない。`asset_reuse_permission_missing` で遮断済みの ID を指定した場合も、存在しない ID と同じ拒否（422）にして、存在を漏らさない。
- エクスポートは、**そのまま利用できる資産だけ**を含む（承認待ち・未確認の資産も出さない）。run に付くラベルは、遮断以外の資産だけ。
- `asset_reuse_permission_missing` は、指定した資産の再利用権限を `unknown`（確認できない）に落とす。許可に戻す方向の操作は作らない。
- 再計算の差分は、シナリオ ID（介入の状態を含む）が変わった場合も「変わった」と表示する（以前は人員と指標しか比べず、資産の状態変化を見落としていた）。
- 介入の種類名 `approved_agent` は ADR の語彙のまま残すが、承認前の Agent に「承認済み」と見えないよう、画面の見出しは「Agent による下書き支援」とした。

Slice 2 の判断メモ:

- 追加した 4 種は `ReplanEvent` の新しい種類として実装し、既存の 5 種の名称・挙動は変えていない。`reviewer_unavailable` は人の `can_serve_as_approver` を外す（チーム内のレビュー担当にも、外部 Expert にもなれなくなる）。`skill_evidence_stale` は該当 Evidence の有効期限を過去の固定日にして「未確認」側に倒し、能力不足とは表示しない。`synchronous_window` は対象者（省略時は全員）のコアタイムを置き換え、運営改善案を再計算する。`mentor_pending` は指定した Offer の**承諾済み**依頼だけを承諾待ちに戻す（辞退済みは戻さない）。
- `keep_team_fixed` は `SearchConfig` の設定で、現行チームの全 Role を固定（pin）して探索する。現行チームが無い、または同じ Role に別の人の固定指定がある場合は拒否する（422）。設定は run に保存され、再計算では引き継がれる。
- 作成中に、画面で開始時刻を空欄にすると 0 時として送れる不具合を見つけて修正した。

Slice 1 の判断メモ:

- S6 の介入は、新しい推測ではなく、既存の `OperatingImprovement`（拠点・依存・レビュー枠・本人申告の働き方）と、支援計画（承諾待ちの Expert）から導出する。DoD と決定の記録は、各 Role・チームに対して固定の提案として加える。
- 介入ごとの週あたり工数は、データのある支援依頼だけ表示し、無いものは空欄にする（工数を創作しない）。
- 探索が失敗した（候補ゼロ）場合は、S6 も作らない。現行チームだけで成立する場合でも、この経路では S6 を出さない。必要なら次の Slice で扱う。
- 除外指定された人が現行チームにいる場合、必須の稼働率上限を現行チームが超える場合、現行チームが必須条件を満たさない場合は、S6 を作らず理由を返す。

Slice 4 の判断メモ:

- S4・S5 は S1〜S3 と同じ Pareto 前線から選び、**S1〜S3 の選択には手を加えない**（Flag を入れても、前の 3 案の人員は変わらない）。同じ人員になれば目的を統合し、別名で水増ししない。
- S4 は「チーム外の Expert の支援＋再利用できる資産」の数が最大の案。同数なら、検証済みスキル充足率が高く、確認待ちが少ない案。支援の承諾前は確定扱いにしない。
- S5 の副担当は、各 Role の必須条件を満たす候補（除外指定を反映）から、根拠が確認済みの人、その案で担う役目が少ない人の順に選ぶ。副担当の選択には**固定（`keep_team_fixed` など）の指定を適用しない**（固定した現行チームでも副担当は探せる）。
- 副担当は、平常時の稼働・必須条件の判定に含めない。決裁の「確認する人」にも含めていない（本人の合意を取る導線は未実装）。
- `RULES_VERSION` を `tste-rules-3` に更新。
