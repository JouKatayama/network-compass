# v7 UI 刷新（Phase 0 の成果物）

指示書: [Network_Compass_v7_Claude_Code_Implementation.md](../requirements/Network_Compass_v7_Claude_Code_Implementation.md)（提案。承認ではない）。画像: [docs/ux/assets/new_UI/](../ux/assets/new_UI/)（視覚参照のみ）。
現状ベースライン: [docs/requirements/network-compass-spec.md](../requirements/network-compass-spec.md)（2026-12-01）と、コードからの逆抽出 [docs/requirements/](../requirements/)。

**戻り先:** タグ `pre-ui-redesign`（コミット 1443194）。作業は `feature/ui-redesign-v7`。`main` は動かしていない。

| 文書 | 内容 |
|---|---|
| [01_fit_gap_matrix.md](01_fit_gap_matrix.md) | 指示書と現行コードの差（P0・前提のずれ・機能要求・非機能） |
| [02_screen_map.md](02_screen_map.md) | 画面 36 枚の対応表（現行の中身・Phase・不採用の要素） |
| [03_design_system.md](03_design_system.md) | Slice 1 で入れた外枠（帯、ナビ、メニュー）と、文字色のコントラスト |
| [04_architecture_and_api.md](04_architecture_and_api.md) | 文脈とスイッチ、境界の試験、v7 で増えた API 24 本、マイグレーション 4 本、わかっている弱いところ |
| [05_permissions_and_privacy.md](05_permissions_and_privacy.md) | 本人の確かめ方、ロール、誰が何を見られるか、同意と撤回、保存期間、監査、データの流れ、不変条件と試験 |
| [06_implementation_backlog.md](06_implementation_backlog.md) | Slice の計画（Phase 0〜1 を詳細に、Phase 2・3 は概略） |
| [07_regression_baseline.md](07_regression_baseline.md) | 変更前と Slice 0 後の試験結果（実測。過去の件数は流用しない） |
| [08_test_report.md](08_test_report.md) | 全体の実測（Web・バックエンド・E2E・ビルド）、CI が赤だった原因と直し方、確かめていないこと |
| [09_decision_log.md](09_decision_log.md) | オーナー判断が要る点と、推奨 |
| [10_release_and_rollback.md](10_release_and_rollback.md) | 合成環境の起動・復旧、機能のスイッチ、戻し方（確かめたことと、まだのこと） |
| [ui-audit/](ui-audit/) | 画像 32 枚を 1 枚ずつ見た監査（不採用の要素と置き換え、再利用できる UI の型） |
| [../domain/coefficients-ledger.md](../domain/coefficients-ledger.md) | 仮置きの係数の台帳（すべて未検証） |

**指示書の成果物 10 本は、すべて作った**（`10_release_and_rollback.md` は 2026-12-22、`08_test_report.md`・`04_architecture_and_api.md`・`05_permissions_and_privacy.md` は 2026-12-24）。04 と 05 は、指示書の候補ではなく、今のコードにあるものだけを書いた。
