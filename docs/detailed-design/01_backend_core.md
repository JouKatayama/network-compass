# 01 バックエンド中核（ネットワーキング）詳細設計

この章は、`services/api/app/` のうち、人どうしのつながりを扱う中核部分を、**コードの実際の動き**から書き起こしたものです。仕様書（docs/）に書かれた「あるべき姿」ではなく、コードが今していることを書きます。食い違いは 12 章にまとめます。

- 出典は `services/api/` からの相対パスと行番号で示します（例 `app/domain/relationship_engine.py:42`）。
- 永続化（ORM テーブル、起動、認証、マイグレーション）は別の章で扱います。ここでは、この章の処理が呼び出すリポジトリのメソッドだけを、必要な範囲で触れます。
- 調査時点のブランチは `feature/ui-redesign-v7`（コミット `cb01011`）です。

---

## 1. 範囲と構成

### 1.1 ファイル一覧

#### domain（純粋なドメイン。FastAPI・SQLAlchemy に依存しない。ただし `network_projection.py` は NetworkX を使う）

| ファイル | 役割 |
|---|---|
| `app/domain/__init__.py` | 主なドメイン型の再エクスポート |
| `app/domain/enums.py` | 関係状態・採用区分・推薦種別・交流の種類などの列挙 |
| `app/domain/value_objects.py` | UTC 正規化、文字列正規化、`PersonPair`、`Confidence`、`ExternalIdentifier` |
| `app/domain/entities.py` | 人・組織・コミュニティ・活動・スキル・プロジェクトなどの事実（ファクト） |
| `app/domain/interactions.py` | 交流イベント `InteractionEvent`（関係計算の元データ） |
| `app/domain/facts.py` | ファクト一式 `CanonicalFactSet`（デモ投入用） |
| `app/domain/relationships.py` | 関係の文脈・証拠の網羅率・関係プロファイル（派生データ） |
| `app/domain/relationship_config.py` | 関係モデルの定数一式 `RELATIONSHIP_MODEL_V1` |
| `app/domain/relationship_engine.py` | 交流イベントから関係プロファイル（強さ・状態など）を計算する |
| `app/domain/metrics_definitions.py` | 「活発」「再会」「再接続の時期」など指標の定義を一か所にまとめたもの |
| `app/domain/projections.py` | グラフ投影の値型（ノード・エッジ・クラスタ・メタ）と不変条件 |
| `app/domain/network_projection.py` | My Network のグラフ投影（初期表示・展開）を組み立てる |
| `app/domain/recommendation.py` | 推薦 `Recommendation` と理由コード |
| `app/domain/recommendation_engine.py` | RECONNECT（再接続）推薦の候補作り |
| `app/domain/discover_engine.py` | DISCOVER（新しい出会い）推薦の候補作り |
| `app/domain/recommendation_feedback.py` | 推薦へのフィードバックイベント |
| `app/domain/home_feed.py` | ホームフィードの更新項目・インサイトの型 |
| `app/domain/network_gap_engine.py` | つながりの偏り（組織・拠点）の分析 |
| `app/domain/insights.py` | 本人向けの「気づき」を作る |
| `app/domain/ramp_engine.py` | 新入社員の Network Ramp のフェーズ判定と候補の点付け |
| `app/domain/effect_measurement.py` | 推薦効果の測定（IRA, ADR-019 案 B）の純粋ロジック |

#### application（ユースケース。リポジトリは Protocol で受け取る）

| ファイル | 役割 |
|---|---|
| `app/application/__init__.py` | 主なサービスの再エクスポート |
| `app/application/network_projection.py` | 本人のグラフ投影の取得・展開（`PersonalNetworkProjectionQueryService`） |
| `app/application/projection_serialization.py` | 投影を正準 JSON にする（レビュー用コマンドとテストで使う。API では使わない） |
| `app/application/recommendations.py` | 推薦一覧（RECONNECT＋DISCOVER、INVESTMENT）とフィードバックによる抑制 |
| `app/application/home_feed.py` | ホームフィードの組み立て |
| `app/application/network_ramp.py` | Network Ramp の結果を組み立てる |
| `app/application/network_gap.py` | ネットワークギャップ分析の呼び出し |
| `app/application/insights.py` | 気づきの呼び出し |
| `app/application/people.py` | 人の検索・人物詳細（関係の要約・タイムライン・共通の文脈） |
| `app/application/interactions.py` | 交流の自己申告の取り込み（検証・冪等性・プロファイル更新） |
| `app/application/persistence.py` | 関係プロファイルの全件再計算、デモデータのリセット（コマンドから使う） |
| `app/application/effect_measurement.py` | 推薦効果測定のサービス（ストアは Protocol） |
| `app/application/measurement_gate.py` | 推薦 API・交流 API と効果測定の間の唯一の入口 |
| `app/application/identity_link_admin.py` | ID 連携の計画（ADR-016）。認証の章の範囲なので、ここでは扱わない |

#### models（Pydantic の境界スキーマ）

| ファイル | 役割 |
|---|---|
| `app/models/domain.py` | 共通基底 `DomainSchema`、ファクト投入用スキーマ |
| `app/models/errors.py` | エラー応答スキーマ |
| `app/models/health.py` | `/health` の応答 |
| `app/models/network.py` | グラフ投影の応答・展開要求 |
| `app/models/people.py` | 人物・検索の応答 |
| `app/models/interactions.py` | 交流の取り込み要求・応答 |
| `app/models/recommendations.py` | 推薦・フィードバック |
| `app/models/home_feed.py` | ホームフィード |
| `app/models/network_health.py` | ネットワークヘルス |
| `app/models/network_ramp.py` | Network Ramp |
| `app/models/network_gap.py` | ネットワークギャップ |
| `app/models/insights.py` | 気づき |
| `app/models/my_skills.py` | 自分のスキル |
| `app/models/profile_views.py` | プロフィール閲覧・閲覧共有の同意 |
| `app/models/project_compatibility.py` | スキル一覧・拠点一覧・協働の成果イベント |
| `app/models/scout.py` | スカウト検索 |
| `app/models/business_networking.py` | ビジネスネットワーキング候補 |
| `app/models/action_outcomes.py` | 価値台帳（連絡したその後） |

#### api（HTTP の入口）

| ファイル | 役割 |
|---|---|
| `app/api/router.py` | ルーターの束ね（`/api/v1` 接頭辞） |
| `app/api/dependencies.py` | DB セッション、現在の人の解決（開発用ペルソナ）、測定ゲート |
| `app/api/errors.py` | `ApiError`（状態コード・コード・安全なメッセージ） |
| `app/api/routes/health.py` | `GET /health` |
| `app/api/routes/me.py` | `/me` 配下（本人・ギャップ・気づき・スキル・閲覧・協働成果） |
| `app/api/routes/network.py` | `/me/network`、`/me/network/expand` |
| `app/api/routes/people.py` | `/people/*`（拠点一覧・本人・検索・詳細） |
| `app/api/routes/interactions.py` | `POST /interactions` |
| `app/api/routes/recommendations.py` | `/me/recommendations`、`/me/recommendations/feedback` |
| `app/api/routes/home_feed.py` | `/me/home-feed` |
| `app/api/routes/network_health.py` | `/me/network-health`（計算をルーター内で行う） |
| `app/api/routes/network_ramp.py` | `/me/network-ramp` |
| `app/api/routes/scout.py` | `/scout/search`（公開スキルでの人探し） |
| `app/api/routes/skills.py` | `/skills`（スキル一覧） |
| `app/api/routes/action_outcomes.py` | `/me/action-outcomes`（計算をルーター内で行う） |
| `app/api/routes/business_networking.py` | `/me/business-networking-candidates`（計算をルーター内で行う） |

`router.py` は TSTE のルーターも含めますが（`app/api/router.py:16,32`）、TSTE は別の章です。エラーハンドラーは `app/main.py:146-209` にあり、この章の 8 章で説明します。

### 1.2 層の図

```mermaid
flowchart TB
  subgraph API["api 層 (app/api)"]
    R[router.py] --> RT[routes/*.py]
    RT --> DEP[dependencies.py<br/>get_session / resolve_current_person_id / get_measurement_gate]
    RT --> ERR[errors.py ApiError]
  end
  subgraph APP["application 層 (app/application)"]
    PROJ[network_projection.py]
    RECS[recommendations.py]
    HF[home_feed.py]
    RAMP[network_ramp.py]
    GAP[network_gap.py / insights.py]
    PEO[people.py]
    INT[interactions.py]
    MG[measurement_gate.py] --> EM[effect_measurement.py]
    PERS[persistence.py]
  end
  subgraph DOM["domain 層 (app/domain)"]
    RE[relationship_engine.py + relationship_config.py]
    NP[network_projection.py + projections.py]
    RCE[recommendation_engine.py / discover_engine.py]
    MD[metrics_definitions.py]
    RAE[ramp_engine.py]
    NGE[network_gap_engine.py / insights.py]
    EMD[effect_measurement.py]
    ENT[entities / interactions / relationships / value_objects / enums]
  end
  subgraph INF["infrastructure 層（別章）"]
    REPO[persistence/repositories.py<br/>SqlAlchemyFactRepository<br/>SqlAlchemyRelationshipProfileRepository<br/>RecommendationFeedbackRepository<br/>ProfileViewRepository<br/>CollaborationOutcomeRepository]
    IRA[persistence/ira.py SqlAlchemyIraStore]
    DB[database.py transaction_boundary]
  end
  RT --> PROJ & RECS & HF & RAMP & GAP & PEO & INT & MG
  RT -. "直接計算（health / action_outcomes / business_networking / scout / me のスキル等）" .-> REPO
  RT -.-> MD
  PROJ --> NP
  RECS --> RCE
  HF --> MD
  RAMP --> RAE
  GAP --> NGE
  INT --> RE
  PERS --> RE
  EM --> EMD
  MG --> IRA
  APP -->|Protocol 経由| REPO
```

注意点：

- application のサービスは、リポジトリを `Protocol` で受け取ります（例 `app/application/recommendations.py:74-97`）。具象（`SqlAlchemy*Repository`）を組み立てるのはルーターです。
- 例外として `measurement_gate.py` は `SqlAlchemyIraStore` と `Session` を直接 import しています（`app/application/measurement_gate.py:15,19`）。
- 一部のルーターは、application を通さずにリポジトリを読んで、その場で集計・分類します（`network_health.py`、`action_outcomes.py`、`business_networking.py`、`scout.py`、`me.py` のスキル・閲覧、`people.py` の `/locations` と `/me`）。12 章を参照。

---

## 2. モジュール設計

シグネチャは Python 風に書きます。`→` の右が戻り値です。

### 2.1 値オブジェクト `app/domain/value_objects.py`

| 関数・クラス | 内容 |
|---|---|
| `normalize_utc(value: datetime, *, field_name) → datetime`（:7） | タイムゾーンなしなら `ValueError("{field} must be timezone-aware")`。あれば UTC に変換 |
| `normalize_text(value: str, *, field_name) → str`（:13） | 前後の空白を除き、空なら `ValueError` |
| `normalize_optional_text(value: str \| None, *, field_name) → str \| None`（:20） | None はそのまま。それ以外は `normalize_text` |
| `ExternalIdentifier(source_system, external_id)`（:26） | `source_system` は casefold（小文字化）。両方とも空不可 |
| `PersonPair(person_a_id, person_b_id)`（:44） | 同じ人 2 回は `ValueError`。`person_a_id.int > person_b_id.int` も `ValueError`（正準順が必須） |
| `PersonPair.between(first, second) → PersonPair`（:55） | UUID の整数値の小さい方を a にして作る |
| `PersonPair.contains(person_id) → bool`（:61） | どちらかに含まれるか |
| `Confidence(value: float)`（:65） | 有限で 0〜1。外れると `ValueError` |

### 2.2 エンティティ `app/domain/entities.py`

すべて `@dataclass(frozen=True, slots=True)` で、`__post_init__` で正規化と検証を行います。違反は `ValueError` です。

| クラス | 主な検証 |
|---|---|
| `Person`（:31） | `display_name` 空不可、`joined_at` は aware、外部 ID の重複不可、`role`/`career_level`/`location`/`avatar_url` は空文字不可（None は可） |
| `OrganizationUnit`（:67）/`Community`（:76）/`Activity`（:103）/`Skill`（:127） | `name` 空不可 |
| `CommunityMembership`（:85） | `left_at` は `joined_at` より前にできない |
| `PersonActivity`（:112） | `declared_at` aware。`visibility: Visibility` |
| `PersonSkill`（:136） | `declared_at` aware。`is_public` 既定 False |
| `ProjectContext`（:151）/`ProjectParticipation`（:170） | 終了は開始より前にできない |
| `UserRelationshipFeedback`（:188） | 作成者がペアに含まれていること |

`_normalize_interval(started_at, ended_at, *, started_field, ended_field)`（:15）は期間の共通検証です。

### 2.3 交流イベント `app/domain/interactions.py`

`InteractionEvent`（:14-83）。検証（`__post_init__`）：

1. `occurred_at`・`created_at` を UTC に。`created_at < occurred_at` なら `ValueError`（:37-40）。
2. 参加者を UUID 整数値順に並べ替え。2 人未満、重複ありは `ValueError`（:44-49）。
3. `conversation_participant_count` があれば 2 以上で、参加者数以上（:51-58）。
4. `created_by_person_id`・`initiator_person_id` は参加者であること（:60-63）。
5. ANALOG かつ SELF_REPORTED なら `created_by_person_id` 必須（:64-69）。
6. `source_system` と `external_event_id` は両方あるか両方ないか。`source_system` は casefold（:71-83）。

### 2.4 関係モデル

#### `app/domain/relationships.py`

| クラス | 内容 |
|---|---|
| `RelationshipContext`（:22） | 共有コミュニティ数・共有活動数・共有プロジェクト数（非負整数）、同じ主組織か（bool） |
| `EvidenceCoverage`（:44） | デジタル・アナログの証拠収集の網羅率（0〜1、既定 1.0） |
| `RelationshipProfile`（:62） | 派生データ。0〜1 の指標 9 個、`expected_cadence_days > 0`、`dormancy_ratio ≥ 0`、`first ≤ last ≤ calculated_at` を検証 |

#### `app/domain/relationship_config.py`

`RelationshipModelConfig`（:24-188）は定数の束です。`__post_init__` で、全 `InteractionType` に重みと半減期があること、`DurationBucket` と None に重みがあること、正の値・0〜1 の値の範囲、`minimum ≤ default ≤ maximum` のケイデンス、ACTIVE の閾値 < CLOSE の閾値、強さの重みとブーストの合計 ≤ 1 を検証します。値は 9 章を参照。

#### `app/domain/relationship_engine.py`

```python
class RelationshipEngine:
    def __init__(self, config: RelationshipModelConfig = RELATIONSHIP_MODEL_V1) -> None  # :31
    config -> RelationshipModelConfig                                                   # :34
    def derive_profile(self, pair: PersonPair, events: Iterable[InteractionEvent], *,
                       calculated_at: datetime,
                       context: RelationshipContext | None = None,
                       coverage: EvidenceCoverage | None = None) -> RelationshipProfile | None  # :38
    def derive_profiles(self, events, *, calculated_at, contexts=None, coverages=None)
        -> tuple[RelationshipProfile, ...]                                              # :185
```

- `derive_profile` は、ペアの 2 人がともに参加し、`occurred_at ≤ calculated_at` のイベントだけを使います。1 件もなければ `None` を返します（:48-61）。計算式は 5.1 節。
- `derive_profiles` は、全イベントの参加者の 2 人組すべて（`combinations`）についてプロファイルを作り、`(person_a_id.int, person_b_id.int)` 順で返します（:185-221）。
- `calculated_at` がタイムゾーンなしなら `ValueError`。

### 2.5 指標の定義 `app/domain/metrics_definitions.py`

`METRICS_VERSION = "metrics-v1"`（:13）。ほかの画面が同じ言葉で同じ数を数えるための一か所です。

```python
def is_active(profile) -> bool                       # :34  state ∈ {ACTIVE, CLOSE}
def is_reunion(profile, now: datetime) -> bool       # :38  state == RECONNECTED かつ now - last ≤ 30日
def is_reconnect_due(profile, now: datetime) -> bool # :45  state ∈ {DORMANT, WEAK} かつ historical_depth ≥ 0.3
                                                     #      かつ now - last > 60日
```

`DEEPENED_STATES = {ACTIVE, CLOSE, RECONNECTED}`（:25）は価値台帳で使います。

### 2.6 グラフ投影

#### `app/domain/projections.py`（値型と不変条件）

| クラス | 内容 |
|---|---|
| `GraphEdgeType`（:11） | `DIRECT`、`POTENTIAL_PATH` |
| `GraphEdgeWidth`（:16） | `MUTED`、`THIN`、`MEDIUM`、`THICK` |
| `GraphEdgeOpacity`（:23） | `MUTED`、`LOW`、`MEDIUM`、`HIGH` |
| `GraphEdgeStyle`（:30） | `SOLID`、`DASHED`、`DOTTED` |
| `GraphCluster`（:43） | id・label 空不可、`member_count > 0` |
| `GraphPersonNode`（:60） | hop は 0/1/2。hop0 は潜在でなく状態なし、hop1 は潜在でなく状態あり、hop2 は潜在で状態なし。経路を持てるのは hop2 だけで、hop2 は経路 1 本以上・各経路は長さ 3 で終点が自分・`mutual_connection_ids` は経路の中間点と一致 |
| `GraphRelationshipEdge`（:125） | 自己ループ不可。DIRECT は状態・強さ・活性が必須で DOTTED 不可。POTENTIAL_PATH は指標を持たず、MUTED・MUTED・DOTTED 固定 |
| `GraphProjectionMeta`（:177） | `hops ∈ {1,2}`、`visible = 1 + one_hop + two_hop`、`hops` は 2-hop の有無と一致、展開履歴の重複不可 |
| `GraphProjection`（:223） | ノード重複不可、中心ノードちょうど 1 つ、メタと数が一致、`total_network_size ≥ ノード数 - 1`、**ノード数 > 80 は `ValueError`**（:248）、エッジは見えているノード間のみ・重複不可、DIRECT は中心→hop1、POTENTIAL は hop1→hop2 で hop2 の共通の知人に含まれること、全 hop1 に DIRECT がちょうど 1 本、POTENTIAL エッジは経路と完全一致、クラスタの人数が一致 |

#### `app/domain/network_projection.py`

```python
PROJECTION_MODEL_VERSION = "graph-projection-v0.1.0"                                   # :28

@dataclass NetworkProjectionConfig                                                      # :31
    projection_version="graph-projection-v0.1.0", lens="RELATIONSHIP_RELEVANCE",
    default_one_hop_limit=24, default_teaser_limit=12, expansion_limit=8,
    soft_visible_limit=60, hard_visible_limit=80, max_paths_per_teaser=3

class NetworkProjectionService:
    def __init__(self, config: NetworkProjectionConfig | None = None)                   # :109
    def build(self, *, focal_person_id, people, organization_units, relationship_profiles,
              generated_at, one_hop_limit: int | None = None,
              teaser_limit: int | None = None) -> GraphProjection                       # :112
    def expand(self, projection: GraphProjection, *, selected_person_id, people,
               organization_units, relationship_profiles) -> GraphProjection            # :175
```

`NetworkProjectionConfig.__post_init__`（:42-69）の制約：`0 < one_hop < hard`、`0 ≤ teaser < hard`、`0 < expansion ≤ 8`、`0 < soft ≤ hard ≤ 80`、`0 < max_paths ≤ 3`。

`build` が投げる `ValueError`：中心の人が人リストにいない（:129-130）、`one_hop_limit`・`teaser_limit` が 0〜既定値の外（:270-285。既定値が上限も兼ねる）、人・組織・プロファイルの重複（:298-310）。

`expand` が投げる `ValueError`：中心の人がもういない（:189-190）、選んだ人が見えていない（:192-193）。選んだ人がすでに展開済みなら、投影をそのまま返します（:194-195）。アルゴリズムは 5.3 節。

内部の主な関数：`_direct_relevance`（:347）、`_select_direct`（:364）、`_teaser_candidates`（:427）、`_select_teasers`（:489）、`_assemble`（:528）、`_extend_projection`（:563）、`_replace_meta`（:601）、`_projection`（:625）、`_direct_edge`（:713）、`_potential_edge`（:749）、`_cluster_id`（:760。組織なしは `"organization:unassigned"`、ありは `"organization:{uuid}"`）、`_total_network_size`（:772。中心から 2 hop 以内の人数 − 1）。

#### `app/application/network_projection.py`

```python
class PersonalNetworkProjectionQueryService:                                            # :23
    def __init__(self, fact_reader: ProjectionFactReader, profile_reader: ProjectionProfileReader,
                 *, projection_service=None, clock=None)
    def get_for_current_user(self, current_person_id, *, generated_at=None) -> GraphProjection   # :43
    def expand_for_current_user(self, current_person_id, projection, *, selected_person_id)
        -> GraphProjection                                                              # :61
    def expand_from_history_for_current_user(self, current_person_id, *,
        expanded_from_person_ids: tuple[UUID, ...], selected_person_id) -> GraphProjection  # :78
```

- 生成時刻（`_calculation_time`, :105-114）：引数があればそれ、なければ全プロファイルの `calculated_at` の最大値、プロファイルがなければ時計。
- `expand_for_current_user` は、投影の中心が本人でなければ `PermissionError`（:68-69）。**API はこれを使わず**、`expand_from_history_for_current_user` を使います。こちらはサーバー側で初期投影を作り直し、履歴の順に展開を再生し、最後に選んだ人を展開します（:85-103）。クライアントから投影そのものは受け取りません。
- 入力：`list_people()`、`list_organization_units()`、`list_all()`（全プロファイル）。

#### `app/application/projection_serialization.py`

```python
def projection_to_primitive(projection: GraphProjection) -> dict[str, object]           # :39
def canonical_projection_json(projection: GraphProjection, *, pretty: bool = False) -> str  # :95
```

camelCase のキー、`sort_keys=True`、時刻は `Z` 付き ISO。DIRECT エッジの指標が欠けると `ValueError`（:51-56）。`app/commands/projection_review.py` とドメインのテストで使います。

### 2.7 推薦

#### `app/domain/recommendation.py`

- `RecommendationReasonCode`（:9）：`STRONG_PAST_RELATIONSHIP`、`BECOMING_DORMANT`、`COMMON_ACTIVITY`、`COMMON_COMMUNITY`、`MUTUAL_CONNECTION`（もう作らない。保存済みフィードバックを読むためだけに残す, :14-15）、`ORG_PROXIMITY`、`INVESTMENT_POTENTIAL`。
- `Recommendation`（:20）：`person_id, category, reason_code, reason_text, last_contact_at, relationship_state, historical_depth=0.0`。

#### `app/domain/recommendation_engine.py`（RECONNECT）

```python
class RecommendationEngine:
    def recommend(self, current_person_id, profiles, *, limit: int = 3) -> tuple[Recommendation, ...]  # :22
    def _reconnect_candidate(self, current_person_id, profile) -> tuple[float, Recommendation] | None  # :37
```

#### `app/domain/discover_engine.py`（DISCOVER）

```python
@dataclass PersonContextSet(project_ids, community_ids, activity_ids, org_unit_id)       # :28
class DiscoverEngine:
    def discover(self, current_person_id, all_person_ids, profiles, context_by_person, *,
                 limit: int = 3) -> tuple[Recommendation, ...]                          # :37
def _compute_score(current_person_id, other_id, ctx_current, ctx_other)
    -> tuple[float, RecommendationReasonCode, str]                                      # :96
```

`community_ids` は退会していない所属だけ、`activity_ids` は `PRIVATE` 以外だけ（コメント :31-32。実際の絞り込みは application の `_build_context`）。

#### `app/domain/recommendation_feedback.py`

`RecommendationFeedbackEvent`（:9）：`id, current_person_id, subject_person_id, category, reason_code, feedback_type, occurred_at, client_request_id: str`。

#### `app/application/recommendations.py`

```python
class RecommendationFactReader(Protocol)   # :74  list_people / list_organization_units /
                                           #      list_project_participations / list_community_memberships /
                                           #      list_person_activities / list_skills / list_person_skills
class RecommendationProfileReader(Protocol)  # :90  list_all
class FeedbackReader(Protocol)               # :94  list_for_person(current_person_id)

@dataclass RecommendedPerson(recommendation, display_name, role, organization_id,
                             organization_name, location, avatar_url, skill_names=())  # :100

class PersonalRecommendationQueryService:                                               # :174
    def __init__(self, fact_reader, profile_reader, *, feedback_reader=None, engine=None,
                 discover_engine=None, clock=None)
    def get_for_current_user(self, current_person_id, *, limit: int = 3)
        -> tuple[RecommendedPerson, ...]                                                # :192
    def get_investment_for_current_user(self, current_person_id, *, limit: int = 3,
        skill_name: str | None = None) -> tuple[RecommendedPerson, ...]                 # :256

def _is_suppressed(feedback_events, candidate_person_id, candidate_reason_code, now) -> bool  # :55
def _week_key(person_id, year, week, rec) -> str                                        # :40
def _investment_reason(skill_names) -> str                                              # :48
def _build_context(people_by_id, participations, memberships, activities)
    -> dict[UUID, PersonContextSet]                                                     # :112
def _enrich(recommendations, people_by_id, org_by_id, skill_names_by_person_id)
    -> list[RecommendedPerson]                                                          # :143
```

- `skill_names` には**公開スキルだけ**が入ります（:202-213, :267-278）。
- `_enrich` は人が見つからない推薦を黙って落とします（:151-153）。
- 例外は投げません（リポジトリ由来の例外はそのまま上がる）。

### 2.8 推薦効果の測定（IRA）

#### `app/domain/effect_measurement.py`（純粋）

```python
class Arm(StrEnum): RECOMMENDED="recommended", HOLDOUT="holdout"          # :37
class Cohort(StrEnum): EXPERIENCED, GRADUATE                              # :42
def cohort_of(hire_type: HireType) -> Cohort | None                       # :49  OTHER は None（対象外）
def pseudonym(key: bytes, person_id: UUID) -> str                         # :63  HMAC-SHA256("ira-id:"+bytes) 先頭32桁
def arm_of(key: bytes, person_id: UUID, *, holdout_per_mille: int) -> Arm # :69  HMAC("ira-arm:"+bytes) 先頭8バイト % 1000 < 千分率 なら HOLDOUT
def period_of(day: date) -> str                                          # :82  "YYYY-MM"
@dataclass Window(person, arm, cohort, opened_on, recommended=False, contacted=False)  # :87
    closes_on -> opened_on + 14日 ; is_open(today) ; with_recommendation(today) ; with_contact(today)
@dataclass CellKey(arm, cohort, period) ; Cell(persons=0, contacted=0)    # :119, :126
def add_closed(cells, window) -> dict[CellKey, Cell]                      # :132
def roll_up(cells) -> dict[CellKey, Cell]                                 # :147  period を "all" にまとめる
def fold(windows) -> dict[CellKey, Cell]                                  # :157
@dataclass ReportCell / Comparison / Report                               # :164, :175, :184
def build_report(cells, *, min_cell: int = 10) -> Report                  # :199
```

例外：鍵が 32 バイト未満（`_require_key`, :58）、千分率が 0〜1000 の外（:72-73）、HOLDOUT の窓に推薦を記録（:106-107）、閉じた窓に推薦を記録（:108-109）は `ValueError`。閉じた窓への接触は無視して元の窓を返します（:113-116）。

#### `app/application/effect_measurement.py`

```python
class IraStore(Protocol)          # :32  参加者・窓・カウンターの保存（実装は infrastructure/persistence/ira.py）
class Registration(StrEnum)       # :47  registered / already / not_eligible
@dataclass Status(participants, open_windows, due_windows)   # :54
@dataclass Purge(participants, windows, counters); total     # :63
class NotConfigured(Exception)    # :75
class EffectMeasurement:          # :79
    def __init__(self, store, *, key: bytes, holdout_per_mille: int | None)  # 短い鍵はここで ValueError
    def check_registration(person_id, hire_type) -> Registration   # :89 書き込まない
    def register(person_id, hire_type, at) -> Registration          # :97
    def is_registered(person_id) -> bool                            # :105
    def revoke(person_id) -> bool                                   # :108
    def open_window(person_id, today) -> Window | None              # :111 千分率未設定なら NotConfigured
    def record_recommendation(person_id, today) -> bool             # :127
    def record_contact(person_id, today) -> bool                    # :134
    def close_due(today) -> int                                     # :141
    def status(today) -> Status                                     # :153
    def pending_purge(*, include_counters) -> Purge                 # :160
    def purge(*, include_counters) -> Purge                         # :167
    def report(*, by_month: bool = False) -> Report                 # :176 MIN_CELL 固定
```

この章では、推薦 API と交流 API から使われる部分（`open_window`・`record_recommendation`・`record_contact`）だけが関係します。登録・集計・削除はオフラインのコマンドから使われます（コマンドの章）。

#### `app/application/measurement_gate.py`

```python
class MeasurementGate:                                                          # :29
    def __init__(self, settings: ApiSettings, session: Session, *, today=_today)
    def recommendations_for[T](self, person_id: UUID, items: Sequence[T]) -> Sequence[T]   # :47
    def note_contact(self, person_id: UUID) -> None                             # :69
```

- 有効になる条件：`settings.ira_key` を UTF-8 にして 32 バイト以上、かつ `settings.ira_holdout_per_mille` が設定済み（:35-36）。どちらかが欠けると `_service=None` で、何もしません。
- **例外を外に出しません**。中で起きた例外はロールバックして `log.warning("effect measurement skipped: %s", 例外クラス名)` を出し、推薦はそのまま返します（:64-67, :75-77）。
- 自分で `session.commit()` を呼びます（:58, :62, :74）。

### 2.9 ホームフィード

`app/domain/home_feed.py`：`NetworkUpdateType`（:9。`INTERACTION_RECORDED`・`RELATIONSHIP_RECONNECTED`・`RELATIONSHIP_DORMANT`）、`NetworkUpdateItem(type, person_id, occurred_at, label)`（:15）、`NetworkInsight(text, active_count, dormant_count)`（:23）。

`app/application/home_feed.py`：

```python
@dataclass EnrichedNetworkUpdate(item, display_name, role, avatar_url)          # :17
class HomeFeedFactReader(Protocol): list_people ; list_interaction_events_for(person_id)  # :30
class HomeFeedProfileReader(Protocol): list_profiles_for(person_id)              # :35
class HomeFeedQueryService:                                                      # :39
    def get_for_current_user(self, current_person_id, *, now=None, update_window_days: int = 14)
        -> tuple[tuple[EnrichedNetworkUpdate, ...], NetworkInsight]              # :48
def _rank(when, enriched) -> tuple[bool, datetime]                               # :143
def _other_participant(event, person_id) -> UUID | None                          # :156 相手がちょうど1人のときだけ
def _build_insight(active_count, dormant_count) -> NetworkInsight                # :161
```

### 2.10 Network Ramp

`app/domain/ramp_engine.py`：

```python
class NetworkRampPhase(StrEnum): BELONG, LEARN_CONNECT, EXPAND, ACTIVATE, LAND_CONNECT  # :10
PHASE_LABELS, PHASE_INSIGHTS                                                     # :18, :26
@dataclass RampCandidate(person_id, score: int, reason_codes: tuple[str, ...])   # :37
class RampEngine:
    def determine_phase(self, person, active_relationship_count, *, reference_date: date)
        -> NetworkRampPhase | None                                               # :45
    def build_insight(self, phase) -> str                                        # :61
    def score_ramp_candidates(self, current_person, candidates: list[Person],
        communities_by_person: dict[UUID, frozenset[UUID]]) -> list[RampCandidate]  # :64 上位3件
```

`app/application/network_ramp.py`：

```python
@dataclass RampRecommendation(person: Person, score: int, reason_codes)          # :31
@dataclass NetworkRampResult(eligible, phase, phase_label, recommendations, insight)  # :38
class NetworkRampQueryService:                                                   # :67
    def get_network_ramp(self, current_person_id, *, reference_date: date | None = None)
        -> NetworkRampResult                                                     # :77
```

対象外のときは `_NOT_ELIGIBLE`（`eligible=False`、ほかは空, :47-53）を返します。例外は投げません。

### 2.11 ネットワークギャップと気づき

`app/domain/network_gap_engine.py`：

```python
@dataclass NetworkGapItem(gap_type: Literal["ORG_DIVERSITY","LOCATION_DIVERSITY"], label,
    severity: Literal["LOW","MEDIUM","HIGH"], organization_id=None, organization_name=None)  # :15
@dataclass NetworkGapReport(gaps: tuple[NetworkGapItem, ...])                    # :24
class NetworkGapEngine:
    def analyze(self, current_person_id, people, org_units, profiles) -> NetworkGapReport  # :30
```

`app/domain/insights.py`：

```python
MAX_INSIGHTS = 3 ; NOTICE = "気づきは、あなたの記録からだけ作っています。…"         # :17, :19
class InsightKind(StrEnum): ORG_BRIDGE, SKILL_VISIBILITY                         # :25
class ActionKind(StrEnum): PEOPLE_SEARCH, SETTINGS_SKILLS                        # :30
@dataclass InsightAction(kind, label, organization_id=None)                      # :35
@dataclass Insight(insight_id, kind, headline, basis, action)                    # :42
def build_insights(gaps: NetworkGapReport, own_skills: Sequence[PersonSkill]) -> tuple[Insight, ...]  # :51
```

application：`NetworkGapQueryService.get_gaps(current_person_id) -> NetworkGapReport`（`app/application/network_gap.py:30`）、`InsightsQueryService.get_for_current_user(current_person_id) -> tuple[Insight, ...]`（`app/application/insights.py:28`）。気づきは本人のスキル（`list_person_skills_for`）とギャップだけから作り、何も保存しません。

### 2.12 人の検索と人物詳細 `app/application/people.py`

```python
class PersonNotFoundError(LookupError)           # :33
class InvalidSearchCursorError(ValueError)       # :37
class ConnectionType(StrEnum): SELF, DIRECT, TWO_HOP, NONE          # :41
class TimelineItemType(StrEnum): INTERACTION, SHARED_PROJECT        # :48
@dataclass NamedContext / PersonIdentity / RelationshipSummary / TimelineItem /
           CommonContext / PersonDetail / PersonSearchResult / PersonSearchPage   # :53-121
@dataclass PersonSearchCriteria(query, limit=20, cursor=None, organization_id=None,
           community_id=None, activity_id=None, skill_id=None)                    # :124
class PeopleQueryService:                                                         # :213
    def get_detail(self, current_person_id, target_person_id) -> PersonDetail     # :225
    def search(self, current_person_id, criteria) -> PersonSearchPage             # :270
```

- `PersonSearchCriteria.__post_init__`：`query` を strip して 100 文字以下、`limit` は 1〜50（bool 不可）。外れると `ValueError`（:134-140）。
- `get_detail`：本人または対象が見つからなければ `PersonNotFoundError`（:228-229）。
- `search`：本人がいなければ `PersonNotFoundError`、カーソルが不正なら `InvalidSearchCursorError`（:724-750）。
- どちらも毎回すべてのファクトとプロファイルを読み込みます（`_load_snapshot`, :351-372）。基準時刻 `as_of` は全プロファイルの `calculated_at` の最大値（なければ時計）。
- 内部関数：`_connection`（:401）、`_relationship_summary`（:425）、`_identity`（:469）、`_common_context`（:490）、`_named_intersection`（:540。既定上限 8）、`_active_memberships`（:559）、`_skills_by_person`（:569）、`_projects_by_person`（:580）、`_visible_activities_by_person`（:588）、`_timeline`（:617）、`_search_result`（:662）、`_criteria_digest`／`_encode_cursor`／`_decode_cursor`（:701-750）。

### 2.13 交流の取り込み `app/application/interactions.py`

```python
SELF_REPORT_SOURCE_SYSTEM = "network-compass-self-report"   # :20
MAXIMUM_CAPTURE_AGE = timedelta(days=30)                    # :21
ALLOWED_ANALOG_TYPES = {OFFICE_CHAT, COFFEE, LUNCH, DINNER, COMMUNITY, ACTIVITY, OTHER,
                        MENTORING_SESSION}                  # :22
class InteractionPersonNotFoundError(LookupError)           # :36
class InvalidInteractionError(ValueError)                   # :40
class IdempotencyConflictError(ValueError)                  # :44
@dataclass CaptureInteractionCommand(current_person_id, other_person_ids: tuple[UUID, ...],
    type, duration_bucket, occurred_at, client_request_id: UUID,
    context_tag=None, business_context_ref=None)            # :48  occurred_at は UTC 化
@dataclass CaptureInteractionResult(interaction_id, other_person_ids, occurred_at, type,
    duration_bucket, replayed: bool)                        # :67
class InteractionFactStore(Protocol)   # :77 get_person / get_interaction_by_source /
                                       #     add_interaction_event / list_interaction_events_for_pair /
                                       #     relationship_contexts
class InteractionProfileStore(Protocol)  # :101 upsert
class InteractionCaptureService:                                                # :105
    def __init__(self, fact_store, profile_store, *, transaction, clock=None,
                 id_factory=None, engine=None)
    def capture(self, command) -> CaptureInteractionResult                      # :123
```

例外：参加者がいない → `InteractionPersonNotFoundError`、同じ `client_request_id` で内容が違う → `IdempotencyConflictError`、検証違反 → `InvalidInteractionError`、保存後にプロファイルが作れない・期間区分が失われている → `RuntimeError`（:190-193, :253-254）。処理は 5.9 節。

### 2.14 再計算とデモのリセット `app/application/persistence.py`

```python
class RelationshipRebuildService:                                   # :39
    model_version -> str
    def rebuild(self, *, calculated_at) -> tuple[RelationshipProfile, ...]   # :55
class DemoResetService:                                             # :87
    def reset(self, facts: CanonicalFactSet, *, dataset_version, seed, calculated_at)
        -> DemoResetResult                                          # :97
```

`rebuild` は全イベントから全ペアの文脈を集め（`relationship_contexts`）、`derive_profiles` で全件計算し、`replace_all` で置き換えます。`reset` はプロファイルを消し、ファクトを置き換え、再計算します。API からは呼ばれず、`app/commands/demo_reset.py` から使われます。

### 2.15 api 共通 `app/api/dependencies.py`・`app/api/errors.py`

```python
def get_session(request) -> Iterator[Session]          # :14  app.state.session_factory から
DatabaseSession = Annotated[Session, Depends(get_session)]
def resolve_current_person_id(request, session,
    development_persona: str | None = Header(alias="X-Network-Compass-Persona", max_length=32)) -> UUID  # :22
CurrentPersonId = Annotated[UUID, Depends(resolve_current_person_id)]
def get_measurement_gate(request, session) -> MeasurementGate   # :65
Measurement = Annotated[MeasurementGate, Depends(get_measurement_gate)]

class ApiError(Exception):                             # app/api/errors.py:1
    def __init__(self, status_code: int, code: str, safe_message: str)
```

`resolve_current_person_id` の動き：

1. 環境が `PRODUCTION` なら必ず `401 AUTHENTICATION_REQUIRED`（:35-40）。**この章の API は、本番では一つも使えません**（12 章）。
2. ヘッダー、なければ設定 `development_persona`（既定 `"A001"`, `app/settings.py:87`）を strip。空なら `401 INVALID_DEVELOPMENT_PERSONA`（:42-48）。
3. 全員を読み、外部 ID の `source_system == "synthetic"` かつ `external_id` が一致する人の ID を返す。見つからなければ `401 INVALID_DEVELOPMENT_PERSONA`（:49-59）。
4. ヘッダーが 32 文字を超えると、FastAPI の検証で `422 INVALID_REQUEST`。

---

## 3. データ設計

### 3.0 共通の約束

- ドメインの型はすべて `@dataclass(frozen=True, slots=True)` で、変更できません。検証違反は `ValueError` です。
- API のスキーマはすべて `DomainSchema`（`app/models/domain.py:19-26`）を継承します。設定は `alias_generator=to_camel`（JSON のキーは camelCase）、`extra="forbid"`（知らないキーは 422）、`from_attributes=True`、`frozen=True`、`populate_by_name=True` です。表のフィールド名は Python 名（snake_case）で書き、JSON では camelCase になります（例 `person_id` → `personId`）。
- 例外：`HealthResponse`（`app/models/health.py:6`）は素の `BaseModel` です。

### 3.1 列挙（`app/domain/enums.py`）

| 列挙 | 値 | 行 |
|---|---|---|
| `RelationshipState` | NEW, CLOSE, ACTIVE, WEAK, DORMANT, RECONNECTED | :4 |
| `HireType` | GRADUATE, EXPERIENCED, OTHER | :13 |
| `RecommendationType` | RECONNECT, DISCOVER, KEEP_IN_TOUCH, RAMP, WELCOME, INTRODUCE, INVESTMENT | :19 |
| `InteractionChannel` | DIGITAL, ANALOG | :29 |
| `InteractionSource` | SYSTEM, SELF_REPORTED, MUTUAL_CONFIRMED, INFERRED | :34 |
| `InteractionType` | TEAMS_CHAT, EMAIL, ONLINE_1ON1, GROUP_MEETING, OFFICE_CHAT, COFFEE, LUNCH, DINNER, COMMUNITY, ACTIVITY, OTHER, MENTORING_SESSION | :41 |
| `DurationBucket` | SHORT, MEDIUM, LONG | :56 |
| `Visibility` | PRIVATE, NETWORK, ORGANIZATION | :62 |
| `RecommendationFeedbackType` | DISMISSED, SNOOZED, NOT_RELEVANT, REDUCE_SIMILAR, CONTACTED | :68 |
| `CollaborationOutcomeType` | TEAM_SUGGESTION_ACCEPTED, CONTACT_INITIATED | :76 |

`RecommendationType` のうち、コードが実際に作るのは RECONNECT・DISCOVER・INVESTMENT だけです。KEEP_IN_TOUCH・WELCOME・INTRODUCE はどこからも作られません。RAMP は `RampRecommendationSchema.type` の既定値の文字列 `"RAMP"` としてだけ出ます（`app/models/network_ramp.py:16`）。

そのほかの列挙：`RecommendationReasonCode`（2.7）、`GraphEdge*`（2.6）、`NetworkUpdateType`（2.9）、`NetworkRampPhase`（2.10）、`InsightKind`・`ActionKind`（2.11）、`ConnectionType`・`TimelineItemType`（2.12）、`Arm`・`Cohort`（2.8）、`Registration`（2.8）。

### 3.2 ドメインのファクト

#### Person（`app/domain/entities.py:31`）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| id | UUID | 必須 | 人の ID |
| display_name | str | 空不可、strip | 表示名 |
| joined_at | datetime | aware、UTC 化 | 入社日時（Ramp、交流の検証に使う） |
| hire_type | HireType | 必須 | 新卒・経験者・その他 |
| primary_organization_unit_id | UUID \| None | None | 主な所属組織 |
| external_identifiers | tuple[ExternalIdentifier, ...] | 重複不可 | 外部 ID（開発用ペルソナは `synthetic`） |
| role | str \| None | 空文字不可 | 役割 |
| career_level | str \| None | 空文字不可 | 職位（**この章のどの処理も使わない**） |
| location | str \| None | 空文字不可 | 拠点 |
| avatar_url | str \| None | 空文字不可 | 顔写真 URL |

#### OrganizationUnit / Community / Activity / Skill（:67, :76, :103, :127）

| フィールド | 型 | 制約 | 意味 |
|---|---|---|---|
| id | UUID | 必須 | ID |
| name | str | 空不可 | 名前 |

#### CommunityMembership（:85）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| person_id | UUID | | 人 |
| community_id | UUID | | コミュニティ |
| joined_at | datetime | aware | 参加 |
| left_at | datetime \| None | None、`joined_at` 以後 | 退会（None は在籍中） |

#### PersonActivity（:112）

| フィールド | 型 | 制約 | 意味 |
|---|---|---|---|
| person_id | UUID | | 人 |
| activity_id | UUID | | 活動 |
| declared_at | datetime | aware | 本人が申告した日時 |
| visibility | Visibility | | 公開範囲（PRIVATE／NETWORK／ORGANIZATION） |

#### PersonSkill（:136）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| person_id | UUID | | 人 |
| skill_id | UUID | | スキル |
| declared_at | datetime | aware | 申告日時 |
| is_public | bool | False | 本人が公開を選んだか（Layer B のオプトイン） |

#### ProjectContext（:151）／ProjectParticipation（:170）

| フィールド | 型 | 制約 | 意味 |
|---|---|---|---|
| id（ProjectContext のみ） | UUID | | プロジェクト ID |
| name（ProjectContext のみ） | str | 空不可 | 名前 |
| person_id, project_id（Participation のみ） | UUID | | 参加 |
| started_at | datetime | aware | 開始 |
| ended_at | datetime \| None | 開始以後 | 終了 |

#### UserRelationshipFeedback（:188）

| フィールド | 型 | 制約 | 意味 |
|---|---|---|---|
| id | UUID | | ID |
| pair | PersonPair | | 対象のペア |
| created_by_person_id | UUID | ペアに含まれる | 作成者 |
| created_at | datetime | aware | 作成日時 |

この章の処理はこの型を読みません（`CanonicalFactSet` に入るだけ）。

#### InteractionEvent（`app/domain/interactions.py:14`）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| id | UUID | | イベント ID |
| occurred_at | datetime | aware | 交流の日時 |
| channel | InteractionChannel | | DIGITAL／ANALOG |
| type | InteractionType | | 交流の種類 |
| participant_ids | tuple[UUID, ...] | 2 人以上、重複不可、UUID 整数順に並べ替え | 参加者 |
| source | InteractionSource | | 出どころ |
| confidence | Confidence | 0〜1 | 確からしさ |
| created_at | datetime | aware、`occurred_at` 以後 | 記録日時 |
| conversation_participant_count | int \| None | None、2 以上、参加者数以上 | 会話の総人数（群れの大きさ補正に使う） |
| duration_bucket | DurationBucket \| None | None | 長さ |
| activity_id / community_id / project_id | UUID \| None | None | 文脈 |
| initiator_person_id | UUID \| None | 参加者であること | 声をかけた人（相互性に使う） |
| created_by_person_id | UUID \| None | 参加者であること。ANALOG×SELF_REPORTED では必須 | 記録した人 |
| source_system | str \| None | `external_event_id` と対。casefold | 取り込み元 |
| external_event_id | str \| None | `source_system` と対 | 取り込み元での ID（冪等キー） |
| context_tag | str \| None | None | 文脈タグ（API では social/business/project） |
| business_context_ref | str \| None | None | 業務の文脈の参照 |

#### CanonicalFactSet（`app/domain/facts.py:19`）

people, organization_units, communities, community_memberships, activities, person_activities, skills, person_skills, projects, project_participations, interaction_events の各タプルと、`user_relationship_feedback=()`。デモのリセットだけで使います。

### 3.3 関係の派生データ

#### RelationshipContext（`app/domain/relationships.py:22`）

| フィールド | 型 | 既定 | 意味 |
|---|---|---|---|
| shared_community_count | int ≥ 0 | 0 | 計算時点で 2 人とも在籍しているコミュニティの数 |
| shared_activity_count | int ≥ 0 | 0 | 2 人とも PRIVATE 以外で申告した活動の数 |
| shared_project_count | int ≥ 0 | 0 | 2 人とも開始済みのプロジェクトの数 |
| same_primary_organization | bool | False | 主組織が同じ（両方 None は False） |

値は `SqlAlchemyFactRepository.relationship_contexts`（`app/infrastructure/persistence/repositories.py:642-712`）が作ります。

#### EvidenceCoverage（:44）

| フィールド | 型 | 既定 | 意味 |
|---|---|---|---|
| digital | float 0〜1 | 1.0 | デジタル証拠の網羅率 |
| analog | float 0〜1 | 1.0 | アナログ証拠の網羅率 |

コード中で既定以外の値を渡す呼び出しはありません（つねに 1.0）。

#### RelationshipProfile（:62）

| フィールド | 型 | 制約 | 意味 |
|---|---|---|---|
| pair | PersonPair | | 2 人 |
| current_activation | float | 0〜1 | 今の活性（減衰の速い証拠） |
| historical_depth | float | 0〜1 | これまでの深さ（減衰の遅い証拠＋文脈） |
| digital_evidence | float | 0〜1 | デジタル証拠（飽和後） |
| analog_evidence | float | 0〜1 | アナログ証拠（飽和後） |
| social_context | float | 0〜1 | 共有文脈の強さ |
| reciprocity | float | 0〜1 | 声かけの釣り合い |
| channel_diversity | float | 0 か 1 | デジタルとアナログの両方があるか |
| relationship_strength | float | 0〜1 | 関係の強さ（本人だけに見せる。HC-R1） |
| state | RelationshipState | | 状態 |
| first_meaningful_interaction_at | datetime | ≤ last | 最初の交流 |
| last_meaningful_interaction_at | datetime | ≤ calculated_at | 最後の交流 |
| expected_cadence_days | float | > 0 | 期待される交流間隔（日） |
| dormancy_ratio | float | ≥ 0 | 最後の交流からの日数 ÷ 期待間隔 |
| data_confidence | float | 0〜1 | データの確からしさ |
| model_version | str | 空不可 | `"relationship-v0.1.0"` |
| calculated_at | datetime | aware | 計算時刻 |

### 3.4 グラフ投影（ドメイン）

#### GraphPersonNode（`app/domain/projections.py:60`）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| person_id | UUID | 投影内で一意 | 人 |
| display_name | str | 空不可 | 表示名 |
| short_role | str \| None | | `Person.role` |
| avatar_url | str \| None | | 写真 |
| hop | int | 0/1/2 | 中心からの距離 |
| cluster_id | str | 空不可 | `organization:{uuid}` か `organization:unassigned` |
| relevance | float | 0〜1 | 今の関連度（ノードの大きさ。職位ではない） |
| is_potential | bool | hop2 のときだけ True | 2-hop の候補か |
| relationship_state | RelationshipState \| None | hop1 だけ必須 | 中心との関係状態 |
| mutual_connection_ids | tuple[UUID, ...] | hop2 のみ、経路の中間点と一致 | 共通の知人 |
| shortest_paths | tuple[tuple[UUID, ...], ...] | hop2 のみ、各 (中心, 共通, 自分) | 最短経路（最大 3 本） |

#### GraphRelationshipEdge（:125）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| source_person_id | UUID | target と別 | 始点（DIRECT は中心、POTENTIAL は hop1） |
| target_person_id | UUID | | 終点 |
| edge_type | GraphEdgeType | | DIRECT／POTENTIAL_PATH |
| width | GraphEdgeWidth | POTENTIAL は MUTED | 太さ（強さ） |
| opacity | GraphEdgeOpacity | POTENTIAL は MUTED | 濃さ（今の活性） |
| style | GraphEdgeStyle | DIRECT は DOTTED 不可、POTENTIAL は DOTTED | 線種（休眠は DASHED） |
| relationship_state | RelationshipState \| None | DIRECT 必須、POTENTIAL は None | 中心との状態 |
| relationship_strength | float \| None | 同上、0〜1 | 中心との強さ |
| current_activation | float \| None | 同上、0〜1 | 中心との活性 |

#### GraphCluster（:43）

| フィールド | 型 | 制約 | 意味 |
|---|---|---|---|
| id | str | 空不可、一意 | クラスタ ID |
| label | str | 空不可 | 組織名。未所属は `"Unassigned"`、組織表にない ID は `"Unknown organization"`（`app/domain/network_projection.py:641,645`） |
| member_count | int | > 0、見えているノード数と一致 | 人数 |

#### GraphProjectionMeta（:177）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| lens | str | 空不可 | `"RELATIONSHIP_RELEVANCE"` |
| hops | int | 1 か 2（2-hop があれば 2） | 段数 |
| total_network_size | int | ≥ 見えているノード − 1 | 中心から 2 hop 以内の人数（中心を除く） |
| visible_node_count | int | = 1 + one_hop + two_hop | 見えているノード数 |
| one_hop_count / two_hop_count | int ≥ 0 | | 段ごとの数 |
| projection_version | str | 空不可 | `"graph-projection-v0.1.0"` |
| generated_at | datetime | aware | 生成時刻 |
| expanded_from_person_ids | tuple[UUID, ...] | 一意、() | 展開済みの人（順序つき） |
| soft_limit_exceeded | bool | False | ノード数が 60 を超えたか |

#### GraphProjection（:223）

| フィールド | 型 | 意味 |
|---|---|---|
| focal_person_id | UUID | 中心（本人） |
| nodes | tuple[GraphPersonNode, ...] | ノード（最大 80） |
| edges | tuple[GraphRelationshipEdge, ...] | エッジ |
| clusters | tuple[GraphCluster, ...] | クラスタ（ID 順） |
| meta | GraphProjectionMeta | メタ情報 |

#### NetworkProjectionConfig（`app/domain/network_projection.py:31`）— 9 章の定数表を参照。

内部型 `_DirectCandidate(person, profile, relevance, cluster_id)`（:72）、`_TeaserCandidate(person, relevance, cluster_id, paths, gateway_ids)`（:80）。

### 3.5 推薦（ドメイン・application）

#### Recommendation（`app/domain/recommendation.py:20`）

| フィールド | 型 | 既定 | 意味 |
|---|---|---|---|
| person_id | UUID | | 推薦する相手 |
| category | RecommendationType | | RECONNECT／DISCOVER／INVESTMENT |
| reason_code | RecommendationReasonCode | | 理由コード |
| reason_text | str | | 画面に出す理由（日本語） |
| last_contact_at | datetime \| None | | 最後の交流（DISCOVER は None） |
| relationship_state | RelationshipState \| None | | 関係状態（プロファイルがなければ None） |
| historical_depth | float | 0.0 | RECONNECT は深さ。**INVESTMENT では `relationship_strength` を入れている**（`app/application/recommendations.py:312`）。API は RECONNECT 以外では出さない |

#### PersonContextSet（`app/domain/discover_engine.py:28`）

| フィールド | 型 | 意味 |
|---|---|---|
| project_ids | frozenset[UUID] | 参加したプロジェクト（期間の絞り込みなし） |
| community_ids | frozenset[UUID] | `left_at is None` の所属 |
| activity_ids | frozenset[UUID] | `visibility != PRIVATE` の活動 |
| org_unit_id | UUID \| None | 主組織 |

#### RecommendationFeedbackEvent（`app/domain/recommendation_feedback.py:9`）

| フィールド | 型 | 意味 |
|---|---|---|
| id | UUID | フィードバック ID |
| current_person_id | UUID | フィードバックした本人 |
| subject_person_id | UUID | 推薦された相手 |
| category | RecommendationType | 推薦の種類 |
| reason_code | RecommendationReasonCode | 理由コード（REDUCE_SIMILAR の抑制に使う） |
| feedback_type | RecommendationFeedbackType | 種類 |
| occurred_at | datetime | 記録時刻（サーバーの現在時刻） |
| client_request_id | str | 冪等キー（本人ごと） |

#### RecommendedPerson（`app/application/recommendations.py:100`）

| フィールド | 型 | 既定 | 意味 |
|---|---|---|---|
| recommendation | Recommendation | | 推薦本体 |
| display_name | str | | 表示名 |
| role | str \| None | | 役割 |
| organization_id | UUID \| None | | 主組織 ID |
| organization_name | str \| None | | 主組織名 |
| location | str \| None | | 拠点 |
| avatar_url | str \| None | | 写真 |
| skill_names | tuple[str, ...] | () | 公開スキル名（非公開は入らない） |

### 3.6 ホームフィード・Ramp・ギャップ・気づき（ドメイン・application）

| 型 | フィールド |
|---|---|
| `NetworkUpdateItem`（`app/domain/home_feed.py:15`） | type: NetworkUpdateType, person_id: UUID, occurred_at: datetime, label: str |
| `NetworkInsight`（:23） | text: str, active_count: int, dormant_count: int |
| `EnrichedNetworkUpdate`（`app/application/home_feed.py:17`） | item, display_name, role, avatar_url |
| `RampCandidate`（`app/domain/ramp_engine.py:37`） | person_id, score: int, reason_codes: tuple[str, ...]（"ORG_PROXIMITY"、"COMMON_COMMUNITY"） |
| `RampRecommendation`（`app/application/network_ramp.py:31`） | person: Person, score: int, reason_codes |
| `NetworkRampResult`（:38） | eligible: bool, phase: NetworkRampPhase \| None, phase_label: str \| None, recommendations: tuple, insight: str \| None |
| `NetworkGapItem`（`app/domain/network_gap_engine.py:15`） | gap_type, label, severity, organization_id=None, organization_name=None |
| `NetworkGapReport`（:24） | gaps: tuple[NetworkGapItem, ...] |
| `InsightAction`（`app/domain/insights.py:35`） | kind: ActionKind, label: str, organization_id: UUID \| None = None |
| `Insight`（:42） | insight_id: str（`org_bridge:{uuid}` か `skill_visibility`）, kind, headline, basis, action |

### 3.7 人の検索・詳細（application, `app/application/people.py`）

| 型 | フィールド（型、既定） |
|---|---|
| `NamedContext`（:53） | id: UUID, name: str |
| `PersonIdentity`（:59） | person_id, display_name, role, organization: NamedContext \| None, location, avatar_url |
| `RelationshipSummary`（:69） | connection_type: ConnectionType, state: RelationshipState \| None, label: str, last_contact_at, known_since, known_duration_days: int \| None, history_note: str \| None, is_mentoring: bool = False |
| `TimelineItem`（:81） | item_type: TimelineItemType, title: str, occurred_at, ended_at=None, context: NamedContext \| None = None |
| `CommonContext`（:90） | mutual_connections: tuple[PersonIdentity] = (), activities, communities, skills, projects: tuple[NamedContext] = () |
| `PersonDetail`（:99） | person, relationship, timeline, common_context, connection_paths: tuple[tuple[UUID, ...], ...] |
| `PersonSearchResult`（:108） | person, connection_type, relationship_state, relationship_label, connection_path: tuple[UUID, ...], common_context |
| `PersonSearchPage`（:118） | items, next_cursor: str \| None |
| `PersonSearchCriteria`（:124） | query: str（strip 後 ≤100）, limit: int = 20（1〜50）, cursor=None, organization_id=None, community_id=None, activity_id=None, skill_id=None |
| `_Snapshot`（:171） | 各ファクトのタプル、profiles、as_of |

### 3.8 交流の取り込み（application）

| 型 | フィールド |
|---|---|
| `CaptureInteractionCommand`（`app/application/interactions.py:48`） | current_person_id, other_person_ids: tuple[UUID, ...], type, duration_bucket, occurred_at（UTC 化）, client_request_id: UUID, context_tag=None, business_context_ref=None |
| `CaptureInteractionResult`（:67） | interaction_id, other_person_ids, occurred_at, type, duration_bucket, replayed: bool |

### 3.9 推薦効果の測定（`app/domain/effect_measurement.py`、`app/application/effect_measurement.py`）

| 型 | フィールド |
|---|---|
| `Window`（domain :87） | person: str（仮名）, arm: Arm, cohort: Cohort, opened_on: date, recommended: bool = False, contacted: bool = False |
| `CellKey`（:119） | arm, cohort, period: str（"YYYY-MM" か "all"） |
| `Cell`（:126） | persons: int = 0, contacted: int = 0 |
| `ReportCell`（:164） | arm, cohort, period, persons: int \| None, contacted: int \| None（None は隠した値。0 に置き換えない） |
| `Comparison`（:175） | cohort, period, difference_points: float（ポイント差、小数 1 桁） |
| `Report`（:184） | min_cell: int, cells, comparisons, notes: tuple[str, ...]（NOT_PROOF, SMALL_CELLS） |
| `Status`（application :54） | participants: dict[Cohort, int], open_windows: int, due_windows: int |
| `Purge`（:63） | participants, windows, counters: int; total（合計） |

### 3.10 API スキーマ（`app/models/`）

JSON キーは camelCase。「必須」は既定値なし。

#### ErrorDetailSchema / ErrorResponseSchema（`app/models/errors.py:4,10`）

| フィールド | 型 | 意味 |
|---|---|---|
| error.code | str | エラーコード |
| error.message | str | 安全なメッセージ（英語） |
| error.request_id | str | `req_{hex}`（JSON では `requestId`） |

#### HealthResponse（`app/models/health.py:6`）

| フィールド | 型 | 既定 |
|---|---|---|
| status | Literal["ok"] | "ok" |

#### PersonSchema / ExternalIdentifierSchema / InteractionEventSchema（`app/models/domain.py:29-117`）

ファクトの投入用です（この章の API は使いません）。`PersonSchema` は `Person` と同じフィールドで、`model_validator` で `to_domain()` を呼んでドメインの検証をかけます（:52-55）。`InteractionEventSchema` は `confidence: float = Field(ge=0, le=1, allow_inf_nan=False)`、`conversation_participant_count: int | None = Field(ge=2)` で、同じくドメインの検証をかけます（:93-96）。`context_tag`・`business_context_ref` は持ちません。

#### グラフ（`app/models/network.py`）

`GraphClusterSchema`（:19）

| フィールド | 型 | 制約 |
|---|---|---|
| id | str | 必須 |
| label | str | 必須 |
| member_count | int | > 0 |

`GraphPersonNodeSchema`（:25）

| フィールド | 型 | 制約・既定 |
|---|---|---|
| person_id | UUID | 必須 |
| display_name | str | 必須 |
| short_role | str \| None | 必須（null 可） |
| avatar_url | str \| None | 必須（null 可） |
| hop | int | 0〜2 |
| cluster_id | str | 必須 |
| relevance | float | 0〜1、有限 |
| is_potential | bool | 必須 |
| relationship_state | RelationshipState \| None | None |
| mutual_connection_ids | tuple[UUID, ...] \| None | None（hop2 のときだけ値を入れる, :50） |
| shortest_paths | tuple[tuple[UUID, ...], ...] \| None | None（hop2 のときだけ） |

`GraphRelationshipEdgeSchema`（:55）

| フィールド | 型 | 制約・既定 |
|---|---|---|
| source_person_id, target_person_id | UUID | 必須 |
| edge_type | GraphEdgeType | 必須 |
| width | GraphEdgeWidth | 必須 |
| opacity | GraphEdgeOpacity | 必須 |
| style | GraphEdgeStyle | 必須 |
| relationship_state | RelationshipState \| None | None |
| relationship_strength | float \| None | 0〜1、None |
| current_activation | float \| None | 0〜1、None |

`GraphProjectionMetaSchema`（:71）

| フィールド | 型 | 制約・既定 |
|---|---|---|
| lens | str | 必須 |
| hops | int | 1〜2 |
| total_network_size | int | ≥ 0 |
| visible_node_count | int | 1〜80 |
| one_hop_count | int | 0〜79 |
| two_hop_count | int | 0〜79 |
| projection_version | str | 必須 |
| generated_at | AwareDatetime | 必須 |
| expanded_from_person_ids | tuple[UUID, ...] | () |
| soft_limit_exceeded | bool | False |

`GraphProjectionSchema`（:84）：focal_person_id: UUID, nodes, edges, clusters, meta。`model_validator` でノード数・hop 別の数がメタと一致することを確かめます（:91-99）。

`GraphExpansionRequestSchema`（:112）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| selected_person_id | UUID | 必須 | 今回展開する人 |
| expanded_from_person_ids | tuple[UUID, ...] | 最大 80 件、一意、() | これまでに展開した人（順序どおり） |

`selected_person_id` が履歴に含まれていると検証エラー（:120-121）。

#### 人（`app/models/people.py`）

| スキーマ | フィールド（型、既定） |
|---|---|
| `NamedContextSchema`（:10） | id: UUID, name: str |
| `PersonIdentitySchema`（:15） | person_id: UUID, display_name: str, role: str \| None, organization: NamedContextSchema \| None, location: str \| None, avatar_url: str \| None（いずれも必須、null 可） |
| `RelationshipSummarySchema`（:24） | connection_type: ConnectionType, state: RelationshipState \| None, label: str, last_contact_at: AwareDatetime \| None, known_since: AwareDatetime \| None, known_duration_days: int \| None, history_note: str \| None, is_mentoring: bool = False |
| `TimelineItemSchema`（:35） | item_type: TimelineItemType, title: str, occurred_at: AwareDatetime, ended_at: AwareDatetime \| None = None, context: NamedContextSchema \| None = None |
| `CommonContextSchema`（:43） | mutual_connections: tuple[PersonIdentitySchema] = (), activities / communities / skills / projects: tuple[NamedContextSchema] = () |
| `PersonDetailSchema`（:51） | person, relationship, timeline, common_context, connection_paths: tuple[tuple[UUID, ...], ...] |
| `PersonSearchResultSchema`（:59） | person, connection_type, relationship_state: RelationshipState \| None, relationship_label: str, connection_path: tuple[UUID, ...], common_context |
| `PersonSearchPageSchema`（:68） | items: tuple[PersonSearchResultSchema, ...], next_cursor: str \| None |

#### 交流（`app/models/interactions.py`）

`InteractionContextTag = Literal["social", "business", "project"]`（:9）、`AnalogCaptureType` は ALLOWED_ANALOG_TYPES と同じ 8 種の Literal（:11-20）。

`InteractionCaptureRequestSchema`（:23）

| フィールド | 型 | 制約・既定 | 意味 |
|---|---|---|---|
| client_request_id | UUID | 必須 | 冪等キー |
| other_person_id | UUID \| None | None | 旧形式（非推奨） |
| other_person_ids | list[UUID] \| None | 1〜5 件、重複不可、None | 相手 |
| type | AnalogCaptureType | 必須 | 交流の種類（8 種） |
| duration_bucket | DurationBucket | 必須 | 長さ |
| occurred_at | AwareDatetime | 必須 | 日時（タイムゾーン必須） |
| context_tag | "social" \| "business" \| "project" \| None | None | 文脈タグ |
| business_context_ref | str \| None | None | 業務の参照（長さの制限なし） |

`other_person_id` と `other_person_ids` の両方がないと検証エラー。`other_person_ids` がなければ `[other_person_id]` に置き換えます。**両方あるときは `other_person_id` を黙って無視**します（:35-43）。

`InteractionCaptureResultSchema`（:46）：interaction_id: UUID, other_person_ids: list[UUID], occurred_at: AwareDatetime, type: AnalogCaptureType, duration_bucket: DurationBucket, replayed: bool。

#### 推薦（`app/models/recommendations.py`）

| スキーマ | フィールド（型、制約・既定） |
|---|---|
| `RecommendationPersonSchema`（:10） | person_id: UUID, display_name: str, role=None, organization_id=None, organization_name=None, location=None, avatar_url=None, skill_names: list[str] = [] |
| `RecommendationSchema`（:21） | person, category: RecommendationType, reason_code: RecommendationReasonCode, reason_text: str, last_contact_at: AwareDatetime \| None = None, relationship_state=None, historical_depth: float \| None = None |
| `RecommendationsResponseSchema`（:31） | items: tuple[RecommendationSchema, ...] |
| `RecommendationFeedbackRequestSchema`（:35） | subject_person_id: UUID, category: RecommendationType, reason_code: RecommendationReasonCode, feedback_type: RecommendationFeedbackType, client_request_id: str（1〜128 文字） |
| `RecommendationFeedbackResponseSchema`（:43） | feedback_id: UUID, subject_person_id: UUID, feedback_type, occurred_at: AwareDatetime, replayed: bool = False |

#### ホームフィード（`app/models/home_feed.py`）

| スキーマ | フィールド |
|---|---|
| `NetworkUpdatePersonSchema`（:8） | person_id: UUID, display_name: str, role=None, avatar_url=None |
| `NetworkUpdateItemSchema`（:15） | type: NetworkUpdateType, person, occurred_at: datetime, label: str |
| `NetworkInsightSchema`（:22） | text: str, active_count: int, dormant_count: int |
| `HomeFeedResponseSchema`（:28） | network_updates: tuple[NetworkUpdateItemSchema, ...], insight |

#### ネットワークヘルス（`app/models/network_health.py:4`）

| フィールド | 型 | 意味 |
|---|---|---|
| total_connections | int | 本人を含むプロファイルの数 |
| active_count | int | ACTIVE＋CLOSE |
| close_count | int | CLOSE |
| dormant_count | int | DORMANT |
| weak_tie_count | int | WEAK |
| active_ratio | float | active_count ÷ total（小数 3 桁） |
| reconnect_due_count | int | `is_reconnect_due` の数 |
| renewal_count | int | `is_reunion` の数 |
| avg_relationship_strength | float | 強さの平均（小数 3 桁） |
| avg_reciprocity | float | 相互性の平均（小数 3 桁） |
| avg_channel_diversity | float | チャネル多様性の平均（小数 3 桁） |

#### Network Ramp（`app/models/network_ramp.py`）

| スキーマ | フィールド |
|---|---|
| `RampPersonSchema`（:7） | person_id: UUID, display_name: str, role=None, avatar_url=None |
| `RampRecommendationSchema`（:14） | person, type: str = "RAMP", reason_codes: tuple[str, ...], score: int |
| `NetworkRampResponseSchema`（:21） | eligible: bool, phase: NetworkRampPhase \| None = None, phase_label: str \| None = None, recommendations: tuple, insight: str \| None = None |

#### ギャップ・気づき（`app/models/network_gap.py`、`app/models/insights.py`）

| スキーマ | フィールド |
|---|---|
| `NetworkGapItemSchema`（network_gap :6） | gap_type: "ORG_DIVERSITY" \| "LOCATION_DIVERSITY", label: str, severity: "LOW" \| "MEDIUM" \| "HIGH"（組織 ID・組織名は出さない） |
| `NetworkGapResponseSchema`（:12） | gaps: list[NetworkGapItemSchema] |
| `InsightActionSchema`（insights :7） | kind: "PEOPLE_SEARCH" \| "SETTINGS_SKILLS", label: str, organization_id: UUID \| None = None |
| `InsightSchema`（:13） | insight_id: str, kind: "ORG_BRIDGE" \| "SKILL_VISIBILITY", headline: str, basis: str, action |
| `InsightsResponseSchema`（:21） | items: list[InsightSchema], notice: str |

#### スキル・閲覧・協働（`app/models/my_skills.py`、`profile_views.py`、`project_compatibility.py`、`scout.py`）

| スキーマ | フィールド（型、制約・既定） |
|---|---|
| `MySkillSchema`（my_skills :7） | skill_id: UUID, name: str, declared_at: datetime, is_public: bool = False |
| `MySkillsResponseSchema`（:14） | skills: list[MySkillSchema] |
| `AddSkillRequestSchema`（:18） | skill_id: UUID |
| `ToggleSkillVisibilitySchema`（:22） | is_public: bool |
| `ProfileViewerSchema`（profile_views :7） | viewer: PersonIdentitySchema, viewed_at: datetime |
| `ProfileViewsResponseSchema`（:12） | viewers: list[ProfileViewerSchema], window_days: int = 30, sharing_enabled: bool = False |
| `ProfileViewSharingSchema`（:18） | enabled: bool（応答と PUT の本文を兼ねる） |
| `SkillSchema`（project_compatibility :9） | skill_id: UUID, name: str |
| `SkillsResponseSchema`（:14） | skills: list[SkillSchema] |
| `LocationsResponseSchema`（:18） | locations: list[str] |
| `CollaborationOutcomeRequestSchema`（:22） | event_type: str（正規表現 `^(TEAM_SUGGESTION_ACCEPTED\|CONTACT_INITIATED)$`）, team_member_ids: list[UUID]（1〜10 件）, context_skill_ids: list[UUID]（1〜8 件）, preferred_location: str \| None = None, team_id: str \| None（最大 32 文字）= None |
| `CollaborationOutcomeResponseSchema`（:30） | event_id: UUID, recorded_at: datetime |
| `ScoutSkillSchema`（scout :7） | skill_id: UUID, name: str |
| `ScoutPersonSchema`（:12） | person: PersonIdentitySchema, public_skills: list[ScoutSkillSchema] |
| `ScoutSearchResponseSchema`（:17） | items: list[ScoutPersonSchema], skill_name: str \| None = None |

#### ビジネスネットワーキング・価値台帳

| スキーマ | フィールド |
|---|---|
| `BusinessNetworkingPersonSchema`（`app/models/business_networking.py:9`） | person_id: UUID, display_name: str, role=None, organization_name=None, avatar_url=None, skill_names: list[str] = [], tier: "direct" \| "intro" \| "nurture", reason_text: str |
| `BusinessNetworkingCandidatesSchema`（:20） | skill_name: str, direct / intro / nurture: list[BusinessNetworkingPersonSchema] = [] |
| `ActionOutcomesSchema`（`app/models/action_outcomes.py:4`） | contacted_count: int, deepened_count: int, window_days: int, deepened_ratio: float |

---

## 4. API 設計

### 4.0 共通事項

- 接頭辞：`/health` 以外は `/api/v1`（`app/api/router.py:19-32`）。
- 本人の決め方：`/health` 以外はすべて `CurrentPersonId`（2.15 節）。開発・テスト環境では `X-Network-Compass-Persona` ヘッダー（最大 32 文字、例 `P001`）、なければ設定の既定ペルソナ（`A001`）。**本番では常に 401 `AUTHENTICATION_REQUIRED`**。クエリやパスで「誰として」を指定する手段はありません。
- 共通の失敗：ペルソナ不明 401 `INVALID_DEVELOPMENT_PERSONA`、入力検証 422 `INVALID_REQUEST`、想定外 500 `INTERNAL_ERROR`（8 章）。以下の表では、これら共通のものは省き、その API に固有のものだけ書きます。
- 応答ヘッダー：すべての応答に `X-Request-ID: req_{32桁hex}`（`app/main.py:136-144`）。
- CORS：許可メソッドは `GET, POST, OPTIONS` だけ、許可ヘッダーは `Accept, Content-Type, X-Network-Compass-Persona`（`app/main.py:128-134`）。PATCH・PUT・DELETE の API は、別オリジンのブラウザからは事前確認で止まります（12 章）。
- トランザクション：書き込みは `transaction_boundary(session)`（`app/infrastructure/database.py:58-64`。成功でコミット、例外でロールバックして再送出）。
- 監査ログ：この章の API はどれも監査ログを書きません。

### 4.1 一覧

| # | メソッド | パス | 実装 | 書き込み |
|---|---|---|---|---|
| 1 | GET | `/health` | `app/api/routes/health.py:8` | なし |
| 2 | GET | `/api/v1/me` | `app/api/routes/me.py:42` | なし |
| 3 | GET | `/api/v1/me/network-gaps` | `me.py:69` | なし |
| 4 | GET | `/api/v1/me/insights` | `me.py:96` | なし |
| 5 | GET | `/api/v1/me/skills` | `me.py:126` | なし |
| 6 | POST | `/api/v1/me/skills` | `me.py:151` | person_skills |
| 7 | PATCH | `/api/v1/me/skills/{skill_id}` | `me.py:177` | person_skills |
| 8 | DELETE | `/api/v1/me/skills/{skill_id}` | `me.py:204` | person_skills |
| 9 | GET | `/api/v1/me/profile-views` | `me.py:219` | なし |
| 10 | GET | `/api/v1/me/profile-view-sharing` | `me.py:268` | なし |
| 11 | PUT | `/api/v1/me/profile-view-sharing` | `me.py:282` | 同意・閲覧記録 |
| 12 | POST | `/api/v1/me/collaboration-outcomes` | `me.py:299` | 協働成果イベント |
| 13 | GET | `/api/v1/me/network` | `app/api/routes/network.py:41` | なし |
| 14 | POST | `/api/v1/me/network/expand` | `network.py:60` | なし |
| 15 | GET | `/api/v1/people/locations` | `app/api/routes/people.py:49` | なし |
| 16 | GET | `/api/v1/people/me` | `people.py:69` | なし |
| 17 | GET | `/api/v1/people/search` | `people.py:96` | なし |
| 18 | GET | `/api/v1/people/{personId}` | `people.py:128` | 閲覧記録（条件つき） |
| 19 | POST | `/api/v1/interactions` | `app/api/routes/interactions.py:63` | 交流イベント・関係プロファイル・IRA 窓 |
| 20 | GET | `/api/v1/me/recommendations` | `app/api/routes/recommendations.py:69` | IRA 窓（条件つき） |
| 21 | POST | `/api/v1/me/recommendations/feedback` | `recommendations.py:139` | フィードバック |
| 22 | GET | `/api/v1/me/home-feed` | `app/api/routes/home_feed.py:37` | なし |
| 23 | GET | `/api/v1/me/network-health` | `app/api/routes/network_health.py:33` | なし |
| 24 | GET | `/api/v1/me/network-ramp` | `app/api/routes/network_ramp.py:36` | なし |
| 25 | GET | `/api/v1/scout/search` | `app/api/routes/scout.py:16` | なし |
| 26 | GET | `/api/v1/skills` | `app/api/routes/skills.py:10` | なし |
| 27 | GET | `/api/v1/me/action-outcomes` | `app/api/routes/action_outcomes.py:30` | なし |
| 28 | GET | `/api/v1/me/business-networking-candidates` | `app/api/routes/business_networking.py:44` | なし |

全 28 本です。

### 4.2 GET /health

| 項目 | 内容 |
|---|---|
| 本人 | 不要 |
| 応答 | 200 `HealthResponse` `{"status":"ok"}` |
| 副作用 | なし（DB も見ない） |

### 4.3 GET /api/v1/me

| 項目 | 内容 |
|---|---|
| 本人 | CurrentPersonId |
| 応答 | 200 `PersonIdentitySchema`（本人の表示名・役割・主組織・拠点・写真） |
| 固有エラー | 404 `PERSON_NOT_FOUND`「Current user not found.」（本人が人リストにいない。実際にはペルソナ解決で先に 401 になる） |
| 処理 | 全員を読み、本人を探し、組織表から主組織を探す |
| 副作用・冪等性 | なし・冪等 |

### 4.4 GET /api/v1/me/network-gaps

| 項目 | 内容 |
|---|---|
| 応答 | 200 `NetworkGapResponseSchema`（`gaps` は最大 3 件。組織 ID・組織名は返さない） |
| 処理 | `NetworkGapQueryService.get_gaps`（5.7 節） |
| 副作用 | なし |

### 4.5 GET /api/v1/me/insights

| 項目 | 内容 |
|---|---|
| 応答 | 200 `InsightsResponseSchema`（`items` 最大 3 件、`notice` は `app/domain/insights.py:19` の文） |
| 処理 | `InsightsQueryService.get_for_current_user`（5.7 節） |
| 副作用 | なし。気づきを見たことも記録しない |

### 4.6 GET /api/v1/me/skills

| 項目 | 内容 |
|---|---|
| 応答 | 200 `MySkillsResponseSchema`（本人のスキル全部、公開・非公開とも。skill_id 順） |
| 処理 | `list_person_skills_for(本人)`。スキル表にない ID は落とす |

### 4.7 POST /api/v1/me/skills

| 項目 | 内容 |
|---|---|
| 本文 | `AddSkillRequestSchema { skillId: UUID }` |
| 応答 | 201 `MySkillSchema`（`declaredAt` は今、`isPublic` は false） |
| 固有エラー | 404 `SKILL_NOT_FOUND` |
| 副作用 | `add_person_skill`：まだなければ追加（非公開） |
| 冪等性 | 2 回目は何も書かないが、応答は 201 で `declaredAt` は今・`isPublic` は false（実際の行と違うことがある。12 章） |

### 4.8 PATCH /api/v1/me/skills/{skill_id}

| 項目 | 内容 |
|---|---|
| パス | `skill_id: UUID`（パス変数名は snake_case のまま） |
| 本文 | `ToggleSkillVisibilitySchema { isPublic: bool }` |
| 応答 | 200 `MySkillSchema`（`declaredAt` は今、`isPublic` は要求どおり） |
| 固有エラー | 404 `SKILL_NOT_FOUND`（スキル表にない） |
| 副作用 | 本人×スキルの行の `is_public` を更新。本人がそのスキルを持っていなくても 0 行更新で 200 を返す |
| 冪等性 | 冪等 |

### 4.9 DELETE /api/v1/me/skills/{skill_id}

| 項目 | 内容 |
|---|---|
| 応答 | 204（本文なし） |
| 副作用 | 本人×スキルの行を削除。存在しなくても 204。スキル表の確認もしない |
| 冪等性 | 冪等 |

### 4.10 GET /api/v1/me/profile-views

| 項目 | 内容 |
|---|---|
| 応答 | 200 `ProfileViewsResponseSchema` |
| 処理 | 本人が同意していなければ `viewers=[]`、`windowDays=30`、`sharingEnabled=false`。同意していれば、30 日以内に本人を見た人のうち**今も同意している人**を、最後に見た時刻の新しい順に最大 50 人（`app/infrastructure/persistence/repositories.py:1016-1042`）。人リストにいない人は落とす |
| 副作用 | なし |

### 4.11 GET /api/v1/me/profile-view-sharing

| 項目 | 内容 |
|---|---|
| 応答 | 200 `ProfileViewSharingSchema { enabled }`（同意の行があるか） |

### 4.12 PUT /api/v1/me/profile-view-sharing

| 項目 | 内容 |
|---|---|
| 本文 | `ProfileViewSharingSchema { enabled: bool }`（知らないキーは 422） |
| 応答 | 200 `{ enabled }` |
| 副作用 | true：同意の行がなければ作る（`consented_at` は今）。false：同意の行を消し、本人が**見た**記録と**見られた**記録をすべて削除（`repositories.py:966-982`） |
| 冪等性 | 冪等（true を 2 回送っても行は 1 つ） |

### 4.13 POST /api/v1/me/collaboration-outcomes

| 項目 | 内容 |
|---|---|
| 本文 | `CollaborationOutcomeRequestSchema`（3.10 節） |
| 応答 | 201 `CollaborationOutcomeResponseSchema { eventId, recordedAt }` |
| 固有エラー | 400 `INVALID_EVENT_TYPE`（列挙にない。ただしスキーマの正規表現で先に 422 になるので、実際には届かない） |
| 副作用 | `CollaborationOutcomeRepository.add`：行為者＝本人、メンバー ID とスキル ID は JSON 文字列で保存（`repositories.py:926-952`）。メンバー・スキルの存在は確認しない |
| 冪等性 | 冪等でない（毎回新しい `event_id`） |

### 4.14 GET /api/v1/me/network

| 項目 | 内容 |
|---|---|
| 応答 | 200 `GraphProjectionSchema`（`response_model_exclude_none=True` なので null の項目は出ない） |
| 処理 | `PersonalNetworkProjectionQueryService.get_for_current_user`（5.3 節）。中心 1、1-hop 最大 24、2-hop 最大 12 |
| 固有エラー | 中心の人が人リストにないと domain が `ValueError` を投げるが、ルーターは捕まえないので 500（ペルソナ解決を通っていれば起きない） |
| 副作用 | なし |

### 4.15 POST /api/v1/me/network/expand

| 項目 | 内容 |
|---|---|
| 本文 | `GraphExpansionRequestSchema { selectedPersonId, expandedFromPersonIds[≤80, 一意] }`。選んだ人が履歴にあれば 422 |
| 応答 | 200 `GraphProjectionSchema`（初期投影に、履歴の展開と今回の展開を順に重ねたもの） |
| 固有エラー | 400 `INVALID_NETWORK_EXPANSION`「The requested network expansion is not available.」：履歴か今回の人が、その時点の投影に見えていないなど、サービスが `ValueError` を投げたとき（`network.py:75-86`） |
| 副作用・冪等性 | なし・同じ入力とデータなら同じ結果（決定的） |

### 4.16 GET /api/v1/people/locations

| 項目 | 内容 |
|---|---|
| 応答 | 200 `LocationsResponseSchema`（全員の拠点の重複なし・昇順。None と空は除く） |

### 4.17 GET /api/v1/people/me

`/api/v1/me` と同じ内容です（実装は別, `people.py:69-93`）。404 `PERSON_NOT_FOUND`「Current user not found.」。

### 4.18 GET /api/v1/people/search

| 項目 | 内容 |
|---|---|
| クエリ | `q`（0〜100 文字、既定 ""）、`limit`（1〜50、既定 20）、`cursor`（最大 2048 文字）、`organizationId`・`communityId`・`activityId`・`skillId`（UUID） |
| 応答 | 200 `PersonSearchPageSchema` |
| 固有エラー | 400 `INVALID_CURSOR`「The search cursor is invalid.」（`app/main.py:155-165`） |
| 処理 | 5.8 節。本人は結果に出ない。空の `q` は全員に一致 |
| 副作用 | なし |

### 4.19 GET /api/v1/people/{personId}

| 項目 | 内容 |
|---|---|
| パス | `personId: UUID` |
| 応答 | 200 `PersonDetailSchema` |
| 固有エラー | 404 `PERSON_NOT_FOUND`「The requested person was not found.」 |
| 処理 | `PeopleQueryService.get_detail`（5.8 節） |
| 副作用 | 対象が本人でなければ `ProfileViewRepository.record_view`（`people.py:150-157`）。**見た人と見られた人の両方が同意しているときだけ**、かつ同じ組の記録が直近 3600 秒になければ、1 行書く（`repositories.py:984-1014`）。同意がなければ何も書かない |
| 冪等性 | 応答は冪等。閲覧記録は 1 時間に 1 回まで |

### 4.20 POST /api/v1/interactions

| 項目 | 内容 |
|---|---|
| 本文 | `InteractionCaptureRequestSchema`（3.10 節）。相手は 1〜5 人、種類はアナログ 8 種 |
| 応答 | 新規 201 / 再送 200。`InteractionCaptureResultSchema` |
| 固有エラー | 400 `INVALID_INTERACTION`「The interaction could not be recorded with those details.」、404 `PERSON_NOT_FOUND`、409 `IDEMPOTENCY_CONFLICT`「This interaction request was already used with different details.」 |
| 処理 | 5.9 節 |
| 副作用 | 交流イベント 1 件と参加者行、本人と各相手のペアの関係プロファイルを upsert（1 トランザクション）。その後、別にコミットして IRA の窓に「接触あり」を記録（測定が有効で、本人が参加者で、窓が開いているときだけ） |
| 冪等性 | 冪等キーは `(本人, client_request_id)`。`external_event_id = "{本人UUID}:{client_request_id}"`、`source_system = "network-compass-self-report"`。同じ内容の再送は 200 `replayed: true` で書き込みなし。違う内容なら 409 |

### 4.21 GET /api/v1/me/recommendations

| 項目 | 内容 |
|---|---|
| クエリ | `type`（任意の文字列。`"investment"` のときだけ INVESTMENT、それ以外・未指定は RECONNECT＋DISCOVER）、`limit`（1〜6、既定 3。種類ごとに適用）、`skill`（1〜100 文字。INVESTMENT のときだけ効く。保存しない） |
| 応答 | 200 `RecommendationsResponseSchema`（`response_model_exclude_none=True`）。`historicalDepth` は RECONNECT のときだけ値を入れる（`recommendations.py:128-132`）。強さ・活性・確からしさ・休眠比は出さない |
| 処理 | 5.2 節。最後に `MeasurementGate.recommendations_for` を通す（`recommendations.py:108`） |
| 副作用 | 測定が有効で本人が参加者なら、窓を開く（なければ作る）。比較群（HOLDOUT）なら**空の items** を返す。推薦群で 1 件以上あれば窓に「推薦あり」を記録 |
| 冪等性 | 応答は時刻（フィードバックの抑制期間、週ごとの並び）とデータで変わる |

### 4.22 POST /api/v1/me/recommendations/feedback

| 項目 | 内容 |
|---|---|
| 本文 | `RecommendationFeedbackRequestSchema { subjectPersonId, category, reasonCode, feedbackType, clientRequestId(1〜128) }` |
| 応答 | 新規 201 / 再送 200（`replayed: true`）。`RecommendationFeedbackResponseSchema` |
| 固有エラー | 400 `SELF_FEEDBACK`「Cannot record feedback for yourself.」、404 `PERSON_NOT_FOUND`、409 `IDEMPOTENCY_CONFLICT`「This feedback request was already used with different details.」 |
| 処理 | ① 相手が本人なら 400。② 相手がいなければ 404。③ `(本人, clientRequestId)` で既存を探し、相手・種類・理由・フィードバック種類のどれかが違えば 409、同じなら既存を 200 で返す。④ なければ `occurred_at = 今` で保存して 201 |
| 副作用 | `recommendation_feedback` に 1 行 |
| 冪等性 | 冪等キー `(本人, clientRequestId)` |

この API はフィードバックを保存するだけで、IRA の測定には触れません（`CONTACTED` でも `note_contact` は呼ばない）。

### 4.23 GET /api/v1/me/home-feed

| 項目 | 内容 |
|---|---|
| 応答 | 200 `HomeFeedResponseSchema`（更新は最大 5 件、インサイト 1 つ） |
| 処理 | 5.4 節（窓 14 日） |
| 副作用 | なし |

### 4.24 GET /api/v1/me/network-health

| 項目 | 内容 |
|---|---|
| 応答 | 200 `NetworkHealthSchema` |
| 処理 | 5.6 節。ルーターの中で計算する |
| 副作用 | なし |

### 4.25 GET /api/v1/me/network-ramp

| 項目 | 内容 |
|---|---|
| 応答 | 200 `NetworkRampResponseSchema`。対象外は `eligible: false`、`recommendations: []`、ほかは null |
| 処理 | 5.5 節 |
| 副作用 | なし |

### 4.26 GET /api/v1/scout/search

| 項目 | 内容 |
|---|---|
| クエリ | `skillId: UUID`（必須） |
| 応答 | 200 `ScoutSearchResponseSchema`（そのスキルを公開した人全員。本人も含みうる。件数の上限なし。各人の公開スキル一覧つき） |
| 固有エラー | 404 `SKILL_NOT_FOUND`「Skill not found.」 |
| 並び | `list_people_with_public_skill` の SQL に ORDER BY がないので、DB の返す順（`repositories.py:394-401`） |
| 副作用 | なし |

### 4.27 GET /api/v1/skills

| 項目 | 内容 |
|---|---|
| 応答 | 200 `SkillsResponseSchema`（全スキル） |

### 4.28 GET /api/v1/me/action-outcomes

| 項目 | 内容 |
|---|---|
| 応答 | 200 `ActionOutcomesSchema`（`windowDays` は常に 90） |
| 処理 | 5.10 節 |
| 副作用 | なし |

### 4.29 GET /api/v1/me/business-networking-candidates

| 項目 | 内容 |
|---|---|
| クエリ | `skill_id: UUID`（必須。**alias がないのでクエリ名は `skill_id`**。scout の `skillId` と違う） |
| 応答 | 200 `BusinessNetworkingCandidatesSchema`（direct・intro・nurture 各最大 5 人） |
| 固有エラー | 404 `SKILL_NOT_FOUND`「The requested skill was not found.」 |
| 処理 | 5.11 節 |
| 副作用 | なし |

---

## 5. 処理設計

### 5.1 関係の強さと状態の計算（`RelationshipEngine.derive_profile`, `app/domain/relationship_engine.py:38-183`）

定数は `RELATIONSHIP_MODEL_V1`（`app/domain/relationship_config.py:191-258`）。T = `calculated_at`（UTC）。

```
入力: pair (a, b), events, T, context(既定は全部0/False), coverage(既定 1.0/1.0)

1. 対象イベント E = { e | e.occurred_at ≤ T かつ a,b ∈ e.participant_ids }
   (occurred_at, id.int) の昇順。E が空なら None を返す。                       (:48-61)
2. social = clamp01(1 - exp(-(0.16*共有コミュニティ数 + 0.20*共有活動数
                               + 0.24*共有プロジェクト数 + 0.08*同じ主組織(0/1))))   (:223-230)
3. 各 e ∈ E について                                                          (:73-96)
     n        = e.conversation_participant_count または 参加者数
     group    = 1 / sqrt(max(n - 1, 1))
     dur      = duration_weights[e.duration_bucket]   (None=1.00, SHORT=0.75, MEDIUM=1.00, LONG=1.25)
     base     = type_weights[e.type] * group * dur
     ev       = base * e.confidence
     age      = max((T - e.occurred_at) 日, 0)
     h        = current_half_life_days[e.type]
     cur[ch]  += ev * 2^(-age / h)                  ch = e.channel
     hist[ch] += ev * 2^(-age / (h * 6.0))
     e.initiator が a か b なら dir[initiator] += ev * 2^(-age/h)
     conf_num += base * confidence ; conf_den += base
4. digital = 1 - exp(-cur[DIGITAL]/2.20) ; analog = 1 - exp(-cur[ANALOG]/2.20)
   current_activation = clamp01(union(digital, analog) + 0.08 * min(digital, analog))
     union(x,y) = x + y - x*y                                                 (:98-109)
5. hd = 1 - exp(-hist[DIGITAL]/4.00) ; ha = 1 - exp(-hist[ANALOG]/4.00)
   historical_depth = clamp01(union(hd, ha) + 0.08 * social)                  (:111-122)
6. reciprocity = 合計0なら0、そうでなければ clamp01(2*min(dir[a],dir[b]) / (dir[a]+dir[b]))  (:232-242)
7. channel_diversity = 1.0 (cur[DIGITAL] > 0 かつ cur[ANALOG] > 0) / それ以外 0.0  (:125-128)
8. relationship_strength = clamp01(0.62*current_activation + 0.32*historical_depth
                                   + 0.03*social + 0.015*reciprocity + 0.015*channel_diversity)  (:129-135)
9. 交流時刻の集合（重複時刻は1つ）times を昇順に。first = times[0], last = times[-1]
10. expected_cadence = cadence(times)                                        (:244-255)
      間隔 = 隣り合う times の差（日、正のものだけ）
      間隔の数 < 2 → 60.0
      それ以外 → min(max(median_low(間隔), 7.0), 180.0)
11. dormancy_ratio = max((T - last) 日, 0) / expected_cadence
12. state = 5.1.1 の判定
13. data_confidence = clamp01(0.60 * (conf_num/conf_den, den=0なら0)
                              + 0.25 * (coverage.digital + coverage.analog)/2
                              + 0.15 * (1 - exp(-|E| / 3.0)))                   (:154-163)
14. model_version = "relationship-v0.1.0"、calculated_at = T で RelationshipProfile を返す
```

種類ごとの重みと半減期（日）：

| InteractionType | 重み | 半減期 | InteractionType | 重み | 半減期 |
|---|---|---|---|---|---|
| TEAMS_CHAT | 0.85 | 45 | LUNCH | 1.45 | 120 |
| EMAIL | 0.65 | 60 | DINNER | 1.45 | 150 |
| ONLINE_1ON1 | 1.40 | 75 | COMMUNITY | 0.30 | 30 |
| GROUP_MEETING | 0.55 | 45 | ACTIVITY | 1.20 | 120 |
| OFFICE_CHAT | 1.00 | 60 | OTHER | 0.50 | 45 |
| COFFEE | 1.35 | 120 | MENTORING_SESSION | 1.60 | 90 |

#### 5.1.1 状態の判定（`_state`, :257-312）

上から順に調べ、最初に当てはまったものになります。`days_since_last = (T - last)` 日、`gap_before_latest = times[-1] - times[-2]`（1 件なら 0）、`prior_cadence = cadence(times[:-1])`、`reconnect_gap = max(120.0, 2.0 * prior_cadence)`、`age = (T - first)` 日。

| 順 | 状態 | 条件 |
|---|---|---|
| 1 | RECONNECTED | 交流時刻が 3 つ以上 かつ historical_depth ≥ 0.28 かつ days_since_last ≤ 30 かつ gap_before_latest ≥ reconnect_gap |
| 2 | DORMANT | historical_depth ≥ 0.28 かつ current_activation ≤ 0.25 かつ days_since_last ≥ 90 かつ dormancy_ratio ≥ 1.80 |
| 3 | CLOSE | relationship_strength ≥ 0.64 かつ current_activation ≥ 0.60 |
| 4 | NEW | age ≤ 45 かつ 交流時刻が 2 つ以下 |
| 5 | ACTIVE | relationship_strength ≥ 0.35 かつ current_activation ≥ 0.25 |
| 6 | WEAK | それ以外 |

状態は保存された前の状態を見ずに、毎回イベントから計算し直します（状態の「遷移」は計算の結果として現れるだけです。7 章）。

#### 5.1.2 プロファイルの更新タイミング

- 交流の取り込み時：本人と各相手のペアだけを、`calculated_at = 今` で計算し直して upsert（5.9 節）。
- 全件再計算：`RelationshipRebuildService.rebuild`（コマンドから）。API からは呼ばれません。
- したがって、時間が経つだけでは状態は変わりません（DORMANT への移行は再計算か次の交流のときに反映）。

### 5.2 推薦（`app/application/recommendations.py`）

#### 5.2.1 RECONNECT の候補（`RecommendationEngine`, `app/domain/recommendation_engine.py`）

```
for profile in 全プロファイル（person_a, person_b 順）:
    本人を含まない → 除外
    state ∉ {DORMANT, WEAK} → 除外
    historical_depth < 0.3 → 除外
    score = historical_depth * (1 - current_activation) * data_confidence
    if current_activation < 0.2 かつ dormancy_ratio > 0.5:
        reason = BECOMING_DORMANT
        text = dormancy_ratio > 0.8 ? "しばらく交流が途絶えています" : "最近疎遠になりつつある方です"
    else:
        reason = STRONG_PAST_RELATIONSHIP
        text = historical_depth > 0.7 ? "以前、深くつながっていた方です" : "かつて深く関わっていた方です"
    Recommendation(category=RECONNECT, last_contact_at=last, relationship_state=state,
                   historical_depth=historical_depth)
score の降順（同点は入力順＝ペア順を保つ安定ソート）で先頭 limit 件。          (:22-35)
```

#### 5.2.2 DISCOVER の候補（`DiscoverEngine`, `app/domain/discover_engine.py`）

文脈は `_build_context`（`recommendations.py:112-140`）が全員分作ります：プロジェクト参加すべて、`left_at is None` のコミュニティ、`PRIVATE` 以外の活動、主組織。

```
for other in 全員（人リストの順＝ID順）:
    other == 本人 → 除外
    本人とのプロファイルがあり、
        state ∈ {ACTIVE, CLOSE, RECONNECTED, DORMANT} → 除外
        state == WEAK かつ historical_depth ≥ 0.3 → 除外（RECONNECT の側で扱う）
    （NEW、depth < 0.3 の WEAK、プロファイルなしは候補になれる）
    P = 共有プロジェクト数, C = 共有コミュニティ数, A = 共有活動数
    score = 3P + 2C + 1A
    score == 0:
        両方の主組織が同じ（None でない）→ score 0.5, ORG_PROXIMITY, "同じ組織にいます"
        それ以外 → 除外
    P>0 または A>0 → COMMON_ACTIVITY, "共通のプロジェクト・活動が{P+A}件あります"
    C>0 → COMMON_COMMUNITY, "共通のコミュニティが{C}件あります"
score の降順（安定ソート）で先頭 limit 件。                                    (:37-93)
```

候補の人が**誰とつながっているか**（他人の関係データ）は使いません（ADR-020 R-5、コメント :102-104）。`MUTUAL_CONNECTION` はもう作りません。

#### 5.2.3 一覧の組み立て（`get_for_current_user`, :192-254）

1. 全プロファイル・全員・全組織・全スキル・全人スキルを読む。公開スキルだけを人ごとに名前のタプルにする。
2. RECONNECT を `limit` 件作り、人の情報で肉付け（いない人は落とす）。
3. DISCOVER を `limit` 件作り、肉付け。
4. `(RECONNECT..., DISCOVER...)` の順につなぐ。**種類をまたいだ並べ替えはしない**（ADR-020 R-4, :236-238）。
5. `feedback_reader` があれば、本人のフィードバック全件を読み、`_is_suppressed` に当たるものを除く。**除外は件数を絞った後**なので、結果は `2 * limit` 件より少なくなりえます。

#### 5.2.4 INVESTMENT（`get_investment_for_current_user`, :256-347）

1. 本人を含むプロファイルのうち、`relationship_strength < 0.4` の相手で、公開スキルが 1 つ以上あり、人リストにいる人を候補にする。プロファイルのない人は候補にならない。
2. `skill_name` が指定されていれば、その名前を公開スキルに含む人だけ残す（完全一致、大文字小文字の区別あり）。
3. 理由文：`公開スキル（{先頭3つを「・」でつなぐ}{4つ以上なら「ほか」}）があります。交流の記録は、まだ少ない状態です。`（:48-52）。理由コード `INVESTMENT_POTENTIAL`。
4. 並び：**順位をつけない**（ADR-020 R-1）。`sha256("{本人}:{ISO年}-W{週2桁}:{相手}")` の 16 進文字列の昇順（:40-42, :330-333）。同じ週なら同じ順、週が変わると変わる。
5. フィードバックの抑制を**先に**かけ、その後で先頭 `limit` 件。

#### 5.2.5 フィードバックによる抑制（`_is_suppressed`, :55-71）

本人のフィードバックイベントを一つずつ見て、どれか一つでも当たれば除外します。経過時間は「今 − `occurred_at`」。

| フィードバック | 何を抑えるか | 期間 |
|---|---|---|
| DISMISSED | 同じ相手 | 28 日未満 |
| SNOOZED | 同じ相手 | 60 日未満 |
| NOT_RELEVANT | 同じ相手 | 90 日未満 |
| CONTACTED | 同じ相手 | 28 日未満 |
| REDUCE_SIMILAR | 同じ**理由コード**の候補すべて（相手を問わない） | 180 日未満 |

`category`（推薦の種類）は抑制の判定に使いません。

#### 5.2.6 測定ゲート（`MeasurementGate.recommendations_for`, `app/application/measurement_gate.py:47-67`）

```
無効（鍵 < 32 バイト または 千分率未設定）→ items をそのまま返す
today = UTC の今日
window = open_window(本人, today)
    既存の窓があればそれ（閉じていても）
    なければ: 参加者でない → None ; 参加者 → arm_of(鍵, 本人, 千分率) で群を決め、新しい窓を保存
window が None または 閉じている → items をそのまま（何も書かない）
HOLDOUT → commit して () を返す
RECOMMENDED → items が空でなければ record_recommendation ; commit ; items を返す
例外 → rollback、warning ログ（例外クラス名だけ）、items をそのまま
```

### 5.3 グラフ投影（`app/domain/network_projection.py`）

#### 5.3.1 初期投影 `build`（:112-173）

```
1. 入力から person_by_id, organization_by_id, profile_by_pair を作る。重複は ValueError。
   無向グラフ G: ノード＝全員、エッジ＝両端とも人リストにいるプロファイル（属性 profile）。  (:287-324)
2. 中心がいなければ ValueError。
3. direct_limit = 24（0〜24 の外は ValueError）, teaser_limit = 12（0〜12）。
4. 直接候補 = 中心の隣人すべて。relevance を計算（5.3.3）。cluster = 主組織。
5. _select_direct(候補, 24) → 1-hop（5.3.4）
6. 2-hop 候補 = _teaser_candidates(gateway は選ばれた 1-hop だけ, 見えているクラスタ = 1-hop のクラスタ)
7. _select_teasers(候補, 12) → 2-hop（5.3.6）
8. _assemble: ノード = [中心] + 1-hop + 2-hop、エッジ = 中心→1-hop の DIRECT + 各 2-hop の経路ごとに
   gateway→2-hop の POTENTIAL_PATH。メタを作る。
```

初期表示の最大ノード数は 1 + 24 + 12 = 37 で、ソフト上限 60 を超えません。

#### 5.3.2 上限の確認

| 上限 | 値 | どこで効くか |
|---|---|---|
| 中心 | 1 | `GraphProjection.__post_init__` でちょうど 1 つ（`app/domain/projections.py:235-239`） |
| 1-hop 初期 | 24 | `default_one_hop_limit`（`network_projection.py:35`）。引数で 0〜24 に下げられるが上げられない |
| 2-hop 初期 | 12 | `default_teaser_limit`（:36） |
| 展開 1 回 | 8 | `expansion_limit`（:37）。設定でも 1〜8 しか許さない（:64-65） |
| ソフト | 60 | `soft_visible_limit`（:38）。超えたら `soft_limit_exceeded = true`（:667）。止めはしない |
| ハード | 80 | `hard_visible_limit`（:39）。展開の残り枠 = min(8, 80 − 今のノード数)（:197-200）。さらに `GraphProjection` が 80 超を拒否（`projections.py:248`）、スキーマも `visible_node_count ≤ 80`（`app/models/network.py:75`） |
| 2-hop 1 人あたりの経路 | 3 | `max_paths_per_teaser`（:40） |
| 展開履歴 | 80 件 | `GraphExpansionRequestSchema`（`app/models/network.py:114`） |

#### 5.3.3 1-hop の関連度（`_direct_relevance`, :347-362）

```
age = max((generated_at - last) 日, 0)
recency = exp(-age / max(expected_cadence_days, 30.0))
relevance = round(clamp01(0.28*current_activation + 0.24*historical_depth
                          + 0.15*relationship_strength + 0.10*data_confidence
                          + 0.08*recency + 0.15*U[state]), 6)
U = { DORMANT: 1.0, RECONNECTED: 0.95, NEW: 0.75, ACTIVE: 0.72, CLOSE: 0.68, WEAK: 0.62 }   (:89-96)
```

休眠している相手ほど「思い出す価値」が高い、という設計の重みです。

#### 5.3.4 1-hop の選び方（`_select_direct`, :364-425）

```
limit ≤ 0 → []
1. 状態の順 DORMANT, RECONNECTED, CLOSE, ACTIVE, WEAK, NEW ごとに、その状態で relevance 最大の人を1人ずつ入れる
   （同点は person_id.int の小さい方）                                          (:384-389)
2. クラスタ ID の昇順に、各クラスタで relevance 最大の人を1人ずつ入れる            (:391-397)
3. まだ枠があれば、残りから次の値が最大の人を1人ずつ入れる                         (:399-421)
     round(0.72*relevance + 0.16/(1+選択済みの同じ状態の数) + 0.12/(1+選択済みの同じクラスタの数), 9)
     同点は relevance の大きい方、さらに person_id.int の小さい方
（どの段階でも limit に達したら入れない）
4. relevance 降順、同点は person_id.int 昇順で返す
```

強さの上位だけで埋めないための多様化です。

#### 5.3.5 2-hop の候補（`_teaser_candidates`, :427-487）

```
dist = 中心からの最短距離（cutoff=2）
for 距離がちょうど2の人 t:
    for 中心→t の全最短経路 (f, g, t):
        g が見えている gateway でなければ飛ばす
        gateway_rel = _direct_relevance(中心-g のプロファイル)
        q = 0.44*act(g,t) + 0.31*depth(g,t) + 0.15*strength(g,t) + 0.10*conf(g,t)
        access = 0.58*q + 0.42*gateway_rel (+0.12 g が preferred_gateway のとき)
        記録 (min(access, 1.0), 経路)
    記録なし → 候補にしない
    access 降順（同点は経路の UUID 整数の辞書順）で先頭 3 本
    novelty = t のクラスタが見えているクラスタに無ければ 1.0、あれば 0.0
    relevance = round(min(0.90*最良の access + 0.10*novelty, 1.0), 6)
```

g–t（中心以外どうし）の関係指標は、ここで**順位づけの内部計算にだけ**使い、出力には出しません（POTENTIAL_PATH エッジは指標を持てない, `projections.py:159-174`）。

#### 5.3.6 2-hop の選び方（`_select_teasers`, :489-518）

残りから 1 人ずつ、次の値が最大の人を選びます：`round(0.78*relevance + 0.13/(1+同じクラスタの選択数) + 0.09/(1+同じ先頭 gateway の選択数), 9)`、同点は relevance、さらに person_id.int の小さい方。最後に relevance 降順・ID 昇順で並べます。

#### 5.3.7 展開 `expand`（:175-268）

```
1. 入力を準備。中心がいない／選んだ人が見えていない → ValueError
2. 選んだ人が展開済み → 投影をそのまま返す
3. cap = min(8, 80 - 今のノード数)。expanded_from に選んだ人を足す
   cap ≤ 0 → メタの expanded_from だけ更新して返す
4. eligible = 選んだ人の隣人のうち、まだ見えておらず、中心からの距離が 1 か 2 の人
   空 → メタだけ更新して返す
5. 新しい 1-hop = eligible のうち中心の隣人を _select_direct(…, cap) で選ぶ。cap -= その数
   （生成時刻は元の投影の generated_at を使う）
6. cap が残っていれば、gateway = 既存の 1-hop ＋ 新しい 1-hop、見えているクラスタ = 既存ノードのクラスタ、
   preferred_gateway = 選んだ人（gateway に含まれるとき）で 2-hop 候補を作り、
   eligible かつ未表示の人だけを _select_teasers(…, cap) で選ぶ
7. _extend_projection: 既存のノード・エッジはそのまま残し、後ろに足す（既存の配置を崩さない）。
   POTENTIAL エッジは (始点, 終点, 種類) が重複しないものだけ足す
```

既存ノードは消さず、並べ替えもしません。

#### 5.3.8 エッジの見た目（`_direct_edge`, :713-747）

| 指標 | 値 | 結果 |
|---|---|---|
| relationship_strength | ≥ 0.64 / ≥ 0.35 / それ未満 | THICK / MEDIUM / THIN |
| current_activation | ≥ 0.60 / ≥ 0.25 / それ未満 | HIGH / MEDIUM / LOW |
| state | DORMANT / それ以外 | DASHED / SOLID |
| POTENTIAL_PATH | — | MUTED・MUTED・DOTTED、指標なし |

#### 5.3.9 API 経由の展開（`expand_from_history_for_current_user`, `app/application/network_projection.py:78-103`）

サーバーは状態を持ちません。毎回、本人の初期投影を作り直し、`expanded_from_person_ids` を前から順に `expand` し、最後に `selected_person_id` を `expand` します。途中で見えない人があれば `ValueError` → 400 `INVALID_NETWORK_EXPANSION`。データが変わらなければ、同じ要求は同じ結果になります。

### 5.4 ホームフィード（`HomeFeedQueryService.get_for_current_user`, `app/application/home_feed.py:48-140`）

```
now = 引数か UTC の今
profiles = 本人を含むプロファイル ; events = 本人が参加したイベント（新しい順）
候補 = []
(1) INTERACTION_RECORDED: e.created_by == 本人 かつ e.occurred_at ≥ now - 14日
      かつ 相手がちょうど1人（グループは除く）かつ相手が人リストにいる
      → label "{相手}さんと交流しました", 日時 = occurred_at
(2) 各プロファイル（相手が人リストにいるもの）:
      RECONNECTED かつ last ≥ now - 30日
          → RELATIONSHIP_RECONNECTED "{相手}さんと再びつながりました", 日時 = last
      そうでなく DORMANT かつ now-90日 ≤ last ≤ now-30日
          → RELATIONSHIP_DORMANT "{相手}さんとの関係に変化がありました", 日時 = last
(3) 1人1行: 同じ相手の候補のうち (再会か, 日時) が最大のものを残す（再会を優先、次に新しいもの）
(4) 日時の降順で先頭 5 件
インサイト:
  active = state ∈ {ACTIVE, CLOSE} の数 ; dormant = DORMANT の数
  active > 0      → "現在、{active}人と活発につながっています"
  dormant > 3     → "休眠中のつながりが{dormant}件あります。RECONNECT 推薦を参考にしてみましょう"
  それ以外         → "ネットワークを記録して、より良い提案を受けましょう"
```

### 5.5 Network Ramp（`app/application/network_ramp.py:77-133`、`app/domain/ramp_engine.py`）

```
ref = 引数か date.today()（サーバーのローカル日付）
本人がいない、または hire_type ∉ {GRADUATE, EXPERIENCED} → 対象外
active = 本人のプロファイルのうち state ∈ {ACTIVE, CLOSE} の数
days = ref - joined_at.date()（UTC の日付）
days ≥ 365 → 対象外
GRADUATE:
    days < 30                  → BELONG
    days < 90 かつ active < 5  → LEARN_CONNECT
    days ≥ 180 かつ active ≥ 5 → ACTIVATE
    それ以外                    → EXPAND
EXPERIENCED:
    days < 30                  → LAND_CONNECT
    days < 90                  → EXPAND
    active ≥ 3                 → ACTIVATE
    それ以外                    → EXPAND
候補 = 本人以外で、本人との状態が {ACTIVE, CLOSE, WEAK, DORMANT, RECONNECTED} でない人
       （NEW の相手とプロファイルのない人は候補に残る）
コミュニティ = 全所属（退会済みも含む）
点 = (本人の主組織があり、同じなら 3, "ORG_PROXIMITY") + (共有コミュニティ数 × 2, "COMMON_COMMUNITY")
点の降順（同点は人リストの順＝ID順）で先頭 3 人。点が 0 の人も入りうる
phase_label = PHASE_LABELS[phase] ; insight = PHASE_INSIGHTS[phase]
```

フェーズの表示名と一言（`app/domain/ramp_engine.py:18-32`）：

| フェーズ | ラベル | 一言 |
|---|---|---|
| BELONG | 所属フェーズ | 今週、チームの誰かに話しかけてみましょう |
| LEARN_CONNECT | 学び・つながりフェーズ | 週に 1 人、新しい人とつながることを目標にしてみましょう |
| EXPAND | 拡張フェーズ | プロジェクト外の人にも声をかけてみましょう |
| ACTIVATE | 活性化フェーズ | あなたのネットワークを活かして、誰かの橋渡しをしてみましょう |
| LAND_CONNECT | 定着・つながりフェーズ | まずはチームメンバーに挨拶してみましょう |

### 5.6 ネットワークヘルス（`app/api/routes/network_health.py:39-76`）

全プロファイルを読み、本人を含むものだけで数えます。now = UTC の今。

| 項目 | 計算 |
|---|---|
| total_connections | 本人を含むプロファイル数 |
| active_count | `is_active`（ACTIVE・CLOSE） |
| close_count / dormant_count / weak_tie_count | CLOSE / DORMANT / WEAK の数 |
| active_ratio | active ÷ total（total=0 なら 0.0）、小数 3 桁に丸め |
| reconnect_due_count | `is_reconnect_due`：DORMANT か WEAK、depth ≥ 0.3、最後の交流から 60 日超 |
| renewal_count | `is_reunion`：RECONNECTED で最後の交流から 30 日以内 |
| avg_relationship_strength / avg_reciprocity / avg_channel_diversity | 平均（total=0 なら 0.0）、小数 3 桁 |

NEW は `total` に入りますが、どの内訳にも入りません。

### 5.7 ネットワークギャップと気づき

#### ギャップ（`NetworkGapEngine.analyze`, `app/domain/network_gap_engine.py:30-98`）

```
hop1 = 本人を含む全プロファイルの相手（状態を問わない）
(1) 組織: つながりのある組織 = hop1 の主組織の集合
    missing = 組織表の順（ID順）で、つながりがなく本人の主組織でもない組織
    missing があれば severity = (|missing| ≥ 3 ? HIGH : MEDIUM)
    先頭 2 件を ORG_DIVERSITY "{組織名}とのつながりがない" として追加
(2) 拠点: 本人がいて hop1 が空でないとき
    ratio = 本人と拠点が違う hop1 の人数 / |hop1|（人リストにいない相手は分子に入らず分母に入る）
    ratio < 0.30 → LOCATION_DIVERSITY "海外・他拠点との接点が少ない"（MEDIUM）
(3) 先頭 3 件
```

#### 気づき（`build_insights`, `app/domain/insights.py:51-93`）

1. ギャップの順に、`ORG_DIVERSITY` で組織 ID と組織名があるものを `ORG_BRIDGE` にする（`insight_id = "org_bridge:{組織ID}"`、見出し「{組織名}の人とも、つながりを広げられます」、行動は PEOPLE_SEARCH「{組織名}のメンバーを探す」＋組織 ID）。
2. 本人にスキルが 1 つ以上あり、**全部が非公開**なら `SKILL_VISIBILITY`（`insight_id = "skill_visibility"`、行動は SETTINGS_SKILLS「スキルの公開設定を開く」）。
3. 先頭 3 件。

組織のギャップは最大 2 件なので、気づきは最大 3 件ちょうどに収まります。

### 5.8 人の検索と人物詳細（`app/application/people.py`）

#### 5.8.1 共通の材料

- `as_of`：全プロファイルの `calculated_at` の最大値（:351-357）。
- 隣接：全プロファイルの両端（状態を問わない）（:391-399）。
- 在籍コミュニティ：`joined_at ≤ as_of` かつ（`left_at` なし または `left_at ≥ as_of`）（:559-567）。
- 見えるスキル：**閲覧者本人のスキルは全部、ほかの人は公開のものだけ**。`declared_at ≤ as_of`（:569-578）。
- プロジェクト：`started_at ≤ as_of` の参加（終了は見ない）（:580-586）。
- 見える活動（:588-615）：本人のものは全部。ほかの人は、PRIVATE は不可、NETWORK は本人と隣接しているとき、ORGANIZATION は本人と主組織が同じ（None でない）とき。`declared_at ≤ as_of`。

#### 5.8.2 つながりの種類（`_connection`, :401-423）

| 条件 | 種類 | 経路 |
|---|---|---|
| 同じ人 | SELF | なし |
| 2 人のプロファイルがある | DIRECT | なし |
| 共通の隣人がいる | TWO_HOP | 共通の隣人を UUID 整数順に最大 3 人、各 (本人, 隣人, 対象) |
| それ以外 | NONE | なし |

#### 5.8.3 関係の要約（`_relationship_summary`, :425-467）

- SELF：ラベル「あなた」、ほかは null。
- プロファイルなし：ラベル「まだ直接話したことはありません」。
- あり：ラベルは状態ごと（NEW 新しいつながり／CLOSE 親しいつながり／ACTIVE 最近も続いているつながり／WEAK 接点の少ないつながり／DORMANT 久しぶりのつながり／RECONNECTED 再びつながった関係, :188-195）。`last_contact_at = last`、`known_since = first`、`known_duration_days = (calculated_at − first).days`。`history_note` は、2 人だけのイベントが 1 件以下 か `data_confidence < 0.45` のとき「記録されている履歴が限られています」。
- `is_mentoring`：2 人がともに参加した MENTORING_SESSION が 1 件でもあれば true（詳細のときだけ。検索では常に false）。

#### 5.8.4 共通の文脈（`_common_context`, :490-538）

- 共通の知人：両者の隣人の共通部分を、表示名（casefold）・ID の順で最大 8 人。
- 活動・コミュニティ・スキル・プロジェクト：5.8.1 の「見える」集合どうしの共通部分を、名前（casefold）・ID の順で各最大 8 件（`_named_intersection`, :540-557）。
- 検索結果ではさらに各 3 件に絞る（:685-691）。

#### 5.8.5 タイムライン（`_timeline`, :617-660）

DIRECT のときだけ作ります（それ以外は空）。

1. 2 人がともに参加した全イベント（グループも含む）を INTERACTION にする。題名は種類ごとの文（:197-210、例 LUNCH「ランチで話しました」）。イベントのプロジェクトが共通プロジェクトなら文脈に付ける。
2. 共通プロジェクトごとに SHARED_PROJECT「{名前}で一緒に活動」（開始・終了）。
3. `(日時, 題名)` の降順で先頭 12 件。

#### 5.8.6 検索（`search`, :270-349）

```
1. スナップショットを読み、本人がいなければ PersonNotFoundError
2. カーソルを復号（5.8.7）
3. 本人以外の全員について:
     organizationId 指定 → 主組織が一致
     communityId 指定 → 在籍コミュニティに含む
     activityId 指定 → 見える活動に含む
     skillId 指定 → 見えるスキルに含む（他人の非公開スキルでは見つからない）
     検索対象文字列 = [表示名, 役割, 拠点, 主組織名, 見えるスキル名...]
     q（casefold）がどれかの部分文字列（casefold）なら一致（q="" は全員一致）
4. (表示名casefold, str(ID)) の昇順
5. カーソルがあれば、そのキーより後ろだけ
6. 先頭 limit 件を結果にする（各件で 5.8.2〜5.8.4）
7. 残りが limit を超えていれば、最後の件で次のカーソルを作る
```

#### 5.8.7 カーソル（:701-750）

- 中身：`{"afterId": str(ID), "afterName": 表示名casefold, "criteria": sha256(条件JSON), "version": 1}` をキー順・空白なしの JSON にし、URL セーフ Base64 で、末尾の `=` を除いたもの。
- 条件 JSON：`activityId, communityId, organizationId, query(casefold), skillId`（`limit` は含まない）。
- 復号の失敗（Base64・JSON の誤り、dict でない、version ≠ 1、条件のハッシュ不一致、afterName・afterId が文字列でない、afterId が UUID でない）→ `InvalidSearchCursorError` → 400 `INVALID_CURSOR`。
- 署名はありません（改ざんすると「別の位置から読む」ことはできますが、条件を変えることはできません）。

### 5.9 交流の取り込み（`InteractionCaptureService.capture`, `app/application/interactions.py:123-196`）

```
T = 時計（UTC）
external_event_id = "{本人}:{client_request_id}"
トランザクション開始
 1. 本人を get_person。いない → InteractionPersonNotFoundError（404）
 2. 各相手を get_person。いない → InteractionPersonNotFoundError（404）
 3. (source_system="network-compass-self-report", external_event_id) で既存を探す
    ある → 内容が一致（_matches）なら replayed=true で返す（検証もしない、書かない）
           一致しなければ IdempotencyConflictError（409）
 4. 検証（_validate, :198-220）。違反は InvalidInteractionError（400）
    - 相手に本人が入っている → "self interactions are not permitted"
    - 種類がアナログ 8 種でない
    - occurred_at > T（未来）
    - T - occurred_at > 30 日
    - 本人の joined_at > occurred_at
    - 相手の joined_at > occurred_at
 5. InteractionEvent を作る：channel=ANALOG, source=SELF_REPORTED, confidence=1.0,
    created_at=T, 参加者=本人＋相手（UUID 整数順）, conversation_participant_count=相手数+1,
    duration_bucket, created_by=本人, initiator=None, context_tag, business_context_ref
    （ドメインの検証違反は ValueError → 500）
 6. 保存（add_interaction_event）
 7. 各相手について ペア(本人, 相手) の全イベントを読み、relationship_contexts で文脈を作り、
    derive_profile(calculated_at=T) → upsert。None なら RuntimeError
コミット
API 側: measurement.note_contact(本人)（失敗しても無視）
        replayed なら 200、新規なら 201
```

`_matches`（:222-244）が比べるもの：チャネル ANALOG、種類、参加者、出どころ SELF_REPORTED、確からしさ 1.0、会話人数、長さ、日時、記録者、initiator・活動・コミュニティ・プロジェクトが None。`context_tag` と `business_context_ref` は**比べません**。

注意：相手が複数のとき、相手どうしのペアのプロファイルは、このとき計算し直しません（全件再計算まで古いまま）。

### 5.10 価値台帳（`app/api/routes/action_outcomes.py:36-76`）

```
now = UTC の今
contacted = 本人のフィードバックのうち CONTACTED で、now-90日 ≤ occurred_at ≤ now-14日 の相手の集合
contacted が空 → {0, 0, 90, 0.0}
deepened = 本人と contacted の各相手のプロファイルのうち state ∈ {ACTIVE, CLOSE, RECONNECTED} の数
ratio = round(deepened / |contacted|, 3)
```

### 5.11 ビジネスネットワーキング候補（`app/api/routes/business_networking.py:50-216`）

```
対象 = 指定スキルを公開している本人以外の人
strength(x, y) = x と y のプロファイルの relationship_strength（両方向に登録。全プロファイルから）
direct_ids = 本人とプロファイルがある人
for 対象の p（集合の順）:
    s = strength(本人, p)
    s ≥ 0.5             → direct  "すでに信頼関係があります。直接声をかけてみましょう。"
    0.4 ≤ s < 0.5       → 仲介者 m ∈ direct_ids（m≠p）で strength(本人,m) ≥ 0.5 かつ strength(m,p) ≥ 0.4 がいれば
                           intro "共通のつながりを通じて紹介してもらえる可能性があります。"
                           いなければ nurture "まだ浅い関係ですが、…"
    s < 0.4             → nurture "まだ浅い関係ですが、…"
    プロファイルなし     → 同じ仲介者条件で intro、なければ nurture "直接のつながりはまだありませんが、スキルが合致しています。…"
各層を「公開スキル数の多い順」に並べ、先頭 5 人
人リストにいない p は、表示名に UUID 文字列を入れて返す
```

仲介者の判定に、本人以外どうし（m–p）の関係の強さを使っています（12 章）。

### 5.12 スカウト（`app/api/routes/scout.py:21-75`）

1. スキルがなければ 404 `SKILL_NOT_FOUND`。
2. そのスキルを公開した人の ID（DB 順）。いなければ `items=[]`。
3. 各人の公開スキルすべてを付けて返す。本人を除外しない。人リストにいない ID は落とす。

### 5.13 プロフィール閲覧の記録（`ProfileViewRepository`, `app/infrastructure/persistence/repositories.py:959-1042`）

```
record_view(viewer, viewed, at):
    viewer == viewed → 何もしない
    両者とも同意の行がある、でなければ → 何もしない
    同じ (viewer, viewed) の記録が at - 3600 秒以後にある → 何もしない
    1 行追加
list_recent_viewers(viewed, limit=50):
    viewed を見た記録のうち、viewed_at ≥ 今 - 30日、viewer が今も同意している
    viewer ごとに最新の時刻、その降順で最大 50
set_sharing(person, enabled):
    true → 同意の行がなければ追加
    false → 同意の行を消し、person が見た／見られた記録を全削除
```

---

## 6. シーケンス

### 6.1 My Network を開く（GET /api/v1/me/network）

```mermaid
sequenceDiagram
  autonumber
  participant C as クライアント
  participant MW as main.py ミドルウェア
  participant D as dependencies
  participant R as routes/network.py
  participant S as PersonalNetworkProjectionQueryService
  participant P as NetworkProjectionService
  participant F as SqlAlchemyFactRepository
  participant Q as SqlAlchemyRelationshipProfileRepository
  C->>MW: GET /api/v1/me/network (X-Network-Compass-Persona)
  MW->>MW: request_id = req_xxx
  MW->>D: get_session / resolve_current_person_id
  D->>F: list_people()（synthetic の外部IDで照合）
  alt 本番 or 不明なペルソナ
    D-->>C: 401 AUTHENTICATION_REQUIRED / INVALID_DEVELOPMENT_PERSONA
  end
  D-->>R: current_person_id
  R->>S: get_for_current_user(current_person_id)
  S->>F: list_people(), list_organization_units()
  S->>Q: list_all()
  S->>S: generated_at = max(calculated_at)
  S->>P: build(focal, people, orgs, profiles, generated_at)
  P->>P: グラフ作成 → 1-hop 選択(≤24) → 2-hop 選択(≤12) → 組み立て
  P-->>S: GraphProjection（不変条件を検証済み）
  S-->>R: GraphProjection
  R->>R: GraphProjectionSchema.from_domain
  R-->>C: 200 JSON（null 項目なし）+ X-Request-ID
```

### 6.2 ノードを展開する（POST /api/v1/me/network/expand）

```mermaid
sequenceDiagram
  autonumber
  participant C as クライアント
  participant R as routes/network.py
  participant S as PersonalNetworkProjectionQueryService
  participant P as NetworkProjectionService
  participant F as FactRepository
  participant Q as ProfileRepository
  C->>R: POST {selectedPersonId, expandedFromPersonIds[]}
  R->>R: スキーマ検証（≤80件・一意・選択が履歴に無い）
  alt 検証違反
    R-->>C: 422 INVALID_REQUEST
  end
  R->>S: expand_from_history_for_current_user(本人, 履歴, 選択)
  S->>F: list_people(), list_organization_units()
  S->>Q: list_all()
  S->>P: build(本人, …)（初期投影を作り直す）
  loop 履歴の各人、最後に選択した人
    S->>P: expand(projection, selected_person_id)
    P->>P: 残り枠 = min(8, 80 - ノード数)
    P->>P: 隣人から 1-hop/2-hop を追加（既存は保持）
  end
  alt どこかで ValueError（見えていない人など）
    S-->>R: ValueError
    R-->>C: 400 INVALID_NETWORK_EXPANSION
  else 成功
    S-->>R: GraphProjection
    R-->>C: 200 GraphProjectionSchema
  end
```

### 6.3 交流を記録する（POST /api/v1/interactions）

```mermaid
sequenceDiagram
  autonumber
  participant C as クライアント
  participant R as routes/interactions.py
  participant SV as InteractionCaptureService
  participant F as FactRepository
  participant E as RelationshipEngine
  participant Q as ProfileRepository
  participant G as MeasurementGate
  participant DB as DB(トランザクション)
  C->>R: POST {clientRequestId, otherPersonIds, type, durationBucket, occurredAt}
  R->>R: スキーマ検証（相手1〜5・重複なし・アナログ8種・aware日時）
  R->>SV: capture(command)
  SV->>DB: transaction_boundary 開始
  SV->>F: get_person(本人), get_person(各相手)
  alt いない
    SV-->>R: InteractionPersonNotFoundError → 404 PERSON_NOT_FOUND
  end
  SV->>F: get_interaction_by_source("network-compass-self-report", "本人:clientRequestId")
  alt 既存あり・内容一致
    SV-->>R: replayed=true（書き込みなし）
  else 既存あり・内容不一致
    SV-->>R: IdempotencyConflictError → 409
  else 既存なし
    SV->>SV: _validate（自分・種類・未来・30日・入社日）
    alt 違反
      SV-->>R: InvalidInteractionError → 400 INVALID_INTERACTION（ロールバック）
    end
    SV->>F: add_interaction_event(event)
    loop 各相手
      SV->>F: list_interaction_events_for_pair, relationship_contexts
      SV->>E: derive_profile(pair, events, T, context)
      SV->>Q: upsert(profile)
    end
    SV->>DB: commit
    SV-->>R: replayed=false
  end
  R->>G: note_contact(本人)
  G->>G: 無効なら何もしない／窓が開いていれば contacted=true・commit／失敗は握りつぶす
  R-->>C: 201（新規）または 200（再送）
```

### 6.4 推薦を取得し、フィードバックする

```mermaid
sequenceDiagram
  autonumber
  participant C as クライアント
  participant R as routes/recommendations.py
  participant S as PersonalRecommendationQueryService
  participant RE as RecommendationEngine
  participant DE as DiscoverEngine
  participant FB as RecommendationFeedbackRepository
  participant G as MeasurementGate
  C->>R: GET /me/recommendations?limit=3
  R->>S: get_for_current_user(本人, limit)
  S->>S: 全プロファイル・全員・組織・公開スキルを読む
  S->>RE: recommend(本人, profiles, limit)
  RE-->>S: RECONNECT（score 降順）
  S->>DE: discover(本人, 全員, profiles, 文脈, limit)
  DE-->>S: DISCOVER（score 降順）
  S->>FB: list_for_person(本人)
  S->>S: RECONNECT…, DISCOVER… の順でつなぎ、抑制期間中を除く
  S-->>R: RecommendedPerson[]
  R->>G: recommendations_for(本人, items)
  alt 比較群(HOLDOUT)
    G-->>R: ()
  else 推薦群 / 対象外 / 無効
    G-->>R: items（推薦群なら窓に recommended=true）
  end
  R-->>C: 200 {items}（historicalDepth は RECONNECT のみ）
  C->>R: POST /me/recommendations/feedback {subjectPersonId, category, reasonCode, feedbackType, clientRequestId}
  alt 相手が本人
    R-->>C: 400 SELF_FEEDBACK
  end
  R->>R: get_person(相手) 無ければ 404
  R->>FB: find_by_idempotency_key(本人, clientRequestId)
  alt 既存・内容一致
    R-->>C: 200 replayed=true
  else 既存・内容不一致
    R-->>C: 409 IDEMPOTENCY_CONFLICT
  else なし
    R->>FB: add(event, occurred_at=今)（commit）
    R-->>C: 201
  end
  Note over S,FB: 次回の GET では、DISMISSED/CONTACTED 28日・SNOOZED 60日・NOT_RELEVANT 90日は同じ相手、REDUCE_SIMILAR 180日は同じ理由コードが出なくなる
```

### 6.5 人物詳細を開く（GET /api/v1/people/{personId}、閲覧の記録つき）

```mermaid
sequenceDiagram
  autonumber
  participant C as クライアント
  participant R as routes/people.py
  participant S as PeopleQueryService
  participant F as FactRepository
  participant Q as ProfileRepository
  participant V as ProfileViewRepository
  C->>R: GET /people/{personId}
  R->>S: get_detail(本人, 対象)
  S->>Q: list_all()（as_of = 最大 calculated_at）
  S->>F: 全ファクト（人・組織・コミュニティ・活動・スキル・プロジェクト・交流）
  alt 対象がいない
    S-->>R: PersonNotFoundError
    R-->>C: 404 PERSON_NOT_FOUND
  end
  S->>S: つながりの種類・経路(≤3) / 関係の要約 / 共通の文脈(各≤8) / タイムライン(≤12, DIRECT のみ)
  S-->>R: PersonDetail
  opt 対象 ≠ 本人
    R->>V: record_view(本人, 対象, 今)（transaction_boundary）
    V->>V: 両者が同意？ 直近1時間に記録なし？
    alt 両方満たす
      V->>V: 閲覧記録を1行追加
    else
      V->>V: 何も書かない
    end
  end
  R-->>C: 200 PersonDetailSchema
```

---

## 7. 状態遷移

### 7.1 関係の状態（`RelationshipState`）

状態は保存された前回値から遷移するのではなく、計算のたびにイベントから決め直します（5.1.1）。以下は、時間の経過と交流の追加によって**結果として起こりうる**変化です。再計算は交流の記録時（そのペアだけ）か全件再計算のときに行われます。

```mermaid
stateDiagram-v2
  [*] --> NEW: 最初の交流（45日以内・交流時刻2つ以下）
  NEW --> ACTIVE: 強さ≥0.35 かつ 活性≥0.25（3回目以降 or 45日経過）
  NEW --> WEAK: 45日経過 or 3回目以降で ACTIVE 未満
  NEW --> CLOSE: 強さ≥0.64 かつ 活性≥0.60
  WEAK --> ACTIVE: 交流が増える
  ACTIVE --> CLOSE: 強さ≥0.64 かつ 活性≥0.60
  CLOSE --> ACTIVE: 活性が下がる
  ACTIVE --> WEAK: 活性が下がる
  ACTIVE --> DORMANT: 深さ≥0.28・活性≤0.25・最後から90日以上・休眠比≥1.8
  WEAK --> DORMANT: 同上
  CLOSE --> DORMANT: 同上
  DORMANT --> RECONNECTED: 交流時刻3つ以上・深さ≥0.28・直前の空白≥max(120日, 2×以前の間隔)・最後から30日以内
  RECONNECTED --> ACTIVE: 最後から30日を超える（ほかの条件次第で CLOSE/WEAK/DORMANT）
  RECONNECTED --> DORMANT: 再び途絶える
```

判定の優先順位は RECONNECTED > DORMANT > CLOSE > NEW > ACTIVE > WEAK です。

### 7.2 推薦に対するフィードバック（相手ごとの表示）

```mermaid
stateDiagram-v2
  [*] --> 候補: エンジンが選ぶ
  候補 --> 抑制中_28日: DISMISSED / CONTACTED
  候補 --> 抑制中_60日: SNOOZED
  候補 --> 抑制中_90日: NOT_RELEVANT
  候補 --> 理由コードごと抑制_180日: REDUCE_SIMILAR
  抑制中_28日 --> 候補: 期間経過（エンジンがまだ選べば）
  抑制中_60日 --> 候補: 期間経過
  抑制中_90日 --> 候補: 期間経過
  理由コードごと抑制_180日 --> 候補: 期間経過
```

フィードバックは追記だけで、取り消しの API はありません。同じ相手に複数のフィードバックがあれば、どれか一つでも期間内なら抑制されます。

### 7.3 プロフィール閲覧共有の同意

```mermaid
stateDiagram-v2
  [*] --> 未同意: 既定
  未同意 --> 同意: PUT enabled=true（同意の行を作る）
  同意 --> 同意: PUT enabled=true（変化なし）
  同意 --> 未同意: PUT enabled=false（同意の行と、見た/見られた記録を全削除）
  未同意 --> 未同意: PUT enabled=false（閲覧記録の削除は実行される）
```

閲覧が記録されるのは、見た人・見られた人の両方が「同意」のときだけです。

### 7.4 推薦効果の測定窓（IRA, `Window`）

```mermaid
stateDiagram-v2
  [*] --> 窓なし
  窓なし --> 開いた窓: 推薦API呼び出し時に open_window（参加者のみ。群は鍵で固定）
  開いた窓 --> 開いた窓: 推薦群に1件以上表示 → recommended=true
  開いた窓 --> 開いた窓: 交流の記録 → contacted=true
  開いた窓 --> 期限切れ: opened_on + 14日
  期限切れ --> [*]: 運用者の close_due でカウンターに加算し、窓を削除
```

推薦群で一度も表示されなかった窓は、閉じるときに数えません（`add_closed`, `app/domain/effect_measurement.py:139-140`）。期限切れの窓は、閉じられるまで新しい窓に置き換わらず、その間は推薦を隠しも記録もしません（`measurement_gate.py:54-56`）。

---

## 8. エラー処理・ログ

### 8.1 エラーの形

すべてのエラーは次の形で返ります（`app/main.py:39-51`）。`X-Request-ID` ヘッダーにも同じ ID が入ります。

```json
{ "error": { "code": "PERSON_NOT_FOUND", "message": "The requested person was not found.", "requestId": "req_0123…" } }
```

メッセージは固定の英文で、入力値や内部情報を含めません（例外：`INVALID_EVENT_TYPE` は入力の `event_type` をメッセージに含める, `me.py:316`。ただし実際には到達しない）。

### 8.2 例外と状態コードの対応

| 発生源 | 例外 | 変換先 | コード |
|---|---|---|---|
| どこでも | `ApiError` | `status_code` のまま | `code` のまま（`main.py:146-153`） |
| people 検索 | `InvalidSearchCursorError` | 400 | `INVALID_CURSOR`（`main.py:155-165`） |
| FastAPI の入力検証 | `RequestValidationError` | 422 | `INVALID_REQUEST`「One or more request parameters are invalid.」（`main.py:167-177`） |
| ルーティング等 | `StarletteHTTPException` | その状態 | 404 は `NOT_FOUND`、それ以外（405 など）は `HTTP_ERROR`（`main.py:179-195`） |
| そのほか全部 | `Exception` | 500 | `INTERNAL_ERROR`。`LOGGER.error("Unhandled API error request_id=%s", …, exc_info=…)`（`main.py:197-209`） |

### 8.3 この章の API が出すエラーコード

| コード | 状態 | 出す場所 |
|---|---|---|
| `AUTHENTICATION_REQUIRED` | 401 | `dependencies.py:36-40`（本番では常に） |
| `INVALID_DEVELOPMENT_PERSONA` | 401 | `dependencies.py:44-48, 55-59` |
| `PERSON_NOT_FOUND` | 404 | `me.py:66`、`people.py:79, 144-148`、`interactions.py:101-106`、`recommendations.py:160-165` |
| `SKILL_NOT_FOUND` | 404 | `me.py:165, 191`、`scout.py:30`、`business_networking.py:61-66` |
| `INVALID_EVENT_TYPE` | 400 | `me.py:310-317` |
| `INVALID_NETWORK_EXPANSION` | 400 | `network.py:81-86` |
| `INVALID_CURSOR` | 400 | `main.py:155-165` |
| `INVALID_INTERACTION` | 400 | `interactions.py:95-100` |
| `IDEMPOTENCY_CONFLICT` | 409 | `interactions.py:107-112`、`recommendations.py:177-181` |
| `SELF_FEEDBACK` | 400 | `recommendations.py:152-157` |
| `INVALID_REQUEST` | 422 | スキーマ・クエリ・ヘッダーの検証 |
| `NOT_FOUND` / `HTTP_ERROR` | 404 / その他 | 存在しないパス・許可されないメソッド |
| `INTERNAL_ERROR` | 500 | 想定外の例外（ドメインの `ValueError`・`RuntimeError`・`PermissionError`、応答スキーマの検証失敗、DB の一意制約違反など） |

### 8.4 application / domain の例外の扱い

| 例外 | 投げる場所 | API での扱い |
|---|---|---|
| `PersonNotFoundError` | `people.py:379` | 詳細では 404。検索では捕まえないので 500（本人はペルソナ解決済みなので実際には起きない） |
| `InvalidSearchCursorError` | `people.py:750` | 400 `INVALID_CURSOR` |
| `InteractionPersonNotFoundError` | `interactions.py:130, 136` | 404 |
| `InvalidInteractionError` | `interactions.py:207-220` | 400 |
| `IdempotencyConflictError` | `interactions.py:145-147` | 409 |
| `ValueError`（投影） | `network_projection.py` | expand ルートでは 400、GET では 500 |
| `PermissionError` | `application/network_projection.py:69` | API からは呼ばれない |
| `NotConfigured` ほか測定の例外 | `application/effect_measurement.py:114` など | `MeasurementGate` の中で握りつぶし、warning ログ |

### 8.5 ログ

| ロガー | レベル | 内容 |
|---|---|---|
| `app.main`（`LOGGER`） | ERROR | 想定外の例外。request_id とスタックトレース（`main.py:199-203`） |
| `app.measurement_gate` | WARNING | `effect measurement skipped: {例外クラス名}`（人の ID・内容は出さない, `measurement_gate.py:66, 77`） |

ほかの処理はログを出しません。アクセスログはサーバー（uvicorn）任せです。

---

## 9. 定数・設定値一覧

### 9.1 関係モデル（`app/domain/relationship_config.py:191-258`）

| 名前 | 値 | 意味 |
|---|---|---|
| model_version | "relationship-v0.1.0" | モデルの版 |
| type_weights | 5.1 節の表 | 種類ごとの重み |
| duration_weights | None 1.00 / SHORT 0.75 / MEDIUM 1.00 / LONG 1.25 | 長さの重み |
| current_half_life_days | 5.1 節の表 | 活性の半減期（日） |
| historical_half_life_multiplier | 6.0 | 深さの半減期 = 活性の半減期 × 6 |
| digital_saturation_scale | 2.20 | デジタルの飽和尺度 |
| analog_saturation_scale | 2.20 | アナログの飽和尺度 |
| historical_saturation_scale | 4.00 | 深さの飽和尺度 |
| cross_channel_synergy | 0.08 | 両チャネルの相乗効果 |
| historical_context_boost | 0.08 | 深さへの文脈の加算 |
| current_activation_weight | 0.62 | 強さに占める活性 |
| historical_depth_weight | 0.32 | 強さに占める深さ |
| social_context_boost | 0.03 | 強さへの文脈 |
| reciprocity_boost | 0.015 | 強さへの相互性 |
| channel_diversity_boost | 0.015 | 強さへの多様性 |
| community_context_weight | 0.16 | 共有コミュニティ 1 つあたり |
| activity_context_weight | 0.20 | 共有活動 1 つあたり |
| project_context_weight | 0.24 | 共有プロジェクト 1 つあたり |
| organization_context_weight | 0.08 | 同じ主組織 |
| default_cadence_days | 60.0 | 間隔が分からないときの期待間隔 |
| minimum_cadence_days | 7.0 | 期待間隔の下限 |
| maximum_cadence_days | 180.0 | 期待間隔の上限 |
| minimum_cadence_intervals | 2 | 中央値を使うのに要る間隔の数 |
| dormancy_history_threshold | 0.28 | DORMANT・RECONNECTED に要る深さ |
| dormancy_activation_ceiling | 0.25 | DORMANT の活性の上限 |
| dormancy_ratio_threshold | 1.80 | DORMANT の休眠比 |
| dormancy_minimum_elapsed_days | 90.0 | DORMANT に要る経過日数 |
| reconnected_recent_days | 30.0 | RECONNECTED の「最近」 |
| reconnected_gap_ratio | 2.0 | RECONNECTED の空白（以前の間隔の倍数） |
| reconnected_minimum_gap_days | 120.0 | RECONNECTED の空白の下限 |
| close_strength_threshold | 0.64 | CLOSE の強さ |
| close_activation_threshold | 0.60 | CLOSE の活性 |
| active_strength_threshold | 0.35 | ACTIVE の強さ |
| active_activation_threshold | 0.25 | ACTIVE の活性 |
| new_relationship_max_age_days | 45.0 | NEW の最大の関係年齢 |

エンジン内の直書き定数（`app/domain/relationship_engine.py`）：`SECONDS_PER_DAY = 86_400.0`（:15）、data_confidence の重み 0.60／0.25／0.15 と件数尺度 3.0（:157-163）。

### 9.2 指標の定義（`app/domain/metrics_definitions.py`）

| 名前 | 値 | 行 |
|---|---|---|
| METRICS_VERSION | "metrics-v1" | :13 |
| ACTIVE_STATES | {ACTIVE, CLOSE} | :16 |
| REUNION_STATE | RECONNECTED | :20 |
| REUNION_WINDOW_DAYS | 30 | :21 |
| DEEPENED_STATES | {ACTIVE, CLOSE, RECONNECTED} | :25 |
| RECONNECT_ELIGIBLE_STATES | {DORMANT, WEAK} | :29 |
| RECONNECT_MIN_HISTORICAL_DEPTH | 0.3 | :30 |
| RECONNECT_DUE_DAYS | 60 | :31 |

### 9.3 グラフ投影

| 名前 | 値 | 場所 |
|---|---|---|
| PROJECTION_MODEL_VERSION | "graph-projection-v0.1.0" | `app/domain/network_projection.py:28` |
| lens | "RELATIONSHIP_RELEVANCE" | :34 |
| default_one_hop_limit | 24 | :35 |
| default_teaser_limit | 12 | :36 |
| expansion_limit | 8（設定でも最大 8） | :37, :64 |
| soft_visible_limit | 60 | :38 |
| hard_visible_limit | 80（設定でも最大 80） | :39, :66 |
| max_paths_per_teaser | 3（設定でも最大 3） | :40, :68 |
| _STATE_MEMORY_UTILITY | DORMANT 1.0 / RECONNECTED 0.95 / NEW 0.75 / ACTIVE 0.72 / CLOSE 0.68 / WEAK 0.62 | :89-96 |
| _STATE_DIVERSITY_ORDER | DORMANT, RECONNECTED, CLOSE, ACTIVE, WEAK, NEW | :98-105 |
| 1-hop 関連度の重み | 0.28 / 0.24 / 0.15 / 0.10 / 0.08 / 0.15、recency の最小尺度 30 日 | :353-361 |
| 1-hop 多様化の重み | 0.72 / 0.16 / 0.12 | :412-414 |
| 経路品質の重み | 0.44 / 0.31 / 0.15 / 0.10 | :457-462 |
| 到達しやすさ | 0.58×品質 + 0.42×gateway 関連度、優先 gateway +0.12 | :463-465 |
| 2-hop 関連度 | 0.90×最良 + 0.10×新しいクラスタ | :473-476 |
| 2-hop 多様化の重み | 0.78 / 0.13 / 0.09 | :505-507 |
| エッジ太さ | 強さ ≥0.64 THICK, ≥0.35 MEDIUM | :719-724 |
| エッジ濃さ | 活性 ≥0.60 HIGH, ≥0.25 MEDIUM | :726-731 |
| 投影ノード数の絶対上限 | 80 | `app/domain/projections.py:248` |
| スキーマの上限 | visible ≤ 80、one/two hop ≤ 79、履歴 ≤ 80 | `app/models/network.py:75-77, 114` |

### 9.4 推薦

| 名前 | 値 | 場所 |
|---|---|---|
| BECOMING_DORMANT_MAX_ACTIVATION | 0.2 | `app/domain/recommendation_engine.py:14` |
| BECOMING_DORMANT_MIN_DORMANCY_RATIO | 0.5 | :15 |
| _LONG_DORMANT_RATIO | 0.8 | :17 |
| _DEEP_RELATIONSHIP_DEPTH | 0.7 | :18 |
| DISCOVER_MIN_SCORE | 1.0（**どこからも使われない**） | `app/domain/discover_engine.py:12` |
| DISCOVER_ORG_PROXIMITY_SCORE | 0.5 | :13 |
| DISCOVER_INELIGIBLE_STATES | {ACTIVE, CLOSE, RECONNECTED, DORMANT} | :14-21 |
| _RECONNECT_MIN_HISTORICAL_DEPTH | 0.3（metrics_definitions の写し） | :23 |
| DISCOVER の点 | プロジェクト 3、コミュニティ 2、活動 1 | :113 |
| _PERSON_COOLDOWN | DISMISSED 28 / SNOOZED 60 / NOT_RELEVANT 90 / CONTACTED 28（日） | `app/application/recommendations.py:31-36` |
| _REDUCE_SIMILAR_COOLDOWN | 180（日） | :37 |
| _INVESTMENT_NAMES_SHOWN | 3 | :45 |
| INVESTMENT の強さの上限 | < 0.4 | :284 |
| 既定の件数 | 3（種類ごと） | :196, :260、`routes/recommendations.py:84` |
| API の件数の範囲 | 1〜6 | `app/api/routes/recommendations.py:83-88` |
| skill クエリ | 1〜100 文字 | :89-94 |

### 9.5 ホームフィード・Ramp・ギャップ・気づき・健康・価値台帳・ビジネス

| 名前 | 値 | 場所 |
|---|---|---|
| update_window_days | 14 | `app/application/home_feed.py:53` |
| _DORMANT_MIN_DAYS / _DORMANT_MAX_DAYS | 30 / 90 | :25-26 |
| _MAX_UPDATES | 5 | :27 |
| インサイトの休眠閾値 | dormant > 3 | :164 |
| _ELIGIBILITY_DAYS | 365 | `app/domain/ramp_engine.py:34` |
| Ramp フェーズの境界 | 30 / 90 / 180 日、活発 5 人（新卒）・3 人（経験者） | :99-117 |
| Ramp の点 | 同じ組織 3、共有コミュニティ 1 つあたり 2、上位 3 人 | :78-97 |
| _MEANINGFUL_STATES | {ACTIVE, CLOSE, WEAK, DORMANT, RECONNECTED} | `app/application/network_ramp.py:20-28` |
| _LOCATION_DIVERSITY_THRESHOLD | 0.30 | `app/domain/network_gap_engine.py:10` |
| _MAX_GAPS / _MAX_ORG_GAPS | 3 / 2 | :11-12 |
| HIGH にする欠けた組織の数 | ≥ 3 | :65 |
| MAX_INSIGHTS | 3 | `app/domain/insights.py:17` |
| 健康の丸め | 小数 3 桁 | `app/api/routes/network_health.py:70-75` |
| _WINDOW_MIN_DAYS / _WINDOW_MAX_DAYS | 14 / 90 | `app/api/routes/action_outcomes.py:25-26` |
| _DIRECT_THRESHOLD | 0.5 | `app/api/routes/business_networking.py:39` |
| _NURTURE_THRESHOLD | 0.4 | :40 |
| _MAX_PER_TIER | 5 | :41 |

### 9.6 人の検索・詳細

| 名前 | 値 | 場所 |
|---|---|---|
| 検索語の長さ | 0〜100 | `app/application/people.py:136`、`app/api/routes/people.py:105` |
| limit | 1〜50、既定 20 | `people.py:127, 138`、ルート :106 |
| cursor の長さ | ≤ 2048 | ルート :107 |
| カーソルの version | 1 | `people.py:719, 733` |
| TWO_HOP の経路数 | ≤ 3 | :420 |
| 共通の文脈（詳細） | 各 ≤ 8 | :516, :546 |
| 共通の文脈（検索） | 各 ≤ 3 | :686-690 |
| タイムライン | ≤ 12 | :660 |
| 履歴が限られる判定 | 2 人だけの交流 ≤ 1 件 か data_confidence < 0.45 | :451-455 |

### 9.7 交流の取り込み

| 名前 | 値 | 場所 |
|---|---|---|
| SELF_REPORT_SOURCE_SYSTEM | "network-compass-self-report" | `app/application/interactions.py:20` |
| MAXIMUM_CAPTURE_AGE | 30 日 | :21 |
| ALLOWED_ANALOG_TYPES | OFFICE_CHAT, COFFEE, LUNCH, DINNER, COMMUNITY, ACTIVITY, OTHER, MENTORING_SESSION | :22-33 |
| 確からしさ | 1.0 | :165 |
| 相手の人数 | 1〜5 | `app/models/interactions.py:27` |
| context_tag | social / business / project | :9 |

### 9.8 閲覧・測定・本人の解決

| 名前 | 値 | 場所 |
|---|---|---|
| _VIEW_THROTTLE_SECONDS | 3600 | `app/infrastructure/persistence/repositories.py:955` |
| _VIEW_WINDOW_DAYS | 30 | :956 |
| list_recent_viewers の limit | 50 | :1017 |
| WINDOW_DAYS | 14 | `app/domain/effect_measurement.py:22` |
| MIN_CELL | 10 | :23 |
| PER_MILLE | 1000 | :25 |
| MIN_KEY_BYTES | 32 | :26 |
| POV | "all" | :79 |
| 仮名の長さ | 32 桁（SHA-256 16 進の先頭） | :66 |
| 設定 ira_key / ira_holdout_per_mille | 既定 "" / None（環境変数 `NETWORK_COMPASS_IRA_KEY`・`NETWORK_COMPASS_IRA_HOLDOUT_PER_MILLE`） | `app/settings.py:126-129, 226-227` |
| 既定のペルソナ | "A001"（環境変数 `NETWORK_COMPASS_DEVELOPMENT_PERSONA`） | `app/settings.py:87, 170` |
| ペルソナヘッダー | `X-Network-Compass-Persona`、≤ 32 文字 | `app/api/dependencies.py:27-31` |
| ペルソナの外部 ID の出どころ | "synthetic" | :51 |

---

## 10. プライバシーと不変条件の実装

### 10.1 本人の関係グラフは本人だけ（HC-R1、HC-R4）

- どの API も「誰の」を引数に取らず、`CurrentPersonId` だけで本人を決めます（`app/api/dependencies.py:22-62`）。グラフ投影のサービスも `current_person_id` しか受け取りません（`app/application/network_projection.py:24-28`）。展開はサーバーで初期投影から作り直すので、他人の投影を送り込めません（`:78-103`）。他人の投影を展開しようとするとドメイン側で `PermissionError`（:68-69）。
- 強さ・活性は、**本人と直接の相手**のエッジにだけ載せます（DIRECT エッジ）。2-hop の経路エッジは指標を持てない、と型で決めています（`app/domain/projections.py:159-174`）。
- 推薦の応答には、強さ・活性・確からしさ・休眠比を出しません。`historicalDepth` は RECONNECT だけ（`app/api/routes/recommendations.py:128-132`）。テスト `tests/api/test_recommendations.py:181` が確認。
- ネットワークヘルスの平均強さ（`avg_relationship_strength`）は本人の関係だけの平均で、本人にだけ返します。
- 管理者・上長向けの集計 API はこの範囲にはありません。組織単位の集計もしません。
- ただし、他人どうしの関係の**存在**は、2-hop の経路・共通の知人として本人に見えます（`network_projection.py:427-487`、`people.py:412-422, 499-517`）。強さ・状態は出しません。ADR-020 の記録では、これを D24 として別に扱っています。

### 10.2 個人の不利益予測をしない（HC-R2）

- 推薦・インサイトの文は事実の言い換えだけです（例「しばらく交流が途絶えています」, `recommendation_engine.py:65-75`）。離職・低評価の予測はありません。
- 気づきは「つながりがないことは、あなたの評価とは関係ありません」と明記します（`app/domain/insights.py:66-69`）。
- 欠けたデータを弱い関係の証拠として扱わないため、プロファイルのない相手は RECONNECT の対象にしません（RECONNECT はプロファイルのある DORMANT/WEAK のみ）。

### 10.3 評価への流用を遮断（HC-R3）

- 気づきは保存しません（`app/application/insights.py:20`）。
- 推薦効果の測定（IRA）は、本人の行動ログを残しません。窓は 2 つの真偽値だけで、閉じたら月×群×コホートの人数に足して捨てます（`app/domain/effect_measurement.py:1-9, 132-144`）。ゲートは人の ID 以外を受け取らず（`app/application/measurement_gate.py:47, 69`）、テスト `tests/test_ira_boundary.py` が import の境界を確かめます。レポートは 10 人未満のセルを隠し、合計を出しません（`build_report`, :192-221）。
- 推薦フィードバック・協働成果は本人の記録として保存しますが、外部へ送る経路はこの章のコードにはありません。

### 10.4 スキルの公開範囲（Layer B のオプトイン）

| 場所 | 扱い | 出典 |
|---|---|---|
| 追加 | 非公開で作る | `repositories.py:403-414`、`me.py:173` |
| 本人の一覧 | 公開・非公開とも本人には見える | `me.py:126-148` |
| 推薦の `skillNames` | 公開のみ | `app/application/recommendations.py:202-213, 267-278` |
| INVESTMENT の候補・絞り込み | 公開スキルがある人だけ。非公開の名前では絞れない | :291-303 |
| 人の検索・共通スキル | 本人は全部、他人は公開のみ | `app/application/people.py:569-578` |
| スカウト | 公開した人・公開スキルだけ | `app/api/routes/scout.py:33, 41-44` |
| ビジネスネットワーキング | 公開した人・公開スキル名だけ | `business_networking.py:71-83` |
| 気づき | 全部非公開なら公開を提案するだけ（不利益なしと明記） | `app/domain/insights.py:77-91` |

### 10.5 活動の公開範囲

- DISCOVER と関係の文脈は `PRIVATE` 以外の活動だけ使います（`recommendations.py:127-130`、`repositories.py:676-680`）。
- 人の検索・詳細では、NETWORK は本人と隣接する人のもの、ORGANIZATION は同じ主組織の人のものだけを見せます（`people.py:588-615`）。

### 10.6 プロフィール閲覧の同意

- 既定は未同意です。両者が同意していない閲覧は書きません（`repositories.py:984-989`）。
- 一覧は本人にだけ返し、見た側には何も返しません。今は同意していない人の過去の閲覧は出しません（:1030）。
- 同意をやめると、本人が見た記録・見られた記録を全部消します（:966-982）。
- 同じ相手への記録は 1 時間に 1 回まで、表示は 30 日分だけです。

### 10.7 推薦の並びと文面（ADR-020）

| 項目 | 実装 |
|---|---|
| R-1 INVESTMENT に順位をつけない | 週ごとに変わる固定のシャッフル（`recommendations.py:327-333`） |
| R-2 INVESTMENT の文は事実だけ | `_investment_reason`（:48-52） |
| R-3 理由コードの名前は変えない | `MUTUAL_CONNECTION` を残す（`app/domain/recommendation.py:14-15`） |
| R-4 種類をまたいで並べない | RECONNECT のあとに DISCOVER をつなぐだけ（`recommendations.py:236-238`） |
| R-5 DISCOVER に他人の関係を使わない | 本人と候補が申告・公開した文脈だけ（`discover_engine.py:102-113`） |

### 10.8 そのほかの不変条件

- 推薦・投影は決定的で説明できる式だけで、ML は使いません。
- ノードの大きさ（relevance）は関係の状態と証拠から作り、職位（`career_level`）は使いません。
- 新卒・経験者の両方を Ramp の対象にし、フェーズの決め方を分けています（`ramp_engine.py:57-59`）。
- 交流は自己申告のアナログだけを受け付け、本文・位置などは受け取りません（スキーマにそのフィールドがない。`extra="forbid"` で拒否）。

---

## 11. 試験との対応

パスは `services/api/tests/` からの相対です。

| 対象 | 主なテスト |
|---|---|
| 値オブジェクト・エンティティ・交流・列挙 | `domain/test_value_objects.py`、`domain/test_entities.py`、`domain/test_interactions.py`、`domain/test_enums.py`、`models/test_domain_schemas.py` |
| 関係エンジン | `domain/test_relationship_engine.py` |
| 指標の定義 | `domain/test_metrics_definitions.py` |
| グラフ投影（上限・多様性・決定性・経路 ≤3・展開 ≤8・80 超えない） | `domain/test_network_projection.py`、`application/test_network_projection.py`、`commands/test_projection_review.py` |
| RECONNECT | `domain/test_recommendation_engine.py` |
| DISCOVER | `domain/test_discover_engine.py` |
| 推薦 API（件数・種類ごとの limit・数値を出さない・INVESTMENT の並びと文・抑制・R-4・R-5） | `api/test_recommendations.py` |
| スキルの公開範囲（推薦・検索・ビジネスネットワーキング） | `api/test_skill_visibility.py` |
| ホームフィード | `application/test_home_feed_updates.py`、`api/test_home_feed.py` |
| ネットワークヘルス（再会の数え方） | `api/test_network_health_renewal.py` |
| Network Ramp | `domain/test_ramp_engine.py`、`api/test_network_ramp.py` |
| ギャップ・気づき | `domain/test_insights.py`、`api/test_insights_api.py`、`api/test_api_v01.py`（network-gaps） |
| 人の検索・詳細・カーソル・エラーの形・本番でのペルソナ無効化・CORS | `api/test_api_v01.py` |
| 交流の取り込み | `application/test_interaction_capture.py`、`api/test_interaction_capture.py` |
| プロフィール閲覧の同意 | `api/test_profile_view_sharing.py` |
| 推薦効果の測定 | `domain/test_effect_measurement.py`、`api/test_measurement_gate.py`、`test_ira_boundary.py`、`commands/test_ira_measurement.py` |
| 層・文脈の境界 | `test_context_boundaries.py` |
| `/health` | `test_health.py` |
| OpenAPI の契約（全エンドポイントの存在） | `commands/test_openapi.py` |
| 永続化（リポジトリ） | `infrastructure/test_persistence.py`、`infrastructure/test_records_readable_before_v7.py` |
| PostgreSQL での通し | `integration/test_postgres_smoke.py` |

振る舞いのテストが見当たらず、OpenAPI の契約テストにしか名前が出ないもの：`/scout/search`、`/me/action-outcomes`、`/me/collaboration-outcomes`、`/me/skills`（追加・公開切替・削除）、`/people/locations`、`/people/me`、`/skills`（`grep` で確認した範囲）。

---

## 12. コードから読み取れない点・気づいた不整合

直していません。記録だけです。

1. **本番ではこの章の API がすべて 401**：`resolve_current_person_id` は本番環境で常に `AUTHENTICATION_REQUIRED` を返し（`app/api/dependencies.py:35-40`）、OIDC の認証器（`app.state.authenticator`）を使う経路がありません。TSTE・DFI などは `auth_gate.authenticate` を使うのと違います。意図（v0.1 は開発用ペルソナのみ）かどうかはコードからは分かりません。
2. **CORS が PATCH・PUT・DELETE を許していない**：`allow_methods=["GET","POST","OPTIONS"]`（`app/main.py:132`）なのに、`PATCH /me/skills/{id}`、`DELETE /me/skills/{id}`、`PUT /me/profile-view-sharing` があります。別オリジンのブラウザからは呼べません（同一オリジンのプロキシ経由なら問題ない）。
3. **ホームフィードの RELATIONSHIP_DORMANT はほぼ出ない**：DORMANT は「最後の交流から 90 日以上」で決まる（`relationship_config.py:249`）のに、フィードは「最後の交流が 30〜90 日前」の DORMANT だけを出します（`app/application/home_feed.py:111-115`）。重なるのはちょうど 90 日の境目だけです。
4. **ビジネスネットワーキングが他人どうしの関係の強さを使う**：仲介者の判定に `strength(m, p)`（本人以外どうし）を使います（`business_networking.py:151-156, 184-189`）。DISCOVER では ADR-020 R-5 でやめた種類の使い方です。HC-R1 の解釈が要ります。
5. **ビジネスネットワーキングは公開スキルの数で並べる**：`sort_key = -len(skill_names)`（:208-209）。INVESTMENT では「公開したスキルの数で順位をつけない」（R-1, `recommendations.py:327-329`）としていて、方針が揃っていません。また対象が集合なので、同点の順は実行ごとに変わりえます。
6. **ルーターの中に業務ロジックがある**：`network_health.py`、`action_outcomes.py`、`business_networking.py`、`scout.py` は application を通さずに集計・分類します。リポジトリの AGENTS.md（ルーターは HTTP の翻訳だけ）と食い違います。
7. **推薦の抑制が件数を絞った後にかかる**：RECONNECT＋DISCOVER では各 `limit` 件に絞ってからフィードバックで除くので、抑制された分だけ件数が減り、次点で埋まりません（`recommendations.py:216-254`）。INVESTMENT は除いてから絞ります（:334-347）。
8. **INVESTMENT の `historical_depth` に強さを入れている**：`historical_depth=profile.relationship_strength`（`recommendations.py:312`）。API は RECONNECT 以外では出さないので外には漏れませんが、名前と中身が違います。
9. **`type` クエリが検証されない**：`"investment"` 以外はどんな値でも RECONNECT＋DISCOVER を返します（`routes/recommendations.py:80-82, 102-107`）。summary も「reconnect recommendations」のままです。
10. **スキルの追加・公開切替の応答が実際の行と違いうる**：追加は既存でも 201・`isPublic=false`・`declaredAt=今` を返す（`me.py:169-174`）。公開切替は本人がそのスキルを持っていなくても 200 を返し、`declaredAt` は今になる（`me.py:192-201`）。削除はスキルの存在を見ずに 204。
11. **`INVALID_EVENT_TYPE` は届かない**：スキーマの正規表現で先に 422 になります（`project_compatibility.py:23`、`me.py:310-317`）。
12. **`/me` と `/people/me` が重複**：同じ内容を別の実装で返します（`me.py:42-66`、`people.py:69-93`）。
13. **クエリ名の不揃い**：スカウトは `skillId`、ビジネスネットワーキングは `skill_id`（alias なし）。
14. ~~**スカウトの並びが決まっていない・本人を除かない**：`list_people_with_public_skill` に ORDER BY がない（`repositories.py:394-401`）。~~ 2026-12-29 に、名前→ID の順に並べ、本人を除くようにした（`tests/api/test_scout.py`）。件数の上限は、まだありません。
15. **定数の写し**：`discover_engine._RECONNECT_MIN_HISTORICAL_DEPTH = 0.3`（:23）は `metrics_definitions` の値を import せずに写しています。エッジの太さ・濃さの閾値（`network_projection.py:719-731`）も関係モデルの CLOSE・ACTIVE 閾値を直書きしています。`DISCOVER_MIN_SCORE = 1.0`（:12）はどこからも使われていません。
16. **Ramp の候補に NEW の相手が残る**：`_MEANINGFUL_STATES` に NEW がない（`network_ramp.py:20-28`）ので、すでに交流を始めた NEW の相手も候補になりえます。点 0 の人も上位 3 人に入りえます。意図か分かりません。
17. **Ramp と DISCOVER でコミュニティの扱いが違う**：Ramp は退会済みも含めて共有を数え（`network_ramp.py:108-111`）、DISCOVER は在籍中だけ（`recommendations.py:122-125`）。
18. **日付の基準の不揃い**：Ramp は `date.today()`（サーバーのローカル日付, `network_ramp.py:83`）と `joined_at.date()`（UTC）を比べます。ほかは UTC の今です。
19. **交流の取り込みで相手どうしのプロファイルを更新しない**：複数人の交流では、本人と各相手のペアだけ再計算し、相手どうしは全件再計算まで古いままです（`interactions.py:177-194`）。また時間の経過だけでは状態が変わらないので、表示は最後の再計算時点の状態です。
20. **再送の照合が `context_tag`・`business_context_ref` を見ない**：同じ `client_request_id` でタグだけ違う要求は、409 でなく 200（再送）になります（`interactions.py:222-244`）。
21. **`other_person_id` と `other_person_ids` の両方があると片方を黙って捨てる**（`app/models/interactions.py:35-43`）。
22. **同時実行時の冪等性**：交流・フィードバックとも「探してから書く」なので、同じキーの同時要求では後の書き込みが DB の一意制約（あれば）で失敗し、500 になりうります。制約の有無はインフラの章を参照。
23. **全件読み込み**：推薦・検索・詳細・投影・ヘルス・ビジネスネットワーキングは、毎回全員・全プロファイル（検索・詳細は全交流イベントも）を読みます。ルート AGENTS.md のスケーリング制約（〜500 人）に当たります。`resolve_current_person_id` も毎回全員を読みます。
24. **ネットワークギャップの `LOW` は作られない**：severity は HIGH か MEDIUM だけです（`network_gap_engine.py:65-68, 94`）。
25. **使われない型・値**：`RecommendationType` の KEEP_IN_TOUCH・WELCOME・INTRODUCE、`Person.career_level`、`EvidenceCoverage` の既定以外の値、`UserRelationshipFeedback`、`_common_context` の引数 `connection_type`（`people.py:495`）。
26. **測定ゲートが応答の途中でコミットする**：`MeasurementGate` は自分で `session.commit()` を呼びます（`measurement_gate.py:58-62, 74`）。推薦 API では読み取りの後なので害はありませんが、セッションの所有者がルーター側と二重になっています。交流 API では、再送（200）のときも `note_contact` を呼びます（真偽値なので結果は同じ）。
27. **ホームフィードのインサイト文に英語の用語**：「RECONNECT 推薦を参考にしてみましょう」（`home_feed.py:165`）。画面の言葉と揃っているかは確認していません。
28. **ネットワークヘルスの内訳に入らない状態**：NEW と RECONNECTED は `total_connections` には入るが、`active/close/dormant/weak` のどれにも入りません（RECONNECTED は `renewal_count` に 30 日以内だけ）。内訳の合計は total と一致しません。
