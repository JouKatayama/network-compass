# ADR-011: Team Design module (TSTE) as an isolated bounded context

**Status:** Accepted（2026-11-09 ユーザー承認）
**Date:** 2026-11-09
**Supersedes (部分):** `docs/product/social-business-integration.md` §2・§4 の「relationship_strength を案件スコアの30%に使う」規則 / HC-001 のスコアリング / HC-007 team-suggestions
**Source requirement:** `docs/product/tste-requirements-v1.md`（TSTE-REQ-001 v1.0・未承認の要件仮説）

## Context

提案中の Talent Scenario & Team Design Engine（TSTE）を Network Compass 本体の機能として統合する。TSTE は Role 要件・Skill Evidence・Capacity・本人公開の希望から、Hard 制約を満たす複数のチーム編成シナリオ（Delivery / Balanced / Growth / Opportunity / Resilience）を比較可能にし、人間が決める意思決定支援である。

これは現行の不変条件と衝突する。

- `AGENTS.md` は Network Compass を「staffing 製品ではない」と定義している。
- HC-R1 は relationship_strength を staffing に使うことを明示的に禁じている。**現行の `/project`（HC-001）は relationship_strength×0.3 を含む人物スコアで候補を並べており、HC-R1 に既に抵触している。**
- TSTE 要件は「Network を相性採点に使わない」「総合人物スコアを出さない」と定めており、`social-business-integration.md` の30%規則と真逆である。

## Decision

1. **統合する。ただし隔離する。** TSTE はモジュラーモノリス（ADR-003）内の独立した bounded context として追加する。
   - Backend: `services/api/app/tste/`（`domain` / `application` / `api` を内包）
   - Frontend: `apps/web/app/tste/`、`apps/web/features/tste/`
2. **関係データの遮断（HC-T2）。** TSTE 配下のコードは `RelationshipProfile`、`relationship_strength`、`InteractionEvent`、`NetworkHealthProfile`、Recommendation、Graph projection を import / 参照してはならない。import 境界をテストで強制する（TSTE-001 の受け入れ条件）。
3. **Network 由来の入力は「本人が申告した支援可能性」のみ。** TSTE が使う Expert / Mentor 候補は、本人が明示的に登録した `SupportOffer`（領域・上限工数・公開範囲・有効期限）だけとする。知り合いの多さ、関係の強さ、2-hop 到達性からは導出しない。紹介・支援は相手の承諾（`acceptance_status`）が取れるまで確定工数に数えない。
4. **新しい Hard Constraints（HC-T1〜T7）を追加する。** 内容は `docs/product/product-principles.md` に記載する。HC-R1〜R4 は維持し、緩和しない。
5. **Shadow Mode（読み取り専用）。** TSTE から人事・Staffing システムへの書き込み経路を作らない。MVP1 に「配置確定」ボタンを設けない。承認フローは既存の正式 Staffing プロセスへ人間が持ち出す。
6. **プロダクト定義の改訂。** 「staffing 製品ではない」を次のように改める。
   > Network Compass の関係グラフ機能は、人物評価・配置判断・監視に使わない。チーム設計支援（TSTE）は隔離された別モジュールとして、Role・Evidence・本人申告情報のみから、複数案を人間が比較するための材料を提示する。AI は配置を確定しない。
7. **既存 `/project` の置き換え。** HC-001（ProjectCompatibilityEngine）と HC-007（team-suggestions）の関係強度スコアリングを廃止する。`/project` は TSTE の Project & Role Studio / Team Scenario Studio へ移行する。
   - 廃止対象: `POST /api/v1/me/project-compatibility`、`GET /api/v1/me/team-suggestions`
   - 維持: `/connect`（HC-009）は本人自身が自分の関係グラフを見て「誰に声をかけるか」を考える個人ビューであり、人事・配置判断に使われない。HC-R1 の範囲内として維持する。
8. **データ区分（TSTE 要件 §4.1）を実装規約とする。**
   - A 職務関連（Role 要件、Evidence、Capacity）→ 目的別アクセス
   - B 本人公開（Will、Career、Stretch、働き方）→ 本人が目的別に公開・撤回。非公開で不利益を与えない
   - C 保護属性（年齢・性別・国籍等）→ TSTE のスキーマ・API・計算に含めない
   - D 取得しない情報（面談記録、健康・家庭、チャット／通話からの推定）→ 入力・保存・プロンプトのいずれにも含めない
9. **MVP0 は100%架空データ。** 実データ投入は HR / Privacy / Legal / Security / データオーナー承認後（TSTE 要件 §14 Deployment Gate）。
10. **Skill マスタ。** 既存 `PersonSkill` とは別に `CapabilityEvidence`（level / provenance / verified_by / valid_until / allowed_purposes）を持つ。5軸スキルマスタ（503件）は設計用草案であり、Skill ID マッピングは外部化する。

## Consequences

- 既存の関係維持・発見・Ramp 機能は変更しない。
- `social-business-integration.md` §2 の「RelationshipStrength がスコアの30%」と §4 の「チーム探しで再マッチング（関係強度スコアに反映）」は無効化される。社交と業務を同じ InteractionEvent 基盤で扱う方針自体は維持し、人物スコアへの反映だけを外す。
- `docs/screens/project.md`、HC-001、HC-007 は Deprecated とし、置き換え先を明記する。
- Network Equity（強いネットワークを持つ人を有利にしない）が構造的に保証される。TSTE は関係データを一切読まないため。
- OR-Tools は導入しない（ADR-012）。
- TSTE 要件書自体が「未承認・要件仮説」であり、OQ-01〜10（既存 Staffing 機能との重複、RACI、法的根拠など）が未決である。本 ADR は設計上の受け皿を決めるもので、実データ運用の承認ではない。

## Reconsider when

- Network Compass 本体の関係グラフと TSTE を接続したい要望が出た場合（HC-R1/R4 を再審議する別 ADR が必要）。
- Controlled Pilot（MVP2）へ進む場合（SSO・権限・監査の ADR を別途起こす）。
