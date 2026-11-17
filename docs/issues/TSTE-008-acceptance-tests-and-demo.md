# TSTE-008 — 受入テスト AT-01〜15 と5人デモ・KPI 計測枠

**ステータス:** ✅ DONE 2026-11-17（E2E の CI への組込みは未実施）
**優先度:** Medium
**作成日:** 2026-11-09
**依存:** TSTE-001〜007
**関連:** 要件 §12, §13 / FR-059（P1）/ 画面 01・09

---

## スコープ

### 変更内容

- AT-01〜15 を pytest（ドメイン・API）と画面テストに対応付けたトレーサビリティ表 `docs/testing/tste-acceptance.md`（E1〜E5、Critical Gate、提案中の AT-CG-01〜14 を含む）。**表が実在のテストを指していることを `test_acceptance_traceability.py` が検査する**
- 5人デモ（E1〜E5 切替）の E2E
- 軽量 Executive Overview（`/tste`）と Outcome & ROI の枠: Decision Lead Time、Role Coverage、Scenario Diversity 等の**試算／実績を区別して表示**。実測値がない指標は「未計測」と表示し、数値を創作しない
- 保護属性無変化テスト（AT-09）、API 直接アクセス拒否（AT-14）、相談記録の非参照（AT-08: TSTE から参照可能なデータソースが存在しないことの構造テスト）

### 対象外

- ROI の会計算定、公平性統計監査（P2）、実データ

## 受け入れ条件

- [x] AT-01〜15 すべてにテストが紐づき、通過する（Slice A。AT-08・09 は構造による検証、AT-14 は認証が自己申告のためロールごとの許可の検証にとどまる）
- [x] 「重大な禁止データ利用0件、Hard 制約見落とし0件」を CI で検査できる（Slice A。表 §3 のテスト群。`pytest tests/tste` で実行）
- [x] E1〜E5 の実ブラウザ E2E（Slice B。`tests/e2e/tste-demo.spec.ts`、5 件成功。CI 未組込み）
- [x] KPI 画面に創作値がない（未計測は未計測と表示）（Slice C。`/tste/overview`。モデルが未計測の指標への数値付与を拒否し、API・画面とも「未計測」。変異 16 件（バックエンド）・8 件（画面）で確認）

## 進め方（スライス）

| Slice | 内容 | 状態 |
|---|---|---|
| A | 対応表 `docs/testing/tste-acceptance.md` と、その実在検査 | ✅ 2026-11-17 |
| B | E1〜E5 の実ブラウザ E2E（`tests/e2e/tste-demo.spec.ts`。実行には API と Web の起動が要る） | ✅ 2026-11-17 |
| C | Executive Overview（`/tste/overview`）と Outcome & ROI の枠。実測値が無い指標は「未計測」 | ✅ 2026-11-17 |

Slice C の実装メモ: 画面は `/tste/overview`（`/tste` はロール別の入口のまま）。閲覧は `pl` / `staffing` / `tno_hr`（`view_kpi`）で、集計のみ（個人・Role・自由記述を含まない）。試算（最新の案から）・記録（決裁と支援依頼の記録から）・未計測（6 指標）を分けて表示する。要件は `docs/product/tste-requirements-current.md` §11.1。

## 参照仕様

- 要件 §12.3, §13
