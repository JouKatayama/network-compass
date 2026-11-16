# Vertical Slice 003 Final Acceptance Matrix

**Scope:** NC-012 (RECONNECT Recommendations) · NC-013 (DISCOVER Recommendations) · NC-014 (Home Feed) · NC-015 (Network Ramp) · NC-016 (Group Interaction Capture)

**Decision:** GO approved on 2026-08-10. VS003 is accepted as the Home/Recommendations/Ramp/GroupCapture vertical slice. Remaining risks (Node.js v22, Playwright E2E gap, group UI search UX) are acknowledged and deferred to future issues. This decision does not approve production launch.

---

## NC-012 — Home Screen + RECONNECT Recommendations

| AC | Status | Evidence |
|---|---|---|
| AC-012-1 Home 画面が表示される | PASS | `apps/web/features/home/home-screen.tsx` + `apps/web/app/page.tsx`。Next.js build PASS。 |
| AC-012-2 RECONNECT推薦が最大3件、スコア降順で返る | PASS | `test_recommendations.py::test_reconnect_recommendations_are_sorted_by_score_and_bounded`（3件上限・降順）。 |
| AC-012-3 DORMANT/WEAK 状態の相手が推薦候補になる | PASS | `test_recommendation_engine.py` — DORMANT/WEAK で推薦あり、NEW では推薦なしのテスト。 |
| AC-012-4 推薦レスポンスに内部スコア・強度値が露出しない | PASS | `test_recommendations.py::test_reconnect_result_is_bounded_and_excludes_internals`（forbidden フィールドチェック）。 |
| AC-012-5 認証なしは 401 | PASS | `test_recommendations.py::test_production_recommendations_require_authentication`。 |

---

## NC-013 — DISCOVER Recommendations

| AC | Status | Evidence |
|---|---|---|
| AC-013-1 DISCOVER推薦が最大3件、スコア降順で返る | PASS | `test_recommendations.py::test_discover_recommendations_are_present_for_p001`（件数・降順）。 |
| AC-013-2 ACTIVE/CLOSE/WEAK/DORMANT/RECONNECTED な相手は除外 | PASS | `test_discover_engine.py::test_known_relationships_are_excluded`。 |
| AC-013-3 ORG_PROXIMITY / COMMON_COMMUNITY / POPULAR_CONNECTOR スコアが正しく計算される | PASS | `test_discover_engine.py` — 12テストでスコア・理由コードを個別検証。 |
| AC-013-4 Home 画面に DISCOVER セクションが表示される | PASS | `home-screen.tsx` — discoverRecommendations が 0 件のとき非表示。Next.js build PASS。 |

---

## NC-014 — Home Feed: Network Updates + Insight

| AC | Status | Evidence |
|---|---|---|
| AC-1 `GET /api/v1/me/home-feed` が `networkUpdates` + `insight` を返す | PASS | `test_home_feed.py::test_home_feed_returns_network_updates_and_insight`（200, キー確認）。 |
| AC-2 `networkUpdates` が `occurredAt` 降順 | PASS | `test_home_feed.py::test_home_feed_updates_are_ordered_newest_first`。 |
| AC-3 `insight.text` が active/dormant カウントに応じた3パターンのいずれか | PASS | `test_home_feed_engine.py` — 3パターンの境界値テスト。 |
| AC-4 数値スコア等の内部フィールドが漏出しない | PASS | `test_home_feed.py` — forbidden フィールドチェック。 |
| AC-5 Home 画面に「最近の動き」セクションとインサイトカードが表示される | PASS | `home-screen.tsx` — 0件時非表示。Next.js build PASS。 |
| AC-6 全品質ゲート通過 | PASS | Ruff / mypy / pytest 169件 / tsc / ESLint / Prettier / Vitest 22件 / next build — すべて PASS（2026-08-10）。 |

---

## NC-015 — New Joiner Network Ramp

| AC | Status | Evidence |
|---|---|---|
| AC-1 GRADUATE/EXPERIENCED かつ入社365日以内 → `eligible: true` | PASS | `test_network_ramp.py::test_p201_is_eligible`・`test_p202_is_eligible`。 |
| AC-2 それ以外 → `eligible: false`・`phase: null`・`recommendations: []` | PASS | `test_network_ramp.py::test_p001_is_not_eligible`。 |
| AC-3 P201 (Graduate 30日) のフェーズが GRADUATE フェーズ群のいずれか | PASS | `test_network_ramp.py::test_p201_is_eligible`（`phase in BELONG/LEARN_CONNECT/EXPAND/ACTIVATE`）。※ 合成データの関係数により厳密フェーズは確定しないため範囲チェック。 |
| AC-4 P202 (Experienced 45日) のフェーズが `EXPAND` | PASS | `test_network_ramp.py::test_p202_phase_is_expand`（日数のみで決定、厳密アサート）。 |
| AC-5 RAMPレコメンドが最大3件・スコア降順 | PASS | `test_network_ramp.py::test_recommendations_are_bounded_and_scored`。 |
| AC-6 ACTIVE/CLOSE な相手が除外される | PASS | `test_ramp_engine.py::test_known_close_active_excluded` + `NetworkRampQueryService` の meaningful_peer フィルタ。 |
| AC-7 Home 画面で対象ユーザーに RAMP セクションが表示 | PASS | `home-screen.tsx` — `rampEligible && rampRecommendations.length > 0` のとき表示。Next.js build PASS。 |
| AC-8 `/ramp` ページが NetworkRampView を描画 | PASS | `apps/web/app/ramp/page.tsx` + `features/ramp/network-ramp-view.tsx`。Next.js build PASS。 |

---

## NC-016 — Group Interaction Capture

| AC | Status | Evidence |
|---|---|---|
| AC-1 2名指定で3名分の `InteractionEvent` が1件生成される | PASS | `test_interaction_capture.py (api)::test_group_capture_creates_one_event_and_two_profiles`（`newest_event.participant_ids` に3名）。 |
| AC-2 `conversationParticipantCount == len(other_person_ids) + 1` | PASS | 同テスト（`newest_event.conversation_participant_count == 3`）。Application層テスト `test_group_capture_creates_one_event_and_upserts_each_pair`（count == 3）。 |
| AC-3 各ペアの RelationshipProfile が独立して Upsert | PASS | `test_group_capture_creates_one_event_and_upserts_each_pair`（`upsert_count == 2`、両ペアの存在確認）。 |
| AC-4 6要素以上 → 422 | PASS | `test_group_capture_exceeding_max_returns_422`（422 + INVALID_REQUEST）。 |
| AC-5 `otherPersonId`（単数）後方互換 | PASS | 既存テスト `test_capture_is_atomic_idempotent_and_refreshes_dormant_detail` が `otherPersonId` を使用。`test_backward_compat_singular_other_person_id` で明示的に検証。 |
| AC-6 キャプチャドロワーで最大5名選択可能 | PASS | `analog-interaction-form.tsx` — `MAX_OTHER_PERSONS = 5`、5名超でチェックボックス無効化。Next.js build PASS。 |

---

## 全体品質ゲート（2026-08-10 最終確認）

| Gate | Result |
|---|---|
| Ruff lint | PASS |
| mypy strict (87 files) | PASS |
| pytest (169 tests) | PASS |
| TypeScript tsc --noEmit | PASS |
| ESLint --max-warnings=0 | PASS |
| Prettier --check | PASS |
| Vitest (22 tests) | PASS |
| Next.js production build | PASS |
| OpenAPI drift check | PASS |

---

## 残存リスクと技術的負債

| 項目 | 分類 | 内容 |
|---|---|---|
| Node.js v22 / openapi-ts 非互換 | 環境 | `types.gen.ts` を手動更新中。Node.js v24 LTS に切り替えれば解消。 |
| NC-015 AC-3 フェーズ厳密値 | テスト | 合成データの関係数による揺れを避けるため範囲チェック。P201の厳密フェーズは非決定的。 |
| グループキャプチャ UI 検索なしの初期状態 | UX | 検索フィールドに入力しないと候補が表示されない設計。UX仕様はチェックボックスリストだが最低限の動作は充足。 |
| Playwright E2E (VS003範囲) | テスト | NC-011までは Playwright E2E あり。NC-012〜016は Playwright カバレッジなし。 |
| Docker Compose 結合テスト | 環境 | ローカル SQLite 統合テストは全通過。Docker+PostgreSQL での VS003 エンドツーエンドは未確認。 |
