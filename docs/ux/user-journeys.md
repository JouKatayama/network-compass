# User Journeys v0.1

## A. Existing employee — Remember/Reconnect

Home/Network -> notice a dormant familiar person -> Person Detail -> remember timeline/shared context -> contact/meet -> interaction updates relationship -> graph changes.

## B. Discover through the network

My Network -> inspect an area/2-hop teaser -> select potential person -> see mutual path/common context -> prefer introduction when available -> new relationship may form later.

## C. New Joiner Network Ramp

Join -> lightweight onboarding/networking preference -> nearby accessible relationships -> broader community/expertise/cross-unit paths -> personalized network -> Network Ready when support/reach is sufficient.

Graduate and experienced hires receive different initial priors but use the same product foundation.

## D. Analog-to-digital memory

Attend coffee/lunch/community/activity -> later quick confirmation/log -> InteractionEvent -> relationship model refresh -> months later Social Memory makes the person/context retrievable.

## E. Business Opportunity through Relationship（ビジネス機会創出）

詳細設計: [social-business-integration.md](../product/social-business-integration.md)

**ゴール:** 「この案件を取りたい / このスキル領域で案件を作りたい」ときに、誰に声をかけるかを関係グラフから見つけ、接点を作って記録し、将来の案件スコアに反映させる。

```
目標設定（狙う業種・スキル・案件規模）
  ↓
「誰に声をかけるか」を探す
  ├─ 直接アプローチ可能（関係が強い + 業務関連あり）
  ├─ 紹介経由でアプローチ可能（2-hop + 業務関連あり）
  └─ 今から育てておくべき（関係は薄いがポテンシャル高い）
  ↓
Person Detail で関係履歴・共有コンテキストを確認
  ↓
接点を作る（コーヒー / 社内イベントで声をかける / 紹介依頼）
  ↓
接点を記録（「業務相談」「社外イベント」などの文脈タグ付き）
  ↓
RelationshipProfile が更新される
  ↓
RECONNECT推薦・チーム探しスコアの両方に自動反映される
  ↓
「ゴルフで仲良くなった → 案件で声をかける」が自然に起きる
```

**このジャーニーの特徴:**
- 「今すぐ案件に使う」ではなく「3〜6ヶ月先を見越した関係投資」を含む
- Journey D（アナログ接点記録）と組み合わさって機能する
- Journey A（再接続）のビジネス文脈版

## F. Staffing（プロジェクトアサイン）

**ゴール:** プロジェクト開始時に最適なアサイン候補を見つけ、チームを組む。

```
必要スキルと拠点を設定
  ↓
候補者リスト（スコア・理由付き）
  ↓
最大3名を比較（比較パネル）
  ↓
チーム自動提案（バランス型 / スキル網羅 / チームワーク重視）
  ↓
「このチームで進める」を選択 → CollaborationOutcomeEvent 記録
  ↓
将来の推薦品質改善に活用
```

**Journey E との違い:** Staffing は「今すぐアサインする人を探す」。Opportunity Networking は「将来の機会に向けて関係を育てる」。同じ関係グラフを使うが、時間軸とゴールが異なる。

## Hero journey for Vertical Slice 001

P001 opens `/network` -> notices/selects P018 -> sees "久しぶりのつながり" and shared-project timeline -> expands P018 -> discovers P067 as a reachable 2-hop potential person.
