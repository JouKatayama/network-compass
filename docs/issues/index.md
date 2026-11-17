# Implementation Backlog

フロー・チケット運用ルール → [WORKFLOW.md](WORKFLOW.md)
新規チケット作成 → `.\scripts\new-issue.ps1 "タイトル"`

---

## ステータス凡例

| 記号 | ステータス |
|---|---|
| IDEA | 気になった点をメモした段階。未仕様。 |
| 📋 SPEC_REVIEW | Claude が仕様書・画面設計を作成済み。**ユーザーの承認待ち。** |
| ✅ APPROVED | ユーザーが承認済み。実装開始可能。 |
| 🔨 IN PROGRESS | 実装中。 |
| ✅ DONE | 実装・動作確認済み |
| DEFERRED | 今回はやらないと決めた |

---

## バックログ

| # | チケット | ステータス | 完了日 |
|---|---|---|---|
| 1 | [NC-001 Repository Foundation](NC-001-repository-foundation.md) | ✅ DONE | 2026-08-09 |
| 2 | [NC-002 Canonical Domain Models](NC-002-canonical-domain-models.md) | ✅ DONE | 2026-08-09 |
| 3 | [NC-003 Synthetic Data Generator](NC-003-synthetic-data-generator.md) | ✅ DONE | 2026-08-09 |
| 4 | [NC-004 Relationship Engine v0.1](NC-004-relationship-engine.md) | ✅ DONE | 2026-08-09 |
| 5 | [NC-005 Persistence + Demo Reset](NC-005-persistence-demo-reset.md) | ✅ DONE | 2026-08-09 |
| 6 | [NC-006 Network Projection Service](NC-006-network-projection.md) | ✅ DONE | 2026-08-09 |
| 7 | [NC-007 API v0.1](NC-007-api-v01.md) | ✅ DONE | 2026-08-09 |
| 8 | [NC-008 Frontend Shell + Graph Foundation](NC-008-frontend-graph-foundation.md) | ✅ DONE | 2026-08-09 |
| 9 | [NC-009 Person Detail + Graph Interaction](NC-009-person-detail-graph-interaction.md) | ✅ DONE | 2026-08-09 |
| 10 | [NC-010 E2E + Hardening / VS001](NC-010-e2e-hardening.md) | ✅ DONE | 2026-08-09 |
| 11 | [NC-011 Analog Interaction Capture v0.1](NC-011-analog-interaction-capture.md) | ✅ DONE | 2026-08-10 |
| 12 | [NC-012 Home Screen + Reconnect Recommendations v0.1](NC-012-home-recommendations.md) | ✅ DONE | 2026-08-10 |
| 13 | [NC-013 DISCOVER Recommendations v0.1](NC-013-discover-recommendations.md) | ✅ DONE | 2026-08-10 |
| 14 | [NC-014 Home Feed: Network Updates + Insight v0.1](NC-014-home-feed.md) | ✅ DONE | 2026-08-10 |
| 15 | [NC-015 New Joiner Network Ramp v0.1](NC-015-network-ramp.md) | ✅ DONE | 2026-08-10 |
| 16 | [NC-016 Group Interaction Capture v0.1](NC-016-group-interaction-capture.md) | ✅ DONE | 2026-08-10 |
| 17 | [NC-017 Group Capture UI: initial candidates](NC-017-group-capture-ui-initial-candidates.md) | ✅ DONE | 2026-08-10 |
| 18 | [NC-018 OpenAPI-TS automatic generation](NC-018-openapi-ts-generation.md) | ✅ DONE | 2026-08-10 |
| 19 | [NC-019 Docker Compose + PostgreSQL integration tests](NC-019-postgres-integration-tests.md) | ✅ DONE | 2026-08-10 |
| 20 | [NC-020 Playwright E2E coverage for VS003](NC-020-e2e-coverage-vs003.md) | ✅ DONE | 2026-08-10 |

---

## 今後のチケット（NC-021〜）

新しい改善要望は `.\scripts\new-issue.ps1 "タイトル"` で追記される。
21. **NC-021** ネットワーク グレーノード(2-hop)にラベルが表示されない - DONE 2026-08-11
22. **NC-022** モバイルでネットワークノードのラベルが全く表示されない - DONE 2026-08-12
23. **NC-023** ネットワーク サイドパネルにフルページで見るリンクがない - DONE 2026-08-12
24. **NC-024** ホーム 推薦理由テキストが全カード同文になっている - DONE 2026-08-12
25. **NC-025** ホーム 最近の動きエントリにアバターがない - DONE 2026-08-11
26. **NC-026** ネットワーク 接点を記録ボタンがパネル下部でカットオフされている - DONE 2026-08-11
27. **NC-027** ネットワーク YOUR CONNECTIONラベルが英語のまま - DONE 2026-08-11
28. **NC-028** ホーム My Networkを開くリンクの存在感が弱い - DONE 2026-08-12

---

## Phase 2 — Relationship Intelligence（NC-029〜）

29. **NC-029** Person Detail: 「誰が紹介できる？」紹介パス表示 v0.1 - DONE 2026-08-12
30. **NC-030** RECONNECT推薦: 「X日ぶり」タイミングシグナル表示 v0.1 - DONE 2026-08-12
31. **NC-031** ネットワークギャップ分析 v0.1 — 「どんなつながりが不足？」 - DONE 2026-08-12
32. **NC-032** RECONNECT: 価値の高い Dormant Tie の視覚的優先度付け v0.1 - DONE 2026-08-12

---

## Phase 3 — Project / Team Compatibility MVP（HC-001〜）

1. **HC-001** Project Compatibility: ProjectContext + 決定論的スコアリング + チーム探しUI v0.1 - DONE 2026-08-12 → **廃止 2026-11-09（TSTE-005）**
2. **HC-002** チーム探し: 拠点フィルターUI（GET /people/locations + select UI） - DONE 2026-08-13 → UI は廃止（`/people/locations` API は残置）
3. **HC-003** RECONNECT推薦フィードバックUI（スヌーズ/連絡済み/非表示） - DONE 2026-08-13
4. **HC-004** プロジェクト互換性エンドポイントの pytest カバレッジ - DONE 2026-08-13 → **廃止（対象エンドポイントを削除）**
5. **HC-005** チーム探し: 候補者比較UI（最大3名、並べて比較パネル） - DONE 2026-08-13 → **廃止**
6. **HC-006** チーム自動提案 v0.1（バランス型/スキル網羅/チームワーク重視 3案） - DONE 2026-08-13 → **廃止（TSTE のシナリオ生成へ置き換え）**
7. **HC-007** コラボレーション成果イベント記録（TEAM_SUGGESTION_ACCEPTED / CONTACT_INITIATED） - DONE 2026-08-13 → 受付 API とテーブル・データは残置（UI は廃止）
8. **HC-008** 推薦品質ベースライン評価（pytest 19テスト：カバレッジ・多様性・スコア単調性・説明品質） - DONE 2026-08-13 → **廃止（対象のエンジンを削除）**

---

## Phase 4 — ソーシャル × ビジネス 統合（NC-033〜038）

設計方針: [social-business-integration.md](../product/social-business-integration.md)

### Priority A — 既存インフラで対応可能（工数小）

33. **NC-033** RECONNECT推薦にスキルコンテキストを追加 — ✅ DONE 2026-08-13
    - 推薦カードに「このスキル領域で関連あり」バッジを表示する
    - 実装: sessionStorage `nc_project_skill_names` を project ページで保存、home-screen.tsx の ReconnectCard でスキルマッチング表示

34. **NC-034** Person Detail に「関連スキル・プロジェクト適合」バッジ — ✅ DONE 2026-08-13
    - `/people/{personId}` ページに、直前の案件コンテキスト（セッションストレージ）に対するスキル一致バッジを表示
    - 実装: sessionStorage から `nc_project_skill_names` 読み取り → `matchedProjectSkills` 算出 → `person-project-skill-row` バッジ表示。JSX の `person-page-identity` 閉じタグ欠落を修正

35. **NC-035** チーム探し候補者から「接点を記録」への直接リンク — ✅ DONE 2026-08-13
    - `/project` ページの候補者カードに「接点を記録」ボタンを追加
    - 実装: `CandidateCard` に `project-record-contact-link` リンク追加（`/network?focus={personId}`）

### Priority B — 新機能開発が必要（工数中）

36. **NC-036** 接点記録に文脈タグを追加（social / business / project ラベル） — ✅ DONE 2026-08-13
    - バックエンド: `InteractionEvent.context_tag`、`InteractionCaptureRequestSchema.contextTag` 追加済み
    - フロントエンド: 接点記録フォームに3択ラジオUI（社交/業務/プロジェクト）追加済み
    - 生成型を openapi-ts で再生成

37. **NC-037** Network Health ダッシュボード — ✅ DONE 2026-08-14
    - `GET /api/v1/me/network-health` バックエンド実装
    - `/network/health` フロントエンド（7指標カード + 強度バー）

38. **NC-038** People / Explore 画面（スキル・部署・拠点フィルタ検索） — ✅ DONE 2026-08-14
    - `GET /api/v1/people/search?skill_id=` 対応
    - `/people` ページ（名前検索 + スキル絞り込みグリッド）

---

## Phase 5 — ビジネス機会創出ネットワーキング（HC-009〜011）

設計方針: [social-business-integration.md](../product/social-business-integration.md) Section 3（断絶B/D）、[user-journeys.md](../ux/user-journeys.md) Journey E

### Priority C — 新しいUXコンセプトが必要（工数大）

9. **HC-009** ビジネスネットワーキングフロー「誰に声をかけるか」 — ✅ DONE 2026-08-14
    - `GET /api/v1/me/business-networking-candidates?skill_id=` (direct/intro/nurture 3-tier)
    - `/connect` ページ（スキル選択→候補一覧→プロフィール/接点記録リンク）

10. **HC-010** 「関係を育てる」推薦（先行投資型推薦） — ✅ DONE 2026-08-14
    - `GET /api/v1/me/recommendations?type=investment` バックエンド
    - Home画面「関係を育てておくと良さそうな人」セクション

11. **HC-011** 接点記録 × プロジェクト文脈リンク — ✅ DONE 2026-08-14
    - `InteractionEvent.business_context_ref` フィールド追加（DB migration済み）
    - 接点記録フォームに「案件・目標メモ（任意）」テキスト入力追加

---

## Phase 6 — Team Design module（TSTE、ADR-011 / ADR-012 Accepted）

要件: [tste-requirements-v1.md](../product/tste-requirements-v1.md)（TSTE-REQ-001 v1.0・未承認の要件仮説）
方針: 関係データを読まない隔離モジュール。MVP0 は100%架空データ。`/project`（HC-001）は TSTE-005 で廃止済み（`/tste/scenarios` へ転送）。

| # | チケット | ステータス |
|---|---|---|
| T1 | [TSTE-001 ドメインモデル・架空データ・関係データ遮断テスト](TSTE-001-domain-model-and-boundary.md) | ✅ DONE 2026-11-09 |
| T2 | [TSTE-002 Hard 制約エンジン・理由コード](TSTE-002-hard-constraint-engine.md) | ✅ DONE 2026-11-09 |
| T3 | [TSTE-003 シナリオ生成（Delivery / Balanced / Growth）](TSTE-003-scenario-generation.md) | ✅ DONE 2026-11-09 |
| T4 | [TSTE-004 Team Scenario Studio UI・Project & Role Studio](TSTE-004-scenario-studio-ui.md) | ✅ DONE 2026-11-09 |
| T5 | [TSTE-005 再計算・手動編集・`/project` 廃止](TSTE-005-replanning-and-project-page-retirement.md) | ✅ DONE 2026-11-09 |
| T6 | [TSTE-006 Decision Workspace・Decision Log・監査](TSTE-006-decision-log-and-audit.md) | ✅ DONE 2026-11-09 |
| T7 | [TSTE-007 本人向け公開設定・SupportOffer](TSTE-007-my-preferences-and-support-offers.md) | ✅ DONE 2026-11-16 |
| T8 | [TSTE-008 受入テスト AT-01〜15・5人デモ・KPI 枠](TSTE-008-acceptance-tests-and-demo.md) | ✅ DONE（2026-11-17） |
| T9 | [TSTE-009 Capability Graph Slice 1（ADR-015）](TSTE-009-capability-graph-slice1.md) | ✅ DONE（2026-11-17。Flag 既定 無効） |

### 廃止予定

- ✅ 廃止済み（2026-11-09）: HC-001 / HC-004〜006 / HC-008（`/project`、`POST /me/project-compatibility`、`POST /me/team-suggestions`、`ProjectCompatibilityEngine`）— relationship_strength を使う人物スコアリングが HC-R1 に抵触するため。
