# HC-001 — Phase 3: Project Compatibility — ProjectContext domain model + 候補スコアリング + UI v0.1

**ステータス:** 廃止済み（2026-11-09 / TSTE-005。ADR-011 により TSTE へ置き換え。relationship_strength を含む人物スコアリングは HC-R1 に抵触するため削除。置き換え先: TSTE-001〜TSTE-005）  
**優先度:** High（Phase 3 初回スライス）  
**種別:** Feature / Phase 3 — Project / Team Compatibility MVP  
**作成日:** 2026-08-12  
**関連画面/機能:** 新規 `/project` ページ、新規 API エンドポイント

---

## 背景・目的

Phase 3 の Hero Use Case 「**このプロジェクト、一緒にやるなら誰？**」の最初の垂直スライス。  
既存のスキルデータ（`PersonSkill`）・関係データ（`RelationshipProfile`）・拠点データ（`Person.location`）を組み合わせ、  
「必要なスキルを持ち、かつ自分との関係が強い人」を決定論的スコアで推薦する。

---

## スコープ

### 対象外
- ML / LLM によるスコアリング
- 相手側の希望（Mutual Fit）の考慮（v0.2 以降）
- 空き時間・アベイラビリティの考慮
- チーム編成（複数人の組み合わせ）の最適化

---

## スコアリングロジック（決定論的）

```
total_score = skill_score * 0.6
            + relationship_score * 0.3
            + location_score * 0.1

skill_score         = matched_skills / required_skills  (0.0–1.0)
relationship_score  = RelationshipProfile.relationship_strength  (0.0–1.0、なければ 0)
location_score      = 1.0 if preferred_location == person.location else 0.0
```

**フィルター条件:**
- `skill_score > 0`（最低1スキルマッチ必須）
- 自分自身は除外
- 上位 8 件を返す

**説明チップ:**
- スキルマッチ: 「スキル: [name1, name2] があります」
- 関係あり (strength >= 0.7): 「深いつながりがあります」
- 関係あり (strength >= 0.3): 「つながりがあります」
- 同一拠点: 「同じ拠点: [location]」

---

## 変更対象ファイル

### バックエンド（新規作成）
| ファイル | 内容 |
|---|---|
| `services/api/app/domain/project_compatibility_engine.py` | `ProjectContext`, `CandidateScore`, `ProjectCompatibilityEngine` |
| `services/api/app/application/project_compatibility.py` | `ProjectCompatibilityQueryService` |
| `services/api/app/models/project_compatibility.py` | Pydantic スキーマ |
| `services/api/app/api/routes/skills.py` | `GET /api/v1/skills` |

### バックエンド（修正）
| ファイル | 内容 |
|---|---|
| `services/api/app/api/routes/me.py` | `POST /api/v1/me/project-compatibility` 追加 |
| `services/api/app/api/router.py` | skills router 追加 |

### フロントエンド（新規作成）
| ファイル | 内容 |
|---|---|
| `apps/web/app/project/page.tsx` | `/project` ページ |
| `apps/web/app/api/skills/route.ts` | BFF プロキシ |
| `apps/web/app/api/project-compatibility/route.ts` | BFF プロキシ |
| `apps/web/lib/api/project-compatibility.ts` | fetch 関数 + 型 |

### フロントエンド（修正）
| ファイル | 内容 |
|---|---|
| `apps/web/features/shared/app-rail.tsx` | 「プロジェクト」ナビ追加 |
| `apps/web/lib/api/generated/types.gen.ts` | 型追加 |
| `apps/web/app/globals.css` | ページスタイル追加 |

---

## 受け入れ条件

- [ ] `GET /api/v1/skills` がスキル一覧を返す（200）
- [ ] `POST /api/v1/me/project-compatibility` が `requiredSkillIds` で候補を返す（200）
- [ ] スキルが0件マッチの人は候補に含まれない
- [ ] 各候補に `explanations` が含まれる
- [ ] `/project` ページでスキル選択 → 候補表示が動作する
- [ ] AppRail に「プロジェクト」ナビが追加される
- [ ] `mypy PASS`、`tsc --noEmit PASS`、`pytest PASS`
