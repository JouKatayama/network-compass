# NC-013 — DISCOVER 推薦 v0.1

**ステータス:** Active — NC-012 RECONNECT スライスの基盤を引き継ぐ。

NC-012 で実装した「再びつながりたい人（RECONNECT）」に続き、ホーム画面に第2の推薦セクションを追加する。DISCOVER は、現在の利用者がまだ深くつながっていない相手を発見するための推薦カテゴリであり、共通のプロジェクト参加・コミュニティ所属・公開活動、および相互つながり（2-hop 経路）をシグナルとして使う。

参照すべき凍結済み仕様:

- `docs/product/mvp-scope.md`（ホームは P0。「otherwise would not have happened」な接点を生む）
- `docs/domain/recommendation-model.md`（DISCOVER: 共通性・アクセスしやすさ・2-hop 経路、相互つながり経由の紹介を優先）
- `docs/product/product-principles.md`（ランキング・CRM ではない）
- `docs/architecture/api-contracts.md`
- `docs/architecture/privacy-security.md`

---

## スコープ

### バックエンド

**`DiscoverEngine`**（純粋ドメイン、I/O なし）を `app/domain/discover_engine.py` に新規作成する。全人物 ID・全 `RelationshipProfile`・人物別コンテキストマップを受け取り、スコア降順で最大 `limit` 件の DISCOVER `Recommendation` を返す。

#### 資格判定

ある人物 `other` が DISCOVER 候補になる条件:

1. 本人（`current_person`）ではないこと。
2. `(current_person, other)` ペアの `RelationshipProfile` が存在する場合、その `state` が `ACTIVE / CLOSE / RECONNECTED / DORMANT` のいずれでもないこと。  
   （DORMANT は RECONNECT 対象。ACTIVE / CLOSE / RECONNECTED はすでに深いつながり。）  
   加えて、`state == WEAK` かつ `historical_depth >= 0.3` の場合も除外（RECONNECT 対象に重複するため）。
3. 下記スコアが `1.0 以上`であること、または同じ直属組織ユニット（ORG_PROXIMITY パス、スコア 0.5）であること。

#### スコアリング式

```
shared_projects    = |current.project_ids  ∩ other.project_ids|
shared_communities = |current.community_ids ∩ other.community_ids|  ※離脱済み除外
shared_activities  = |current.activity_ids  ∩ other.activity_ids|   ※非 PRIVATE のみ
mutual_connections = 両者と ACTIVE/CLOSE なプロフィールを持つ人物の数

base_score    = shared_projects × 3 + shared_communities × 2 + shared_activities × 1
mutual_bonus  = min(mutual_connections, 3) × 2
discover_score = float(base_score + mutual_bonus)
```

ORG_PROXIMITY パスのスコア = 0.5（共通コンテキストなし・同組織ユニットのみ）。

#### 理由コード（最初に一致したものを使用）

| 優先順 | 条件 | `reasonCode` | 日本語テキスト |
|---|---|---|---|
| 1 | `mutual_connections > 0` | `MUTUAL_CONNECTION` | 共通のつながりを通じて知り合えます |
| 2 | `shared_projects > 0` または `shared_activities > 0` | `COMMON_ACTIVITY` | 共通の活動やプロジェクトがあります |
| 3 | `shared_communities > 0` | `COMMON_COMMUNITY` | 同じコミュニティのメンバーです |
| 4 | 同一組織ユニット（その他なし） | `ORG_PROXIMITY` | 同じ組織にいます |

#### `PersonContextSet` データクラス（`discover_engine.py` 内）

```python
@dataclass(frozen=True, slots=True)
class PersonContextSet:
    project_ids: frozenset[UUID]       # プロジェクト参加（全期間）
    community_ids: frozenset[UUID]     # コミュニティ所属（left_at is None のみ）
    activity_ids: frozenset[UUID]      # 公開活動（visibility != PRIVATE のみ）
    org_unit_id: UUID | None
```

#### `RecommendationFactReader` Protocol 拡張

`app/application/recommendations.py` の既存 Protocol に 3 メソッドを追加:

```python
def list_project_participations(self) -> tuple[ProjectParticipation, ...]: ...
def list_community_memberships(self)  -> tuple[CommunityMembership, ...]:  ...
def list_person_activities(self)      -> tuple[PersonActivity, ...]:        ...
```

#### `PersonalRecommendationQueryService` 拡張

- ファクトリーデータから `dict[UUID, PersonContextSet]` を構築する  
  モジュールレベルの `_build_context()` ヘルパーを追加する。
- `DiscoverEngine.discover(...)` を呼び出し、RECONNECT と同じ `limit=3` で最大 3 件を取得。
- 人物アイデンティティ（display_name・role・組織・avatar）でエンリッチ。
- 戻り値: `(*reconnect_results, *discover_results)` の順でまとめた tuple。

#### `SqlAlchemyFactRepository` への追加

上記 3 メソッドを実装。既存の `to_domain()` パターンに従う。

---

### フロントエンド

`apps/web/features/home/home-screen.tsx` で `items` をカテゴリ別にグループ化し、2 つのセクションを描画する:

| セクション | 表示条件 | 見出し |
|---|---|---|
| RECONNECT | items あり | 再びつながりたい人 |
| DISCOVER  | items あり | 新しくつながれそうな人 |

各セクションはアイテムが 0 件の場合に非表示（空セクションを表示しない）。  
どちらも 0 件の場合、既存の空状態 UI をそのまま使用する。  
セクション見出しのスタイル（`.rec-section-heading`）を `globals.css` に追加する。

---

## このスライスの対象外

- KEEP_IN_TOUCH / RAMP / WELCOME / INTRODUCE カテゴリ。
- 推薦のフィードバック（「後で」「興味なし」・クールダウン期間・抑制）。
- ネットワーキング嗜好軸（explorationPreference・depthPreference 等）。
- New Joiner Network Ramp コンテンツ。
- 紹介依頼フロー（相互つながりを経由した面識仲介 UI）。
- スコア・理由パスの数値をユーザーに公開することは一切しない。
- ホームのネットワーク更新フィード・短いインサイトパネル。

---

## 変更対象ファイル

| ファイル | 変更種別 |
|---|---|
| `services/api/app/domain/discover_engine.py` | 新規: `PersonContextSet`・`DiscoverEngine` |
| `services/api/app/application/recommendations.py` | Protocol 拡張・QueryService 拡張 |
| `services/api/app/infrastructure/persistence/repositories.py` | 3 メソッド追加 |
| `services/api/tests/domain/test_discover_engine.py` | 新規: ユニットテスト 16 件 |
| `services/api/tests/api/test_recommendations.py` | 統合テスト 3 件追加 |
| `apps/web/features/home/home-screen.tsx` | 2 セクション構成に変更 |
| `apps/web/app/globals.css` | セクション見出しスタイル追加 |
