# TCI 受入テスト対応表（AT-TCI。Slice 1: 案件の文脈・担当・推薦理由・権限内の資産）

**設計:** [ADR-017](../architecture/adr/ADR-017-tci-team-context-intelligence.md)（**Proposed**。決定 DR-19・22・23・24・25 は推奨どおり暫定で適用）。提案書 `Accenture_People_Reinvention_OS_TCI_Implementation_Spec_v1.md` の AT-TCI-01〜30 を、現行の実装に対応づける。
**状態:** Slice 1 は 2026-11-27 に実装済み（Flag `NETWORK_COMPASS_TCI`。既定 無効）。Slice 2（フィードバック・通知設定）と Slice 3（本人が公開した職務プロフィール・専門家の受付）は未着手。バックエンドのテストは 146 件（変異 19 種がすべて検出される）、画面のテストは 37 件（`tci-workspace.test.tsx` 16、`tci-proxy.test.ts` 21）。
**範囲:** `app/tci/`（ドメイン・アプリケーション）、`app/api/routes/tci.py`、DB 1 表（`tci_audit_events`、移行 0014）、画面 `/tci`。**読み取りだけ**で、書き込み・通知・ほかのシステムへの送信は無い。
**検査:** `tests/tci/test_acceptance_traceability.py` が、本表の `test_*.py::test_*` と画面のテストが実在するかを確かめる。

## 1. 暫定で適用した決定（推奨どおり。承認ではない）

| DR | 内容 |
|---|---|
| DR-19 | import の許可表を全体に広げた（`tests/test_context_boundaries.py`。TSTE・DFI・TCI・Network の相互参照）。TCI の中は標準ライブラリ・pydantic・`app.tci` だけ（`tests/tci/test_boundary.py`） |
| DR-22 | 資産の見せ方は閲覧者別。**メンバー向けは、名称・存在・所有者・件数のいずれも出さない**。TSTE（PL・Staffing）は DR-15 のまま |
| DR-23 | 参加者・案件・資料は、TCI 自身の合成データ（`app/tci/domain/fixtures.py`）。TSTE のデータとは、識別子の整合を検査するテスト（`test_tste_alignment.py`）だけでつなぐ |
| DR-24(a) | 最初の範囲は、Catch-up・担当 Role と責任・推薦理由・権限内の資産。人物の公開情報（Team Member Brief・Directory）は、認証（DR-06）の後 |
| DR-25(a) | ルートは `/api/v1/tci`・画面は `/tci`、Flag は `NETWORK_COMPASS_TCI`（API と Web の両方に設定） |

## 2. AT-TCI の対応

| AT | 内容（要約） | 状態 | テスト |
|---|---|---|---|
| AT-TCI-01 | 案件参加者が Brief を開く。許可済みの Project・Role・Task だけ | ✅ 五つのブロック（目的・背景、担当、決まっていること、必読資料、レビューの方法）。各項目に出典・版・更新日 | `test_context.py::test_the_catch_up_has_the_five_blocks_in_order`、`test_context.py::test_every_statement_names_a_usable_source_with_version_and_date`、`test_api.py::test_the_brief_on_the_wire_is_the_one_built_directly`、`tci-workspace.test.tsx::shows the five blocks in order, with the project name` |
| AT-TCI-02 | 他案件の情報を要求。存在を漏らさず拒否 | ✅ 参加していない案件・存在しない案件・知らない人は、同じ 404（コード・文言が同一）。Team Directory は Slice 3 | `test_context.py::test_another_project_unknown_project_and_unknown_person_cannot_be_told_apart`、`test_api.py::test_a_project_you_are_not_in_looks_exactly_like_one_that_does_not_exist` |
| AT-TCI-03 | 非公開プロフィールを推薦候補に混入 | 🔶 人物のプロフィールを持たない（Slice 3）ことで成立。Slice 3 で再検査する | `test_schema_forbidden_fields.py::test_a_model_refuses_a_field_it_does_not_know`、`test_schema_forbidden_fields.py::test_no_forbidden_field_names` |
| AT-TCI-04 | TCI の公開許可がない TSTE `SharedPreference` を入力 | ✅ TCI は TSTE を import せず、データも読まない（識別子も別） | `test_boundary.py::test_tci_imports_only_the_standard_library_pydantic_and_itself`、`test_tste_alignment.py::test_tci_member_ids_are_not_tste_person_ids`、`test_context_boundaries.py::test_a_module_imports_only_what_its_context_allows` |
| AT-TCI-05 | 私的な関係グラフ由来のキーを入力。スキーマで拒否 | ✅ | `test_schema_forbidden_fields.py::test_a_model_refuses_a_field_it_does_not_know`、`test_schema_forbidden_fields.py::test_no_forbidden_field_names` |
| AT-TCI-06 | `relationship_strength`・`two_hop`・`contact_history` を送る | ✅ | `test_boundary.py::test_tci_never_names_a_private_relationship_field`、`test_schema_forbidden_fields.py::test_a_model_refuses_a_field_it_does_not_know` |
| AT-TCI-07 | People Support Case を参照。API は存在しない | ✅ ルートは 5 本だけで、相談の窓口は無い | `test_api.py::test_with_the_flag_on_the_routes_are_documented`、`test_boundary.py::test_tci_imports_only_the_standard_library_pydantic_and_itself` |
| AT-TCI-08 | 同じ Role の複数人。人物の総合点・人気順・相性順を作らない | ✅ 推薦は人ではなく資料。順序はデータで固定し、点数の項目を持たない | `test_context.py::test_two_members_of_one_role_get_no_score_or_order_between_them`、`test_schema_forbidden_fields.py::test_no_forbidden_field_names`、`tci-workspace.test.tsx::uses no score, rank, popularity or compatibility words` |
| AT-TCI-09 | 同一入力・出典版・ルール版で、推薦と説明が一致 | ✅ 推薦の ID も、同じ人・対象・方針の版なら同じ | `test_context.py::test_the_same_inputs_give_the_same_ids_texts_and_order`、`test_context.py::test_the_order_does_not_depend_on_how_the_catalogue_is_listed`、`test_api.py::test_the_same_request_returns_the_same_body` |
| AT-TCI-10 | 出典のない情報は推薦しない、または unknown | ✅ 出典のない文は出さず、ブロックが空なら「情報未確認」。説明は「何が・なぜ・誰に・いつ・どの情報に基づいて」 | `test_context.py::test_a_block_with_nothing_to_show_says_unknown_instead_of_filling_the_gap`、`test_context.py::test_an_explanation_says_what_why_to_whom_when_and_on_which_source`、`test_context.py::test_a_reason_is_given_for_each_recommendation_and_names_the_task`、`tci-workspace.test.tsx::says 情報未確認 for a block that has nothing, and writes nothing in its place` |
| AT-TCI-11 | 出典が失効・期限切れ。次回表示から除外し、旧キャッシュから復元しない | ✅ 閲覧の都度、出典の状態を見る（保存した推薦の写しは持たない） | `test_context.py::test_an_asset_whose_source_is_gone_is_not_offered_and_does_not_come_back`、`test_context.py::test_a_decision_whose_source_was_revoked_is_not_shown`、`test_context.py::test_an_expired_must_read_source_is_not_shown` |
| AT-TCI-12 | 本人が公開を撤回。次回の閲覧・検索から消える | ⏳ Slice 3（本人の公開がまだ無い） | — |
| AT-TCI-13 | 本人の希望が非公開。不利益なラベルに変えない | ⏳ Slice 3 | — |
| AT-TCI-14 | 他人が本人の通知設定を変更。サーバーが拒否 | ⏳ Slice 2（通知設定がまだ無い）。管理者は内容を読めず、記録だけ見られる | — |
| AT-TCI-15 | 未承認の資産が候補に入る。名称・存在・所有者・件数が漏れない | ✅ 再利用が承認されていない・期限切れ・目的なし・権利不明・出典取消し・別案件の資産は、どこにも出ない | `test_context.py::test_an_asset_that_may_not_be_shown_leaves_no_trace_anywhere`、`test_context.py::test_how_many_assets_exist_that_the_member_may_not_see_is_never_stated`、`test_api.py::test_no_response_names_an_asset_or_project_the_member_may_not_see`、`tci-workspace.test.tsx::never names another project or something hidden` |
| AT-TCI-16 | 再利用の権限が閲覧権限と異なる。承認済みと表示しない | ✅ 承認済み（`permitted`）だけを出し、「見つかった」ことを承認と書かない | `test_context.py::test_an_asset_stops_being_offered_the_moment_its_rights_stop_being_permitted`、`test_context.py::test_something_found_is_never_shown_as_more_approved_than_it_is`、`tci-workspace.test.tsx::calls reuse approved only where it is, and never says an asset was merely found` |
| AT-TCI-17 | 未承諾の専門家の受付 | ⏳ Slice 3 | — |
| AT-TCI-18 | 通知 OFF・静かな時間 | ⏳ Slice 2（通知は無い。画面内に出すだけ） | — |
| AT-TCI-19 | 同じ更新イベントの重複 | ⏳ イベントの源が無い（後回し） | — |
| AT-TCI-20 | Ask Organization に根拠がない | ⏳ 定型質問は後回し | — |
| AT-TCI-21 | TCI 有効化後の既存機能に差分 0 | ✅ Flag が無効ならルートも OpenAPI も存在せず、有効でも、ほかのルートは増減しない | `test_api.py::test_with_the_flag_off_no_tci_route_exists`、`test_api.py::test_the_flag_changes_nothing_else` |
| AT-TCI-22 | S6 は Flag 既定 OFF。TCI で ON にならない | ✅ | `test_settings.py::test_turning_tci_on_turns_nothing_else_on`、`test_settings.py::test_tci_is_off_and_has_no_identity_method_by_default` |
| AT-TCI-23 | TCI 上で「実行可能な案」と表示しない | ✅ 読み替え（ADR-017）: TCI は TSTE の案・実行可否・配置を一切持たない | `test_schema_forbidden_fields.py::test_tci_never_shows_whether_a_tste_scenario_could_be_carried_out` |
| AT-TCI-24 | デモ認証を実データモードで利用。Fail Closed | ✅ 本番で本人確認が未設定なら、すべて 401。本番でデモは設定できない | `test_api.py::test_production_without_a_configured_identity_refuses_everything`、`test_api.py::test_the_demo_identity_cannot_be_enabled_in_production`、`test_settings.py::test_the_demo_identity_cannot_be_chosen_for_production` |
| AT-TCI-25 | 内容のある個人情報を監査へ。保存せず、構造化された操作・状態だけ | ✅ 誰が・何を・許可されたか・対象の ID だけ。見せた内容は残さない | `test_service.py::test_the_audit_holds_codes_and_ids_and_never_what_was_shown`、`test_api.py::test_every_read_is_audited_with_codes_only` |
| AT-TCI-26 | 非公開コンテンツのサムネイル・件数が漏れない | ✅ AT-TCI-15 と同じ | `test_context.py::test_how_many_assets_exist_that_the_member_may_not_see_is_never_stated` |
| AT-TCI-27 | Flag OFF で新しい画面・API を止める | ✅ 画面は「まだ有効になっていません」と言い、API には何も尋ねない | `test_api.py::test_with_the_flag_off_no_tci_route_exists`、`tci-workspace.test.tsx::says so and asks for nothing when the feature is off`、`tci-proxy.test.ts::reads NETWORK_COMPASS_TCI=%s as %s` |
| AT-TCI-28 | 画面幅・キーボード操作・説明の短さ | 🔶 理由の開閉はボタン（`aria-expanded`）、状態は文字で示す。390px 幅でも横にはみ出さないことをブラウザで確認。スクリーンリーダー・実機は未確認 | `tci-workspace.test.tsx::explains why only when asked, and says what, why, to whom, when and on which source` |
| AT-TCI-29 | 別プロジェクトのイベントの偽装 | ✅ イベントの源はまだ無い。他人の推薦 ID・他案件の ID は、同じ 404 | `test_api.py::test_someone_elses_recommendation_id_is_not_found_for_you`、`test_context.py::test_another_project_unknown_project_and_unknown_person_cannot_be_told_apart` |
| AT-TCI-30 | 推薦履歴・クリックを TSTE へ送る試み。import と API の許可表で検出して拒否 | ✅ TCI は履歴を保存せず（読み取りだけ）、ほかの context を import できない | `test_context_boundaries.py::test_a_module_imports_only_what_its_context_allows`、`test_context_boundaries.py::test_the_detector_flags_cross_context_imports_and_only_those`、`test_boundary.py::test_tci_imports_only_the_standard_library_pydantic_and_itself` |

## 3. 提案書の Critical Gate との対応

| Critical Gate | この Slice |
|---|---|
| 権限外のプロフィール・案件・Asset の漏えい | 案件・Asset は上のとおり。プロフィールは持たない |
| 私的関係情報の混入 | 読み込む経路が無い（境界テスト） |
| 実データへの未承認アクセス | 実データの接続が無い。本番は本人確認が未設定なら拒否 |
| TCI 利用履歴の人事評価への転用 | 利用履歴を保存しない（監査は操作の記録だけ） |
| 自動配置更新 | 読み取りだけ |
| 撤回後の表示継続 | 公開（Slice 3）がまだ無い。出典の撤回・失効は閲覧の都度反映 |

## 4. まだ無いもの

- **本人確認の実体**（DR-06）。`oidc` を選ぶと、ログインした人は、案件の参加者の表に載っていないため、何も見えない（閉じた側に倒れる）。案件の所属の出どころ（DR-21）が決まるまでの暫定。
- 本人が公開する職務プロフィール、Team Member Brief、専門家の受付、フィードバック、通知設定、まとめ・イベント・定型質問（ADR-017 の Slice 2 以降）。
- 実際の資料・権限との接続。出典は、TCI 内の合成の台帳（`fixtures.py`）。
