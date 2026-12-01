# Network Compass バックエンドコア 要求仕様（ソースコードからの逆抽出）

対象: `services/api/app/` の `domain/`, `application/`（effect_measurement.py / measurement_gate.py を除く）, `models/`, `api/`（tste*.py / dfi.py / tci.py を除く）。
補足で `main.py`（エラーハンドラ・CORS）と `infrastructure/persistence/repositories.py` の一部定数（閲覧スロットル等）を、ルートの挙動を説明するために参照した。
出典パスは `services/api/` からの相対（`app/...`）。行番号は目安。
タグ: [機能][データ][API][制約・不変条件][非機能][エラー処理][プライバシー]

---

## 1. API基盤（ルーティング・認証・エラー形式・CORS）

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-001 | 業務APIは `/api/v1` 配下に公開しなければならない。ただしヘルスチェック `GET /health` はプレフィックス無し。 | `/health` は認証不要で `{"status":"ok"}`、HTTP 200 | app/api/router.py:18-32, app/api/routes/health.py:8-15, app/models/health.py | [API] |
| CORE-002 | 個人向けAPIは、リクエストの本人（current person）をサーバー側で解決しなければならない。他人のIDを指定して本人の個人データを取得するクエリパラメータを持ってはならない。 | 個人ネットワーク投影は `current_person_id` のみ受け取る | app/api/dependencies.py:22-62, app/application/network_projection.py:23-28 | [制約・不変条件][プライバシー] |
| CORE-003 | 実行環境が PRODUCTION のとき、`CurrentPersonId` 依存を使う全エンドポイントは常に 401 `AUTHENTICATION_REQUIRED`（"Authentication is required."）を返さなければならない（開発ペルソナ経路を本番で無効化）。 | 本番用の本人解決経路はこのコード範囲に存在しない | app/api/dependencies.py:35-40 | [制約・不変条件][エラー処理] |
| CORE-004 | 非本番では、ヘッダ `X-Network-Compass-Persona`（最大32文字）または設定 `development_persona` の値を外部ID（source_system="synthetic"）として人物を解決しなければならない。 | ヘッダ優先・前後空白除去。32文字超は 422 | app/api/dependencies.py:25-34, 42, 49-54 | [API] |
| CORE-005 | 開発ペルソナが空、または該当人物が無い場合は 401 `INVALID_DEVELOPMENT_PERSONA`（"The development persona is not available."）を返さなければならない。 | | app/api/dependencies.py:43-59 | [エラー処理] |
| CORE-006 | 全エラーは `{"error":{"code","message","requestId"}}` 形式で返し、`X-Request-ID` ヘッダ（`req_` + 32桁hex）を付与しなければならない。 | 成功レスポンスにも `X-Request-ID` を付与 | app/main.py:31-48, 127-135, app/models/errors.py | [API][非機能] |
| CORE-007 | 入力検証エラーは 422 `INVALID_REQUEST`（"One or more request parameters are invalid."）にしなければならない。 | | app/main.py:158-168 | [エラー処理] |
| CORE-008 | 未定義リソースは 404 `NOT_FOUND`、その他のHTTP例外は `HTTP_ERROR`（"The request could not be completed."）にしなければならない。 | | app/main.py:170-186 | [エラー処理] |
| CORE-009 | 想定外の例外は 500 `INTERNAL_ERROR`（"An unexpected error occurred."）とし、内部詳細を応答に含めてはならない。ログには request_id と例外情報を出力する。 | | app/main.py:188-200 | [エラー処理][制約・不変条件] |
| CORE-010 | `ApiError(status_code, code, safe_message)` は安全なメッセージのみをクライアントに返さなければならない。 | | app/api/errors.py, app/main.py:137-144 | [エラー処理] |
| CORE-011 | 不正な検索カーソルは 400 `INVALID_CURSOR`（"The search cursor is invalid."）にしなければならない。 | | app/main.py:146-156 | [エラー処理] |
| CORE-012 | CORSは設定された許可オリジンのみ、`allow_credentials=True`、許可ヘッダ `Accept`/`Content-Type`/`X-Network-Compass-Persona` とする。 | 許可メソッドは `GET, POST, OPTIONS` のみ（後述の曖昧点参照） | app/main.py:119-125 | [非機能] |
| CORE-013 | スキーマ自動作成時、`person_skills.is_public` 列が無い既存DBへ `BOOLEAN NOT NULL DEFAULT FALSE`（SQLiteは INTEGER DEFAULT 0）を追加するマイグレーションを試行し、失敗は無視しなければならない。 | 既定は非公開 | app/main.py:51-66 | [データ] |
| CORE-014 | 共有認証ゲート `authenticate()` は、認証器が未設定なら 401 `{prefix}_AUTH_NOT_CONFIGURED`、認証失敗なら 401 `AUTHENTICATION_REQUIRED` を返し、ID は認証器からのみ得て呼び出し側の指定値を使ってはならない。 | prefix は TSTE/DFI 等の呼出側が渡す | app/api/auth_gate.py:17-32 | [制約・不変条件][エラー処理] |
| CORE-015 | `pick_role()` は、呼び出し側が指定したロールをIdPが付与している場合のみ採用しなければならない。付与なし→403 `{prefix}_ROLE_NOT_GRANTED`、複数付与で未指定→400 `{prefix}_ROLE_REQUIRED`。 | | app/api/auth_gate.py:35-52 | [制約・不変条件][エラー処理] |
| CORE-016 | エラー応答の共通契約として、各ルートは 401/422/500（必要に応じ 400/404/409）を `ErrorResponseSchema` で OpenAPI に宣言しなければならない。 | | app/api/routes/*.py ERROR_RESPONSES | [API] |

## 2. ドメイン値オブジェクト・エンティティ

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-020 | 時刻は全て timezone-aware でなければならず、内部ではUTCに正規化する。naive datetime は "must be timezone-aware" で拒否する。 | | app/domain/value_objects.py:7-10 | [制約・不変条件][データ] |
| CORE-021 | 必須テキストは前後空白を除去し、空文字は "must not be empty" で拒否する。任意テキストは None 許容、与えられた場合は同規則。 | display_name, name, role, career_level, location, avatar_url 等 | app/domain/value_objects.py:13-23, app/domain/entities.py:44-64 | [制約・不変条件] |
| CORE-022 | ExternalIdentifier の source_system は casefold で正規化し、external_id と共に空を許さない。 | | app/domain/value_objects.py:26-41 | [データ] |
| CORE-023 | 人物の external_identifiers は人物内で重複してはならない。 | | app/domain/entities.py:55-58 | [制約・不変条件] |
| CORE-024 | PersonPair は同一人物同士を許さず、UUID の int 値の昇順（正準順）でなければならない。`between()` が正準順に並べる。 | 関係性は無向ペア | app/domain/value_objects.py:44-62 | [制約・不変条件] |
| CORE-025 | Confidence は有限かつ 0〜1 でなければならない。 | | app/domain/value_objects.py:65-73 | [制約・不変条件] |
| CORE-026 | 人物属性は HireType = GRADUATE / EXPERIENCED / OTHER を持つ。 | 新卒・中途の両方を前提 | app/domain/enums.py:13-16, app/domain/entities.py:32-42 | [データ] |
| CORE-027 | CommunityMembership・ProjectContext・ProjectParticipation の終了時刻は開始時刻より前であってはならない（"cannot be before"）。 | | app/domain/entities.py:15-28, 85-100, 151-185 | [制約・不変条件] |
| CORE-028 | PersonActivity は Visibility（PRIVATE/NETWORK/ORGANIZATION）を必須で持ち、PersonSkill は `is_public`（既定 False）を持たなければならない。 | スキルは既定で非公開 | app/domain/entities.py:112-148, app/domain/enums.py:62-65 | [データ][プライバシー] |
| CORE-029 | UserRelationshipFeedback の作成者はペアの一員でなければならない。 | | app/domain/entities.py:188-202 | [制約・不変条件] |
| CORE-030 | CanonicalFactSet は people, organization_units, communities, community_memberships, activities, person_activities, skills, person_skills, projects, project_participations, interaction_events（および任意の user_relationship_feedback）の不変集合として取り扱う。 | | app/domain/facts.py:19-32 | [データ] |
| CORE-031 | 列挙値を固定する: RelationshipState = NEW/CLOSE/ACTIVE/WEAK/DORMANT/RECONNECTED; InteractionChannel = DIGITAL/ANALOG; InteractionSource = SYSTEM/SELF_REPORTED/MUTUAL_CONFIRMED/INFERRED; DurationBucket = SHORT/MEDIUM/LONG; RecommendationType = RECONNECT/DISCOVER/KEEP_IN_TOUCH/RAMP/WELCOME/INTRODUCE/INVESTMENT; RecommendationFeedbackType = DISMISSED/SNOOZED/NOT_RELEVANT/REDUCE_SIMILAR/CONTACTED; CollaborationOutcomeType = TEAM_SUGGESTION_ACCEPTED/CONTACT_INITIATED | | app/domain/enums.py | [データ] |
| CORE-032 | InteractionType = TEAMS_CHAT, EMAIL, ONLINE_1ON1, GROUP_MEETING, OFFICE_CHAT, COFFEE, LUNCH, DINNER, COMMUNITY, ACTIVITY, OTHER, MENTORING_SESSION の12種。 | | app/domain/enums.py:41-53 | [データ] |

## 3. 交流イベント（InteractionEvent）ドメイン不変条件

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-040 | 交流イベントは参加者2名以上、重複不可でなければならない。参加者はUUID int昇順で保持する。 | | app/domain/interactions.py:44-49 | [制約・不変条件] |
| CORE-041 | `created_at` は `occurred_at` より前であってはならない。 | | app/domain/interactions.py:39-40 | [制約・不変条件] |
| CORE-042 | `conversation_participant_count` は指定時 2 以上かつ参加者数以上でなければならない（bool不可）。 | | app/domain/interactions.py:51-58 | [制約・不変条件] |
| CORE-043 | `created_by_person_id` と `initiator_person_id` は指定時、参加者に含まれなければならない。 | | app/domain/interactions.py:60-63 | [制約・不変条件] |
| CORE-044 | チャネルが ANALOG かつ source が SELF_REPORTED のイベントは `created_by_person_id` が必須。 | | app/domain/interactions.py:64-69 | [制約・不変条件] |
| CORE-045 | `source_system` と `external_event_id` は両方指定か両方未指定でなければならない。source_system は casefold 正規化。 | 冪等性キーとして利用 | app/domain/interactions.py:71-83 | [制約・不変条件][データ] |
| CORE-046 | イベントはメッセージ本文・音声・位置情報を保持するフィールドを持たず、持ってはならない（メタデータのみ: 時刻・チャネル・種別・参加者・長さ区分・文脈ID・context_tag・business_context_ref）。 | AGENTS.md のプライバシー不変条件に対応 | app/domain/interactions.py:14-34 | [制約・不変条件][プライバシー] |

## 4. 関係性エンジン（RelationshipEngine / relationship-v0.1.0）

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-050 | 関係性プロファイルは決定論的・説明可能な式で導出しなければならない（不透明なMLを使わない）。同入力・同 `calculated_at` で同一結果。 | model_version = "relationship-v0.1.0" | app/domain/relationship_config.py:191-193, app/domain/relationship_engine.py | [制約・不変条件][非機能] |
| CORE-051 | 導出対象は、`occurred_at <= calculated_at` かつ両者が参加者であるイベントのみ。該当イベント0件のペアはプロファイルを作らない（None）。データが無いことを弱い関係の証拠として扱わない。 | 未来イベントは無視 | app/domain/relationship_engine.py:48-61 | [機能][制約・不変条件] |
| CORE-052 | 1イベントの証拠量は `type_weight × group_factor × duration_weight × confidence`。group_factor = 1/√max(参加人数−1, 1)（参加人数は `conversation_participant_count` 優先、無ければ参加者数）。 | 大人数ほど1対1あたりの寄与が低下 | app/domain/relationship_engine.py:74-80 | [機能] |
| CORE-053 | タイプ重みは: TEAMS_CHAT 0.85, EMAIL 0.65, ONLINE_1ON1 1.40, GROUP_MEETING 0.55, OFFICE_CHAT 1.00, COFFEE 1.35, LUNCH 1.45, DINNER 1.45, COMMUNITY 0.30, ACTIVITY 1.20, OTHER 0.50, MENTORING_SESSION 1.60。 | | app/domain/relationship_config.py:193-206 | [データ] |
| CORE-054 | 長さ重みは: 未指定(None) 1.00, SHORT 0.75, MEDIUM 1.00, LONG 1.25。 | | app/domain/relationship_config.py:207-212 | [データ] |
| CORE-055 | 現在側の半減期(日)は: TEAMS_CHAT 45, EMAIL 60, ONLINE_1ON1 75, GROUP_MEETING 45, OFFICE_CHAT 60, COFFEE 120, LUNCH 120, DINNER 150, COMMUNITY 30, ACTIVITY 120, OTHER 45, MENTORING_SESSION 90。履歴側の半減期は現在側×6.0。 | 減衰 = 2^(−経過日/半減期) | app/domain/relationship_config.py:213-227, app/domain/relationship_engine.py:81-92 | [データ] |
| CORE-056 | 現在活性度 current_activation = clamp(union(デジタル証拠, アナログ証拠) + 0.08 × min(両者))。各チャネル証拠は `1 − exp(−現在減衰証拠/2.20)`。union(a,b)=a+b−ab。 | cross_channel_synergy=0.08 | app/domain/relationship_engine.py:98-109, relationship_config.py:228-231 | [機能] |
| CORE-057 | 履歴の深さ historical_depth = clamp(union(履歴デジタル, 履歴アナログ) + 0.08 × social_context)。各チャネル `1 − exp(−履歴減衰証拠/4.00)`。 | historical_context_boost=0.08 | app/domain/relationship_engine.py:111-122 | [機能] |
| CORE-058 | 社会的文脈 social_context = 1 − exp(−(0.16×共通コミュニティ数 + 0.20×共通活動数 + 0.24×共通プロジェクト数 + 0.08×同一主組織(0/1)))。 | | app/domain/relationship_engine.py:223-230, relationship_config.py:238-241 | [機能] |
| CORE-059 | 相互性 reciprocity = 2×min(A起点, B起点)/(A起点+B起点)。起点情報（initiator）が無ければ 0。起点証拠は現在減衰証拠を使用。 | | app/domain/relationship_engine.py:93-94, 232-242 | [機能] |
| CORE-060 | チャネル多様性 channel_diversity は、現在証拠がデジタルとアナログ両方で正のとき 1.0、他は 0.0。 | | app/domain/relationship_engine.py:125-128 | [機能] |
| CORE-061 | 関係の強さ relationship_strength = clamp(0.62×current_activation + 0.32×historical_depth + 0.03×social_context + 0.015×reciprocity + 0.015×channel_diversity)。重み合計は1.0以下でなければならない（設定検証）。 | | app/domain/relationship_engine.py:129-135, relationship_config.py:180-188, 233-237 | [機能][制約・不変条件] |
| CORE-062 | 期待交流間隔 expected_cadence_days は、相異なる交流時刻の間隔の median_low。間隔が2未満なら既定60日。結果は 7〜180日にクランプ。 | minimum_cadence_intervals=2 | app/domain/relationship_engine.py:137-140, 244-255, relationship_config.py:242-245 | [機能] |
| CORE-063 | dormancy_ratio = 最終交流からの経過日数 / expected_cadence_days（経過日は0以上）。 | | app/domain/relationship_engine.py:141-145 | [機能] |
| CORE-064 | データ確信度 data_confidence = clamp(0.60×イベント確信度の証拠加重平均 + 0.25×収集カバレッジ平均(デジタル,アナログ) + 0.15×(1−exp(−イベント数/3)))。カバレッジ既定は両チャネル1.0。 | | app/domain/relationship_engine.py:154-163, app/domain/relationships.py:44-59 | [機能] |
| CORE-065 | 状態判定は次の優先順で行う: ①RECONNECTED → ②DORMANT → ③CLOSE → ④NEW → ⑤ACTIVE → ⑥WEAK。 | | app/domain/relationship_engine.py:257-312 | [機能] |
| CORE-066 | RECONNECTED: 相異なる交流時刻が3以上、historical_depth ≥ 0.28、最終交流が30日以内、直前の空白期間 ≥ max(120日, 2.0×直前までの期待間隔)。 | | app/domain/relationship_engine.py:268-285, relationship_config.py:246, 253-255 | [機能] |
| CORE-067 | DORMANT: historical_depth ≥ 0.28 かつ current_activation ≤ 0.25 かつ最終交流から90日以上 かつ dormancy_ratio ≥ 1.80。 | | app/domain/relationship_engine.py:286-292, relationship_config.py:246-249 | [機能] |
| CORE-068 | CLOSE: relationship_strength ≥ 0.64 かつ current_activation ≥ 0.60。 | | app/domain/relationship_engine.py:293-297, relationship_config.py:253-254 | [機能] |
| CORE-069 | NEW: 最初の交流から45日以内かつ相異なる交流時刻が2以下。 | | app/domain/relationship_engine.py:299-306, relationship_config.py:257 | [機能] |
| CORE-070 | ACTIVE: relationship_strength ≥ 0.35 かつ current_activation ≥ 0.25。上記いずれにも該当しなければ WEAK。 | | app/domain/relationship_engine.py:307-312, relationship_config.py:255-256 | [機能] |
| CORE-071 | プロファイルは `first_meaningful_interaction_at`, `last_meaningful_interaction_at`, `calculated_at`, `model_version` を持ち、first ≤ last ≤ calculated_at でなければならない。数値指標(0〜1)は有限でなければならない。 | | app/domain/relationships.py:62-130, relationship_engine.py:165-183 | [制約・不変条件][データ] |
| CORE-072 | 全ペアのプロファイル一括導出 `derive_profiles` は、イベントから参加者の全2者組み合わせを列挙し、結果を (person_a_id, person_b_id) の昇順で返さなければならない。 | | app/domain/relationship_engine.py:185-221 | [機能][非機能] |
| CORE-073 | モデル設定は、全 InteractionType の重み・半減期、None+全 DurationBucket の長さ重みを必須とし、正値・0〜1・整数などの範囲検証を行い、違反時は構築を拒否しなければならない。 | active閾値 < close閾値、デフォルト間隔 ∈ [最小, 最大] 等の整合検証あり | app/domain/relationship_config.py:62-188 | [制約・不変条件] |
| CORE-074 | RelationshipContext の件数は非負整数、`same_primary_organization` は bool でなければならない。EvidenceCoverage は 0〜1。 | | app/domain/relationships.py:22-59 | [制約・不変条件] |

## 5. 推薦（RECONNECT / DISCOVER / INVESTMENT）

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-080 | RECONNECT 推薦は、現在ユーザーを含むペアのうち、状態が DORMANT または WEAK、かつ historical_depth ≥ 0.3 のものだけを候補にしなければならない。 | | app/domain/recommendation_engine.py:8-9, 38-44 | [機能] |
| CORE-081 | RECONNECT スコア = historical_depth × (1 − current_activation) × data_confidence。降順で上位 `limit`（既定3）件を返す。 | | app/domain/recommendation_engine.py:18-31, 49-51 | [機能] |
| CORE-082 | RECONNECT の reason_code は、current_activation < 0.2 かつ dormancy_ratio > 0.5 なら BECOMING_DORMANT、それ以外は STRONG_PAST_RELATIONSHIP。 | | app/domain/recommendation_engine.py:10-11, 52-59 | [機能] |
| CORE-083 | RECONNECT の理由文: BECOMING_DORMANT で dormancy_ratio > 0.8 なら「しばらく交流が途絶えています」、それ以外「最近疎遠になりつつある方です」。STRONG_PAST_RELATIONSHIP で historical_depth > 0.7 なら「以前、深くつながっていた方です」、それ以外「かつて深く関わっていた方です」。 | 全推薦は理由(reason_code+reason_text)を持つ（説明可能性） | app/domain/recommendation_engine.py:13-14, 60-71 | [機能] |
| CORE-084 | RECONNECT 推薦は last_contact_at と relationship_state と historical_depth を保持する。 | | app/domain/recommendation_engine.py:72-80 | [データ] |
| CORE-085 | DISCOVER 候補から、既に関係がある人（ACTIVE, CLOSE, RECONNECTED, DORMANT）を除外しなければならない。WEAK でも historical_depth ≥ 0.3 の人は RECONNECT 側の対象なので除外する。関係が無い人、NEW、深さ<0.3のWEAKは候補にできる。 | | app/domain/discover_engine.py:14-24, 65-75 | [機能] |
| CORE-086 | DISCOVER スコア = 共通プロジェクト数×3 + 共通コミュニティ数×2 + 共通活動数×1 + min(共通の強いつながり数, 3)×2。「強いつながり」= 状態が ACTIVE または CLOSE の相手。 | | app/domain/discover_engine.py:12-14, 51-56, 112-127 | [機能] |
| CORE-087 | 上記スコアが0で、双方に同一の組織単位がある場合のみ ORG_PROXIMITY（スコア 0.5、「同じ組織にいます」）をフォールバックとして提示する。スコア0で組織も異なる/不明なら候補にしない。 | DISCOVER_ORG_PROXIMITY_SCORE=0.5 | app/domain/discover_engine.py:13, 129-142 | [機能] |
| CORE-088 | DISCOVER の理由コードは優先順で決定: 共通つながり>0→MUTUAL_CONNECTION（「共通のつながりが{n}人います」）、プロジェクトまたは活動>0→COMMON_ACTIVITY（「共通のプロジェクト・活動が{n}件あります」, n=プロジェクト+活動）、コミュニティ>0→COMMON_COMMUNITY（「共通のコミュニティが{n}件あります」）。 | | app/domain/discover_engine.py:144-156 | [機能] |
| CORE-089 | DISCOVER の文脈集合は、プロジェクト参加（期間不問）、現役コミュニティ（left_at が None のみ）、非PRIVATEの活動宣言のみから構築しなければならない。PRIVATE活動を使ってはならない。 | 明示宣言された活動のみ | app/application/recommendations.py:110-138, app/domain/discover_engine.py:30-34 | [制約・不変条件][プライバシー] |
| CORE-090 | DISCOVER 推薦は last_contact_at=None で、既存プロファイルがあればその state を保持する。上位 `limit`（既定3）件。 | | app/domain/discover_engine.py:87-102 | [機能] |
| CORE-091 | 推薦種別ごとの確信度係数: RECONNECT 1.0, INVESTMENT 0.75, DISCOVER 0.55, RAMP 0.9, WELCOME 0.9, KEEP_IN_TOUCH 0.85, INTRODUCE 0.7（未定義は0.5）。 | | app/application/recommendations.py:34-42 | [データ] |
| CORE-092 | 統合推薦（RECONNECT + DISCOVER）は、「historical_depth × 種別確信度」の降順で並べなければならない。DISCOVER の historical_depth は常に0のため、結果として RECONNECT が先、続いて DISCOVER（同点は安定ソートで各エンジンの順序維持）。 | 返却件数は最大 limit×2（各エンジンがlimitを個別適用） | app/application/recommendations.py:190-245 | [機能] |
| CORE-093 | 推薦は人物の候補提示にとどめ、不可逆な自動アクションを行ってはならない（"AI presents options; humans decide"）。 | | app/application/recommendations.py:1-6 | [制約・不変条件] |
| CORE-094 | 推薦にはスキル名一覧（本人が宣言した全スキル名）と人物属性（役職・組織・拠点・アバター）を付与する。 | skill_names は is_public を問わず全宣言スキルが対象（曖昧点参照） | app/application/recommendations.py:141-169, 200-209 | [機能] |

### 5.1 フィードバック抑制

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-100 | フィードバック読取元が構成されている場合、現在ユーザーの過去フィードバックにより推薦を抑制しなければならない。 | | app/application/recommendations.py:247-261 | [機能] |
| CORE-101 | 人物単位の抑制期間: DISMISSED 28日, CONTACTED 28日, SNOOZED 60日, NOT_RELEVANT 90日。同一 subject_person に対し「経過日数 < 期間」の間は抑制。 | 境界は未満（ちょうど期間経過で解除） | app/application/recommendations.py:44-49, 65-68 | [機能] |
| CORE-102 | REDUCE_SIMILAR は同一 reason_code の推薦を人物問わず 180日間（経過 < 180日）抑制する。 | | app/application/recommendations.py:50, 60-64 | [機能] |
| CORE-103 | 抑制は件数制限（limit）適用後に行うため、抑制により返却件数が limit 未満になりうる。 | | app/application/recommendations.py:212, 223-229, 252-261 | [機能] |

### 5.2 INVESTMENT 推薦

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-110 | INVESTMENT 推薦は、現在ユーザーとプロファイルが存在し、relationship_strength < 0.4、かつ相手が1つ以上のスキルを宣言している人だけを候補にしなければならない。 | 閾値 0.4 | app/application/recommendations.py:285-297 | [機能] |
| CORE-111 | INVESTMENT 推薦の理由コードは INVESTMENT_POTENTIAL、理由文は「スキル面で将来一緒に仕事できる可能性がある方です。関係がまだ浅い今のうちに声をかけておきましょう。」。 | | app/application/recommendations.py:306-318 | [機能] |
| CORE-112 | INVESTMENT 候補は宣言スキル数の降順、上位 limit（既定3）件。 | | app/application/recommendations.py:332-333 | [機能] |
| CORE-113 | INVESTMENT 推薦の内部 historical_depth には relationship_strength を代入するが、API応答では RECONNECT 以外の種別の historical_depth を返してはならない（None→省略）。relationship_strength を推薦応答で露出してはならない。 | HC-R1 | app/application/recommendations.py:317, app/api/routes/recommendations.py:114-118 | [制約・不変条件][プライバシー] |

### 5.3 推薦API

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-120 | `GET /api/v1/me/recommendations` は現在ユーザー向けの推薦一覧を `{items:[...]}` で返さなければならない。None値は応答から省略（exclude_none）。 | | app/api/routes/recommendations.py:69-122 | [API] |
| CORE-121 | クエリ `type=investment` のときは INVESTMENT 推薦、それ以外（未指定・他の値）は RECONNECT+DISCOVER を返す。 | 不正な type 値でもエラーにならない | app/api/routes/recommendations.py:80-93 | [API] |
| CORE-122 | 推薦結果は応答前に計測ゲート（`measurement.recommendations_for`）を通さなければならない（比較群には空）。詳細は IRA 担当領域。 | | app/api/routes/recommendations.py:94 | [制約・不変条件] |
| CORE-123 | 各推薦項目は person{person_id, display_name, role, organization_id/name, location, avatar_url, skill_names}, category, reason_code, reason_text, last_contact_at, relationship_state, historical_depth(RECONNECTのみ) を持つ。reason_code は STRONG_PAST_RELATIONSHIP / BECOMING_DORMANT / COMMON_ACTIVITY / COMMON_COMMUNITY / MUTUAL_CONNECTION / ORG_PROXIMITY / INVESTMENT_POTENTIAL。 | | app/models/recommendations.py, app/domain/recommendation.py:9-16 | [API][データ] |
| CORE-124 | `POST /api/v1/me/recommendations/feedback` はフィードバックを記録し、新規は 201、同一内容の再送は 200（`replayed=true`）で返さなければならない。 | | app/api/routes/recommendations.py:125-197 | [API] |
| CORE-125 | フィードバックの対象が本人なら 400 `SELF_FEEDBACK`（"Cannot record feedback for yourself."）。対象人物が存在しなければ 404 `PERSON_NOT_FOUND`。 | | app/api/routes/recommendations.py:138-151 | [エラー処理] |
| CORE-126 | フィードバックの冪等性は (current_person_id, client_request_id) で判定し、subject_person_id / category / reason_code / feedback_type のいずれかが異なれば 409 `IDEMPOTENCY_CONFLICT` にしなければならない。 | | app/api/routes/recommendations.py:154-175 | [エラー処理][制約・不変条件] |
| CORE-127 | フィードバック要求の `client_request_id` は1〜128文字、未知フィールドは拒否（extra=forbid）。`category`・`reason_code`・`feedback_type` は列挙値に限る。 | | app/models/recommendations.py:35-40 | [API] |
| CORE-128 | フィードバックは本人にのみ関連し、他者・管理者へ共有してはならない（本人スコープで保存・参照）。 | HC-R1/R3 | app/api/routes/recommendations.py:153-190, app/application/recommendations.py:1-6 | [制約・不変条件][プライバシー] |

## 6. 交流の記録（Interaction Capture）

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-140 | `POST /api/v1/interactions` で、本人が自己申告するアナログ交流を記録できなければならない。新規は 201、同一内容の再送は 200（`replayed=true`、再書込みなし）。 | | app/api/routes/interactions.py:63-116 | [API][機能] |
| CORE-141 | リクエスト項目: client_request_id(UUID必須), other_person_ids(1〜5件・重複不可) または非推奨 other_person_id、type(アナログ種別)、duration_bucket(SHORT/MEDIUM/LONG 必須)、occurred_at(timezone付き必須)、context_tag(任意)、business_context_ref(任意文字列)。 | other_person_id のみ指定時は1件リストに変換。両方指定時は other_person_ids を優先 | app/models/interactions.py:23-43 | [API] |
| CORE-142 | other_person_id / other_person_ids のどちらも無いリクエストは 422 とする。other_person_ids の重複も 422。 | | app/models/interactions.py:35-43 | [エラー処理] |
| CORE-143 | 記録可能な種別は OFFICE_CHAT, COFFEE, LUNCH, DINNER, COMMUNITY, ACTIVITY, OTHER, MENTORING_SESSION のみ。デジタル種別(TEAMS_CHAT/EMAIL/ONLINE_1ON1/GROUP_MEETING)は拒否する。 | スキーマで 422、サービスでも 400 | app/models/interactions.py:11-20, app/application/interactions.py:22-33, 208-209 | [制約・不変条件] |
| CORE-144 | context_tag は social / business / project のいずれかのみ。 | | app/models/interactions.py:9, 32 | [API][データ] |
| CORE-145 | 作成されるイベントは channel=ANALOG, source=SELF_REPORTED, confidence=1.0, conversation_participant_count=他者数+1, created_by_person_id=本人, created_at=現在時刻、source_system="network-compass-self-report"、external_event_id="{current_person_id}:{client_request_id}"。initiator は設定しない。 | | app/application/interactions.py:20, 125, 158-174 | [機能][データ] |
| CORE-146 | 参加者（本人＋他者）が存在しなければ 404 `PERSON_NOT_FOUND`（"The requested person was not found."）。 | 冪等性判定より先に検査 | app/application/interactions.py:127-137, app/api/routes/interactions.py:101-106 | [エラー処理] |
| CORE-147 | 本人を other に含める自己交流は禁止（InvalidInteractionError→400 `INVALID_INTERACTION`）。 | メッセージ: "The interaction could not be recorded with those details." | app/application/interactions.py:205-207, app/api/routes/interactions.py:95-100 | [エラー処理][制約・不変条件] |
| CORE-148 | 未来の交流（occurred_at > 現在時刻）は 400 とする。 | | app/application/interactions.py:210-211 | [制約・不変条件] |
| CORE-149 | 記録可能期間は現在から30日以内（`MAXIMUM_CAPTURE_AGE = 30日`）。超過は 400。 | | app/application/interactions.py:21, 212-213 | [制約・不変条件] |
| CORE-150 | 本人または相手の入社日（joined_at）より前の交流は 400 とする。 | | app/application/interactions.py:214-220 | [制約・不変条件] |
| CORE-151 | 冪等性: 同一 (本人, client_request_id) の再送で内容（種別・参加者・長さ・時刻等）が一致すれば既存結果を `replayed=true` で返し、不一致なら 409 `IDEMPOTENCY_CONFLICT`（"This interaction request was already used with different details."）。 | 再送時は期間検証をスキップ（30日を超えても再送可能） | app/application/interactions.py:139-150, 222-244 | [機能][エラー処理] |
| CORE-152 | 記録は単一トランザクション内で、イベント追加→相手ごとに全イベントから関係性プロファイルを再導出して upsert、までを行わなければならない。プロファイルが導出できなければ内部エラー。 | 複数相手の場合は相手ごとにペアを更新 | app/application/interactions.py:127-196 | [機能][非機能] |
| CORE-153 | 記録成功後（再送を含む）に `measurement.note_contact(current_person_id)` を呼ぶ。 | IRA計測の接点記録フック | app/api/routes/interactions.py:114 | [機能] |
| CORE-154 | 本人起点の記録のみ許容し、他者になりすました記録をしてはならない（created_by は常に本人）。 | | app/application/interactions.py:158-170 | [制約・不変条件] |

## 7. 人物検索・人物詳細（People）

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-160 | `GET /api/v1/people/search` で人物を検索できる。パラメータ: q(0〜100文字, 既定""), limit(1〜50, 既定20), cursor(最大2048文字), organizationId, communityId, activityId, skillId(UUID)。 | 範囲外は 422 | app/api/routes/people.py:96-125, app/application/people.py:124-140 | [API] |
| CORE-161 | 検索は現在ユーザー自身を結果から除外しなければならない。 | | app/application/people.py:292-294 | [機能] |
| CORE-162 | 絞り込み条件(組織=主所属組織ID一致、コミュニティ=現役所属、活動=閲覧可能な宣言、スキル=宣言済み)はAND結合。 | | app/application/people.py:295-311 | [機能] |
| CORE-163 | キーワード照合は大文字小文字無視（casefold）の部分一致で、対象は display_name, role, location, 所属組織名, 宣言スキル名。q が空なら全件一致。 | | app/application/people.py:313-325 | [機能] |
| CORE-164 | 結果は (display_name casefold, person_id 文字列) の昇順。関係性の強さ・中心性・人気などでランク付けしてはならない。 | | app/application/people.py:327 | [制約・不変条件] |
| CORE-165 | ページングはカーソル方式。next_cursor は結果が limit を超えるときのみ発行し、最後の項目の (名前casefold, id) を含む。 | | app/application/people.py:328-349 | [機能] |
| CORE-166 | カーソルは URL-safe Base64(JSON {afterId, afterName, criteria, version:1}) とし、検索条件（q, 各フィルタ）のSHA-256ダイジェストを含めなければならない。条件が変わった/形式不正/version≠1/UUID不正のカーソルは InvalidSearchCursorError→400 `INVALID_CURSOR`。 | limit はダイジェストに含まれない | app/application/people.py:698-747 | [制約・不変条件][エラー処理] |
| CORE-167 | 検索結果項目は person(identity), connection_type, relationship_state, relationship_label, connection_path(先頭1経路), common_context(各最大3件) を返す。relationship_strength 等の数値指標は返さない。 | | app/application/people.py:659-696, app/models/people.py:59-70 | [API][プライバシー] |
| CORE-168 | connection_type は SELF / DIRECT / TWO_HOP / NONE。DIRECT=自分との間に関係性プロファイルが存在、TWO_HOP=共通のつながり（双方とプロファイルを持つ人）がいる、NONE=いずれもない。TWO_HOP の経路は (自分, 共通者, 相手) で最大3経路（UUID int昇順）。 | | app/application/people.py:401-423 | [機能] |
| CORE-169 | 関係ラベル: NEW「新しいつながり」, CLOSE「親しいつながり」, ACTIVE「最近も続いているつながり」, WEAK「接点の少ないつながり」, DORMANT「久しぶりのつながり」, RECONNECTED「再びつながった関係」, プロファイル無し「まだ直接話したことはありません」, 本人「あなた」。 | | app/application/people.py:188-195, 433-444 | [データ] |
| CORE-170 | `GET /api/v1/people/{personId}` は現在ユーザーから見た人物詳細（person, relationship, timeline, common_context, connection_paths）を返す。本人または対象が存在しなければ 404 `PERSON_NOT_FOUND`（"The requested person was not found."）。 | 存在しない人物と権限が無い人物を区別しない | app/api/routes/people.py:128-159, app/application/people.py:225-268 | [API][エラー処理] |
| CORE-171 | 人物詳細の relationship に last_contact_at, known_since, known_duration_days(=計算時点−初回交流の日数), history_note, is_mentoring を含める。 | | app/application/people.py:445-467 | [機能] |
| CORE-172 | 2名間の2者イベントが1件以下、または data_confidence < 0.45 のとき、history_note「記録されている履歴が限られています」を付与し、データ不足を関係の弱さと断定しない。 | | app/application/people.py:445-455 | [機能][制約・不変条件] |
| CORE-173 | is_mentoring は、2者間に MENTORING_SESSION イベントが1件でもあれば true（詳細APIのみ）。 | | app/application/people.py:239-244 | [機能] |
| CORE-174 | タイムラインは DIRECT の相手にのみ表示し、2者が参加した全交流（文言は種別ごとの固定ラベル）と共通プロジェクト（「{名前}で一緒に活動」）を新しい順(occurred_at, title 降順)に最大12件。プロジェクト文脈は共通プロジェクトに属するイベントのみ付与。 | 本文・内容は含まない | app/application/people.py:614-657 | [機能][プライバシー] |
| CORE-175 | 共通コンテキストは、共通のつながり(最大8, 名前順)、共通の活動・コミュニティ・スキル・プロジェクト(各最大8, 名前順)。 | | app/application/people.py:490-557 | [機能] |
| CORE-176 | 活動の可視性: 本人の宣言は常に可。他者の宣言は PRIVATE 非表示、NETWORK は宣言者が現在ユーザーと関係性プロファイルを持つ場合のみ、ORGANIZATION は同一主所属組織の場合のみ表示。declared_at が基準時刻より未来の宣言は無視。 | 可視性判定はサーバー側 | app/application/people.py:585-612 | [制約・不変条件][プライバシー] |
| CORE-177 | コミュニティは基準時刻時点の現役所属（joined_at ≤ 基準 ≤ left_at もしくは left_at なし）のみ、プロジェクトは参加開始が基準時刻以前のものを共通判定に使う。基準時刻 = 全プロファイルの最大 calculated_at、無ければ現在時刻。 | | app/application/people.py:351-357, 559-583 | [機能] |
| CORE-178 | 他人の人物詳細を表示したとき、閲覧記録（viewer, viewed, 時刻）を別トランザクションで保存しなければならない。本人が自分を見た場合は記録しない。 | | app/api/routes/people.py:150-157 | [機能] |
| CORE-179 | `GET /api/v1/people/me` は本人の identity（person_id, display_name, role, organization{id,name}, location, avatar_url）を返し、無ければ 404 `PERSON_NOT_FOUND`（"Current user not found."）。`GET /api/v1/me` も同内容。 | | app/api/routes/people.py:69-93, app/api/routes/me.py:37-61 | [API] |
| CORE-180 | `GET /api/v1/people/locations` は拠点の重複なし・昇順の一覧（空・None除外）を返す。`/locations` `/me` `/search` は `/{personId}` より先に評価される。 | | app/api/routes/people.py:49-59 | [API] |

## 8. ホームフィード

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-190 | `GET /api/v1/me/home-feed` は network_updates（最大5件）と insight を返す。 | | app/api/routes/home_feed.py:37-73, app/application/home_feed.py:27 | [API] |
| CORE-191 | INTERACTION_RECORDED: 本人が作成（created_by=本人）し、過去14日以内（occurred_at ≥ now−14日）の、相手が1人だけの交流。ラベル「{相手名}さんと交流しました」。 | update_window_days=14 | app/application/home_feed.py:62-81, 143-145 | [機能] |
| CORE-192 | RELATIONSHIP_RECONNECTED: 状態が RECONNECTED で `calculated_at` が過去30日以内。ラベル「{相手名}さんと再びつながりました」。 | | app/application/home_feed.py:24, 83, 97-108 | [機能] |
| CORE-193 | RELATIONSHIP_DORMANT: 状態が DORMANT で最終交流が現在から30日以上90日以内前。ラベル「{相手名}さんとの関係に変化がありました」。 | RECONNECTED と排他 | app/application/home_feed.py:25-26, 84-85, 110-121 | [機能] |
| CORE-194 | 更新は時刻降順で最大5件。 | | app/application/home_feed.py:123-124 | [機能] |
| CORE-195 | insight.text: ACTIVE+CLOSE の人数>0 →「現在、{n}人と活発につながっています」、なければ休眠(DORMANT)>3 →「休眠中のつながりが{n}件あります。RECONNECT 推薦を参考にしてみましょう」、それ以外「ネットワークを記録して、より良い提案を受けましょう」。active_count と dormant_count も返す。 | 自分の集計のみ | app/application/home_feed.py:127-129, 148-155 | [機能] |
| CORE-196 | ホームフィードは本人のプロファイル・イベント（list_profiles_for / list_interaction_events_for）のみから作成しなければならない。 | | app/application/home_feed.py:56-58 | [制約・不変条件][プライバシー] |

## 9. ネットワークギャップ・気づき（Insights）

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-200 | `GET /api/v1/me/network-gaps` は gaps（最大3件）を {gap_type, label, severity} で返す（組織IDや名前は含まない）。 | | app/api/routes/me.py:64-88, app/models/network_gap.py | [API] |
| CORE-201 | ORG_DIVERSITY: 直接つながり（プロファイルを持つ相手）の主組織に含まれず、かつ本人の主組織でもない組織単位を「ギャップ」とする。ラベル「{組織名}とのつながりがない」。件数が3以上なら severity=HIGH、1〜2なら MEDIUM。表示は先頭2組織まで。 | `_MAX_ORG_GAPS=2` | app/domain/network_gap_engine.py:12, 50-78 | [機能] |
| CORE-202 | LOCATION_DIVERSITY: 直接つながりが1人以上あり、本人と拠点が異なる相手の割合が 30% 未満（`< 0.30`）のとき、「海外・他拠点との接点が少ない」(MEDIUM) を追加する。拠点未設定どうしは同一扱い。 | | app/domain/network_gap_engine.py:10, 80-96 | [機能] |
| CORE-203 | ギャップ全体は最大3件（`_MAX_GAPS=3`）。severity は LOW/MEDIUM/HIGH を型として許容。 | | app/domain/network_gap_engine.py:11, 98 | [データ] |
| CORE-204 | `GET /api/v1/me/insights` は本人の記録のみから最大3件の「気づき」と固定の notice を返す。 | MAX_INSIGHTS=3 | app/api/routes/me.py:91-118, app/domain/insights.py:17 | [API] |
| CORE-205 | 気づきの種別は ORG_BRIDGE（ギャップ ORG_DIVERSITY かつ組織ID/名前あり）と SKILL_VISIBILITY。ORG_BRIDGE がギャップ順で先、SKILL_VISIBILITY が後。 | | app/domain/insights.py:51-93 | [機能] |
| CORE-206 | ORG_BRIDGE: insight_id=`org_bridge:{organization_id}`、見出し「{組織名}の人とも、つながりを広げられます」、根拠「あなたが記録したつながりに、この本部の人がまだいないためです。つながりがないことは、あなたの評価とは関係ありません。」、アクション PEOPLE_SEARCH（ラベル「{組織名}のメンバーを探す」、organization_id付き）。 | | app/domain/insights.py:61-75 | [機能] |
| CORE-207 | SKILL_VISIBILITY: 本人が1つ以上スキルを宣言し、全て非公開のとき。insight_id=`skill_visibility`、見出し「スキルを公開すると、教えてほしい人に見つけてもらえます」、アクション SETTINGS_SKILLS（「スキルの公開設定を開く」）。根拠文は公開は本人が決めること・不利益がないこと・いつでも非公開に戻せることを明示する。 | | app/domain/insights.py:77-92 | [機能][プライバシー] |
| CORE-208 | 気づきは本人以外に表示せず、予測・採点・他者比較を行わず、表示した事実も追従の事実も保存してはならない。応答の notice は「気づきは、あなたの記録からだけ作っています。あなた以外には表示されず、評価や配置には使われません。見たことも、記録しません。」。 | HC-R1/R2/R3/R4 | app/domain/insights.py:1-7, 19-22, app/application/insights.py:19-32, app/api/routes/me.py:117 | [制約・不変条件][プライバシー] |

## 10. 個人ネットワーク投影（Graph Projection）

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-220 | `GET /api/v1/me/network` は本人を中心とした個人ネットワーク投影（nodes, edges, clusters, meta）を返す。None値は応答から省略。 | projection_version="graph-projection-v0.1.0", lens="RELATIONSHIP_RELEVANCE" | app/api/routes/network.py:41-57, app/domain/network_projection.py:28, 34 | [API] |
| CORE-221 | 投影は1名の focal ノード（hop=0, relevance=1.0）、直接つながり（hop=1）、2ホップの「潜在」ノード（hop=2, teaser）で構成する。 | | app/domain/network_projection.py:540-561, projections.py:60-123 | [データ] |
| CORE-222 | 初期表示の上限: 直接つながり最大24（`default_one_hop_limit`）、2ホップ最大12（`default_teaser_limit`）、拡張1回あたり最大8、ソフト上限60（超過で `soft_limit_exceeded=true`）、ハード上限80ノード。 | ハード上限超過のプロジェクションは構築不可 | app/domain/network_projection.py:31-70, app/domain/projections.py:248-249 | [データ][制約・不変条件] |
| CORE-223 | 直接ノードの関連度 relevance = 0.28×current_activation + 0.24×historical_depth + 0.15×relationship_strength + 0.10×data_confidence + 0.08×recency + 0.15×状態メモリ効用（丸め6桁, 0〜1）。recency = exp(−最終交流からの日数/max(期待間隔, 30))。 | これは表示順選択専用で、人物の評価ではない | app/domain/network_projection.py:347-362 | [機能] |
| CORE-224 | 状態メモリ効用: DORMANT 1.0, RECONNECTED 0.95, NEW 0.75, ACTIVE 0.72, CLOSE 0.68, WEAK 0.62（休眠や再会を想起しやすく提示）。 | | app/domain/network_projection.py:89-96 | [データ] |
| CORE-225 | 直接ノード選択は多様性重視: 状態ごと（DORMANT, RECONNECTED, CLOSE, ACTIVE, WEAK, NEW の順）に最良1名、次に組織クラスタごとに最良1名、残りは `0.72×relevance + 0.16/(1+同状態選択数) + 0.12/(1+同クラスタ選択数)` の最大を逐次選択。最終出力は relevance 降順・id昇順。 | | app/domain/network_projection.py:364-425 | [機能] |
| CORE-226 | 2ホップ候補は、最短距離2の人物のうち、経路の中間者（gateway）が表示中の直接ノードであるもの。経路は最大3本。 | | app/domain/network_projection.py:427-487 | [機能] |
| CORE-227 | 2ホップ relevance = 0.90×最良経路の accessibility + 0.10×クラスタ新規性(表示中に無い組織なら1)。accessibility = 0.58×経路品質 + 0.42×gateway関連度（拡張時の選択元 gateway は +0.12、上限1.0）。経路品質 = 0.44×活性 + 0.31×深さ + 0.15×強さ + 0.10×確信度。 | | app/domain/network_projection.py:457-476 | [機能] |
| CORE-228 | 2ホップ選択は `0.78×relevance + 0.13/(1+同クラスタ数) + 0.09/(1+同gateway数)` の最大を逐次選択し、出力は relevance 降順・id昇順。 | | app/domain/network_projection.py:489-518 | [機能] |
| CORE-229 | 直接エッジ（focal→hop1）は相対的な視覚属性を持つ: width = strength≥0.64 THICK / ≥0.35 MEDIUM / それ以外 THIN、opacity = activation≥0.60 HIGH / ≥0.25 MEDIUM / それ以外 LOW、style = DORMANT なら DASHED それ以外 SOLID。relationship_state, relationship_strength, current_activation を持つ。 | focal本人にのみ返る本人の関係値 | app/domain/network_projection.py:713-747, projections.py:140-158 | [機能][データ] |
| CORE-230 | 潜在経路エッジ（mutual→hop2）は第三者間の関係であり、関係性の状態・強さ・活性度を含めてはならない。表現は MUTED 幅・MUTED 不透明度・DOTTED で固定。 | 第三者の関係性スコアを露出しない | app/domain/projections.py:159-174, network_projection.py:749-758 | [制約・不変条件][プライバシー] |
| CORE-231 | 2ホップノードは relationship_state を持たず is_potential=true、少なくとも1本の最短経路（長さ3: focal, 中間者, 対象）と、経路中間者と一致する mutual_connection_ids を持たなければならない。hop=0/1 ノードは経路情報を持たない。 | | app/domain/projections.py:100-122 | [制約・不変条件] |
| CORE-232 | 整合性: 全ノード一意・focal ちょうど1・meta の件数一致・エッジ両端は表示ノード・直接エッジは focal→hop1 のみで hop1 全員に1本ずつ・潜在エッジは経路と完全一致・クラスタ件数一致・クラスタ参照先存在。 | | app/domain/projections.py:231-311 | [制約・不変条件] |
| CORE-233 | メタ: hops は2ホップノードがあれば2、無ければ1。visible_node_count = 1 + one_hop + two_hop。total_network_size = focalから2ホップ以内の人数(focal除く)。 | | app/domain/projections.py:177-220, network_projection.py:659-668, 772-777 | [データ] |
| CORE-234 | クラスタは主所属組織単位（id=`organization:{UUID}`、無所属は `organization:unassigned` で表示名 "Unassigned"、未知は "Unknown organization"）。メンバー数は表示ノードに一致。 | | app/domain/network_projection.py:625-649, 760-770 | [データ] |
| CORE-235 | `POST /api/v1/me/network/expand`（selected_person_id 必須, expanded_from_person_ids ≤80件・重複不可・selected を含まない）は、現在の投影を再構築した上で履歴順に拡張を適用して返す。 | 状態をサーバーに保持しない | app/api/routes/network.py:60-87, app/models/network.py:112-122, app/application/network_projection.py:78-103 | [API][機能] |
| CORE-236 | 拡張は、選択人物が既に表示中であることが必要で、その隣接者のうち未表示かつ focal から距離1〜2の人物を、残容量 min(8, 80−現ノード数) の範囲で追加する（直接→2ホップの順）。選択済みは expanded_from_person_ids に追記。既に展開済みなら変更しない。容量0・候補0なら meta のみ更新。 | | app/domain/network_projection.py:175-268 | [機能] |
| CORE-237 | 拡張で不正（選択人物が未表示・focal 不在 等）なら 400 `INVALID_NETWORK_EXPANSION`（"The requested network expansion is not available."）。 | | app/api/routes/network.py:81-86, network_projection.py:189-193 | [エラー処理] |
| CORE-238 | 他人を focal とする拡張はできない（`PermissionError`）。 | | app/application/network_projection.py:61-69 | [制約・不変条件] |
| CORE-239 | 投影の生成時刻は、指定がなければ全プロファイルの最大 calculated_at、無ければ現在時刻。投影は正準JSON（キーソート・camelCase・UTC "Z"・直接エッジ指標必須）にシリアライズできる。 | | app/application/network_projection.py:105-114, app/application/projection_serialization.py:12-99 | [機能][非機能] |
| CORE-240 | スキーマ側の境界: hop 0〜2、relevance 0〜1、visible_node_count 1〜80、one_hop/two_hop 0〜79、cluster member_count>0、strength/activation 0〜1。 | | app/models/network.py:19-122 | [API] |
| CORE-241 | 投影は、中心性・関係数・影響力・役職でのランキングを目的としない。選択は関係性の「想起しやすさ」と多様性による。 | AGENTS.md の不変条件 | app/domain/network_projection.py:89-105, 347-362 | [制約・不変条件] |

## 11. Network Ramp（新入社員向け）

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-250 | `GET /api/v1/me/network-ramp` は、新卒(GRADUATE)・中途(EXPERIENCED)の両方を対象とし、入社から365日未満の人にのみ `eligible=true` を返さなければならない。それ以外・人物不在は `eligible=false`（phase/label/insight=null, recommendations=[]）で、エラーにはしない。 | HireType.OTHER は対象外 | app/application/network_ramp.py:77-97, app/domain/ramp_engine.py:47-61 | [機能] |
| CORE-251 | 新卒のフェーズ: 入社<30日=BELONG、<90日かつ ACTIVE+CLOSE 数<5=LEARN_CONNECT、≥180日かつ ≥5=ACTIVATE、それ以外=EXPAND。 | | app/domain/ramp_engine.py:106-114 | [機能] |
| CORE-252 | 中途のフェーズ: <30日=LAND_CONNECT、<90日=EXPAND、≥90日かつ ACTIVE+CLOSE 数≥3=ACTIVATE、それ以外=EXPAND。 | | app/domain/ramp_engine.py:116-124 | [機能] |
| CORE-253 | フェーズラベル: BELONG「所属フェーズ」, LEARN_CONNECT「学び・つながりフェーズ」, EXPAND「拡張フェーズ」, ACTIVATE「活性化フェーズ」, LAND_CONNECT「定着・つながりフェーズ」。各フェーズに固定の行動提案文(insight)を返す。 | | app/domain/ramp_engine.py:18-32 | [データ] |
| CORE-254 | 候補は本人を除き、既に意味のある関係（ACTIVE, CLOSE, WEAK, DORMANT, RECONNECTED）を持つ人を除外する。NEW の相手は候補に残る。 | | app/application/network_ramp.py:20-28, 99-106 | [機能] |
| CORE-255 | 候補スコア: 同一主所属組織 +3(ORG_PROXIMITY)、共通コミュニティ1つにつき +2(COMMON_COMMUNITY)、ACTIVE+CLOSE のつながり数が5以上の人 +1(MUTUAL_CONNECTION)。スコア降順で上位3名（スコア0も含む）。 | 共通コミュニティは left_at を考慮せず全所属を使用 | app/domain/ramp_engine.py:35-36, 66-104, app/application/network_ramp.py:108-114 | [機能] |
| CORE-256 | 応答の推薦は person{person_id, display_name, role, avatar_url}, type="RAMP", reason_codes, score(整数) を持つ。 | | app/models/network_ramp.py, app/api/routes/network_ramp.py:52-70 | [API] |
| CORE-257 | 参照日付は `date.today()`、入社日は joined_at のUTC日付。 | | app/application/network_ramp.py:83, ramp_engine.py:56 | [データ] |

## 12. ネットワーク健全性（Network Health）

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-260 | `GET /api/v1/me/network-health` は、本人を含むペアのプロファイルのみから集計して返さなければならない（本人専用、管理者・マネージャ向け集計を提供しない）。 | HC-R1/HC-R4 | app/api/routes/network_health.py:34-92 | [API][プライバシー][制約・不変条件] |
| CORE-261 | total_connections=本人のプロファイル数。active_count=ACTIVE+CLOSE+RECONNECTED。close_count=CLOSE。dormant_count=DORMANT。weak_tie_count=WEAK。active_ratio=active_count/total（total=0なら0.0）。 | home-feed/ramp の「active」は ACTIVE+CLOSE のみで定義が異なる | app/api/routes/network_health.py:47-61 | [機能] |
| CORE-262 | reconnect_due_count = 最終交流が現在から60日超前のつながり数（状態不問）。renewal_count = 状態が RECONNECTED かつ calculated_at が90日未満前の数。 | | app/api/routes/network_health.py:31, 63-74 | [機能] |
| CORE-263 | avg_relationship_strength / avg_reciprocity / avg_channel_diversity は本人のつながりの平均（0件は0.0）。比率・平均は小数第3位に丸める。 | | app/api/routes/network_health.py:76-91 | [機能] |

## 13. 行動成果（Value Ledger）

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-270 | `GET /api/v1/me/action-outcomes` は、本人が過去 14〜90日前に CONTACTED フィードバックを付けた相手（重複排除）のうち、現在の関係が ACTIVE/CLOSE/RECONNECTED になっている数を返す。 | window_days=90 固定 | app/api/routes/action_outcomes.py:24-80 | [API][機能] |
| CORE-271 | 応答は contacted_count, deepened_count, window_days(=90), deepened_ratio(=deepened/contacted を小数第3位に丸め、contacted=0 なら 0.0)。 | | app/models/action_outcomes.py, action_outcomes.py:58-80 | [API] |
| CORE-272 | 連絡先IDは本人のみに属し、他者へ公開してはならない。 | HC-R1 | app/api/routes/action_outcomes.py:1-2, 49-56 | [制約・不変条件][プライバシー] |

## 14. ビジネスネットワーキング候補

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-280 | `GET /api/v1/me/business-networking-candidates?skill_id=<UUID>` は指定スキルを宣言している本人以外の人物を direct / intro / nurture の3階層に分類して返す。 | skill_id は必須（無ければ 422） | app/api/routes/business_networking.py:44-214 | [API] |
| CORE-281 | スキルが存在しなければ 404 `SKILL_NOT_FOUND`（"The requested skill was not found."）。該当者がいなければ skill_name のみ・全階層空で返す。 | | app/api/routes/business_networking.py:59-66, 82-83 | [エラー処理] |
| CORE-282 | 分類: 強さ≥0.5 → direct（「すでに信頼関係があります。直接声をかけてみましょう。」）。強さ 0.4〜0.5 → 「共通のつながり」あれば intro、無ければ nurture。強さ<0.4 の直接関係 → nurture。プロファイル無し → 共通のつながりあれば intro、無ければ nurture（「直接のつながりはまだありませんが、スキルが合致しています。接点を作るところから始めましょう。」）。 | | app/api/routes/business_networking.py:39-40, 136-203 | [機能] |
| CORE-283 | 「共通のつながり」= 本人と強さ≥0.5 かつ 候補と強さ≥0.4 の中間者が存在すること。intro の理由文は「共通のつながりを通じて紹介してもらえる可能性があります。」。nurture(浅い関係)は「まだ浅い関係ですが、今から接点を増やしておくと将来の協力関係が生まれやすくなります。」。 | | app/api/routes/business_networking.py:149-170, 182-195 | [機能] |
| CORE-284 | 各階層は宣言スキル数の降順、最大5件（`_MAX_PER_TIER`）。応答には tier と reason_text を含め、relationship_strength 数値は含めない。 | | app/api/routes/business_networking.py:41, 205-213, app/models/business_networking.py | [機能][プライバシー] |

## 15. スキル（宣言・公開・Scout）

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-290 | `GET /api/v1/skills` は全スキル {skill_id, name} の一覧を返す（認証必須）。 | | app/api/routes/skills.py | [API] |
| CORE-291 | `GET /api/v1/me/skills` は本人の宣言スキル（skill_id, name, declared_at, is_public）のみ返す。 | | app/api/routes/me.py:121-143 | [API] |
| CORE-292 | `POST /api/v1/me/skills`（skill_id）はスキル宣言を追加し 201 で返す。宣言は常に非公開（is_public=false）で始まる。既に宣言済みなら重複を作らない（冪等）。未知のスキルは 404 `SKILL_NOT_FOUND`（"Skill not found."）。 | | app/api/routes/me.py:146-169, repositories.py:401-412 | [API][プライバシー] |
| CORE-293 | `PATCH /api/v1/me/skills/{skill_id}`（is_public）で、本人のスキル公開(Layer B opt-in)を切替できる。未知のスキルは 404 `SKILL_NOT_FOUND`。 | 公開は本人の明示的選択のみ | app/api/routes/me.py:172-196 | [API][プライバシー] |
| CORE-294 | `DELETE /api/v1/me/skills/{skill_id}` は本人の宣言を削除し 204 を返す（未宣言でもエラーにしない）。 | | app/api/routes/me.py:199-211 | [API] |
| CORE-295 | `GET /api/v1/scout/search?skillId=` は、指定スキルを「公開」にした人物のみを返し、各人物について公開スキルのみ(public_skills)を含めなければならない。非公開スキルを返してはならない。未知のスキルは 404 `SKILL_NOT_FOUND`。 | skillId はエイリアス（camelCase） | app/api/routes/scout.py:16-75 | [API][制約・不変条件][プライバシー] |

## 16. プロフィール閲覧・協働成果

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-300 | `GET /api/v1/me/profile-views` は、自分のプロフィールを過去30日（`window_days`）に閲覧した人を、閲覧者ごとの最新閲覧時刻の降順で最大50件返す。本人にのみ表示。 | | app/api/routes/me.py:214-256, repositories.py:954-1014 | [API][プライバシー] |
| CORE-301 | 閲覧記録は、同一の (閲覧者, 閲覧先) について1時間（3600秒）に1回までに抑制し、自己閲覧は記録しない。 | `_VIEW_THROTTLE_SECONDS=3600` | app/infrastructure/persistence/repositories.py:953-988 | [機能] |
| CORE-302 | `POST /api/v1/me/collaboration-outcomes` は協働成果イベントを記録し、201 で {event_id, recorded_at} を返す。 | | app/api/routes/me.py:259-298 | [API] |
| CORE-303 | 要求: event_type ∈ {TEAM_SUGGESTION_ACCEPTED, CONTACT_INITIATED}（正規表現で検証）、team_member_ids 1〜10件、context_skill_ids 1〜8件、preferred_location 任意、team_id 任意(最大32文字)。 | 不正な event_type は 422（400 `INVALID_EVENT_TYPE` は到達不能に近い） | app/models/project_compatibility.py:22-27, app/api/routes/me.py:270-277 | [API] |
| CORE-304 | 協働成果は本人(actor)・チームメンバーID・文脈スキルID・希望拠点・チームID・時刻を保存する。 | | app/api/routes/me.py:279-293, repositories.py:920-950 | [データ] |

## 17. 永続化オーケストレーション・デモ用リセット

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-310 | 関係性の再構築は、`calculated_at` 以前の全イベントから参加者の全ペアを求め、ペアごとの社会的文脈（共通コミュニティ・活動・プロジェクト・同一組織）を使って導出し、全プロファイルを置換(replace_all)しなければならない。 | | app/application/persistence.py:39-74 | [機能] |
| CORE-311 | デモリセットは、プロファイル全削除→ファクト全置換→再構築の順で行い、dataset_version, seed, calculated_at, model_version, ソース別件数(キー昇順), プロファイル数を返す。 | | app/application/persistence.py:87-116 | [機能] |
| CORE-312 | プロファイルのリポジトリは list_all / list_profiles_for(person) / upsert / replace_all / clear_all / count を提供する。 | | app/application/*.py の Protocol 群 | [データ] |
| CORE-313 | スケーリング制約: ファクトの読み取りは全行ロード方式で、新規リポジトリメソッド追加時は SQL 側での絞り込みを検討しなければならない。 | AGENTS.md（〜500人規模前提） | AGENTS.md:15-27, 各 application の list_all 利用 | [非機能] |

## 18. ID連携管理（Identity link admin, ADR-016/DR-06c）

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-320 | 連携計画は純粋関数で作る。DB・出力を持たず、IdPの `sub` は保存・表示・メッセージに含めてはならない。保持するのは pseudonymize(key, issuer, subject) の結果のみ。問題は「行番号とコード」だけで報告し、データを引用しない。 | | app/application/identity_link_admin.py:1-6, 87 | [制約・不変条件][プライバシー] |
| CORE-321 | 入力CSVのヘッダは `subject`, `person_id` と完全一致（順不同）。違反は `bad_header`、CSV構文エラーは `bad_csv`。 | | app/application/identity_link_admin.py:20, 53-62 | [データ] |
| CORE-322 | 1ファイル最大 10,000 行（ROW_LIMIT）。超過は `too_many_rows` で打ち切り。列数不一致は `bad_row`。 | | app/application/identity_link_admin.py:16, 70-75 | [制約・不変条件] |
| CORE-323 | subject は空不可(`empty_subject`)、256文字超不可(`subject_too_long`)、前後空白・制御文字(<32,127)不可(`bad_subject`)。person_id は `^[A-Za-z0-9_.:@\-]{1,64}$`（違反は `bad_person_id`）。operator も同書式。 | | app/application/identity_link_admin.py:17-19, 42-50, 79-80 | [制約・不変条件] |
| CORE-324 | 適用計画: 未知の person は `unknown_person`、同一subject重複は `duplicate_subject`、同一person重複は `duplicate_person`、最終状態で1人に複数ログインが紐づく場合は `person_already_linked`（1人1ログイン）、既存と異なるperson紐づけは allow_change=false のとき `change_not_allowed`。 | add/change/unchanged を分類。problemがあれば ok=false | app/application/identity_link_admin.py:108-157 | [機能][制約・不変条件] |
| CORE-325 | 失効計画: person_id 指定（書式不正は `bad_person_id`）またはsubject指定で対象actorを抽出し、該当なしを not_found として数える。結果の remove はソート済み。 | | app/application/identity_link_admin.py:160-186 | [機能] |
| CORE-326 | 問題一覧は (行番号なしを最後, 行番号, コード) でソート。 | | app/application/identity_link_admin.py:156 | [非機能] |

## 19. APIスキーマ共通規約（models/）

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-330 | 全API境界モデル(DomainSchema)は、JSONキーを camelCase エイリアス、`extra="forbid"`（未知フィールド拒否）、frozen、`populate_by_name` とする。 | 未知フィールドは 422。内部情報の混入を防ぐ | app/models/domain.py:19-26 | [API][制約・不変条件] |
| CORE-331 | PersonSchema / InteractionEventSchema は生成時にドメイン不変条件を検証する（confidence 0〜1・NaN/inf不可、conversation_participant_count ≥ 2 等）。AwareDatetime 必須。 | | app/models/domain.py:40-117 | [API][制約・不変条件] |
| CORE-332 | 人物応答のデータは identity（person_id, display_name, role, organization, location, avatar_url）に限定し、career_level・external_identifiers・入社日・hire_type を人物詳細/検索応答に含めない。 | | app/models/people.py:15-22 | [プライバシー][API] |
| CORE-333 | 人物詳細の応答に、本人以外へ関係性の数値指標(relationship_strength, current_activation, historical_depth 等)を含めない（状態・ラベルのみ）。 | | app/models/people.py:24-33, 51-70 | [制約・不変条件][プライバシー] |
| CORE-334 | ネットワーク投影応答のみが relationship_strength / current_activation を直接エッジで返し、これは focal 本人の自分の関係に限る。第三者間の潜在経路には含めない。 | | app/models/network.py:55-69, domain/projections.py:159-174 | [制約・不変条件][プライバシー] |
| CORE-335 | ホームフィード・Ramp・推薦・検索・スコープの各応答は関連人物を最小限の識別情報（名前・役職・アバター等）に限定する。 | | app/models/home_feed.py, network_ramp.py, recommendations.py, scout.py | [プライバシー] |
| CORE-336 | HealthResponse.status は常に "ok"。 | | app/models/health.py | [API] |
| CORE-337 | 推薦のフィードバック応答は feedback_id, subject_person_id, feedback_type, occurred_at, replayed(既定false)。 | | app/models/recommendations.py:43-48 | [API] |
| CORE-338 | 気づき応答は items(insight_id, kind, headline, basis, action{kind,label,organization_id}) と notice。 | | app/models/insights.py | [API] |

## 20. ドメイン層の保護的設計（横断）

| ID | 要求 | 値・詳細 | 出典 | タグ |
|---|---|---|---|---|
| CORE-340 | 関係性・推薦・気づき・ホームフィード・ギャップ分析は、個人別採点・他者比較・離職/エンゲージメント予測を出力してはならず、本人の記録の範囲で提示し、不可逆な自動アクションを行ってはならない。 | HC-R1〜R4, AI Design Principles | app/application/recommendations.py:1-6, app/domain/insights.py:1-7 | [制約・不変条件] |
| CORE-341 | 気づき・推薦のうち「つながりがないこと」を本人評価に結びつけず、「評価とは関係ありません」「不利益はありません」の趣旨を文言に含める。 | | app/domain/insights.py:66-69, 83-87 | [制約・不変条件] |
| CORE-342 | ドメイン層（domain/）は純粋な計算で外部状態に依存せず、外部IOは application の Protocol（Reader/Store）越しに行う。 | | app/application/*.py の Protocol | [非機能] |

---

## コードから読み取れない／曖昧な点

1. **本番認証経路**: `resolve_current_person_id` は PRODUCTION 環境で常に 401（CORE-003）。個人向け全エンドポイントが本番で利用できない構造に見えるが、本番の本人解決方式（OIDC→人物紐づけ=identity link）がこの範囲のコードでどう接続されるかは読み取れない（ADR-016/DR-06 の別実装を想定）。
2. **CORS とメソッド不整合**: CORS 許可メソッドは `GET, POST, OPTIONS` のみだが、`PATCH /me/skills/{id}` と `DELETE /me/skills/{id}` が存在する。ブラウザ直接呼び出しではプリフライトで失敗する可能性がある（フロントのプロキシ経由なら問題なし）。意図不明。
3. **スキルの非公開性と検索・推薦**: 人物検索の q/skillId フィルタと共通スキル、推薦の `skill_names`、ビジネスネットワーキング候補（`persons_with_skill` と `skill_names`）は `is_public` を参照せず全宣言スキルを使う。一方 Scout は `is_public=true` のみ。「Layer B opt-in」と「明示宣言のみ使用／可視性を尊重」の関係が不明（意図した仕様か漏れか判断不可）。
4. **Network Ramp の「人気」加点**: 相手の ACTIVE+CLOSE 接続数が5以上で +1（reason_code は MUTUAL_CONNECTION）。AGENTS.md の「関係数でのランキング禁止」との整合は不明。また理由コード名と実際の意味（接続数）が乖離している。
5. **Network Ramp の共通コミュニティ**: 所属期間(left_at)を考慮せず全所属を使用。DISCOVER・検索は現役のみ。差異の意図は不明。
6. **最終交流なしの扱い**: `reconnect_due_count` は状態を問わず最終交流60日超をカウントし、「RECONNECT推薦の対象(DORMANT/WEAKかつ深さ≥0.3)」とは定義が一致しない。「active」の定義も health(ACTIVE+CLOSE+RECONNECTED) と home-feed/ramp/discover(ACTIVE+CLOSE) で異なる。
7. **GET /me/network の focal 不在**: 本人が人物テーブルに無い場合 `build()` が ValueError を投げるが、GET 側では捕捉されず 500 になる（expand 側は 400）。実運用では本人解決で人物が存在するため到達困難。
8. **推薦の件数**: `limit`（既定3）は RECONNECT と DISCOVER それぞれに適用され、合算で最大6件。その後フィードバック抑制で更に減る。API から limit を指定する手段は無い。
9. **ソートの意味**: DISCOVER の historical_depth は常に0のため、統合ソートで DISCOVER は常に RECONNECT より後ろ。「Effect×Confidence」意図に対し DISCOVER の確信度係数(0.55)が実質的に効かない。
10. **PATCH スキル応答の declared_at**: 応答の declared_at は実際の宣言日時ではなく現在時刻。本人が当該スキルを宣言していない場合でも UPDATE は無処理のまま 200 が返る（存在チェックはスキルマスターのみ）。
11. **協働成果の検証**: `INVALID_EVENT_TYPE`(400) ブランチはスキーマの正規表現で事前に弾かれ到達困難。team_member_ids / context_skill_ids の実在確認や本人含有確認は無い。
12. **business_context_ref**: API では長さ制限が無く、DB列は String(200)、context_tag は String(32)。長さ超過時の挙動（DB エラー→500）が仕様として未定義。また business_context_ref の用途（業務上の参照）と HC-R3（評価遮断）の関係は設計文書に依存。
13. **Scout の自己表示**: Scout 検索は本人を除外しないため、本人が公開スキルを持てば結果に自分が含まれる。意図不明。
14. **プロファイル閲覧通知**: 他人の人物詳細表示で「誰が見たか」が相手に見える機能（profile-views）は、閲覧者の同意・オプトアウト手段がコード上に無い。プライバシー要件との整合は不明。
15. **パス名の二重**: `GET /people/me` と `GET /me` が同内容で重複している（互換性のためか不明）。
16. **ホームフィードの時刻**: RELATIONSHIP_RECONNECTED は `calculated_at` を発生時刻に使うため、再計算のたびに「最近再会」として再表示されうる（再構築で全プロファイルの calculated_at が更新される場合）。
17. **NEW の候補性**: DISCOVER は NEW を候補に含めるが、RECONNECT は含めない。NEW の相手を DISCOVER に出し続けるのが意図通りかは不明。
18. **行番号**: 本書の行番号は目安であり、実コードで ±数行ずれる可能性がある。
