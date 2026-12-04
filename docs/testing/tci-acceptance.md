# TCI 受入テスト対応表（AT-TCI。Slice 1: 案件の文脈・担当・推薦理由・権限内の資産。Slice 2: 反応と表示の選択）

**設計:** [ADR-017](../architecture/adr/ADR-017-tci-team-context-intelligence.md)（**Proposed**。決定 DR-19・22・23・24・25 は推奨どおり暫定で適用）。提案書 `Accenture_People_Reinvention_OS_TCI_Implementation_Spec_v1.md` の AT-TCI-01〜30 を、現行の実装に対応づける。
**状態:** Slice 1 は 2026-11-27、Slice 2（フィードバックと表示の選択）は 2026-11-28 に実装済み（Flag `NETWORK_COMPASS_TCI`。既定 無効）。Slice 3（本人が公開した職務プロフィール・専門家の受付）は未着手。Slice 2 のバックエンドの検査は 38 件（規則を 1 つずつ壊した 11 種がすべて検出される）、画面の検査は 14 件（`tci-feedback.test.tsx`。壊した 8 種がすべて検出される）に、中継の検査 `tci-proxy.test.ts` の更新。「通知」は、通知を送る仕組みがまだ無いため作らず、実際に効く「表示の選択」とした。
**範囲:** `app/tci/`（ドメイン・アプリケーション）、`app/api/routes/tci.py`、DB 3 表（`tci_audit_events`＝移行 0014、`tci_feedback`・`tci_preferences`＝移行 0015）、画面 `/tci`。書き込みは、本人の反応と表示の選択の 2 つだけで、通知・ほかのシステムへの送信は無い。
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
| AT-TCI-07 | People Support Case を参照。API は存在しない | ✅ 操作は 9 本だけ（S2-10）で、相談の窓口は無い | `test_api.py::test_with_the_flag_on_the_routes_are_documented`、`test_boundary.py::test_tci_imports_only_the_standard_library_pydantic_and_itself` |
| AT-TCI-08 | 同じ Role の複数人。人物の総合点・人気順・相性順を作らない | ✅ 推薦は人ではなく資料。順序はデータで固定し、点数の項目を持たない | `test_context.py::test_two_members_of_one_role_get_no_score_or_order_between_them`、`test_schema_forbidden_fields.py::test_no_forbidden_field_names`、`tci-workspace.test.tsx::uses no score, rank, popularity or compatibility words` |
| AT-TCI-09 | 同一入力・出典版・ルール版で、推薦と説明が一致 | ✅ 推薦の ID も、同じ人・対象・方針の版なら同じ | `test_context.py::test_the_same_inputs_give_the_same_ids_texts_and_order`、`test_context.py::test_the_order_does_not_depend_on_how_the_catalogue_is_listed`、`test_api.py::test_the_same_request_returns_the_same_body` |
| AT-TCI-10 | 出典のない情報は推薦しない、または unknown | ✅ 出典のない文は出さず、ブロックが空なら「情報未確認」。説明は「何が・なぜ・誰に・いつ・どの情報に基づいて」 | `test_context.py::test_a_block_with_nothing_to_show_says_unknown_instead_of_filling_the_gap`、`test_context.py::test_an_explanation_says_what_why_to_whom_when_and_on_which_source`、`test_context.py::test_a_reason_is_given_for_each_recommendation_and_names_the_task`、`tci-workspace.test.tsx::says 情報未確認 for a block that has nothing, and writes nothing in its place` |
| AT-TCI-11 | 出典が失効・期限切れ。次回表示から除外し、旧キャッシュから復元しない | ✅ 閲覧の都度、出典の状態を見る（保存した推薦の写しは持たない） | `test_context.py::test_an_asset_whose_source_is_gone_is_not_offered_and_does_not_come_back`、`test_context.py::test_a_decision_whose_source_was_revoked_is_not_shown`、`test_context.py::test_an_expired_must_read_source_is_not_shown` |
| AT-TCI-12 | 本人が公開を撤回。次回の閲覧・検索から消える | ⏳ Slice 3（本人の公開がまだ無い） | — |
| AT-TCI-13 | 本人の希望が非公開。不利益なラベルに変えない | ⏳ Slice 3 | — |
| AT-TCI-14 | 他人が本人の設定を変更。サーバーが拒否 | ✅ 設定は、呼び出した本人の分しか読み書きできない（本文に他人を書けない）。管理者は設定にも反応にも触れず、記録だけ見られる | `test_member_state.py::test_a_settings_body_cannot_name_another_person_or_an_unknown_kind`、`test_member_state.py::test_an_administrator_is_refused_everywhere_here`、`test_member_state.py::test_a_choice_hides_the_other_kind_in_the_members_own_list_only` |
| AT-TCI-15 | 未承認の資産が候補に入る。名称・存在・所有者・件数が漏れない | ✅ 再利用が承認されていない・期限切れ・目的なし・権利不明・出典取消し・別案件の資産は、どこにも出ない | `test_context.py::test_an_asset_that_may_not_be_shown_leaves_no_trace_anywhere`、`test_context.py::test_how_many_assets_exist_that_the_member_may_not_see_is_never_stated`、`test_api.py::test_no_response_names_an_asset_or_project_the_member_may_not_see`、`tci-workspace.test.tsx::never names another project or something hidden` |
| AT-TCI-16 | 再利用の権限が閲覧権限と異なる。承認済みと表示しない | ✅ 承認済み（`permitted`）だけを出し、「見つかった」ことを承認と書かない | `test_context.py::test_an_asset_stops_being_offered_the_moment_its_rights_stop_being_permitted`、`test_context.py::test_something_found_is_never_shown_as_more_approved_than_it_is`、`tci-workspace.test.tsx::calls reuse approved only where it is, and never says an asset was merely found` |
| AT-TCI-17 | 未承諾の専門家の受付 | ⏳ Slice 3 | — |
| AT-TCI-18 | 通知 OFF・静かな時間 | ⏳ 通知を送る仕組みが無い（画面内に出すだけ）。Slice 2 で作ったのは表示の選択だけ | — |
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
| AT-TCI-30 | 推薦履歴・クリックを TSTE へ送る試み。import と API の許可表で検出して拒否 | ✅ 閲覧・クリックは保存しない。保存するのは、本人が自分で付けた反応と表示の選択だけで、TCI の外から読めない（S2-09）。ほかの context を import できない | `test_context_boundaries.py::test_a_module_imports_only_what_its_context_allows`、`test_context_boundaries.py::test_the_detector_flags_cross_context_imports_and_only_those`、`test_boundary.py::test_tci_imports_only_the_standard_library_pydantic_and_itself` |

## 3. 提案書の Critical Gate との対応

| Critical Gate | この Slice |
|---|---|
| 権限外のプロフィール・案件・Asset の漏えい | 案件・Asset は上のとおり。プロフィールは持たない |
| 私的関係情報の混入 | 読み込む経路が無い（境界テスト） |
| 実データへの未承認アクセス | 実データの接続が無い。本番は本人確認が未設定なら拒否 |
| TCI 利用履歴の人事評価への転用 | 閲覧・クリックを保存しない。保存するのは本人の反応と選択だけで、本人以外は読めず、集計も作らない。監査は操作の種類と対象の ID だけ |
| 自動配置更新 | 読み取りだけ |
| 撤回後の表示継続 | 公開（Slice 3）がまだ無い。出典の撤回・失効は閲覧の都度反映 |

## 4. まだ無いもの

- **本人確認の実体**（DR-06）。`oidc` を選ぶと、ログインした人は、案件の参加者の表に載っていないため、何も見えない（閉じた側に倒れる）。案件の所属の出どころ（DR-21）が決まるまでの暫定。
- 本人が公開する職務プロフィール、Team Member Brief、専門家の受付（Slice 3）、通知を送る仕組み、まとめ・イベント・定型質問。
- **誤情報の反応を、データの持ち主に知らせる仕組み**（提案書 FR-020 の後半）。いまは、誤情報と付けた資料を、**その本人の一覧からだけ**隠す（本人が戻せる）。元のデータの誤りは直らず、持ち主への連絡は手作業。集計して知らせるには、HC-R4 の例外が要るため作らない。
- **反応の保存期間の数字（90 日）。** ユーザーが推奨のとおりに決めた**仮置き**で、Privacy の確認が要る。表示の選択（種類）は、期限を設けない（設定が黙って戻るのを避けるため）。人ごとの集計・全体の集計（表示率・有用率）も、作っていない。
- 実際の資料・権限との接続。出典は、TCI 内の合成の台帳（`fixtures.py`）。

## 5. Slice 2 の追加の検査（フィードバックと表示の選択）

提案書の AT-TCI-01〜30 には無い、Slice 2 で守る規則。上の AT-TCI-14 はここで済み、AT-TCI-18（通知）は、通知そのものが無いため、まだ残る。

| 検査 | 内容 | テスト |
|---|---|---|
| S2-01 | 反応（役に立った・不要・誤情報）は、付けた本人だけが読める。人ごとの合計や、メンバーをまたぐ一覧は作らない | `test_member_state.py::test_feedback_is_read_back_only_for_the_member_who_gave_it`、`test_member_state.py::test_the_feedback_table_never_returns_another_members_answer`、`test_member_state.py::test_another_member_sees_none_of_it` |
| S2-02 | 自分に出ていない推薦（他人の ID も、存在しない ID も）への反応は、同じ 404 で、何も保存しない | `test_member_state.py::test_feedback_about_something_you_are_not_shown_is_refused_like_an_unknown_id`、`test_member_state.py::test_someone_elses_id_and_an_unknown_id_get_the_same_answer_and_save_nothing`、`test_member_state.py::test_feedback_for_a_project_you_are_not_in_looks_like_one_that_does_not_exist` |
| S2-03 | 「役に立った」「不要」は、表示を変えない（内容・並び・他人の一覧） | `test_member_state.py::test_feedback_other_than_wrong_info_changes_nothing_about_what_is_shown`、`test_member_state.py::test_other_members_lists_are_unaffected_by_my_feedback`、`test_member_state.py::test_only_wrong_info_sets_an_item_aside`、`tci-feedback.test.tsx::does not change what is listed when a reaction other than wrong information is given` |
| S2-04 | 後の反応は、同じ推薦への前の反応を置き換える（本人の分だけ） | `test_member_state.py::test_feedback_is_saved_for_the_member_and_replaces_the_earlier_answer`、`test_member_state.py::test_a_later_answer_replaces_the_earlier_one_for_that_member_only`、`tci-feedback.test.tsx::replaces an earlier reaction instead of adding a second` |
| S2-05 | 管理者は、反応にも設定にも触れない（記録だけ見られる） | `test_member_state.py::test_an_administrator_can_neither_give_nor_read_feedback_or_settings`、`test_member_state.py::test_an_administrator_is_refused_everywhere_here` |
| S2-06 | 監査は、操作の種類と対象の ID だけ。反応のラベルも、表示の選択も残さない | `test_member_state.py::test_the_audit_holds_codes_and_never_the_label_or_the_choice`、`test_member_state.py::test_the_audit_over_the_wire_holds_codes_and_never_the_label_or_the_choice` |
| S2-07 | 表示の選択は、本人の一覧にだけ効く。既定は全種類。通知は送らず、画面にもそう書く | `test_member_state.py::test_a_choice_hides_the_other_kind_in_the_members_own_list_only`、`test_member_state.py::test_settings_start_with_everything_and_a_choice_changes_only_my_list`、`tci-feedback.test.tsx::saves the choice and the list follows it`、`tci-feedback.test.tsx::is honest that nothing is notified` |
| S2-08 | 設定・反応の本文は、他人を名指せず、未知の種類やラベルを受け付けない | `test_member_state.py::test_settings_refuse_unknown_kinds_and_unknown_fields`、`test_member_state.py::test_a_settings_body_cannot_name_another_person_or_an_unknown_kind`、`test_member_state.py::test_feedback_cannot_be_given_with_an_unknown_label`、`test_member_state.py::test_a_bad_label_or_an_extra_field_is_refused` |
| S2-09 | 反応・選択は、TCI の外から読めない。他の context は、保存先も、その型も import できない | `test_member_state.py::test_nothing_outside_tci_reads_or_names_what_members_said`、`test_member_state.py::test_no_context_besides_tci_imports_the_feedback_or_preference_modules` |
| S2-10 | 操作は、正確にこの 16 本（Slice 2 の 11 本: 読み取り 7、本人の書き込み 4: 反応の保存・取り消し 1 件・全部取り消し、表示の選択。Slice 4 の 5 本: 30 日計画の読み取り 1、本人の書き込み 4）。受付窓口・通知の箱は無い | `test_member_state.py::test_the_operations_are_exactly_these_and_include_no_inbox_or_counselling_window` |
| S2-11 | 画面から通るのは、反応と設定の PUT 2 本と、反応の取り消し（DELETE）2 本（1 件・全部）だけ。監査・他の PUT・他の DELETE・他のメソッドは通らず、同じサイトからでない PUT・DELETE は 403 | `tci-proxy.test.ts::exposes a handler for GET, PUT and DELETE and for no other method`、`tci-proxy.test.ts::answers 404 for DELETE %s without asking the API`、`tci-proxy.test.ts::refuses a DELETE that does not come from this site`、`tci-proxy.test.ts::refuses a DELETE of all reactions that does not come from this site`、`tci-proxy.test.ts::answers 404 for PUT %s without asking the API`、`tci-proxy.test.ts::refuses PUT %s that does not come from this site` |
| S2-12 | 禁止語（点数・順位・人気・相性など）が、新しい型にも画面にも無い | `test_schema_forbidden_fields.py::test_no_forbidden_field_names`、`test_schema_forbidden_fields.py::test_no_forbidden_enum_values`、`tci-feedback.test.tsx::uses no score, rank, popularity or compatibility words` |
| S2-13 | 「誤情報」を付けた資料は、**付けた本人の一覧からだけ**隠れ、「隠した資料」に残る。ほかの反応・ほかの人の一覧は変わらない。隠れた分の次の候補が入り、種類の選択に従う | `test_member_state.py::test_an_item_marked_wrong_leaves_the_members_list_and_is_kept_apart`、`test_member_state.py::test_only_wrong_info_sets_an_item_aside`、`test_member_state.py::test_the_next_candidate_takes_the_place_of_one_set_aside`、`test_member_state.py::test_setting_an_item_aside_is_invisible_to_every_other_member`、`test_member_state.py::test_the_hidden_list_follows_the_members_choice_of_kinds`、`tci-feedback.test.tsx::takes that card out of the list at once, says so, and keeps it under 'hidden'` |
| S2-14 | 本人は、いつでも反応を取り消して、資料を一覧に戻せる。取り消しは本人の行だけに効き、他人の ID・存在しない ID は同じ 404、管理者は 403。監査は操作と対象の ID だけ | `test_member_state.py::test_taking_back_the_reaction_returns_the_item_and_removes_the_row`、`test_member_state.py::test_taking_back_touches_only_that_members_row`、`test_member_state.py::test_taking_back_something_you_are_not_shown_is_refused_like_an_unknown_id`、`test_member_state.py::test_an_administrator_cannot_take_feedback_back`、`test_member_state.py::test_removing_an_answer_removes_that_members_row_only`、`tci-feedback.test.tsx::brings the item back to the list with one button, which takes the reaction back` |
| S2-15 | 反応は、最後に更新してから 90 日（仮置き）を過ぎたものを、運用者が**日数だけで**消す（誰の・どの資料・どのラベルかは読まず、数だけを出す）。既定は予行、`--commit` に `--operator`、1 日未満は拒む。本人は、自分の反応を、確認のうえで全部消せる（他人の行は消えない）。表示の選択は期限なし | `test_tci_feedback_retention.py::test_a_commit_deletes_only_what_is_older_than_the_period`、`test_tci_feedback_retention.py::test_a_reaction_exactly_at_the_limit_is_kept`、`test_tci_feedback_retention.py::test_it_prints_one_number_and_no_member_item_or_label`、`test_tci_feedback_retention.py::test_a_dry_run_counts_and_deletes_nothing`、`test_tci_feedback_retention.py::test_display_choices_are_not_expired`、`test_member_state.py::test_a_member_can_take_back_everything_and_only_their_own`、`test_member_state.py::test_removing_all_answers_removes_that_members_rows_only`、`tci-feedback.test.tsx::asks before it deletes, and nothing is sent until the member agrees`、`tci-feedback.test.tsx::deletes everything on agreement, brings hidden items back and confirms it`、`tci-feedback.test.tsx::drops the earlier 'set aside' notice once everything is erased` |

## 6. Slice 4 の検査（本人の 30 日計画）

| ID | 内容 | 試験 |
|---|---|---|
| S4-01 | 計画は 4 つの期間。案件の項目は、使える出典があるものだけ（取り消し・期限切れの出典は出ない）。今日の期間は 1 つだけ、30 日を過ぎた人・参画前の人には出さない | `test_onboarding.py::test_the_plan_has_the_four_periods_in_order_and_marks_today`、`test_onboarding.py::test_each_project_item_has_a_usable_source_and_nothing_else_is_listed`、`test_onboarding.py::test_an_item_whose_source_is_gone_is_not_listed`、`test_onboarding.py::test_today_belongs_to_exactly_one_period_inside_the_first_thirty_days`、`test_onboarding.py::test_after_the_first_thirty_days_the_plan_is_still_there_but_marks_no_period_as_now`、`test_onboarding.py::test_before_the_join_date_there_is_no_day_number` |
| S4-02 | チェックは本人の分だけ。計画に無い項目、他人の自分の項目は、存在しないのと同じ 404 | `test_onboarding.py::test_ticks_are_read_back_only_for_the_member_who_made_them`、`test_onboarding.py::test_an_item_that_is_not_in_the_plan_cannot_be_ticked_and_looks_like_nothing`、`test_onboarding.py::test_someone_elses_own_item_cannot_be_ticked_by_guessing_its_id`、`test_onboarding.py::test_the_tables_never_return_another_members_or_projects_rows` |
| S4-03 | 自分の項目は 1 案件 10 個まで（変更は上限でも可）、1〜80 字、同じ ID の再送は 1 つ。本人のものだけ取り消せる | `test_onboarding.py::test_own_items_are_limited_and_the_limit_does_not_block_changing_one`、`test_onboarding.py::test_the_same_id_twice_changes_the_item_instead_of_adding_another`、`test_onboarding.py::test_you_can_take_back_only_your_own_item`、`test_onboarding.py::test_the_eleventh_own_item_is_refused_with_a_conflict`、`test_onboarding.py::test_an_own_item_id_must_have_the_own_form_and_a_body_cannot_name_a_person` |
| S4-04 | 管理者は、読むことも変えることもできない（403、監査される）。案件に入っていない人には、案件が無いのと同じ答え | `test_onboarding.py::test_an_admin_can_neither_read_nor_change_a_members_plan`、`test_onboarding.py::test_an_admin_is_refused_everywhere_and_the_refusal_is_audited`、`test_onboarding.py::test_a_project_you_are_not_in_looks_like_one_that_does_not_exist` |
| S4-05 | 監査は、操作の種類と案件の ID だけ。自分で書いた文、項目の ID、チェックしたかどうかを残さない | `test_onboarding.py::test_the_audit_holds_codes_only_never_the_text_the_item_or_whether_it_was_ticked`、`test_onboarding.py::test_the_audit_over_the_wire_holds_codes_only` |
| S4-06 | 保存先と型は TCI の外から読めない。新しい型に禁止語が無い | `test_member_state.py::test_nothing_outside_tci_reads_or_names_what_members_said`、`test_schema_forbidden_fields.py::test_no_forbidden_field_names` |
| S4-07 | 画面から通るのは、計画の GET 1 本、チェックと自分の項目の PUT 2 本、自分の項目・全体のやり直しの DELETE 2 本だけ。形の崩れた ID、余計な区間、同じサイトからでない書き込みは通らない | `tci-proxy.test.ts::the TCI proxy and the member's own 30-day plan`（各ケース） |
| S4-08 | 画面: 4 期間が時間の順、今日が文字で分かる、出典つき、百分率・棒・点数が無い、チェックが保存される、自分の項目の追加と取り消し、上限、やり直しは確認のあと、30 日後・参画前の文言、読み込み失敗は安全な文と再試行 | `tci-onboarding.test.tsx`（12 件） |
