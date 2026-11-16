# NC-030 — RECONNECT推薦: 「X日ぶり」タイミングシグナル表示 v0.1

**ステータス:** SPEC  
**優先度:** High（Phase 2 初回スライス）  
**種別:** Feature / Phase 2 — Relationship Intelligence (Why Now)  
**作成日:** 2026-08-12  
**関連画面/機能:** ホーム画面 RECONNECT推薦カード

---

## 背景・目的

Phase 2 の問い「**なぜ今？**」に答える。  
現在の RECONNECT推薦には `reason_text`（例：「しばらく交流が途絶えています」）があるが、具体的な経過日数が表示されない。  
`lastContactAt` は既に API レスポンスに含まれるため、フロントエンドで計算して「**90日ぶり**」のような具体的タイミングシグナルを表示する。

---

## スコープ

### 変更内容

#### フロントエンドのみ（バックエンド変更なし）

**home-screen.tsx** (`apps/web/features/home/home-screen.tsx`)  
- `ReconnectCard` コンポーネントを修正
- `rec.lastContactAt` から経過日数を計算し「**X日ぶり**」バッジを表示
  - 0–29日: 表示なし（まだ最近）
  - 30–89日: `"約Xヶ月ぶり"`
  - 90–364日: `"約X日ぶり"` または `"約Xヶ月ぶり"`
  - 365日以上: `"約X年ぶり"`
  - `lastContactAt` が null: `"接点の記録なし"`
- バッジのスタイル: ピル型、dormancy感を出す色（アンバー / ミュート系）

**CSS** (`apps/web/app/globals.css`)
- `.rec-timing-badge` を追加

### 対象外

- バックエンドAPIスキーマ変更（`lastContactAt` は既存フィールド）
- DISCOVER推薦へのタイミングシグナル追加（別チケット）
- urgency レベルに基づいた推薦順序変更

---

## 受け入れ条件

- [ ] RECONNECT推薦カードに経過日数バッジが表示される（例: 「90日ぶり」「約1年ぶり」）
- [ ] `lastContactAt` が null のカードには「接点の記録なし」と表示される
- [ ] 直近30日以内の場合はバッジが表示されない
- [ ] バッジがカード内に自然にレイアウトされている（推薦理由テキストの下、またはメタ行）
- [ ] `tsc --noEmit` PASS、既存Vitestテスト PASS

---

## 変更対象ファイル

| ファイル | 変更種別 |
|---|---|
| `apps/web/features/home/home-screen.tsx` | 修正（ReconnectCard にタイミングバッジ追加） |
| `apps/web/app/globals.css` | 修正（`.rec-timing-badge` 追加） |

---

## 参照仕様

- `docs/product/future-vision-human-compatibility-engine.md` — Phase 2: 「なぜ今？」
- `docs/domain/recommendation-model.md` — RECONNECT推薦モデル
- 既存API: `RecommendationSchema.lastContactAt`

---

## 備考・リスク

- 計算はフロントエンド完結（UTC → 現在時刻との差分）。SSR/CSR でのタイムゾーン差は許容範囲内。
- NC-024 で推薦理由テキストは已に動的化済み。このチケットはそれと直交する。
- バッジの閾値（30日、90日、365日）は将来 `expected_cadence_days` を使って個別化できるが、v0.1 は固定値で十分。
