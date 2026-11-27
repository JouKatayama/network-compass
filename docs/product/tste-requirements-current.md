# 統合要件定義書（現行版）— Team Design Engine（TSTE）× People Reinvention OS

| 文書属性 | 内容 |
|---|---|
| 文書ID | TSTE-REQ-002 |
| 版 | 2.5（2026-11-24。**認証・DFI・回帰ベースラインの現況だけを更新した。他の節は 2.4 のまま**）。2.4（2026-11-16 時点の現行実装と決定事項を反映。2026-11-17 に §5.12 Capability Graph（Slice 1 実装済み・Flag 配下）と §11.1 Executive Overview を追加） |
| 位置づけ | **現在実装している／実装を決定した範囲の要件を 1 本にまとめたもの。** 元の要件仮説 `tste-requirements-v1.md`（TSTE-REQ-001）と、統合コンテキスト v3.0（ACI-PROS-CLAUDE-003、未承認ドラフト）を、承認済みの ADR（011〜014）と実際のコードで突き合わせて整理した |
| ステータス | **内部設計文書。合成データのみ。** Accenture の正式な施策・承認済み人事方針・実績を表明するものではない。実社員データの利用、人事・Staffing への書込み、自動人事決定は承認されていない |
| 正本の優先順位 | ①実際に動くコード・テスト → ②承認済み ADR・Hard Constraints → ③本書 → ④TSTE-REQ-001 / v3.0 の記述 |
| 関連文書 | `tste-requirements-v1.md`、`docs/people-reinvention/01_fit_gap_matrix.md`・`09_decision_required.md`、ADR-011〜014、ADR-015（Capability Graph。Slice 1〜3 実装済み）、ADR-016（本人確認。Proposed。段階 1〜3 と署名検証を実装済み。実際の IdP は未接続）、ADR-017（TCI。Proposed。未着手）、ADR-018（DFI。Proposed。S0〜S4 を Flag 配下で実装。承認ではない）。ADR-017・018 は TSTE の範囲外の追加提案、`product-principles.md`、`docs/issues/TSTE-001〜009` |

## 0. 読み方

### 0.1 状態の凡例

| 記号 | 意味 |
|---|---|
| ✅ | 実装済み。自動テストがある |
| 🚩 | 実装済みだが **Feature Flag で既定は無効** |
| 🔨 | 要件は確定（承認済み ADR あり）だが**未実装** |
| 📋 | 計画のみ。優先度が低い、または承認・前提が未成立 |
| ⛔ | 対象外・保留。**やらないと決めたもの**、または別承認が要るもの |

> S4〜S6・資産・What-if の追加分は、すべて Feature Flag `NETWORK_COMPASS_TSTE_V3_SCENARIOS`（既定は無効）の配下にある。これらに 🚩 が付く箇所は、Flag を有効にして初めて画面と API に現れる。

> Capability Graph（§5.12）は、別の Feature Flag `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`（既定は無効。**API と Web の両方に設定する**）の配下にある。無効のとき、画面にも API にも現れない。

### 0.2 優先度

P0 = 合成 Shadow PoV の成立に必須、P1 = 限定運用の準備、P2 = 審査後。HOLD = 別途の正式承認が要る。

### 0.3 この文書の限界

- **ブラウザでの目視確認（2026-11-16）:** 使い捨ての DB に API と Web を起動し、PL とメンバーの主要な操作を Playwright で通した（S6・S4・S5 の表示、Role Card の編集、支援依頼の送信と承諾、希望の公開と撤回、What-if の新しい変更、ロール別のタブ）。見つかった表示の問題は修正済み。**対象はデスクトップ幅（1440px）のみ。スマホ幅・キーボード操作・スクリーンリーダーは未確認。**
- 性能（10 秒目標）は計測していない。
- 開発用 SQLite は、ファイル DB では接続プールを使うよう修正済み（以前は 1 本の接続を全リクエストで共有し、並列リクエストでまれに 500 になった）。メモリ DB は従来どおり共有接続。
- Network Compass 本体（Graph・2-hop・Network Ramp）の実装詳細は、本書の範囲外。

---

## 1. 目的・背景・スコープ

### 1.1 目的

人を一律に順位付けして「最適な1人・1チーム」を選ぶのではなく、**仕事・人・既存資産・専門家支援・協働環境・本人の希望を組み合わせた、実行可能な複数の案**を提示し、**人間が根拠に基づいて選べる**ようにする。配属後は実測結果から学ぶ。

### 1.2 解く課題（仮説。PoV で検証する）

1. 配置判断が短期のスキル・空き稼働に寄り、本人の希望・成長・協働条件・支援体制が扱われにくい。
2. 人を替える前に、役割・レビュー・完了条件・決定の記録・支援を見直せば改善できる状況がある。
3. 拠点が分散したチームで、情報・レビュー・質問の機会が偏る。
4. 専門家の知見・既存資産に届かず、同じ作業が繰り返される。
5. 本人の私的な情報（相談・内省）を配置に混ぜると、信頼と利用継続性を損なう。

### 1.3 スコープ

| IN（現行の対象） | OUT（対象外） |
|---|---|
| 合成データでの Shadow Mode（実配置を変えない） | 採否・昇進・給与・懲戒・退職の自動判定 |
| Hard 制約を満たす複数案の生成・比較 | 保護属性・性格・感情・勤務態度の推定や利用 |
| 欠員・需要増などの What-if 再計算、手動編集 | 本番 Staffing・HR システムへの書込み、実データ接続 |
| 人間の決裁（推薦・保留・却下・条件変更）と確認の記録 | 総合人物スコア・人物ランキング・成功確率の予測 |
| 本人による希望の公開・撤回、支援の申告・承諾 | チャット・通話からの活動量や感情の収集 |
| PL・Staffing による Expert 支援の依頼と、本人による承諾 | 私的な相談内容・Second Brain の取り込み |
| PL・Staffing による Role Card の編集 | Neo4j 等 GraphDB、OR-Tools、LLM の導入（承認外） |
| 監査ログ（内容を持たない） | |

### 1.4 開発フェーズ

| フェーズ | 内容 | 現在 |
|---|---|---|
| MVP0 | 100% 架空データ、認証はデモ用（ヘッダー自己申告。本番以外のみ）。偽の IdP での OIDC 検査は実装済みで、実際の IdP は未接続 | **現在地** |
| MVP1 | 承認済みデータでの 90 日 Shadow PoV | 未着手（承認が前提） |
| MVP2 | Controlled Pilot（SSO・権限・監査） | 未着手（G3 が前提） |

---

## 2. 確定済みの決定事項

| ID | 決定 | 日付 |
|---|---|---|
| ADR-011 | TSTE を Network Compass 内の**隔離した bounded context** として統合。関係データを読まない（HC-T2）。`/project` は TSTE に置換 | 2026-11-09 |
| ADR-012 | 探索は**決定論的な純 Python**。OR-Tools・LLM は導入しない。時間上限を持ち、超過時は暫定案 | 2026-11-09 |
| ADR-013 | 案を **6 つ**（S1〜S6）に。S6（配置変更なし）を同じ比較単位にする。AssetRef・What-if 10 種へ拡張。**全スライス実装済み（Flag 配下）** | 2026-11-16 |
| ADR-014 | People Support を **別 bounded context として隔離**する設計（**実装は G1 承認と認証方式の決定まで着手しない**） | 2026-11-16 |
| DR-01 | Network 由来の入力は増やさない（HC-T2 維持）。v3.0 の「2-hop 経路を入力」は採用しない | 2026-11-16 |
| DR-02 | S6 は正式な 6 案目 | 2026-11-16 |
| DR-03 | v3.0 の People Support 案件エンティティは `SupportCase` と呼ぶ（TSTE の `SupportRequest` と区別） | 2026-11-16 |
| DR-04 | Feasibility の語彙は現行維持（v3.0 との対応表は §4.3） | 2026-11-16 |
| DR-05 | Support 担当ロールは Track A を実装するときだけ新設 | 2026-11-16 |

---

## 3. 利用者・ロール・権限

### 3.1 ロール

| ロール | 主な目的 | 識別 |
|---|---|---|
| `pl` | 成果・品質・期限を守るチーム設計。案の生成・比較・推薦、Expert への支援依頼、Role Card の編集 | `X-TSTE-Role` |
| `staffing` | 稼働・契約・全体調整。`pl` と同等の操作 | 同上 |
| `member` | 自分の希望・支援の申告、依頼への回答、自分に関わる推薦の確認 | 同上 + `X-TSTE-Actor`（本人の仮名 ID） |
| `tno_hr` | 組織としての確認（個人単位のデータは見ない。Role Card は閲覧のみ） | 同上 |
| `admin` | 監査ログの閲覧のみ（人物に関する情報は見ない） | 同上 |

上の「識別」は、`NETWORK_COMPASS_TSTE_AUTH` が `demo`（本番以外の既定）のときの方式。`oidc` のときは、IdP のグループを `NETWORK_COMPASS_TSTE_ROLE_MAP` でロールに対応づけ、ヘッダーで名乗ったロールは、付与された中からだけ選べる。`X-TSTE-Actor` は使わず、`member` は `tste_identity_links` で結び付いた人だけ（ADR-016）。

> **重要な制約:** ロールと操作者 ID は**ヘッダーによる自己申告**で、本人確認ではない（DR-06）。合成データの間だけ許容する。実データ・実ユーザーの前に SSO と本人確認が必須。本番以外で無指定のときは `pl` 扱いになる（デモ用）。**本番では、名乗られたロールを信用せず、TSTE を常に閉じている**（2026-11-17。401 `TSTE_AUTH_NOT_CONFIGURED`）。方式の設計は [ADR-016](../architecture/adr/ADR-016-tste-verified-identity.md)（Proposed）。

### 3.2 権限（最小権限。サーバー側で検証し、拒否は監査に記録）

| 操作（Action） | pl | staffing | member | tno_hr | admin |
|---|:-:|:-:|:-:|:-:|:-:|
| データセット一覧 `view_datasets` | ✅ | ✅ | ✅ | ✅ | ✅ |
| 案件・Role の閲覧 `view_project` | ✅ | ✅ | — | ✅ | — |
| **Role Card の編集 `edit_role_card`** | ✅ | ✅ | — | — | — |
| エクスポート `export_data` | ✅ | ✅ | — | — | — |
| シナリオ生成・再計算・手動編集 `run_scenarios` | ✅ | ✅ | — | — | — |
| 結果の閲覧 `view_run` | ✅ | ✅ | — | — | — |
| 決裁の記録 `record_decision` | ✅ | ✅ | — | — | — |
| 決裁の閲覧 `view_decisions` | ✅ | ✅ | — | — | — |
| 決裁への確認・辞退 `confirm_decision` | ✅ | ✅ | ✅（自分の枠のみ） | — | — |
| 自分の希望・支援の管理 `manage_own_inputs` | — | — | ✅ | — | — |
| 支援依頼への回答 `answer_support` | — | — | ✅（自分の支援のみ） | — | — |
| 支援依頼の送信 `request_support` | ✅ | ✅ | — | — | — |
| 送信済み依頼の閲覧 `view_support_requests` | ✅ | ✅ | — | — | — |
| 監査ログの閲覧 `view_audit` | — | — | — | — | ✅ |
| Executive Overview の閲覧 `view_kpi`（集計のみ） | ✅ | ✅ | — | ✅ | — |

---

## 4. 不変条件（Hard Constraints。緩和しない）

### 4.1 既存の HC-R1〜R4（Network Compass 全体）

| ID | 内容 |
|---|---|
| HC-R1 | 関係性スコアは本人のみ。評価・人事・配置に使わない |
| HC-R2 | 関係グラフから個人の不利益（離職・低パフォーマンス等）を予測しない |
| HC-R3 | 接点記録・コーチングデータを人事評価系に流さない |
| HC-R4 | 個人の関係グラフを組織の監視に使わない |

### 4.2 TSTE 固有の HC-T1〜T7

| ID | 内容 | 担保の方法 |
|---|---|---|
| HC-T1 | 総合人物スコア・性格適性・成功確率・人物ランキングを出さない | スキーマの禁止フィールド名・値を走査するテスト |
| HC-T2 | 関係データ（`relationship_strength`、接点、Graph 投影、推薦）を読まない。Expert・Mentor は本人申告の `SupportOffer` のみ | import 許可リスト方式のテスト |
| HC-T3 | 年齢・性別・国籍・健康・家庭事情・相談記録、チャット等からの推定を、スキーマ・API・プロンプトに含めない | 同上、未知のフィールドは拒否 |
| HC-T4 | Hard 制約は他の高スコアで相殺しない。未確認は「確認待ち」で、適格でも不適格でもない | 制約エンジンのテスト |
| HC-T5 | 人事・Staffing への書込み経路と「配置確定」操作を作らない。AI 出力は案。Override の理由を保存 | 全ルート走査テスト |
| HC-T6 | 本人が目的別に公開したものだけを使う。非公開による不利益はない。Expert の支援は承諾後に初めて確定工数に数える | シナリオ生成・撤回のテスト |
| HC-T7 | 入力 Snapshot・ルール版・探索版・seed を保存し、実行・閲覧・Override・決裁を監査に残す | 再現性テスト |

### 4.3 語彙の対応表（v3.0 ⇄ 現行）

| v3.0 | 現行 |
|---|---|
| `confirmed` / `failed` / `unknown` / `requires_approval` | `passed` / `failed` / `pending_confirmation` / `requires_approval` |
| `pending_validation` | `feasible_with_confirmations` |
| `requires_approval`（案全体） | `awaiting_approval`（実行不可） |
| `INFEASIBLE_HARD_CONSTRAINT` ほか 6 コード | 同名＋ `SUPPORT_ACCEPTANCE_PENDING`、`NO_BASELINE_TEAM`、`ASSET_NOT_PERMITTED`（追加） |

---

## 5. 機能要件

### 5.1 データと入出力（案件・Role・Evidence・稼働）

| ID | 要件 | 優先 | 状態 | 備考 |
|---|---|---|---|---|
| FR-001 | 案件の成果・期間・拠点条件を閲覧できる | P0 | ✅ | 閲覧のみ。案件そのものの登録・更新と Role の新規追加は未実装（📋） |
| FR-002 | Role Card（必要スキル・水準・稼働・レビュー頻度・Hard ルール・Stretch 可否・Critical）を持つ | P0 | ✅ | 合成フィクスチャ（5 人デモ、15 名拡張版）。**編集は PL / Staffing が可能**（FR-RC-1〜）。新規 Role の追加・取り込みは 📋 |
| FR-RC-1 | PL / Staffing が既存の Role Card を編集できる: Role 名・目的・稼働・レビュー接点・必須 Role か・Stretch 可否・必要スキル（スキル・確認水準・必須条件か参考か・検証必須か） | P0 | ✅ | |
| FR-RC-2 | **期間・絶対条件（承認・契約など）・Role の識別子は編集できない**（受け付けず 422） | P0 | ✅ | 承認や契約の条件を、この画面で緩められないようにするため |
| FR-RC-3 | 保存した内容は**次回の計算から**反映され、これまでの run は保存時の条件のまま残る（run のスナップショットに Role Card を含める） | P0 | ✅ | 再計算は現行の Role Card で行い、差分に反映される |
| FR-RC-4 | 編集は PL / Staffing のみ（`edit_role_card`）。拒否と実行を監査に残す（内容は残さない）。tno_hr は閲覧のみ | P0 | ✅ | |
| FR-RC-5 | 入力を検証する（空の名称・目的、稼働は 0 超 60 以下、レビュー接点は 0〜20 の整数、必要スキルは 1〜10 件で重複不可、未知のスキル ID は不可、確認水準は L1〜L5） | P0 | ✅ | 画面側でも同じ条件で保存を止める |
| FR-003 | Task と Role の依存関係・レビュー担当、`human_ai_mode` | P0 | ✅ | 依存関係は連携ルールと運営改善に反映 |
| FR-004 | 承認が必要な契約・資格・権限条件。未承認案は実行可能として表示しない | P0 | ✅ | `requires_approval` として別管理 |
| FR-005 | CSV/JSON エクスポート（案件・Role・Evidence・利用できる資産） | P0 | ✅ | **本人の希望は含めない（HC-T6）。利用できない資産も含めない**。取り込みは 📋 |
| FR-010 | 人物は仮名 ID で扱う | P0 | ✅ | |
| FR-011 | 5 軸スキル ID で Role 要件と照合する | P0 | ✅ | スキルマスタは**開発用辞書**。公式 Skills との対応は外部化（OQ-04） |
| FR-012 | Evidence（水準・出典・確認者・確認日・有効期限）を持ち、`unknown` を能力不足と区別する | P0 | ✅ | Evidence は読み取り専用（更新は 📋） |
| FR-013 | 承認者資格など職務上の条件（`can_serve_as_approver`）を扱う | P0 | ✅ | 等級による人物評価はしない |
| FR-014 | 期間別の稼働・兼務・勤務条件（`CapacityWindow`、`WorkContext`）を持ち、重複稼働を検知する | P0 | ✅ | |
| FR-016 | 協働方法・レビュー頻度を本人が申告する | P1 | ✅ | 4 種の選択式のみ。性格診断・感情推定はしない |

**Work Context（現行）:** 拠点・勤務形態・UTC オフセット・コアタイム・連絡手段を持つ（要件 §4.5 の 6 軸のうち 1〜4）。軸 5（依存関係）は Task、軸 6（支援アクセス）は `SupportOffer` とレビュー担当で扱う。**勤務地は能力の代理指標にしない。**

### 5.2 Hard 制約エンジン

| ID | 要件 | 優先 | 状態 |
|---|---|---|---|
| FR-030 | 制約違反の案を実行可能と表示しない。判定は決定論的で、探索結果にも手動編集後にも同じ判定器を通す | P0 | ✅ |
| FR-035 | チーム全体の必須スキル・Role の充足と不足を示す | P0 | ✅ |
| FR-036 | Stretch には支援者・必要工数を併記する。支援が確保できない Stretch は成立しない（`MENTOR_UNAVAILABLE`） | P0 | ✅ |

評価する制約の種類: スキル水準（`skill`）、稼働（`capacity`）、Hard ルール（`rule`：顧客アクセス・資格・承認・守秘・契約）、レビュー担当（`reviewer`）、Role の充足（`fill`）、範囲（`scope`）。状態は `passed` / `pending_confirmation` / `requires_approval` / `failed`。案全体の Feasibility は `infeasible` / `awaiting_approval` / `feasible_with_confirmations` / `feasible`（**全条件が確認済みのときだけ `feasible`**）。

### 5.3 シナリオ生成

| ID | 要件 | 優先 | 状態 | 備考 |
|---|---|---|---|---|
| FR-031 | Delivery / Balanced / Growth（S1〜S3）を生成する。性質の異なる案、または生成できない理由を返す | P0 | ✅ | 同一構成は 1 枚に統合（水増ししない） |
| FR-034 | 非劣候補（Pareto）の抽出と多様性の確保 | P0 | ✅ | 探索範囲・時間・未探索の可能性を表示。全体最適は主張しない |
| FR-033 | 目的の重み・必須基準・固定・除外を人が設定し、再計算で差分を確認できる | P0 | ✅ | `ObjectivePolicy`（重み 5 種、`verified_only`、`max_peak_utilization`）、`Pin`、`Exclusion` |
| FR-037 | 人員を変えない運営改善案（Work Context） | P0 | ✅ | 各案に付く提案。S6 の入力にもなる |
| FR-041 | 生成できないときは理由コードと安全な代替策を返し、案を強引に作らない | P0 | ✅ | 付録 B |
| FR-043 | 入力 Snapshot ハッシュ、ルール版、探索版、seed、探索統計を保存し、同条件で再現できる | P0 | ✅ | `RULES_VERSION = tste-rules-3` |
| FR-044 | 将来成果の予測 | P2 | ⛔ | 検証済みモデルが無いため出さない。効果は方向と仮説ラベルのみ |

#### S6 Re:Align（配置変更なし案） 🚩 — ADR-013 Slice 1

| ID | 要件 | 状態 |
|---|---|---|
| FR-S6-1 | S6 は**現行チームと完全に同一のメンバー**を持つ。1 人も入れ替えない | 🚩 |
| FR-S6-2 | 人の代わりに**介入**（`interventions`）を持つ。種類は `assign_reviewer`・`definition_of_done`・`decision_log`・`review_cadence`・`sync_window`・`mentor_review`、および資産に関する `approved_agent`・`asset_reuse` | 🚩 |
| FR-S6-3 | 介入の状態は `proposed`（チームの合意が要る）/ `pending_acceptance`（承諾待ち）/ `pending_approval`（資産の利用の承認・確認待ち）/ `confirmed`。**承諾待ち・承認待ちを確定扱いにしない**（案は `feasible` にならない） | 🚩 |
| FR-S6-4 | 効果は**方向（改善・変化なし・増える・不明）と `confidence = hypothesis` のみ**。数値を出さない。レビュー担当の時間負担は「増える」として必ず併記する | 🚩 |
| FR-S6-5 | 現行チームが未登録（`NO_BASELINE_TEAM`）、除外指定された人がいる、必須の稼働率上限を超える、必須条件を満たさない場合は S6 を作らず理由を返す | 🚩 |
| FR-S6-6 | S6 は人員が S1〜S5 と同じでも**統合しない**（シナリオ ID に介入と状態を含む） | 🚩 |
| FR-S6-7 | スイッチ `NETWORK_COMPASS_TSTE_V3_SCENARIOS`（既定は無効）。無効時は S1〜S3 のみで、出力は従来と同じ | 🚩 |
| FR-S6-8 | 再計算の差分に S6 の出現・消失・変化（介入の状態を含む）を反映する | 🚩 |

#### S4・S5・資産・What-if 拡張 — ADR-013 Slice 2〜4

| ID | 要件 | 状態 |
|---|---|---|
| FR-S4 | **S4 Opportunity**: Pareto 前線から、チーム外の支援（`SupportOffer`・再利用できる資産）を最も多く取り込む案。承諾・承認前は確定扱いにしない。追加指標 `external_support_count`、`asset_reuse_count`。取り込める支援が無ければ `NETWORK_ACCESS_DENIED` で理由を返す | 🚩 |
| FR-S5 | **S5 Resilience**: Role ごとに副担当（`TeamProposal.backups`）を置ける案。副担当は、その Role の必須条件を満たす人から、根拠が確認済みの人を優先し、担う副担当が重ならないよう選ぶ（除外指定を尊重）。追加指標 `single_points_of_failure`、`backup_coverage`、`max_roles_per_person`。副担当は平常時の稼働に数えず、合意が取れるまでは案にすぎない（決裁の確認の対象にもしていない） | 🚩 |
| FR-AS-1 | **`AssetRef`**: `asset_id`、種別（agent / knowledge / ip / template）、対応スキル、所有者、成熟度、`reuse_rights`（permitted / requires_approval / not_permitted / unknown）、分類、許可目的、承認日、有効期限。**合成データのみ** | 🚩 |
| FR-AS-2 | 利用できるのは `permitted` かつ承認済みかつ期限内かつ目的が許可されたものだけ。`requires_approval` は承認待ち、`unknown` は確認待ち（介入の状態 `pending_approval`）。**未確認を自動で使えることにしない** | 🚩 |
| FR-AS-3 | **Asset は人の資格を代替しない。** 制約判定・Feasibility・指標は資産の有無で変わらない。Agent には「下書きのみ。内容は担当者がレビューする」と併記する | 🚩 |
| FR-AS-4 | `not_permitted`・期限切れ・目的外の Asset は、名称・説明・所有者・ID を応答・保存・Export・再計算・監査に出さない。件数・匿名の参照・`ASSET_NOT_PERMITTED` のみ | 🚩 |
| FR-WI-1 | What-if を追加: `reviewer_unavailable`、`synchronous_window`、`skill_evidence_stale`、`mentor_pending` | ✅ |
| FR-WI-1b | `asset_reuse_permission_missing`（指定した資産の再利用権限を「確認できない」に落とす。遮断済みの ID は存在しない ID と同じ拒否） | 🚩 |
| FR-WI-2 | `keep_team_fixed` はイベントではなく**探索設定**（全 Role を現行メンバーに固定）。現行チームが無い、または別の人の固定指定がある場合は拒否。run に保存し、再計算で引き継ぐ | ✅ |

### 5.4 再計算・手動編集（What-if）

| ID | 要件 | 優先 | 状態 |
|---|---|---|---|
| FR-042 | 欠員・需要増・拠点変更・レビュー不可・同期時間・根拠の期限切れ・支援の保留などで再計算し、Before/After・影響 Role・Hard 制約の変化を示す | P0 | ✅ |
| FR-038 | 手動編集（担当の差し替え）後も Hard 制約を即時判定し、違反する案を「実行可能」として保存しない | P0 | ✅ |

現行の What-if イベント（10 種）: `member_unavailable`、`demand_surge`、`location_change`、`stretch_wish`、`coordination_issue`、`reviewer_unavailable`（レビュー・承認を行えなくなる）、`synchronous_window`（同期できる時間帯の変更。対象者は省略で全員）、`skill_evidence_stale`（根拠が期限切れ＝「未確認」。能力不足とは扱わない）、`mentor_pending`（承諾済みの支援が承諾待ちに戻る）、`asset_reuse_permission_missing`（資産の再利用権限が確認できなくなる）。再計算は元の run を変更せず、新しい run として保存し、親 run を参照する。**再計算は、その時点で本人が宣言している内容（撤回を含む）と、現行の Role Card を反映する。**

### 5.5 説明可能性

| ID | 要件 | 優先 | 状態 |
|---|---|---|---|
| FR-040 | 各案に「選ばれた理由」「利点」「トレードオフ」「未確認」「他案との違い」「根拠への参照」「データ時点」を示す | P0 | ✅ |
| FR-039 | 案の横並び比較。目的別の指標を独立に並べる（総合点にしない） | P0 | ✅ |

説明はルールテンプレートから生成し、**根拠データにない推論を載せない**（LLM は使わない）。指標: 必須 Role 充足、検証済みスキル充足、確認待ち件数、ピーク稼働率、兼務人数、Stretch の Role 数、公開された Stretch 希望数、確定／承諾待ちの支援工数、拠点をまたぐ依存、拠点数、コアタイムの重複時間。

### 5.6 人間の決裁（Human Decision Gate）

| ID | 要件 | 優先 | 状態 |
|---|---|---|---|
| FR-050 | 推薦（`recommend`）・保留（`hold`）・却下（`reject`）・条件変更（`request_change`）を、理由・時点・選択案とともに記録する | P0 | ✅ |
| FR-051 | 確認枠（PL・Staffing・各メンバー）を管理し、必要な確認が未完了なら「合意済み」にしない | P0 | ✅ |
| FR-052 | AI 案との差分（Override）と判断者の理由を保存する | P0 | ✅ |
| FR-054 | **Shadow Mode。** 人事・Staffing への書込み経路と「配置確定」操作を作らない。確認は記録のためのもので、システムには反映されない | P0 | ✅ |
| FR-053 | 異議申立て・誤情報の訂正 | P1 | 📋 |

決裁の状態: `recorded` / `awaiting_confirmations` / `agreed_on_record` / `declined`。

### 5.7 本人向け機能（TSTE-007）

| ID | 要件 | 優先 | 状態 |
|---|---|---|---|
| FR-015 | 本人が Will・キャリア・Stretch 希望・働き方を、**目的別に公開・訂正・非公開**にできる。既定は非公開 | P0 | ✅ |
| FR-057 | 公開の撤回。次回の計算から利用を止める。履歴は規程に従う | P0 | ✅ |
| FR-055 | 公開しなくても不利益にならない（`NO_CONSENTED_PREFERENCE` では中立案）。出力に非公開を理由とする文言を含めない | P0 | ✅ |
| FR-021 | 本人が **`SupportOffer`**（支援できる領域・種別・週あたりの上限・期限）を登録・変更・撤回できる | P0 | ✅ |
| FR-019 | 本人が自分の操作の履歴を見られる（操作内容は「希望を保存」「支援の依頼を承諾」など具体的な文言） | P1 | ✅（**自分の操作のみ**） |
| FR-019b | 「誰が・どの目的で自分の情報を見たか」の履歴 | P1 | 📋 |
| FR-070 | 自分が関わる推薦を、**自分の担当 Role だけ**見て、確認・辞退できる。他者の情報・根拠は表示しない | P0 | ✅ |

規則: 公開できる目的は「シナリオ比較」のみ。キャリアの希望（自由記述）は**エンジンが読まず、他の誰にも表示せず、run のスナップショットにも残さない**。入力欄に「健康・家庭の事情や相談内容は書かない」と注意書きを出す（自動判定はしない）。非公開・撤回済みの宣言は、中身を落とした状態でだけスナップショットに残る。一覧は、読み込み中は「読み込み中…」と表示し、データがあるのに「ありません」と断定しない。

### 5.8 Expert / Mentor 支援（支援依頼と承諾）

| ID | 要件 | 優先 | 状態 |
|---|---|---|---|
| FR-071 | PL・Staffing が、案の支援計画（下書き）から **Expert に支援を依頼**できる。同じ Role・同じ Expert への重複依頼は不可 | P0 | ✅ |
| FR-072 | 依頼は Expert の**承諾**で確定する。承諾前は確定工数に数えず、案を `feasible` にしない | P0 | ✅ |
| FR-073 | 依頼は Expert の**上限工数**（既に承諾・保留で約束した分を含む）を超えられない | P0 | ✅ |
| FR-074 | 承諾・辞退は**本人（Expert）だけ**ができる。1 度だけ回答できる。支援が撤回・期限切れなら承諾できない | P0 | ✅ |
| FR-075 | **辞退は工数を解放し、個人の評価に使わない。** 辞退時の代替候補の提示 | P0 | ✅（工数解放）／📋（代替候補） |
| FR-076 | 送信側は Expert を**仮名**でのみ見る。Expert は自分宛ての依頼（案件・Role・工数）だけを見る。依頼者の氏名・他の人は見えない | P0 | ✅ |

### 5.9 監査・エクスポート

| ID | 要件 | 優先 | 状態 |
|---|---|---|---|
| FR-056 | 全 API でロールごとの許可を検証し、不許可は拒否して記録する | P0 | ✅ |
| FR-061 | 監査イベントは、実行者・操作・結果・対象・時刻・構造化コードのみ。**自由記述や本人が書いた内容を保存しない** | P0 | ✅ |
| FR-077 | 監査ログの閲覧は `admin` のみ（`admin` は人物に関する情報を見ない） | P0 | ✅ |

### 5.10 計画中・未承認（Track A / People Support）

**ADR-014 により設計は確定したが、実装は G1 承認と認証方式の決定（DR-06）まで着手しない。** 以下は要件であって、現在の実装範囲ではない。

| ID | 要件 | 状態 |
|---|---|---|
| FR-A0 | `app/support/` を TSTE・Network から**import 境界で隔離**した別 bounded context にする。TSTE・Network へ流れる経路を作らない | 📋 |
| FR-A1 | **本文を保存しない最小版**から始める。保存するのは、固定リストから本人が選んだカテゴリ・希望チャネル・状態・担当（仮名）・承諾辞退・期限・本人の解決確認のみ | 📋 |
| FR-A2 | `SupportCase` の状態機械: `DRAFT → SUBMITTED → TRIAGING → REFERRAL_PENDING → ACCEPTED → IN_PROGRESS → FOLLOWUP_DUE → CLOSED`、`DECLINED → RETRY_OR_ALTERNATIVE`、`WITHDRAWN`、`TRANSFERRED_TO_FORMAL_CHANNEL`。不正な遷移・権限外の遷移は拒否 | 📋 |
| FR-A3 | **事務完了（`administratively_closed_at`）と、本人の解決確認（`unconfirmed` / `resolved` / `not_resolved`）を別フィールド**にする | 📋 |
| FR-A4 | 重大カテゴリ（ハラスメント・安全・法令・労務）は AI が判断せず、承認済みの正式窓口へ案内して `TRANSFERRED_TO_FORMAL_CHANNEL`。自動クローズしない | 📋 |
| FR-A5 | 権限のない者には、Case が存在してもしなくても**同一の応答（404）**。拒否は監査に残すが、存在は含めない | 📋 |
| FR-A6 | 認証プロバイダー未設定の環境では `app/support/` を**起動時に拒否**（Fail Closed） | 📋 |
| FR-A7 | HR Impact の集計は状態と時刻のみ。**`n < k` のセルと、差分で復元できるセルは表示しない**。`k` は未決（暫定 5） | 📋 |
| FR-A8 | Feature Flag `SUPPORT_ENABLED`（既定 無効）。無効時はルートを登録しない | 📋 |
| FR-A9 | Team Work Agreement（共通目的・Role・DoD・Review・連絡ルール）は**仕事の領域**として TSTE 側に置く。相談・内面を示す項目は作らない | 📋 |

### 5.12 Capability Graph & Scenario Match（CGSM。Slice 1 実装済み・Flag 配下）

[ADR-015](../architecture/adr/ADR-015-tste-capability-graph-projection.md)（**Accepted**、2026-11-17）で設計を承認し、**Slice 1（CG-01〜04、S1〜S3）、Slice 2（S4〜S6・資産・介入・副担当）、Slice 3（案どうし・再計画の前後の差分）、Slice 3b（Project & Role の要求能力マップ）を実装した**（Flag 既定 無効。実装状況は同 ADR の末尾）。**補完の計画（CG-05）は 2026-11-27 に暫定で実装した。本人向け（CG-06）は DR-06 の後。** 決定は `09_decision_required.md` の DR-11〜17（確定済み。描画は軽量な階層図、利用できない資産は件数と匿名参照のみ）。

| ID | 要件（案） | 優先 | 状態 |
|---|---|---|---|
| FR-CG-1 | 既存の判定結果と run のスナップショットから、**読み取り専用の GraphProjection** を決定論的に生成する（同じ run・ルール版・辞書版で、ノードとエッジの順序まで一致）。判定ロジックは再実装せず、結果を変えない | P0 | 🚩（S1〜S6） |
| FR-CG-2 | Role ごとの能力充足を、**既存の `SkillCoverageStatus` を正本**として説明する（語彙を増やさない）。根拠不足・期限切れ・未確認を能力不足と同一視しない | P0 | 🚩 |
| FR-CG-3 | スキルの別名（`alias_of`）のみを版つき静的辞書で正規化する。関連語（`related_to`）は説明専用で、必須技能の充足に使わない | P0 | 🚩（仕組みのみ。辞書の中身は空で、OQ-04） |
| FR-CG-4 | 根拠（Evidence）の確認日・期限・水準・出典・利用目的を、認可された閲覧者にだけ表示する。値が無いものは `unknown` と表示する | P0 | 🚩 |
| FR-CG-5 | 認可とデータの最小化を投影の前に行う。権限がない者に、ノードの存在を推測できる応答をしない。見せないものをブラウザへ渡して隠さない | P0 | 🚩 |
| FR-CG-6 | 人物の総合点・相性・ランキング・成功確率を、API・画面・ログのどこにも作らない。人物間のエッジ（類似・友人・関係の強さなど）を作らない。ノードの色や大きさで人物の優劣を表さない | P0 | 🚩 |
| FR-CG-7 | Feature Flag `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`（既定 無効）。無効時は、既存の S1〜S6 の生成・画面・API・計算結果に差分を出さない | P0 | ✅ |
| FR-CG-8 | Scenario 差分に、能力充足・追加支援・未確認の変化を重ねて表示する（CG-07） | P1 | 🚩（案の比較と再計画の前後。変わった点だけを示し、優劣は判断しない） |
| FR-CG-9 | 不足に対する補完（支援者・Role の分担・資産の再利用・レビューの追加）の提示（CG-05）。**その案とほかの案がすでに持っている補完を並べるだけ**で、新しい依頼や配置は作らず、判定を変えず、どれが良いかも示さない | P1 | 🚩（暫定。`GET …/capability-graph/complements`。補完を作る提案は未決） |
| FR-CG-11 | Project & Role に、要求能力マップ（案件 → Role → 必要スキル・絶対条件・作業）を、Role 条件に書かれたとおりに示す。人・根拠・点数は含めず、誰が満たせるかは案ごとの根拠ネットワークで確認する | P1 | 🚩（画面のみ。新しい API は無い） |
| FR-CG-10 | 本人専用の機会マップ（CG-06）。公開した希望・Stretch の機会だけを表示し、他人の順位を見せない | P1 | ⛔（DR-06 認証と G1 承認の後） |

境界: Network の関係・接点・親密度・紹介経路・私的 Second Brain は入力にしない（ADR-011）。成果・根拠の更新（CG-08）は TSTE-008 の KPI 枠（FR-058/059）に統合する。

### 5.11 その他の P1/P2 候補

| ID | 内容 | 優先 | 状態 |
|---|---|---|---|
| FR-006/022 | Project Compass 等との read-only Adapter / モック | P1 | 📋 |
| FR-017/018 | Growth Compass の本人公開情報の連携、Career Architect 導線 | P1 | ⛔（TSTE-007 の対象外） |
| FR-020 | 権限内の Network Graph（人・Role・Expert・Asset） | P0（要件）| 📋（現状は表形式。Graph 描画は未実装） |
| FR-058/059 | Outcome の記録、ROI・Time-to-staff の測定（試算と実績を区別） | P1 | 一部 ✅（試算・記録・未計測の表示は FR-KPI。Outcome の入力と ROI の算定は 📋） |
| FR-062 | 公平性監査（正式許可がある場合のみ、個別層から隔離） | P2 | ⛔ |
| FR-037/038（v3） | 実社員データの連携、実 Staffing への書込み、全社横断の最適化 | HOLD | ⛔ |

---

## 6. データモデル

### 6.1 データ区分（実装規約）

| 区分 | 例 | 取扱い |
|---|---|---|
| A 職務関連 | Role 要件、Evidence、稼働、勤務条件 | 目的別アクセス・最小限 |
| B 本人が公開範囲を選ぶ | Will・Career・Stretch、働き方、支援の申告 | 本人が目的別に公開・撤回。非公開で不利益なし |
| C 保護属性 | 年齢・性別・国籍等 | **スキーマ・API・計算に含めない**（別権限の監査領域のみ） |
| D 取得しない | 面談記録、健康・家庭、チャット等からの推定 | **入力・保存・プロンプトのいずれにも含めない** |

### 6.2 実装済みエンティティ

| エンティティ | 主な項目 |
|---|---|
| `Project` | 成果、期間、拠点条件 |
| `RoleRequirement` | 必要スキル（水準・要確認）、週あたり稼働、Hard ルール、レビュー接点頻度、Critical、Stretch 可否。**編集された Role Card は、データセットごとに別保存し、実行時に重ねる** |
| `Task` | Role、依存、`human_ai_mode`、レビュー担当 Role |
| `PersonRef` | 仮名 ID、現在の役割、承認者資格 |
| `CapabilityEvidence` | スキル、水準（`unknown`・L1〜L5）、出典、確認者、確認日、有効期限、許可目的 |
| `CapacityWindow` | 期間、稼働時間、`WorkContext` |
| `SharedPreference` | 公開範囲（目的）、キャリアの希望、Stretch スキル、働き方の条件、レビュー頻度、期限、撤回 |
| `SupportOffer` | 支援者、スキル、種別（review / mentor / knowledge_transfer）、週上限、公開範囲、期限、撤回 |
| `SupportRequest` | 支援者の Offer、対象 Role、週あたり工数、承諾状態（pending / accepted / declined） |
| `StoredSupportRequest` | 依頼者ロール・ID、run、作成・回答日時 |
| `AssetRef` | 名称、種別、対応スキル、所有者、成熟度、再利用権限、分類、許可目的、承認日、有効期限（合成データのみ） |
| `ScenarioRun` / `Scenario` | 案、構成（副担当 `backups` を含む）、支援計画、評価、指標、説明、暫定フラグ、介入、期待される変化、遮断した資産の匿名参照、S4・S5 の追加指標 |
| `StoredRun` | 上記＋案件・人物ラベル・名指しできる資産のラベル・パラメータ・適用イベント・親 run・**本人宣言（秘匿済み）と編集された Role Card のスナップショット** |
| `DecisionRecord` / `ConfirmationRecord` | 種別、案、最終構成、理由、Override、確認枠と回答 |
| `AuditEvent` | 実行者、操作、結果、対象、構造化コード |

### 6.3 永続化

SQLAlchemy + Alembic（最新: `20261116_0010`）。run・決裁・確認・監査・本人の宣言・支援依頼・編集された Role Card を保存する。**スナップショットは本人の非公開内容を保持しない。** PoV 規模では RDB で十分（Neo4j は導入しない）。資産は合成フィクスチャで、保存しない。

---

## 7. API（実装済み）

ベース: `/api/v1/tste`。画面側はプロキシ経由（`/api/tste/...`）で、許可リストにあるパスだけ通す。

| メソッド・パス | 操作 | 主な利用者 |
|---|---|---|
| `GET /datasets` | データセット一覧 | 全ロール |
| `GET /datasets/{id}/overview` | 案件・Role・Task | pl / staffing / tno_hr |
| `PUT /datasets/{id}/roles/{role_id}` | **Role Card の編集**（期間・絶対条件・識別子は受け付けない） | pl / staffing |
| `GET /datasets/{id}/export?format=` | json / roles_csv / evidence_csv（希望と利用できない資産を含めない） | pl / staffing |
| `POST /datasets/{id}/scenarios` | シナリオ生成（seed・重み・固定・除外・現行チーム固定） | pl / staffing |
| `GET /scenarios/{run}` | 結果の閲覧 | pl / staffing |
| `POST /scenarios/{run}/recompute` | 条件変更・イベントで再計算し差分を返す | pl / staffing |
| `POST /scenarios/{run}/evaluate-team` | 手動編集した構成の判定 | pl / staffing |
| `GET/POST /scenarios/{run}/decisions` | 決裁の閲覧・記録 | pl / staffing |
| `POST /decisions/{id}/confirmations` | 確認・辞退 | pl / staffing / member（自分の枠） |
| `GET/POST /scenarios/{run}/support-requests` | 送信済み依頼の閲覧・Expert への依頼 | pl / staffing |
| `GET /me/profile` | 自分の宣言・支援・選択肢 | member |
| `PUT /me/preferences`、`POST /me/preferences/revoke` | 希望の公開・訂正・撤回 | member |
| `POST /me/support-offers`、`PUT/POST .../{id}`、`.../revoke` | 支援の登録・変更・撤回 | member |
| `GET /me/support-requests`、`POST .../{id}/answer` | 自分宛ての依頼と、承諾・辞退 | member |
| `GET /me/decisions` | 自分が関わる推薦（自分の担当のみ） | member |
| `GET /me/activity` | 自分の操作履歴 | member |
| `GET /audit` | 監査ログ | admin |

エラーは構造化コード（`TSTE_*`）で返し、サーバーの詳細文言を画面にそのまま出さない。OpenAPI 契約は `packages/contracts/openapi.json`（型は自動生成）。

---

## 8. 画面

| 画面 | パス | 内容 | 状態 |
|---|---|---|---|
| Team Scenario Studio | `/tste/scenarios` | 案のタブ（最大 6 案）、チーム構成、必須条件、Trade-off、根拠、未確認、支援計画、チーム外の支援と副担当（S4・S5）、見直す内容（S6）、送信済み依頼、支援の依頼、根拠ネットワーク・案どうしの能力の違い（🚩 Capability Graph の Flag 配下）、決裁へ | ✅ |
| Project & Role Studio | `/tste/projects` | 案件・Role・Task・エクスポート。**PL / Staffing は Role Card を編集できる** | ✅ |
| Dynamic Replanning | `/tste/replanning` | 10 種のイベント・条件変更（現行チーム固定を含む）・手動編集・Before/After・変更前後の能力の違い（🚩 Flag 配下） | ✅ |
| Decision Workspace | `/tste/decisions` | 決裁の記録、確認枠、Override | ✅ |
| My Career / Preferences | `/tste/me` | 希望の公開・撤回、支援の登録、依頼への回答、自分に関わる推薦、自分の操作の履歴 | ✅ |
| 監査ログ | `/tste/audit` | 監査イベント | ✅ |
| Executive Overview | `/tste/overview` | 試算・記録・未計測を区別した集計（§11.1）。`/tste` は、ロールごとの入口へ移動する | ✅ |

### 8.1 UX 規則

- **人物の優劣を示す星・順位を付けない。** Role に対する充足・不足・根拠・支援策を表示する。
- 同じ案を別名で水増ししない（有効な組合せが 2 つなら 2 案）。
- 状態を混同しない: 必須違反（赤）、証拠不足・確認待ち（灰）、選べる Trade-off（紫）。色以外にも記号と文言で伝える。
- 空欄・未確認・非公開・不適格を別状態として扱う。**読み込み中に「ない」と断定しない。**
- 「選ばれた理由」と「見送り理由」の両方を示す。
- 用語: 「未確認」「支援承諾待ち」「比較可能な案」「本人が選択」。**避ける:** 「問題人物」「相性最悪」「情緒不安定」「この社員は不適格」。承認前の Agent に「承認済み」と見える表現を使わない。
- 本番配置の確定ボタンは設けない。「架空データ」「Shadow Mode」を常に表示する。

### 8.2 ロール別の画面とタブ

| ロール | 使える画面（タブ） | 入口 |
|---|---|---|
| `pl` / `staffing` | シナリオ比較、再計画、決裁、Project & Role、Executive Overview | `/tste/scenarios` |
| `member` | 自分の希望 | `/tste/me` |
| `tno_hr` | Project & Role（閲覧のみ）、Executive Overview | `/tste/projects` |
| `admin` | 監査ログ | `/tste/audit` |

- `/tste` は、ロールごとの入口へ移動する。使えないロールでその画面を開くと、理由と使える画面へのリンクを表示する。
- シナリオ・再計画・Project & Role では、使えないロールのときサーバーへ要求も送らない（拒否の監査が増えないようにするため）。決裁・監査は、サーバーの拒否に基づく説明を従来どおり表示する。

---

## 9. 非機能要件

| ID | 項目 | 要件 | 状態 |
|---|---|---|---|
| NFR-01 | 再現性 | 同一入力・版・seed で同一結果 | ✅ |
| NFR-02 | 権限制御 | 全 API でサーバー側にロール・対象を検証し、拒否を記録 | ✅（デモ認証は自己申告 ⚠。`oidc` は偽の IdP でだけ検証。実際の IdP は未接続） |
| NFR-03 | データ分離 | 私的な相談と配置データを分離。本人の自由記述はスナップショットに残さない | ✅（相談側は 📋） |
| NFR-04 | 応答時間 | PoV 規模（10〜20 名・3 案件・最大 6 案）で 10 秒以内。計測して再設定 | 📋（未計測） |
| NFR-05 | 説明可能性 | 全案に根拠・Hard 判定・未確認・Trade-off を表示 | ✅ |
| NFR-06 | 監査 | 生成・閲覧・Override・決裁・拒否・本人操作・Role Card の編集を追跡。内容は保存しない | ✅ |
| NFR-07 | Fail Closed | 目的・許諾・権限が不明な参照は拒否 | 部分的（本番は閉じた。⚠ 本番以外で無指定は `pl`） |
| NFR-08 | 不確実性 | 不明・期限切れ・承諾待ちを区別して表示 | ✅ |
| NFR-09 | アクセシビリティ | キーボード操作、色以外での状態表示 | 部分的（色以外の表示はデスクトップ幅で目視確認。キーボード操作は未確認） |
| NFR-10 | Rollback | 新機能を OFF にすると従前に戻る | 🚩 S4〜S6 は Flag で無効化できる。TSTE 全体・Track A のフラグは 🔨 |
| NFR-11 | ラベル | 合成値・仮説値には常に明示 | ✅ |
| NFR-12 | 外部連携 | 実データ・外部人事 API・外部 LLM への送信は 0 件 | ✅（接続コードが存在しない） |
| NFR-13 | 保守性 | 制約ルール・目的・重み・カタログを設定として分離 | 部分的（ルール版は定数） |
| NFR-14 | 互換性 | PC を優先。OpenAPI は追加のみで既存クライアントを壊さない | ✅ |

---

## 10. 受入テスト

### 10.1 現行のカバレッジ（TSTE 関連: バックエンド 642 件（tests/tste・commands・infrastructure）、画面 265 件が成功。画面の既存の失敗 6 件は Network 画面で TSTE 無関係）

| 観点 | AT | 状態 | 主な検証 |
|---|---|---|---|
| 少なくとも 1 案、または妥当な不可理由 | AT-01 | ✅ | 生成・失敗理由 |
| 目的の異なる構成・支援条件 | AT-02 | ✅ | Delivery / Balanced / Growth（＋Flag 配下の S4〜S6） |
| 必須資格なしは配置不可・承認待ち | AT-03 | ✅ † | |
| `unknown` Evidence は能力不足と断定しない | AT-04 | ✅ † | |
| 欠員で影響 Role・代替・追加レビューを提示 | AT-05 | ✅ † | |
| 分散チームで人を変えない案 | AT-06 | ✅ | 運営改善案・S6 🚩 |
| 本人希望が非公開でも不利益なし | AT-07 | ✅ | 中立案、理由コード |
| 相談記録を参照できない | AT-08 | ✅ | データソース自体が無い（構造的） |
| 保護属性を変えても結果が変わらない | AT-09 | ✅ | 入力スキーマに存在しない |
| 手動編集で違反を即検知 | AT-10 | ✅ | |
| 未承諾 Expert を確定工数に数えない | AT-11 | ✅ | |
| Solver 時間切れで非保証を明示 | AT-12 | ✅ | `SOLVER_TIMEOUT`、暫定フラグ |
| 同一 Snapshot・seed で再現 | AT-13 | ✅ | |
| 権限のない API アクセスを拒否・記録 | AT-14 | ✅ | |
| PL が AI 案を却下・理由を保存 | AT-15 | ✅ | |
| 本人以外が他人の希望・支援依頼を操作できない | — | ✅ | `test_personal.py` ほか |
| 本人が書いた内容が他者・監査・Export に出ない | — | ✅ | スナップショットの秘匿を含む |
| 全ルートに配置確定・書込み経路がない | — | ✅ | 網羅テスト |
| 再利用不可の資産が、応答・保存・Export・再計算・監査のどこにも出ない（PROS-AT-17） | — | ✅ | `test_assets.py`、実ブラウザでも確認 |
| Role Card の編集が、権限・検証・スナップショット・監査を守る | — | ✅ | `test_role_cards.py` |
| ファイル DB が並列リクエストで衝突しない | — | ✅ | `test_sqlite_pool.py` |
| Executive Overview が、測っていない数値を作らず、権限と個人情報の境界を守る | — | ✅ | `test_kpi.py`、`tste-kpi-overview.test.tsx`、実ブラウザ確認 |
| Capability Graph が、判定を写すだけで、権限・個人情報・Flag の境界を守る（AT-CG） | — | ✅（Slice 3 まで） | `test_capability_graph.py`、`tste-capability-graph.test.tsx`、実ブラウザ確認 |

† 既存テスト名と完了記録に基づく（今回個別に再確認していない）。

AT-01〜15、E1〜E5、Critical Gate の**テストとの対応表**は `docs/testing/tste-acceptance.md`（2026-11-17）。表が実在のテストを指していることは自動で検査する。AT-08・09 は構造による検証、AT-14 は、検証したのが自己申告のデモ認証と偽の IdP だけのため、ロールごとの許可の検証にとどまる。

### 10.2 v3.0 の追加受入テスト（PROS-AT）の扱い

AT-13/14（S1〜S6、S6 のメンバー固定）、AT-15（レビュー欠員）、AT-17（資産の漏洩防止）、AT-28（資産・条件の変更で再計算）は対応済み。**AT-20〜22（Support 関連）・AT-25/29（外部接続拒否・Flag OFF 復帰）・AT-26（ログ検査）は、対象機能が未実装のため未達**（対応表は `01_fit_gap_matrix.md` §6）。

### 10.3 Critical Gate（1 件でも出たら次段階に進まない）

権限外の本人情報・Support 情報の漏洩、承認のない実データ接続、自動人事更新、Hard 制約の隠蔽。**現行コードではいずれも確認されていない**（ただし実際の IdP での認証は未検証のため、「本人以外が見られない」は実環境では保証できない。本番は、認証を設定しない限り閉じている）。

---

## 11. KPI と価値の測り方

| 層 | 指標 | 注意 |
|---|---|---|
| プロセス | 案の比較完了までの時間、Expert 到達時間と承諾率、DoD の整備率 | 母数を明記する。利用数は成果ではない |
| Delivery / 人 | Role の認識ズレによる手戻り、立ち上がり期間、レビュー待ち、確認済み Evidence、本人が選んだ次の行動 | 人格・心理は推測しない |
| 実現した財務効果 | 実際に減った外注・残業・再作業費、確認された回避費用 | **Finance と算定方法を合意する。工数削減をそのまま利益にしない（Capacity Freed は別表示）** |

仮説（PoV で反証する）: H1 Re:Align で手戻りが減る／H2 Expert 紹介で到達時間が短縮する／H3 S6 は人員変更より実行負担が小さい／H4 Stretch＋承諾済みメンターで品質を守りつつ経験が生まれる／H5 ネットワーク機会が少ない人への紹介が学習機会の公平性を改善する／H6 既存資産の再利用が重複作業を減らす。**小規模・90 日の PoV で、離職減少などの因果効果を断定しない。**

現時点で**実測値は存在しない**。画面・文書の数値はすべて合成または仮説。

### 11.1 Executive Overview（TSTE-008 Slice C。実装済み・`/tste/overview`）

| ID | 要件 | 状態 |
|---|---|---|
| FR-KPI-1 | 指標を **試算（最新の案から計算）／記録（この環境の操作から数えた値）／未計測** の 3 つに分けて表示する。区別は文言と記号で示し、色だけに頼らない | ✅ |
| FR-KPI-2 | **測っていない指標は、数値を持たない。** API の応答でも値は空（null）で、モデルが数値の付与を拒否する。画面は「未計測」と表示する。**0 と未計測を区別する**（実際に 0 件だった件数だけが 0） | ✅ |
| FR-KPI-3 | 試算は最新の run の案だけから、記録は決裁・支援依頼の記録だけから求める。時間・割合には母数（n）を併記する。案ごとに異なる値は、最小〜最大の範囲で示す | ✅ |
| FR-KPI-4 | 集計だけを返す。**個人名・仮名 ID・Role・資産名・自由記述を含まない。** 閲覧は `pl` / `staffing` / `tno_hr`（`view_kpi`）。閲覧と拒否は監査に残す | ✅ |
| FR-KPI-5 | 未計測の指標（配置調整にかかる時間、認識ズレによる手戻り、立ち上がり期間、本人の納得度、「判断に役立った」の比率、実現した財務効果）に、測るために必要なことを併記する | ✅ |
| FR-KPI-6 | 「業務上の成果・実績ではない」ことを画面に明記する。配置の確定・変更の操作は置かない | ✅ |

指標の定義（母数は画面に表示）:

| 種別 | 指標 | 定義 |
|---|---|---|
| 試算 | 提案できた案の数、カバーした目的の数 | 最新の run の案の数と、案が対象にした目的の種類数 |
| 試算 | 検証済みスキル充足率、確認待ち・承認待ちの項目数 | 最新の run の案ごとの値の最小〜最大 |
| 試算 | 必須 Role が埋まらない案の数 | 必須条件に違反する案は出さないため、通常は 0 |
| 記録 | 決裁までの時間 | 案の生成から、その案への最初の決裁の記録まで。案ごとの値の中央値 |
| 記録 | 決裁の記録数 | 記録された決裁の数（利用の多さであって、成果ではない） |
| 記録 | 支援依頼の承諾率、回答までの時間 | 回答済みの依頼のみ。回答までの時間は中央値 |

限界: 値は**架空データとデモ環境の操作から求めたもの**で、基準値・目標値・推移・財務効果の算定は無い。母数が小さい間は傾向として読めない。データセット単位で、データセットをまたいだ合計は出さない。Outcome の入力と ROI の算定（FR-058/059）は未着手。

---

## 12. 承認ゲートと責任

| ゲート | 条件 |
|---|---|
| G0 | 現行実装の棚卸し、Source of Truth・権限・既存機能への影響が説明できる（`01_fit_gap_matrix.md`） |
| G1 | 合成データのみの追加設計、プライバシー、ADR、回帰計画の承認 |
| G2 | 合成 MVP で Critical Guardrail 違反 0 件、既存機能の回帰が合格 |
| G3 | 実案件 Pilot は、T&O・HR・Privacy・Legal・Security・Data Owner の正式承認後のみ |
| G4 | 再現性・財務計算・運用責任を確認後、部門横展開を判断 |

責任者（T&O Sponsor、PoV Lead、Network Compass Owner、TSTE Owner、HRBP、Privacy / Legal / Security、Finance）は**未任命・未確定**（OQ-02）。

---

## 13. 既知の制約・未決事項

### 13.1 現在の実装上の制約

| 項目 | 内容 |
|---|---|
| 認証 | `demo`: ヘッダー自己申告のデモ用（本番以外のみ。無指定は `pl`）。`oidc`: 署名検証は差し込み式で未同梱、偽の IdP でだけ検証。**本番は、`oidc` と署名検証部品が揃わない限り常に閉じている**（DR-06、ADR-016） |
| 回帰ベースライン（2026-11-24 に再測定した分） | 全部通る（DR-07）: API テスト 1382 件、Web テスト 347 件、`tsc`・`next build`・ruff（検査と整形）・mypy・eslint ともに指摘なし。2026-11-16 の既存の失敗（Network 画面テスト 6 件、`providers.tsx` の型エラー、`tests/api` の 401、ruff 31 件・mypy 1 件・eslint 5 件）は、2026-11-24 に解消した。原因は、テストが画面・設定の変更に追いついていなかったこと（API テストの既定ペルソナ、`/api/people/me` のモック、ドロワーの文言）と、整形・型の積み残し。ハイドレーション調査用の `NC-DEBUG` と `/api/nc-ping` は撤去した。環境依存: `.env.local` の既定ペルソナは `A001`（accenture ファミリー）で、API テストの `P001`（demo）とは別。PostgreSQL の結合テスト 8 件は `POSTGRES_TEST_URL` が無いためスキップ |
| バージョン管理 | git 管理下（2026-11-16 のベースライン以降。`git log` を参照） |
| ストレージ | 作業環境のディスク空きが不足することがある。**空きがない状態で文書を更新すると、内容が失われる恐れがある**（実際に 1 回、この文書が空になり、復元した）。重要ファイルの更新は、書き込み後に置き換える方式にする（DR-10） |
| 画面確認 | デスクトップ幅の主要操作は実ブラウザで確認済み。スマホ幅・キーボード・スクリーンリーダーは未確認（DR-09） |
| 送信済み依頼 | 「送信済みの支援依頼」は送信した run に紐づく。画面を開き直すと新しい run になり、パネルは空になる（承諾済みの支援は案の支援計画には反映される） |
| 認証情報 | 新しい DB では `/api/people/me` が 401 を返す（ペルソナ未登録。TSTE 以外の既存機能） |
| マイグレーション | `alembic upgrade head` では、`person_skills.is_public` 列の不足により、Network Compass のデモデータを投入できない（TSTE 以外の既存の食い違い。TSTE の表は 0010 まで往復で動作を確認済み） |
| 探索 | 失敗（候補ゼロ）の場合は S4〜S6 も出さない。支援の最小工数は暫定値（OQ-06） |
| 探索範囲 | PoV 規模に限定。全体最適・厳密な Pareto 最適性は主張しない |
| 副担当 | 副担当本人の合意を取る導線と、決裁の確認枠は未実装（合意が取れるまでは案にすぎない） |
| Executive Overview | デモ環境の記録と架空データの試算のみ。基準値・目標値・推移・ROI の算定は無い（FR-KPI） |
| Project Studio | Role Card の編集まで。案件の登録・更新、Role の新規追加・取り込み、Evidence の更新は未実装 |

### 13.2 未決事項（Open Questions）

| ID | 内容 |
|---|---|
| OQ-01 | 既存の Staffing / Talent 機能・既存社内ソリューションとの重複 |
| OQ-02 | T&O スポンサー・PoV オーナー・Staffing 決裁者（RACI） |
| OQ-03 | 利用可能なデータと法的根拠・目的 |
| OQ-04 | 共通 5 軸スキルマスタと公式 Skills の対応（Capability Graph の辞書の正本にも関わる。DR-13） |
| OQ-05 | Network / Growth Compass の API・権限 |
| OQ-06 | Hard 制約の正本・例外ルール、Stretch 支援の最低工数 |
| OQ-07 | 目的の重みと既定の選び方 |
| OQ-08 | 本人公開情報の範囲 |
| OQ-09 | KPI のベースラインと財務価値の算定 |
| OQ-10 | PoV 終了後に実案件配置へ使うか（Go / Pivot / Stop） |
| DR-06〜10 | 認証、回帰ベースライン・git、Feature Flag の範囲、画面確認、ストレージ |
| HR-k | HR Impact の集計抑止の閾値 `k`、重大事象の正式窓口、本文保存の可否（Track A） |

---

## 14. 実装ロードマップ

| 順 | 内容 | 状態 | 前提 |
|---|---|---|---|
| 1 | TSTE-001〜007（ドメイン・制約・生成・画面・再計算・決裁・本人向け） | ✅ | — |
| 2 | ADR-013 Slice 1: S6・Feature Flag | 🚩 完了 | — |
| 3 | ADR-013 Slice 2: What-if 4 種・`keep_team_fixed` | ✅ | — |
| 4 | ADR-013 Slice 3: AssetRef・`ASSET_NOT_PERMITTED`・Asset 関連 What-if | 🚩 完了 | — |
| 5 | ADR-013 Slice 4: S4・S5 | 🚩 完了 | — |
| 6 | Project & Role: Role Card の編集（FR-RC） | ✅ | — |
| 7 | ロール別のタブ表示と入口 | ✅ | — |
| 8 | TSTE-008: 受入テストの対応表、5 人デモ E1〜E5、KPI 枠（Capability Graph の AT-CG-01〜14 もここに載せる） | ✅ 完了（2026-11-17）。E2E は CI に未組込み | — |
| 8b | Capability Graph（ADR-015）Slice 1: 説明ビュー・読み取り専用の投影（S1〜S3）・`alias_of` 辞書 | 🚩 完了（2026-11-17） | — |
| 8c | Capability Graph Slice 2: S4〜S6・資産・介入・副担当のノード | 🚩 完了（2026-11-17） | — |
| 8d | Capability Graph Slice 3: 差分の重ね表示（CG-07。案の比較・再計画の前後） | 🚩 完了（2026-11-17） | — |
| 8e | Capability Graph Slice 3b: Project & Role の要求能力マップ（`/tste/projects`） | 🚩 完了（2026-11-17） | — |
| 8f | Capability Graph Slice 4: 補完の計画（CG-05） | 🚩 | **2026-11-27 に暫定で実装（Flag 配下）**。補完を作る提案は未決 |
| 8g | Capability Graph Slice 5: 本人向けの機会マップ（CG-06） | ⛔ | DR-06 認証と G1 承認の後 |
| 9 | 認証方針（DR-06）: 本番を閉じた（ADR-016 段階 0。完了）。DR-06a は推奨 A（OIDC + BFF）で進める（2026-11-18、ユーザー指示）。**段階 1〜3 は実装済み**（Cookie→Bearer、Origin 確認、ログアウト、ログイン〈認可コード＋PKCE〉とセッションの発行）。署名検証（PyJWT・JWKS）も実装済み。偽の IdP との通し検証は済み（2026-11-25）。ログインと本人（`person_id`）の結び付きの登録は、データ所有者がオフラインのコマンド（`python -m app.commands.tste_identity_links`）で行う案 A を暫定で実装済み（2026-11-25）。段階 4（実際の IdP）は未着手。Flag の範囲拡張（DR-08） | 🔨 段階 1〜3、署名検証、結び付きの登録コマンドが完了。IdP 未接続。更新トークン・アイドル失効・IdP 側の失効は無い | **Security の許可パッケージの確認、IdP の情報（製品・issuer・audience・JWKS の URL・認可と token の URL・クライアント ID・グループの claim 名）、DR-06b〜e の確定、DR-06c の残り（運用する人・鍵の保管・CSV の扱い・保存期間。DB の一意制約は 0013 で実装済み）** |
| 10 | Team Work Agreement（Track A の低リスク側） | 📋 | — |
| 11 | People Support（ADR-014） | 📋 | **G1 承認 + DR-06** |
| 12 | 実データ・Pilot | ⛔ | G3 |
| 13 | TCI（ADR-017）・DFI（ADR-018）。TSTE とは別の bounded context（本書の範囲外。登録のみ） | 📋 Proposed（承認ではない）。**DFI は S0〜S4 を Flag 配下で実装済み**（S0 は 2026-11-17、S1〜S4 は 2026-11-18。対応は `docs/testing/dfi-acceptance.md`）。TCI は未着手 | **DR-18〜29 の決定。DFI の S5（TCI からの導線）・TCI は指示待ち** |

---

## 付録 A. 用語

| 用語 | 意味 |
|---|---|
| TSTE | Talent Scenario & Team Design Engine。複数案の比較による意思決定支援 |
| Shadow Mode | 実配置・実システムを変えない運用 |
| Hard 制約 | 他の高評価で相殺できない必須条件 |
| Evidence | スキルの根拠（水準・出典・確認者・期限）。`unknown` は能力不足ではない |
| Work Context | 拠点・勤務形態・コアタイム・連絡手段など、仕事を達成する条件 |
| Stretch | 現在の水準を超える挑戦。レビュー・支援の確保が必須 |
| SupportOffer | 本人が申告した、支援できる領域と上限 |
| 介入（Intervention） | S6 で人員を変えずに見直す、仕事の進め方の変更 |
| 副担当（Backup） | S5 で、欠員時に引き継ぐ候補。平常時の稼働には数えない |
| AssetRef | 再利用できる既存資産（Agent・ナレッジ・IP・テンプレート）。人の資格の代わりにはならない |
| Capacity Freed | 浮いた時間。金銭的な効果とは別に表示する |

## 付録 B. 理由コード

| コード | 意味 |
|---|---|
| `INFEASIBLE_HARD_CONSTRAINT` | 必須資格・稼働・権限などの絶対条件を満たす組合せがない |
| `INSUFFICIENT_EVIDENCE` | 候補はいるが必須能力の証拠が不足・未確認 |
| `NO_CONSENTED_PREFERENCE` | 本人が希望を公開していない（中立案を作る。不利益なし） |
| `MENTOR_UNAVAILABLE` | Stretch・レビューに必要な支援者が確保できない |
| `NETWORK_ACCESS_DENIED` | Expert の支援が公開範囲外・撤回済み・期限切れ。S4 では、取り込める外部の支援・資産がない場合にも使う |
| `SOLVER_TIMEOUT` | 探索が時間内に完了していない（暫定案。最適性は保証しない） |
| `SUPPORT_ACCEPTANCE_PENDING` | Expert が支援依頼をまだ承諾していない（確定工数に数えない） |
| `NO_BASELINE_TEAM` | 人員を変えない案の基準となる現行チームがない |
| `ASSET_NOT_PERMITTED` | 再利用が許可されていない Asset がある（名称・内容・所有者は返さない） |

## 付録 C. 決裁・確認・介入の語彙

- 決裁の種別: `recommend` / `hold` / `reject` / `request_change`
- 確認枠: PL・Staffing・各メンバー（`member:<id>`）。応答は `confirm` / `decline`
- 介入の種類: `assign_reviewer` / `definition_of_done` / `decision_log` / `review_cadence` / `sync_window` / `mentor_review` / `approved_agent`（画面では「Agent による下書き支援」）/ `asset_reuse`
- 介入の状態: `proposed` / `pending_acceptance` / `pending_approval` / `confirmed`
- 期待される変化の方向: `improve` / `neutral` / `worsen` / `unknown`（`confidence` は常に `hypothesis`）
