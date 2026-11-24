# ADR-018: Decision Flow Intelligence（DFI）— 判断の要否・権限・待ち時間の作業を扱う別 bounded context

**Status:** **Proposed（未承認）** — 設計の提案。**S0〜S4 を、Feature Flag 配下で実装済み**（S0 は 2026-11-17、S1〜S4 は 2026-11-18。ユーザーの着手の指示による。**ADR の承認ではない**）。最新の対応は [dfi-acceptance.md](../../testing/dfi-acceptance.md)。S5（TCI からの導線）は未着手。実データでの利用は、承認と、`09_decision_required.md` の DR-18〜DR-29（DFI に関わる項目）の決定が前提
**Date:** 2026-11-17
**Relates to:** ADR-011（TSTE の隔離）、ADR-016（本人確認）、ADR-017（TCI）、HC-T4・T5・T7
**Source:** `Accenture_People_Reinvention_OS_DFI_Integration_Spec_v1.md`（DFI-REQ-001、提案 v1.0、2026-11-17。未承認・未実装）、`docs/people-reinvention/01_fit_gap_matrix.md` §9

## Context

提案書は、「誰が・何を・どの権限で・いつ判断するか」を明確にし、判断待ちの間も安全な範囲で仕事を進められるようにする機能（DFI）を求める。判断要否の分類（L1〜L4）、Decision Brief、委任とエスカレーション、継続できる作業の提示、承認工程の集約分析を含む。AI は権限を決めず、人が判断する。無回答を承認とみなさない。

現行コードとの差:

1. **DFI に関するコード・文書は無い。** `/api/v1/dfi`・`/dfi` と衝突するルートも無い。
2. **名前が衝突する。** `app/tste/domain/decision.py` に `DecisionRequest`（決裁を記録する入力）、`DecisionRecord`、`ConfirmationRecord` がある。DFI の `DecisionRequest`（判断の依頼）・`DecisionEvent` と別の意味で、画面の用語「決裁」とも紛らわしい。
3. **状態の語が食い違う。** TSTE は、記録が配置を変えないことを示すため `agreed_on_record` を使い、「承認」を避けてきた。提案書の `APPROVED_IN_SHADOW` は、その方針に合わない（提案書自身も「承認と誤解させない」ことを求めている）。
4. **再利用できる素材はある。** 案件・Task・依存関係は `Task.dependency_ids`・`reviewer_role_id`、合成の時計は各データセットの `as_of`、再現性は `snapshot_hash`・規則の版、監査は構造化コードのみの `AuditEvent`、ルート・Flag の方式は ADR-015。
5. **不足するものがある。** 継続できる作業（`safe_preparation` など）の判定には、Task に「作業の種類」が要るが、現行の `Task` には無い。推測では判定できない。
6. **TSTE との関係の矛盾。** 提案書は「TSTE と直接連携しない」としつつ、Project・Task の正本を Project/Work Compass とする。この環境にその正本は無く、合成データは TSTE のデータセットにしか無い。
7. **本人確認が自己申告のまま**（DR-06、ADR-016）。代理決裁の可否は「誰が誰の受任者か」の検証に依存する。

## 満たすべき条件

1. **AI は権限を決めない。** ポリシーを参照した分類の**候補・根拠・不明点**を出し、指定された人間が確認する。
2. **無回答・期限超過は承認ではない。** 期限を過ぎても承認状態にならない。
3. **Fail Closed。** ポリシー未登録・競合・権限者不明・依存関係不明は、L1・安全として扱わない。
4. 委任は、事前の正式な登録・対象・期間・許可レベルが揃うときだけ有効。撤回後・期限後は使えない。
5. **Shadow Mode。** 正式な承認・契約・予算・人事・Staffing への書込みも通知（メール・Teams）も無い。TSTE の Human Decision Gate を代行しない。
6. 個人別の応答速度・順位・態度の指標を作らない。分析は工程単位の集約で、少数のセルは出さない。
7. 同じ入力・ポリシー版なら、分類・理由・表示順が一致する（決定論）。LLM は使わない。

## Decision（提案）

### 1. 配置と名前

- パッケージは `app/dfi/`（API: `/api/v1/dfi`、画面: `/dfi`）。Flag は **`NETWORK_COMPASS_DFI`**（既定 無効。分析と TCI からの導線は別 Flag）。import は全体の許可表で検査する（DR-19）。
- コード上の名前は TSTE と重ねない（例: `JudgmentRequest`・`JudgmentReview`・`JudgmentEvent`）。画面の用語は、TSTE の「決裁」に対して DFI は「**判断依頼**」とする（DR-26）。

### 2. 状態

`draft → pending_review → needs_information / delegated_pending / escalation_requested → agreed_on_record / declined_on_record`、取下げ（`withdrawn`）・取消し（`cancelled`）。

- **「承認」の語は使わない。** `agreed_on_record`（記録上の合意）は TSTE と同じ語彙で、システムに反映されない。
- **`overdue` は保存する状態にしない。** 期限と合成時計から**算出して表示**する（時間で動く処理が要らず、決定論的）。`escalation_requested` は人またはポリシーの操作の記録で、承認ではない。
- 重要な条件が変わったら**新しい版（revision）**にする。旧版の判断は新版に引き継がない。
- 状態遷移は、許可表・版・冪等キーを満たしたときだけ成功する。

### 3. 分類（L1〜L4）

- 入力: 許可済みの案件・Task・判断の種類・範囲・リスク・ポリシー版。人物の等級・親密度・人気・属性は使わない。
- 手順: 認可 → 判断の種類とポリシー版の照合（未登録・競合は `needs_policy_review`、L1 にしない）→ 強制的に厳しくする条件（契約・予算・個人情報・セキュリティ）→ 候補のレベルと根拠ルールの表示 → 権限者の確認。
- L1〜L4 と規則は**合成ポリシー**であり、Accenture の正式な権限体系ではない。L4 は公式の承認手続きへの案内にとどまる。

### 4. 継続できる作業（read-only）

- 分類: `safe_independent`・`safe_preparation`・`review_possible`・`blocked_waiting_decision`・`unknown_dependency`。
- **作業の種類は PL が明示する属性**として持ち、**未設定は `unknown_dependency`（ブロック）**にする（DR-27）。推測で安全と判定しない。
- 判断待ちに依存する作業・L4 相当・依存不明は、いかなる場合も安全にしない。自動実行はしない。

### 5. 委任とエスカレーション

- 委任: 委任者・受任者・対象・許可レベル・開始・終了・撤回・根拠。上位であること、同僚であることだけでは成立しない。
- エスカレーション先は、ポリシーに登録されたものだけ。**推測した人には通知しない。** 登録が無ければ保留。通知はアプリ内のみ。

### 6. TSTE・TCI との関係

- TSTE: **実行時の読み取りも書込みもしない。** Task・依存関係は DFI 自身の合成データに持ち、TSTE のデモと識別子が揃うことを**テストだけで**確認する（DR-23 と同じ考え方）。TSTE の決裁画面・確認枠に触れない。
- TCI: 許可済みの資料への参照リンク・出典のみ（別 Flag、後の Slice）。TCI の閲覧・クリックの履歴を、権限者の選択や評価に使わない。
- Network・People Support のデータは取り込まない。

### 7. 段階

| Slice | 内容 | 前提 |
|---|---|---|
| 0 | 本 ADR の承認、DR の決定、Fit-Gap §9、受入テスト対応表への AT-DFI の登録 | 本 ADR |
| S0 | 合成フィクスチャ、判断の種類の静的ポリシー、状態遷移の許可表、分類（純ドメイン）。**認証・個人データに依存しない** | Slice 0 |
| S1 | 判断依頼・Brief・Inbox・監査、人間の記録上のレビュー（API・画面、Flag 配下） | S0。**画面の権限は ADR-016 の段階 1 以降** |
| S2 | 委任・期限・エスカレーション | S1、DR-06 の方針 |
| S3 | 継続できる作業（read-only） | S0、DR-27 |
| S4 | 工程単位の集約分析（少数セル抑止） | DR-29 の閾値 |
| S5 | TCI からの導線 | ADR-017 の Slice 1 |
| HOLD | 実データ、M365・Teams・Outlook、LLM、公式承認システムへの書込み | 別 ADR・承認・SSO |

## 受入テスト

AT-DFI-01〜32 は `docs/testing/` の対応表に載せ、実在検査の対象にする。読み替え:

- AT-DFI-21（Flag OFF で差分 0）: 既存の Flag の検査と同種。
- AT-DFI-28・29（外部書込み・TSTE の代行が無い）: ルートの許可リストと import の許可表で、**存在しないことを**検査する。
- AT-DFI-05（無回答 ≠ 承認）: `overdue` が算出であり、状態を変えないことを、時計を進めて確認する。
- AT-DFI-12〜14: 作業の種類が未設定のとき、ブロックされることを含む。

## Consequences

- 「上司の反応待ちで止まる」を、権限・判断材料・依存関係の設計で扱える。純ドメイン（S0）は、認証や個人データなしに、現行の決定論の流儀で作れる。
- 画面と API の権限は、ADR-016 が整うまで合成・デモ限定。実在の人の代理決裁は扱わない。
- TSTE の「決裁」と DFI の「判断依頼」が、利用者に混同されない用語設計が要る。
- DFI の判断記録が「承認」に見えないよう、語・表示・Export のすべてで保つ必要がある（Critical Stop 条件）。

## 実装状況（S1〜S4、2026-11-18）

S0 のあとに、API（`app/api/routes/dfi.py`。判断依頼の作成・提出・取下げ・取消・再申請・情報依頼・合意の記録・辞退の記録・エスカレーション、履歴、監査、作業、出典、分析）、DB 3 表（移行 0011）、画面 `/dfi`、委任（合成の台帳）、継続できる作業（読み取りのみ）、集約分析を実装した。Flag は `NETWORK_COMPASS_DFI`（API と Web の両方、既定 無効）と、分析の `NETWORK_COMPASS_DFI_ANALYTICS`（既定 無効）。少数セルの閾値 `NETWORK_COMPASS_DFI_MIN_CELL` は未設定が既定（DR-29(a)）。受入テストの対応・変異の検出数・限界（同時実行の排他制御は未実装など）は [dfi-acceptance.md](../../testing/dfi-acceptance.md)。認証は ADR-016 の差し込み口を使う（`NETWORK_COMPASS_DFI_AUTH`。`demo` は本番以外のみ）。

以下は S0 の時点の記録（その時点で「無い」とあるものは、上のとおり S1〜S4 で実装した）。

## 実装状況（S0、2026-11-17）

実装した範囲: `app/dfi/domain/`（`base`・`enums`・`policy`・`request`・`flow`・`fixtures`）。API・画面・DB・Feature Flag・監査の保存は無い（S1 以降）。受入テストの対応は [dfi-acceptance.md](../../testing/dfi-acceptance.md)。

S0 での判断（本文からの差分）:

- **DR-26 は推奨どおりに実装した（暫定）。** 状態は `agreed_on_record` / `declined_on_record` で「承認」の語を使わない。`overdue` は保存せず、期限と時計から算出する（`is_overdue`）。コード上の名前は `JudgmentRequest` などで、TSTE の `DecisionRequest` と重ねない。DR-26 が別の決定になった場合は、名前と語を直す。
- **DR-19 は、context 単位の境界テストで先行した**（`tests/dfi/test_boundary.py`。標準ライブラリ・pydantic・`app.dfi` だけを許可）。TSTE への import は禁止で、逆向きは TSTE 側の許可リストが既に禁じている。全体の許可表も `tests/test_context_boundaries.py` で検査する（2026-11-18）: TSTE・DFI・TCI（予約）・ネットワーク側の相互参照、各 context のアダプタ（API ルート・永続化）が他の context を参照しないこと、合成ルート（`main.py`・`api/router.py`）はアダプタまでしか参照しないこと。DR-19 の決定そのものは未決のまま、推奨 (a) に沿った先行実装。
- **審査者の資格はポリシーの担当ロールで決める。** 申請者は自分の申請を審査できない。エスカレーション先のロールは、エスカレーション後だけ記録できる。ポリシー未登録・競合・L4（正式承認）は、誰も記録できない（`needs_policy_review`・`security_or_contract_gate`）。
- **「承認」の語を使えない検査を入れた**（禁止トークンに `approved`・`approval`・`approve`・`score`・`speed` など）。
- **イベントは構造化した値だけ**を持つ。質問文・理由の本文は保存しない（理由は必須だが、画面に出す S1 で別に扱う）。
- **日付は UTC で決める。** 時計はタイムゾーン付きでなければ拒否する。
- **S0 の時点の未実装:** 委任（S2）、継続できる作業（S3。DR-27）、集約分析（S4。DR-29）は、のちに実装した。TCI からの導線（S5）は未着手。冪等キーと版による楽観制御は S1 の予定だった（同時実行の排他制御は、現在も未実装）。

## Alternatives considered

- **TSTE の決裁（`DecisionRecord`）を拡張して判断依頼を扱う。** TSTE の目的（配置案の人間の決裁）と混ざり、HC-T5 の境界が曖昧になる。見送り。
- **`overdue` を保存する状態にする。** 時間で動く処理が必要になり、再現性が下がる。算出にする。
- **作業の安全性を、タスクの属性から推定する。** 安全の誤判定は Critical Stop 条件。明示属性のみ。
- **LLM で Brief を作成する。** 別 ADR・引用・誤生成の評価が前提。HOLD。

## Reconsider when

- 権限ルール・委任の正本（OQ-DFI-01・02）が決まったとき。
- 正式な承認システム・M365 との関係（OQ-DFI-03・09）が決まったとき。
- 分析の最低集約数（OQ-DFI-07）が Privacy から示されたとき。

## 決める項目（`09_decision_required.md` D-6）

DR-18（取り込み方針）、DR-19（import の許可表）、DR-20（共通の不変条件）、DR-21（認証の範囲）、DR-23（データの出どころ）、DR-26（状態の語・用語）、DR-27（作業の種類の属性）、DR-28（着手の順序）、DR-29（少数セルの閾値）
