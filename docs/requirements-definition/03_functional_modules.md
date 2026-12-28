# 03 機能要件（TSTE チーム設計・DFI 判断の流れ・TCI チームの文脈・GRW 本人の成長）

## 0. この章の読み方

### 0.1 位置づけ

- この章は、今のコードが実際に満たしている要件を、コードと設計書から**逆に起こしたもの**です。承認の記録ではありません。
- 未実装・承認待ち（ADR-022 P-2・P-4、ADR-023 T-3 など）・HOLD（DEC-09）の項目も、要件として書いたうえで状態を示します。
- 使うデータは合成データだけです（MVP0。ADR-011）。実データでの運用は G3（T&O・HR・Privacy・Legal・Security・Data Owner）の承認が出るまで対象外です。
- TSTE・DFI・TCI・GRW の多くは ADR-021（S-1b〜S-4b）と ADR-022（P-1）が **Proposed（未承認）** のまま、オーナーの指示で暫定に作ったものです。「充足」は「コードが要件を満たしている」という意味で、「承認済み」という意味ではありません。

### 0.2 出典の優先順位

1. コード（`services/api/app/…`、`apps/web/src/…`）
2. [基本設計 02 機能と業務の流れ](../basic-design/02_functions_and_flows.md)（機能 ID の正本）
3. [基本設計 03 画面](../basic-design/03_screens.md)、[基本設計 05 インターフェース](../basic-design/05_interfaces.md)
4. 詳細設計 [03 TSTE バックエンド](../detailed-design/03_tste_backend.md)、[04 DFI・TCI・Journal・Growth バックエンド](../detailed-design/04_dfi_tci_journal_growth_backend.md)、[07 チーム設計の画面](../detailed-design/07_web_team_design_screens.md)、[08 仕事と成長の画面](../detailed-design/08_web_work_and_growth_screens.md)
5. [TSTE 要件定義 v1](../product/tste-requirements-v1.md)（製品側の FR-030〜FR-062）

以下、詳細設計 03 を「DD03」、04 を「DD04」、07 を「DD07」、08 を「DD08」と略します。コードの場所は `services/api/app/` を省いて `tste/domain/constraints.py:381-388` のように書きます（Web は `apps/web/src/` を省いて `features/…`）。

### 0.3 表の列

| 列 | 意味 |
|---|---|
| ID | `FR-<機能 ID>.<連番>`。機能 ID は基本設計 02 のものをそのまま使う |
| 要件 | 確かめられる 1 文。値はコードの値 |
| 優先度 | Must（無いと機能の目的や不変条件が崩れる）／Should（無いと使いにくいが目的は保てる）／Could（あるとよい） |
| 充足状況 | 充足／一部（一部の条件や経路で満たさない）／未充足（満たさない）／承認待ち（承認が出るまで作らない）／HOLD（作らないと決めている） |
| 受入基準 | Given/When/Then か、具体的な確認の仕方 |
| 根拠 | 設計の節と、要のコードの場所 |
| 試験 | 既にある試験のファイル（バックエンドは `services/api/tests/` 以下、Web は `apps/web/tests/`、E2E は `tests/e2e/`）。無ければ「なし」 |

「未検証」と書いたものは、設計書がコードを読んで指摘しただけで、実行して確かめていないものです。

### 0.4 4 つの領域に共通する要件の前提

- 認可はデータを探す前に行い、許可・拒否のどちらも監査に 1 件残す。監査には人が書いた文（理由・問い・本文）を入れない。
- 本番では各文脈の認証は OIDC だけで、設定が無ければ 401。`demo` を本番で指定すると起動しない。
- 外部の仕組み（人事・配置、Teams・メール・カレンダー、学習記録、通知）への書き込み経路は無い（Shadow Mode）。
- 画面には「合成データ / Shadow Mode / 正式な社内システム未接続」の帯を出す。

---

## 1. TSTE チーム設計

ロール: `pl`・`staffing`（判断者）、`member`（本人）、`tno_hr`（閲覧）、`admin`（監査）。権限表は `tste/domain/governance.py:64-77`（DD03 §2.1）。TSTE 全体にスイッチは無く、常に有効です。S4〜S6 は `NETWORK_COMPASS_TSTE_V3_SCENARIOS`、根拠ネットワークは `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`（どちらも既定 OFF）。

TSTE の不変条件（HC-T1〜T7）は、関係する機能の要件の中に書きます。HC-T2（関係データ遮断）と HC-T3（保護属性）は TSTE 全体にかかるので TSTE-02 にまとめます。

### TSTE-01 入口とロール別の画面

| 項目 | 内容 |
|---|---|
| 概要 | ロールに応じて使える画面だけをサブナビ（TsteNav）に出し、`/tste` を開くと最初の画面へ送る。デモではロールと操作者 ID を画面で切り替える |
| 利用者とロール | 全ロール |
| 画面 | SC-TSTE-09 `/tste`（UI-06 の入口）、SC-TSTE-10 `/project`（旧「チーム探し」からの転送）、SC-TSTE-08 `/tste/audit` |
| API | `GET /api/v1/tste/datasets`、`GET /api/v1/tste/audit` |
| スイッチ | なし（常時） |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TSTE-01.1 | `/tste` は何も描かず、PL・Staffing を `/tste/scenarios`、T&O / HR を `/tste/projects`、メンバー本人を `/tste/me`、管理者を `/tste/audit` へ送る | Must | 充足 | 各ロールを選んで `/tste` を開くと、上の行き先に移る | [DD07 §1.4・§3.0](../detailed-design/07_web_team_design_screens.md)、`features/tste/tste-nav.tsx:29-64` | `tste-nav.test.tsx` |
| FR-TSTE-01.2 | サブナビは、そのロールに許された画面だけを出し、許されない画面を開いたときは「「{画面名}」は、いまのロール（{ロール名}）では使えません。」と使える画面へのリンクを出す | Must | 充足 | member で `/tste/scenarios` を開くと注記とリンクだけが出る | DD07 §1.4、`tste-nav.tsx:130-161` | `tste-nav.test.tsx` |
| FR-TSTE-01.3 | サーバーは権限表（16 アクション×5 ロール）に無い操作を 403 `TSTE_FORBIDDEN` で拒み、その判定はデータを探す前に行う（存在の有無を応答から推測させない） | Must | 充足 | member で `GET /scenarios/{存在しない run}` が 404 でなく 403 になる | DD03 §2.2、`api/routes/tste.py:191-206` | `services/api/tests/tste/test_decisions.py` |
| FR-TSTE-01.4 | 許可・拒否のすべてのアクセスを、ロール・操作者・操作・結果・対象 ID・決まったコードの detail だけで監査に残し、管理者だけが新しい順に 1〜200 件（既定 100）読める | Must | 充足 | 拒否された操作も監査に出る。監査に rationale 等の文が無い | DD03 §9.1、`tste/application/access.py:70-88` | `test_decisions.py::test_denied_attempts_are_audited_with_the_actor`、`test_every_audit_event_is_structured_and_has_no_free_text` |
| FR-TSTE-01.5 | 本番で TSTE の認証が未設定なら、ヘッダーでロールを名乗っても 401 `TSTE_AUTH_NOT_CONFIGURED` を返す。OIDC では IdP グループで付与されたロールの中からだけ選べる | Must | 充足 | 本番設定・認証なしで任意の API が 401 | DD03 §2.3、`tste.py:133-148` | `test_decisions.py`、`services/api/tests/auth/test_gates.py` |
| FR-TSTE-01.6 | `/project`（旧チーム探し）はサーバーで `/tste/scenarios` へ転送し、関係の強さで人を採点する旧画面を出さない（HC-R1） | Must | 充足 | `/project` を開くと `/tste/scenarios` に移る | [基本設計 03 SC-TSTE-10](../basic-design/03_screens.md) | なし |
| FR-TSTE-01.7 | パスの run_id・dataset_id が 65 文字以上でも、500 ではなく決まったエラーで応答する | Should | 未充足（未検証） | 65 文字の run_id で 4xx が返る | DD03 §13 の 2（run_id・dataset_id を監査の Identifier に切り詰めずに渡す） | なし |

### TSTE-02 シナリオの生成と比較（S1〜S3）

| 項目 | 内容 |
|---|---|
| 概要 | 必須条件を満たすチームの案を決まった手順で探し、目的ごと（S1 Delivery・S2 Balanced・S3 Growth）に 1 案ずつ出し、判定・Role ごとの担当・目的別の指標で並べて比べる |
| 利用者とロール | PL、Staffing |
| 画面 | SC-TSTE-01 `/tste/scenarios`（UI-06） |
| API | `POST /api/v1/tste/datasets/{id}/scenarios`、`GET /api/v1/tste/scenarios/{run_id}` |
| スイッチ | なし（常時） |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TSTE-02.1 | 各 Role について、必須 Role の担当・本人の利用許可（目的 `scenario_comparison`）・Hard スキルの根拠・稼働・Hard のルール・レビュー担当・Stretch の 7 種の必須条件を評価し、結果を「満たす・確認待ち・承認待ち・満たさない」の 4 つで出す | Must | 充足 | デモのデータで案ごとに条件の評価が 4 値で出る | [基本設計 02 §2.2.2](../basic-design/02_functions_and_flows.md)、DD03 §6.1、`tste/domain/constraints.py:397-460` | `test_constraints.py` |
| FR-TSTE-02.2 | 根拠が無い・未検証・期限切れ・水準が「不明」のスキルは「確認待ち」とし、「能力不足」（満たさない）とは扱わない。満たさないのは、検証済みの根拠がすべて要求水準未満のときだけ（HC-T4） | Must | 充足 | 根拠 0 件の人の Hard スキルが PENDING_CONFIRMATION になり、FAILED にならない | DD03 §6.1 の 3〜4、`constraints.py:106-135, 239-241` | `test_constraints.py::test_no_evidence_record_is_pending_not_failed`、`test_unknown_evidence_is_pending_and_never_called_lacking`、`test_expired_evidence_is_pending_reconfirmation` |
| FR-TSTE-02.3 | 案の判定は件数だけで決め、満たさないものが 1 件でもあれば「実行不可」、承認待ちがあれば「承認待ち」、確認待ちがあれば「確認つきで実行可」、どれも無ければ「実行可」とする。高い指標で満たさないものを打ち消す経路を持たない（HC-T4） | Must | 充足 | 指標が最良でも FAILED が 1 件ある案は infeasible | DD03 §6.1 の 10、`constraints.py:381-388` | `test_constraints.py::test_no_failure_is_ever_offset_by_anything_else` |
| FR-TSTE-02.4 | 満たさない条件を 1 件でも含むチームは、生成の段階で捨て、画面に出さない | Must | 充足 | 探索が違反チームを返しても、結果のシナリオに含まれない | DD03 §6.3 の 10、`tste/domain/generate.py:194-195` | `test_generation.py::test_teams_violating_hard_constraints_are_discarded_even_if_search_returns_them` |
| FR-TSTE-02.5 | Soft のスキルは充足の表示にだけ載せ、合否には入れない | Must | 充足 | Soft スキルが未充足でも feasibility が変わらない | DD03 §6.1 の 2、`constraints.py:444-445` | `test_constraints.py` |
| FR-TSTE-02.6 | 探索は決まった手順の有界の深さ優先探索とし、乱数は `"{seed}:{重みの名前}"` で初期化して同点の並びを決めるだけに使う。OR-Tools・LLM は使わない（ADR-012） | Must | 充足 | 同じ入力・同じ seed で 2 回生成し、時間を除いたメタデータとシナリオが一致する | DD03 §6.3、`tste/domain/search.py:157-203, 185` | `test_generation.py::test_reproducible_for_same_snapshot_and_seed`、`test_api.py::test_same_seed_gives_the_same_snapshot_and_scenarios` |
| FR-TSTE-02.7 | 探索の上限は時間 10 秒、節点の予算 40,000（重みごとに 13,333）、重みごとに解 8 個までとし、時間切れの案には「探索が時間内に完了していないため暫定案です（最適性は保証されません）」を付ける | Must | 充足 | 時間上限を小さくすると provisional の案と SOLVER_TIMEOUT が出る | DD03 §11、`tste/domain/scenario.py:63-65` | `test_generation.py`（タイムアウト・PoV 規模 10 秒以内） |
| FR-TSTE-02.8 | 目的別の指標（必須 Role の充足、検証済みスキルの充足、確認待ちの数、ピークの稼働、兼務の人数、拠点をまたぐ依存、承諾待ちの支援時間、Stretch の数など 12 項目）を並べるだけで、1 つの点数にまとめない。非劣解（パレート）から目的ごとに 1 案を選ぶ（HC-T1） | Must | 充足 | 応答に総合点・順位・推奨の項目が無い | DD03 §6.2・§6.3 の 12〜13、`tste/domain/pareto.py:6-34`、`metrics.py:39-130` | `test_generation.py::test_output_has_no_person_score_ranking_or_relationship_fields`、`test_api.py::test_responses_carry_no_person_scores_rankings_or_relationship_fields` |
| FR-TSTE-02.9 | 人ごとの総合点、性格・適性の点数、成功の確率、人どうしの順位を、スキーマ・API・画面のどこにも持たない（HC-T1）。画面は総合スコア・順位・推奨・★を出さない | Must | 充足 | 禁止語の試験と画面の試験が通る | [基本設計 03 SC-TSTE-01](../basic-design/03_screens.md)、DD03 §10 | `test_schema_forbidden_fields.py`、`tste-scenario-studio.test.tsx` |
| FR-TSTE-02.10 | S3 Growth は、本人が「比較に使ってよい」と公開した Stretch を含む案からだけ選び、出せないときは理由（公開した希望が無い／Stretch を許す Role が無い／支援者がいない）を出す。公開しないことで他の案が出なくなることはない（HC-T6） | Must | 充足 | 公開 0 件のデータで S1・S2 は出て、S3 は NO_CONSENTED_PREFERENCE | DD03 §6.3 の 13、`generate.py:66-81` | `test_generation.py::test_growth_needs_a_disclosed_wish_but_neutral_scenarios_still_exist` |
| FR-TSTE-02.11 | 同じ構成（Role と担当の組）の案を重ねて出さず、同じチームが複数の目的に選ばれたときは目的を束ねて 1 案にする | Should | 充足 | 3 目的が同じ構成なら案は 1 つで purposes が 3 つ | DD03 §6.3 の 10・13 | `test_generation.py`（重複チーム排除） |
| FR-TSTE-02.12 | 通常配置と Stretch 配置で同じ (Role, 人) の組が見つかったとき、両者を区別して扱う | Could | 一部 | 生成の重複除去と scenario_id は is_stretch を見ず、決定の Override 判定は見る。基準が揃っていない | DD03 §13 の 7、`generate.py:57-63, 190-192`、`tste/domain/decision.py:145-146` | なし |
| FR-TSTE-02.13 | 説明文はテンプレートで作り（理由・利点・トレードオフ・不確実性・ほかの案との違い・根拠・データの時点）、「探索範囲は限定的です。全体最適や将来の成果は保証しません」を常に添える。LLM は使わない | Must | 充足 | どの案の uncertainties にもこの文がある | DD03 §6.6、`tste/domain/explain.py:86-154` | `test_generation.py`（説明） |
| FR-TSTE-02.14 | 実行ごとに入力のハッシュ・規則の版 `tste-rules-3`・探索の版 `tste-search-1`・seed・設定・適用済みの出来事・元の実行・秘匿化済みの入力を残す（HC-T7） | Must | 充足 | `StoredRun` に上の項目がある。入力か seed を変えるとハッシュが変わり、時間上限だけ変えても変わらない | DD03 §6.15、`tste/domain/snapshot.py:9-23` | `test_generation.py::test_snapshot_changes_when_inputs_or_seed_change`、`test_time_limit_is_excluded_from_snapshot` |
| FR-TSTE-02.15 | 保存した実行のデータから、残したハッシュを再計算して一致を確かめられる | Could | 未充足 | ハッシュは秘匿化前のデータで計算し、保存は秘匿化後なので再計算は一致しない。再構成はカタログの今のコードに依存する | DD03 §13 の 4・5 | なし |
| FR-TSTE-02.16 | `app/tste/` のコードは標準ライブラリ・pydantic・`app.tste.*` だけを import し、RelationshipProfile・relationship_strength・InteractionEvent・NetworkHealth・Recommendation・グラフの投影を読まない（HC-T2） | Must | 充足 | import の許可リストの試験が通り、`relationship_strength` の文字列が無い | DD03 §10、`tste/__init__.py` | `test_boundary.py`、`test_schema_forbidden_fields.py` |
| FR-TSTE-02.17 | 人のデータは職務の参照だけを持ち、年齢・性別・国籍・民族・健康・家族・私的な相談・性格や感情の推定を、スキーマ・API・取り込み・プロンプトのどこにも持たない（HC-T3） | Must | 充足 | 禁止フィールド名・禁止の列挙値が無い | DD03 §10、`tste/domain/models.py:105-113`、`enums.py:89-95` | `test_schema_forbidden_fields.py::test_no_forbidden_field_names`、`test_no_forbidden_enum_values` |
| FR-TSTE-02.18 | 禁止語の試験は、本人の申告・稼働・再計画・手動編集・資産・画面向けのモデルも対象に含める | Should | 一部 | `personal.py`・`capacity_plan.py`・`replan.py`・`edit.py`・`assets.py`・`views.py`・`personal_views.py` が対象外 | DD03 §13 の 15、`tests/tste/test_schema_forbidden_fields.py:43-66` | `test_schema_forbidden_fields.py` |
| FR-TSTE-02.19 | 実行の応答 `person_inputs` には、画面に要る最小限の本人申告だけを入れる | Should | 一部 | `GET /scenarios/{run_id}` が、秘匿化済みとはいえ公開中の希望と全 Offer・全依頼を返す（PL・Staffing に限る）。意図どおりか未確認 | DD03 §13 の 17、`tste/application/views.py:85` | なし |
| FR-TSTE-02.20 | 画面は「案は決まった手順の探索で作ります（AI が配置を決めることはありません）。」を出し、「実行可能」は全条件が確認済みのときだけ出す | Must | 充足 | 確認待ちのある案に「実行可能」の表示が無い | 基本設計 03 SC-TSTE-01、[DD07 §3.1](../detailed-design/07_web_team_design_screens.md) | `tste-scenario-studio.test.tsx`、`tste-scenario-conditions.test.tsx`、`tests/e2e/tste-demo.spec.ts` |

### TSTE-03 拡張シナリオ（S4・S5・S6）

| 項目 | 内容 |
|---|---|
| 概要 | S4 Opportunity（チーム外の支援・資産を取り込む）、S5 Resilience（副担当を置く）、S6 Re:Align（人を替えず運営を見直す介入案）を追加で出す |
| 利用者とロール | PL、Staffing |
| 画面 | SC-TSTE-01 `/tste/scenarios` の中のタブ。専用画面 UI-16 `/collaboration/realign` は承認待ち（ADR-023 T-3） |
| API | TSTE-02 と同じ |
| スイッチ | `NETWORK_COMPASS_TSTE_V3_SCENARIOS`（F-S46、既定 OFF） |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TSTE-03.1 | スイッチが OFF のとき、S1〜S3 の結果は ON のときと変わらず、S4〜S6 を出さない | Must | 充足 | OFF で生成した結果に opportunity・resilience・realign が無く、S1〜S3 が同じ | DD03 §6.8 | `test_extended.py`、`test_realign.py`（フラグ OFF で不変） |
| FR-TSTE-03.2 | S4 は、チーム外の Offer の種類数と再利用できる資産の種類数の合計が多い案を、必須条件を満たした候補すべてから選ぶ（2026-12-28、ADR-025。S1〜S3 の非劣解には限らない。S1〜S3 の選択は変えない）。合計が 0 しか無ければ「チーム外の支援（Expert・再利用できる資産）を取り込める組合せがありません」として出さない。承諾前の支援は確定時間に数えない | Should | 充足 | 外部支援の無いデータで S4 が unavailable | DD03 §6.8、`tste/domain/extended.py:98-133` | `test_extended.py` |
| FR-TSTE-03.3 | S5 は、必須条件を満たす副担当を置ける案を選び（2026-12-28、ADR-025: 候補すべてから選ぶ。副担当は、その案で既に担う時間に足しても上限に収まる人だけ）、副担当は評価・稼働に数えず、判断の確認の枠にも入れない。副担当を置ける Role が無ければ出さない | Should | 充足 | S5 の案の feasibility と稼働が副担当の有無で変わらない | DD03 §6.8、`extended.py:42-77, 135-162` | `test_extended.py`（決定スロットに副担当を含めない） |
| FR-TSTE-03.4 | S6 は今のチームの構成を変えず、同期時間・決定の記録・完了の定義・レビュー枠・レビュー担当・承諾済み支援・資産の再利用の介入だけを出す。効果は方向と「仮説」（hypothesis）だけで数値を出さない | Must | 充足 | S6 の期待効果に数値が無く confidence が常に hypothesis | DD03 §6.8、`tste/domain/realign.py:68-205` | `test_realign.py::test_effects_are_directions_labelled_as_hypotheses_never_numbers` |
| FR-TSTE-03.5 | S6 は、今のチームが無い・今のメンバーが除外されている・今のチームに必須条件の違反がある・ピークの稼働が上限を超えるとき、理由を付けて出さない | Must | 充足 | 各条件で unavailable と理由コードが出る | DD03 §6.8、`realign.py:219-301` | `test_realign.py` |
| FR-TSTE-03.6 | 再利用が許可されていない資産は、名前・所有者を出さず匿名の参照（`asset-ref-` ＋ 8 桁）だけにし、許可が不明（UNKNOWN）の資産を許可扱いにしない。資産は必須条件を通さない | Must | 充足 | BLOCKED の資産名が API・書き出し・監査に出ない | DD03 §6.8、`tste/domain/assets.py:25-47` | `test_assets.py::test_unknown_is_never_read_as_permitted`、`test_an_asset_never_makes_a_constraint_pass` |
| FR-TSTE-03.7 | S4・S5・S6 を個別に有効・無効にできる | Could | 未充足 | 1 つのスイッチが 3 つをまとめて切り替える | DD03 §13 の 9、`tste/application/scenario_service.py:152-153` | なし |
| FR-TSTE-03.8 | S6 の見直しをチームで記録して進める専用画面（Re:Align Workspace、UI-16）を持つ | Could | 承認待ち | ADR-023 T-3（T-1 の後）が承認されるまで作らない。今は TSTE-03 のタブと `/collaboration` の案内だけ | [基本設計 02 §5.1](../basic-design/02_functions_and_flows.md)（DRF-09） | `collaboration-hub.test.tsx`（案内のみ） |
| FR-TSTE-03.9 | S6 の案を人に尋ねても、配置は何も行わない（HC-T5） | Must | 充足 | S6 の応答と記録に配置の書き込みが無い | DD03 §10 | `test_realign.py::test_a_person_can_be_asked_about_s6_but_nothing_is_placed` |

### TSTE-04 根拠ネットワークと差分

| 項目 | 内容 |
|---|---|
| 概要 | 案ごとに、Role・担当・スキル・根拠・支援・資産のつながりを読み取り専用で描き、2 案の違いだけを出す（どちらが良いかは出さない） |
| 利用者とロール | PL、Staffing |
| 画面 | SC-TSTE-01 の中の UI-14、SC-TSTE-02 の差分、SC-TSTE-05 の要求能力マップ |
| API | `GET /api/v1/tste/scenarios/{run_id}/capability-graph`、`GET /api/v1/tste/capability-graph/diff` |
| スイッチ | `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`（F-CG、既定 OFF。OFF ならルート自体が無く 404 `NOT_FOUND`） |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TSTE-04.1 | 投影の状態はすべてシナリオの評価から写し、制約を再計算しない。Role の状態はその Role の結果の最悪値（満たさない＞承認待ち＞確認待ち＞満たす）とする | Must | 充足 | 評価と投影の Role の状態が一致する | DD03 §6.12、`tste/domain/capability_graph.py:83-88, 226-524` | `test_capability_graph.py` |
| FR-TSTE-04.2 | 人と人を結ぶエッジを持たず、人は自分の Role と自分の根拠（検証済みのときだけ）にだけ結ぶ（HC-T2） | Must | 充足 | エッジの種類に人と人の組が無い | DD03 §6.12 の 5 | `test_capability_graph.py::test_people_are_only_linked_to_their_role_and_their_evidence` |
| FR-TSTE-04.3 | 水準が「不明」の根拠は「不明」と表示し、不足として描かない（HC-T4） | Must | 充足 | 不明の根拠のノードが UNKNOWN で、不足の印が無い | DD03 §10 | `test_capability_graph.py::test_an_unknown_level_is_shown_as_unknown_and_never_as_a_shortfall` |
| FR-TSTE-04.4 | 2 案の差分は、担当・制約状態・スキル・支援・資産・副担当の変化と、変わらない Role の数だけを出し、優劣・点数・順位を出さない。異なるデータセットの実行どうしは 422 `TSTE_GRAPH_DIFF_MISMATCH` で拒む | Must | 充足 | 同じ案どうしで差分なし、逆順で入れ替わる。応答に verdict・score が無い | DD03 §6.12、`tste/domain/capability_diff.py:206-260` | `test_capability_diff.py::test_a_difference_carries_no_verdict_score_or_rank` |
| FR-TSTE-04.5 | 投影には常に合成データの警告を付け、スナップショットのハッシュ・規則の版・投影の版 `capgraph-2` を載せる（HC-T7） | Should | 充足 | 応答の warnings に SYNTHETIC がある | DD03 §6.12 の 7、§11 | `test_capability_graph.py` |
| FR-TSTE-04.6 | 撤回された Offer は投影に出さない | Must | 充足 | 撤回後の投影に offer ノードが無い | DD03 §12 | `test_capability_graph.py` |
| FR-TSTE-04.7 | 投影・差分の閲覧は PL・Staffing だけに許し、閲覧を監査に残す | Must | 充足 | member で 403、監査に `capability_graph` | DD03 §2.2 #28・#30 | `test_capability_graph.py`、`test_capability_diff.py` |
| FR-TSTE-04.8 | 画面の根拠ネットワークと差分は読み取り専用で、書き込みの操作を持たない | Must | 充足 | 画面に送信・保存の操作が無い | DD07 §3.1 | `tste-capability-graph.test.tsx`、`tste-capability-diff.test.tsx`、`tste-requirement-map.test.tsx` |

### TSTE-05 補完の計画

| 項目 | 内容 |
|---|---|
| 概要 | 満たしていない Role×スキルごとに、その案が持つ補完（支援・資産・副担当・レビュー）と、ほかの案にある補完を並べる。依頼や配置は作らない |
| 利用者とロール | PL、Staffing |
| 画面 | SC-TSTE-01 の中の UI-15 |
| API | `GET /api/v1/tste/scenarios/{run_id}/capability-graph/complements` |
| スイッチ | `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`（F-CG） |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TSTE-05.1 | 「充足」以外の Role×スキル（支援つき Stretch・未割当・Soft を含む）を不足とし、不足ごとにその案の補完（SUPPORT・ASSET・BACKUP・REVIEW）と、同じ実行のほかの案にだけある補完を並べる | Should | 充足 | 不足ごとに here と elsewhere が出る | DD03 §6.12、`tste/domain/capability_plan.py:120-235` | `test_capability_plan.py` |
| FR-TSTE-05.2 | 補完の無い不足の数を数えて示す | Should | 充足 | `gaps_without_any_complement` が出る | 同上 | `test_capability_plan.py` |
| FR-TSTE-05.3 | 補完の計画は新しい依頼・副担当を作らず、判定も変えない。点数・順位・「最善」・相性の語を持たない | Must | 充足 | 計画の取得前後で依頼の件数と評価が変わらない | DD03 §6.12、`capability_plan.py:1-8` | `test_capability_plan.py::test_the_plan_has_no_score_rank_best_or_compatibility_vocabulary` |
| FR-TSTE-05.4 | 計画には合成データの警告と「判定していない」（NOT_JUDGED）の警告を付け、同じ入力から同じ計画を返す | Should | 充足 | 2 回取得して一致し、warnings が 2 つ | 同上 | `test_capability_plan.py`、`tste-capability-plan.test.tsx` |

### TSTE-06 チームを手で組み替えて評価

| 項目 | 内容 |
|---|---|
| 概要 | 担当を手で入れ替えた案を、その場で必須条件に照らして評価する。保存しない |
| 利用者とロール | PL、Staffing |
| 画面 | SC-TSTE-01 `/tste/scenarios`、SC-TSTE-04 `/tste/decisions` |
| API | `POST /api/v1/tste/scenarios/{run_id}/evaluate-team` |
| スイッチ | なし |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TSTE-06.1 | 手で組み替えた案を、その実行を作ったときのデータで TSTE-02 と同じ必須条件に照らして評価し、結果を返す | Must | 充足 | 担当を外すと必須 Role の違反が出る | DD03 §6.10・#9 | `test_policy_and_edit.py`（手動編集の判定） |
| FR-TSTE-06.2 | 評価は何も保存しない（実行・判断・監査以外の行を作らない） | Must | 充足 | 呼ぶ前後で保存された実行・判断の件数が同じ | DD03 #9 | `test_api.py::test_evaluate_team_blocks_a_violating_edit_and_never_saves_anything` |
| FR-TSTE-06.3 | 同じ Role に 2 人、知らない Role・人を入れた案は 422 `TSTE_INVALID_REQUEST` で拒む | Should | 充足 | 重複の案で 422 | DD03 #9 | `test_api.py` |
| FR-TSTE-06.4 | 生成の条件として、重み（0〜5）・ピーク稼働の上限（0 より大きく 1.5 以下）・検証済みのみ・特定の人の固定（pin）・除外・今のチームの固定を指定でき、矛盾する指定は 422 で拒む | Should | 充足 | 同じ Role に 2 つの pin で 422 | DD03 #6、§11 | `test_policy_and_edit.py`、`test_whatif_extension.py` |

### TSTE-07 再計画（What-if）

| 項目 | 内容 |
|---|---|
| 概要 | 「メンバーが不在」「需要が増えた」など 10 種の出来事を入れて計算し直し、今のチームへの影響・代わりの支援・案の変化を出す |
| 利用者とロール | PL、Staffing |
| 画面 | SC-TSTE-02 `/tste/replanning` |
| API | `POST /api/v1/tste/scenarios/{run_id}/recompute` |
| スイッチ | なし（差分の一部は F-CG） |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TSTE-07.1 | 出来事は 10 種（メンバー不在、需要増、勤務地の変更、Stretch の公開、レビュー不能、同期時間の変更、根拠の期限切れ、資産の再利用許可の欠落、支援の承諾待ちへの戻し、協働の課題）とし、知らない人・Role・Offer・資産を指す出来事は 422 で拒む | Must | 充足 | 10 種それぞれで再計算でき、未知の参照で 422 | DD03 §6.7、`tste/domain/replan.py:126-284` | `test_replan.py`、`test_whatif_extension.py` |
| FR-TSTE-07.2 | 再計算は元の実行を変えず、元の実行の出来事と今回の出来事を積み重ねた新しい実行（元の実行 ID つき）を作る | Must | 充足 | 元の実行の内容が再計算の前後で同じ | DD03 §6.7 | `test_replan.py`（元データ不変） |
| FR-TSTE-07.3 | 今のチームがあるとき、変わった必須条件・影響を受ける Role・代わりの専門家（本人と不在者を除く）・追加のレビュー要件・支援できる人がいない不足を出す。代わりの支援には「承諾が必要」と明記する | Must | 充足 | 不在の出来事で影響 Role と expert_options が出る | DD03 §6.7、`replan.py:370-532` | `test_replan.py`、`tste-replanning-studio.test.tsx` |
| FR-TSTE-07.4 | 根拠の期限切れは「確認待ち」として扱い、「能力不足ではない」と画面に書く（HC-T4） | Must | 充足 | skill_evidence_stale のあと該当スキルが PENDING_CONFIRMATION | DD03 §6.7 | `test_whatif_extension.py::test_stale_evidence_reads_as_unconfirmed_never_as_unable` |
| FR-TSTE-07.5 | 案ごとの変化を「現れた・消えた・変わった・同じ」で出し、どちらが良いかは出さない | Should | 充足 | diff に APPEARED 等が出て、評価語が無い | DD03 §6.7、`tste/domain/diff.py:62-112` | `test_policy_and_edit.py`、`test_replan.py` |
| FR-TSTE-07.6 | 画面は「この画面は変更の影響を示すだけで、配置の変更や確定は行いません。」を出す（HC-T5） | Must | 充足 | 画面にこの文がある | 基本設計 03 SC-TSTE-02 | `tste-replanning-studio.test.tsx`、`tste-whatif-extension.test.tsx` |
| FR-TSTE-07.7 | 再計算は同じ入力と seed で同じ結果になり、デモの規模で 10 秒以内に終わる | Should | 充足 | 2 回の再計算の結果が一致 | DD03 §12 | `test_replan.py`（再現性・10 秒） |
| FR-TSTE-07.8 | 画面を開くたびに余分な実行を作らない | Could | 一部 | `/tste/scenarios` と `/tste/replanning` がそれぞれ実行を作るため、両方を開くと監査と KPI の生成回数が 2 増える | DD07 §8 の 4 | なし |

### TSTE-08 稼働の見通し

| 項目 | 内容 |
|---|---|
| 概要 | 案ごとに、週ごとの需要と許可された時間の合計、Role ごとの時間、ピーク週、決まった型の調整候補を出す。人ごとの数字は出さない |
| 利用者とロール | PL、Staffing |
| 画面 | SC-TSTE-03 `/tste/capacity`（UI-29） |
| API | `GET /api/v1/tste/scenarios/{run_id}/capacity?scenarioId=` |
| スイッチ | なし |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TSTE-08.1 | 案件の期間を開始日から 7 日ずつ（最大 60 週）に区切り、週ごとに需要（期間の重なる Role の時間の合計）と担当者の許可された時間の合計を出す | Must | 充足 | デモの期間（2026-11-16〜2027-01-31）で週の行が出る | DD03 §6.11、`tste/domain/capacity_plan.py:85-160` | `test_capacity_plan.py` |
| FR-TSTE-08.2 | 需要が許可された時間を超える週は、空きの登録が無い人がいれば「不明」とし、いなければ「ピーク」とする。未計測を 0 とも無制限とも扱わない（HC-T4） | Must | 充足 | 空き未登録の人がいる週が unknown で peak にならない | DD03 §6.11、`capacity_plan.py:107-109` | `test_capacity_plan.py::test_unmeasured_hours_make_a_week_unknown_not_a_peak` |
| FR-TSTE-08.3 | ピークの週には、時期をずらす・レビューを分ける・承諾済みの支援で補う、の決まった 3 種の調整候補だけを出し、効果の数字を出さない。決めるのは人 | Must | 充足 | 候補の kinds が 3 種で数値の項目が無い | DD03 §6.11、`capacity_plan.py:23` | `test_capacity_plan.py` |
| FR-TSTE-08.4 | 人ごとの稼働率・人の名前・「高負荷」・休暇を API にも画面にも出さない | Must | 充足 | 応答と画面に人の ID・名前・割合が無い | 基本設計 03 SC-TSTE-03 | `test_capacity_plan.py`、`tste-capacity.test.tsx` |
| FR-TSTE-08.5 | Role ごとに、需要・割り当てた時間・承諾済みの支援・承諾待ちの支援を分けて出す | Should | 充足 | Role の行に accepted と pending が別にある | DD03 §6.11 の 4 | `test_capacity_plan.py` |
| FR-TSTE-08.6 | 複数案件のデータセットでは、すべての案件の期間を週表に含める | Should | 未充足 | 先頭の案件の期間しか見ないので、`demo-extended`（3 案件）の案件 2・3 の大半が出ない | DD03 §13 の 6、`tste/application/capacity_service.py:21` | なし |

### TSTE-09 判断の記録と確認（Decision Log）

| 項目 | 内容 |
|---|---|
| 概要 | 人が案を「推薦・保留・却下・変更依頼」として記録し、推薦は PL・Staffing・各メンバーの確認を集める。AI 案と違う構成（Override）は理由が必須。配置は確定しない |
| 利用者とロール | 記録: PL、Staffing。確認: PL、Staffing、メンバー本人 |
| 画面 | SC-TSTE-04 `/tste/decisions`、SC-TSTE-07 `/tste/me` |
| API | `GET/POST /api/v1/tste/scenarios/{run_id}/decisions`、`POST /api/v1/tste/decisions/{id}/confirmations`、`GET /api/v1/tste/me/decisions` |
| スイッチ | なし |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TSTE-09.1 | 判断の種類は推薦・保留・却下・変更依頼の 4 つとし、推薦だけが確認を集め、ほかは「記録」の状態だけを持つ | Must | 充足 | 保留を記録すると状態が recorded で確認の枠が無い | DD03 §6.10、§8.2 | `test_decisions.py` |
| FR-TSTE-09.2 | 推薦する構成に必須条件の違反が 1 件でもあれば、記録を 422 `TSTE_DECISION_BLOCKED` で拒み、何も保存しない（HC-T4） | Must | 充足 | 違反のある Override の推薦が 422 で、判断の件数が増えない | DD03 §6.10、`tste/application/decision_service.py:109-111` | `test_decisions.py::test_an_override_that_breaks_required_conditions_is_refused_and_not_stored` |
| FR-TSTE-09.3 | AI 案と構成が違う推薦（Override）は理由（1〜1000 文字）を必須とし、前後の構成・変更点・判定を残す（HC-T5） | Must | 充足 | 理由なしの Override が 422、理由ありで before/after が保存される | DD03 §6.10、`decision_service.py:118-138` | `test_decisions.py::test_override_stores_the_diff_and_requires_a_reason` |
| FR-TSTE-09.4 | 推薦の確認の枠は PL・Staffing・担当メンバー各人とし、記録した PL・Staffing の枠は自動で「確認」にする。枠ごとに最新の回答が勝ち、過去の回答も消さずに残す（HC-T7） | Must | 充足 | 同じ枠に確認→辞退と送ると状態が辞退になり、2 行とも残る | DD03 §6.10、`tste/domain/decision.py:149-184` | `test_decisions.py::test_recommendation_waits_for_every_required_confirmation`、`test_confirmations_are_kept_not_overwritten` |
| FR-TSTE-09.5 | メンバーは自分の枠（`member:{自分}`）にだけ答えられ、ほかの人・ほかのロールの枠への回答は 422 で拒む | Must | 充足 | member が他人の枠に送ると「a member can only answer for themselves」 | DD03 §6.10、`decision_service.py:168-179` | `test_decisions.py` |
| FR-TSTE-09.6 | OIDC で本人確認したメンバーも、自分の推薦の枠に確認・辞退を記録できる | Must | 一部（未検証） | 枠の照合が仮名の subject（`u-…`）を使い、枠は人の ID（`member:{person_id}`）なので、OIDC のメンバーは自分の判断が見えても確認を拒まれると読める。OIDC×確認の試験が無い | DD03 §13 の 1、`decision_service.py:176`、`api/routes/tste.py:486-494` | なし |
| FR-TSTE-09.7 | 全員が確認しても状態は「記録上の合意」で、配置は確定せず、人事・配置の仕組みへ書かない。「配置を確定する」操作を持たない（HC-T5） | Must | 充足 | API に配置の書き込みのルートが無い。応答の `noExternalWrite` が真 | DD03 §10、`decision.py:1-5` | `test_decisions.py::test_no_route_can_write_to_staffing_or_confirm_a_placement`、`tste-decisions.test.tsx` |
| FR-TSTE-09.8 | 満たしていない条件（確認待ちなど）は、合意の後も判断に残して表示し続ける | Must | 充足 | 確認待ちのある案を推薦し全員が確認しても open_conditions が残る | DD03 §6.10 | `test_decisions.py` |
| FR-TSTE-09.9 | 判断の時点の評価はその実行を作ったときのデータで行い、その旨が分かるようにする | Should | 一部 | 実行の後に承諾された支援は判断時の評価に反映されないが、画面にその説明が無い | DD03 §13 の 10、[基本設計 02 §2.2.5](../basic-design/02_functions_and_flows.md) | なし |
| FR-TSTE-09.10 | 画面は「人事・Staffing システムには何も書き込まず、配置の確定もしません。」を出し、理由の欄に健康・家庭・面談内容・性格の推測を書かないよう示す（HC-T3） | Must | 充足 | 画面にこれらの文がある | 基本設計 03 SC-TSTE-04 | `tste-decisions.test.tsx` |
| FR-TSTE-09.11 | 判断の記録とそれに伴う自動確認は、どちらも保存されるか、どちらも保存されないかのどちらかになる | Should | 未充足 | 保存ごとに commit するので、間で失敗すると確認の無い判断が残りうる | DD03 §13 の 18 | なし |
| FR-TSTE-09.12 | 確認済み・辞退済みの枠に対して、画面が答え直しの扱いを明示する | Could | 一部（要確認） | 画面は回答済みでも「確認する／辞退する」を出す。サーバーは答え直しを受け付ける（最新が勝つ）が、画面での説明が無い | DD07 §8 の 6 | なし |

### TSTE-10 支援の依頼・回答・取り消し

| 項目 | 内容 |
|---|---|
| 概要 | 案の不足を埋めるため、専門家が申し出た支援（Offer）に依頼を送る（目的と必要な日を任意で添える）。専門家本人が承諾・辞退し、送った人は取り消せる |
| 利用者とロール | 送信・取り消し: PL、Staffing。回答: 専門家本人（member） |
| 画面 | SC-TSTE-01 `/tste/scenarios`（UI-27 送信側）、SC-TSTE-07 `/tste/me`（UI-27 受信側） |
| API | `GET/POST /api/v1/tste/scenarios/{run_id}/support-requests`、`POST …/support-requests/{request_id}/withdraw`、`GET /api/v1/tste/me/support-requests`、`POST /api/v1/tste/me/support-requests/{id}/answer` |
| スイッチ | なし |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TSTE-10.1 | 依頼の相手は、本人が申し出た支援（Offer）だけから選び、関係データから専門家を探さない（HC-T2） | Must | 充足 | 依頼の作成に offer_id が必須で、関係の表を読まない | DD03 §6.4、`tste/domain/models.py:192-209` | `test_boundary.py`、`test_personal.py` |
| FR-TSTE-10.2 | 1 件の時間は 0 より大きく 20 時間/週までとし、専門家が申し出た上限から承諾済み・承諾待ちの時間を引いた残りを超える依頼は拒む | Must | 充足 | 上限を超える依頼が「the expert's declared limit would be exceeded」で 422 | DD03 §6.4、`tste/application/personal_service.py:264-305` | `test_personal.py`（上限） |
| FR-TSTE-10.3 | 同じ Offer×Role で、辞退以外（承諾待ち・承諾済み）の依頼が既にあれば新しい依頼を拒む。取り消した依頼は数えない | Must | 充足 | 2 回目の依頼が 422、取り消した後は送れる | DD03 §6.4 の 4 | `test_personal.py`、`test_support_request_details.py` |
| FR-TSTE-10.4 | 依頼の目的は、レビュー（review）・設計の相談（design_advice）・立ち上げ（kickoff）・知識の引き継ぎ（knowledge_transfer）の決まった 4 値から任意で選び、自由記述を持たない（HC-T3） | Must | 充足 | 4 値以外や自由文の目的が 422 | DD03 §10、`tste/domain/personal.py:148-163` | `test_support_request_details.py::test_an_unknown_purpose_a_past_date_or_free_text_is_refused` |
| FR-TSTE-10.5 | 必要な日（needed_by）は任意とし、データの基準日より前の日は拒む | Should | 充足 | 過去の日で「the date it is needed by has already passed」 | DD03 §6.4 の 6 | `test_support_request_details.py` |
| FR-TSTE-10.6 | 回答できるのは Offer の専門家本人だけで、1 回だけとする。承諾は Offer が今も有効なときだけ。ほかの人には依頼が「存在しない」（404）と見せる（HC-T6） | Must | 充足 | 他人が回答すると 404、2 回目の回答が 422 | DD03 §6.4、`personal_service.py:228-260` | `test_personal.py::test_only_the_expert_can_answer_and_only_once` |
| FR-TSTE-10.7 | 支援の時間は、専門家が承諾した分だけを確定した時間に数え、承諾待ちは数えない。生成時に作る依頼の下書きは必ず承諾待ちとする（HC-T6） | Must | 充足 | 承諾前は support_hours_confirmed に入らず pending に入る | DD03 §6.1 の 11・§6.5、`constraints.py:470-477`、`tste/domain/assemble.py:59-67` | `test_personal.py::test_support_counts_only_after_the_expert_accepts`、`test_api.py::test_support_plan_is_pending_and_not_counted_as_confirmed` |
| FR-TSTE-10.8 | 取り消せるのは送った本人（ロールと操作者が一致）だけとし、承諾済みも取り消せ、辞退済みと取り消し済みは取り消せない。取り消すと時間を解放し、同じ組合せを再び送れる | Must | 充足 | 他の PL の取り消しが 404、辞退済みの取り消しが 422 | DD03 §6.4、§8.1、`personal_service.py:307-327` | `test_support_request_details.py` |
| FR-TSTE-10.9 | 取り消された依頼には回答できない | Must | 充足 | 取り消し後の回答が「the requester has withdrawn this request」 | DD03 §8.1 | `test_support_request_details.py` |
| FR-TSTE-10.10 | 受信側の画面は依頼した人の名前を出さず、案件・Role・時間・目的・期限だけを出す | Must | 充足 | `/tste/me` の依頼に依頼者名が無い | 基本設計 03 SC-TSTE-07 | `tste-my-page.test.tsx`、`tste-support-route.test.ts` |
| FR-TSTE-10.11 | 送信側の画面は、取り消しボタンを送った本人にだけ出し、取り消せない理由を伝える | Could | 一部 | ボタンは送った人以外にも出て、押すと「依頼を取り消せませんでした。」だけが出る | DD07 §8 の 7 | なし |
| FR-TSTE-10.12 | 依頼がどの案（実行・シナリオ）の不足に対応するかを記録し、送信時にその実行の内容と照合する | Could | 未充足 | 送信は現在のデータで検査し、実行の存在しか見ない。どの案の下書きかの記録が無い | DD03 §13 の 11 | なし |
| FR-TSTE-10.13 | デモで操作者 ID の無い PL どうしを、取り消しの送信者として区別する | Could | 未充足 | (None, pl) を同一人物とみなす（コードのコメントで意図と明記）。OIDC では仮名で区別される | DD03 §13 の 14 | なし |

### TSTE-11 本人の希望と支援の申し出

| 項目 | 内容 |
|---|---|
| 概要 | 本人が、挑戦したいスキル（Stretch）や働き方の希望を「比較に使ってよい」かどうか選んで保存・撤回し、支援の申し出（Offer）を作る・変える・撤回する。自分の活動履歴も見る |
| 利用者とロール | メンバー本人 |
| 画面 | SC-TSTE-07 `/tste/me` |
| API | `GET /api/v1/tste/me/profile`、`PUT /me/preferences`、`POST /me/preferences/revoke`、`POST/PUT /me/support-offers…`、`POST /me/support-offers/{id}/revoke`、`GET /me/activity` |
| スイッチ | なし |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TSTE-11.1 | 希望の既定は非公開とし、本人が「比較に使ってよい」と選び、期限内のときだけエンジンが使う（HC-T6） | Must | 充足 | 非公開の希望の中身を変えても生成結果が変わらない | DD03 §10、`models.py:184-189` | `test_generation.py::test_undisclosed_preference_content_does_not_change_results`、`test_personal.py::test_not_disclosing_never_blocks_a_scenario` |
| FR-TSTE-11.2 | 公開しないことで不利にならない（S3 が出ないだけで、ほかの案は作る）ことを画面に「公開しなくても、配置案で不利になりません。」と示す | Must | 充足 | 画面にこの文がある | 基本設計 03 SC-TSTE-07 | `tste-my-page.test.tsx` |
| FR-TSTE-11.3 | 希望の撤回は記録を残して次の実行から使わず、過去の実行は作ったときの写しを保つ | Must | 充足 | 撤回後の生成で S3 が消え、過去の実行の内容は変わらない | DD03 §8.3 | `test_personal.py::test_withdrawing_stops_use_from_the_next_run_and_shows_in_the_diff`、`test_each_run_keeps_the_declarations_it_was_made_with` |
| FR-TSTE-11.4 | 自由記述のキャリアの目標（5 件まで）はエンジンが読まず、実行の記録からも除く。未公開・撤回済みの希望は実行に中身を残さない | Must | 充足 | 保存した実行の入力に career_goals の文が無い | DD03 §6.15、`personal.py:82-107` | `test_personal.py::test_a_stored_run_carries_nothing_that_was_not_disclosed`、`test_what_a_person_writes_never_reaches_anyone_else` |
| FR-TSTE-11.5 | 希望の項目は、キャリアの目標 5 件まで、Stretch のスキル 10 件まで、希望するレビュー回数 0〜20、公開の期限（過去は不可）とし、知らないスキルは拒む | Should | 充足 | 11 件の Stretch が 422 | DD03 §11、`personal.py:75-78` | `test_personal.py` |
| FR-TSTE-11.6 | Offer は本人が作り、時間の上限（0 より大きく 20 時間/週以下）を約束済みの時間より下げられない。撤回すると新しい依頼・承諾はできず、撤回を戻す API は無い | Must | 充足 | 約束済み未満への変更が 422。撤回後の依頼が「not available」 | DD03 §6.4・§8.3、`personal_service.py:187-189` | `test_personal.py` |
| FR-TSTE-11.7 | 画面から Offer の内容（スキル・上限・期限）を変更できる | Could | 未充足 | API（`PUT /me/support-offers/{id}`）はあるが、画面には登録と撤回しか無い | DD07 §8 の 15 | なし |
| FR-TSTE-11.8 | 本人の画面は本人の分だけを扱う。OIDC では本人リンクで決まった人だけ、デモでは操作者 ID を必須とし、リンクが無ければ 403 `TSTE_PERSON_NOT_LINKED`、ID が無ければ 400 `TSTE_ACTOR_REQUIRED` | Must | 充足 | 他人の Offer の変更が 404 `TSTE_OFFER_NOT_FOUND` | DD03 §2.4、`tste.py:484-501` | `test_personal.py`、`services/api/tests/commands/test_tste_identity_links.py` |
| FR-TSTE-11.9 | 本人の活動履歴は、自分の操作者 ID の監査だけを新しい順に 1〜100 件（既定 50）出す | Should | 充足 | 他人の操作が履歴に出ない | DD03 #24 | `test_personal.py` |
| FR-TSTE-11.10 | 複数のデータセットで、同じ本人を正しく特定する | Could | 未充足 | 本人リンクにデータセットの列が無く、別データセットに同じ person_id が無ければ 404 | DD03 §13 の 13 | なし |
| FR-TSTE-11.11 | 本人の画面は、健康・家庭・相談の内容を書かないよう示す（HC-T3） | Must | 充足 | 画面にこの注意がある | 基本設計 03 SC-TSTE-07 | `tste-my-page.test.tsx` |

### TSTE-12 案件と Role の条件（Role Card）

| 項目 | 内容 |
|---|---|
| 概要 | 案件・Role・タスクの概要を読み、Role の必須スキルなどを編集する。データの書き出しもここから行う |
| 利用者とロール | 編集: PL、Staffing。閲覧: ＋T&O / HR |
| 画面 | SC-TSTE-05 `/tste/projects` |
| API | `GET /api/v1/tste/datasets/{id}/overview`、`PUT /api/v1/tste/datasets/{id}/roles/{role_id}` |
| スイッチ | なし（要求能力マップは F-CG） |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TSTE-12.1 | PL・Staffing は Role の必須スキル・確認水準・必須／任意・Stretch 可などを編集でき、Role の ID・案件・期間・絶対条件（Hard のルール）は変えられない | Must | 充足 | 期間を送っても変わらない | DD03 §6.14、`tste/application/project_service.py:24-35`、`role_cards.py` | `test_role_cards.py`、`tste-role-editor.test.tsx` |
| FR-TSTE-12.2 | 知らないスキル・重複したスキル・水準「不明」を要求にした Role Card は 422 で拒む（HC-T4） | Must | 充足 | 水準 unknown の要求が 422 | DD03 §6.14、`models.py:68-72` | `test_role_cards.py`、`test_domain.py::test_requirement_cannot_demand_unknown_level` |
| FR-TSTE-12.3 | 編集は以後の実行・概要・書き出しに効き、過去の実行は作ったときの Role Card を保つ（HC-T7） | Must | 充足 | 編集前の実行を再構成すると古い Card | DD03 §6.14 の 5 | `test_role_cards.py::test_a_run_keeps_the_cards_it_was_made_with` |
| FR-TSTE-12.4 | T&O / HR は概要を読めるが編集できない。メンバー・管理者は概要を読めない | Must | 充足 | tno_hr の PUT が 403 | DD03 §2.1 | `test_role_cards.py`、`tste-project-studio.test.tsx` |
| FR-TSTE-12.5 | 要求能力マップは人・点数・順位を持たない | Must | 充足 | マップに人のノードが無い | 基本設計 03 SC-TSTE-05 | `tste-requirement-map.test.tsx` |
| FR-TSTE-12.6 | 保存に失敗したとき、フォームを開いたまま理由を一覧で出す | Should | 充足 | 422 でフォームが閉じない | DD07 §3.5 | `tste-role-editor.test.tsx` |

### TSTE-13 データの書き出し

| 項目 | 内容 |
|---|---|
| 概要 | データセットを JSON、Role の CSV、根拠の CSV で書き出す。本人の希望は含めない |
| 利用者とロール | PL、Staffing |
| 画面 | SC-TSTE-05 `/tste/projects` |
| API | `GET /api/v1/tste/datasets/{id}/export?format=json\|roles_csv\|evidence_csv` |
| スイッチ | なし |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TSTE-13.1 | 書き出しの形式は JSON（既定）・Role の CSV（12 列）・根拠の CSV（9 列）の 3 つとし、それ以外は 422 で拒む | Should | 充足 | `format=xml` が 422 `INVALID_REQUEST` | DD03 #5、`tste/domain/io.py:16-40` | `test_api.py`（`:150-151`） |
| FR-TSTE-13.2 | 書き出しに本人の希望（Will・Career・Stretch）を含めない（HC-T6） | Must | 充足 | JSON の preferences が空 | DD03 §6.13、`scenario_service.py:117-121` | `test_api.py::test_export_never_includes_person_preferences` |
| FR-TSTE-13.3 | 資産は再利用が許可されたもの（USABLE）だけを書き出す | Must | 充足 | BLOCKED の資産が JSON に無い | DD03 §6.13 | `test_assets.py` |
| FR-TSTE-13.4 | 人の ID を含む根拠の CSV を取れるのは PL・Staffing だけで、書き出しを形式つきで監査に残す（HC-T7） | Must | 充足 | tno_hr の書き出しが 403、監査に `format:evidence_csv` | DD03 §2.2 #5 | `test_decisions.py::test_runs_views_and_exports_are_audited` |
| FR-TSTE-13.5 | 本番の Web では、書き出しも他の TSTE の経路と同じく本人の確認を通さずに中継しない | Must | 充足 | 2026-12-28 に直した。本番で本人の方式が無ければ 401 `AUTH_NOT_CONFIGURED` を返し、API に送らない（`apps/web/tests/tste-export-route.test.ts`） | [基本設計 02 §5.3](../basic-design/02_functions_and_flows.md)、[DD05 §3.4](../detailed-design/05_web_foundation.md)、`app/api/tste/datasets/[datasetId]/export/route.ts:11-46` | なし |
| FR-TSTE-13.6 | 書き出しの応答は形式に合う Content-Type とファイル名（`{dataset_id}.json` など）を付ける | Could | 充足 | Content-Disposition が付く | DD03 #5 | `test_api.py` |

### TSTE-14 Executive Overview（KPI）

| 項目 | 内容 |
|---|---|
| 概要 | 最新の実行の集計（案の数・範囲）と、記録された値（判断までの時間の中央値・支援の承諾の割合など）、まだ測っていない指標を数値なしで並べる |
| 利用者とロール | PL、Staffing、T&O / HR |
| 画面 | SC-TSTE-06 `/tste/overview` |
| API | `GET /api/v1/tste/datasets/{id}/kpi` |
| スイッチ | なし |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TSTE-14.1 | 試算の指標（提案した案の数、目的の種類数、検証済みスキルの充足の範囲、確認待ちの範囲、必須 Role 未充足の案の数）は最新の実行だけから出し、実行が無ければ数値を出さない（0 にしない） | Must | 充足 | 実行の無いデータセットで値が null | DD03 §6.13、`tste/domain/kpi.py:125-207` | `test_kpi.py`（run なしで数値なし） |
| FR-TSTE-14.2 | 記録の指標として、実行から最初の判断までの時間の中央値（標本数つき）、判断の件数、支援の承諾の割合（承諾÷回答済み）、回答までの時間の中央値を出す | Should | 充足 | デモで値と標本数が出る | DD03 §6.13 | `test_kpi.py`（中央値・受諾率） |
| FR-TSTE-14.3 | 支援の承諾の割合から、取り消された依頼を除く | Should | 未充足 | 承諾後に取り消した依頼も「承諾」に数える | [基本設計 02 §5.3](../basic-design/02_functions_and_flows.md)、DD03 §13 の 12、`kpi.py:174-180` | なし |
| FR-TSTE-14.4 | まだ測っていない 6 指標（配置調整にかかる時間、財務効果など）は数値なしで、測るために要ることだけを並べる | Must | 充足 | not_measured に数値の項目が無い | DD03 §6.13、`kpi.py:77-90` | `test_kpi.py::test_indicator_names_carry_no_person_scoring_vocabulary`、`tste-kpi-overview.test.tsx` |
| FR-TSTE-14.5 | 人の名前・自由記述・人ごとの数字を含めず、画面に「業務上の成果・実績ではありません。」と、母数が小さいうちは傾向として読まない旨を出す（HC-T1） | Must | 充足 | 画面にこれらの文がある | 基本設計 03 SC-TSTE-06 | `tste-kpi-overview.test.tsx` |
| FR-TSTE-14.6 | 判断はそのデータセットの実行に属するものだけを数える | Must | 充足 | 別データセットの判断が混ざらない | DD03 §6.13 | `test_kpi.py`（データセット分離） |

---

## 2. DFI 判断の流れ

ロール: `member`、`pl`、`peer_reviewer`、`sponsor`、`admin`（監査だけ）。権限表は `dfi/domain/governance.py:41-59`（[DD04 §1.2](../detailed-design/04_dfi_tci_journal_growth_backend.md)）。スイッチ `NETWORK_COMPASS_DFI`（既定 OFF）が無効なら、画面は「この環境では、判断フローはまだ有効になっていません。」だけを出して API を呼ばず、API のルートも無い。

段階（L1〜L4）の正式な権限・SLA・委任は DEC-06・ADR-018（Proposed）待ちで、今は合成の規則の写しで動く。判断の Brief・作業の依存・規則の写し（S-1b〜S-3b）は ADR-021（Proposed）のまま実装されている。

DFI 全体の禁止事項: このツールは判断を**記録**するだけで、承認しない。AI は承認も委任もしない。L4 は誰も記録できず、委任もできない。管理者は依頼の中身を見られない。

### DFI-01 判断の依頼を作る・出す

| 項目 | 内容 |
|---|---|
| 概要 | 問い・判断の種類・リスクの印・選択肢・資料・期限・目的・決まらないときの影響を書いた Decision Brief を下書きし、提出すると規則で段階（L1〜L4）を決める。取り下げ・取り消し・再提出もする |
| 利用者とロール | 依頼者（member・pl・peer_reviewer・sponsor） |
| 画面 | SC-DFI-01 `/dfi`（UI-03） |
| API | `POST /api/v1/dfi/requests`、`POST /dfi/requests/{id}/submit・withdraw・cancel・resubmit`、`GET /dfi/sources` |
| スイッチ | `NETWORK_COMPASS_DFI`（F-DFI） |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DFI-01.1 | 依頼は、問い（1〜500 文字）・判断の種類・リスクの印（契約・予算・人事・個人データ・セキュリティ）・選択肢（5 件まで、重複不可）・資料（10 件まで、重複不可）・目的・決まらないときの影響・期限（タイムゾーンつき）を持ち、下書き（版 1）として作る | Must | 充足 | 6 つの選択肢で 422 | DD04 §1.4.2、`dfi/domain/request.py:18-48` | `services/api/tests/dfi/test_flow.py`、`test_brief_fields.py`、`dfi-brief-fields.test.tsx` |
| FR-DFI-01.2 | 依頼に付けられる資料は、自分のロールが読めるものだけとし、読めない・存在しない資料は区別せず 422 `DFI_SOURCE_NOT_AVAILABLE` で拒む | Must | 充足 | 読めない資料 id で 422 | DD04 §1.3.3、`dfi/domain/sources.py:60-70` | `test_sources.py`、`dfi-sources.test.tsx` |
| FR-DFI-01.3 | 提出のとき、判断の種類と提出日（UTC）に当てはまる規則で段階を決める。リスクの印が 1 つでもあれば規則に関係なく L4（厳しい方が勝つ） | Must | 充足 | 契約の印のある依頼が L4・`security_or_contract_gate` | DD04 §1.6.1、`dfi/domain/policy.py:71-114` | `test_policy.py` |
| FR-DFI-01.4 | 当てはまる規則が無い（方針未定義）、または段階・担当が食い違う（方針の衝突）ときは「方針の見直しが要る」とし、いちばん低い段階とは読まない | Must | 充足 | 規則の無い種類で `needs_policy_review`・`policy_undefined` | DD04 §1.6.1 の 3〜4 | `test_policy.py` |
| FR-DFI-01.5 | 状態は下書き・レビュー待ち・情報待ち・エスカレーション中・合意を記録・辞退を記録・取り下げ・取り消しの 8 つとし、遷移は下書き→レビュー待ち／取り消し、レビュー待ち→情報待ち／エスカレーション中／合意／辞退／取り下げ、情報待ち→レビュー待ち（再提出）／取り下げ、エスカレーション中→情報待ち／合意／辞退／取り下げだけを許し、ほかは 409 `DFI_INVALID_TRANSITION` | Must | 充足 | レビュー待ちからの取り消しが 409 | DD04 §1.6.5、`dfi/domain/flow.py:29-43` | `test_flow.py` |
| FR-DFI-01.6 | 提出・取り下げ・取り消し・再提出は依頼者本人だけができ、見えるが依頼者でない人は 403 `DFI_ACTOR_NOT_PERMITTED` | Must | 充足 | 担当の PL が提出すると 403 | DD04 §1.5.2 #9〜#12 | `test_flow.py`、`test_service.py` |
| FR-DFI-01.7 | 再提出は情報待ちのときだけでき、版を 1 上げ、分類し直し、差し戻しの理由を消す | Must | 充足 | 再提出後に revision=2・reviewNote=null | DD04 §1.5.2 #12 | `test_flow.py`、`dfi-workspace.test.tsx` |
| FR-DFI-01.8 | 期限が過去の依頼の作成・再提出を拒むか、少なくとも警告する | Could | 未充足 | 期限の検証が無く、過去の期限でも作れる | DD04 §1.12 の 11 | なし |
| FR-DFI-01.9 | 状態に「承認」の語を使わず、画面に「ここでの『合意』や『見送り』は判断の記録であり、正式な承認ではありません。」を出し、選択肢は「同格に並べています。このツールは、どれが推奨かを決めません。」とする。点数・割合・バーを出さない | Must | 充足 | 画面にこの文があり、推奨の印が無い | [基本設計 03 SC-DFI-01](../basic-design/03_screens.md)、[DD08 §1](../detailed-design/08_web_work_and_growth_screens.md) | `dfi-workbench.test.tsx`、`dfi-workspace.test.tsx` |
| FR-DFI-01.10 | 契約・予算・人事・個人情報・セキュリティの印や L4 は、この道具で記録せず正式な承認の導線へ回すと画面で示す | Must | 充足 | L4 の依頼に正式な導線の説明が出る | 基本設計 03 SC-DFI-01 | `dfi-workspace.test.tsx`（L4・未登録の説明） |
| FR-DFI-01.11 | 依頼にスコア・保護属性のフィールドを持たない | Must | 充足 | 禁止フィールドの試験が通る | DD04 §1.11 | `test_schema_forbidden_fields.py` |
| FR-DFI-01.12 | 依頼の保存と履歴（イベント）の追加は、どちらも保存されるかどちらも保存されないかのどちらかになる | Should | 未充足 | 別々に commit するので、状態だけ変わって履歴の無い依頼ができうる | DD04 §1.12 の 5、`infrastructure/persistence/dfi.py:43,89` | なし |

### DFI-02 受信箱とレビュー

| 項目 | 内容 |
|---|---|
| 概要 | 担当の人が、開いている依頼を期限順に見て、差し戻し（情報の依頼）・合意の記録・辞退の記録をする |
| 利用者とロール | pl、peer_reviewer、sponsor（規則で決まる担当） |
| 画面 | SC-DFI-01 `/dfi`（UI-03） |
| API | `GET /api/v1/dfi/requests`、`GET /dfi/requests/{id}`、`POST /dfi/requests/{id}/request-info・record-agreement・record-decline` |
| スイッチ | F-DFI |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DFI-02.1 | 受信箱は、自分の依頼（全状態）と、開いている間（レビュー待ち・情報待ち・エスカレーション中）の担当の依頼を、期限・依頼 ID の昇順で出す | Must | 充足 | 担当外の開いている依頼が出ない | DD04 §1.2「見える範囲」、`dfi/application/service.py:133-141` | `test_service.py` |
| FR-DFI-02.2 | レビュー（差し戻し・合意・辞退の記録）ができるのは、分類済みで L4 でない依頼の、規則の担当ロールの人か有効な委任を持つ人だけとし、依頼者本人は自分の依頼をレビューできない | Must | 充足 | 依頼者のレビューが 403 `DFI_ACTOR_NOT_PERMITTED` | DD04 §1.6.3、`flow.py:140-166` | `test_flow.py`、`dfi-workspace.test.tsx`（自分の依頼は審査できない） |
| FR-DFI-02.3 | L4 の依頼は誰もレビュー・記録できず 409 `DFI_SECURITY_OR_CONTRACT_GATE` とし、方針未定義・衝突の依頼は 409 `DFI_POLICY_UNDEFINED`／`DFI_POLICY_CONFLICT` とする（自動の承認・記録をしない） | Must | 充足 | L4 の依頼に合意を記録すると 409 | DD04 §1.6.3 の 2〜3 | `test_flow.py`、`test_delegation.py` |
| FR-DFI-02.4 | L1（方針内の自己判断）の依頼を、規則どおりに扱える（誰かが記録できる、または自己判断として閉じられる） | Must | 未充足 | 合成方針の L1 の担当が `requester` で DFI のロールに無く、依頼者は自分をレビューできないので、L1 の依頼はレビュー待ちのまま止まる。L1 を自己判断として扱う処理も無い | [基本設計 02 §2.3.1](../basic-design/02_functions_and_flows.md)、DD04 §1.12 の 1・2、`dfi/domain/fixtures.py:22` | なし |
| FR-DFI-02.5 | 差し戻しと辞退の理由は 1〜500 文字で必須とし、理由は依頼者に見えるが、履歴と監査には入れない | Must | 充足 | 理由なしの辞退が 409、履歴に理由の文が無い | DD04 §1.5.2 #13・#15、`flow.py:88-92` | `test_flow.py`、`dfi-workspace.test.tsx`（理由なしで見送り不可） |
| FR-DFI-02.6 | 合意・辞退の記録は「見たときの版」を添え、その後に依頼が直されていれば 409 `DFI_REQUEST_REVISED` で拒む | Must | 充足 | 古い版の合意が 409 | DD04 §1.5.2 #14 | `test_flow.py`、`dfi-workspace.test.tsx`（版ずれ） |
| FR-DFI-02.7 | ロールに権限が無い操作は 403 `DFI_FORBIDDEN`、権限はあるが見えない依頼は 404 `DFI_REQUEST_NOT_FOUND` とし、存在を推測させない | Must | 充足 | member のレビューが 403、担当外の PL の GET が 404 | DD04 §1.2「404 と 403」 | `test_service.py`、`test_api.py` |
| FR-DFI-02.8 | 依頼の資料は、閲覧者のロールが読めるものだけを出し、読めない資料は題名・ID・件数も出さない | Must | 充足 | 読めない資料の ID が応答に無い | DD04 §1.5.2 #7、`dfi/application/views.py:53-55` | `test_sources.py` |
| FR-DFI-02.9 | 管理者は依頼を見られず（403）、監査だけを読む | Must | 充足 | admin の `GET /dfi/requests` が 403 | DD04 §1.2 | `test_service.py`、`dfi-workspace.test.tsx`（管理者は監査だけ） |
| FR-DFI-02.10 | 記録を済ませたレビュアーが、自分が記録した依頼の結果をあとから確かめられる | Could | 一部 | 記録した後は記録した本人からも見えなくなる（404）。画面はその場で固定して表示する | DD04 §1.12 の 6 | `dfi-workspace.test.tsx`（一覧から外れても結果を見られる） |
| FR-DFI-02.11 | パスの request_id が 65 文字以上でも、入力値を含まない決まったエラーで応答する | Could | 未充足（未検証） | 監査の検証エラーが 422 になり、文言に pydantic の文（入力値を含む）が 200 文字まで入る見込み | DD04 §1.12 の 8・9 | なし |

### DFI-03 エスカレーションと委任

| 項目 | 内容 |
|---|---|
| 概要 | 期限切れ、または担当が見つからないとき、規則に登録された次の担当へ上げる。有効な委任を持つ人は、担当の代わりにレビューできる |
| 利用者とロール | 依頼が見える人（エスカレーション）、委任先（レビュー） |
| 画面 | SC-DFI-01 `/dfi` |
| API | `POST /api/v1/dfi/requests/{id}/escalate` |
| スイッチ | F-DFI |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DFI-03.1 | エスカレーションの理由は「期限切れ」（due_date_passed）と「担当が見つからない」（authority_not_found）の 2 つだけとし、どちらも規則に次の担当が登録されていることを要する。無ければ 409 `DFI_AUTHORITY_NOT_FOUND` | Must | 充足 | 次の担当の無い規則で 409 | DD04 §1.6.5、`flow.py` の `escalate` | `test_flow.py` |
| FR-DFI-03.2 | 「期限切れ」の理由は、期限を過ぎているときだけ通し、期限前は 409 `DFI_INVALID_TRANSITION` | Must | 充足 | 期限前の due_date_passed が 409 | DD04 §1.6.5 | `test_flow.py`、`dfi-workspace.test.tsx`（期限後だけ） |
| FR-DFI-03.3 | 期限を過ぎても状態は変わらず、承認にもならない。画面にもその旨を出す | Must | 充足 | 期限切れの依頼の状態が pending_review のまま | DD04 §1.6.5（`is_overdue` は保存しない派生値） | `test_flow.py` |
| FR-DFI-03.4 | エスカレーション中は、規則の担当に加えて次の担当もレビューできる | Must | 充足 | エスカレーション後に sponsor から見え、記録できる | DD04 §1.7.2 | `test_flow.py`、`test_delegation.py` |
| FR-DFI-03.5 | 委任が使えるのは、L1〜L3・取り消されていない・委任先が本人・依頼者でない・同じ案件・委任元が今の担当・段階が委任の上限以下・有効期間内、をすべて満たすときだけとし、L4 の委任は作れない | Must | 充足 | 期限切れの委任でレビューすると 403 | DD04 §1.6.4、`dfi/domain/delegation.py:16-64` | `test_delegation.py` |
| FR-DFI-03.6 | 委任でレビューしたときは、履歴に委任 ID を残し、応答に「委任による」と示す | Should | 充足 | 履歴の event に delegationId | DD04 §1.5.2 #14 | `test_delegation.py`、`dfi-delegation.test.tsx` |
| FR-DFI-03.7 | 画面から「担当が見つからない」理由でエスカレーションできる | Could | 未充足 | API は受け付けるが、画面は due_date_passed しか送らない | DD08 §22 の 15 | なし |
| FR-DFI-03.8 | 「担当が見つからない」の理由の名前と働きを一致させる（登録された次の担当がいないときの扱いを決める） | Could | 一部 | 次の担当が「登録されている」ときにしか通らず、名前と働きが逆に読める | DD04 §1.12 の 17 | なし |

### DFI-04 状態の履歴

| 項目 | 内容 |
|---|---|
| 概要 | 依頼の状態の移り変わりを時刻順に出す。理由の文は入れない |
| 利用者とロール | 依頼が見える人 |
| 画面 | SC-DFI-01 `/dfi`（自分の依頼の履歴） |
| API | `GET /api/v1/dfi/requests/{id}/history` |
| スイッチ | F-DFI |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DFI-04.1 | 履歴は追記だけで、出来事の種類・前後の状態・操作した人・版・規則の版・理由コード・時刻・委任 ID を、時刻と ID の昇順で出す | Must | 充足 | 提出→差し戻し→再提出の 3 件が順に出る | DD04 §1.4.3（JudgmentEvent）、#8 | `test_flow.py`、`test_service.py` |
| FR-DFI-04.2 | 履歴と監査には、問い・理由・目的などの文章を入れない | Must | 充足 | 辞退の理由が履歴に無い | DD04 §1.9.1 | `test_flow.py`、`test_service.py` |
| FR-DFI-04.3 | 履歴は依頼が見える人だけが読め、見えない依頼は 404 | Must | 充足 | 担当外の人の履歴取得が 404 | DD04 #8 | `test_service.py` |

### DFI-05 判断の規則と委任

| 項目 | 内容 |
|---|---|
| 概要 | 規則（種類・段階・担当・有効期間）と委任台帳を、版つきの写しから読み取り専用で出す。食い違う規則と正式なゲート（L4）も示す |
| 利用者とロール | 規則: 管理者以外。委任: pl、peer_reviewer、sponsor |
| 画面 | SC-DFI-02 `/dfi/policies`（UI-21） |
| API | `GET /api/v1/dfi/policies`、`GET /dfi/delegations` |
| スイッチ | F-DFI |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DFI-05.1 | 規則を段階と ID の順に並べ、各規則に効力（効力中・開始前・終了）と委任の可否（L4 以外は可）を付け、効力中で食い違う種類を「見直しが要る」として示す | Must | 充足 | 食い違う種類が needs_review に出る | DD04 §1.6.10、`dfi/application/policy_views.py:111-146` | `test_policy_views.py`、`dfi-policies.test.tsx` |
| FR-DFI-05.2 | L4（正式な承認の導線）を、委任不可・リスクの印 5 つとともに別に示す | Must | 充足 | 画面に L4 のカード | 同上 | `dfi-policies.test.tsx` |
| FR-DFI-05.3 | 委任台帳は審査する立場（pl・peer_reviewer・sponsor）だけが見られ、ほかの立場にはエラーでなく注記「審査する立場（PL・同僚レビュー担当・スポンサー）だけが見られます。」を出す | Must | 充足 | member で台帳が無く注記だけ | 基本設計 03 SC-DFI-02 | `test_policy_views.py`、`dfi-policies.test.tsx`、`tests/e2e/dfi-screens.spec.ts` |
| FR-DFI-05.4 | 規則と委任はこの画面から変えられず、「規則の変更を提案する」はいつも押せない。画面に「規則や委任は、この画面から変えられません。AI は承認も委任もしません。」を出す | Must | 充足 | 画面に変更の操作が無く、Web の中継に PUT/PATCH/DELETE が無い | 基本設計 03 SC-DFI-02 | `dfi-policies.test.tsx`、`dfi-proxy.test.ts` |
| FR-DFI-05.5 | エスカレーション先の無い規則は推測で埋めず「情報未確認」と出す | Should | 充足 | 画面に「情報未確認」 | 同上 | `dfi-policies.test.tsx` |
| FR-DFI-05.6 | 写しの出どころ（名前・版・更新日・写した日）を示す | Should | 充足 | 画面に写しの出どころ | DD04 §1.4.3（CopySource） | `dfi-policies.test.tsx` |
| FR-DFI-05.7 | L1〜L4 の正式な権限・SLA・委任を、承認された正本に基づかせる | Must | 承認待ち | 今は合成の規則の写し。DEC-06・ADR-018（Proposed）の承認が要る | [基本設計 02 §5.2](../basic-design/02_functions_and_flows.md) | なし |

### DFI-06 判断待ちの間の業務

| 項目 | 内容 |
|---|---|
| 概要 | タスクごとに、判断を待たずに進められるか（準備作業か、判断に依存するか、不明か）を出し、PL が依存・必要な段階・期限の計画を付けると「今できるか」を判定する |
| 利用者とロール | 閲覧: 管理者以外。計画: pl |
| 画面 | SC-DFI-03 `/dfi/continuity`（UI-22）、SC-DFI-01 の作業パネル |
| API | `GET /api/v1/dfi/tasks`、`POST /dfi/tasks/{id}/plan`、`POST /dfi/tasks/{id}/plan/clear` |
| スイッチ | F-DFI |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DFI-06.1 | タスクの種類が「準備」なら判断待ちでも進めてよい、「依存」なら判断を待つ、種類が未設定なら「不明」として止める。開いている判断が無ければ「判断待ちなし」 | Must | 充足 | 種類未設定の task-03 が unknown_dependency | DD04 §1.6.6、`dfi/domain/work.py:50-58` | `test_work.py` |
| FR-DFI-06.2 | 判定はすべての依頼から行い、見る人によって答えを変えない。待っている依頼の ID は、その依頼が自分に見えるときだけ出す | Must | 充足 | 別のロールで同じタスクの continuation が同じ | DD04 #3 | `test_work.py`、`test_service.py` |
| FR-DFI-06.3 | 計画を書けるのは PL だけで、依存（10 件まで、重複・自分自身・輪は不可）・必要な段階（L1〜L3、L4 は不可）・期限を持つ。違反は 422 `DFI_INVALID_REQUEST` | Must | 充足 | 輪になる依存が「the dependencies make a loop」で 422、L4 で 422 | DD04 §1.6.7、`work.py:67-95` | `test_task_plans.py`、`dfi-continuity.test.tsx` |
| FR-DFI-06.4 | 「今できる」は、計画があり、種類が決まり、自分に待ちの判断が無く、依存がすべて計画済み・待ち無し・輪無しで、期限内のときだけとし、そうでなければ止める理由（計画なし・種類不明・判断待ち・依存不明・依存が待ち・依存の輪・期限切れ）を出す。依存先が「終わったか」は見ない | Must | 充足 | 計画を付けると ready、消すと unknown に戻る | DD04 §1.6.7、`work.py:154-193` | `test_task_plans.py`、`tests/e2e/dfi-screens.spec.ts` |
| FR-DFI-06.5 | 画面は 5 列（判断を待つ／準備作業／依存が不明のため止める／判断待ちなし／実行できる）で出し、「作業の開始・割り当て・代わりの担当の決定は、ここからはできません。人についての見込みや点数は、出しません。」を示す | Must | 充足 | 画面に 5 列とこの文 | 基本設計 03 SC-DFI-03 | `dfi-continuity.test.tsx`、`dfi-tasks.test.tsx` |
| FR-DFI-06.6 | タスクの一覧は、閲覧者が属する案件のタスクに限る | Should | 未充足 | 依頼を見る権限があれば全案件の全タスクが見える | DD04 §1.12 の 10 | なし |
| FR-DFI-06.7 | 知らないタスクへの計画は「タスクが見つからない」と分かるエラーで拒む | Could | 一部 | 404 だが、コードと文言が「判断依頼が見つからない」（`DFI_REQUEST_NOT_FOUND`） | DD04 §1.12 の 4 | `test_task_plans.py` |
| FR-DFI-06.8 | 作業カードの「待っている判断」から、その依頼を直接開ける | Could | 一部 | `/dfi/continuity` のリンクは `/dfi` を開くだけで依頼を選ばない（UI-03 の作業パネルは直接開ける） | DD08 §22 の 17 | なし |

### DFI-07 判断の流れの集計

| 項目 | 内容 |
|---|---|
| 概要 | 判断の種類ごとに、提出・進行中・記録済み・取り下げ・期限切れ・差し戻し・エスカレーションの件数と記録までの時間の中央値を出す。人ごとの数字は無く、小さい組は伏せる |
| 利用者とロール | pl、sponsor |
| 画面 | SC-DFI-04 `/dfi/analytics`（UI-23） |
| API | `GET /api/v1/dfi/analytics` |
| スイッチ | F-DFI かつ `NETWORK_COMPASS_DFI_ANALYTICS`（F-DFIA、既定 OFF） |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DFI-07.1 | 提出された依頼（下書き・取り消しを除く）を判断の種類ごとに数え、提出・進行中・記録済み・取り下げ・期限切れ・差し戻し・エスカレーションの件数と、最初の提出から最初の記録までの時間の中央値（小数 2 桁）を出す | Must | 充足 | 合成データで種類ごとの行が出る | DD04 §1.6.8、`dfi/domain/analytics.py:104-181` | `test_analytics.py`、`dfi-analytics.test.tsx` |
| FR-DFI-07.2 | 人ごと・承認者ごとの数字、順位、%、スコアを出さず、逆算を防ぐため全体の合計も出さない | Must | 充足 | 応答と画面に人の列・合計・% が無い | 基本設計 03 SC-DFI-04 | `dfi-analytics.test.tsx`、`tests/e2e/v7-readonly.spec.ts` |
| FR-DFI-07.3 | 提出・進行中・記録済み・取り下げの 4 つの件数のどれかが下限未満なら、その組の中身を全部伏せる。期限切れ・差し戻し・エスカレーションは個別に伏せ、伏せた値は 0 と区別して示す | Must | 充足 | 下限 3 で 2 件の種類が suppressed | DD04 §1.6.8 の 3 | `test_analytics.py`、`dfi-analytics.test.tsx`（非表示は 0 ではない） |
| FR-DFI-07.4 | 伏せる下限（`NETWORK_COMPASS_DFI_MIN_CELL`）は 2 以上の整数とし、2 未満や整数でない値では起動しない | Must | 充足 | 1 を設定すると起動時に ValueError | DD04 §1.6.8、`app/settings.py:24-34` | `test_settings.py` |
| FR-DFI-07.5 | 伏せる下限の値を決め、実データに使える状態にする | Must | 承認待ち | DR-29・DEC-08 で未決。未設定の間は「少数セルの閾値が未決定です（DR-29）。この表示は合成データ専用で、実データには使えません。」を出す | [基本設計 02 §2.3.5・§5.2](../basic-design/02_functions_and_flows.md) | `test_analytics.py`、`dfi-analytics.test.tsx`（notice） |
| FR-DFI-07.6 | 集計は PL と sponsor だけが見られ、ほかには「この集計を見られるのは、PL とスポンサーのロールです。」を出して API を呼ばない | Must | 充足 | member で注記だけ | 基本設計 03 SC-DFI-04 | `dfi-analytics.test.tsx`、`tests/e2e/v7-readonly.spec.ts` |
| FR-DFI-07.7 | 集計のスイッチが無効のとき、API のルートを登録せず（404）、画面は専用の注記を出す | Should | 充足 | フラグ OFF で 404 | DD04 #20 | `test_api.py`、`test_settings.py`、`dfi-analytics.test.tsx` |

### DFI-08 規則の写しの検査

| 項目 | 内容 |
|---|---|
| 概要 | 規則と委任の写しのファイルを、API と同じ方法で検査する（反映は環境変数と再起動） |
| 利用者とロール | 運用者（コマンド） |
| 画面 | なし |
| API | なし（コマンド `python -m app.commands.dfi_policy_copy check`） |
| スイッチ | F-DFI のとき写しを使う。写しのパスは `NETWORK_COMPASS_DFI_POLICY_FILE`（既定は合成の写し） |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DFI-08.1 | 写しのファイルは 256 KiB（262,144 バイト）以下の UTF-8 の JSON とし、読めない・大きすぎる・形が違うときは理由（形の違いは場所だけで、中身の値は出さない）を出して拒む | Must | 充足 | 300 KiB のファイルで「the file is larger than 262144 bytes」 | DD04 §1.6.9、`dfi/application/policy_copy_loader.py:15` | `test_policy_copy.py` |
| FR-DFI-08.2 | 写しの検査はコマンドで、API と同じ読み込みで行う | Should | 充足 | 壊れたファイルでコマンドが失敗を返す | [DD02 §8.5](../detailed-design/02_platform_and_data.md) | `test_policy_copy.py` |
| FR-DFI-08.3 | 起動時に写しを読めなければ API を起動せず、部分的な読み込みや合成データへの切り替えをしない | Must | 充足 | 壊れたパスで起動に失敗する | DD04 §1.6.9 の 5、`app/main.py:215-216` | `test_policy_copy.py` |
| FR-DFI-08.4 | 規則の重複 ID、L4 の担当の指定、L1〜L3 の担当の欠落、L4 の委任、委任 ID の重複を写しの検証で拒む | Must | 充足 | L4 の委任を含む写しが拒まれる | DD04 §1.4.3（PolicyRule・PolicySet・Delegation・PolicyCopy） | `test_policy_copy.py`、`test_delegation.py` |
| FR-DFI-08.5 | 資料のカタログとタスクも、写しと同じように正本から差し替えられる | Could | 未充足 | 資料とタスクは常に合成の固定値で、差し替える手段が無い | DD04 §1.12 の 14 | なし |

---

## 3. TCI チームの文脈

ロール: `member` と `admin`（監査だけ）の 2 つ。PL・リードのロールは無い（`tci/domain/governance.py:19-58`）。データは TCI 専用の合成データ（`SYNTHETIC_TCI_V1`、基準日 2026-11-17）で、TSTE や Network からは読まない。スイッチ `NETWORK_COMPASS_TCI`（既定 OFF）。TCI の設計と決定項目は ADR-017（Proposed）・DR-18〜DR-29 の推奨を暫定で適用している。

TCI 全体の要件: 見えるのは自分が参加している案件だけ。所属していない・存在しない案件は区別せず 404 `TCI_NOT_FOUND`。書き込みはすべて本人の分だけで、他人を指定する口が無い。画面に「ここでの表示は、評価や配置には使われません。」を出し、人どうしを比べない・並べない。

### TCI-01 案件の要点（キャッチアップ）

| 項目 | 内容 |
|---|---|
| 概要 | 参加案件を選ぶと、目的・背景、あなたの担当、決まっていること、必読資料、レビューの方法の 5 つを、出典つきで出す。出典の無い文は出さず「情報未確認」とする |
| 利用者とロール | メンバー |
| 画面 | SC-TCI-01 `/tci`（UI-02）、SC-CMN-01 `/`（上段のカード） |
| API | `GET /api/v1/tci/me/projects`、`GET /api/v1/tci/projects/{id}/brief` |
| スイッチ | `NETWORK_COMPASS_TCI`（F-TCI） |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TCI-01.1 | 自分が参加している案件の一覧を ID 順に出し、参加していない人には空の一覧を返す | Must | 充足 | 案件の無い人で 0 件 | DD04 §2.3.1（`projects_of`） | `services/api/tests/tci/test_context.py` |
| FR-TCI-01.2 | 参加していない・存在しない案件の要点は、区別せず 404 `TCI_NOT_FOUND` とし、拒否を監査に `not_visible` で残す | Must | 充足 | 他人の案件と存在しない案件で同じ 404 | DD04 §2.6.1、`tci/domain/context.py:66-75` | `test_context.py`、`test_api.py`（存在の秘匿） |
| FR-TCI-01.3 | 要点は「目的・背景」「あなたの担当」「決まっていること」「必読資料」「レビューの方法」の 5 ブロックとし、各文は同じ案件の、取り消されておらず期限内の出典があるときだけ出す | Must | 充足 | 取り消された出典の決定（`dec-a-2`）と期限切れの必読（`src-a-must-2`）が出ない | DD04 §2.6.2、`context.py:131-178` | `test_context.py`、`tci-workspace.test.tsx` |
| FR-TCI-01.4 | 文が 0 件のブロックは「情報未確認（理由）」とし、推測で埋めない | Must | 充足 | 出典の無いブロックに「情報未確認」と理由 | DD04 §2.6.2 の 6 | `test_context.py`、`tci-workspace.test.tsx`（情報未確認） |
| FR-TCI-01.5 | 各文の下に出典（名前・版・更新日）を出し、ブロックごとに「出典あり n 件」を出す | Should | 充足 | 画面に出典の行と件数 | 基本設計 03 SC-TCI-01 | `tci-workspace.test.tsx` |
| FR-TCI-01.6 | 公開職務プロフィール・相談窓口を要点から引ける | Could | 承認待ち | 未実装。Slice 7 の判断（保留）と DEC-05 待ち | [基本設計 02 §5.1](../basic-design/02_functions_and_flows.md)（UI-11） | なし |
| FR-TCI-01.7 | TCI の文脈は TSTE・Network のコードを読まない | Must | 充足 | 境界の試験が通る | DD04 §2.11 | `test_boundary.py` |
| FR-TCI-01.8 | 応答にスコア・保護属性のフィールドを持たない | Must | 充足 | 禁止フィールドの試験が通る | 同上 | `test_schema_forbidden_fields.py`、`tci-workspace.test.tsx`（人の評価なし） |
| FR-TCI-01.9 | パスの案件 ID・おすすめ ID が 65 文字以上でも 500 にならない | Should | 未充足（未検証） | 監査の検証エラーを捕まえず 500 `INTERNAL_ERROR` になる見込み | DD04 §2.12 の 3・4 | なし |

### TCI-02 役立つ資料のおすすめと説明

| 項目 | 内容 |
|---|---|
| 概要 | 参画直後の必読資料と、自分のタスクに合う再利用可能な資料を、理由・出典・期限つきで最大 5 件出す。「なぜ出たか」を決まった書式で説明する |
| 利用者とロール | メンバー |
| 画面 | SC-TCI-01 `/tci` |
| API | `GET /api/v1/tci/projects/{id}/recommendations`、`GET /api/v1/tci/recommendations/{id}/explanation` |
| スイッチ | F-TCI |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TCI-02.1 | 参加から 30 日の間は、使える出典のある必読資料を理由「案件に新しく参画したため、まず読む資料です。」で先に出す | Must | 一部 | 判定が `参加日 ≦ 基準日 ≦ 参加日＋30 日` で 31 日目まで含み、30 日計画（30 日目まで）と 1 日ずれる | [基本設計 02 §2.4](../basic-design/02_functions_and_flows.md)、DD04 §2.6.3・§2.12 の 1、`tci/domain/context.py:247` | `test_context.py` |
| FR-TCI-02.2 | 次に、この案件の資産のうち、再利用が許可され、目的「チームの文脈」を含み、期限内で出典が使えるもので、自分のタスクに結び付くか自分のタスクのスキルと重なるものを出す | Must | 充足 | 許可の無い資産がおすすめに出ない | DD04 §2.6.3「知識分」、`context.py:201-242` | `test_context.py` |
| FR-TCI-02.3 | 並べ替えに点数を使わず、必読→知識、知識は自分のタスクの順・資産 ID の順で並べ、一覧は最大 5 件とする | Must | 充足 | 6 件以上の候補で 5 件と has_more=true | DD04 §2.6.3、`context.py:38` | `test_service.py`（表示上限）、`tci-workspace.test.tsx` |
| FR-TCI-02.4 | 各おすすめに理由・出典・再利用の承認・期限（資産と出典の早い方）を付ける | Must | 充足 | 応答に reason_text と expires_at | DD04 §2.6.3 | `test_context.py`、`tci-workspace.test.tsx`（推薦と理由） |
| FR-TCI-02.5 | 「なぜ出たか」は、何が・なぜ・誰に・いつ（基準日）・どの情報に基づいて、の 5 行の決まった書式で出し、知識のおすすめには「資料の中身が今の作業に合うかは、出典を開いて確認してください。」を添える | Must | 充足 | 説明が 5 行 | DD04 §2.6.4、`context.py:281-296` | `test_context.py` |
| FR-TCI-02.6 | 自分に出ないおすすめ ID の説明は 404 とする | Must | 充足 | 他人のおすすめ ID で 404 | DD04 §2.2 | `test_context.py`、`test_api.py` |
| FR-TCI-02.7 | 基準日は合成データの固定日（2026-11-17）とし、実際の今日ではないことを前提に表示する | Should | 一部 | 期間・期限切れの判定がすべて固定日で決まる（合成データでは意図どおり。実データの前に見直しが要る） | DD04 §2.12 の 2 | なし |
| FR-TCI-02.8 | 表示設定で隠した種類のおすすめは、説明・反応の対象にもしない | Could | 一部 | ID の検索が設定の前の全件を見るので、隠した種類にも説明・反応ができる | DD04 §2.12 の 9 | なし |

### TCI-03 おすすめへの反応

| 項目 | 内容 |
|---|---|
| 概要 | 「役立った・不要・情報が誤り」を付け、取り消す。「情報が誤り」は自分の一覧から外れる |
| 利用者とロール | メンバー |
| 画面 | SC-TCI-01 `/tci` |
| API | `PUT/DELETE /api/v1/tci/recommendations/{id}/feedback`、`DELETE /tci/me/feedback`、`GET /tci/projects/{id}/feedback` |
| スイッチ | F-TCI |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TCI-03.1 | 反応は「役立った」（useful）・「不要」・「情報が誤り」（wrong_info）の 3 つとし、同じおすすめへの 2 回目は上書きする | Must | 充足 | 2 回送ると 1 件でラベルが新しい方 | DD04 §2.5 #7、§2.6.6 | `test_member_state.py`、`tci-feedback.test.tsx` |
| FR-TCI-03.2 | 「情報が誤り」を付けたおすすめは自分の一覧からだけ外れ、「隠した資料」に出る。取り消せば戻る | Must | 充足 | wrong_info で items から hidden に移り、取り消しで戻る | DD04 §2.6.3「一覧」の 3 | `test_member_state.py`、`tci-feedback.test.tsx` |
| FR-TCI-03.3 | 反応は本人だけに見え、取り消し（1 件・全部）は自分の分だけを消す。無いものの取り消しはエラーにしない | Must | 充足 | 他のメンバーの一覧に反応が出ない | DD04 §2.6.6 | `test_member_state.py` |
| FR-TCI-03.4 | 反応を人の評価・配置に使わず、案件横断の集計の手段を持たない | Must | 充足 | 集計の API が無い | DD04 §2.12 の 10 | `test_schema_forbidden_fields.py`、`tci-feedback.test.tsx`（点数・順位の語なし） |
| FR-TCI-03.5 | 反応の一覧の応答にも、ほかの応答と同じく Shadow Mode と注意書きを付ける | Could | 未充足 | `FeedbackList` に mode・disclaimer が無い | DD04 §2.12 の 11 | なし |

### TCI-04 一覧に出す種類

| 項目 | 内容 |
|---|---|
| 概要 | 資料（knowledge）と作業（work）のどちらを一覧に出すかを本人が選ぶ |
| 利用者とロール | メンバー |
| 画面 | SC-TCI-01 `/tci` |
| API | `GET/PUT /api/v1/tci/me/settings` |
| スイッチ | F-TCI |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TCI-04.1 | 本人は一覧に出す種類を knowledge・work から選んで保存でき、保存が無いときは両方を出す。重複は除いて決まった順に並べる | Should | 充足 | knowledge だけを保存すると必読資料が出ない | DD04 §2.3.3・#11、`tci/domain/preferences.py:45-47` | `test_member_state.py`、`test_settings.py`、`tci-feedback.test.tsx`（表示の種類） |
| FR-TCI-04.2 | 空の選択も保存でき、そのときおすすめは 0 件になる | Could | 充足 | 空配列でおすすめ 0 件 | DD04 §2.5 補足 | `test_member_state.py` |
| FR-TCI-04.3 | 表示設定は本人の分だけを読み書きし、他人の設定を指定する口を持たない | Must | 充足 | 別の操作者の設定が変わらない | DD04 §2.2 | `test_member_state.py` |
| FR-TCI-04.4 | 表示設定の保持期間を決める | Should | 承認待ち | 期限なし（本人がいつでも消せる）。実データの前に決める（D23 の 5） | [基本設計 02 §2.9・§5.2](../basic-design/02_functions_and_flows.md) | なし |

### TCI-05 最初の 30 日

| 項目 | 内容 |
|---|---|
| 概要 | 参加日から 30 日を 4 つの期間に分け、案件の出典から作る項目と自分で足した項目のチェックリストを出す。チェックは本人だけのもの |
| 利用者とロール | メンバー |
| 画面 | SC-TCI-01 `/tci`（UI-12） |
| API | `GET /api/v1/tci/projects/{id}/onboarding`、`PUT …/onboarding/items/{id}`、`PUT/DELETE …/onboarding/own-items/{id}`、`DELETE …/onboarding` |
| スイッチ | F-TCI |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TCI-05.1 | 参加日を 1 日目として、1〜3 日・4〜7 日・8〜14 日・15〜30 日の 4 期間に分け、今がどの期間かを示す。31 日目以降と参加前はどの期間も「いま」にしない | Must | 充足 | 基準日が 5 日目のとき 4〜7 日に「いま」 | DD04 §2.6.7、`tci/domain/onboarding.py:29, 45-50` | `test_onboarding.py`、`tci-onboarding.test.tsx`（30 日後・参画前） |
| FR-TCI-05.2 | 案件由来の項目（目的・背景・必読・役割を読む、担当タスク・レビューの方法を確かめる、決まっていることを確かめる）は使える出典があるときだけ載せ、元の ID は載せず SHA-256 の先頭 12 桁で識別する | Must | 充足 | 出典の無い項目がプランに無い | DD04 §2.6.7「案件由来の項目」 | `test_onboarding.py`、`tci-onboarding.test.tsx`（出典） |
| FR-TCI-05.3 | 期限（due date）という値は持たず、各期間の日の範囲だけを返す。進み具合は「チェック済み m / n」の件数だけで、百分率・バーを出さない | Must | 充足 | 応答に due 項目が無く、画面に % が無い | DD04 §2.6.7、基本設計 03 SC-TCI-01 | `tci-onboarding.test.tsx`（割合なし） |
| FR-TCI-05.4 | 自分の項目は 1 案件 10 件まで、1〜80 文字とし、11 件目は 409 `TCI_ONBOARDING_LIMIT`（「You can add up to 10 items of your own to one project.」）で拒む。同じ ID の保存は変更として数を増やさない | Must | 充足 | 11 件目で 409 | DD04 §2.5 補足、§2.6.8、`onboarding.py:28, 56` | `test_onboarding.py`、`tci-onboarding.test.tsx`（上限） |
| FR-TCI-05.5 | 自分の項目の上限は、同時に書き込んでも 10 件を超えない | Should | 未充足（未検証） | 件数の確認と保存が別の処理で排他が無い。上限の拒否は監査に「allowed」として残る | DD04 §2.6.8、§2.12 の 7 | なし |
| FR-TCI-05.6 | チェックと自分の項目は本人だけに見え、画面に「このチェックは、あなただけのものです。PL・管理者を含め、ほかの人には見えず、評価や配置には使われません。」を出す | Must | 充足 | 別のメンバーで「0 /」 | DD04 §2.10（PRIVATE_NOTE） | `test_onboarding.py`、`tests/e2e/v7-screens.spec.ts` |
| FR-TCI-05.7 | やり直しは、その案件の自分のチェックと自分の項目を全部消し、画面では 2 段階の確認を挟む。案件由来の項目は消えない | Must | 充足 | やり直し後に案件由来の項目が未チェックで残る | DD04 §2.6.8 | `test_onboarding.py`、`tci-onboarding.test.tsx`（やり直しの確認） |
| FR-TCI-05.8 | 出典が取り消されて項目がプランから消えたとき、その項目のチェックの記録も消す | Could | 未充足 | チェックの行が残り、同じ ID の項目が戻るとチェック済みで出る | DD04 §2.8 の注意、§2.12 の 6 | なし |
| FR-TCI-05.9 | 30 日のチェック・自分の項目の保持期間を決める | Should | 承認待ち | 期限なし。実データの前に決める（D23 の 5） | [基本設計 02 §5.2](../basic-design/02_functions_and_flows.md) | なし |
| FR-TCI-05.10 | 自分の項目の保存に失敗したとき、書いた文を失わない | Could | 未充足 | 画面が送信の直後に入力を消すので、失敗すると文が残らない | DD08 §22 の 13 | なし |

### TCI-06 自分の案件で使える資産

| 項目 | 内容 |
|---|---|
| 概要 | 参加案件の資産のうち、再利用が許可され、目的が合い、期限内のものだけを一覧する。使えない資産は数も出さない |
| 利用者とロール | メンバー |
| 画面 | SC-TCI-02 `/tci/assets`（UI-26） |
| API | `GET /api/v1/tci/me/assets` |
| スイッチ | F-TCI |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TCI-06.1 | 自分の参加案件の資産のうち、再利用が許可され、目的「チームの文脈」を含み、期限内で出典が使えるものだけを出し、使えない資産は件数にも入れない | Must | 充足 | 許可の無い資産の数が表示の件数に入らない | DD04 §2.6.5、`context.py:299-333` | `test_asset_library.py`、`tci-asset-library.test.tsx` |
| FR-TCI-06.2 | 並びは案件・種類・名前の順とし、使用回数・人気・お気に入り・閲覧数を出さない | Must | 充足 | 画面に人気・閲覧数が無い | 基本設計 03 SC-TCI-02 | `tci-asset-library.test.tsx`、`tests/e2e/v7-flagged.spec.ts` |
| FR-TCI-06.3 | Agent の資産には「人の資格や判断の代わりではありません。」を添える | Must | 充足 | Agent のカードにこの文 | 同上 | `tci-asset-library.test.tsx` |
| FR-TCI-06.4 | 合成環境では実ファイルが無いので、ダウンロードは押せない。資産の管理者は「情報未確認」と出す | Should | 充足 | ダウンロードが disabled | 同上 | `tci-asset-library.test.tsx`、`tests/e2e/v7-flagged.spec.ts` |
| FR-TCI-06.5 | 全社の資産の検索・資産の登録は持たない | Must | 充足 | 該当の API・画面が無い（D38 で作らないと決定） | 基本設計 02 §5.1 | なし |

### TCI-07 反応の保持期間による削除

| 項目 | 内容 |
|---|---|
| 概要 | 最後の更新から既定 90 日を過ぎた反応を、運用者がコマンドで消す（既定は試行のみ） |
| 利用者とロール | 運用者（コマンド） |
| 画面 | なし |
| API | なし（コマンド `python -m app.commands.tci_feedback_retention purge [--days N] [--commit --operator ID]`） |
| スイッチ | なし |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-TCI-07.1 | 最後の更新から 90 日（既定）を過ぎた反応を数え、`--commit` のときだけ 1 トランザクションで消す。既定は試行で何も消さない | Must | 充足 | `--commit` なしで件数だけ表示し、行が残る | DD04 §2.6.6、`app/commands/tci_feedback_retention.py` | `test_tci_feedback_retention.py` |
| FR-TCI-07.2 | `--commit` には運用者 ID（1〜64 文字）を必須とし、日数が 1 未満や ID 無しは終了コード 1、DB が拒んだら元に戻して終了コード 2 | Must | 充足 | ID 無しで終了コード 1 | 同上 | `test_tci_feedback_retention.py` |
| FR-TCI-07.3 | ログには運用者・件数・日数だけを残し、誰の何への反応かは読まない | Must | 充足 | ログに actor_id・おすすめ ID が無い | 同上 | `test_tci_feedback_retention.py` |
| FR-TCI-07.4 | 反応の保持期間 90 日を正式に決める | Should | 承認待ち | 暫定値。DEC-07・DEC-05 待ち | [基本設計 02 §2.9・§5.2](../basic-design/02_functions_and_flows.md) | なし |
| FR-TCI-07.5 | 保持期間を過ぎた反応は、運用者が実行しなくても消える | Could | 未充足 | API は期限で消さず、コマンドを誰かが実行するまで残る（自動実行の仕組みが無い） | DD04 §2.6.6 | なし |

---

## 4. GRW 本人の成長

学びのジャーナル（GRW-01・02）は ADR-021（S-4b）、成長のスタジオ（GRW-03・04）は ADR-022（P-1）で、どちらも **Proposed（未承認）** のまま、オーナーの指示で該当部分だけ実装している。実データの前に承認の記録が要る。

ロール: `member`（本人）と `admin`（監査だけ）。どちらの記録も本人だけが読め、管理者も中身を読めない（403）。ツールは中身を読まず、点数・要約・集計・照合・比較をせず、評価・配置に使わない。監査の画面（`/governance`）では、本人専用の記録の操作者の列を出さない。

### GRW-01 学びのジャーナル

| 項目 | 内容 |
|---|---|
| 概要 | 日付・学んだこと・次の一歩を書き、直し、1 件ずつ消す。本人以外は読めない |
| 利用者とロール | 本人 |
| 画面 | SC-GRW-02 `/growth/journal`（UI-33） |
| API | `GET/POST /api/v1/journal/me/entries`、`PUT/DELETE /api/v1/journal/me/entries/{id}` |
| スイッチ | `NETWORK_COMPASS_JOURNAL`（F-JRN、既定 OFF） |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-GRW-01.1 | 記録は、本人が選ぶ日付（未来も可）・学んだこと（前後の空白を除いて 1〜1000 文字）・次の一歩（任意、1〜500 文字）を持つ | Must | 充足 | 1001 文字で 422 | DD04 §3.4、`journal/domain/entry.py:15-26` | `services/api/tests/journal/test_journal_api.py`、`journal-view.test.tsx` |
| FR-GRW-01.2 | 1 人 500 件までとし、501 件目は 409 `JOURNAL_LIMIT_REACHED`（「At most 500 entries are kept. Delete some to write more.」） | Must | 充足 | 500 件ある人の作成が 409 | DD04 §3.6.1、`entry.py:15` | `test_journal_api.py`、`journal-view.test.tsx`（上限） |
| FR-GRW-01.3 | 500 件の上限は、同時に書き込んでも超えない | Should | 未充足（未検証） | 件数の確認と保存が別で排他が無く、同時に書くと少し超えうる。上限の拒否は監査に「allowed」で残る | DD04 §3.12 の 1・3 | なし |
| FR-GRW-01.4 | 一覧は自分の記録だけを、日付の新しい順（同じ日は後に書いたものが先）に最大 500 件まとめて返し、上限 500 と保持 365 日と注意書きを添える | Must | 充足 | 別のメンバーの記録が出ない | DD04 §3.3、`journal/application/service.py:62-70` | `test_journal_api.py`、`tests/e2e/journal.spec.ts` |
| FR-GRW-01.5 | 更新は全置き換え（送らない次の一歩は消える）とし、作成日時は変えない | Should | 充足 | 次の一歩を省いた PUT で null になる | DD04 §3.5、§3.12 の 5 | `test_journal_api.py`、`journal-view.test.tsx`（直す） |
| FR-GRW-01.6 | 自分の記録に無い ID（他人の ID を含む）の更新・削除は 404 `JOURNAL_NOT_FOUND` とし、他人の記録を読む口・全員分を読む口を持たない | Must | 充足 | 他人の entry_id の PUT が 404 | DD04 §3.2 | `test_journal_api.py`、`test_journal_boundary.py` |
| FR-GRW-01.7 | 管理者は記録を読み書きできず（403 `JOURNAL_FORBIDDEN`）、監査だけを 1〜200 件（既定 100）読む。監査に記録の ID・日付・中身を入れない | Must | 充足 | admin の一覧取得が 403 | DD04 §3.2・§3.9 | `test_journal_api.py` |
| FR-GRW-01.8 | 画面は件数・点数・連続日数・比較を出さず、ほかの人の評価や健康・家庭・面談の内容を書かないよう示し、0 件では「まだ記録はありません。書かなくても、何も不利にはなりません。」を出す。削除は 2 段階で確認する | Must | 充足 | 画面に件数・連続日数が無い | 基本設計 03 SC-GRW-02 | `journal-view.test.tsx`（数・共有なし、2 段階の削除） |
| FR-GRW-01.9 | ジャーナルのコードは他の文脈を読まない | Must | 充足 | 境界の試験が通る | DD04 §3.11 | `test_journal_boundary.py`、`services/api/tests/test_context_boundaries.py` |
| FR-GRW-01.10 | 画面の日付の既定は、利用者の地域の今日とする | Could | 未充足 | 既定が UTC の日付なので、日本時間 0:00〜8:59 は前日になる | DD08 §22 の 11 | なし |

### GRW-02 ジャーナルの書き出しと全部削除

| 項目 | 内容 |
|---|---|
| 概要 | 自分の記録を 1 つの JSON 文書として書き出し、全部を消す |
| 利用者とロール | 本人 |
| 画面 | SC-GRW-02 `/growth/journal` |
| API | `GET /api/v1/journal/me/export`、`DELETE /api/v1/journal/me/entries` |
| スイッチ | F-JRN |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-GRW-02.1 | 書き出しは自分の全記録を形式 `journal-export-v1` の 1 つの JSON 文書（書き出した時刻つき）にする | Must | 充足 | 応答の format が journal-export-v1 で全件を含む | DD04 §3.6.4、`entry.py:48-51` | `test_journal_api.py`、`journal-view.test.tsx`（書き出し）、`tests/e2e/journal.spec.ts` |
| FR-GRW-02.2 | 全部削除は自分の全記録を消し、0 件でもエラーにしない（204）。画面では 2 段階で確認する | Must | 充足 | 全部削除の後の一覧が 0 件 | DD04 §3.6.3 | `test_journal_api.py`、`tests/e2e/journal.spec.ts`（全削除） |
| FR-GRW-02.3 | 書き出しも全部削除も本人の分だけで、他人の分を指定する口を持たない | Must | 充足 | 別のメンバーの記録が残る | DD04 §3.2 | `test_journal_api.py` |
| FR-GRW-02.4 | 書き出しの API はファイルとして保存できるヘッダーを付ける | Could | 一部 | JSON をそのまま返し Content-Disposition が無い（保存は画面側で行う） | DD04 §3.12 の 6 | `journal-view.test.tsx` |

### GRW-03 成長のスタジオ

| 項目 | 内容 |
|---|---|
| 概要 | 取り組みたいこと・経験・ほしい支援のモード・自分で選んだ学びの機会を、1 枚のプロフィールとして保存する。点数・照合・比較はしない |
| 利用者とロール | 本人 |
| 画面 | SC-GRW-01 `/growth`（UI-07） |
| API | `GET/PUT /api/v1/growth/me/profile` |
| スイッチ | `NETWORK_COMPASS_GROWTH`（F-GRW、既定 OFF） |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-GRW-03.1 | プロフィールは 1 人 1 枚で、支援のモード（選ばない／挑戦を中心に／支えを受けながら）、取り組みたいこと 5 件まで、経験 10 件まで、学びの機会 10 件までを持ち、各行は前後の空白を除いて 1〜200 文字、同じ一覧の重複は不可 | Must | 充足 | 6 件の取り組みたいことで 422 | DD04 §4.4、`growth/domain/profile.py:16-58` | `services/api/tests/growth/test_growth_api.py`、`growth-view.test.tsx`（上限） |
| FR-GRW-03.2 | 保存は初回に作り、以後は全置き換え（省いた一覧は空）とし、作成日時は初回の値を保つ | Should | 充足 | 2 回目の保存で created_at が変わらない | DD04 §4.6.1 | `test_growth_api.py` |
| FR-GRW-03.3 | 支援のモードを選ばないことを弱い信号として扱わず、書かなくても不利にならないと画面に示す | Must | 充足 | 画面に「人の分類ではなく、いまの状況に合わせた選択」の説明 | DD04 §4.4、基本設計 03 SC-GRW-01 | `growth-view.test.tsx`（モードの説明） |
| FR-GRW-03.4 | プロフィールから学びの機会をおすすめせず、点数・照合・共有・比較を持たない。画面に「ここから学習機会をおすすめすることはありません。」を出す | Must | 充足 | 画面に点数・おすすめが無い | 基本設計 03 SC-GRW-01 | `growth-view.test.tsx`（点数・おすすめなし）、`tests/e2e/growth.spec.ts` |
| FR-GRW-03.5 | 本人だけが読み書きでき、管理者は 403 `GROWTH_FORBIDDEN` で監査だけを読む | Must | 充足 | 別のメンバーにプロフィールが見えない | DD04 §4.2 | `test_growth_api.py`、`test_growth_boundary.py`、`tests/e2e/growth.spec.ts` |
| FR-GRW-03.6 | 件数・長さの上限を超えたとき、どの上限に当たったかを利用者に伝える | Could | 一部 | 件数超過は API の共通 422 に置き換わり、どの上限かが応答から分からない。画面は 1 行 200 字を事前に検査しない | DD04 §4.12 の 4、DD08 §22 の 6 | `growth-view.test.tsx`（件数の上限） |
| FR-GRW-03.7 | DB に想定外の支援のモードがあっても 500 にしない | Could | 未充足（未検証） | 読み戻しで型を確かめず、検証エラーで 500 になりうる | DD04 §4.12 の 2 | なし |

### GRW-04 成長のスタジオの書き出しと削除

| 項目 | 内容 |
|---|---|
| 概要 | プロフィールを JSON で書き出し、消す |
| 利用者とロール | 本人 |
| 画面 | SC-GRW-01 `/growth` |
| API | `GET /api/v1/growth/me/export`、`DELETE /api/v1/growth/me/profile` |
| スイッチ | F-GRW |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-GRW-04.1 | 書き出しは形式 `growth-export-v1` の JSON（書き出した時刻と、無ければ null のプロフィール）とする | Must | 充足 | format が growth-export-v1 | DD04 §4.6.2、`profile.py:76-79` | `test_growth_api.py`、`growth-view.test.tsx`（書き出し） |
| FR-GRW-04.2 | 削除はプロフィールを消し、無くてもエラーにしない（204）。画面では 2 段階で確認する | Must | 充足 | 2 回目の削除も 204 | DD04 §4.6.2 | `test_growth_api.py`、`growth-view.test.tsx`（削除）、`tests/e2e/growth.spec.ts` |
| FR-GRW-04.3 | プロフィールの表示・書き出しの応答にも、合成データ・Shadow Mode の印を付ける | Could | 未充足 | `GrowthView` に data_class・mode・disclaimer が無い（Journal も同様） | DD04 §4.12 の 5 | なし |

### GRW-05 本人の記録の保持期間による削除

| 項目 | 内容 |
|---|---|
| 概要 | 最後の更新から既定 365 日を過ぎたジャーナルの記録とプロフィールを、運用者がコマンドで消す。中身と持ち主は読まない |
| 利用者とロール | 運用者（コマンド） |
| 画面 | なし |
| API | なし（コマンド `python -m app.commands.journal_retention purge`、`python -m app.commands.growth_retention purge`、どちらも `[--days N] [--commit --operator ID]`） |
| スイッチ | なし |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-GRW-05.1 | 最後の更新から 365 日（既定）を過ぎた記録・プロフィールを数え、`--commit` のときだけ消す。既定は試行で「nothing deleted (dry run)…」 | Must | 充足 | `--commit` なしで行が残る | DD04 §3.6.5・§4.6.3 | `test_journal_retention.py`、`test_growth_retention.py` |
| FR-GRW-05.2 | `--commit` には運用者 ID を必須とし、日数 1 未満や ID 無しは終了コード 1、DB が拒んだら元に戻して終了コード 2 | Must | 充足 | ID 無しで 1 | 同上 | `test_journal_retention.py`、`test_growth_retention.py` |
| FR-GRW-05.3 | ログには運用者・件数・日数だけを残し、誰の・何の記録かは読まない | Must | 充足 | ログに actor_id・本文が無い | 同上 | `test_journal_retention.py`、`test_growth_retention.py` |
| FR-GRW-05.4 | 保持期間 365 日を正式に決める | Should | 承認待ち | 暫定値。DEC-07・DEC-05 待ち | [基本設計 02 §5.2](../basic-design/02_functions_and_flows.md) | なし |
| FR-GRW-05.5 | 保持期間の基準が「最後の更新」であることを本人に示す（書き直すと期限が延びる） | Could | 一部 | 画面は保持の日数を出すが、基準が更新日であることは示さない | DD04 §3.12 の 4、§4.12 の 3 | なし |

### GRW-06 Responsible Challenge Canvas

| 項目 | 内容 |
|---|---|
| 概要 | 挑戦の Mission・Gap・反証・代替案などを本人が整理する画面 |
| 利用者とロール | 本人 |
| 画面 | UI-17 `/growth/challenges/[id]`（無い） |
| API | なし |
| スイッチ | なし |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-GRW-06.1 | 本人が挑戦の Mission・Gap・反証・代替案を整理し、本人だけの記録として残せる | Could | 承認待ち | ADR-022 P-2・DEC-07 の承認が出るまで作らない。コードは無い | [基本設計 02 §5.1](../basic-design/02_functions_and_flows.md) | なし |
| FR-GRW-06.2 | 作るときも、GRW-01〜04 と同じく本人だけが読め、点数・評価・配置に使わない | Must | 承認待ち | 承認後の設計で確かめる | AGENTS.md の AI 設計原則、HC-R1〜R4 | なし |

### GRW-07 Career Architecture Studio

| 項目 | 内容 |
|---|---|
| 概要 | 目指す専門性と経験を整理する画面 |
| 利用者とロール | 本人 |
| 画面 | UI-25 `/growth/career`（無い） |
| API | なし |
| スイッチ | なし |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-GRW-07.1 | 本人が目指す専門性と経験を整理でき、90 日計画と目的別の公開を持てる | Could | 承認待ち | ADR-022 P-4・DEC-07 の承認が出るまで作らない。コードは無い | 基本設計 02 §5.1、UC-06 | なし |
| FR-GRW-07.2 | 作るときも、キャリアの記録を人事評価・配置・TSTE のエンジンに自動で渡さない（TSTE では本人が目的ごとに公開したものだけを使う。HC-T6） | Must | 承認待ち | 承認後の設計で確かめる | HC-T6、HC-R3 | なし |

### GRW-08 Career Partner Workspace

| 項目 | 内容 |
|---|---|
| 概要 | キャリア面談の記録を扱う画面 |
| 利用者とロール | —（決めていない） |
| 画面 | UI-31（無い） |
| API | なし |
| スイッチ | なし |

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-GRW-08.1 | キャリア面談の記録を扱う画面・保存・API を作らない | Must | HOLD | DEC-09 で作らないと決めている（ADR-014 の G1、DR-06、HR・Privacy の判断待ち）。コードが無いことを確かめる | [基本設計 02 §5.1](../basic-design/02_functions_and_flows.md) | なし |

---

## 5. 機能要件の集計

「未充足（未検証）」「一部（未検証）」「一部（要確認）」は、それぞれ未充足・一部に数えた。

| 機能 ID | 名前 | 要件数 | 充足 | 一部 | 未充足 | 承認待ち | HOLD |
|---|---|---|---|---|---|---|---|
| TSTE-01 | 入口とロール別の画面 | 7 | 6 | 0 | 1 | 0 | 0 |
| TSTE-02 | シナリオの生成と比較（S1〜S3） | 20 | 16 | 3 | 1 | 0 | 0 |
| TSTE-03 | 拡張シナリオ（S4・S5・S6） | 9 | 7 | 0 | 1 | 1 | 0 |
| TSTE-04 | 根拠ネットワークと差分 | 8 | 8 | 0 | 0 | 0 | 0 |
| TSTE-05 | 補完の計画 | 4 | 4 | 0 | 0 | 0 | 0 |
| TSTE-06 | チームを手で組み替えて評価 | 4 | 4 | 0 | 0 | 0 | 0 |
| TSTE-07 | 再計画（What-if） | 8 | 7 | 1 | 0 | 0 | 0 |
| TSTE-08 | 稼働の見通し | 6 | 5 | 0 | 1 | 0 | 0 |
| TSTE-09 | 判断の記録と確認 | 12 | 8 | 3 | 1 | 0 | 0 |
| TSTE-10 | 支援の依頼・回答・取り消し | 13 | 10 | 1 | 2 | 0 | 0 |
| TSTE-11 | 本人の希望と支援の申し出 | 11 | 9 | 0 | 2 | 0 | 0 |
| TSTE-12 | 案件と Role の条件 | 6 | 6 | 0 | 0 | 0 | 0 |
| TSTE-13 | データの書き出し | 6 | 5 | 0 | 1 | 0 | 0 |
| TSTE-14 | Executive Overview（KPI） | 6 | 5 | 0 | 1 | 0 | 0 |
| DFI-01 | 判断の依頼を作る・出す | 12 | 10 | 0 | 2 | 0 | 0 |
| DFI-02 | 受信箱とレビュー | 11 | 8 | 1 | 2 | 0 | 0 |
| DFI-03 | エスカレーションと委任 | 8 | 6 | 1 | 1 | 0 | 0 |
| DFI-04 | 状態の履歴 | 3 | 3 | 0 | 0 | 0 | 0 |
| DFI-05 | 判断の規則と委任 | 7 | 6 | 0 | 0 | 1 | 0 |
| DFI-06 | 判断待ちの間の業務 | 8 | 5 | 2 | 1 | 0 | 0 |
| DFI-07 | 判断の流れの集計 | 7 | 6 | 0 | 0 | 1 | 0 |
| DFI-08 | 規則の写しの検査 | 5 | 4 | 0 | 1 | 0 | 0 |
| TCI-01 | 案件の要点 | 9 | 7 | 0 | 1 | 1 | 0 |
| TCI-02 | おすすめと説明 | 8 | 5 | 3 | 0 | 0 | 0 |
| TCI-03 | おすすめへの反応 | 5 | 4 | 0 | 1 | 0 | 0 |
| TCI-04 | 一覧に出す種類 | 4 | 3 | 0 | 0 | 1 | 0 |
| TCI-05 | 最初の 30 日 | 10 | 6 | 0 | 3 | 1 | 0 |
| TCI-06 | 使える資産 | 5 | 5 | 0 | 0 | 0 | 0 |
| TCI-07 | 反応の保持期間による削除 | 5 | 3 | 0 | 1 | 1 | 0 |
| GRW-01 | 学びのジャーナル | 10 | 8 | 0 | 2 | 0 | 0 |
| GRW-02 | ジャーナルの書き出しと全部削除 | 4 | 3 | 1 | 0 | 0 | 0 |
| GRW-03 | 成長のスタジオ | 7 | 5 | 1 | 1 | 0 | 0 |
| GRW-04 | 書き出しと削除 | 3 | 2 | 0 | 1 | 0 | 0 |
| GRW-05 | 保持期間による削除 | 5 | 3 | 1 | 0 | 1 | 0 |
| GRW-06 | Responsible Challenge Canvas | 2 | 0 | 0 | 0 | 2 | 0 |
| GRW-07 | Career Architecture Studio | 2 | 0 | 0 | 0 | 2 | 0 |
| GRW-08 | Career Partner Workspace | 1 | 0 | 0 | 0 | 0 | 1 |
| **合計** | | **261** | **202** | **18** | **28** | **12** | **1** |

### 5.1 読み方の注意

- Must の要件で「未充足」「一部」のもの（FR-DFI-02.4 L1 が止まる、FR-TSTE-09.6 OIDC のメンバーの確認、FR-TCI-02.1 参画直後の 1 日のずれ）は、実データや本番の前に直すか、要件を変える判断が要る。
- 「承認待ち」は、承認者（Claude ではない）の判断を待つもの。承認が出ても、ここに書いた要件は承認の内容に合わせて見直す。
- 不変条件（HC-T1〜T7、DFI の L4 と自動承認の禁止、本人専用の記録の管理者からの遮断）に関わる要件は、すべて「充足」。ただし FR-TSTE-02.18（禁止語の試験の対象範囲）が「一部」なので、試験で守られている範囲はその分狭い。
