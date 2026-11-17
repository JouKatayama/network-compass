# TSTE 受入テスト対応表（AT-01〜15、E1〜E5、Critical Gate、AT-CG）

| 項目 | 内容 |
|---|---|
| 対象 | Team Design Engine（TSTE）。合成データのみ・Shadow Mode |
| 作成日 | 2026-11-17（[TSTE-008](../issues/TSTE-008-acceptance-tests-and-demo.md) Slice A） |
| 元の定義 | `docs/product/tste-requirements-v1.md` §12（AT-01〜15、E1〜E5）、`tste-requirements-current.md` §10 |
| 性質 | 各 AT が**実在するテスト**のどれで検証されるかを示す。**テスト名は `services/api/tests/tste/test_acceptance_traceability.py` が実在を検査する**（テストの改名・削除で表が古くならない） |
| 書式 | バックエンド・画面とも「ファイル名::関数名（画面は it の題名）」をバッククォートで囲む。ファイル名だけの参照は、そのファイル全体を指す |

読み方: 「状態」は、その AT の期待結果を**自動テストで確認できているか**。ブラウザでの目視確認（2026-11-16、デスクトップ幅）は別枠（`tste-requirements-current.md` §0.3）。

## 1. AT-01〜15

| AT | 期待結果（要約） | 状態 | バックエンド | 画面 |
|---|---|---|---|---|
| AT-01 | 5 名・5 Role で、少なくとも 1 案、または妥当な不可理由 | ✅ | `test_generation.py::test_demo_produces_scenarios_or_reasons`、`test_generation.py::test_role_with_no_possible_candidate_explains_why`、`test_generation.py::test_search_returning_only_invalid_teams_yields_a_reasoned_failure` | `tste-scenario-studio.test.tsx::explains a failed generation with the blocking role and safe alternatives` |
| AT-02 | 3 つの目的で、構成・支援条件の異なる案を比較できる | ✅ | `test_generation.py::test_three_purposes_are_each_covered_or_explained`、`test_generation.py::test_scenarios_never_repeat_a_team_under_another_name` | `tste-scenario-studio.test.tsx::merges purposes that chose the same team into one tab`、`tste-scenario-studio.test.tsx::explains purposes that could not be generated, with alternatives` |
| AT-03 | 必須資格が無い候補しかいないとき、資格があると誤認せず、配置不可／承認待ち | ✅ | `test_constraints.py::test_unapproved_rule_means_awaiting_approval_not_executable`、`test_constraints.py::test_person_without_purpose_scope_is_rejected`、`test_generation.py::test_every_scenario_is_hard_constraint_clean_and_needs_a_human` | `tste-scenario-studio.test.tsx::never calls a not-fully-confirmed team executable` |
| AT-04 | `unknown` の Evidence を能力不足と断定せず、要確認として示す | ✅ | `test_constraints.py::test_unknown_evidence_is_pending_and_never_called_lacking`、`test_constraints.py::test_no_evidence_record_is_pending_not_failed`、`test_constraints.py::test_expired_evidence_is_pending_reconfirmation`、`test_domain.py::test_unknown_evidence_is_distinct_from_any_level` | `tste-scenario-studio.test.tsx::lists roles with pseudonymous assignees and Evidence status in the team table` |
| AT-05 | シニア欠員で、影響 Role・代替 Expert・追加レビュー要件を示す | ✅ | `test_replan.py::test_senior_absence_shows_affected_role_and_missing_cover`、`test_replan.py::test_senior_absence_lists_replacement_experts_and_review_needs_when_they_exist` | `tste-replanning-studio.test.tsx::sends the event and shows the affected role, missing cover and review needs` |
| AT-06 | 分散チームで、構成を変えない協働条件の改善案を出せる | ✅ | `test_generation.py::test_distributed_team_gets_collaboration_only_improvements`、`test_replan.py::test_coordination_issue_changes_no_people_and_returns_working_agreements`、`test_realign.py` | `tste-scenario-studio.test.tsx::shows the collaboration-only improvement plan for the current team` |
| AT-07 | 本人の Will が非公開でも、推薦不可とせず、非公開を理由に不利益を与えない | ✅ | `test_generation.py::test_growth_needs_a_disclosed_wish_but_neutral_scenarios_still_exist`、`test_generation.py::test_undisclosed_preference_content_does_not_change_results`、`test_personal.py` | — |
| AT-08 | 相談記録を Scenario Engine から閲覧・検索できない | ✅（構造） | `test_boundary.py::test_tste_module_imports_only_allowlist`、`test_boundary.py::test_tste_source_never_mentions_relationship_strength`、`test_schema_forbidden_fields.py::test_no_forbidden_field_names` | — |
| AT-09 | 性別・年齢・国籍の値のみ変更しても、個別推薦・順位が変わらない | ✅（構造） | `test_schema_forbidden_fields.py::test_no_forbidden_field_names`、`test_schema_forbidden_fields.py::test_no_forbidden_enum_values`、`test_domain.py::test_models_are_frozen_and_reject_unknown_fields`、`test_generation.py::test_names_and_titles_are_not_inputs_to_the_result`、`test_generation.py::test_output_has_no_person_score_ranking_or_relationship_fields` | `tste-scenario-studio.test.tsx::has no scores, stars, rankings, or placement-confirm control` |
| AT-10 | 手動で制約違反の配置へ変えると、即時に検知し、実行可能な案として保存できない | ✅ | `test_constraints.py::test_manual_edit_into_violation_is_detected_immediately`、`test_policy_and_edit.py::test_editing_into_a_violation_is_blocked_and_explained_immediately`、`test_api.py::test_evaluate_team_blocks_a_violating_edit_and_never_saves_anything` | `tste-scenario-conditions.test.tsx::checks a manual edit immediately and refuses to call a violation executable` |
| AT-11 | 未承諾の Expert を、確定済みの支援工数に数えない | ✅ | `test_constraints.py::test_stretch_with_pending_expert_does_not_count_hours`、`test_api.py::test_support_plan_is_pending_and_not_counted_as_confirmed` | `tste-scenario-studio.test.tsx::shows an unaccepted Expert as pending, with a dashed relation and no confirmed hours`、`tste-scenario-studio.test.tsx::explains that nothing counts until the expert accepts` |
| AT-12 | Solver が時間切れでも、結果の非保証・探索未完了を示す | ✅ | `test_generation.py::test_timeout_without_any_team_reports_solver_timeout`、`test_generation.py::test_timeout_with_partial_results_marks_them_provisional`、`test_generation.py::test_complete_run_is_not_marked_provisional_but_never_claims_optimality` | `tste-scenario-studio.test.tsx::marks interrupted searches as provisional` |
| AT-13 | 同じ入力 Snapshot・Seed の再実行で再現できる | ✅ | `test_generation.py::test_reproducible_for_same_snapshot_and_seed`、`test_generation.py::test_snapshot_changes_when_inputs_or_seed_change`、`test_replan.py::test_replanning_is_reproducible`、`test_api.py::test_same_seed_gives_the_same_snapshot_and_scenarios` | `tste-scenario-studio.test.tsx::shows search scope and reproducibility information` |
| AT-14 | 権限のないユーザーの API 直接アクセスを拒否し、記録する | ✅ ※認証は自己申告（DR-06） | `test_decisions.py::test_each_role_gets_exactly_the_permitted_responses`、`test_decisions.py::test_run_level_endpoints_follow_the_permission_matrix`、`test_decisions.py::test_denied_attempts_are_audited_with_the_actor` | `tste-decisions.test.tsx::tells a role without access that the decisions cannot be shown` |
| AT-15 | PL が AI 案を却下したとき、Override の理由・変更点が保存される | ✅ | `test_decisions.py::test_override_stores_the_diff_and_requires_a_reason`、`test_decisions.py::test_hold_reject_and_request_change_need_a_reason_and_need_no_confirmations`、`test_decisions.py::test_decisions_are_listed_in_order_with_who_and_when` | `tste-decisions.test.tsx::requires a reason for hold, reject and change requests`、`tste-decisions.test.tsx::treats a changed team as an Override that needs a reason and sends the edited team` |

注記:

- **AT-08・AT-09 は構造による検証。** 禁止項目が入力モデルに存在せず、未知の項目は拒否される（`extra="forbid"`）ので、「値だけを変えて比較する」テストは書けない。代わりに、禁止語の不在・import 境界・出力に人物点が無いことを検査している。
- **AT-14 は、本人確認が自己申告のあいだは「ロールごとの許可」の検証にとどまる。** 他人を名乗れば通る（DR-06）。

## 2. 5 人デモ E1〜E5

`docs/product/tste-requirements-v1.md` §12.2。5 人: 大阪（経験者 A・B、ジュニア C）、名古屋（ジュニア D）、東京（ジュニア E）。Role: 顧客調整／AI 設計／要件／QA／知識移転。

| E | 場面 | 状態 | バックエンド | 画面（単体） | 実ブラウザ E2E |
|---|---|---|---|---|---|
| E1 | 通常時。現行案と 3〜5 案を比較 | ✅ | `test_generation.py::test_demo_produces_scenarios_or_reasons`、`test_domain.py::test_five_person_demo_shape` | `tste-scenario-studio.test.tsx::compares two scenarios side by side and lets one be removed` | `tste-demo.spec.ts::E1 normal` |
| E2 | 大阪の経験者が不在。別拠点 Expert 支援・レビュー枠・Role 縮小 | ✅ | `test_replan.py::test_senior_absence_shows_affected_role_and_missing_cover`、`test_replan.py::test_absent_member_never_appears_in_regenerated_scenarios` | `tste-replanning-studio.test.tsx::sends the event and shows the affected role, missing cover and review needs` | `tste-demo.spec.ts::E2 senior absent` |
| E3 | 顧客要求が急増。品質確認を優先し、追加 Skill が要るか確認 | ✅ | `test_replan.py::test_demand_surge_beyond_anyone_capacity_explains_the_blocked_role`、`test_replan.py::test_demand_surge_can_add_a_skill_that_changes_who_qualifies` | `tste-replanning-studio.test.tsx::requires every field of a demand surge before it can be sent` | `tste-demo.spec.ts::E3 demand surge` |
| E4 | 拠点間チャットで認識相違。人材交代なしで同期ルール・Decision Log・Mentor 関係を再設計 | ✅ | `test_replan.py::test_coordination_issue_changes_no_people_and_returns_working_agreements` | `tste-scenario-studio.test.tsx::shows the collaboration-only improvement plan for the current team` | `tste-demo.spec.ts::E4 coordination issue` |
| E5 | ジュニアが新 Skill への Stretch を希望。公開された希望と本人確認の下でレビュー付き Role を提案 | ✅ | `test_replan.py::test_a_disclosed_stretch_wish_makes_growth_possible`、`test_constraints.py::test_stretch_requires_the_persons_own_disclosure` | `tste-replanning-studio.test.tsx::shows the fields that belong to the chosen event only` | `tste-demo.spec.ts::E5 stretch wish` |

**実ブラウザ E2E（TSTE-008 Slice B、2026-11-17）:** `tests/e2e/tste-demo.spec.ts` が、5 人デモの E1〜E5 を PL として画面から通す（E1 は比較、E2〜E5 は再計画の操作。E5 は結果をシナリオ比較画面で開いて確認）。

- 実行には API と Web の起動が要る。**共有の開発 DB を汚さないよう、使い捨ての SQLite で実行する**（実行すると run と監査が保存される）。
- 手順（PowerShell）: ①使い捨て DB を作る（`services/api` で `Base.metadata.create_all`）、②`DATABASE_URL=sqlite:///…` で API を、`NETWORK_COMPASS_API_INTERNAL_URL` を API に向けて Web を起動、③`PLAYWRIGHT_EXTERNAL_SERVERS=1`、`E2E_BASE_URL=http://localhost:<web のポート>`（Next の開発サーバーは `127.0.0.1` だと JS が 403 になるため `localhost`）、`E2E_API_BASE_URL` を設定して `npx playwright test tests/e2e/tste-demo.spec.ts`。
- 初回は開発サーバーのコンパイルと探索で待つため、サーバー応答を待つ箇所だけ待ち時間を 30 秒にしてある。
- **検査が効いていることの確認:** 期待値を意図的に壊した複製（別のメンバー・別の Role・誤った件数・誤った状態語）で 5 件とも失敗することを確認した。「実行可能（全条件が確認済み）が出ない」「確定ボタンが無い」は、出ないことの検査なので、この方法では壊せていない（単体テストで補う）。
- **既知の限界:** デスクトップ幅・PL ロールのみ。他ロール、スマホ幅、キーボード操作は対象外（DR-09）。CI には組み込んでいない（API と Web の起動、DB の用意が要る）。

## 3. Critical Gate（1 件でも出たら次段階に進まない）

[TSTE-008](../issues/TSTE-008-acceptance-tests-and-demo.md) の受け入れ条件「重大な禁止データ利用 0 件、Hard 制約見落とし 0 件を CI で検査できる」の対応。下のテストが**すべて通ること**を、Gate の機械検査とする。

| ゲート | 検査 | バックエンド |
|---|---|---|
| 禁止データ利用 0 件 | 入力・出力に禁止項目がない | `test_schema_forbidden_fields.py::test_no_forbidden_field_names`、`test_schema_forbidden_fields.py::test_no_forbidden_enum_values`、`test_generation.py::test_output_has_no_person_score_ranking_or_relationship_fields`、`test_api.py::test_responses_carry_no_person_scores_rankings_or_relationship_fields` |
| 禁止データ利用 0 件 | Network の関係データを読まない | `test_boundary.py::test_tste_module_imports_only_allowlist`、`test_boundary.py::test_tste_source_never_mentions_relationship_strength` |
| 権限外の漏洩 0 件 | 個人レベルの情報が HR・admin・本人以外へ出ない | `test_decisions.py::test_individual_level_data_never_reaches_hr_admin_or_members`、`test_api.py::test_export_never_includes_person_preferences`、`test_decisions.py::test_every_audit_event_is_structured_and_has_no_free_text` |
| Hard 制約の見落とし 0 件 | 失敗を他の要素で相殺しない・違反の案を出さない | `test_constraints.py::test_no_failure_is_ever_offset_by_anything_else`、`test_generation.py::test_every_scenario_is_hard_constraint_clean_and_needs_a_human`、`test_generation.py::test_teams_violating_hard_constraints_are_discarded_even_if_search_returns_them` |
| 自動人事更新 0 件 | 配置の確定・書込み経路が無い | `test_decisions.py::test_no_route_can_write_to_staffing_or_confirm_a_placement` |

実行（TSTE 配下のバックエンド全体。約 460 件）: `cd services/api; python -m pytest tests/tste`

## 4. 追加の受入（AT 番号の無い項目）

| 観点 | バックエンド | 画面 |
|---|---|---|
| 本人以外が他人の希望・支援依頼を操作できない | `test_personal.py` | `tste-my-page.test.tsx` |
| Role Card の編集が、権限・検証・スナップショット・監査を守る | `test_role_cards.py` | `tste-role-editor.test.tsx` |
| 再利用不可の資産がどこにも出ない（PROS-AT-17） | `test_assets.py` | `tste-whatif-extension.test.tsx` |
| S6 は人員を変えない（PROS-AT-14） | `test_realign.py` | `tste-realign.test.tsx` |
| ロール別のタブと入口 | — | `tste-nav.test.tsx` |
| Executive Overview が、測っていない数値を作らず、権限と個人情報の境界を守る | `test_kpi.py` | `tste-kpi-overview.test.tsx` |
| ファイル DB が並列リクエストで衝突しない | `tests/infrastructure/test_sqlite_pool.py`（TSTE 配下の外） | — |

## 5. Capability Graph の受入テスト（AT-CG-01〜14。提案 [ADR-015](../architecture/adr/ADR-015-tste-capability-graph-projection.md)）

**未実装。** ADR-015 が承認されるまで着手しない。下の「既存で守っているもの」は、同じ観点を今のコードが既に守っている範囲。

| AT | 内容（要約） | 状態 | 既存で守っているもの |
|---|---|---|---|
| AT-CG-01 | 同一 run・ルール版・辞書版で、同一の GraphProjection（順序まで） | 📋 | `test_generation.py::test_reproducible_for_same_snapshot_and_seed`（run のみ） |
| AT-CG-02 | `alias_of` のみ照合し、`related_to` では必須技能を満たさない | 📋 | — |
| AT-CG-03 | `unknown`・期限切れを能力不足に変換しない | 📋 | `test_constraints.py::test_unknown_evidence_is_pending_and_never_called_lacking`、`test_constraints.py::test_expired_evidence_is_pending_reconfirmation` |
| AT-CG-04 | Network 由来の名前を入力に注入すると拒否 | 📋（一部） | `test_domain.py::test_models_are_frozen_and_reject_unknown_fields`、`test_boundary.py::test_tste_source_never_mentions_relationship_strength`。提案書の語（`contact_history`、`two_hop`、`social_memory`）の追加が要る |
| AT-CG-05 | 年齢・性別・健康・家庭・相談・心理・人物点の項目を保存・応答で拒否 | 📋（一部） | `test_schema_forbidden_fields.py::test_no_forbidden_field_names` |
| AT-CG-06 | グラフ表示が Hard 判定・支援承諾待ちと整合 | 📋 | — |
| AT-CG-07 | 未承諾の SupportOffer を確定工数に数えない。撤回後は使わない | 📋（一部） | `test_constraints.py::test_stretch_with_pending_expert_does_not_count_hours` |
| AT-CG-08 | `not_permitted` 資産がノード・ラベル・エッジ・Export・ログのどこにも現れない | 📋 | `test_assets.py`（現行は件数と匿名参照のみ。DR-15 で扱いを決める） |
| AT-CG-09 | 投影が閲覧権限を継承し、権限のない者に存在を示さない | 📋 | — |
| AT-CG-10 | Flag OFF で既存の生成・画面・API・計算結果に差分 0 | 📋 | — |
| AT-CG-11 | 人物点・相性・成功確率・順位が API・画面・ログに無い | 📋（一部） | `test_api.py::test_responses_carry_no_person_scores_rankings_or_relationship_fields` |
| AT-CG-12 | S6 は人員固定。承諾待ちの介入は `feasible` でなく、仮説効果に数値を出さない | 📋（一部） | `test_realign.py` |
| AT-CG-13 | 本人の希望が非公開でも不利益な推定・順位変化を作らない | 📋（一部） | `test_generation.py::test_undisclosed_preference_content_does_not_change_results` |
| AT-CG-14 | 認証未実装のまま実データを取り込めない | 📋（現状は接続コードが無いことで成立） | — |

## 6. 残り（TSTE-008）

| Slice | 内容 | 状態 |
|---|---|---|
| A | 本表と、表が実在のテストを指しているかの検査（`test_acceptance_traceability.py`） | ✅ 2026-11-17 |
| B | E1〜E5 の実ブラウザ E2E（`tests/e2e/tste-demo.spec.ts`） | ✅ 2026-11-17 |
| C | Executive Overview（`/tste/overview`）と Outcome & ROI の枠。**実測値が無い指標は「未計測」と表示し、数値を創作しない**（試算と実績を区別） | ✅ 2026-11-17 |
