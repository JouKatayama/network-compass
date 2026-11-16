# TSTE-001 — ドメインモデル・架空データ・関係データ遮断テスト

**ステータス:** ✅ DONE（2026-11-09）※永続化は TSTE-004 へ繰り延べ
**優先度:** High（TSTE 全体の前提）
**作成日:** 2026-11-09
**関連:** ADR-011 / ADR-012 / `docs/product/tste-requirements-v1.md` §4, §8 / FR-001〜005, 010〜014, 020〜021 / Sprint 1

---

## 背景・目的

TSTE の共有データモデルを `services/api/app/tste/domain/` に作り、100%架空データで Role と Evidence を比較できる土台を作る。同時に HC-T2（関係データ遮断）を**テストで強制**する。

## スコープ

### 変更内容

- Pydantic ドメインモデル（frozen、`DomainSchema` 準拠）:
  `Project`, `RoleRequirement`（required_skills: skill_id + min_evidence_level + must_verify, hours, hard_rules）, `Task`, `TstePerson`（pseudonymous_id, current_role, grade_ref, approved_scope）, `CapabilityEvidence`（level: unknown/L1〜L5, provenance, verified_by, verified_at, valid_until, allowed_purposes）, `CapacityWindow`（work_context 6領域）, `SharedPreference`（purpose, disclosure_scope, expires_at）, `SupportOffer`（領域, 上限工数, acceptance_status）
- `EvidenceLevel` は `unknown` と L1〜L5 を別状態として扱う（unknown ≠ 能力不足）
- 架空データセット: 5人デモ（大阪: 経験者A・B＋ジュニアC、名古屋: ジュニアD、東京: ジュニアE）＋ 10〜20名・3案件・10〜20 Role の拡張セット。全員架空名。保護属性・性格項目はスキーマに存在しない
- CSV / JSON 入出力（FR-005）: 再ロード可能
- 永続化（Alembic の `tste_` テーブル）: **TSTE-004 へ繰り延べ**。この時点では読み書きする API／画面がなく、先に作ると未使用コードになるため。既存テーブルへの FK は張らない方針は維持
- **境界テスト（許可リスト方式）**: `app/tste/` 配下の全 `.py` を AST 走査し、標準ライブラリ・pydantic・`app.tste` 以外の import と動的 import（`__import__` / `import_module`）を検出したら失敗する pytest。既存 `DomainSchema` は `app.domain.interactions` を import するため TSTE 専用の `TsteModel` を使う

### 対象外

- 制約判定・シナリオ生成（TSTE-002/003）、UI（TSTE-004〜）、認証、実データ投入
- Skill マスタ 503件の取り込み（Skill ID は仮置きの外部マッピング表で扱う）

## 受け入れ条件

- [x] `unknown` Evidence が「能力なし」と区別して保持される（AT-04 の前提）
- [x] TSTE スキーマに年齢・性別・国籍・性格・感情・勤務態度に類する項目が存在しない（スキーマ走査テスト）
- [x] 境界テストが現在のコードで通り、`app/tste/` に関係系 import を意図的に追加すると失敗する
- [x] 架空データを CSV/JSON から再ロードして同一状態になる
- [x] ruff / mypy / pytest がすべて通る。既存テストに回帰がない

## 変更対象ファイル（予測）

| ファイル | 変更種別 |
|---|---|
| `services/api/app/tste/domain/*.py` | 新規 |
| `services/api/app/tste/infrastructure/*.py`, alembic migration | 新規 |
| `services/api/app/tste/fixtures/demo.py`, `extended.py`（架空データ。境界維持のため tools ではなく app/tste 内） | 新規 |
| `services/api/tests/tste/test_domain.py`, `test_boundary.py`, `test_schema_forbidden_fields.py` | 新規 |

## 参照仕様

- ADR-011 / HC-T1〜T7 / 要件 §4.1（データ4区分）, §4.4（Evidence）, §4.5（Work Context）, §8

## 備考・リスク

- 既存 `PersonSkill` とは統合しない。Skill ID マッピングは OQ-04（未決）。

## 実装結果（2026-11-09）

- 追加: `app/tste/domain/{base,enums,models,dataset,io}.py`、`app/tste/fixtures/{demo,extended}.py`、`tests/tste/{test_domain,test_boundary,test_schema_forbidden_fields}.py`（46テスト）
- 検証: TSTE 配下は ruff / format / mypy strict / pytest すべて通過。境界ゲートは禁止 import を意図的に混入して失敗することを確認済み
- 既存の不具合（本 issue と無関係）: `tests/api` の16件が `401 Unauthorized` で失敗。変更前バックアップでも同一の16件が失敗しており回帰ではない。ruff 31件・mypy 1件（`scout.py:40`）も変更前から存在
