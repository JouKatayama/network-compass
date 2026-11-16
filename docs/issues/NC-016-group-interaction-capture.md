# NC-016 — グループ・インタラクション記録 v0.1

| 項目 | 内容 |
|------|------|
| ステータス | COMPLETED 2026-08-10 |
| 優先度 | MEDIUM |
| 種別 | Feature / Enhancement |
| 作成日 | 2026-08-10 |
| 担当 | TBD |
| 依存 | NC-011 完了 |

---

## 背景・目的

NC-011 では 1 対 1 のインタラクション記録を実装した。しかし実際の職場では、チームミーティング・ランチ・勉強会など **複数人が同時に参加する場面** でインタラクションが発生することが多い。

現在の実装では `participantIds = {currentPersonId, otherPersonId}` と `conversationParticipantCount = 2` がハードコードされており、グループ記録ができない。

本イシューでは、**3〜6 名のグループインタラクション**（現在ユーザー + 最大 5 名）を 1 回の操作で記録できるよう API と UI を拡張する。

---

## ドメイン知識・前提

### 既存ドメインモデル（変更なし）

- `InteractionEvent.participantIds`: `set[UUID]` — 複数人を保持できる設計は実装済み
- `InteractionEvent.conversationParticipantCount`: `int` — 会話の参加者総数
- 上記フィールドは NC-011 時点では常に `{currentPersonId, otherPersonId}` と `2` が設定されていた

### 後続処理（変更なし）

- `InteractionEvent` が保存された後、`RelationshipDerivationService` が呼ばれ、ペア単位で `RelationshipProfile` を作成・更新する

---

## スコープ

### IN SCOPE（本イシュー）

- API リクエストスキーマの変更（`other_person_id` → `other_person_ids`）
- バックワード互換性の維持（`other_person_id` を単一フィールドとして引き続き受け付ける）
- グループインタラクションの `InteractionEvent` 生成
- グループ全ペアに対する `RelationshipProfile` 導出・Upsert
- キャプチャドロワーの複数人選択 UI

### OUT OF SCOPE

- グループチャット・スレッドのような非同期コミュニケーション記録
- 7 名以上の大人数インタラクション記録

---

## 機能仕様

### 1. API 変更

#### Before（NC-011）

```json
POST /api/v1/me/interactions
{
  "other_person_id": "uuid-A",
  "interaction_type": "COFFEE_CHAT",
  "occurred_at": "2026-08-10",
  "client_request_id": "idempotency-key"
}
```

#### After（NC-016）

```json
POST /api/v1/me/interactions
{
  "other_person_ids": ["uuid-A", "uuid-B", "uuid-C"],
  "interaction_type": "MEETING",
  "occurred_at": "2026-08-10",
  "client_request_id": "idempotency-key"
}
```

#### バックワード互換性

- `other_person_id`（単数形）と `other_person_ids`（複数形）の **両方** を受け付ける
- `other_person_id` が指定された場合、内部的に `other_person_ids = [other_person_id]` として処理する
- `other_person_id` は **deprecated** としてドキュメントに明記するが、本イシューでは削除しない

#### バリデーションルール

| ルール | 詳細 |
|--------|------|
| 最小件数 | `other_person_ids` は 1 要素以上 |
| 最大件数 | `other_person_ids` は 5 要素以下（合計参加者数: 最大 6 名） |
| 存在確認 | 各 UUID が `Person` として DB に存在すること |
| 自己参照禁止 | 各 UUID が現在ユーザーの ID と異なること |
| 重複禁止 | `other_person_ids` 内に重複する UUID がないこと |

バリデーション違反時のレスポンス: `422 Unprocessable Entity`（詳細メッセージ付き）

---

### 2. ドメイン変更

#### `CaptureInteractionCommand`

```python
# Before
@dataclass
class CaptureInteractionCommand:
    current_person_id: UUID
    other_person_id: UUID          # 単一
    interaction_type: InteractionType
    occurred_at: date
    client_request_id: str

# After
@dataclass
class CaptureInteractionCommand:
    current_person_id: UUID
    other_person_ids: tuple[UUID, ...]   # 複数（1〜5 要素）
    interaction_type: InteractionType
    occurred_at: date
    client_request_id: str
```

- `tuple` を使用することで不変性を保証する
- 要素数の事前バリデーション（1〜5）は Application 層で行う

---

### 3. InteractionEvent 生成

```python
event = InteractionEvent(
    id=new_uuid(),
    participant_ids={current_person_id} | set(other_person_ids),  # 全参加者の和集合
    conversation_participant_count=len(other_person_ids) + 1,
    interaction_type=command.interaction_type,
    occurred_at=command.occurred_at,
)
```

- `InteractionEvent` は **1 件** のみ生成する（グループ人数に関わらず）
- `conversationParticipantCount` は実際の参加者数（現在ユーザー含む）

---

### 4. RelationshipProfile 導出

`InteractionEvent` 保存後、現在ユーザーと各 `otherPersonId` のペアごとに独立して `RelationshipDerivationService` を実行する：

```python
for other_person_id in command.other_person_ids:
    derivation_service.derive_and_upsert(
        person_id=command.current_person_id,
        other_person_id=other_person_id,
        events=relevant_events,
    )
```

- グループ内の **他の参加者同士**（例: B と C の関係）は派生させない（現在ユーザーが直接関与するペアのみ）
- 既存の `RelationshipProfile` がある場合は Upsert（新規または更新）

---

### 5. 冪等性キー（変更なし）

```
idempotency_key = f"{current_person_id}:{client_request_id}"
```

- 同一キーで 2 回リクエストが来た場合、2 件目は無視して 1 件目と同じレスポンスを返す
- グループ人数が変わっても同一 `client_request_id` なら冪等性が適用される

---

### 6. UI — キャプチャドロワーの複数人選択

#### 変更箇所

**ファイル**: `services/web/src/components/CaptureDrawer.tsx`（既存ファイルを修正）

#### 変更内容

| 項目 | Before | After |
|------|--------|-------|
| 相手選択 | 1 人をラジオボタン/テキストフィールドで選択 | チェックボックスリストで複数選択（最大 5 名） |
| 選択人数表示 | なし | 「選択中: n 名」のカウンター表示 |
| 送信ボタン | 常時 or 1 名選択後に活性化 | 1〜5 名選択時に活性化 |
| バリデーション | なし | 5 名超選択時にチェックボックスを無効化 + ツールチップ表示 |

#### UX 要件

- 既に `ACTIVE`/`CLOSE` の関係にある人物もリストに表示する（記録は可能）
- 検索フィールドで候補者をフィルタリングできる
- 選択済みの人物をチェック状態で視覚的に識別できる

---

## 受け入れ基準

| # | 基準 |
|---|------|
| AC-1 | `other_person_ids` に 2 名を指定してリクエストすると、`participantIds` が 3 名分（自分 + 2 名）の `InteractionEvent` が 1 件生成される |
| AC-2 | 生成された `InteractionEvent.conversationParticipantCount` が `len(other_person_ids) + 1` に等しい |
| AC-3 | 各ペア（現在ユーザー ↔ 各 otherPersonId）に対して `RelationshipProfile` が独立して Upsert される |
| AC-4 | `other_person_ids` が 6 要素以上の場合 `422` が返る |
| AC-5 | `other_person_id`（単数形）を使った既存リクエストが引き続き正常に処理される |
| AC-6 | キャプチャドロワーで最大 5 名を選択して送信できる |

---

## 参照ドキュメント

- `docs/exec-plans/active/NC-016.md` — 実装計画
- NC-011: 1 対 1 インタラクション記録（前提実装）
