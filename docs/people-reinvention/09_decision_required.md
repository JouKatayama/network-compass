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
| 2026-11-17 | 提案書 `TSTE_Capability_Graph_Matching_Integration_v1.md`（CGSM）の取り込み方針を確認: 登録（Fit-Gap §7・DR-11〜17）、ADR-015 を **Proposed** で起案、最初の Slice は CG-02 + CG-04（+ `alias_of` のみの CG-01）、状態の語彙は既存を正本、TSTE-008 を先に整備。**コードは未着手** |
| 2026-11-17 | CGSM Slice 3（Scenario 差分の重ね表示。案の比較・再計画の前後）を実装。`GET /capability-graph/diff`（Flag 配下）。優劣や点数は出さない。Project & Role の要求能力マップ・CG-05・CG-06 は着手の指示待ち |
| 2026-11-17 | CGSM Slice 2（S4〜S6・資産・介入・副担当のノード）を実装。投影の版は `capgraph-2`。`422 TSTE_GRAPH_UNSUPPORTED` は廃止。差分の重ね表示（CG-07）ほかは着手の指示待ち |
| 2026-11-17 | CGSM Slice 1（CG-01〜04、S1〜S3）を実装。Flag `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`（API と Web の両方、既定 無効）。role-coverage の専用エンドポイントは作らず案ごとの投影に含めた。Slice 2 以降は着手の指示待ち |
| 2026-11-17 | DR-11〜17 を確定し、ADR-015 を Accepted にした（ユーザー承認）。DR-14 = 軽量な階層図（Sigma.js は使わない）、DR-15 = 利用できない資産は件数と匿名参照のみ、DR-13 = `alias_of` のみ、DR-16 = Slice 1 では決裁記録に版を残さない。**CGSM のコードは着手の指示を待つ** |
| 2026-11-17 | TSTE-008 完了（受入対応表と実在検査、E1〜E5 の実ブラウザ E2E、Executive Overview）。KPI の基準値・目標値・Outcome の入力・財務効果の算定は未決（OQ-09） |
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
5. ADR-015（Capability Graph）を承認するか。DR-12〜17（D-5）を先に決める。**承認済み・全項目確定（2026-11-17）。**

## D-5 Capability Graph & Scenario Match（[ADR-015](../architecture/adr/ADR-015-tste-capability-graph-projection.md) Accepted。実装は未着手）

2026-11-17 に取り込み方針を確認した。「方針確認済み」は進め方への同意であって、個別項目の確定ではない。**未確定は未確定のまま**残す。

| ID | 論点 | 選択肢 | 推奨 | 状態 |
|---|---|---|---|---|
| DR-11 | **ADR-015 の採否。** 新しい ADR として承認するか | (a) 承認 (b) 修正して再提案 (c) 見送り | (a)。ただし今は Proposed のまま、決定 DR-12〜17 が揃ってから承認する | **承認（Accepted）**（2026-11-17） |
| DR-12 | **状態の語彙。** 提案の 5 状態を新設するか、既存の `SkillCoverageStatus` を正本にするか | (a) 既存を正本にし、表示名だけ対応 (b) 提案の 5 状態を新設 | (a)。DR-04 と同じ理由（API・OpenAPI・画面を巻き込まない）。`blocked` は Skill の状態にせず Role の Hard 制約の失敗として別に出す。`stretch_needs_support` の境目は Slice 1 で調べて確定 | **確定**（2026-11-17）。`blocked`・`stretch_needs_support` の境目は Slice 1 の最初に調べて確定 |
| DR-13 | **スキル辞書。** どこまで正規化するか | (a) `alias_of` のみ（版つき静的辞書）(b) `related_to` も照合に使う | (a)。関連語は説明専用で、必須技能の充足には使わない。公式 Skills（ESCO・SFIA 9）との対応は OQ-04 に残し、外部 API には接続しない | **確定**（2026-11-17）。辞書の内容は未決（OQ-04） |
| DR-14 | **描画手段。** グラフをどう描くか | (a) 軽量な階層図（Project→Role→Skill→Evidence。DOM/SVG）(b) Network 画面と同じ Sigma.js（ADR-002） | (a)。仕事のグラフは規模が小さく階層的で、Network の個人グラフと混ざらない。Sigma.js は依存が重い。ただし見た目の統一を重視するなら (b) | **確定**（2026-11-17）: 軽量な階層図（DOM/SVG）。Sigma.js は使わない |
| DR-15 | **利用できない資産の扱い。** 提案書 AT-CG-08 は「どこにも現れない」、ADR-013 の現行挙動は「件数と匿名参照のみ」 | (a) 現行（件数と匿名参照）を維持 (b) 件数も出さず完全に非表示 | (a)。件数があることで「資産が使えないから不足している」と PL が理解できる。(b) にする場合は ADR-013 の改訂と画面・テストの変更が要る | **確定**（2026-11-17）: 件数と匿名参照のみ（ADR-013 の現行挙動を維持） |
| DR-16 | **決裁記録に GraphProjection の版を残すか。** 提案書 §7 | (a) Slice 1 では残さない（スナップショットから再現できる）(b) 決裁に列を追加して残す | (a)。DB の列追加を伴うため、必要性が出てから | **確定**（2026-11-17）: Slice 1 では決裁記録に版を残さない。必要になったときに別途決める |
| DR-17 | **着手の順序。** TSTE-008 と CGSM | (a) TSTE-008 を先に整備し AT-CG をそこに載せる (b) CGSM を先に作る | (a)。AT-CG は受入テストの対応表に載るべきもので、先に枠を作れば手戻りが少ない。認証（DR-06）には依存しない | **方針確認済み**（2026-11-17） |

本人専用の CG-06 は、DR-06（認証）と G1 の承認が前提。それまでは設計のみとする。
