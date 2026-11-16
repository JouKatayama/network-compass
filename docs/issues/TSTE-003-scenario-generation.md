# TSTE-003 — シナリオ生成（Delivery / Balanced / Growth）と探索

**ステータス:** ✅ DONE（2026-11-09）※アプリケーション層は TSTE-004 へ繰り延べ
**優先度:** High
**作成日:** 2026-11-09
**依存:** TSTE-001, TSTE-002
**関連:** FR-031, 033, 034, 036, 037, 043 / 要件 §5.1, §5.3〜5.5, §9.2 / AT-01, 02, 06, 12, 13 / ADR-012

---

## 背景・目的

Hard 制約を満たす案から、目的の異なる複数の案を生成する。MVP の標準は Delivery / Balanced / Growth の3案（FR-031）。Opportunity / Resilience（P1）は枠のみ用意する。

## スコープ

### 変更内容

- `ScenarioSearch`（インターフェース）＋ 純Python 実装（ADR-012）: Role ごと候補集合 → 枝刈り列挙 → 目的別重みで複数回探索
- 目的別メトリクス（並列提示・統合スコアなし）: Role/Skill Coverage、立上げ工数、品質リスク、負荷集中、属人化、Will/Career 整合（**本人が公開した場合のみ**）、Work Context 整合、Mentor/レビュー工数
- Pareto 非劣フィルタ＋多様性フィルタ。同一構成は1案に統合（有効案が2つなら2つだけ返す）（FR-034）
- Growth 案は Stretch Role に Mentor／レビュー支援と必要工数を必ず併記（FR-036）
- Work Context 改善のみ（人員変更なし）の運営改善案を生成可能（FR-037, AT-06）
- 各案に: 採用理由・見送り理由・不足・未確認・Trade-off・根拠参照・データ時点（ルールテンプレート。LLM なし）
- 入力 Snapshot（ハッシュ）・ルール版・seed・探索時間・探索範囲を保存（FR-043, HC-T7）
- 時間制限超過 → `SOLVER_TIMEOUT` の暫定案として明示

### 対象外

- Opportunity / Resilience 案の本実装（P1）、LLM 説明、OR-Tools、UI

## 受け入れ条件

- [x] AT-01: 5名・5Role で少なくとも1案、または妥当な不可理由
- [x] AT-02: 3目的で構成・支援条件が異なる案、または重複なら統合して表示
- [x] AT-06: 大阪3・名古屋1・東京1 で、構成変更なしの協働改善案が出る
- [x] AT-07: Will 非公開でも中立案が生成され、非公開を理由に不利になる出力がない
- [x] AT-09: 保護属性相当の値を変えても結果が不変（そもそもスキーマに存在しないことの確認を含む）
- [x] AT-12: 時間切れで「探索未完了・最適性非保証」が出力に含まれる
- [x] AT-13: 同一 Snapshot・seed で完全再現
- [x] 出力に `overall_person_score` 相当・人物間ランキングが存在しない（HC-T1 スキーマテスト）
- [x] PoV 規模（20名・3案件・20Role）で10秒以内

## 変更対象ファイル（予測）

| ファイル | 変更種別 |
|---|---|
| `services/api/app/tste/domain/search.py`, `metrics.py`, `pareto.py`, `explain.py` | 新規 |
| ~~`services/api/app/tste/application/scenario_service.py`~~ | TSTE-004 へ繰り延べ（呼び出す API が無く、先に作ると未使用コードになるため） |
| `services/api/tests/tste/test_search.py`, `test_pareto.py`, `test_reproducibility.py` | 新規 |

## 備考・リスク

- 目的の重みの既定値は OQ-07（未決）。PoV では設定ファイル化して画面から変更可能にする（TSTE-005）。

## 実装結果（2026-11-09）

- 追加: `app/tste/domain/{scenario,snapshot,metrics,pareto,search,assemble,explain,operating,generate}.py`、`tests/tste/test_generation.py`（34テスト）。評価器に探索用の公開関数（`assess_candidate`、`qualified_skill_offers`、`qualified_review_offers`）を追加。デモデータに A さんの AI 設計レビュー Offer（`offer-a-ai-review`）を追加
- 入口は `generate_scenarios(dataset, as_of, config, search=, clock=, current_team=)`。探索は `ScenarioSearch` インターフェースの背後にあり、既定は決定論的な `BoundedDfsSearch`（ADR-012）
- 検証: TSTE 配下は ruff / format / mypy strict / pytest（110件）通過。5人デモ・15人拡張データとも 0.03 秒以内、20人・20 Role でも10秒以内をテストで確認。変異テスト5種（Hard 違反チームの残存、Growth の公開希望要件の無視、下書き支援の承諾済み扱い、seed を Snapshot から除外、最終フィルタの無効化）すべて検出

### 仕様の補足（実装時に決めた解釈）

1. **探索**: 目的別の重みベクトル（delivery / balanced / growth）ごとに、Role を「必須優先・候補が少ない順」で埋める深さ優先探索。稼働の枝刈りは必要条件のみで、**完全なチームは必ず `evaluate` で再判定**する（Hard 違反は破棄）。ノード数に上限、壁時計に上限（超過は `SOLVER_TIMEOUT`）。`seed` は同順位の入れ替えにのみ使う
2. **指標は統合しない**: `ObjectiveMetrics`（必須 Role 充足、検証済みスキル充足率、確認待ち件数、ピーク稼働率、兼務人数、Stretch 数、承諾待ち／確定の支援工数、拠点をまたぐ依存数、拠点数、コアタイム重複）を並列表示。Pareto の非劣判定と、目的ごとの選択順位にだけ使う。人物単位の指標は無い
3. **同一構成は統合**: 複数の目的が同じチームを選んだ場合は、1つのシナリオに複数の目的を持たせる（例: `delivery` + `growth`）。有効案が少なければ少ないまま返す
4. **Growth**: 本人が公開した Stretch 希望があり、適格な支援者がいる場合のみ生成。無い場合は理由コード付きで「生成不可」（`NO_CONSENTED_PREFERENCE` / `MENTOR_UNAVAILABLE` / `INFEASIBLE_HARD_CONSTRAINT`）とし、希望を使わない中立案は通常どおり生成する
5. **支援者の下書き**: Stretch やレビューに支援が必要なチームには、適格な Offer から `SupportRequest` を**承諾待ち**で下書きする。確定工数には数えない。**下書きの工数は暫定**（`max(1h, Role のレビュー接点数)`、Offer の上限内）で、OQ-06 の決定まで仮置き
6. **運営改善案（AT-06）**: `improve_work_context` は人員を変えず、同期時間・決定の記録・拠点をまたぐ依存・レビュー枠・本人申告の働き方・支援関係の改善案を返す
7. **未実装（P1）**: Opportunity / Resilience 案。`ScenarioPurpose` に枠だけある
8. **再現性**: Snapshot ハッシュ＝入力データ・基準日・探索設定（seed、ノード上限）・ルール版・探索版。時間制限は含めない。`ScenarioRun.without_timing()` で同一性を比較できる
