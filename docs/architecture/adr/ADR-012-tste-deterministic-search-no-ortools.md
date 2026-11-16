# ADR-012: TSTE scenario search is deterministic pure-Python; OR-Tools deferred

**Status:** Accepted（2026-11-09 ユーザー承認）
**Date:** 2026-11-09
**Relates to:** ADR-004（Rule-based first）、ADR-011

## Context

TSTE 要件 §5.4 / §11.3 は、多目的探索の将来候補として OR-Tools CP-SAT を挙げている。しかし PoV の規模は 10〜20名・3案件・10〜20 Role・最大5案であり、NFR-04/05 の目標は10秒以内である。AGENTS.md は承認済みスタック外の依存追加に ADR を要求する。

## Decision

1. 探索は **純Python の決定論的アルゴリズム**で実装する。
   - Hard 制約による候補フィルタ（`domain` 層の純関数）
   - Role ごとの候補集合に対する枝刈り付き列挙（制約伝播＋上限付き）
   - 目的別重みを変えた複数回の探索
   - Pareto 非劣フィルタと構成の多様性フィルタ（同一構成を別名で水増ししない）
2. **再現性（NFR-08）**: 乱数を使う場合は `seed` を入力 Snapshot とともに保存する。同一 Snapshot・同一 seed・同一ルール版で結果が一致することをテストで保証する。
3. **時間制限**: 探索に上限（既定10秒、設定可能）を置き、超過時は `SOLVER_TIMEOUT` で暫定案として明示する。最適性を主張しない。
4. **Hard 制約は探索と独立に判定する。** 探索結果、手動編集後の案のどちらも、同じ `ConstraintEvaluator` を通す。スコアで Hard 違反を相殺しない。
5. **説明はルールテンプレートで生成する。** LLM は導入しない（本 ADR の範囲外。導入時は別 ADR）。
6. **OR-Tools は導入しない。**

## Consequences

- 依存追加なし。ADR-004 の決定論・説明可能性と整合する。
- 探索範囲は PoV 規模に限定される。UI とレスポンスに「探索範囲・時間・未探索の可能性」を表示し、厳密な Pareto 最適性を主張しない（要件 §5.5）。
- 探索ロジックは `ScenarioSearch` インターフェースの背後に置き、将来ソルバーを差し替え可能にする。

## Reconsider when

次のいずれかを満たす場合に OR-Tools CP-SAT を再検討する（新規 ADR）。

- 1回の探索で Role 数 > 20 または 1 Role あたり有効候補 > 50 となり、10秒以内に収まらない。
- Hard 制約の種類が増え、枝刈り列挙の保守が困難になる。
- Controlled Pilot で探索品質（非劣案の取りこぼし）が PL / Staffing から問題視される。
