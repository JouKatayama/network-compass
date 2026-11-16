# NC-018 — 推薦フィードバック記録 v0.1

| 項目 | 内容 |
|------|------|
| ステータス | OPEN |
| 優先度 | HIGH |
| 種別 | Feature / Phase 2 基盤 |
| 作成日 | 2026-08-12 |
| 担当 | TBD |
| 依存 | NC-012 完了、NC-013 完了 |

---

## 背景・目的

NC-012 の「スコープ外」に明示されていた「later / not now フィードバック」を実装する。

`docs/product/future-vision-human-compatibility-engine.md` §11 は、現行 MVP でも以下を保全するよう求めている。

```
recommendation exposure / feedback
user correction
```

これらは Phase 2 "Relationship Intelligence"（誰とつながるべき？なぜ今？）の出発点となる学習ラベルであり、データを取り逃がすと後から補完できない。

現時点では：

- ホーム画面・ディスカバー画面に推薦カードが表示されるが、「スキップ」「後で」「連絡した」といった行動の記録が一切ない
- 推薦エンジン (`RecommendationEngine`) は過去のフィードバックを参照しないため、同じ相手が毎回表示され続ける
- `recommendation-model.md` に定義されたクールダウン（約28日）や reason_code 別抑制が機能していない

本イシューでは、フィードバックを **不変の Fact** として記録するドメインモデル・永続層・API を実装し、推薦エンジンがクールダウンを反映するようにする。フィードバックを使ったランキング学習は本イシューの対象外。

---

## ドメイン知識・前提

### フィードバック種別

`recommendation-model.md` に言及された種別を以下のように定義する。

| FeedbackType | 意味 | 推薦抑制期間の目安 |
|---|---|---|
| `DISMISSED` | スキップ（理由なし） | 28日 |
| `SNOOZED` | 後で（"later"） | 60日 |
| `NOT_RELEVANT` | 今は関係ない（"not now"） | 90日 |
| `REDUCE_SIMILAR` | 同じ reason_code の推薦を減らす | 同 reason_code を180日 |
| `CONTACTED` | 連絡した（推薦に沿って行動した） | 28日（最も強いポジティブシグナル） |

`REDUCE_SIMILAR` は subject_person_id ではなく reason_code に対して適用される。

### InteractionEvent との関係

`CONTACTED` フィードバックは「接点の記録」ではない。

- ユーザーが「連絡した」と報告する **意図の宣言** であり、詳細は不明
- `InteractionEvent` の生成は行わない
- フィードバックとしてのみ記録する

実際の接点詳細は別途 `POST /api/v1/me/interactions` で記録する。

### 不変性

`RecommendationFeedbackEvent` は `InteractionEvent` と同じく不変の Fact とする。

- 記録後の変更・削除は行わない
- 誤操作時は新しいフィードバックを記録する（後続の方が優先される設計にはしない — 最初の記録を真とし、同一 `client_request_id` で冪等性を保証する）

---

## スコープ

### IN SCOPE（本イシュー）

- `RecommendationFeedbackEvent` ドメインモデルの追加
- `RecommendationFeedbackEvent` の SQLAlchemy モデル・マイグレーション
- `POST /api/v1/me/recommendations/feedback` エンドポイント
- 推薦エンジンのクールダウン反映（フィードバック履歴を参照して対象を除外）
- フロントエンドの推薦カードへのフィードバックアクション追加（Dismiss / Later / 連絡した）
- `REDUCE_SIMILAR` フィードバックによる reason_code 別抑制

### OUT OF SCOPE

- フィードバックを使ったスコアの機械学習・LLM 再ランキング（Phase 5）
- ユーザー向け「フィードバック履歴」表示 UI
- クロスユーザーの集計学習
- ネットワーキング preferences の UI（別イシュー）
- `exposure` ログ（推薦を見ただけの印象ログ）— Phase 2 後半で別途検討

---

## 機能仕様

### 1. ドメインモデル

**新規ファイル:** `services/api/app/domain/recommendation_feedback.py`

```python
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from app.domain.enums import RecommendationType
from app.domain.recommendation import RecommendationReasonCode


class RecommendationFeedbackType(StrEnum):
    DISMISSED = "DISMISSED"
    SNOOZED = "SNOOZED"
    NOT_RELEVANT = "NOT_RELEVANT"
    REDUCE_SIMILAR = "REDUCE_SIMILAR"
    CONTACTED = "CONTACTED"


@dataclass(frozen=True, slots=True)
class RecommendationFeedbackEvent:
    id: UUID
    current_person_id: UUID
    subject_person_id: UUID          # 推薦された相手
    category: RecommendationType
    reason_code: RecommendationReasonCode
    feedback_type: RecommendationFeedbackType
    occurred_at: datetime            # フィードバックを記録した日時
    client_request_id: str           # 冪等性キー
```

### 2. 永続層

**新規ファイル:** `services/api/app/infrastructure/persistence/models/recommendation_feedback.py`

```python
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.persistence.models.base import Base


class RecommendationFeedbackModel(Base):
    __tablename__ = "recommendation_feedback_events"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    current_person_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    subject_person_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    feedback_type: Mapped[str] = mapped_column(String(32), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    client_request_id: Mapped[str] = mapped_column(String(128), nullable=False)

    __table_args__ = (
        UniqueConstraint("current_person_id", "client_request_id", name="uq_feedback_idempotency"),
        Index("ix_feedback_current_person", "current_person_id", "occurred_at"),
    )
```

### 3. API エンドポイント

#### `POST /api/v1/me/recommendations/feedback`

**リクエスト:**

```json
{
  "subjectPersonId": "00000000-0000-0000-0000-000000000042",
  "category": "RECONNECT",
  "reasonCode": "BECOMING_DORMANT",
  "feedbackType": "DISMISSED",
  "clientRequestId": "a3f9d2c1-1234-5678-abcd-ef0123456789"
}
```

**バリデーション:**

| ルール | 内容 |
|---|---|
| `subjectPersonId` | 現在ユーザーの Person として DB に存在すること |
| `subjectPersonId` | 現在ユーザー自身でないこと |
| `feedbackType` | 列挙値のいずれかであること |
| `clientRequestId` | 同一キーの 2 回目は冪等処理（最初の記録と同じ 200 を返す） |

**レスポンス (201 Created):**

```json
{
  "feedbackId": "f7e8a9b0-0000-0000-0000-000000000001",
  "subjectPersonId": "00000000-0000-0000-0000-000000000042",
  "feedbackType": "DISMISSED",
  "occurredAt": "2026-08-12T10:30:00Z"
}
```

冪等処理時は `200 OK`、レスポンスボディは同じ。

**エラー:**

| コード | 条件 |
|---|---|
| `404 PERSON_NOT_FOUND` | `subjectPersonId` が存在しない |
| `400 SELF_FEEDBACK` | `subjectPersonId` が現在ユーザー自身 |
| `409 IDEMPOTENCY_CONFLICT` | 同一 `clientRequestId` で内容が異なるリクエスト |
| `422` | スキーマ違反 |

### 4. 推薦エンジンへの反映

**変更ファイル:** `services/api/app/application/recommendations.py`

`PersonalRecommendationQueryService.get_for_current_user()` 内で、推薦を生成した後にフィードバック履歴を参照し、クールダウン期間中の相手を除外する。

クールダウン判定ロジック（純粋関数として実装）:

```python
COOLDOWN_DAYS: dict[RecommendationFeedbackType, int] = {
    RecommendationFeedbackType.DISMISSED: 28,
    RecommendationFeedbackType.SNOOZED: 60,
    RecommendationFeedbackType.NOT_RELEVANT: 90,
    RecommendationFeedbackType.REDUCE_SIMILAR: 0,  # person ではなく reason_code に対して適用
    RecommendationFeedbackType.CONTACTED: 28,
}

def is_suppressed(
    feedback_events: list[RecommendationFeedbackEvent],
    candidate_person_id: UUID,
    candidate_reason_code: RecommendationReasonCode,
    now: datetime,
) -> bool:
    ...
```

**抑制ルール:**

- `DISMISSED / SNOOZED / NOT_RELEVANT / CONTACTED`: 対象 `subject_person_id` を N 日間除外
- `REDUCE_SIMILAR`: 対象 `reason_code` を使った全推薦を 180 日間除外（`subject_person_id` は問わない）
- 複数フィードバックがある場合は最も長いクールダウンを適用
- クールダウン計算はサーバー時刻基準（UTC）

### 5. フロントエンド — 推薦カードのアクション

**変更ファイル:** `apps/web/features/home/home-screen.tsx`（および関連コンポーネント）

推薦カードに3つのアクションを追加する。

| アクション | FeedbackType | 表示テキスト |
|---|---|---|
| 連絡した | `CONTACTED` | 連絡した ✓ |
| 後で | `SNOOZED` | 後で |
| 関係ない | `NOT_RELEVANT` | 今は関係ない |

UX 要件:
- フィードバック送信後、カードをアニメーションで非表示にする（推薦リストから除去）
- フィードバック送信はサイレント（成功 toast は不要。失敗時のみ軽量なエラー表示）
- 楽観的更新を使い、ネットワーク待ちを体感させない
- 「連絡した」はプライマリアクションとして視覚的に強調する

**変更ファイル:** `apps/web/lib/api/recommendations.ts`

```typescript
export async function postRecommendationFeedback(
  body: RecommendationFeedbackRequest,
  signal?: AbortSignal,
): Promise<RecommendationFeedbackResponse>
```

---

## 受け入れ基準

| # | 基準 |
|---|------|
| AC-1 | `POST /api/v1/me/recommendations/feedback` で `DISMISSED` を送信すると 201 が返り、DB に記録される |
| AC-2 | 同一 `clientRequestId` で 2 回リクエストすると 2 回目は 200 で同一 feedbackId が返る |
| AC-3 | 同一 `clientRequestId` で内容が異なるリクエストは 409 が返る |
| AC-4 | `DISMISSED` を送信した相手は次回 `GET /api/v1/me/recommendations` の結果に含まれない（28日以内） |
| AC-5 | `SNOOZED` を送信した相手は次回の推薦から除外される（60日以内） |
| AC-6 | `REDUCE_SIMILAR` を送信した後、同じ `reasonCode` の推薦が `GET /api/v1/me/recommendations` に含まれない |
| AC-7 | `CONTACTED` を送信した相手は次回推薦から除外される（28日以内） |
| AC-8 | フロントエンドの推薦カードで「後で」をクリックするとカードが消え、次回ページ表示で表示されない |
| AC-9 | フロントエンドの推薦カードで「連絡した」をクリックするとカードが消える |
| AC-10 | `subjectPersonId` が存在しない場合 404 が返る |
| AC-11 | `subjectPersonId` が現在ユーザー自身の場合 400 が返る |
| AC-12 | `demo_reset` 後にフィードバックデータがクリアされる（シンセティックデータのライフサイクルと一致） |
| AC-13 | 全品質ゲート通過（mypy, pytest, TSC）|

---

## 実装上の注意

- `RecommendationFeedbackEvent` は Raw Fact。Derived（推薦スコア・関係性強度等）に変換・集約しない
- クールダウン計算を `RecommendationEngine` ではなく Application 層（`PersonalRecommendationQueryService`）に置くことで、ドメインモデルの純粋性を保つ
- SQLAlchemy マイグレーションスクリプトは `services/api/alembic/` に追加する
- `demo_reset` エンドポイントが `recommendation_feedback_events` テーブルをクリアするよう更新する
- OpenAPI スキーマを再生成し `packages/contracts/openapi.json` を更新する

---

## 影響範囲

**Backend:**

- `services/api/app/domain/recommendation_feedback.py`（新規）
- `services/api/app/infrastructure/persistence/models/recommendation_feedback.py`（新規）
- `services/api/app/infrastructure/persistence/repositories.py`（`RecommendationFeedbackRepository` 追加）
- `services/api/app/api/routes/recommendations.py`（POST エンドポイント追加）
- `services/api/app/application/recommendations.py`（クールダウン反映）
- `services/api/alembic/`（マイグレーション追加）
- `services/api/app/api/routes/demo.py`（`demo_reset` の対象テーブル追加）
- `services/api/tests/domain/test_recommendation_feedback.py`（新規）
- `services/api/tests/api/test_recommendation_feedback.py`（新規）

**Frontend:**

- `apps/web/lib/api/recommendations.ts`（`postRecommendationFeedback` 追加）
- `apps/web/app/api/recommendations/feedback/route.ts`（Next.js proxy 新規）
- `apps/web/features/home/home-screen.tsx`（カードへのアクション追加）
- `apps/web/app/globals.css`（フィードバックボタンスタイル）

**Contracts:**

- `packages/contracts/openapi.json`（再生成）

---

## 参照ドキュメント

- `docs/domain/recommendation-model.md` — RECONNECT クールダウン定義、フィードバック種別の元定義
- `docs/product/future-vision-human-compatibility-engine.md` §11 — 現行 MVP での保全要件
- `docs/architecture/api-contracts.md` — エラーエンベロープ、冪等性ルール
- `docs/architecture/privacy-security.md` — Fact 保全原則
- NC-012 — 推薦エンドポイントの初期実装
- NC-013 — DISCOVER 推薦の実装
