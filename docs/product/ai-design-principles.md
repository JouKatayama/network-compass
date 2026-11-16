# AI Design Principles — Network Compass

These four principles govern every AI-assisted feature, recommendation, and insight in Network Compass.
They are derived from the "Decision Intelligence OS" philosophy (Growth Compass V17) and are **binding on all implementation**.

---

## 原則 1: AIは選択肢を提示するだけ。決めるのは人間。

**AI presents options. Humans decide.**

AI surfaces candidates, contextual reasons, and suggestions. The user always makes the final decision about whether and how to act. The system must never take action on behalf of the user — it can suggest sending a message, but the user composes and sends it.

**Binding implementation rules:**
- Every recommendation card must offer the user at least two paths (including "skip this" / × ).
- No single-click-sends-message flows, single-click-schedules-meeting, or any irreversible auto-action.
- Action buttons must say "〜してみる" / "〜を見る" — invitations, not commands.
- Present a *reversible action ladder* (軽い → 中 → 重) so users can choose the appropriate weight for their relationship state.

---

## 原則 2: 個人を評価・予測しない。

**Do not evaluate or predict individuals.**

Network Compass calculates relationship states and recommends reconnection, but it must not:

| What is prohibited | Hard constraint reference |
|---|---|
| Score, rank, or rate a person's value as an employee or colleague | HC-R1: 関係性採点拒否 |
| Predict that a person will become disengaged, underperform, or leave | HC-R2: 個人不利益予測拒否 |
| Feed relationship data into HR evaluation, staffing, or performance management | HC-R3: 評価遮断 |
| Aggregate individual graphs for organizational surveillance | HC-R4: 個人/組織境界 |

**Binding implementation rules:**
- Relationship strength is shown only to the focal user whose graph it is.
- Relationship scores must never be exported, aggregated by manager, or made visible to HR systems.
- Graph data must not flow into any pipeline that affects employment decisions.
- The product may surface "久しぶりのつながり" but must never say "このつながりは弱体化しています" in a way that shames or judges.

---

## 原則 3: 不確実性を正直に示す。

**Show uncertainty honestly.**

Every recommendation includes at least one piece of evidence (わかっていること). Where confidence is incomplete, acknowledge what is uncertain (まだわかっていないこと) rather than omitting it. Do not present algorithmic suggestions as facts.

**Binding implementation rules:**
- Every recommendation card must display at least one reason code or reason text — no "おすすめ" without evidence.
- Copy like「つながる価値があります」with no supporting evidence is prohibited.
- Use「○○という共通点があります」or「以前、○回接点がありました」instead.
- DISCOVER recommendations (no prior relationship) must include a disclosure that this is a new connection suggestion, not a confirmed relationship.
- RECONNECT recommendations should show timing evidence (e.g., "約6ヶ月ぶり") to anchor confidence.

---

## 原則 4: 軽いアクションを先に示す。

**Reversible actions first.**

When suggesting the user take action, present lighter options before heavier ones. Do not default to the heaviest action. Users who feel pressured by heavy-first UX disengage.

**Action weight scale:**
| Weight | Examples |
|---|---|
| 軽い | グラフで確認する, プロフィールを見る, 共通点をチェックする |
| 中 | 短いメッセージを送る, Teamsでリアクションする |
| 重 | 1on1を設定する, 紹介をお願いする |

**Binding implementation rules:**
- Where action suggestions appear, show at least one 軽い option *before* any 重 option.
- Never show「会議を設定する」as the only or first action choice.
- Users who have taken no previous action should see only 軽い options by default.
- After the user records a contact event, medium/heavy options can be surfaced as the next step.

---

## Relationship to product principles

These AI principles extend `docs/product/product-principles.md`. In case of conflict, these principles are more specific and take precedence for AI-assisted features.

## Hard constraints summary (HC-R1 through HC-R4)

| Code | Rule | Implementation implication |
|---|---|---|
| HC-R1 | 関係性採点拒否 | relationship_strength is private to focal user; never expose in admin views |
| HC-R2 | 個人不利益予測拒否 | no "attrition risk" or "disengagement score" derivable from graph |
| HC-R3 | 評価遮断 | captured interaction data must not flow to HR/eval pipelines |
| HC-R4 | 個人/組織境界 | individual graph ≠ org performance signal; no manager-visible aggregation |

### Team Design module (HC-T1 through HC-T7)

TSTE (ADR-011) is a separate bounded context. Its constraints are defined in `docs/product/product-principles.md` ("Team Design (TSTE) Hard Constraints"). In summary: no overall person score (HC-T1), no relationship data (HC-T2), no protected attributes or inference (HC-T3), hard constraints never offset and unknown ≠ unqualified (HC-T4), human decision and shadow mode (HC-T5), consent and acceptance (HC-T6), reproducibility and audit (HC-T7).
