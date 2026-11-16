# Home Screen — UX Specification

Home exists to create a reason to open Network Compass, not to become an analytics dashboard.

## Purpose

Surface 3–5 actionable, evidence-backed reasons to reach out to someone today. Every card must answer "なぜ今この人なのか" in one glance.

## Content order

1. Network Ramp recommendations (new joiners only, highest priority)
2. RECONNECT — people to reconnect with (dormant relationships)
3. DISCOVER — new connections worth making
4. INVESTMENT — relationships worth nurturing
5. Network updates (recent activity)
6. Network insight (active vs. dormant counts)
7. Suggested actions

## Personalization by user type

- New joiners: ramp-oriented wording, e.g. `今週、知っておくと良さそうな人`
- Established employees: reconnect-oriented, e.g. `今週、思い出してほしい人`
- Hire type affects initial emphasis; it never permanently locks the experience.

## Recommendation card rules

**Every card must:**
- Show at least one evidence statement (わかっていること). Reason codes must map to human-readable text.
- Never show a recommendation score or numeric strength value to the user.
- Provide a 軽い (light) action option — e.g., "グラフで確認" — before any heavier option.

**Cards must not:**
- Show copy like「つながる価値があります」with no supporting evidence.
- Expose `relationship_strength` as a number.
- Shame the user for a small, quiet, or concentrated network.

**If no high-quality recommendation exists:** show none rather than manufacturing three weak suggestions.

## Known / Unknown framing

Recommendation cards follow a Known / Unknown / Unknowable pattern:

| Section | RECONNECT | DISCOVER | INVESTMENT |
|---|---|---|---|
| わかっていること | 以前の接点・最終接触日 | 共通コミュニティ / スキル / 2ホップ | 共通スキル |
| まだわかっていないこと | 今も連絡を歓迎しているか | 接点を求めているか | 将来のコラボの可能性 |
| 表示ルール | evidence badge mandatory | "まだ接点はありません" disclosure | skill chips as evidence |

The UI shows "わかっていること" prominently. The "まだわかっていないこと" is shown subtly (small text, not alarming) when confidence is lower (DISCOVER, INVESTMENT).

## Reversible action ladder

When offering action suggestions, present options in weight order. Do not lead with heavy actions.

```
軽い → 中 → 重
グラフで確認　メッセージ　1on1
```

**Rules:**
- Always show at least one 軽い option (e.g., navigate to person in graph).
- Medium/heavy options are shown as suggestions, not primary CTAs.
- After the user records a contact event (CONTACTED feedback), medium options can be promoted.
- Never show「会議を設定する」as the only or first action.

## RECONNECT card spec

Content order within card:
1. Avatar + name + role/org
2. Evidence: reason text labeled "根拠：" or via timing badge
3. Depth badge if `historicalDepth >= 0.7`
4. Timing badge (接点の記録なし / 約○ヶ月ぶり / 約○年ぶり)
5. Skill match chips (if active project context available)
6. **Action ladder** (新規): 軽い = "グラフで確認" link, 中 = "メッセージを送る" hint
7. Outcome row: 連絡済み / 後で / ×

## DISCOVER card spec

Content order within card:
1. Avatar + name + role/org
2. Evidence: reason text prefixed "共通点："
3. Uncertainty disclosure: "まだ接点はありません。気軽に見てみましょう。"
4. Action: "グラフで確認 →" (light, navigates to /network?focus=id)

## INVESTMENT card spec

Content order within card:
1. Avatar + name + role
2. Skill chips (evidence basis)
3. Uncertainty disclosure: "関係はまだ浅い段階です"
4. Reason text
5. Action: "プロフィールを見る →"

## Network Health language

Avoid: "スコア", "低い", "減少", "悪化"
Use: "状況", "アクティブなつながり", "休眠中のつながり", "変化"

Network Health is a multi-dimensional situation, not a single score. The home screen may show an insight card with active/dormant counts but must not show a numeric health score or a percentage.

## Out of scope for this screen

- Raw numeric relationship strength
- Centrality rankings
- Recommendations that require ML inference (v0.1 is rule-based only)
- Any action that executes without user confirmation (send message, schedule meeting)
