# Network Compass — Future Vision: Human Compatibility Engine

**Status:** Future Product Direction / Context Only  
**Audience:** Product Owner, Claude Code, future engineering contributors  
**Implementation status:** **DO NOT IMPLEMENT unless an explicit issue/ADR authorizes it**  
**Update (2026-11-09):** Team-composition decision support is now authorized only as the isolated TSTE module (ADR-011, `tste-requirements-v1.md`). TSTE does not use relationship data; the "compatibility from relationship graph" ideas in this document remain unauthorized.  
**Recommended repository path:** `docs/product/future-vision-human-compatibility-engine.md`

---

## 1. この文書の目的

この文書は、現在の Network Compass MVP の先にある長期プロダクト構想を Claude Code が理解できるように残すためのものです。

現在の Network Compass は、以下を中核とします。

- 個人を中心とした社内ネットワークの可視化
- 過去のつながりを思い出す Social Memory
- Dormant Tie の再接続
- 2-hop を利用した新しい人の発見
- 新卒・中途など新規入社者の Network Ramp
- Digital / Analog の InteractionEvent を使った Relationship Intelligence

将来的には、単なる「ネットワーク促進」から一段上げて、

> **誰とつながると、その状況で互いの可能性が最も大きくなるか**

を支援する **Human Compatibility Engine** へ発展させる。

ただし、この文書は将来の方向性を定義するためのものであり、現時点の実装指示ではない。

---

## 2. 長期 North Star

長期的に解きたい問いは、

> 誰を知っているか？

ではなく、

> **この目的・状況に対して、誰と組む／つながるのが最適か？**

である。

対象 Context の例:

- プロジェクト協業
- Staffing
- Mentor / Mentee
- Expert Discovery
- Career Opportunity
- Business Development
- Co-founder / Business Partner
- Friendship
- Romantic / Long-term Partner

ただし、最初に企業内で狙うべき次の Hero Use Case は、

> **Project / Team Compatibility**

とする。

友情・恋愛は別領域の研究／別プロダクト候補であり、現行 Network Compass MVP に混在させない。

---

## 3. Product Evolution

```text
Phase 1
NETWORK COMPASS

誰を知っている？
誰と最近話した？
誰との関係が薄れている？
誰の先に誰がいる？

        ↓

Phase 2
RELATIONSHIP INTELLIGENCE

今、誰に連絡すべき？
誰に紹介してもらうとよい？
どの Dormant Tie を再接続すべき？

        ↓

Phase 3
HUMAN COMPATIBILITY ENGINE

誰と働くと成果が出やすい？
誰が自分の強みを補完する？
相手も自分と働くメリットがある？

        ↓

Phase 4
TEAM / OPPORTUNITY OPTIMIZATION

この Project / Goal に対して、
どの人の組み合わせが最も良いか？
```

---

## 4. Compatibility は絶対値ではなく Contextual

以下のような一意の絶対スコアは避ける。

```text
Person A × Person B = 93% compatible
```

Compatibility は必ず Context を持つ。

```text
Compatibility(Person A, Person B, Context)
```

同じ2人でも、

```text
Coffee / Networking        High
AI Research                High
Manager / Member           Medium
Sales Proposal             Medium
Co-founder                 Low
```

のように状況で変わり得る。

したがって、

> **Compatibility is contextual.**

を原則とする。

---

## 5. 将来の4層アーキテクチャ

### Layer 1 — Relationship Data Layer

Source of Truth / Fact に近い情報。

```text
Person
InteractionEvent
Organization
Community
Activity
Skill
Experience
Project History
Goals
Preferences
User Feedback
```

### Layer 2 — Relationship Intelligence Layer

現行 Network Compass が主に作る領域。

```text
Relationship Strength
Current Activation
Historical Depth
Dormancy
Reciprocity
Mutual Connections
Reachability
Relationship State
Network Reach
```

### Layer 3 — Compatibility Layer

将来の Contextual Prediction。

候補 Feature:

```text
Skill Fit
Experience Fit
Goal Fit
Professional Interest Fit
Working Style Fit
Communication Fit
Execution Style Fit
Leadership Fit
Risk Preference Fit
Complementarity
Past Collaboration Quality
Relationship Strength
Network Accessibility
Career Aspiration Fit
Availability
Context-specific Relevance
```

これらは候補であり、現時点で Canonical Schema に追加してはならない。

### Layer 4 — Action Layer

```text
Message
Coffee
Lunch
Introduction
Mentoring
Join Project
Form Team
Community Invite
Collaborate
```

最終価値は Score の閲覧ではなく、意味ある行動が生まれること。

---

## 6. 最優先の将来ユースケース: Project / Team Compatibility

Network Compass の次に狙う Enterprise Use Case は、

> **「このプロジェクト、一緒にやるなら誰？」**

とする。

Project を Context として表現する。

例:

```text
Project:
AI Native Local Government Transformation

Needs:
- Generative AI
- Public Sector
- Data / Engineering
- Change Management
- Delivery Leadership

Constraints:
- Availability
- Location / Timezone
- Career Level Mix
- Required Skills

Team Preference:
- Complementary Strengths
- Past Collaboration
- Communication Compatibility
- Mutual Interest
```

将来は、

```text
Project
   ↓
Candidate People
   ↓
Why this person fits
   ↓
Mutual Interest / Availability
   ↓
Suggested Collaborators
```

という体験へつなげる。

---

## 7. Mutual Fit を原則にする

従来型 Staffing:

```text
Project → Person
```

将来の Network Compass:

```text
Project Need
+
Person A's Goal / Preference
+
Person B's Goal / Preference
+
Pair / Team Compatibility
+
Context
```

確認するべき問いは両方。

- Project 側がその人を必要としているか
- 本人もその Project / Team を望み、Benefit があるか

これを **Mutual Fit** と呼ぶ。

人を単なる Resource として配置するのではなく、

> **人・仕事・目標・関係性のより良い組み合わせ**

を探す。

---

## 8. Future Compatibility Dimensions

候補 Feature:

### Professional

- Skill Fit
- Experience Fit
- Industry Fit
- Role Fit
- Availability

### Human Collaboration

- Communication Style
- Execution Style
- Leadership Preference
- Decision-making Style
- Feedback / Conflict Style
- Collaboration History

### Complementarity

- Strength Complementarity
- Knowledge Diversity
- Network Diversity
- Role Complementarity

### Individual Motivation

- Career Aspiration
- Learning Goal
- Topic Interest
- Preferred Work Style
- Desired Role

### Relationship Context

- Relationship Strength
- Past Collaboration
- Reciprocity
- Trust Evidence
- Network Accessibility

**注意:** この文書に書いてあるだけで Schema に追加しない。  
Privacy / Outcome / Product Decision / Explicit Issue が揃ってから実装する。

---

## 9. Team Compatibility

将来的には Pair Matching から Team Formation へ進む。

```text
TeamCompatibility(
    [Person A, Person B, Person C, ...],
    Project Context
)
```

Team Evaluation の候補:

- Skill Coverage
- Role Coverage
- Complementary Expertise
- Collaboration Compatibility
- Network Diversity
- Historical Team Performance
- Communication Balance
- Leadership Coverage
- Individual Motivation
- Workload / Availability

注意:

> High-score の個人を並べれば Best Team になるとは限らない。

また、過去の類似チームばかり推薦して Homogeneous Team を再生産しないこと。

---

## 10. Outcome を学習 Label にする

Compatibility は Similarity だけでは判断しない。

将来利用できる企業内 Outcome 例:

```text
Project Joined
Project Completed
Delivery Outcome
Stakeholder Outcome
User Satisfaction
Team Satisfaction
Re-collaboration Preference
Voluntary Continued Collaboration
Knowledge Sharing
Network Expansion
Career Development Outcome
```

重要原則:

> **Similarity != Compatibility**

区別する。

- similarity
- accessibility
- complementarity
- observed successful collaboration

---

## 11. 現在の Relationship Data は将来の戦略資産

現在蓄積／構造化する情報:

```text
誰と接点を持ったか
どのような接点だったか
いつ接点があったか
関係がどう変化したか
誰が再接続したか
誰が誰を紹介したか
誰と再び働きたいと感じたか
```

これは将来の Contextual Compatibility の基盤になり得る。

したがって現在の MVP でも以下を保全する。

- InteractionEvent history
- relationship modelVersion
- recommendation exposure / feedback
- user correction
- shared context
- timestamp
- explicitly available outcome event

Derived Model を変更しても Raw Fact を破壊しない。

---

## 12. 現在の Product Value は独立して成立させる

将来の Compatibility Engine がなくても Network Compass は価値を持つ必要がある。

現在の価値:

> **社内 Relationship を第二の記憶として可視化し、Remember / Reconnect / Discover / Introduce を支援する Personal Relationship Intelligence Layer**

Compatibility 構想のためだけの Data Collection Tool にしてはいけない。

---

## 13. Friendship / Romantic Compatibility は別フェーズ

### Friendship

将来の研究テーマ例:

> 長く相互支援できる親友候補は誰か？

候補 Signal:

- Shared Values
- Communication Rhythm
- Reciprocity
- Psychological Safety
- Mutual Support
- Life Stage
- Repeated Shared Experiences
- Conflict Recovery
- Availability

### Romantic / Long-term Partner

将来の研究テーマ例:

> 長期的に互いの満足度を高められる関係は何か？

候補 Outcome:

- Relationship Satisfaction
- Trust
- Communication Quality
- Shared Life Goals
- Financial Compatibility
- Parenting Compatibility
- Conflict Recovery
- Long-term Continuity

重要:

**Romantic Compatibility を現在の Network Compass 内に実装してはいけない。**

将来的にも、

- Separate Brand
- Separate Data
- Separate Consent
- Separate Governance
- Separate Model
- Separate Safety Policy

が必要になり得る。

---

## 14. Privacy / Ethics Principles

### No Deterministic Human Judgment

避ける:

```text
「あなたとこの人は客観的に93%相性が良い」
```

推奨:

```text
「このプロジェクトでは、補完スキルと過去の協働実績から
相性が良い候補と考えられます」
```

### Explainability

推薦理由を説明可能にする。

例:

- Complementary Expertise
- Successful Past Collaboration
- Shared Project Interest
- Mutual Availability
- Common Professional Context

### User Control

User が可能であること:

- inferred context の訂正
- preference の非公開
- recommendation の拒否
- recommendation preference の変更
- 何の Data が使われているかの理解

### Sensitive Attributes

Sensitive Personal Attribute を予測に使う場合は別途明示的な Governance / Approval が必要。

性能が上がるからという理由だけで利用してはならない。

### Missing Data

```text
Missing Data != Low Compatibility
Missing Data != Low Capability
Missing Data != Low Value
```

正しくは:

```text
Not Enough Information
```

---

## 15. Network Equity を将来も維持する

Compatibility Engine は既存の人脈優位を強化してはいけない。

悪い Feedback Loop:

```text
既に機会が多い人
→ より多く推薦される
→ さらに機会が増える
```

将来の Recommendation では以下も考慮する。

- New Joiner
- Overlooked Talent
- Weak Tie
- Cross-cluster Candidate
- High Capability / Low Internal Network Capital
- Internal Transfer
- Returning Employee
- Cross-region Employee

重要な問い:

> **Network が弱いだけで埋もれている高ポテンシャル人材を発見できるか？**

---

## 16. 推奨 Roadmap

### Phase 1 — Current MVP

```text
Personal Network Graph
Social Memory
Reconnect
Discover
2-hop Navigation
Analog Interaction Capture
New Joiner Network Ramp
```

Primary KPI:

```text
Incremental Relationship Activation
```

### Phase 2 — Relationship Intelligence

```text
Who should I talk to?
Why now?
Who can introduce me?
Which dormant ties are valuable?
Which network gaps matter?
```

### Phase 3 — Project / Team Compatibility MVP

```text
Project Context
        ↓
Candidate People
        ↓
Explainable Fit
        ↓
Mutual Interest / Availability
        ↓
Suggested Collaborators
```

最初は deterministic / interpretable scoring を優先。

### Phase 4 — Team Formation

```text
Suggested Team A
Suggested Team B
Suggested Team C
```

各 Team について:

- Coverage
- Complementarity
- Collaboration History
- Risk
- Missing Role

を説明する。

### Phase 5 — Outcome Learning

Outcome Data が十分蓄積してから検討:

- Learning to Rank
- Pairwise Model
- Team Optimization
- Causal Evaluation
- Graph ML

Explainable Baseline を意味ある KPI で超える場合のみ複雑化する。

### Phase 6 — Separate Compatibility Domains

候補:

- Mentor Fit
- Business Partner Fit
- Co-founder Fit
- Friendship Fit
- Romantic Fit

Enterprise Model の単純横展開は禁止。

---

## 17. Current Architecture への含意

Claude Code は現在の Architecture を将来拡張可能に保つ。

### Fact と Derived を分離

```text
Facts
  ↓
Relationship Models
  ↓
Future Compatibility Models
```

Compatibility Score を Fact として保存しない。

### Context を明示する

将来概念:

```text
getCompatibility(personA, personB, context)
```

現時点でこの API を作る必要はない。

### Model Versioning

将来:

```text
relationship-0.x
recommendation-0.x
compatibility-0.x
```

を独立して version 管理できる設計を保つ。

### Interaction History を保存

Relationship Strength が変わっても Raw Interaction を上書きしない。

### Business Logic は Frontend に置かない

Compatibility / Ranking / Team Formation は Backend / Domain の責務。

### Premature Schema Expansion を禁止

以下を現在の Person Entity 等へ勝手に追加しない。

```text
personalityType
communicationStyle
leadershipStyle
romanticPreference
friendshipScore
compatibilityScore
```

Explicit Issue が承認されてから追加する。

---

## 18. Claude Code Directive

この文書は **Future Context** であり、Current Scope ではない。

### DO

- 長期 Architecture の理解に使う
- Future Contextual Matching を阻害する設計を避ける
- Source Data / Derived Data を分離する
- modelVersion を維持する
- Person × Person × Context に拡張できる設計を保つ
- Future Issue 作成時にこの文書を参照する

### DO NOT

- Compatibility Score を今実装する
- 「相性XX%」UIを追加する
- Project Matching を Explicit Issue なしで追加する
- Personality を推定する
- Romantic / Friendship Feature を追加する
- Sensitive Attribute を追加する
- ML / LLM Ranking を勝手に導入する
- Current MVP Scope を変更する
- Speculative Table を作る

実装 Issue とこの文書が衝突した場合は、勝手に Scope を広げず Conflict を報告する。

---

## 19. Future Issue の切り方

悪い例:

```text
Build Human Compatibility Engine
```

良い例:

```text
HC-001 Define ProjectContext domain model
HC-002 Define CompatibilityFeature taxonomy
HC-003 Implement deterministic Project Candidate scoring
HC-004 Add explanation breakdown
HC-005 Add candidate comparison UI
HC-006 Add mutual-preference input
HC-007 Define collaboration outcome events
HC-008 Evaluate baseline recommendation quality
HC-009 Prototype team-level compatibility
```

Compatibility Feature の Issue には最低限以下を含める。

```text
Goal
Context
Inputs
Outputs
Explainability
Privacy Constraints
Acceptance Criteria
Non-goals
Evaluation Metric
```

---

## 20. Future Success Metrics

避ける:

```text
Number of Matches Shown
Number of Compatibility Scores Viewed
```

Enterprise Team Matching で重視する候補:

```text
Time to Suitable Collaborator
Time to Team Formation
Recommendation-to-Collaboration Rate
Mutual Acceptance Rate
Project Participation
Re-collaboration Rate
Team Satisfaction
Project Outcome
Opportunity Access Equity
```

Current Network Compass:

```text
Incremental Relationship Activation
Dormant Tie Reactivation
New Joiner Network Readiness
Meaningful Contact
```

---

## 21. Long-term Product Vision

現在:

> **Network Compass helps people understand and activate the relationships around them.**

将来:

> **Help people discover which relationships, collaborators, and combinations of people are most likely to unlock each other's potential in a specific context.**

概念的な進化:

```text
SOCIAL MEMORY
誰を知っている？

        ↓

RELATIONSHIP INTELLIGENCE
誰とつながるべき？

        ↓

CONTEXTUAL COMPATIBILITY
この状況では誰が合う？

        ↓

MUTUAL MATCHING
誰と誰が組むと双方にBenefitがある？

        ↓

HUMAN POTENTIAL OPTIMIZATION
どの人の組み合わせが最も大きな成果と成長を生む？
```

最終原則:

> **人を交換可能な Resource として最適化するのではなく、
> 人同士が価値を生み出せる条件を最適化する。**

---

## 22. Repository 内での優先順位

この文書は以下を override しない。

- `AGENTS.md`
- Current MVP Scope
- Accepted ADR
- Current API Contract
- Active GitHub Issue Acceptance Criteria

実装時の優先順位:

```text
Explicit Current GitHub Issue
        ↓
AGENTS.md
        ↓
Accepted ADR / Current Technical Specification
        ↓
Current MVP Product Specification
        ↓
This Future Vision Document
```

Current Issue が Future Feature を明示的に除外している場合は Current Issue を優先する。

---

**End of document**
