# ADR-017: Team Context Intelligence（TCI）— 仕事の文脈を、許可された範囲で届ける別 bounded context

**Status:** **Proposed（未承認）** — 設計の提案。**Slice 1 は 2026-11-27 に、ユーザーの指示で、推奨の決定（DR-19・22・23・24・25）を暫定で適用して実装した（承認ではない）。** 承認と、`09_decision_required.md` の DR-18〜DR-29（TCI に関わる項目）の決定が、引き続き前提
**Date:** 2026-11-17
**Relates to:** ADR-011（TSTE の隔離）、ADR-013（AssetRef）、ADR-015（Capability Graph）、ADR-016（本人確認）、ADR-018（DFI）、HC-R1〜R4、HC-T1〜T7
**Source:** `Accenture_People_Reinvention_OS_TCI_Implementation_Spec_v1.md`（TCI-REQ-001、提案 v1.0、2026-11-17。未承認・未実装）、`docs/people-reinvention/01_fit_gap_matrix.md` §8

## Context

提案書は、社員が「いまの仕事に必要な人・経験・案件文脈・既存資産・相談先」を、許可された範囲で、理由と出典つきで見つけられるようにする機能（TCI）を求める。TSTE が「組織が人を活かす」比較であるのに対し、TCI は「人が組織の力を活かす」ための入口である。人物の順位・相性・親密度は作らない。

現行コードとの差（提案書の記述が古い箇所を含む）:

1. **TCI に関するコード・文書は無い。** `/api/v1/tci`、`/tci` と衝突するルートも無い。
2. **S1〜S6 は実装済み**（S4〜S6 は `NETWORK_COMPASS_TSTE_V3_SCENARIOS` 配下）。提案書の AT-TCI-23（S4/S5 未実装）は成り立たない。git 管理も始まっている。
3. **再利用できる素材はある。** 案件・Role・Task は `ProjectOverview`、再利用できる資産は `AssetRef`（`reuse_rights`・`availability()`・`is_visible()`）、推薦理由は `reason_codes.py` の「コード＋文言＋出典」の形式、スキルの照合は `SKILL_MAP_V1`、再現性は `snapshot_hash` と版の記録。
4. **流用してはいけないものがある。** 既存の `/people/search` は「現在の本人を基点にした関係情報つき」の検索で、TCI の人物導線に使えない（HC-R1・R4）。`/me/network-ramp` も関係プロフィールに基づく新規参画者向けの推薦で、名前が TCI の Onboarding Brief と近いが、**別物**である。
5. **案件の参加者の出どころが無い。** TSTE の決裁（`agreed_on_record`）を参加の根拠にすると、記録が「配置確定」に見える（HC-T5 に反する）。
6. **本人確認が自己申告のまま**（DR-06、ADR-016）。TCI の権限は案件の所属・公開目的・出典の ACL で決まり、静的なロールだけでは足りない。

## 満たすべき条件

1. TSTE とは**別の bounded context**。TSTE に TCI の結果を入力しない。TCI の閲覧・クリック・推薦の履歴を、評価・配置・TSTE に流さない。
2. 私的な関係データ（関係の強さ・接点・紹介経路・私的 Second Brain）は読まない。人物の点数・順位・相性・人気を作らない。
3. 決定論的（同じ入力・出典の版・規則の版なら、推薦と理由が一致）。LLM・GraphDB・外部接続は使わない。
4. 認可は投影の前にサーバーで行う。権限のない対象の存在・名称・件数を推測できる応答をしない。
5. 出典・更新日・理由が無い推薦は出さない。「見つけた」ことは「再利用が承認された」ことではない。
6. 合成データ・Shadow Mode のラベルを常時表示する。Feature Flag は既定 無効で、無効時は既存に差分 0。

## Decision（提案）

### 1. 配置

- パッケージは `app/tci/`（API: `/api/v1/tci`、画面: `/tci`）。**Network の `/network` 配下には置かない**（Network の私的グラフの画面と混ざるため）。
- Flag は既存の規約に合わせ **`NETWORK_COMPASS_TCI`**（既定 無効。提案書の `TCI_ENABLED` から変更）。API はルートを登録するかで、Web は `/api/tste/features` と同じ方式で、両方に設定する。
- **import の許可表を全体で検査する**（DR-19）。`app/tste`・`app/tci`・`app/dfi`・Network の相互参照は、許可表に載せたものだけを許す。現行の `test_boundary.py` は `app/tste` だけを守っているため、一般化する。

### 2. 入力は独立した合成データ

- 案件・Role・Task・資料のメタデータ・参加者は、**TCI 自身の合成データ**から取る（DR-23）。TSTE のデータセットとは、**識別子の整合を検査するテスト**だけでつなぐ（デモが揃うように）。実行時の読み取りはしない。
- 使わないもの: TSTE の決裁・`SharedPreference`・`SupportOffer`・`CapabilityEvidence` の個人別内容、Network の関係データ。
- 資産は `AssetRef` の形（`reuse_rights`・`valid_until`・目的）を踏襲する。ただし TSTE の目的 `scenario_comparison` を流用せず、TCI 用の目的を別に持つ。

### 3. 資産の見せ方は閲覧者別（DR-22）

- TSTE（PL・Staffing）: DR-15 のとおり、件数と匿名参照のみ（変更しない）。
- **TCI（メンバー向け）: 名称・存在・所有者・件数のいずれも出さない。** 提案書の FR-003・AT-TCI-15 のとおり。
- 同じ資産が、閲覧者によって見え方が違う。規則は閲覧者の種類ごとに ADR に書き、テストで固定する。

### 4. 最初の範囲（DR-24）

認証と個人の公開情報に依存しない部分から始める。

| Slice | 内容 | 前提 |
|---|---|---|
| 0 | 本 ADR の承認、DR の決定、Fit-Gap §8、受入テスト対応表への AT-TCI の登録 | 本 ADR |
| 1 | 合成フィクスチャ、案件の概要（Catch-up）、担当 Role と責任、推薦理由（コード＋出典）、権限内の資産。決定論・出典・Flag・存在秘匿 | Slice 0。**実装済み（2026-11-27。暫定）** |
| 2 | フィードバック（役に立った・不要・誤情報）、通知設定（アプリ内のみ）。**フィードバックは人物評価・TSTE に使わない** | Slice 1 |
| 3 | 本人が公開した職務プロフィール（目的 × 対象 × 期限 × 撤回）と、Team Member Brief の人物欄、専門家の受付 | **DR-06 認証の決定、G1 承認** |
| — | 日次・週次のまとめ、イベント時の推薦、定型質問（Ask） | イベントの源が無いため後回し |
| HOLD | 社内文書検索、Teams・Outlook、LLM、People Support の窓口導線 | 別 ADR・承認 |

### 5. 推薦理由

`TEAM_ROLE_OWNER`・`REVIEW_RESPONSIBILITY`・`TASK_SKILL_RELEVANCE`・`PROJECT_ONBOARDING`・`KNOWLEDGE_REUSE`・`DOCUMENT_UPDATED` などの定型コードに、文言と出典（`source_ref`・版・更新日）を付ける。出典が失効したら推薦しない。TSTE の理由コードとは名前空間を分ける。

## 受入テスト

提案書の AT-TCI-01〜30 は、`docs/testing/` の受入テスト対応表に載せ、実在検査の対象にする。読み替え:

- AT-TCI-21・22・27（既存への差分 0、Flag）: 既存の `test_the_flag_changes_nothing_else_about_a_run` と同種の検査。
- AT-TCI-23（S4/S5 未実装）: **成り立たない**。「TCI が TSTE の案の実行可否を表示しない」に読み替える。
- AT-TCI-24（デモ認証を実データで拒否）: ADR-016 の段階 0・1 で満たす。
- AT-TCI-04〜07（私的関係・People Support の拒否）: 禁止トークンの検査と境界の許可表で満たす。

## Consequences

- 仕事の文脈を、人物評価に触れずに届ける道ができる。既存の素材（Role Card・AssetRef・理由コード）の再利用が多く、新規は少ない。
- 実装前に、import の許可表の一般化と、閲覧者別の秘匿規則が要る。
- 人物の公開プロフィールは、認証と目的別の許諾が決まるまで作れない（Slice 3）。
- Network の既存機能（人物検索・Ramp）と見た目が近い。画面と文書で名称を分け、混ぜない。

## Alternatives considered

- **Network Compass の中に置く。** 私的グラフの UI と混ざり、HC-R4 の線引きが曖昧になる。見送り。
- **既存の人物検索を人物導線に流用する。** 本人起点の関係情報を含むため不可。
- **TSTE の Capability Graph に統合する。** TSTE の判断を説明する投影と、社員が自分で使う情報の入口は目的が違う。デザインの共通化のみ検討。
- **LLM で Catch-up を要約する。** 別 ADR・引用・誤推奨の評価が前提。HOLD。

## Reconsider when

- DR-06 の方式と、案件所属の判定方法が決まったとき（Slice 3 の前提）。
- 社内の正式な職務プロフィール・資料の情報源（OQ-TCI-04）が決まったとき。
- Privacy / Legal から、公開目的・保存期間・フィードバックの扱いの指示が出たとき。

## 決める項目（`09_decision_required.md` D-6）

DR-18（取り込み方針）、DR-19（import の許可表）、DR-20（共通の不変条件）、DR-21（認証の範囲）、DR-22（閲覧者別の秘匿）、DR-23（参加者の出どころ）、DR-24（最初の範囲）、DR-25（ルート・Flag）、DR-28（着手の順序）

## 実装状況（Slice 1、2026-11-27。暫定）

実装した範囲: 案件の Catch-up（五つのブロック）、あなたの担当 Role と責任、推薦理由（コード＋出典）、権限内の資産、理由の説明。**読み取りだけ**で、書き込み・通知・ほかのシステムへの送信は無い。対応表は [tci-acceptance.md](../../testing/tci-acceptance.md)。

- **配置:** `app/tci/{domain,application}`、`app/api/routes/tci.py`、`app/infrastructure/persistence/tci.py`、移行 `20261127_0014`（`tci_audit_events` の 1 表）、画面 `/tci`（`apps/web/features/tci/`）。TSTE にも DFI にも変更は無い（`main.py`・`settings.py` の Flag の分岐と、本人確認の文脈名 `tci` の追加だけ）。
- **Flag と認証:** `NETWORK_COMPASS_TCI`（既定 無効。API と Web の両方）、`NETWORK_COMPASS_TCI_AUTH`（`demo` / `oidc`。本番は `demo` 不可、未設定なら拒否）、`NETWORK_COMPASS_TCI_ROLE_MAP`。ロールは `member`（自分の案件の文脈）と `admin`（監査だけ）。`oidc` では、案件の参加者の表に載っていないため、何も見えない（DR-21 まで閉じた側に倒れる）。
- **DR-19:** import の許可表は `tests/test_context_boundaries.py` で全体に広げた（TCI を含む）。TCI の中は、標準ライブラリ・pydantic・`app.tci` だけ。
- **DR-22:** メンバー向けは、再利用が承認され、目的・期限・出典が揃った資産だけを出す。承認前・期限切れ・目的なし・権利不明・出典の取消し・別案件の資産は、名称・存在・件数・所有者のどれも出ない。所有者の項目は、モデルに無い。
- **DR-23:** 案件・Role・Task・資料・参加者は、TCI 自身の合成データ。TSTE のデータとは、識別子の整合を検査するテストだけでつなぐ。
- **存在の秘匿:** 参加していない案件・存在しない案件・知らない人・他人の推薦 ID は、すべて同じ 404（コード・文言が同一）。
- **推薦:** 人ではなく、**資料**を、その人の担当（タスク・必要なスキル）と照らして出す。理由は `KNOWLEDGE_REUSE`・`TASK_SKILL_RELEVANCE`・`PROJECT_ONBOARDING`（参画から 30 日以内の人に、有効な必読資料）。順序は、担当の並び → 識別子で固定し、点数・順位・人気を持たない。表示は 5 件まで。推薦の ID は、同じ人・対象・方針の版なら同じ。
- **出典:** 出典のない文は出さない。出典が取消し・期限切れ・別案件なら、その文も推薦も、次の表示から消える（保存した写しを持たない）。空になったブロックは「情報未確認」と表示する。
- **監査:** 誰が・何を・許可されたか・対象の ID だけ。見せた内容は残さない。許可されなかった操作も残る。
- **まだ無いもの:** 本人が公開する職務プロフィール・Team Member Brief・専門家の受付（Slice 3。DR-06 の後）、フィードバック・通知設定（Slice 2）、まとめ・イベント・定型質問。実際の資料・権限との接続。
- **検査:** バックエンド 146 件（変異 19 種がすべて検出される）、画面 37 件（`tci-workspace.test.tsx`・`tci-proxy.test.ts`）。Edge で、メンバーの切替、理由の開閉、他案件が見えないこと、390px 幅を確認した。
