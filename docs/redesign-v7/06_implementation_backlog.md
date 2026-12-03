# 06 実装計画（Slice）

**範囲:** 承認済みは Phase 0〜1（2026-12-02）。Phase 2・3 は、動くものを見てから決める（概略だけ載せる）。
**規則（指示書 §10.1）:** 1 Slice ＝ 現行状態の記述 → 既存試験の実行 → 小さな変更 → 試験・型検査・lint・build・実ブラウザの確認 → 報告。新しいフラグは既定オフ。既存の URL・機能は消さない。**画面の画像の数値・氏名・スコアは実装しない**（`02_screen_map.md`）。
**依存の凡例:** `D#` ＝ `09_decision_log.md` の判断待ち。

## Phase 0

| Slice | 内容 | 状態 |
|---|---|---|
| 0 | ベースライン記録（`07_`）、Fit-Gap（`01_`）、画面対応表（`02_`）、決定ログ（`09_`）、係数台帳。P0 のうち、承認が要らないもの（FIX-02 の中継、FIX-05 のナビ、FIX-07 の `renewal_count`） | **完了（2026-12-02）** |
| 0b | FIX-06（指標統一）、FIX-08（推薦の件数・並び） | **D5・D6 の承認待ち** |

## Phase 1（My Work Hub を中心に、1 本の導線を先に通す）

導線: **Home → Team Context → Project Onboarding**。そのあとに、探索・設定を足す。

| Slice | 画面 | 内容 | 新しい保存 | 前提 |
|---|---|---|---|---|
| 1 | 外枠（全画面）**【完了 2026-12-02】** | AppShell（左ナビ 10 領域、検索ヘッダー、合成データの帯）、RoleAwareNav、FeatureGate、共通部品（PageHeader・SectionCard・StatusPill・EmptyState・ErrorState・LoadingSkeleton・ConfirmDialog・Toast）。トークンの調整。**中の画面は旧来のまま**、既存 URL をすべて維持。レスポンシブ（1024 でナビ折りたたみ、768 以下でドロワー、390 で縦積み）。機械的なアクセシビリティ検査を入れる | なし | D3、D8（最小スモークを緑に） |
| 2 | UI-01 My Work Hub **【完了 2026-12-02】** | 案件選択、Mission（正式な案件情報から。無ければ「未確認」）、次の行動（根拠つき・期限と依存で決定論に並べる。並べるのはタスクだけ）、TCI・DFI のカード、ネットワーク・学習のカード。カードごとに loading／error／no data／disabled と再試行。既存ホーム（推薦・気づき・Ramp・最近の動き）は残す | なし（既存 API の読み取り） | Slice 1 |
| 3 | UI-02 Team Context | 5 ブロックのブリーフ、必読資料、相談・レビューの窓口（既存データから）、出典・未確認の表示。**グレード・負荷の％・協働リスクは入れない** | なし | Slice 2 |
| 4 | UI-12 Project Onboarding | 30 日計画（1〜3／4〜7／8〜14／15〜30 日）、必読資料、役割・DoD、チェックリスト。既存の入社 Ramp（365 日）は変えない。**案件の参画に紐づく**ルールを別に持つ | **あり**（TCI の中に、計画・項目・状態） | Slice 3、D12 |
| 5 | UI-05 Discovery、UI-13 Recommendation Studio | 人・公開スキル・コミュニティの検索（資産・知識は「未実装」と明示）。仕事／つながり／成長／貢献の切替は、**種類ごとの独立セクション**（混合ランキングなし）。理由・出典、見送り・あとで・不要。件数の本人設定（D6 の案どおり、ブラウザ内） | なし（D6 の `limit` 引数のみ） | Slice 1、D6 |
| 6 | UI-10 Privacy & Settings、UI-30 Consent Management | 本人の設定を 1 画面に（プロフィール、スキル公開、閲覧の同意、言語）。同意の履歴は、既存の記録から読む。**Teams・SharePoint・通知は作らない**。目的別公開は、最小形（2 値）から | 履歴の読み出しのみ。目的別公開は D11 の後 | Slice 1 |
| 7 | UI-11 Professional Context Profile | 公開職務プロフィール（スキル：自己申告／確認済み／未確認、経験、Role、相談可能領域、更新日）。**つながり数・ネットワーク図・評価バッジ・スキルのレベル・顔写真は入れない** | **あり**（`PublicProfessionalField`） | Slice 6、D11（Privacy・HR の確認後） |
| 8 | UI-04 My Network | 見た目の整合（既存のグラフ・人物ドロワー・交流記録を維持）。**人に付く関連度・相談しやすさ・未接続の有力候補は入れない** | なし | Slice 1 |

## Phase 2・3（概略。着手は、Phase 1 を見てから）

- **Phase 2:** DFI（03・21・22）、TSTE の画面置き換え（06・14・15・27・29）、Re:Align・Team Agreement（16・34）、Re:Mind・Challenge Canvas・AI Output Review・Learning Journal・Career（07・17・18・25・33）、Communication Bridge（24）。本人専用の新しい context が要る画面は、DEC-07 の承認が先。
- **Phase 3:** 資産ライブラリ（26）、Rule Evolution（28）、Human-AI Work Design（32）、サステナビリティ（09、D10 の範囲）、Leadership（19）、Enterprise Learning（20）、分析（23）、監査・管理の読み取り（35・36）。
- **HOLD:** UI-31（Career Partner）。作らない。

## 各 Slice の完了条件（共通）

- 既存の試験（バックエンド・Web）が、変更前と同じ件数で通る。新しい試験は、**修正を外すと落ちる**ことを確かめる。
- 型検査・lint・OpenAPI の整合が通る。ビルドが通る。
- 実ブラウザで、正常・空・権限なし・失敗を確かめ、スクリーンショットを `test-evidence/` に残す。
- 禁止語・禁止表示（スコア、順位、人気、相性、適合率、百分率バー、架空の効果値）が、新しい画面に無い。
- 非公開情報が、一覧・件数・並び・検索のいずれにも漏れない。
- 戻し方を書く（`10_release_and_rollback.md`）。
