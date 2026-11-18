# DFI 受入テスト対応表（AT-DFI。S0: 純ドメイン、S1a: 裏側、S1b: 画面、S1c: 選択肢と出典、S3: 継続できる作業、S2: 委任、S4: 集約分析）

**設計:** [ADR-018](../architecture/adr/ADR-018-dfi-decision-flow-intelligence.md)（**Proposed**）。提案書 `Accenture_People_Reinvention_OS_DFI_Integration_Spec_v1.md` の AT-DFI-01〜32 を、現行の実装に対応づける。
**状態:** S0 は 2026-11-17 に実装済み。S1a（裏側）、S1b（画面）、S1c（選択肢と出典）も実装済み。バックエンドのテストは 271 件（変異は S0 の 24 種、S1a の 27 種、S1c の 22 種、S3 の 17 種、S2 の 24 種、S4 の 30 種をすべて検出）、画面のテストは 37 件。S4（集約分析）は別の Flag `NETWORK_COMPASS_DFI_ANALYTICS`（既定 OFF）の下にあり、**少数セルの閾値 `NETWORK_COMPASS_DFI_MIN_CELL` は未設定が既定**（DR-29(a): 数値を勝手に決めない）。未設定の間は、全数を出したうえで「合成データ専用」と明示する。S2（委任）の正本は未決（OQ-DFI-02）のため、**合成の委任台帳**（DFI 内の固定データ）で成立させた。台帳の登録・撤回の操作は無い。S3（継続できる作業）は読み取りだけで、作業の種類は合成データで明示する（DR-27 の推奨）。実ブラウザで、依頼→提出→情報依頼→再提出→合意の記録→履歴→監査までを通して確認した（2026-11-18）。
**範囲:** S0（`app/dfi/domain/`）と S1a（`app/dfi/application/`、`app/api/routes/dfi.py`、DB 3 表と移行 0011、Feature Flag `NETWORK_COMPASS_DFI`、権限と監査）。画面は `/dfi`（Flag `NETWORK_COMPASS_DFI` が API と Web の両方で ON のときだけ有効）。Decision Brief の出典は、DFI が持つ**合成の出典カタログ**（役割ごとの閲覧権限つき）を指す。実際の資料の権限は TCI（ADR-017、未承認）が持つ予定で、まだ接続していない。認証は X-DFI-Role / X-DFI-Actor の仮の自己申告で、本番は 401 で閉じる（ADR-016 / DR-06 待ち）。
**検査:** `tests/dfi/test_acceptance_traceability.py` が、本表の `test_*.py::test_*` が実在するかを確かめる。

## 1. AT-DFI の対応

| AT | 内容（要約） | 状態 | テスト |
|---|---|---|---|
| AT-DFI-01 | 同一入力・ポリシー版で、分類・理由が一致する | ✅ | `test_policy.py::test_the_same_input_and_policy_version_give_the_same_classification`、`test_flow.py::test_the_same_inputs_give_the_same_results` |
| AT-DFI-02 | 未定義のポリシーは `needs_policy_review`。L1 として扱えない | ✅ | `test_policy.py::test_an_unregistered_judgment_needs_policy_review_and_is_never_level_one`、`test_flow.py::test_a_request_with_no_confirmed_policy_can_be_submitted_but_not_reviewed` |
| AT-DFI-03 | 衝突するルールは分類を確定しない | ✅ | `test_policy.py::test_two_rules_that_disagree_decide_nothing`、`test_policy.py::test_two_rules_that_differ_only_in_owner_also_conflict` |
| AT-DFI-04 | L4 相当（契約・予算・人事・個人情報・セキュリティ）は正式な導線に留まり、ここでは記録しない | ✅ | `test_policy.py::test_any_risk_flag_goes_to_the_formal_route_even_when_a_lower_rule_exists`、`test_flow.py::test_a_formal_approval_is_never_recorded_here` |
| AT-DFI-05 | 期限が来ても承認にならず、期限超過になる（保存する状態ではなく算出） | ✅ | `test_flow.py::test_a_passed_deadline_marks_it_overdue_and_changes_nothing_else`、`test_flow.py::test_no_amount_of_waiting_makes_a_request_agreed`、`test_flow.py::test_the_transition_table_is_exactly_this` |
| AT-DFI-06 | 有効な委任でのみ代理候補になる | ✅ 台帳に記録された、撤回なし・有効期間内・同じ案件・許可レベル以下・担当ロールの委任だけが成立。上位であること・同僚であることだけでは成立しない。審査の記録には委任の ID だけが残る（根拠の文は残さない） | `test_delegation.py::test_a_live_recorded_delegation_applies`、`test_delegation.py::test_seniority_or_being_a_colleague_gives_no_rights_without_a_record`、`test_delegation.py::test_a_delegate_can_record_and_the_event_names_the_delegation_only`、`test_delegation.py::test_the_audit_and_history_never_carry_the_delegations_basis`、`test_api.py::test_the_demo_delegate_reviews_a_pl_request_and_the_record_names_the_delegation`、`dfi-delegation.test.tsx::tells a delegate they are reviewing as a delegate, within limits` |
| AT-DFI-07 | 期限切れ・撤回済み・他案件の委任では代理できない | ✅ 期限切れ・開始前・撤回済み・他案件・担当外ロール・許可レベル超過・L4・本人の依頼は、いずれも成立しない。有効期間は開始を含み終了を含まない。撤回・失効は次に見た時から効く | `test_delegation.py::test_any_one_missing_condition_means_no`、`test_delegation.py::test_a_delegation_that_does_not_apply_gives_no_rights`、`test_delegation.py::test_the_window_includes_its_start_and_excludes_its_end`、`test_delegation.py::test_revoking_or_expiring_takes_effect_on_the_next_look`、`test_delegation.py::test_a_delegation_never_reaches_a_formal_route_request` |
| AT-DFI-08 | Decision Brief に目的・選択肢・リスク・未確認・期限・出典がある | ✅ 問い（目的）・選択肢・条件（リスク）・未確認事項・期限・出典。選択肢は最大 5 つ・重複不可 | `test_sources.py::test_options_are_kept_and_shown_with_the_request`、`test_sources.py::test_options_are_limited_distinct_and_free_of_blank_entries`、`test_policy.py::test_conditions_still_to_confirm_are_carried_and_level_one_needs_no_review`、`dfi-sources.test.tsx::lists the options and only the sources the viewer may read` |
| AT-DFI-09 | 出典の権限がなければ、タイトル・存在・件数を出さない | ✅ 読めない出典は ID・題名・件数のどれも出ない。「読めない」と「存在しない」は同じ応答 | `test_sources.py::test_a_reader_without_access_sees_no_title_no_id_and_no_count`、`test_sources.py::test_a_request_with_only_unreadable_sources_looks_like_one_with_none`、`test_sources.py::test_not_yours_and_no_such_source_get_exactly_the_same_answer`、`test_api.py::test_an_unreadable_and_a_missing_source_are_refused_identically`、`dfi-sources.test.tsx::looks the same whether nothing was attached or everything attached is unreadable` |
| AT-DFI-10 | 情報の依頼は理由が必須。再提出で版が上がる | ✅ | `test_flow.py::test_asking_for_information_needs_a_reason_and_moves_the_request`、`test_flow.py::test_answering_makes_a_new_revision_and_classifies_it_again`、`test_flow.py::test_declining_needs_a_reason` |
| AT-DFI-11 | 重要な条件が変わったら、旧版の判断は新版に引き継がれない | ✅ | `test_flow.py::test_a_look_at_an_older_revision_cannot_be_recorded_against_the_new_one`、`test_flow.py::test_a_new_revision_can_raise_the_class_of_the_judgment` |
| AT-DFI-12 | 判断待ちに依存する作業は安全に分類されない | ✅ 判断に依存する作業は、その判断が開いている間 `waits_for_judgment`（止める）。開いている状態は審査待ち・情報の追加待ち・エスカレーション依頼中 | `test_work.py::test_work_that_depends_on_a_judgment_is_never_safe_while_it_is_open`、`test_work.py::test_every_open_status_counts_as_pending`、`test_work.py::test_a_pending_judgment_blocks_the_dependent_task_and_leaves_preparation_safe`、`test_api.py::test_the_task_list_shows_what_may_continue_while_a_judgment_waits` |
| AT-DFI-13 | 独立した準備作業は `safe_preparation` | ✅ PL が準備作業と明示したものだけが `safe_preparation`。判断が開いていないときは `no_pending_judgment` | `test_work.py::test_preparation_is_safe_only_while_a_judgment_is_pending_on_it`、`test_work.py::test_a_recorded_outcome_releases_the_task` |
| AT-DFI-14 | 依存関係が不明な作業は `unknown_dependency`（ブロック） | ✅ 種類が未設定なら、判断の有無にかかわらず `unknown_dependency`。推測しない | `test_work.py::test_a_task_nobody_classified_is_blocked_whatever_else_is_true`、`test_work.py::test_with_nothing_pending_only_the_unclassified_task_is_blocked`、`dfi-tasks.test.tsx::never calls an unclassified or dependent task safe` |
| AT-DFI-15 | 二重の submit・review で二重の履歴を作らない | ✅ 状態遷移で拒否（409）。同時実行の競合を防ぐ排他制御は未実装 | `test_flow.py::test_submitting_twice_is_refused_and_makes_no_second_event`、`test_flow.py::test_a_finished_request_cannot_be_recorded_again` |
| AT-DFI-16 | 権限外の利用者が ID を直接指定しても漏れない | ✅ 他人の依頼も存在しない ID も同じ 404（コード・文言が同一） | `test_service.py::test_a_stranger_cannot_read_or_change_anyone_elses_request_and_learns_nothing`、`test_api.py::test_refusals_say_only_what_the_code_says` |
| AT-DFI-17 | 年齢・性別・国籍・健康・相談・チャット等の入力を拒否 | ✅ | `test_schema_forbidden_fields.py::test_such_a_field_is_refused_when_it_is_sent_in`、`test_schema_forbidden_fields.py::test_no_forbidden_field_names` |
| AT-DFI-18 | Network の親密度・紹介経路・DM・Second Brain の入力を拒否 | ✅ | `test_schema_forbidden_fields.py::test_such_a_field_is_refused_when_it_is_sent_in`、`test_boundary.py::test_dfi_source_never_mentions_the_network_relationship_vocabulary`、`test_boundary.py::test_dfi_module_imports_only_allowlist` |
| AT-DFI-19 | TCI の推薦クリック・閲覧履歴が権限者の選択・評価に入らない | ✅（TCI の読み込みが存在しないことで成立） | `test_boundary.py::test_dfi_module_imports_only_allowlist` |
| AT-DFI-20 | 実社員・実顧客データを、認証・承認の前に拒否 | 🔶 合成の表示を型で固定（接続コードは無い） | `test_flow.py::test_a_request_says_it_is_synthetic_and_shadow_and_cannot_say_otherwise` |
| AT-DFI-21 | Flag OFF で、既存の TSTE/TCI に差分 0 | ✅ Flag OFF ではルートも OpenAPI も存在しない。既存コードへの変更は `main.py` と `settings.py` の Flag の分岐だけ | `test_api.py::test_with_the_flag_off_the_routes_do_not_exist`、`test_api.py::test_with_the_flag_on_the_routes_are_in_the_contract` |
| AT-DFI-22 | UI・Export・監査に Shadow の表示 | 🔶 画面の見出しと詳細に Shadow Mode・合成データ・「正式な承認ではない」を常時表示。Export は無い | `test_flow.py::test_a_request_says_it_is_synthetic_and_shadow_and_cannot_say_otherwise` |
| AT-DFI-23 | 権限の撤回後、過去の Brief の本文が非認可の画面に残らない | ✅ 閲覧の都度、現在の権限で判定する。履歴・監査には出典の ID も題名も残さない（実際の資料の権限との接続は TCI 後） | `test_sources.py::test_revoking_a_source_removes_it_from_every_screen_at_once`、`test_sources.py::test_removing_one_reader_hides_it_from_that_role_only`、`test_sources.py::test_history_and_audit_never_carry_a_source_title_or_id` |
| AT-DFI-24 | 少数セルの抑止で、集計から個人を推定できない | 🔶 抑止の仕組みは実装・検査済み（閾値を設定すると、少数のセルと、その部分を逆算できる残りも非表示。全体の合計は出さない）。**閾値の数値は未決（DR-29）のため、未設定の間は全数表示で、実データには使えない** | `test_analytics.py::test_a_cell_below_the_threshold_shows_nothing_but_its_kind`、`test_analytics.py::test_a_hidden_part_cannot_be_worked_out_because_the_whole_cell_is_hidden`、`test_analytics.py::test_no_overall_total_is_published_so_one_hidden_cell_cannot_be_subtracted`、`test_analytics.py::test_a_small_sub_count_is_hidden_without_hiding_the_cell`、`test_api.py::test_a_configured_minimum_hides_small_cells_over_http`、`dfi-analytics.test.tsx::shows a suppressed cell as such, with no numbers` |
| AT-DFI-25 | 上司個人の応答速度・順位・態度の項目を持たない | ✅ 項目を持たず、集計の次元は判断の種類だけ（人・役割・審査者の項目なし。誰が行ったかで数字は変わらない） | `test_schema_forbidden_fields.py::test_no_forbidden_field_names`、`test_schema_forbidden_fields.py::test_an_event_cannot_carry_a_score_for_a_person`、`test_analytics.py::test_the_report_has_no_person_role_or_reviewer_field`、`test_analytics.py::test_who_acted_does_not_change_the_numbers` |
| AT-DFI-26 | エスカレーション先が未登録なら保留 | ✅ | `test_flow.py::test_without_a_registered_route_the_request_stays_where_it_is`、`test_flow.py::test_escalating_asks_the_registered_next_owner_and_is_not_an_agreement` |
| AT-DFI-27 | 監査に Actor・ポリシー版・旧新の状態・理由・時刻が残る（内容は残さない） | ✅ 状態履歴と、許可・拒否の両方のアクセス監査を保存。問い・理由の本文は履歴・監査に残さない | `test_flow.py::test_an_event_keeps_structured_fields_only`、`test_service.py::test_every_attempt_is_recorded_allowed_or_denied_without_any_content`、`test_service.py::test_the_reviewers_note_reaches_the_requester_and_never_the_history`、`test_api.py::test_the_audit_trail_is_for_administrators_and_has_no_content` |
| AT-DFI-28 | 正式な承認システムへの書込み・メール送信が無い | ✅ | `test_boundary.py::test_no_dfi_route_reaches_staffing_notification_or_approval_systems`、`test_boundary.py::test_dfi_module_imports_only_allowlist` |
| AT-DFI-29 | TSTE の Human Decision Gate の代行・配置確定の操作が無い | ✅ | `test_boundary.py::test_dfi_module_imports_only_allowlist`、`test_flow.py::test_the_transition_table_is_exactly_this` |
| AT-DFI-30 | キーボード・スクリーンリーダー | 🔶 表・領域・状態に名前と文字の表示あり（色だけに頼らない）。実機のスクリーンリーダーでの確認は未実施 | `dfi-workspace.test.tsx` |
| AT-DFI-31 | ポリシー更新後も過去のスナップショットを保持し、新規の申請にだけ新ルールを適用 | 🔶 分類は版を持ち、依頼ごとに保存される。ポリシーの更新手段は合成の固定ポリシーのみ | `test_flow.py::test_submitting_classifies_with_the_policy_version_and_leaves_the_original_alone` |
| AT-DFI-32 | 文書の権限失効後、TCI 由来の参照が直ちに閲覧不可 | ⏳ S5 | — |

凡例: ✅ 実装・検査済み／🔶 一部（理由を併記）／⏳ 後続の Slice（未着手）。

## 2. 審査者の権限の検査（S0 で追加したもの）

| 観点 | テスト |
|---|---|
| ルールの担当ロールだけが記録できる。申請者は自分の申請を審査できない | `test_flow.py::test_the_owner_of_the_rule_can_agree_or_decline_and_the_record_says_who_and_when`、`test_flow.py::test_a_requester_cannot_review_their_own_request_even_with_the_right_role`、`test_flow.py::test_a_role_that_does_not_own_the_judgment_cannot_record_it` |
| 申請者だけが、提出・取下げ・取消し・再提出できる | `test_flow.py::test_only_the_requester_can_submit_withdraw_or_cancel`、`test_flow.py::test_only_the_requester_answers_and_only_when_information_was_asked_for` |
| エスカレーション先は、エスカレーションされた後だけ記録できる | `test_flow.py::test_only_an_escalated_request_can_be_recorded_by_the_escalation_owner`、`test_flow.py::test_escalating_for_a_deadline_needs_the_deadline_to_have_passed` |
| 終わった要求は変わらない | `test_flow.py::test_nothing_leaves_a_finished_state_and_nothing_enters_by_waiting`、`test_flow.py::test_a_finished_request_cannot_be_withdrawn_or_cancelled`、`test_flow.py::test_a_finished_request_is_reported_as_finished_before_anything_else_is_checked` |
| 時計はタイムゾーン付き（UTC で日付を決める） | `test_flow.py::test_a_naive_clock_is_refused`、`test_flow.py::test_the_policy_day_is_taken_in_utc` |

## 3. 見える範囲と権限の検査（S1a で追加したもの）

| 観点 | テスト |
|---|---|
| 下書きは申請者だけ。審査者は、担当ロールで未完了のものだけを見る | `test_service.py::test_a_draft_is_seen_only_by_its_requester`、`test_service.py::test_only_the_role_that_owns_the_judgment_sees_it_and_can_review` |
| ポリシー未登録・正式な導線（L4）は、誰も審査できず申請者だけに見える | `test_service.py::test_a_request_nobody_can_review_is_visible_only_to_its_requester`、`test_service.py::test_a_formal_route_level_is_never_reviewable_even_if_an_owner_is_set` |
| 管理者は監査だけを見て、依頼の中身は見ない | `test_service.py::test_administrators_see_the_audit_trail_and_never_the_requests`、`test_service.py::test_an_administrator_is_refused_not_told_the_request_is_missing`、`test_api.py::test_the_audit_trail_is_for_administrators_and_has_no_content` |
| 自分の依頼は審査できない（403） | `test_service.py::test_a_requester_cannot_review_their_own_request_even_in_the_owning_role`、`test_api.py::test_reviewing_your_own_request_is_forbidden_not_a_state_conflict` |
| 審査者の一言は申請者に届き、履歴には残らない。再提出で消える | `test_service.py::test_the_reviewers_note_reaches_the_requester_and_never_the_history`、`test_service.py::test_a_decline_carries_its_reason_to_the_requester` |
| 本番は、何を名乗っても 401。役割の既定値は無い | `test_api.py::test_production_stays_closed_whatever_a_caller_claims`、`test_api.py::test_no_role_is_assumed_when_none_is_given` |
| 期限超過は表示だけで、同意にならない。エスカレーションで次の担当に移る | `test_api.py::test_a_passed_deadline_is_shown_and_never_becomes_an_agreement`、`test_service.py::test_escalation_moves_it_to_the_registered_next_owner_who_can_then_record` |

## 4. 画面の検査（S1b で追加したもの）

| 観点 | テスト |
|---|---|
| Flag OFF では注意書きだけで、作成の操作が出ない | `dfi-workspace.test.tsx::shows only a notice when this deployment has not turned the flow on` |
| 役割と操作者 ID を、すべての要求に付ける | `dfi-workspace.test.tsx::sends the role and actor with every request` |
| 審査者は、見た版に対して合意を記録する。理由なしでは見送り・情報依頼ができない | `a reviewer` の各テスト |
| 審査が終わって一覧から外れても、記録した結果が画面に残る（実ブラウザで見つけた不具合の再発防止） | `dfi-workspace.test.tsx::still sees the outcome after the request has left their view` |
| 申請者は自分の依頼を審査できない。期限超過になるまで次の担当に依頼できない | `a requester` の各テスト |
| 正式な導線・ポリシー未登録は、なぜ審査できないかを申請者に説明する | `dfi-workspace.test.tsx::is told why a formal-route or unregistered request cannot be reviewed here` |
| 管理者は監査だけで、依頼の一覧も作成も出ない | `dfi-workspace.test.tsx::sees the access record and no requests or form` |
| 状態の名前に「承認済み」を使わない | `dfi-workspace.test.tsx::says in the header that it is Shadow Mode and synthetic, and never offers approval` |
| Web の中継は、使う経路と方法だけを通す（DELETE・未知の経路は拒否） | 実ブラウザの確認（`app/api/dfi/[...path]/route.ts` の許可表） |

## 5. 選択肢と出典の検査（S1c で追加したもの）

| 観点 | テスト |
|---|---|
| 出典を付けられるのは、自分が読める資料だけ。読めない・存在しない資料を含む依頼は作られない | `test_sources.py::test_a_requester_can_attach_only_what_they_can_read`、`test_sources.py::test_one_unreadable_source_refuses_the_whole_request` |
| 付けられる出典の一覧は、その役割が読めるものだけ | `test_sources.py::test_the_list_of_attachable_sources_is_only_what_the_role_can_read`、`test_api.py::test_the_source_list_is_what_the_caller_may_read` |
| 一覧・詳細のどちらでも、審査者には読めるものだけが見える。審査の記録後も保存される出典は減らない | `test_sources.py::test_the_inbox_also_hides_what_the_reader_may_not_read`、`test_sources.py::test_a_reviewers_decision_keeps_every_attached_source_in_the_store`、`test_api.py::test_options_and_only_readable_sources_reach_each_reader` |
| 情報の依頼への再提出で、選択肢と出典を更新できる（再度、権限を検査） | `test_sources.py::test_a_resubmission_can_change_options_and_sources_and_is_checked_again` |
| 入力欄: 選択肢は最大 5 つ・重複なし。出典は一覧から選ぶ。使えない出典は存在を明かさず案内する | `dfi-sources.test.tsx::refuses more than five, or repeated, options before anything is sent`、`dfi-sources.test.tsx::says a source is unusable without saying whether it exists` |

## 6. 継続できる作業の検査（S3 で追加したもの）

| 観点 | テスト |
|---|---|
| 判定は全依頼から行い、見る人によって変わらない。待っている依頼の ID は、その依頼を見られる人にだけ出る | `test_work.py::test_the_state_does_not_depend_on_who_is_looking`、`test_work.py::test_the_request_id_is_shown_only_to_someone_who_may_see_that_request` |
| 判断が終わる（記録・取下げ・取消し）と解除。下書きや別の作業・別の案件の判断は止めない | `test_work.py::test_a_judgment_that_is_not_open_does_not_block`、`test_work.py::test_a_judgment_about_another_task_or_project_does_not_block` |
| 期限が過ぎても、安全にはならない | `test_work.py::test_waiting_changes_nothing_and_never_makes_a_task_safe` |
| 読むだけ。依頼も履歴も書かない。管理者は読めず、拒否は監査に残る | `test_work.py::test_reading_tasks_writes_no_request_and_no_history`、`test_work.py::test_administrators_cannot_read_tasks_and_the_attempt_is_audited` |
| 画面には変更・開始の操作が無い | `dfi-tasks.test.tsx::offers no way to change a task or to start work` |

## 7. 委任の検査（S2 で追加したもの）

| 観点 | テスト |
|---|---|
| 委任は、審査できる役割にだけ効く（範囲を足すだけで、権限は足さない）。L4 には届かない | `test_delegation.py::test_a_role_that_may_not_review_at_all_cannot_use_a_delegation`、`test_delegation.py::test_a_delegation_can_never_reach_the_formal_route` |
| 本人が担当ロールでもあるときは、委任の印を付けない | `test_delegation.py::test_someone_who_is_both_owner_and_listed_delegate_is_not_shown_as_a_delegate`、`dfi-delegation.test.tsx::shows no delegation notice to the owner who reviews in their own right` |
| 情報の依頼でも、代理であることを記録に残す | `test_delegation.py::test_asking_for_information_under_a_delegation_is_marked_too` |
| 履歴に、代理で行った段階だけ印が付く | `dfi-delegation.test.tsx::marks a delegated step in the history and not the others` |

## 8. 集約分析の検査（S4 で追加したもの）

| 観点 | テスト |
|---|---|
| 下書き・下書きのまま取り消したものは判断に数えない。内訳は合計に一致する | `test_analytics.py::test_drafts_and_cancelled_drafts_are_not_judgments`、`test_analytics.py::test_the_parts_add_up_to_the_whole` |
| 期限超過は時計から算出し、開いている依頼だけ。記録までの時間は中央値（提出から最初の記録まで） | `test_analytics.py::test_overdue_is_counted_from_the_clock_only_among_open_requests`、`test_analytics.py::test_the_median_is_taken_from_submission_to_the_first_recorded_outcome`、`test_analytics.py::test_an_outcome_dated_before_the_submission_gives_no_time` |
| 閾値は決定事項。未設定なら全数と注意書き、設定すれば注意書きが消える。1 以下は起動を止める | `test_analytics.py::test_with_no_threshold_everything_is_shown_and_the_report_says_it_is_synthetic_only`、`test_settings.py::test_a_minimum_that_hides_nobody_or_is_not_a_number_stops_the_start` |
| 閾値ちょうどは表示。実際のゼロは 0 と表示し、隠した値は「非表示」（ゼロにしない） | `test_analytics.py::test_a_cell_at_the_threshold_is_shown`、`test_analytics.py::test_a_part_that_is_really_zero_is_shown_as_zero`、`dfi-analytics.test.tsx::shows a hidden sub-count as hidden, never as zero` |
| 中央値は、時間のある記録済みが閾値以上のときだけ | `test_analytics.py::test_the_median_needs_enough_recorded_outcomes`、`test_analytics.py::test_the_median_needs_enough_outcomes_that_have_a_time` |
| 別の Flag。DFI の Flag だけでは出ない。PL・スポンサーのみ。本番は閉じる | `test_api.py::test_the_analysis_route_does_not_exist_until_its_own_flag_is_on`、`test_api.py::test_the_analysis_flag_alone_does_not_turn_dfi_on`、`test_api.py::test_the_analysis_is_for_a_pl_or_a_sponsor_and_never_names_anyone`、`test_api.py::test_the_analysis_is_closed_in_production`、`dfi-analytics.test.tsx::is not on the page without its own flag` |
| 読むだけで何も書かない | `test_analytics.py::test_reading_the_analysis_writes_nothing` |

## 9. 残り

S5（TCI からの導線。ADR-017 の承認が前提）。着手は指示を待つ。S4 は閾値の決定（DR-29）まで合成データ専用。ADR-018 は Proposed のまま。
