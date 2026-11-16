# NC-032 — RECONNECT: 価値の高い Dormant Tie の視覚的優先度付け v0.1

**ステータス:** SPEC  
**優先度:** High（Phase 2 第2スライス残項目）  
**種別:** Feature / Phase 2 — Relationship Intelligence (Which dormant ties are valuable?)  
**作成日:** 2026-08-12  
**関連画面/機能:** ホーム画面 RECONNECT推薦カード

---

## 背景・目的

Phase 2 の問い「**どの Dormant Tie を再接続すべき？**」に答える。  
現在の RECONNECT 推薦には `reasonText`（例: 「以前、深くつながっていた方です」）があるが、
「この関係がどれほど価値のある関係だったか」が視覚的に一目でわからない。  
`historicalDepth`（関係の歴史的深さ: 0.0–1.0）は推薦エンジンで計算・スコアリングに使用されているが、
API レスポンスには含まれていない。これを公開し、深い関係に「以前、深い関係でした」バッジを表示する。

---

## スコープ

### 変更内容

#### バックエンド

**`domain/recommendation.py`**
- `Recommendation` dataclass に `historical_depth: float = 0.0` フィールドを追加

**`domain/recommendation_engine.py`**
- `Recommendation` 生成時に `historical_depth=profile.historical_depth` を設定

**`models/recommendations.py`**
- `RecommendationSchema` に `historical_depth: float = Field(0.0, ge=0.0, le=1.0)` を追加

**`api/routes/recommendations.py`**
- `RecommendationSchema` 生成時に `historical_depth=item.recommendation.historical_depth` を追加

#### フロントエンド

**`lib/api/generated/types.gen.ts`**
- `RecommendationSchema` 型に `historicalDepth?: number | null` を追加

**`features/home/home-screen.tsx`**
- `ReconnectCard` に「深い関係」バッジを追加
  - `historicalDepth >= 0.7`（`_DEEP_RELATIONSHIP_DEPTH` と同じ閾値）: 「以前、深い関係でした」バッジを表示
  - それ以外: バッジなし
  - バッジは NC-030 の `rec-timing-badge` と同じスタイル行に並べて表示

**`app/globals.css`**
- `.rec-depth-badge` を追加（紫系のピル型バッジ）

### 対象外

- RECONNECT カードの表示順変更（バックエンドの `score` ソートが既に historicalDepth を最大重みで使用）
- DISCOVER 推薦への適用（別チケット）

---

## 受け入れ条件

- [ ] `GET /api/v1/me/recommendations` のレスポンスに `historicalDepth` フィールドが含まれる（0.0–1.0）
- [ ] `historicalDepth >= 0.7` の RECONNECT カードに「以前、深い関係でした」バッジが表示される
- [ ] バッジが `rec-timing-badge` と自然に並んで表示される
- [ ] `mypy PASS`、`tsc --noEmit PASS`、既存 pytest PASS

---

## 変更対象ファイル

| ファイル | 変更種別 |
|---|---|
| `services/api/app/domain/recommendation.py` | 修正（`historical_depth` フィールド追加） |
| `services/api/app/domain/recommendation_engine.py` | 修正（`historical_depth` 設定） |
| `services/api/app/models/recommendations.py` | 修正（スキーマフィールド追加） |
| `services/api/app/api/routes/recommendations.py` | 修正（シリアライズ追加） |
| `apps/web/lib/api/generated/types.gen.ts` | 修正（型追加） |
| `apps/web/features/home/home-screen.tsx` | 修正（深い関係バッジ追加） |
| `apps/web/app/globals.css` | 修正（`.rec-depth-badge` 追加） |

---

## 参照仕様

- `docs/product/future-vision-human-compatibility-engine.md` — Phase 2: 「どの Dormant Tie を再接続すべき？」
- 既存: `services/api/app/domain/recommendation_engine.py` — `_DEEP_RELATIONSHIP_DEPTH = 0.7`
