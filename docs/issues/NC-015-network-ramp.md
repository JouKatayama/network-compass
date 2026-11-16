# NC-015 — New Joiner Network Ramp v0.1

| 項目 | 内容 |
|------|------|
| ステータス | OPEN |
| 優先度 | HIGH |
| 種別 | Feature |
| 作成日 | 2026-08-10 |
| 担当 | TBD |
| 依存 | NC-011, NC-014 |

---

## 背景・目的

新入社員（Graduate / Experienced）は、入社直後のネットワーキングにおいて独特の課題を抱えている。誰に話しかければよいかわからず、社内ネットワークの構築が遅れがちになる。

本イシューでは、入社フェーズに応じたガイダンスとレコメンデーションを提供する **Network Ramp** 機能を実装する。ユーザーの入社日数・関係構築状況を元にフェーズを判定し、最適な「次の一手」を提示することで、新入社員のネットワーキング定着を支援する。

---

## ドメイン知識・前提

### ジャーニー定義（`docs/domain/network-ramp.md` より）

| 採用区分 | フェーズ順 |
|----------|-----------|
| GRADUATE | BELONG → LEARN_CONNECT → EXPAND → ACTIVATE |
| EXPERIENCED | LAND_CONNECT → EXPAND → ACTIVATE |

### 既存フィールド

- `Person.hire_type` : `GRADUATE` / `EXPERIENCED` / `OTHER`
- `Person.joined_at` : 入社日（date）
- `RecommendationCategory` enum: `RAMP`・`WELCOME` は既定義済み

---

## スコープ

### IN SCOPE（本イシュー）

- フェーズ判定ロジック（`RampEngine`）
- RAMP レコメンデーション生成
- API エンドポイント `GET /api/v1/me/network-ramp`
- ホーム画面への RAMP レコメンデーション表示
- `/ramp` ページ（`NetworkRampView`）

### OUT OF SCOPE（後続イシューへ先送り）

- WELCOME レコメンデーション UI（NC-016+ で対応）
- 機械学習ベースのランキング

---

## 機能仕様

### 1. 対象ユーザー（Eligibility）

以下を **すべて** 満たすユーザーが対象：

```
hire_type IN {GRADUATE, EXPERIENCED}
AND joined_at >= (today - 365 days)
```

条件を満たさない場合は `eligible: false` を返し、UI にはセクションを表示しない。

---

### 2. フェーズ判定ルール

#### 用語定義

- `days_since_join` : `today - joined_at` の日数（整数）
- `active_relationship_count` : `RelationshipProfile.state IN {ACTIVE, CLOSE}` であるプロフィール数

#### Graduate フェーズ

| フェーズ | 条件 |
|----------|------|
| `BELONG` | `days_since_join < 30` |
| `LEARN_CONNECT` | `30 ≤ days_since_join < 90` AND `active_relationship_count < 5` |
| `EXPAND` | `90 ≤ days_since_join < 180` OR `active_relationship_count ∈ [5, 10)` |
| `ACTIVATE` | `days_since_join ≥ 180` AND `active_relationship_count ≥ 5` |

> NOTE: LEARN_CONNECT → EXPAND への遷移は、日数・関係数のどちらか先に達した条件で判定する。EXPAND の OR 条件はフェーズをスキップさせないための設計。

#### Experienced フェーズ

| フェーズ | 条件 |
|----------|------|
| `LAND_CONNECT` | `days_since_join < 30` |
| `EXPAND` | `30 ≤ days_since_join < 90` |
| `ACTIVATE` | `days_since_join ≥ 90` AND `active_relationship_count ≥ 3` |

---

### 3. RAMP レコメンデーション

新入社員（対象ユーザー）向けに **最大 3 件** を返す。

#### 候補条件

現在のユーザーとの間に「意味のある関係」がない人：
- `RelationshipProfile` が存在しない、または `profile.state == NEW`

#### スコアリング

```
score = same_org_unit × 3
      + shared_community × 2
      + popular_connector_bonus × 1
```

- `same_org_unit` : 同一組織単位に属する場合 1、それ以外 0
- `shared_community` : 共通コミュニティ数（整数）
- `popular_connector_bonus` : 候補者が `ACTIVE` or `CLOSE` の関係を 5 件以上持つ場合 1

#### レコメンデーション属性

| フィールド | 値 |
|-----------|-----|
| `type` | `RecommendationType.RAMP` |
| `reason_codes` | `ORG_PROXIMITY` / `COMMON_COMMUNITY` / `MUTUAL_CONNECTION` |
| 最大件数 | 3 |

---

### 4. WELCOME レコメンデーション（既存社員向け）

> **注意**: WELCOME レコメンデーションの UI 実装は本イシューのスコープ外（NC-016+ で対応）。  
> ドメインロジック・API レスポンスへの含有は実装する。

#### 表示条件

```
hire_type == OTHER OR days_since_join >= 365
```

#### 候補条件

- `joined_at >= (today - 90 days)` の新入社員
- `hire_type IN {GRADUATE, EXPERIENCED}`
- 現在のユーザーとの間に意味のある関係がない

#### レコメンデーション属性

| フィールド | 値 |
|-----------|-----|
| `type` | `RecommendationType.WELCOME` |
| `reason_codes` | `ORG_PROXIMITY` |
| 最大件数 | 2 |

---

### 5. API エンドポイント

#### リクエスト

```
GET /api/v1/me/network-ramp
Authorization: Bearer <token>
```

#### レスポンス（対象ユーザー）

```json
{
  "eligible": true,
  "phase": "BELONG",
  "phaseLabel": "所属フェーズ",
  "recommendations": [
    {
      "personId": "...",
      "type": "RAMP",
      "reasonCodes": ["ORG_PROXIMITY", "COMMON_COMMUNITY"],
      "score": 5
    }
  ],
  "insight": "今週、チームの誰かに話しかけてみましょう"
}
```

#### レスポンス（非対象ユーザー）

```json
{
  "eligible": false,
  "phase": null,
  "phaseLabel": null,
  "recommendations": [],
  "insight": null
}
```

#### フェーズラベル一覧

| フェーズ | phaseLabel |
|----------|-----------|
| `BELONG` | 所属フェーズ |
| `LEARN_CONNECT` | 学び・つながりフェーズ |
| `EXPAND` | 拡張フェーズ |
| `ACTIVATE` | 活性化フェーズ |
| `LAND_CONNECT` | 定着・つながりフェーズ |

#### インサイトテキスト例

| フェーズ | insight |
|----------|---------|
| `BELONG` | 今週、チームの誰かに話しかけてみましょう |
| `LEARN_CONNECT` | 週に 1 人、新しい人とつながることを目標にしてみましょう |
| `EXPAND` | プロジェクト外の人にも声をかけてみましょう |
| `ACTIVATE` | あなたのネットワークを活かして、誰かの橋渡しをしてみましょう |
| `LAND_CONNECT` | まずはチームメンバーに挨拶してみましょう |

---

### 6. UI 変更

#### ホーム画面

- 対象ユーザー（`eligible: true`）のホーム画面に **RAMP レコメンデーションセクション** を表示する
- RECONNECT セクションの前、または代わりに表示する（UX チームと要調整）
- 非対象ユーザーには表示しない

#### `/ramp` ページ

- `NetworkRampView` コンポーネントを新規作成
- フェーズバッジ・インサイトテキスト・レコメンデーションカードを表示
- 対象外ユーザーがアクセスした場合はホームへリダイレクト

---

## テストペルソナ

| ペルソナ | hire_type | 入社日数 | 想定フェーズ |
|---------|-----------|----------|------------|
| P201 | GRADUATE | 約 30 日 | LEARN_CONNECT |
| P202 | EXPERIENCED | 約 45 日 | EXPAND |

---

## 受け入れ基準

| # | 基準 |
|---|------|
| AC-1 | `hire_type` が `GRADUATE` または `EXPERIENCED` かつ `joined_at` が 365 日以内のユーザーに対して `eligible: true` が返る |
| AC-2 | 上記以外のユーザーに対して `eligible: false`・`phase: null`・`recommendations: []` が返る |
| AC-3 | P201（Graduate, 約 30 日）のフェーズが `LEARN_CONNECT` と判定される |
| AC-4 | P202（Experienced, 約 45 日）のフェーズが `EXPAND` と判定される |
| AC-5 | RAMP レコメンデーションが最大 3 件、スコア降順で返る |
| AC-6 | RAMP レコメンデーションに既に `ACTIVE`/`CLOSE` な関係の相手が含まれない |
| AC-7 | ホーム画面で対象ユーザーに RAMP セクションが表示される |
| AC-8 | `/ramp` ページが `NetworkRampView` を正しく描画する |

---

## 参照ドキュメント

- `docs/domain/network-ramp.md` — ジャーニー・フェーズ定義（frozen spec）
- `docs/exec-plans/active/NC-015.md` — 実装計画
- NC-011: インタラクション記録
- NC-014: リコネクト機能
