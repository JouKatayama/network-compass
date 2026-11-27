# 01 Fit-Gap Matrix — People Reinvention OS v3.0 × 現行リポジトリ

| 項目 | 内容 |
|---|---|
| 対象資料 | `Accenture_People_Reinvention_OS_Claude_Code_Integration_v3.0.md`（ACI-PROS-CLAUDE-003、3.0-draft・未承認） |
| 比較対象 | `docs/product/tste-requirements-v1.md`（TSTE-REQ-001）、ADR-011/012、`services/api/app/tste/`、`apps/web/features/tste/` |
| 作成日 | 2026-11-16 |
| 性質 | **分析のみ**。この文書は実装の許可ではない。v3.0 §0.2 に従い、実際のコードを正とする |
| データ | 合成データのみ。実社員・HR・Teams/Outlook データは扱っていない |

## 0. 読み方

**状態**は v3.0 §0.2 の分類に従う。

| 状態 | 意味 |
|---|---|
| `implemented` | 動作し、テストがある |
| `partial` | 一部だけ。差分を備考に書く |
| `planned` | 設計・予約のみで、動作しない |
| `not_found` | リポジトリの該当箇所に見当たらない（`unknown` ではなく、探して無かったもの） |
| `unknown` | 今回は確認していない。推測で埋めない |
| `not_applicable` | 前提となる機能が無いため、今は評価できない |

**†** は「テストの存在を、今回コードで個別に再確認していない」の印。TSTE-002/003/006 の完了記録と既存テスト名に基づく。

**調査範囲の限界。** TSTE モジュール（`app/tste/`、`app/api/routes/tste.py`、`features/tste/`）は直接読んだ。Network Compass 本体（Graph・2-hop・Network Ramp・Consent）は、ドキュメントとファイル名の確認にとどまる。`app/` 全体への grep で Support Case・Follow-up・HR Impact の該当は TSTE の権限制御と推薦機能のみだった。

## 1. 回帰ベースライン（G0 の前提）

v3.0 の PROS-FR-003 / PROS-AT-01 は「既存機能が退行しないこと」を求めるが、**ベースラインがすでに赤い**。本作業の前から存在する（`memory` の既知不具合記録と、Network 側ファイルの最終更新が 8 月であることで確認）。

| 既存の不具合 | 影響 |
|---|---|
| `apps/web/tests/network-screen.test.tsx` が 6 件失敗 | Network Graph 画面の回帰を自動検知できない |
| `apps/web/app/providers.tsx` の型エラー（TS2352） | `tsc` / `next build` が通らない |
| `services/api/tests/api` の 16 件が 401 で失敗 | API 全般の回帰検知が弱い |
| ruff 31 件、mypy 1 件（`scout.py:40`）、eslint 5 件 | TSTE 以外の品質ゲートが赤い |
| このフォルダは git 管理外 | 変更履歴・ロールバックが取れない（PROS-NFR-10 に直結） |

**TSTE 配下は ruff・mypy・テストとも緑**（TSTE/commands 299 件）。ただし「新機能を OFF にして既存に戻す」ための Feature Flag は無い（§3）。

## 2. 全体の対応（v3.0 の主要要求）

| v3.0 の要求 | 状態 | 根拠・差分 |
|---|---|---|
| Hard 制約を相殺しない／未確認を自動 PASS しない | implemented | `domain/evaluation.py` の `ConstraintStatus`（passed / pending_confirmation / requires_approval / failed）。v3 の `unknown` は `pending_confirmation` が対応 |
| 支援者が承諾前は確定案にしない | implemented | 承諾前は確定工数に数えず `feasible` にもならない。v3 の `pending_validation` は `feasible_with_confirmations` が対応 |
| Shadow Mode・配置書込み経路なし | implemented | HC-T5。`test_decisions.py` の「書込み/確定ルート無し」テスト |
| Human Decision Gate・Decision Log・監査 | implemented | `domain/decision.py`、`application/decision_service.py`、TSTE-006 |
| 再現性（入力 Snapshot・ルール版・seed） | implemented | `RULES_VERSION` / `SEARCH_VERSION`、`test_reproducible_for_same_snapshot_and_seed` |
| 禁止属性・関係データの遮断 | implemented | `test_schema_forbidden_fields.py`、`test_boundary.py`（import 許可リスト） |
| 本人の同意・撤回・訂正（TSTE-007） | implemented | `domain/personal.py`、`application/personal_service.py`。スナップショットは非公開内容を落とす |
| S1〜S3（Delivery / Balanced / Growth） | implemented | `ScenarioPurpose` |
| S4 Opportunity・S5 Resilience | implemented（Feature Flag 配下） | ADR-013 Slice 4（2026-11-16）。`domain/extended.py`。副担当の合意を取る導線は未実装 |
| **S6 配置変更なし案（比較単位）** | **implemented（Feature Flag 配下）** | ADR-013 Slice 1（2026-11-16）。`domain/realign.py`。現行メンバー固定・介入 6 種・効果は方向のみ（仮説）。Agent/Asset の介入は Slice 3 待ち。既定は無効 |
| Asset / Agent の参照（AssetRef・ReuseRights） | implemented | ADR-013 Slice 3（2026-11-16）。`domain/assets.py`。合成データのみ。補助であり判定には影響しない。S6 の介入として表示 |
| What-if 10 パラメータ | implemented | 10/10（§4）+ `keep_team_fixed` |
| Work Context 6 軸 | partial | `WorkContext` は軸 1〜4 のみ（docstring に明記）。軸 5（依存）は Task、軸 6（支援アクセス）は SupportOffer で間接的に扱う |
| Soft 目的 11 指標・`direction` / `confidence` 表現 | unknown | 指標の一覧と表現形式を今回確認していない |
| Consent の「項目・受領者・期間・目的」プレビュー | partial | 公開チェックと期限のみ。受領者・項目の事前表示が無い |
| Feature Flag による ON/OFF | partial | `NETWORK_COMPASS_TSTE_V3_SCENARIOS`（S6 のみ対象）。TSTE 全体や Track A を切る仕組みは無い |
| 認証・権限（RBAC + ABAC + Purpose） | partial | ロール・操作者 ID が**ヘッダー自己申告**のデモ用（`routes/tste.py`）。§5 |
| Track A（Network Ramp → 支援 → Re:Align → Follow-up） | partial | Network Ramp（NC-015）と TSTE の支援依頼・承諾は有る。Team Agreement・Support Case・Follow-up・HR Impact は not_found |

## 3. 機能要件（PROS-FR-001〜040）

| ID | Pri | 状態 | 根拠・備考 |
|---|---|---|---|
| 001 既存機能棚卸し | P0A | partial | 本書は TSTE 周辺のみ。Network 本体の棚卸しは別途必要 |
| 002 Feature Flag / Mock 境界 | P0A | partial | 合成フィクスチャのみ（`fixtures/demo.py`・`extended.py`）。実データ接続コードも無い。ただしフラグは無い |
| 003 既存 Network 機能保護 | P0A | partial | TSTE は import 境界で隔離。ただし回帰ベースラインが赤（§1） |
| 004 Expert / Support Directory | P0A | partial | 本人申告の `SupportOffer` はある。公認の支援先（Support Hub）の Directory は not_found。Network 本体の Expert 機能は unknown |
| 005 Network Ramp 90 日導線 | P0A | partial | NC-015。目標が既定 private か、空欄で使えるかは unknown |
| 006 Expert 紹介の承諾/辞退 | P0A | partial | TSTE 側は implemented（承諾前は未確定、辞退で工数解放）。**辞退時の代替候補提示は not_found** |
| 007 Re:Align Team Agreement | P0A | not_found | `OperatingImprovement` は導出された提案で、編集・保存できる合意ではない |
| 008 Support Request / Status | P0A | not_found | 状態機械（DRAFT〜CLOSED）なし。TSTE の `SupportRequest` は工数依頼で別物（09 参照） |
| 009 事務完了と本人の解決確認の分離 | P0A | not_found | |
| 010 Purpose / Consent UI | P0A | partial | §2 参照 |
| 011 Confidential Support 隔離 | P0A | not_found | 隔離すべきストア自体が未作成。**先に設計（ADR）が必要**（[ADR-014](../architecture/adr/ADR-014-people-support-confidential-isolation.md)） |
| 012 正式窓口への転送導線 | P0A | not_found | |
| 013 成長アクションの本人管理 | P0A | not_found | Future Goal → 挑戦 → Reflection の本人専用ループなし |
| 014 6 案生成 | P0B | implemented | S1〜S6。S4〜S6 は Flag 配下。生成不可の理由は `ReasonCode` で implemented |
| 015 必須制約エンジン | P0B | implemented | `domain/constraints.py` |
| 016 Skill Evidence | P0B | implemented † | `unknown` / 期限 / 出典を区別 |
| 017 Work Context 6 軸 | P0B | partial | §2 参照 |
| 018 S6 No Reassignment | P0B | implemented | `tests/tste/test_realign.py`。Agent/Asset の介入は Slice 3 で対応済み（`test_assets.py`） |
| 019 Scenario Comparison | P0B | implemented | 利点・不利益・制約・根拠・不足・承認の並列表示（TSTE-004） |
| 020 What-if 再計算 | P0B | implemented | 10/10 種 + `keep_team_fixed`。Before/After 差分は、介入の状態変化も検出 |
| 021 Human Decision Gate | P0B | implemented | 承認・保留・差戻し。配置更新は不能 |
| 022 Decision / Scenario Audit | P0B | implemented | 判断者・時刻・版・snapshot・理由 |
| 023 Explainability | P0B | implemented † | 人員ランクではなく仕事設計の根拠 |
| 024 Network Graph 説明 | P0B | partial † | Agent / Asset の接点は無い |
| 025 新人育成支援付き案 | P0B | implemented | Stretch はレビュー可用性が必要（`MENTOR_UNAVAILABLE`） |
| 026 禁止特徴量フィルター | P0B | implemented | スキーマに禁止項目が無く、未知の項目は拒否される |
| 027 Support Follow-up / Assure | P1 | not_found | |
| 028 HR Impact 安全な集計 | P1 | not_found | 小集団抑止の仕組みなし |
| 029 Evidence 更新 | P1 | not_found | Evidence は読み取り専用 |
| 030 Asset / Agent Reuse 探索 | P1 | partial | 合成の資産を、根拠不足のスキルに合致するものだけ S6 に提示。検索・実 Registry・品質情報は未対応 |
| 031 改善 Outcome の入力 | P1 | not_found | `OutcomeRecord`（FR-058）未着手 |
| 032 実験比較 | P1 | not_found | |
| 033 ROI 定義 / 監査 | P1 | partial | 枠のみ。試算・記録・未計測を区別して表示（`/tste/overview`、TSTE-008 Slice C）。ROI の算定・Outcome の入力は未着手 |
| 034 契約済み API の read-only Adapter | P2 | not_found | Data Owner 承認が前提 |
| 035 ソルバー強化 | P2 | planned | ADR-012 で OR-Tools を導入しない決定 |
| 036 T&O 横展開テンプレート | P2 | not_found | |
| 037〜040 | HOLD | not_applicable | 該当コードは存在せず、実 Staffing への書込み経路も無い（テストで確認） |

## 4. What-if パラメータ（v3.0 §3.5）

| v3.0 | 現行 `EventType` | 状態 |
|---|---|---|
| `senior_absent` / `member_availability` | `member_unavailable` | partial（同一の仕組みで表現可能） |
| `demand_increase` | `demand_surge` | implemented |
| `location_distribution` | `location_change` | implemented |
| `mentor_pending` | `mentor_pending` | implemented（ADR-013 Slice 2） |
| `reviewer_unavailable` | `reviewer_unavailable` | implemented（Slice 2） |
| `synchronous_window` | `synchronous_window` | implemented（Slice 2） |
| `skill_evidence_stale` | `skill_evidence_stale` | implemented（Slice 2） |
| `asset_reuse_permission_missing` | `asset_reuse_permission_missing` | implemented（Slice 3） |
| `keep_team_fixed` | `SearchConfig.keep_team_fixed` | implemented（Slice 2。全 Role を現行メンバーに固定） |
| — | `stretch_wish`、`coordination_issue` | v3.0 に無い、現行独自 |

## 5. 非機能・セキュリティ（PROS-NFR）

| ID | 状態 | 根拠・備考 |
|---|---|---|
| 01 再現性 | implemented | 同一入力・版・seed で同一結果 |
| 02 セキュリティ（RBAC+ABAC+Purpose） | partial | 行為ごとの許可は implemented（403 + 監査）。ただし**ロール・操作者 ID はヘッダーの自己申告**で、`member` が他人の `X-TSTE-Actor` を名乗れば他人の `/me/*` を読み書きできる。合成データ前提でのみ許容。**本番は、名乗られたロールを信用せず常に閉じた**（2026-11-17）。方式は ADR-016（Proposed） |
| 03 隔離（Support/Personal の漏洩防止） | partial | 本人の自由記述は run スナップショットに残さない。Support は未実装のため評価不可 |
| 04 Audit | implemented | 生成・閲覧・判断・拒否・本人操作を記録。内容そのものは記録しない（テスト済み） |
| 05 性能 | unknown | 計測結果を今回確認していない。10 秒目標は仮案 |
| 06 UI（キーボード・色以外の状態表示） | partial | 状態は文言と記号を併記し、デスクトップ幅の主要操作は目視確認済み（2026-11-16）。キーボード操作・スマホ幅は未確認 |
| 07 不確実性の区別 | implemented | 未確認・期限切れ・承諾待ちを区別 |
| 08 Fail Closed | partial | 不明な role/dataset は拒否。**本番は閉じた**（2026-11-17。`TSTE_AUTH_NOT_CONFIGURED`）。本番以外で role 未指定は `pl` 既定（デモ用。`NETWORK_COMPASS_TSTE_AUTH` の明示で解消する。ADR-016 段階 1） |
| 09 保守性（設定の外出し） | partial | catalog と `ObjectivePolicy` はある。ルール版は定数 |
| 10 Rollback | not_found | Feature Flag なし。フォルダも git 管理外 |
| 11 合成値のラベル | implemented | 「架空データ」「Shadow Mode」表示 |
| 12 Prompt Injection 耐性 | not_applicable | LLM を使っておらず、説明はルールテンプレート |

## 6. 受入テスト（PROS-AT-01〜30）

| AT | 状態 | 備考 |
|---|---|---|
| 01 Network 回帰 | partial | §1。S6 のフラグはあるが、Network 側の ON/OFF 比較は無い |
| 02 未来カードが既定 private | not_found | 未来カード（CareerActionPlan）自体が無い。TSTE の希望は既定で非公開 |
| 03 同意しない本人 | implemented | `test_not_disclosing_never_blocks_a_scenario`。未入力を減点しない |
| 04 共有の撤回 | implemented | 次回の run から外れ、再計算差分に表示 |
| 05 Staffing が Support Case を取得 | not_applicable | Case 未実装。存在自体を漏らさない設計は ADR-014 で定義 |
| 06 相談歴だけを変更 | not_applicable | 相談歴は入力に存在しない（構造上 TSTE に渡らない） |
| 07 年齢・性別・国籍のみ変更 | implemented | 入力スキーマに存在しない（`test_schema_forbidden_fields.py`） |
| 08 承諾 `pending` | implemented | `test_support_counts_only_after_the_expert_accepts` |
| 09 Mentor 辞退 | partial | 工数は解放され評価に使われない。**代替案の提示は無い** |
| 10 必須資格なし | implemented † | |
| 11 Capacity 競合 | implemented † | |
| 12 Evidence 欠損・古い | implemented † | |
| 13 S1〜S6 の各案に要素 | partial | S1〜S3 と S6。S4・S5 は未着手 |
| 14 S6 選択時にメンバー不変 | implemented | S6 は現行メンバーと一致し、S1〜S5 と同じ人員でも統合されない |
| 15 Reviewer 欠員 | implemented | `reviewer_unavailable` / `member_unavailable`。レビュー条件が確認待ちに戻る（`test_whatif_extension.py`） |
| 16 勤務地のみ異なる | partial † | 同期・重複時間で説明する設計。専用テストは未確認 |
| 17 `NOT_PERMITTED` の Asset | implemented | 名称・内容・所有者・ID が API・保存・Export・再計算・監査のどこにも出ない（`test_assets.py`）。実ブラウザでも画面に出ないことを確認 |
| 18 自動配置操作 | implemented | 書込みルートなしを網羅テスト |
| 19 AI が人格を推測 | not_applicable | LLM なし。スキーマ側で防止 |
| 20 重大な労務相談 | not_found | |
| 21 二つの完了フラグ | not_found | |
| 22 HR Impact の少数集計 | not_found | |
| 23 再計算の再現 | implemented | |
| 24 Solver タイムアウト | implemented | `SOLVER_TIMEOUT`、暫定案であることを明示 |
| 25 外部人事 API 接続の拒否 | partial | 接続コード自体が無い。拒否を検証するフラグ/テストは無い |
| 26 ログ・トレース検査 | partial | 監査は内容を持たない。アプリログ・例外通知・インデックスは未検査 |
| 27 URL 直打ち | implemented | 403 + 監査（`denied`）。Case 存在の秘匿は未対応（Case 無し） |
| 28 Work/Agent/Asset 変更で再計算 | implemented | `asset_reuse_permission_missing` ほか。変更理由と、案が変わったことを表示 |
| 29 Flag OFF で既存へ復帰 | not_found | |
| 30 差戻し/保留 | implemented † | 理由と日時を保存、配置更新なし |

## 7. 追加提案: Capability Graph & Scenario Match（CGSM、2026-11-17）

提案書 `TSTE_Capability_Graph_Matching_Integration_v1.md`（未承認・未実装）を現行コードと突き合わせた結果。設計は [ADR-015](../architecture/adr/ADR-015-tste-capability-graph-projection.md)（Accepted）、決めた項目は `09_decision_required.md` の DR-11〜17。**承認済み（2026-11-17）。Slice 1〜3（CG-01〜04・07、S1〜S6）と Slice 3b（Project & Role の要求能力マップ。画面のみ）は実装済み（Flag 配下）。Slice 4 以降（CG-05・06）は着手の指示待ち。**

| ID | 機能 | 提案優先 | 状態 | 現行との差・備考 |
|---|---|---|---|---|
| CG-01 | Canonical Skill Mapper（別名の正規化） | P0 | implemented（Flag 配下） | `domain/skill_map.py`。`alias_of` のみ・版つき。**辞書の中身は空**（OQ-04）。別名の根拠は表示だけで判定に使わない |
| CG-02 | Role Capability Coverage | P0 | implemented（Flag 配下） | 既存の `SkillCoverageStatus` を正本に、案ごとの投影の `roles` で示す。`blocked` は Skill の状態にせず Role の判定として別に出す。専用エンドポイントは作らない（担当者は案ごとに決まる） |
| CG-03 | Evidence Provenance | P0 | implemented（Flag 配下） | 根拠の状態（確認済み・未確認・期限切れ・確認者なし）、確認日、期限、出典を、閲覧が許された者にだけ表示 |
| CG-04 | Read-only Scenario Graph | P0 | implemented（Flag 配下。S1〜S6） | `GET /scenarios/{run_id}/capability-graph`。判定を写すだけ。資産は利用できるものだけ名称つきで、利用できないものは匿名参照と件数のみ。副担当は合意が未取得の案として示す |
| CG-05 | Complementary Capability Plan | P1 | implemented（暫定。Flag 配下） | `domain/capability_plan.py`。足りないスキルごとに、その案とほかの案がすでに持つ補完（支援・資産・副担当・レビュー）を並べる。新しい依頼や配置は作らない。補完を作る提案は未決 |
| CG-06 | My Opportunity Map | P1 | planned | `/tste/me`（TSTE-007）と重なる。本人専用は認証（DR-06）が前提 |
| CG-07 | Scenario Diff Overlay | P1 | implemented（Flag 配下） | `GET /capability-graph/diff`。案どうし・再計画の前後を突き合わせ、変わった点だけを示す（優劣・点数は出さない） |
| CG-08 | Learning/Outcome Feedback | P2 | planned | TSTE-008 の KPI 枠（FR-058/059）と重なるため統合する |

提案書の記述と現行コードの食い違い（ADR-015 の Context に反映済み）:

- S4/S5・ADR-013 Slice 2〜4 は**実装済み**（提案書は未実装としている）。`RULES_VERSION` は `tste-rules-3`（提案書の例は `tste-rules-2`）。
- Flag 名は既存の規約に合わせ `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH` とする（提案書は `TSTE_CAPABILITY_GRAPH_ENABLED`）。
- 提案書 AT-CG-08（利用できない資産がどこにも現れない）と、ADR-013 の現行挙動（件数と匿名参照のみを表示）は食い違う（DR-15。2026-11-17 に、現行の挙動を維持すると確定）。
- 決裁記録への GraphProjection の版の記録は DB の列追加を伴う（DR-16。2026-11-17 に、Slice 1 では残さないと確定）。
- 提案書の禁止入力・禁止エッジは、既存の入力モデル（`extra="forbid"`）と禁止トークンのテストでおおむね防げている。提案書の語（`relationship_strength` ほか）をトークンに足す。

提案書の AT-CG-01〜14 は、TSTE-008 の受入テスト対応表に載せる（ADR-015 の表を参照）。

## 8. 追加提案: Team Context Intelligence（TCI、2026-11-17）

提案書 `Accenture_People_Reinvention_OS_TCI_Implementation_Spec_v1.md`（TCI-REQ-001。未承認・未実装）を現行コードと突き合わせた結果。設計は [ADR-017](../architecture/adr/ADR-017-tci-team-context-intelligence.md)（**Proposed**）、決める項目は `09_decision_required.md` の D-6（DR-18〜29）。**Slice 1 は 2026-11-27 に、推奨の決定（DR-19・22・23・24・25）を暫定で適用して実装した（Flag `NETWORK_COMPASS_TCI`。承認ではない）。** 対応は [tci-acceptance.md](../testing/tci-acceptance.md)。

リポジトリに TCI のコード・文書・ルートは無い（`/api/v1/tci`・`/tci` に衝突なし）。

| ID | 機能 | 提案優先 | 状態 | 現行との差・備考 |
|---|---|---|---|---|
| TCI-FR-001 | Team Member Brief | P0 | not_found | Role・Task は既存（`ProjectOverview`）。**人物の公開情報と、案件の参加者の出どころが無い**（DR-23）。既存 `/people/search` は本人起点の関係情報つきで流用できない |
| TCI-FR-002 | Project Catch-up | P0 | implemented（暫定。Flag 配下） | 案件・Role・Task は既存。決定事項・必読資料・出典と更新日は無い |
| TCI-FR-003 | Recommended Knowledge | P0 | implemented（暫定。Flag 配下） | `AssetRef`（`reuse_rights`・`availability()`・`is_visible()`）。目的は TSTE 用の `scenario_comparison` のみで、TCI 用の目的が別に要る。**メンバー向けは件数も出さない**（TSTE は DR-15 で件数と匿名参照。閲覧者別、DR-22） |
| TCI-FR-004 | Why Recommended | P0 | implemented（暫定。Flag 配下） | `reason_codes.py` の「コード＋文言＋出典」。TCI 用に名前空間を分ける |
| TCI-FR-005 | Team Directory | P0 | not_found | 人物の絞り込みは、既存の人物検索と役割が重なる。案件・Role に結びつく範囲に絞る（DR-24） |
| TCI-FR-006 | Onboarding Brief | P0 | not_found | 既存の Network Ramp（`/me/network-ramp`）は**関係プロフィールに基づく**別物。名称の混同に注意 |
| TCI-FR-007〜010 | 出典の詳細・公開の設定・通知設定・フィードバック | P0 | not_found | 公開の設定は TSTE の `SharedPreference`・`Purpose`（撤回は FR-057）と同じ考え方だが、**TCI 用の目的は別**。フィードバックは人物評価・TSTE に使わない |
| TCI-FR-011 | 決定論的な推薦 | P0 | implemented（暫定。Flag 配下） | `snapshot_hash`・規則の版・同入力同出力の検査の流儀 |
| TCI-FR-012・013 | スコープ確認、import・API の境界検査 | P0 | implemented（暫定。DR-19 の許可表を全体に広げた） | `test_boundary.py` は `app/tste` だけを守る。**全体の許可表に一般化する**（DR-19） |
| TCI-FR-014 | 合成・Shadow の表示 | P0 | implemented（暫定。全画面・全応答に常時表示。Export は無い） | TSTE の表示（`isFictitious`・Shadow Mode）に倣う |
| TCI-FR-015〜022 | まとめ・イベント時・定型質問・Work Agreement・機会マップ・訂正・履歴・専門家の受付 | P1 | not_found | **イベントの源が無い**。機会マップは CG-06、Work Agreement は FR-A9 と重なる。専門家の受付は `SupportOffer`（TSTE 用途）を流用せず、別の公開目的が要る |
| TCI-FR-023〜026 | 社内文書検索・Teams／Outlook・LLM・People Support の窓口 | HOLD | — | 接続しない |

提案書の記述と現行コードの食い違い:

- 提案書 §0 の「S1〜S3 実装済み・S4/S5 未実装」は古い。**S1〜S6 は実装済み**（S4〜S6 は Flag 配下）。AT-TCI-23 は「TCI が TSTE の案の実行可否を表示しない」に読み替える。
- Flag 名 `TCI_ENABLED` は既存の規約に合わせ `NETWORK_COMPASS_TCI`（DR-25）。
- 画面の例 `/network/team-context` は Network の私的グラフと混ざる。`/tci` とする（DR-25）。
- 案件の参加者を TSTE の決裁（`agreed_on_record`）から取ると、記録が「配置確定」に見える（HC-T5）。独立した合成データから取る（DR-23）。
- 利用できない資産の見せ方が TSTE（件数と匿名参照）と TCI（件数も出さない）で異なる。閲覧者別の規則にする（DR-22）。

提案書の AT-TCI-01〜30 は、受入テストの対応表に載せる（ADR-017 の読み替えを参照）。

## 9. 追加提案: Decision Flow Intelligence（DFI、2026-11-17）

提案書 `Accenture_People_Reinvention_OS_DFI_Integration_Spec_v1.md`（DFI-REQ-001。未承認・未実装）を現行コードと突き合わせた結果。設計は [ADR-018](../architecture/adr/ADR-018-dfi-decision-flow-intelligence.md)（**Proposed**）、決める項目は `09_decision_required.md` の D-6。**S0〜S4 は Flag 配下で実装済み（2026-11-18）。下の表の「状態」の列は S0 の時点の記述のままで、更新していない。最新の対応は [dfi-acceptance.md](../testing/dfi-acceptance.md)。**

**S0（純ドメイン）は 2026-11-17 に実装済み**（`app/dfi/domain/`。状態遷移・L1〜L4 の分類候補・算出の期限超過・合成ポリシー。テストは [dfi-acceptance.md](../testing/dfi-acceptance.md)）。API・画面・DB・Flag・委任・継続できる作業・分析は、その後 S1〜S4 として実装した（2026-11-18）。ルートの衝突は無い（`/api/v1/dfi`・`/dfi`）。

| ID | 機能 | 提案優先 | 状態 | 現行との差・備考 |
|---|---|---|---|---|
| DFI-FR-001〜004 | 判断依頼・ポリシー照合・L1〜L4 の候補・権限者への振り分け | P0 | partial（S0 のドメインのみ。API・画面は無い） | 合成の静的ポリシーで足りる。**未登録・競合は `needs_policy_review`（L1 にしない）** |
| DFI-FR-005・012 | Decision Brief、理由と出典 | P0 | not_found | `reason_codes.py` の形式を再利用できる |
| DFI-FR-006・007・010 | 判断・差戻し・取下げの履歴、**無回答は承認しない**、差戻しと再申請 | P0 | partial（S0 のドメインのみ） | TSTE の `DecisionRecord` は別の目的（配置案の決裁）。**名前が衝突**（`DecisionRequest` ほか）。`overdue` は保存せず算出にする（DR-26） |
| DFI-FR-008 | 期限・期限超過の表示 | P0 | partial（素材のみ） | 各データセットの `as_of` を合成時計として使える |
| DFI-FR-009・023・025 | 委任・エスカレーション | P0/P1 | not_found | 本人確認（ADR-016）と、誰が誰の受任者かの検証に依存 |
| DFI-FR-011・022 | Work Continuity Planner、依存関係図 | P0/P1 | partial（素材のみ） | `Task.dependency_ids`・`reviewer_role_id` は既存。**「作業の種類」の属性が無い**（DR-27）。未設定はブロック |
| DFI-FR-013・015 | Decision Inbox、RBAC・目的・案件スコープ | P0 | not_found | 認証は自己申告のまま（DR-06） |
| DFI-FR-014・016 | 合成・Shadow の表示、追記のみの監査 | P0 | pattern 既存 | `AuditEvent` は構造化コードのみで内容を残さない。判断の内容は別の表に持つ |
| DFI-FR-017 | Feature Flag 既定 OFF | P0 | pattern 既存 | `NETWORK_COMPASS_DFI`（DR-25）。分析・TCI 導線は別 Flag |
| DFI-FR-018・028 | Flow Metrics・プロセス改善 | P0/P1 | partial（TSTE の KPI は別物） | 少数セルの抑止の閾値が無い（DR-29）。個人別の速さの指標は作らない |
| DFI-FR-019〜021 | 停滞理由・版とスナップショット・TCI からの遷移 | P0/P1 | not_found | 版・再現性は `snapshot_hash` の流儀 |
| DFI-FR-024・026・027 | まとめて閲覧・再提出の整合・Re:Align の導線 | P1 | not_found | 重要変更で旧レビューを引き継がない |
| DFI-FR-029〜033 | 権限ルールの編集・M365・Outlook・LLM・公式承認の実行 | HOLD | — | **作らない** |

提案書の記述と現行コードの食い違い:

- 状態 `APPROVED_IN_SHADOW` は、TSTE が避けてきた「承認」の語に近い。**`agreed_on_record` 系に揃える**（DR-26）。
- `OVERDUE` を保存する状態にするかは提案書も未決。**算出表示にする**（時間で動く処理が要らず、決定論的）。
- 「TSTE と直接連携しない」としつつ、この環境の合成データは TSTE のデータセットにしか無い。DFI 自身の合成データに持ち、識別子の整合を**テストだけ**で確認する（DR-23）。
- 提案書の「Project/Work Compass」は、この環境に存在しない。合成データで代替する。

提案書の AT-DFI-01〜32 は、受入テストの対応表に載せる（ADR-018 の読み替えを参照）。

## 10. 結論

- **P0B（TSTE 合成 Shadow PoV）はおおむね到達**している。残りは S4〜S6 の案化、What-if の拡張、Asset/Agent の参照。
- **P0A（Network / Work / Support の縦断）は、Network Ramp と支援依頼の承諾を除いて未着手**。特に Support Case の隔離（011）は新しいストアと権限が必要で、**既存の ADR-011 の範囲外**。ADR と G1 承認が先（[ADR-013](../architecture/adr/ADR-013-tste-s4-s6-assetref-whatif-extension.md) / [ADR-014](../architecture/adr/ADR-014-people-support-confidential-isolation.md)）。
- 実装に進む前に、回帰ベースラインの赤（§1）と Feature Flag・git 管理の不在を解消するかどうかの判断が要る（`09_decision_required.md`）。
- Critical Gate（v3.0 §10）の観点では、**権限外の Private/Support 漏洩・実データ接続・自動人事更新・Hard 制約の隠蔽は、現行コードでは確認されていない**。ただし認証が自己申告である限り、「本人以外が本人の情報を見られない」は保証できない。合成データ限定の条件が崩れる前に、認証の方針を決める必要がある。
