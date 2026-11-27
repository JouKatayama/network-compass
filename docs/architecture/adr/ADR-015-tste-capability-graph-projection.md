# ADR-015: TSTE Capability Graph — 既存の判定結果を読み取り専用で投影する（CGSM）

**Status:** **Accepted**（2026-11-17 ユーザー承認）— 設計の承認。DR-11〜17 は確定済み。**Slice 1〜3 と 3b は実装済み（2026-11-17。Flag 既定 無効）。Slice 4（CG-05）は 2026-11-27 に、ユーザーの指示で、本書の設計（末尾の「Slice 4」）を暫定で実装した。Slice 5（CG-06）は DR-06 の後**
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

## Decision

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
- **利用できない資産の扱い（DR-15）:** ADR-013 に合わせ、ノード・エッジ・ラベル・Export には出さず、**件数と匿名参照（`asset-ref-xxxxxxxx`）だけ**を、既存の `blocked_assets` のとおりに示す。提案書 §7 の「存在自体を推測可能なヒントを出さない」と AT-CG-08 の「どこにも現れない」は、この点で ADR-013 と食い違う。**2026-11-17 に確定（DR-15）。** 提案書の AT-CG-08 は、「名称・ID・ラベル・エッジ・Export・ログに現れない。件数と匿名参照のみを示す」と読み替える。

### 6. API・画面・Feature Flag

- API（案）: `GET /api/v1/tste/scenarios/{run_id}/capability-graph?scenario_id=…`（既存 run の `view_run` 以上の権限で検証）と、`GET /api/v1/tste/datasets/{id}/role-coverage?role_id=…`（`pl`/`staffing` のみ）。`GET …/me/opportunity-map`（CG-06）は認証（DR-06）の後。新しいルートは OpenAPI と、ルートの許可リストに明示的に登録する。
- 画面（案）: `/tste/scenarios` の「根拠ネットワーク」タブ、`/tste/projects` の「要求能力マップ」、`/tste/replanning` の Before/After ハイライト。**ノードの色はデータ型、線種は関係種に使い、人物の優劣を色や大きさで表さない。** 状態は色だけに頼らず、ラベルと形でも示す。
- Feature Flag: **`NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`**（既定 無効。既存の `NETWORK_COMPASS_TSTE_V3_SCENARIOS` の命名規約に合わせ、提案書の `TSTE_CAPABILITY_GRAPH_ENABLED` から変更）。無効時はルートを登録せず、既存の S1〜S6 の生成・画面・API・計算結果に差分を出さない（AT-CG-10）。
- 決裁記録への GraphProjection の版の記録（提案書 §7）は、DB の列追加を伴うため **Slice 1 に含めない**（投影は run のスナップショットから再現できる）。必要になったときに別途決める（DR-16 確定）。

### 7. 範囲の絞り方（段階）

| Slice | 内容 | 前提 |
|---|---|---|
| 0 | ADR-015 の承認、DR-11〜17 の決定、**TSTE-008（受入テストの対応表）を先に整備し、AT-CG-01〜14 をそこに載せる** | 本 ADR。**完了（2026-11-17）** |
| 1 | CG-02（既存判定の説明ビュー）、CG-04（S1〜S3 の読み取り専用 GraphProjection と Flag 配下の画面）、CG-01（`alias_of` のみ）、CG-03（根拠の出典・期限・不明の表示） | Slice 0。**完了（2026-11-17）** |
| 2 | S4〜S6（副担当・介入・資産）のノード | Slice 1。**完了（2026-11-17）** |
| 3 | CG-07（Scenario 差分への重ね表示。案の比較と再計画の前後） | Slice 2。**完了（2026-11-17）** |
| 3b | Project & Role の要求能力マップ | Slice 3。**完了（2026-11-17）** |
| 4 | CG-05（補完の計画。S4/S5 との接続設計が必要） | Slice 3。**完了（2026-11-27。暫定）** |
| 5 | CG-06（本人専用の機会マップ） | **DR-06 認証の決定、G1 承認** |
| — | CG-08（成果・根拠の更新）は **TSTE-008 の KPI 枠に統合**し、別機能にしない | TSTE-008 |

## Consequences

- 既存の判定結果をそのまま見せるため、判定の食い違いが原理的に起きにくい（AT-CG-06）。代わりに、表示は既存の判定が持つ情報の範囲を超えられない。
- 語彙を増やさないので、API・OpenAPI・画面への影響が小さい。`blocked` の位置づけだけは決める必要がある。
- ADR-006 / FR-020（Network 側）と名前が近い。文書・画面・API の名称は「Capability Graph」で統一し、Network Graph と混ぜない。
- 描画は軽量な階層図（DOM/SVG。DR-14 確定）で、Sigma.js は使わない。ノードの色・形・線種の規則は §6 のとおり。

## 受入テスト（提案書 AT-CG-01〜14 の扱い）

| AT | 扱い |
|---|---|
| CG-01 同一 run で同一の投影（順序まで） | 新規。投影の純粋関数テスト |
| CG-02 `alias_of` のみ照合し、`related_to` は充足にしない | 新規 |
| CG-03 unknown・期限切れを能力不足に変換しない | 既存の `unconfirmed` の挙動を投影でも維持することを検証 |
| CG-04 / 05 関係・属性・心理等の項目を入力・保存・応答で拒否 | 既存の `extra="forbid"` と禁止トークンのテスト。提案書の語（`relationship_strength`、`contact_history`、`two_hop`、`social_memory`）を禁止トークンに追加する |
| CG-06 グラフと Hard 判定・承諾待ちの整合 | 新規（同じ run で投影と評価を突き合わせる） |
| CG-07 未承諾の支援を確定工数に数えない | 既存（`test_support_counts_only_after_the_expert_accepts`）。投影でも検証 |
| CG-08 `not_permitted` 資産が現れない | 名称・ID・ラベル・エッジ・Export・ログに出ないことを検査する。件数と匿名参照は既存どおり示す（DR-15 確定） |
| CG-09 閲覧権限の継承。存在を示さない | 新規 |
| CG-10 Flag OFF で差分 0 | 新規（`AT-29` と同種） |
| CG-11 人物点・相性・成功確率・順位が存在しない | 新規（応答のキー走査） |
| CG-12 S6 は人員固定、承諾待ちは `feasible` でない | 既存（`test_realign.py`）。投影でも検証 |
| CG-13 非公開の希望で不利にならない | 既存（`test_not_disclosing_never_blocks_a_scenario`）。CG-06 のときに再確認 |
| CG-14 認証未実装で実データを取り込めない | 現状は接続コードが無いことで満たす。DR-06 まで維持 |

## Alternatives considered

- **提案書の 5 状態を新しい語彙として導入する。** 既存の判定とずれる恐れがあり、API・OpenAPI・画面を巻き込む。DR-04 と同じ理由で見送り。
- **GraphDB（Neo4j 等）を入れる。** ADR-001・ADR-012 に反し、投影が小さいため不要。
- **Network Compass のグラフ画面（Sigma.js、ADR-002）を共用する。** 見た目の統一と再利用の利点はあるが、Network の個人グラフと混ざるリスクと、依存の重さがある。DR-14 で見送りと確定（2026-11-17）。
- **LLM で語彙タグを抽出して辞書を作る。** ADR-012 の範囲外。将来行う場合も別の設計承認・本人レビュー・隔離が必要。
- **人物ごとのマッチ度を出す（先行の Miraio MATCH 試作の方式）。** 社内 Staffing の領域では、人物評価・ランキングになる恐れがあり不可。

## Reconsider when

- OQ-04（公式 Skills との対応）が決まったとき（辞書の正本が変わる）。
- 認証方式（DR-06）が決まり、本人専用の画面（CG-06）が現実的になったとき。
- Privacy / Legal から、投影に載せてよい項目や表示主体について指示があったとき。

## 実装状況（Slice 1、2026-11-17）

実装した範囲: CG-01（辞書の仕組み。中身は空）、CG-02（Role ごとの能力充足）、CG-03（根拠の状態・確認日・期限・出典）、CG-04（S1〜S3 の読み取り専用の投影と、Flag 配下の階層図）。`domain/capability_graph.py`、`domain/skill_map.py`、`application/capability_service.py`、`api/routes/tste_graph.py`、`features/tste/capability-graph-panel.tsx`。テストは `docs/testing/tste-acceptance.md` §5。

Slice 1 での判断（本文からの差分）:

- **`role-coverage` の専用エンドポイントは作らない。** 担当者は案（run）ごとに決まるため、Role ごとの充足は案ごとの投影の `roles` に含めた。run を持たない問い合わせでは、担当者が決まらず説明にならない。
- **Flag は API と Web の両方に設定する。** API は `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH` が有効なときだけルートを登録する。Web は同じ名前のサーバー環境変数を `/api/tste/features` で読み、画面に区画を出すかを決める。API に機能一覧のエンドポイントを足さないのは、Flag が無効のときの API の表面に差を出さないため。片方だけ有効にすると、Web だけ有効なら「表示できません」、API だけ有効なら区画が出ない。
- **OpenAPI の生成物（`packages/contracts/openapi.json`）には載らない。** 生成物は Flag を無効にして作るため。Flag を有効にした `/openapi.json` には出る（テストで確認）。
- **認可は `view_run`（pl / staffing）。** 権限の確認を、run の存在確認より先に行い、拒否の応答から run の有無が分からないようにした。閲覧と拒否は監査に残る（detail は `capability_graph`）。
- **辞書は空。** `alias_of` の中身は OQ-04。別名で結び付けた根拠は表示のためで、判定には使わない（画面に注記する）。
- **禁止語を追加。** `contact`・`hop`・`introducer`・`memory`（提案書が挙げた Network 由来の名前）。
- **対象外（Slice 3 以降）:** Scenario 差分への重ね表示、Project & Role の要求能力マップ、再計画のハイライト、決裁への投影の版の記録、本人向けの機会マップ。

### Slice 2（2026-11-17）

S4〜S6 の案も投影する。`PROJECTION_VERSION` を `capgraph-2` にした（項目の追加のみで、既存の項目は変えていない）。`GET …/capability-graph` が S4〜S6 を拒否していた `422 TSTE_GRAPH_UNSUPPORTED` は廃止した。

- **追加したノードと関係:** 資産（`asset`）、見直し（`intervention`）。関係は `ASSET_SUPPORTS_SKILL`、`INTERVENTION_MODIFIES_TASK_OR_REVIEW`（対象は Role。Role に紐づかない見直しはプロジェクト）、`BACKUP_FOR_ROLE`（副担当 → Role）。**提案書の `ASSET_SUPPORTS_TASK` は使わない**: 資産の適合は Role とスキルで決まり、作業（Task）は能力を持たないため。
- **資産:** その案が S4（再利用できる資産を数える案）か、資産・Agent の見直しを持つ S6 のときだけ載せる。**利用できるものだけを名称つきのノードにし**（利用可・再利用の承認待ち・可否が未確認を区別し、承認前・確認前を「使える」と表示しない）、**利用できない資産は、匿名参照（`asset-ref-…`）と件数だけ**を返す（DR-15）。
- **副担当（S5）:** 副担当は案にすぎず、評価に数えない。本人の合意は未取得（`agreement=pending`）と明示し、副担当の根拠は主担当と同じ規則（利用目的が許す範囲・状態つき）で示す。副担当を足しても、各 Role の判定・案の実行可否は変わらない（テストで確認）。
- **見直しと期待される変化（S6）:** 状態は案の値をそのまま示す。期待される変化は方向と確信度（仮説）だけで、数値は持てない。人員は現行チームのまま。
- **残り:** Project & Role の要求能力マップ、補完の計画（CG-05）、本人向け（CG-06）。差分の重ね表示は Slice 3 で実装した。

### Slice 3（2026-11-17）

Scenario 差分への重ね表示（CG-07）。2 つの案の投影を突き合わせ、**変わった点だけ**を示す。どちらが良いかは判断せず、点数にもしない。

- **API（Flag 配下）:** `GET /api/v1/tste/capability-graph/diff?fromRunId=…&fromScenarioId=…&toRunId=…&toScenarioId=…`。2 つの run の両方を `view_run` で先に認可し（拒否の応答から run の有無は分からない）、別のデータセットの run どうしは `422 TSTE_GRAPH_DIFF_MISMATCH`。DB の列は増やさない（投影は run から再現できるため、差分も保存しない）。
- **示すもの:** 実行可否、担当・判定・スキルの充足（確認済みの最高水準を含む）の変化、支援（追加・外れた・承諾状況の変化）、資産（追加・外れた・利用可否の変化）、副担当（追加・外れた）、スキル状態ごとの件数の前後、承諾待ちの支援・見直しの件数、変わらなかった Role の数。
- **画面:** 案の比較に 2 案以上が入っているとき、先頭の案を基準に他の案との違いを出す（`/tste/scenarios`）。再計画の結果には、**同じ目的の組み合わせの案どうし**の変更前後を出す（`/tste/replanning`）。対応する案がないものは、突き合わせられなかった案として名前を挙げる。どちらも開くまで要求しない。
- **性質:** 入れ替えると、すべての変化が逆になる。同じ案どうしなら違いはない。取りこぼしも、作り出した違いもない（組合せごとに投影と突き合わせて検査）。利用できない資産は投影に出ないので、差分にも出ない。
- **残り:** Project & Role の要求能力マップ（Slice 3b で実装）、補完の計画（CG-05）、本人向け（CG-06）。

### Slice 3b（2026-11-17）

Project & Role の要求能力マップ。案件 → Role → 必要スキル（水準・検証必須・必須か参考か）・絶対条件・作業（先行・レビュー担当）を、Role 条件に書かれたとおりに階層で示す。複数の Role が必要とするスキルも別に挙げる。

- **新しい API は作らない。** 必要な情報は既存の `GET /datasets/{id}/overview`（`view_project`。`pl` / `staffing` / `tno_hr`）にすべてあるため、画面側で組み立てる（`features/tste/requirement-map.ts` の純関数）。本文 §6 の `role-coverage` エンドポイント案は、Slice 1 の判断（担当者は案ごとに決まる）と、この判断により作らない。OpenAPI にも差分は出ない。
- **人・根拠・案は入らない。** 誰が満たせるかは含めず、案ごとの「根拠ネットワーク」で確認すると画面に書く。結果の型に、人・根拠・点数・順位・適合の項目が存在しないことをテストで確認している。
- **Flag は同じ。** `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH` が有効なときだけ区画が出る（Web の `/api/tste/features`）。無効または確認できないときは何も出さない。開くまで描画しない。
- **表示:** 種類は記号と言葉で示し（階層図と同じ記号）、色だけに頼らない。Role を編集して保存すると、同じ概要から再描画される。

### Slice 4（2026-11-27。ユーザーの指示で、推奨の設計を暫定で実装）

補完の計画（CG-05）。足りない・確認が要るスキルごとに、**この案とほかの案がすでに持っている補完**を並べる。新しい支援依頼・副担当・資産の利用は作らない（探索も生成もしない）。

- **設計:** 純関数 `plan_complements(focal, others)`（`domain/capability_plan.py`）。入力は、同じ run の各案の投影（`GraphProjection`）。判定は変えず、点数・順位・「どれが良いか」も出さない。
- **対象（gaps）:** 投影の Role × スキルのうち、`met` でないもの（`supported_stretch`・`unconfirmed`・`below_required`・`not_assigned`）。状態・必要な水準・必須か参考か・確認済みの最高水準は、投影のまま写す。
- **補完の 4 種**（その案が実際に持っているものだけ）:
  - **支援:** その Role の支援依頼のうち、依頼の元の申し出が**そのスキルを支える**もの（`OFFER_SUPPORTS_SKILL`）。状態は承諾済み・承諾待ち・辞退のまま。
  - **資産の再利用:** その Role の、**そのスキルに合う**資産。利用できないもの（遮断）は投影に出ないので、計画にも出ない（DR-15）。状態は利用可否のまま。
  - **副担当:** その Role の副担当のうち、**そのスキルについて、確認済みの根拠を持つ人**だけ。確認済みでない根拠（未確認・期限切れ・確認者なし）では候補にしない。本人の合意は常に未取得（`pending`）。
  - **レビューの追加:** 案の見直しのうち、レビュー担当・支援者によるレビュー・レビューの頻度で、**その Role か、チーム全体**に向くもの。スキル単位では紐づけられない（見直しはスキルを持たない）ため、Role 単位で、その Role の足りないスキルすべてに付く。
- **この案／ほかの案:** `here` は、その案が持つ補完。`elsewhere` は、**ほかの案が持つ補完のうち、この案にないもの**（案の ID つき）。使うには、その案を選ぶか、再計画が要る。この案の判定は変わらない。
- **判定に数えるもの:** 承諾済みの支援だけ（`constraints.py`。資産・副担当・見直しは判定に使っていない）。警告文に明記する。
- **補完がないとき:** どの案にも材料がないスキルの件数（`gaps_without_any_complement`）を示す。穴を埋める提案や文面は作らない。
- **順序:** Role → スキル（投影の順）、補完は種類 → 参照 ID、他案は案の ID → 種類 → 参照 ID。同じ入力なら同じ出力（他案の並びや重複に左右されない）。
- **API（Flag 配下）:** `GET /api/v1/tste/scenarios/{run_id}/capability-graph/complements?scenarioId=…`。`view_run`（pl / staffing）。権限の確認を run の存在確認より先に行い、監査は `capability_complements`。DB の列は増やさない（投影から再現できるため、計画も保存しない）。OpenAPI の生成物には載らない（Flag 無効で生成するため）。
- **画面:** `/tste/scenarios` の「根拠ネットワーク」の次に「補完の計画（読み取り専用）」。開くまで要求しない。状態は記号と言葉で示し、確定していないものを確定扱いにしない。
- **未決・対象外:** 補完を**作る**こと（新しい支援依頼の提案、Role の分担の提案）は、人の選定に近づくため、設計の承認が要る。Role 単位の Hard 制約の失敗（目的外利用・契約・資格）は、補完では解けないので、計画の対象にしない。本人向け（CG-06）は DR-06 の後。
- **検査:** `tests/tste/test_capability_plan.py`（65 件。各規則を 1 つずつ壊した 12 種の変異がすべて検出される）、`apps/web/tests/tste-capability-plan.test.tsx`（15 件）。
