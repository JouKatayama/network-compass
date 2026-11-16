# 09 Decision Required — 推測で決めずに残す論点

| 項目 | 内容 |
|---|---|
| 作成日 | 2026-11-16 |
| 関連 | `01_fit_gap_matrix.md`、v3.0 §15（Open Questions）、[ADR-013](../architecture/adr/ADR-013-tste-s4-s6-assetref-whatif-extension.md)（案 A）/ [ADR-014](../architecture/adr/ADR-014-people-support-confidential-isolation.md)（案 B） |
| 使い方 | 「推奨」は提案であって決定ではない。決定したら ADR か本書に結果と日付を書く |

## 決定記録

| 日付 | 決定 |
|---|---|
| 2026-11-16 | DR-01〜DR-05 の推奨をそのまま確定（ユーザー承認）。DR-01 = HC-T2 を維持、DR-02 = S6 を正式な 6 案目、DR-03 = Support 側を `SupportCase` に改名、DR-04 = Feasibility の語彙は現行維持、DR-05 = Support 担当ロールは Track A のときだけ新設 |
| 2026-11-16 | ADR-013 を Accepted。ADR-014 は設計方針のみ Accepted（実装は G1 と DR-06 の後） |
| 2026-11-16 | ADR-013 Slice 2〜4（What-if 10 種、`keep_team_fixed`、AssetRef、S4・S5）を実装。ADR-013 は全スライス完了 |
| 2026-11-16 | DR-08（Feature Flag）を S6 について実装（`NETWORK_COMPASS_TSTE_V3_SCENARIOS`、既定 無効）。TSTE 全体・Track A のフラグは未実装。DR-06・DR-07 は未決 |

## D-1 仕様どうしの食い違い（**DR-01〜05 は 2026-11-16 に確定**）（決定が無いと実装できない）

| ID | 論点 | 選択肢 | 推奨 | 決める人（仮） |
|---|---|---|---|---|
| DR-01 | **関係データの扱い。** v3.0 §2.2 は Network の 2-hop・紹介経路を TSTE の入力にする。ADR-011 / HC-T2 は関係データを一切読まず、`SupportOffer` のみ | (a) HC-T2 を維持し v3 側を読み替える (b) 別 ADR で HC-T2 を緩める | (a)。v3.0 §6.5 も「人気度・中心性を能力・優劣に使わない」としており、HC-T2 のほうが厳しく矛盾しない。Network Equity も構造的に守れる | Network Compass Owner / TSTE Owner |
| DR-02 | **案の数。** ADR-011・要件書は 5 案、v3.0 は 6 案（S6 を追加） | (a) S6 を正式な 6 案目にする (b) S6 を各案への付帯提案のままにする | (a)。v3.0 §3.1「S6 は S1〜S5 と同じ比較単位」に沿う。ADR 案 A | TSTE Owner |
| DR-03 | **`SupportRequest` の名前の衝突。** TSTE では Expert への工数依頼、v3.0 §7.2 では People Support の相談案件 | (a) 後者を `SupportCase` / `SupportTicket` に改名 (b) TSTE 側を改名 | (a)。TSTE の既存 API・DB・画面は変えない | TSTE Owner |
| DR-04 | **Feasibility の語彙。** v3.0 は `pending_validation` / `requires_approval`、現行は `feasible_with_confirmations` / `awaiting_approval` | (a) 現行維持 + 対応表を文書化 (b) 現行を改名 | (a)。意味は同じで、改名は API・OpenAPI・画面を巻き込む | TSTE Owner |
| DR-05 | **ロール体系。** v3.0 は Manager / Staffing / Support 担当 / HR Executive。現行は pl / staffing / member / tno_hr / admin | Support 担当ロールを新設するか | Track A を進めるときだけ新設。権限表を先に作る | Privacy / Security |

## D-2 品質・運用の前提（実装の前に決める）

| ID | 論点 | 推奨 |
|---|---|---|
| DR-06 | **認証が自己申告。** `X-TSTE-Role` / `X-TSTE-Actor` を名乗るだけで任意の role・本人になれる（`routes/tste.py`）。本番以外は role 無指定で `pl` が既定 | 合成データ限定の間は許容するが、**実データ・実ユーザーの前（G3）に SSO と本人確認が必須**。それまでは「本人専用」は設計上の約束にとどまると明記する。無指定を `pl` にする既定は、Fail Closed（PROS-NFR-08）に直す |
| DR-07 | **回帰ベースラインが赤。** Network 画面 6 件・型エラー・API 16 件（401）ほか。git 管理外 | PROS-FR-003 を保証するには先に直すか、「既知の失敗」として固定して悪化だけを検知する。**git 管理を始めることを強く推奨**（ロールバック不能は PROS-NFR-10 違反） |
| DR-08 | **Feature Flag の方式。** 設定（環境変数）で TSTE / Track A をまるごと無効化できるようにするか | ルータ登録を設定で切る最小実装。`AT-29` を満たす |
| DR-09 | **ブラウザでの目視確認。** 2026-11-16 にデスクトップ幅の主要操作を実施し、見つかった問題は修正済み。スマホ幅・キーボード操作・スクリーンリーダーは未確認 | 次の UI 変更でも、同じ手順（使い捨て DB + Playwright）で確認する |
| DR-10 | **ストレージ。** 作業環境のディスクが満杯になることがあり、2026-11-16 には、満杯の状態で文書を書き換えて `tste-requirements-current.md` が空になる事故が起きた（会話の記録から復元済み）。以後、文書の更新は「別ファイルへ書いてから置き換える」方式で行う | ディスクの空きを確保する。**git 管理（DR-07）を始めれば、このような事故は復元できる** |

## D-3 データ・権限・制度（v3.0 §15 への現時点の回答。**未確定は未確定のまま**）

| v3.0 §15 | 現時点 |
|---|---|
| 1 対象リポジトリ | モノレポ（`apps/web`、`services/api`、`packages/contracts`）。Next.js + FastAPI。確定 |
| 2 Network の実装範囲 | Graph・Ramp は実装済みの記録あり。2-hop・Consent の詳細は**未確認** |
| 3 TSTE・Growth・Capacity の実装 | TSTE は S1〜S3 まで。Growth Compass・Team Capacity Compass は連携なし（TSTE 内の `CapacityWindow` のみ） |
| 4 既存の Staffing・Skills・HRBP と重複 | **未確認**（OQ-01）。重複調査は T&O 側の協力が必要 |
| 5 Private Career と Support Case の確実な隔離 | **現状は保証不能**（Case 無し・認証が自己申告）。ADR-014 で設計 |
| 6 データ分類・外部 LLM・Retention・同意撤回の条件 | **未確定**。外部 LLM は使っていない |
| 7 最初の合成 Work Package | 福祉 AI 導入 PoV（5 人）、拡張版（10〜20 名）が既にある |
| 8 Hard 制約の正本・Decision Authority・例外承認 | **未確定**（OQ-06）。現在は PL / Staffing が決める想定（要件 §3.2） |
| 9 承認済み Expert / Agent / Asset | **未確認**。Asset は ADR-013 で `AssetRef` を設計するが、実在の承認済み一覧は無い |
| 10 スポンサー・Finance・HR・Privacy 責任者 | **未確定**（OQ-02） |
| 11 最初の評価対象 | 推奨は**TSTE の意思決定品質を先**（P0B はほぼ到達済みで、Track A は新ストアが要る） |
| 12 Stop / Pivot / Go | 要件 §12.3 の仮目安（重大違反 0 件、再現性 100%、PL/Staffing の有用評価 70%以上）。確定ではない |

## D-4 次の承認を求めること

1. ADR-013（S4〜S6・AssetRef・What-if 拡張）を採択するか。
2. ADR-014（People Support の隔離）を採択するか。**採択だけでは実装に入らない**。G1（プライバシー・ADR・回帰計画の承認）が先。
3. DR-01〜DR-05 の推奨をそのまま確定してよいか。
4. DR-06〜DR-08（認証・ベースライン・Feature Flag）を、P0A / P0B の追加実装の**前**に済ませるか。
