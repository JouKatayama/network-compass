# ADR-015: TSTE Capability Graph — 既存の判定結果を読み取り専用で投影する（CGSM）

**Status:** **Proposed（未承認）** — 設計の提案のみ。2026-11-17 に、進め方の方針（下の「進め方」）だけ確認済み。**この ADR が Accepted になるまで、コードは書かない**
**Date:** 2026-11-17
**Relates to:** ADR-006（Network 側の Personal Graph Projection。**別物**）、ADR-011（TSTE の隔離）、ADR-012（決定論的な純 Python 探索）、ADR-013（S4〜S6・AssetRef。実装済み）、ADR-014（People Support の隔離）
**Source:** `TSTE_Capability_Graph_Matching_Integration_v1.md`（提案 v1.0、2026-11-17。未承認・未実装）、`docs/people-reinvention/01_fit_gap_matrix.md` §7、`09_decision_required.md`（DR-11〜17）

## Context

提案書は、TSTE の「仕事・能力・根拠・支援・資産」の関係を、説明できるネットワーク（Capability Graph）として見せ、S1〜S6 の比較の理由と不足を分かりやすくすることを求める。目的は「誰と誰の相性がよいか」ではなく、「この仕事に、どの能力・根拠・支援が足りているか」を示すことにある。

現行コードとの差は次のとおり（提案書の記述が古い箇所を含む）。

1. **S4/S5、ADR-013 の Slice 2〜4 は実装済み**（提案書 §3・§9 は未実装としている）。`RULES_VERSION` は `tste-rules-3`。
2. **Role ごとの能力充足は、すでに判定結果にある。** `evaluation.py` の `RoleCoverage` / `SkillCoverage`（`SkillCoverageStatus`: `met` / `supported_stretch` / `unconfirmed` / `below_required` / `not_assigned`）。提案書 CG-02 の 5 状態は、これの言い換えがほとんど。
3. **スキルの別名・関連語の辞書は無い。** `alias_of` / `related_to` はコードに存在しない（OQ-04）。
4. **禁止項目の防御は既にある。** 入力モデルは `extra="forbid"`（`domain/base.py`）、禁止トークンのテスト（`test_schema_forbidden_fields.py`）。
5. **名前の衝突に注意。** ADR-006 は Network 側の個人グラフ、FR-020 は「権限内の Network Graph」（現状は表）。本 ADR の対象は TSTE 側の**仕事のグラフ**で、人間関係のグラフではない。

## Decision（提案）

### 1. 名称と性格

- 機能名は **Capability Graph**（略称 CGSM = Capability Graph & Scenario Match）。「Network Graph」とは呼ばない。
- **既存の制約判定・シナリオ生成の結果を、読み取り専用で投影する**。判定ロジックは再実装しない。結果を変えない（ADR-013 の AssetRef と同じ、補助の立場）。
- 人物の総合点・相性・ランキング・成功確率は作らない。

### 2. 越えない線（変更しない）

- HC-R1〜R4、HC-T1〜T7、ADR-011（Network の関係・接点・親密度・紹介経路・私的 Second Brain を TSTE に渡さない。同期・ETL・API も作らない）、ADR-012（決定論的な純 Python。OR-Tools・LLM・埋め込み・GraphDB を入れない）、ADR-013、ADR-014。
- 実データ接続・HR/Staffing への書込み・自動決裁はしない。合成データのみ。

### 3. 状態の語彙は既存を正本にする（DR-12）

提案書の 5 状態は新しい語彙として増やさず、**既存の `SkillCoverageStatus` を正本**にして、画面の表示名だけを対応させる（DR-04 と同じ方針）。

| 提案書 CG-02 | 既存の状態 | 備考 |
|---|---|---|
| `verified` | `met` | |
| `pending_confirmation` | `unconfirmed` | 根拠なし・期限切れ・未確認。**能力不足と同一視しない** |
| `stretch_needs_support` | 要確認 | Stretch で支援が未承諾の場合。`supported_stretch` との境目は、`constraints.py` の `_skill_result` の分岐を Slice 1 の最初に調べて確定する |
| `unmet` | `below_required` | |
| `blocked` | （Skill の状態にしない） | 目的外利用・契約・資格などの Hard 制約の失敗。Role 単位の `ConstraintStatus.FAILED` として別に表示する。`not_assigned`（担当なし）とも別 |

### 4. スキル辞書は `alias_of` のみ（DR-13）

- 静的な辞書（版つき、例 `skill-map-v1`）で、**同義語（`alias_of`）だけを正規化**して照合に使う。
- `related_to`（関連語）は**説明用の別枠**に分け、必須技能の充足には**使わない**（AT-CG-02）。Slice 1 では実装せず、辞書の形だけを決める。
- 辞書の内容・公式 Skills（ESCO・SFIA 9）との対応は OQ-04 に残す。外部 API には接続しない。

### 5. GraphProjection（読み取り専用 JSON）

- 既存の `ScenarioRun` と保存済みスナップショットから、**許可リスト方式で**投影を決定論的に生成する。同じ run・同じルール版・同じ辞書版なら、ノードとエッジの順序まで一致する（AT-CG-01）。
- **認可とデータの最小化を投影の前に行う。** 見せてはいけないものをブラウザへ渡して CSS で隠す設計は禁止。権限がない場合は、存在を推測できる応答をしない。
- ノード: Project / Role / Task / Skill / Evidence / Person（その案で担当する仮名 ID のみ）/ SupportOffer / Asset（**利用可能なもののみ**）/ Intervention（S6）。
- エッジ: `PROJECT_HAS_ROLE`、`ROLE_NEEDS_SKILL`、`TASK_REQUIRES_ROLE`、`PERSON_HAS_VERIFIED_EVIDENCE`、`EVIDENCE_SUPPORTS_SKILL`、`PERSON_ASSIGNED_TO_ROLE`、`OFFER_SUPPORTS_SKILL`、`ROLE_NEEDS_SUPPORT`、`ASSET_SUPPORTS_TASK`、`INTERVENTION_MODIFIES_TASK_OR_REVIEW`。
- **禁止エッジ**: `PERSON_IS_SIMILAR_TO_PERSON`、`FRIEND_OF`、`LIKES`、`RELATIONSHIP_STRENGTH`、`PERSON_COMPATIBILITY` など。人物間のエッジは作らない。
- 応答には、投影の版（`projection_version`）、`rules_version`（現行 `tste-rules-3`）、`taxonomy_version`、`snapshot_hash`、合成データである旨の警告を含める。提案書の例の `tste-rules-2` は古い。
- **利用できない資産の扱い（DR-15）:** ADR-013 に合わせ、ノード・エッジ・ラベル・Export には出さず、**件数と匿名参照（`asset-ref-xxxxxxxx`）だけ**を、既存の `blocked_assets` のとおりに示す。提案書 §7 の「存在自体を推測可能なヒントを出さない」と AT-CG-08 の「どこにも現れない」は、この点で ADR-013 と食い違う。決定が出るまでは ADR-013 を優先する。

### 6. API・画面・Feature Flag

- API（案）: `GET /api/v1/tste/scenarios/{run_id}/capability-graph?scenario_id=…`（既存 run の `view_run` 以上の権限で検証）と、`GET /api/v1/tste/datasets/{id}/role-coverage?role_id=…`（`pl`/`staffing` のみ）。`GET …/me/opportunity-map`（CG-06）は認証（DR-06）の後。新しいルートは OpenAPI と、ルートの許可リストに明示的に登録する。
- 画面（案）: `/tste/scenarios` の「根拠ネットワーク」タブ、`/tste/projects` の「要求能力マップ」、`/tste/replanning` の Before/After ハイライト。**ノードの色はデータ型、線種は関係種に使い、人物の優劣を色や大きさで表さない。** 状態は色だけに頼らず、ラベルと形でも示す。
- Feature Flag: **`NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`**（既定 無効。既存の `NETWORK_COMPASS_TSTE_V3_SCENARIOS` の命名規約に合わせ、提案書の `TSTE_CAPABILITY_GRAPH_ENABLED` から変更）。無効時はルートを登録せず、既存の S1〜S6 の生成・画面・API・計算結果に差分を出さない（AT-CG-10）。
- 決裁記録への GraphProjection の版の記録（提案書 §7）は、DB の列追加を伴うため **Slice 1 に含めない**（投影は run のスナップショットから再現できる）。必要性は DR-16 で決める。

### 7. 範囲の絞り方（段階）

| Slice | 内容 | 前提 |
|---|---|---|
| 0 | ADR-015 の承認、DR-11〜17 の決定、**TSTE-008（受入テストの対応表）を先に整備し、AT-CG-01〜14 をそこに載せる** | 本 ADR |
| 1 | CG-02（既存判定の説明ビュー）、CG-04（S1〜S3 の読み取り専用 GraphProjection と Flag 配下の画面）、CG-01（`alias_of` のみ）、CG-03（根拠の出典・期限・不明の表示） | Slice 0 |
| 2 | CG-07（Scenario 差分）と、S4〜S6（副担当・介入・資産）のノード | Slice 1 |
| 3 | CG-05（補完の計画。S4/S5 との接続設計が必要） | Slice 2 |
| 4 | CG-06（本人専用の機会マップ） | **DR-06 認証の決定、G1 承認** |
| — | CG-08（成果・根拠の更新）は **TSTE-008 の KPI 枠に統合**し、別機能にしない | TSTE-008 |

## Consequences

- 既存の判定結果をそのまま見せるため、判定の食い違いが原理的に起きにくい（AT-CG-06）。代わりに、表示は既存の判定が持つ情報の範囲を超えられない。
- 語彙を増やさないので、API・OpenAPI・画面への影響が小さい。`blocked` の位置づけだけは決める必要がある。
- ADR-006 / FR-020（Network 側）と名前が近い。文書・画面・API の名称は「Capability Graph」で統一し、Network Graph と混ぜない。
- 描画手段（DR-14）が決まるまで、画面の仕様は固まらない。

## 受入テスト（提案書 AT-CG-01〜14 の扱い）

| AT | 扱い |
|---|---|
| CG-01 同一 run で同一の投影（順序まで） | 新規。投影の純粋関数テスト |
| CG-02 `alias_of` のみ照合し、`related_to` は充足にしない | 新規 |
| CG-03 unknown・期限切れを能力不足に変換しない | 既存の `unconfirmed` の挙動を投影でも維持することを検証 |
| CG-04 / 05 関係・属性・心理等の項目を入力・保存・応答で拒否 | 既存の `extra="forbid"` と禁止トークンのテスト。提案書の語（`relationship_strength`、`contact_history`、`two_hop`、`social_memory`）を禁止トークンに追加する |
| CG-06 グラフと Hard 判定・承諾待ちの整合 | 新規（同じ run で投影と評価を突き合わせる） |
| CG-07 未承諾の支援を確定工数に数えない | 既存（`test_support_counts_only_after_the_expert_accepts`）。投影でも検証 |
| CG-08 `not_permitted` 資産が現れない | DR-15 の決定に従う（既存は件数と匿名参照のみ） |
| CG-09 閲覧権限の継承。存在を示さない | 新規 |
| CG-10 Flag OFF で差分 0 | 新規（`AT-29` と同種） |
| CG-11 人物点・相性・成功確率・順位が存在しない | 新規（応答のキー走査） |
| CG-12 S6 は人員固定、承諾待ちは `feasible` でない | 既存（`test_realign.py`）。投影でも検証 |
| CG-13 非公開の希望で不利にならない | 既存（`test_not_disclosing_never_blocks_a_scenario`）。CG-06 のときに再確認 |
| CG-14 認証未実装で実データを取り込めない | 現状は接続コードが無いことで満たす。DR-06 まで維持 |

## Alternatives considered

- **提案書の 5 状態を新しい語彙として導入する。** 既存の判定とずれる恐れがあり、API・OpenAPI・画面を巻き込む。DR-04 と同じ理由で見送り。
- **GraphDB（Neo4j 等）を入れる。** ADR-001・ADR-012 に反し、投影が小さいため不要。
- **Network Compass のグラフ画面（Sigma.js、ADR-002）を共用する。** 見た目の統一と再利用の利点はあるが、Network の個人グラフと混ざるリスクと、依存の重さがある。DR-14 で決める。
- **LLM で語彙タグを抽出して辞書を作る。** ADR-012 の範囲外。将来行う場合も別の設計承認・本人レビュー・隔離が必要。
- **人物ごとのマッチ度を出す（先行の Miraio MATCH 試作の方式）。** 社内 Staffing の領域では、人物評価・ランキングになる恐れがあり不可。

## Reconsider when

- OQ-04（公式 Skills との対応）が決まったとき（辞書の正本が変わる）。
- 認証方式（DR-06）が決まり、本人専用の画面（CG-06）が現実的になったとき。
- Privacy / Legal から、投影に載せてよい項目や表示主体について指示があったとき。
