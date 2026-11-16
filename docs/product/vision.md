# Product Vision v0.3

## Definition

Network Compass is a **Personal Network Platform** that visualizes an employee's internal network as a second social memory, helps relationships remain active and discoverable, and reduces network gaps created by tenure, organizational structure, or chance.

Its three product roles are:

- **Social Memory** — remember who is in the network, how the relationship formed, and shared context.
- **Network Navigator** — understand reachable people and natural paths to them.
- **Network Equalizer** — reduce network disadvantage for people entering a new environment, including graduate and experienced hires.

## Core problem

The organization often has the right people, knowledge, and relationships, but individuals cannot see or recall them. This is the **Invisible Network Problem**.

Opportunity gaps can arise from capability gaps **and** network gaps. The product must help capable people convert experience and intent into access without requiring an existing privileged network.

## Core user loop

`See -> Notice -> Remember/Discover -> Understand -> Act -> Connect -> Learn`

The product should create the feeling: **"自分の社内Networkってこうなっていたのか"**, then make a natural human action possible.

## Two networking contexts, one relationship graph

Network Compass supports two distinct networking intents through the same relationship infrastructure:

- **関係維持（Relationship Maintenance）** — 誰と話せていないか、誰を思い出すべきかを助ける。RECONNECT/DISCOVER推薦、My Network グラフがこれを担う。
- **機会創出（Opportunity Activation）** — この案件/目標に向けて誰に声をかけるべきかを助ける。チーム探し、ビジネスネットワーキングフローがこれを担う。

**この2つは分離されたツールではない。** 社交的な接点（ゴルフ・会食・社内イベント）が `InteractionEvent` として記録されれば、自動的に関係強度に反映され、将来の案件スコアや推薦に乗ってくる。「ゴルフで仲良くなった人と後に仕事をする」という自然な流れを、このツール上でも再現することが目標。

詳細: [social-business-integration.md](social-business-integration.md)

## What it is not

It is not primarily a staffing system, a sales CRM, an employee-monitoring system, an influence leaderboard, or a social-media feed. The relationship graph is never used for staffing decisions or person evaluation. Team-composition decision support is provided only by the isolated Team Design module (TSTE, ADR-011), which does not read relationship data — see `tste-requirements-v1.md`. It is also not a tool that separates "social networking" from "business networking" — the two are inseparable and draw from the same relationship graph.
