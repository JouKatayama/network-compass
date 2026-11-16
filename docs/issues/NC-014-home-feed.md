# NC-014 — Home 画面拡充 v0.1（ネットワーク更新 + 短いインサイト）

## 概要

Home 画面に 2 つの新セクションを追加し、ユーザーが自分のネットワーク状態をひと目で把握できるようにする。

- **ネットワーク更新**: 直近のインタラクション記録・関係性変化を最大 5 件表示
- **短いインサイト**: ネットワーク全体の健全性を 1 文で要約したカード

## 背景

現在の Home 画面（`apps/web/features/home/home-screen.tsx`）は `GET /api/v1/me/recommendations` が返す RECONNECT / DISCOVER カードを 2 セクション表示するのみで、ユーザーは「自分のネットワークが今どういう状態か」を知る手段がない。NC-014 はこのギャップを埋める最初のステップとして、既存データ（`InteractionEvent` / `RelationshipProfile`）から導出できる情報を Home 画面に追加する。

## スコープ

### 追加するもの

#### 1. ネットワーク更新（最大 5 件）

以下 3 ソースからイベントを収集し、新しい順に並べて最大 5 件を返す。

| ソース | 条件 | ラベル |
|---|---|---|
| `InteractionEvent` | 現在のユーザーが作成者かつ過去 14 日以内 | 「X さんと交流しました」 |
| `RelationshipProfile` | `state == RECONNECTED` かつ `calculated_at` が 30 日以内 | 「X さんと再びつながりました」 |
| `RelationshipProfile` | `state == DORMANT` かつ `last_meaningful_interaction_at` が 30〜90 日前 | 「X さんとの関係に変化がありました」 |

#### 2. 短いインサイト（1 枚のカード）

現在のユーザーに関わる `RelationshipProfile` 全件から以下を計算する。

- `active_count` = state が `ACTIVE` または `CLOSE` のプロフィール数
- `dormant_count` = state が `DORMANT` のプロフィール数

表示テキストの決定ロジック（優先順）:

1. `active_count > 0` → 「現在、{active_count} 人と活発につながっています」
2. `dormant_count > 3` → 「休眠中のつながりが {dormant_count} 件あります。RECONNECT 推薦を参考にしてみましょう」
3. それ以外 → 「ネットワークを記録して、より良い提案を受けましょう」

#### 3. 新規 API エンドポイント

**`GET /api/v1/me/home-feed`**

レスポンスボディ:

```json
{
  "networkUpdates": [
    {
      "type": "INTERACTION_RECORDED | RELATIONSHIP_RECONNECTED | RELATIONSHIP_DORMANT",
      "person": {
        "personId": "uuid",
        "displayName": "string",
        "role": "string | null",
        "avatarUrl": "string | null"
      },
      "occurredAt": "2026-08-01T10:00:00Z",
      "label": "string"
    }
  ],
  "insight": {
    "text": "string",
    "activeCount": 3,
    "dormantCount": 1
  }
}
```

- `networkUpdates` は 0〜5 件（0 件も有効）
- 他エンドポイントと同様にペルソナヘッダー必須
- エラーレスポンス: 401（ペルソナ不明）、422（バリデーション違反）、500（内部エラー）

#### 4. フロントエンド変更

`apps/web/features/home/home-screen.tsx` に以下を追加する。

- **「最近の動き」セクション**: Recommendations セクションの下に配置。`networkUpdates` が 0 件の場合は非表示。
- **インサイトカード**: ページ最下部に配置。データ取得完了後は常に表示。

### スコープ外

- リアルタイムプッシュ通知
- グラフベースの変化検知
- 関係性状態の履歴保存

## 受け入れ基準

**AC-1**: `GET /api/v1/me/home-feed` は `networkUpdates`（0〜5 件）と `insight` を含む 200 レスポンスを返す。

**AC-2**: `networkUpdates` の並び順は `occurredAt` の降順（最新が先頭）である。

**AC-3**: `insight.text` は定義された 3 パターンのいずれか 1 つの文字列であり、`active_count` / `dormant_count` の計算値に応じて正しく選択される。

**AC-4**: レスポンス JSON に数値スコア（`strength_score` 等）や内部フィールド名が漏出しない。

**AC-5**: Home 画面に「最近の動き」セクション（0 件なら非表示）とインサイトカードが表示される。

**AC-6**: ruff / mypy / pytest / tsc / eslint / prettier / vitest / next build のすべての品質ゲートが通過する。

## 関連ファイル（現状）

| パス | 役割 |
|---|---|
| `apps/web/features/home/home-screen.tsx` | Home 画面コンポーネント |
| `services/api/app/api/routes/recommendations.py` | 既存推薦エンドポイント（実装参考） |
| `services/api/app/domain/` | ドメインモデル群 |
| `services/api/app/infrastructure/persistence/repositories.py` | SQLAlchemy リポジトリ |
