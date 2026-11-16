# Product Principles v0.1

## Person first

The default canvas represents people and human relationships. Context nodes must not overwhelm the graph.

## Human relationships, not scoring

Do not expose relationship or network numbers as a game, ranking, or proxy for employee value. Node size must never encode seniority.

## Social memory before enterprise optimization

The first user value is remembering and reaching people. Knowledge sharing, collaboration, staffing, and business outcomes are downstream effects.

## Network equity

Do not make people with existing strong networks even more advantaged by default. New joiners and people entering new environments need deliberate accessible paths into the network.

## Explainability

The system must be able to explain why a relationship state or recommendation exists using known evidence/reason codes.

## Gentle language

Prefer "久しぶりのつながり" to deterioration language. Do not shame users for small, concentrated, or quiet networks.

## User agency

Users can correct relationship interpretation and control declared social/activity context. AI may draft communication later, but the user decides and sends.

## Privacy by architecture

Individual graph visibility is personal. Aggregate organizational analytics, if added, must not become a back door to individual monitoring.

## AI-assisted features — Hard Constraints

These constraints are binding for all AI-assisted features, recommendations, and insights.
Full specification and implementation rules: `docs/product/ai-design-principles.md`.

### HC-R1: 関係性採点拒否
Relationship strength scores are private to the focal user. They must never be used for employee evaluation, performance review, staffing, or visible to managers or HR systems.

### HC-R2: 個人不利益予測拒否
Do not derive, display, or export predictions of negative individual outcomes (disengagement, attrition, underperformance) from relationship graph data.

### HC-R3: 評価遮断
Interaction records and coaching data captured in Network Compass must not flow into HR evaluation pipelines, performance management, or any system that affects employment decisions.

### HC-R4: 個人/組織境界
Individual relationship graphs must not be aggregated or made available for organizational surveillance. An individual's graph is not an organizational performance signal.

### Team Design (TSTE) Hard Constraints — HC-T1〜T7

Binding for the Team Design module (`app/tste/`, ADR-011). HC-R1〜R4 remain in force and are not relaxed.
Source requirement: `docs/product/tste-requirements-v1.md`.

| Code | Rule |
|---|---|
| HC-T1 総合人物スコア禁止 | `overall_person_score`、性格適性スコア、成功確率、人物間ランキングを出さない。Role ごとの充足・不足・Evidence・支援策、および案ごとの目的別指標を並列表示する。人物の優劣を示す星・順位を付けない。 |
| HC-T2 関係データ遮断 | TSTE は RelationshipProfile / relationship_strength / InteractionEvent / NetworkHealth / Recommendation / Graph projection を読まない。Expert・Mentor 候補は本人申告の `SupportOffer` のみ。 |
| HC-T3 保護属性・推定禁止 | 年齢・性別・国籍・民族、健康・家庭事情、相談記録、チャット／通話／活動ログからの性格・感情・勤勉性推定を、スキーマ・API・ETL・プロンプトに含めない。 |
| HC-T4 Hard制約は相殺しない | 未確認 Evidence は「適格」でも「不適格」でもなく「確認待ち」。Hard 違反は他の高スコアで相殺しない。承認が必要な条件は `requires_approval` として別管理し、承認前は実行不可／承認待ち。 |
| HC-T5 人間決裁・Shadow Mode | 人事・Staffing への書き込み経路と「配置確定」操作を作らない。AI 出力は案。Override の理由と差分を保存する。 |
| HC-T6 同意と公開範囲 | Will / Career / Stretch / 働き方は本人が目的別に公開したものだけを使う。非公開を不利益評価しない（`NO_CONSENTED_PREFERENCE` では中立案）。Expert の支援は承諾後に初めて確定工数に数える。 |
| HC-T7 再現性・監査 | 入力 Snapshot・ルール／探索版・seed を保存し、実行・閲覧・Override・決裁を監査ログに残す。 |

### AI agency boundary
The AI surfaces options; the user decides and acts. No feature may take irreversible action — send message, schedule meeting, share data — without explicit user confirmation for each occurrence.
