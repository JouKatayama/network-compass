# TSTE-002 — Hard 制約エンジンと生成不可理由コード

**ステータス:** ✅ DONE（2026-11-09）
**優先度:** High
**作成日:** 2026-11-09
**依存:** TSTE-001
**関連:** FR-030, 035, 041 / 要件 §5.2, §5.6 / AT-03, AT-04, AT-10 / HC-T4

---

## 背景・目的

「制約違反案を実行可能と表示しない」ことを決定論的な純関数で保証する。手動編集後・探索結果のどちらも同じ評価器を通す。

## スコープ

### 変更内容

- `ConstraintEvaluator`（`domain` 層、純関数）。判定結果は `passed` / `pending_confirmation` / `failed` / `requires_approval` の4状態＋理由コード＋根拠参照
- 判定する Hard 制約（要件 §5.2）: 必須 Role 最低充足、必須資格・Evidence（min level・有効期限）、稼働率・期間の実現可能性、兼務衝突、承認要否、必要な決裁者／最終レビュー者の存在、Stretch 配置の監督・レビュー体制
- `unknown` / 期限切れ Evidence → `pending_confirmation`（HC-T4）
- 理由コード: `INFEASIBLE_HARD_CONSTRAINT`, `INSUFFICIENT_EVIDENCE`, `NO_CONSENTED_PREFERENCE`, `MENTOR_UNAVAILABLE`, `NETWORK_ACCESS_DENIED`, `SOLVER_TIMEOUT`。各コードに「不足条件」「安全な代替策」を添える（FR-041）
- Role Coverage / Evidence 不足の算出（FR-035）。人物間の順位は出さない（HC-T1）
- 未承諾の `SupportOffer` は確定工数に数えない（AT-11）

### 対象外

- 探索・シナリオ生成（TSTE-003）、API 公開、UI

## 受け入れ条件

- [x] AT-03: 必須資格なしの候補のみ → 配置不可／承認待ち（資格ありと誤認しない）
- [x] AT-04: `unknown` Evidence → 「確認待ち」であり「不足」と表示されない
- [x] AT-10: 制約違反配置への手動変更 → 即時 `failed`、実行可能として保存できない
- [x] AT-11: 未承諾 Expert → 承諾要と表示し、支援工数に不算入
- [x] Hard 違反は他のメトリクスが高くても `feasible` にならない（プロパティテスト）
- [x] 同一入力で結果が常に同一（決定論）

## 変更対象ファイル（予測）

| ファイル | 変更種別 |
|---|---|
| `services/api/app/tste/domain/constraints.py`, `reason_codes.py`, `coverage.py` | 新規 |
| `services/api/tests/tste/test_constraints.py` | 新規 |

## 参照仕様

- ADR-011 / ADR-012 §4 / HC-T1, T4, T6 / 要件 §5.2, §5.6, §12.1

## 実装結果（2026-11-09）

- 追加: `app/tste/domain/{constraints,evaluation,proposal,reason_codes}.py`、`tests/tste/test_constraints.py`（30テスト）。`RoleRequirement.allows_stretch`（既定 False）を追加し CSV 入出力・デモデータも更新
- 判定は `evaluate(dataset, proposal, as_of)`（純関数・決定論）。`Feasibility` は `infeasible` / `awaiting_approval` / `feasible_with_confirmations` / `feasible` の4段階。**`is_executable` は `feasible`（全条件が確認済み）のみ**で、確認待ち・承認待ちは実行可能と表示しない
- 検証: ruff / format / mypy strict / pytest 通過。評価器に3種の変異（Hard 失敗1件の許容、unknown を不足扱い、未承諾 Expert を承諾扱い）を入れ、テストが検出することを確認済み。ランダム300案の不変条件テストも通過

### 仕様の補足（実装時に決めた解釈）

1. **Evidence の判定**: 現在有効で検証済みかつ要求水準以上 → 充足。unknown / 期限切れ / 未検証 / 未登録 → 確認待ち（能力不足と断定しない）。検証済みだが水準未満のみ → 不足（FAILED）
2. **`must_verify=False`** は「検証者の有無」だけを免除する。期限切れは免除しない
3. **Hard ルール**（`HardRule`）は、人間の `RuleConfirmation`（role・rule_index・person）が無い限り満たされない。`requires_approval` なら承認待ち、そうでなければ確認待ち（資格・契約を Level で代替しない）
4. **Stretch**: 次の3条件をすべて満たすときだけ、水準未満の Hard スキルを「支援付き」として扱う — 配置が `is_stretch`、Role が `allows_stretch`、本人が Stretch 希望をこの目的で公開済み。さらに、そのスキルで要求水準以上の検証済み Evidence を持つ Expert の支援を、**承諾済み**で1件以上確保すること。**支援工数の最低時間は未定義**（OQ-06 で Hard 制約一覧とともに決定）
5. **レビュー権限**: タスクの `reviewer_role_id` の担当者が `can_serve_as_approver`、または承諾済みの権限者 Expert が支援すること
6. **未承諾 Expert**: 確定工数（`confirmed_support_hours_by_role`）に数えない。依存する条件では確認待ち。公開範囲外・撤回・期限切れの Offer は `NETWORK_ACCESS_DENIED`
7. 要件 §5.6 の6コードに加え、`SUPPORT_ACCEPTANCE_PENDING`（承諾待ち）を拡張として追加
8. `NO_CONSENTED_PREFERENCE` と `SOLVER_TIMEOUT` はカタログに定義済み。生成する側は TSTE-003 で実装
