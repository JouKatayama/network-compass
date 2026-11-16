# ADR-014: People Support を TSTE・Network から隔離した別 bounded context にする（Track A）

**Status:** Accepted — 設計方針のみ（2026-11-16 ユーザー承認）。**実装は Privacy / Security / Legal / HR の G1 承認と、認証方式（DR-06）の決定まで着手しない**
**Date:** 2026-11-16
**Relates to:** ADR-003（モジュラーモノリス）、ADR-011（TSTE の隔離）、`docs/architecture/privacy-security.md`
**Source:** `Accenture_People_Reinvention_OS_Claude_Code_Integration_v3.0.md` §4.2、§5.4、§6.1、§6.5、§7.2、PROS-FR-008/009/011/012/027/028、PROS-AT-05/06/20/21/22/26/27、`docs/people-reinvention/01_fit_gap_matrix.md`、`09_decision_required.md`（DR-03/05/06）

## Context

v3.0 は、People Support（支援申請 → 紹介 → 承諾 → 実施 → Follow-up → 本人の解決確認 → 安全な集計）を、配置判断と**完全に分けた閉ループ**として求める。リポジトリには該当する機能が無い（`app/` 全体の grep で Support Case・Follow-up・HR Impact の該当なし）。

守るべき点は次の 4 つ。

1. **相談の本文・利用の有無・ケースの存在を、PL / Staffing / TSTE / Network に渡さない**（PROS-FR-011、AT-05/06/26/27）。
2. **処理が終わったこと（事務完了）と、本人が解決したと確認したこと**を同一視しない（AT-21）。
3. **重大事象（ハラスメント・安全・法令・労務）は AI が判断せず、正式窓口へ案内する**（AT-20）。
4. **集計は個人を再識別できない形にする**（AT-22）。

制約として、現行の TSTE の認証は**ヘッダー自己申告**（DR-06）で、実在の相談を扱える水準ではない。したがって本 ADR は**合成データのみ**を前提とし、認証が確立するまで実データを入れる設計にしない。

## Decision

### 1. 別 bounded context `app/support/`（TSTE の外）

- Backend: `services/api/app/support/`（`domain` / `application` を内包）。Frontend: `apps/web/app/support/`、`features/support/`。
- 名称は **`SupportCase`**。TSTE の `SupportRequest`（Expert への工数依頼）とは別物とする（DR-03）。
- 隔離は import 境界で強制する。`app.support` は `app.tste`・`app.application.recommendations`・Network / Graph projection を import しない。逆も同様。`test_boundary.py` と同形式の許可リストテストを追加する。
- **TSTE・Network へ流れる経路を作らない（ゼロ本）。** v3.0 は「承諾済み支援可用性など最小限」を渡す余地を残すが、ADR-011 により TSTE が使う支援者は本人が申告した `SupportOffer` のみ。支援者を探すときも、Support 側の情報を TSTE に渡さない。

### 2. まず「本文を保存しない」最小版（MVP-lite）から始める

- Phase 1 は**自由記述・相談本文を一切保存しない**。保存するのは、固定リストから**本人が選んだ**カテゴリ、希望チャネル、状態、担当（仮名）、承諾・辞退、期限、本人の解決確認のみ。内容のやり取りは正式窓口で行う。
- 本文保存（v3.0 の `ConfidentialCase.encrypted_content_ref`）は、Security / Privacy / Legal の承認と暗号化・鍵管理・保存期間の決定が揃うまで**実装しない**（Open）。
- 自由記述の欄が無いので、AI が内容を読む余地もなく、カテゴリの自動判定もしない（本人または人の担当が選ぶ）。

### 3. 状態機械（テーブル駆動・不正遷移は拒否）

```
DRAFT -> SUBMITTED -> TRIAGING -> REFERRAL_PENDING
REFERRAL_PENDING -> ACCEPTED -> IN_PROGRESS -> FOLLOWUP_DUE -> CLOSED
REFERRAL_PENDING -> DECLINED -> RETRY_OR_ALTERNATIVE -> REFERRAL_PENDING
任意の途中 -> WITHDRAWN（本人のみ）
TRIAGING -> TRANSFERRED_TO_FORMAL_CHANNEL
```

- 状態遷移ごとに「誰が実行できるか」を定義する。紹介の承諾・辞退は**支援者本人だけ**。辞退は支援者個人の評価に使わない（AT-09）。
- **完了は 2 つの別フィールド**: `administratively_closed_at`（担当者の処理完了）と `requester_confirmation`（`unconfirmed` / `resolved` / `not_resolved`）。前者が立っても後者は変わらない（AT-21）。本人が `not_resolved` を選んだ場合は再開できる。
- Follow-up は期限（`FOLLOWUP_DUE`）を持ち、期限超過は担当者へのみ通知する。**無関係な管理職には通知しない**（§5.4）。

### 4. 重大事象は転送し、AI は判断しない

- カテゴリ `harassment` / `safety` / `legal` / `labor` を選んだ場合は、状態を `TRANSFERRED_TO_FORMAL_CHANNEL` にし、承認済みの正式窓口一覧（合成データでは架空窓口）を案内する。
- システムは真偽判定・措置の提案・自動クローズをしない（AT-20）。匿名相談・記録保持・事実確認は社内の正式制度に従うと画面に明記する。
- 窓口一覧は **「公認の支援先のみ」**（`SupportDirectoryEntry`）。実在の窓口は未確認のため、`unknown` として Decision Required に残る。

### 5. アクセス制御（既存より厳格）

| 主体 | 権限 |
|---|---|
| 申請者（本人） | 自分の Case の閲覧・取下げ・解決確認 |
| 担当者（紹介を承諾した支援者） | 自分が担当する Case のみ |
| `support_admin`（新設・DR-05） | 担当の割当と未対応の把握。**本文・詳細は見ない** |
| `pl` / `staffing` / `tno_hr` / `admin` | **Case へのアクセスなし** |

- 権限のない者が `/support/*` を叩いたとき、**存在する Case と存在しない Case で同一の応答（404）を返す。** 件数・存在・利用有無が応答の差から推測できないようにする（AT-05/27）。拒否は監査に記録するが、監査にも Case の存在は含めない（対象は経路のハッシュのみ）。
- これは TSTE の API（403 を返す）より厳格で、`/support` のみに適用する。
- **ロールの本人確認が自己申告の間は、本人専用を保証できない。** `app/support/` は、認証プロバイダーが設定されていない環境（production 相当）では**起動時に拒否**する（Fail Closed、PROS-NFR-08）。

### 6. 監査とログ

- 監査イベントは、実行者・操作・Case の仮名参照・結果・時刻のみ。内容は含めない（現行の TSTE と同じ流儀）。
- `/support` では、リクエスト本文・クエリをアプリケーションログ・例外通知に出さない（許可リスト方式の構造化ログ）。テストでログとトレースを走査する（AT-26）。
- 外部 LLM・SaaS・埋め込み・検索インデックスに Case 情報を送らない。**そもそも Support は検索インデックスの対象にしない。**

### 7. HR Impact（安全な集計）

- 集計は**状態と時刻だけ**から作る（支援到達までの時間、承諾率、Follow-up 完了率、本人確認率）。内容・カテゴリの自由な絞込みは持たない。
- 事前に定義した軸の組合せのみ許可する。**どのセルも `n < k` なら表示しない**。さらに、全体から表示済みセルを引いて隠れたセルが分かる場合（差分攻撃）は補完的に抑止する。`k` の値は DR で決める（暫定 `k = 5`、**未確定**）。
- 閲覧は `tno_hr`（HR Impact）のみ。TSTE には供給しない（個別配置案に入れない、v3.0 §6.1）。

### 8. Team Work Agreement（Re:Align）は別。TSTE の側に置く

- Team Agreement（共通目的・Role・DoD・Review・連絡ルール）は**仕事の領域**で、私的な相談とは無関係。ADR-013 の S6 の介入が参照するため、**TSTE の bounded context 内**に置く。
- スキーマに相談・内面を示す項目（自由記述の「悩み」等）を作らない。`test_schema_forbidden_fields.py` の禁止名に相談関連語を追加する。
- **Track A は 2 本に分ける。** (i) Team Agreement（低リスク、先行可）、(ii) Support Case（高リスク、G1 後）。

### 9. Feature Flag と合成データ

- `SUPPORT_ENABLED`（既定 false）。無効時は `/support` のルートを**登録しない**（404）。有効化しても実データ接続・外部 API は禁止（PROS-AT-25）。
- シードは合成データのみ。実在の窓口・社員・相談記録を入れない。

## Consequences

- 相談の存在・利用有無が TSTE・Network・PL・Staffing に届く経路が構造的に無くなる（import 境界・DB・API の三重）。
- MVP-lite は本文を持たないので、漏洩時の被害が小さい。代わりに「相談の質のフォロー」は正式窓口側に残り、本ツールは**到達と進捗**だけを扱う。
- `support_admin` ロールの追加は、DR-05 の権限表が先に必要。
- 新しいストア・ロール・状態機械の追加は、現行 ADR-011 の範囲外であり、**Privacy / Security / Legal / HR の承認（G1）が前提**。
- PoV の価値測定（H2、支援到達の短縮）は、状態の時刻から計測できる設計にした。**効果は検証前の仮説**として扱う。

## 受入テスト（先に書く）

| テスト | 内容 |
|---|---|
| PROS-AT-05 / 27 | PL・Staffing・tno_hr・admin・無関係な本人が Case を取得できず、存在する/しないで応答が変わらない。拒否が監査に残る |
| PROS-AT-06 | Case の有無・件数・カテゴリを変えても、TSTE の出力（run 全体）が一致する |
| PROS-AT-20 | 重大カテゴリは `TRANSFERRED_TO_FORMAL_CHANNEL` になり、自動クローズ・判定が発生しない |
| PROS-AT-21 | 担当者が処理を終えても、本人の解決確認は `unconfirmed` のまま。別フィールド |
| PROS-AT-22 | `n < k` のセルと、差分で復元できるセルが表示されない |
| PROS-AT-26 | ログ・トレース・監査・OpenAPI の例に本文・利用有無が出ない |
| PROS-AT-25 / 29 | `SUPPORT_ENABLED=false` でルート 404。外部接続を試みると拒否 |
| 境界 | `app.support` と TSTE / Network / recommendations の相互 import がテストで失敗する |
| 状態機械 | 不正な遷移・権限外の遷移が拒否される。辞退は代替候補を返し、評価に使われない |

## Staging（PR 単位。各段の前に G1 の該当承認）

1. 境界テスト・Feature Flag・空の context（機能なし）。
2. 状態機械（domain のみ、DB なし）とそのテスト。
3. ストア・API・アクセス制御・監査。
4. 本人画面・担当画面（合成データ）。
5. Follow-up・集計（HR Impact）。

## Alternatives considered

- **既存の DB に同居させて行レベル制御（RLS）で分ける。** 実装は簡単だが、共有マイグレーション・バックアップ・運用者権限に混ざり、漏洩の範囲が広い。**Security が RLS で足りると判断するなら再検討する。**
- **本文も最初から暗号化して保存する。** 鍵管理・保存期間・開示対応が決まっておらず、ここで決めると誤った前提を固定する。
- **既存の社内ケース管理システムを Adapter で呼ぶ。** 重複を避ける意味では望ましいが、存在・API・権限が未確認（OQ-01、DR）。確認できれば本 ADR の「ストア」を Adapter に置き換える。
- **Track A を作らず、Support Directory と紹介の承諾だけにする。** 最も低リスク。PROS-FR-008〜009・027 の価値（フォローと本人確認）が得られない。MVP-lite はその中間。

## Reconsider when

- 認証・SSO の方式が決まり、本人確認が自己申告でなくなったとき（DR-06）。
- 既存の正式な相談・ケース管理システムと接続できると分かったとき。
- 本文保存・暗号化・保存期間・開示対応の要件が Privacy / Legal から示されたとき。
