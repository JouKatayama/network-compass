# スケーリング方針

> 現在の実装は **部署単位パイロット（〜500人）** を想定した設計です。
> 全社展開（数万人規模）を決定したタイミングで以下を対応してください。

---

## なぜ今は対応しないのか

機能仕様がまだ固まっていない段階でスケール対応を先行すると、
仕様変更のたびに二重の修正コストが発生する。
「全社展開が承認された」という明確なトリガーが来てから対応するのが最適。

---

## 現在のアーキテクチャの限界

### ボトルネックパターン

`SqlAlchemyFactRepository` 内の以下のメソッドは **毎リクエストで全行をメモリにロード** する。
社員数に対してほぼ線形にレイテンシが増大する。

```python
list_people()            # 全社員を SELECT → Python オブジェクト化
list_person_skills()     # 全スキルアサインを SELECT
list_interaction_events() # 全インタラクション履歴を SELECT
```

レコメンド計算（`services/api/app/application/recommendations.py`）も
Python 側でフィルタリングしているため同様に O(n) で重くなる。

### 目安

| 社員数 | レイテンシ目安 | 状態 |
|--------|--------------|------|
| 〜300人 | < 100ms | 快適 |
| 〜1,000人 | 200〜500ms | やや遅い |
| 3,000人以上 | 1秒〜 | 要対応 |
| 数万人 | タイムアウト | アーキテクチャ変更必須 |

---

## 対応トリガーと対応内容

### トリガー 1：パイロットで 500人超の実データを投入するとき

**Phase 1 を実施する（工数目安：1〜2週間）**

- `list_people()` 等を組織スコープ付きクエリに変更
  - `WHERE primary_organization_unit_id = :my_org` を SQL 側に落とす
- 以下のインデックスを追加
  ```sql
  CREATE INDEX ix_people_org ON people(primary_organization_unit_id);
  CREATE INDEX ix_person_skills_person ON person_skills(person_id);
  CREATE INDEX ix_interactions_person ON interaction_events(person_id);
  CREATE INDEX ix_rel_profiles_pair ON relationship_profiles(person_a_id, person_b_id);
  ```
- レコメンドのフィルタを SQL JOIN に移行

**期待効果：現状の 10〜50 倍のデータ量に耐えられる**

---

### トリガー 2：全社展開が承認されたとき

**Phase 2 を実施する（工数目安：2〜3週間）**

- `recommendations` テーブルを追加し、バッチで事前計算して保存
  ```sql
  CREATE TABLE recommendations_cache (
    person_id UUID,
    target_id UUID,
    category TEXT,
    score FLOAT,
    reason_code TEXT,
    computed_at TIMESTAMPTZ
  );
  ```
- 夜間バッチジョブでスコア計算 → キャッシュ書き込み
- リクエスト時は `SELECT * FROM recommendations_cache WHERE person_id = :me` のみ

**期待効果：レコメンド取得が DB 参照のみになりリクエストが < 50ms に**

---

### トリガー 3：同時接続が 50人超え始めたとき

**Phase 3 を実施する（工数目安：1週間）**

- Redis でマスタキャッシュ（スキル一覧・組織一覧・人物基本情報）
- PostgreSQL 本番移行 ＋ Read Replica 構成
- uvicorn workers 数を CPU コア数に合わせて調整

---

## 実装時の注意点

新しいリポジトリメソッドを追加するときは、以下を自問すること：

> **「このメソッドは全行ロードしているか？」**
> → 全行ロードなら、WHERE 句か LIMIT を SQL 側に入れることを検討する。

スカウト検索（`list_people_with_public_skill`）や
プロフィール閲覧（`list_recent_viewers`）は
すでに絞り込みクエリになっているので参考にすること。

---

## 参照

- 現在のリポジトリ実装: `services/api/app/infrastructure/persistence/repositories.py`
- 現在のレコメンド実装: `services/api/app/application/recommendations.py`
- DB モデル: `docs/architecture/data-model.md`
