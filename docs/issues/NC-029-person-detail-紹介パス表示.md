# NC-029 — Person Detail: 「誰が紹介できる？」紹介パス表示 v0.1

**ステータス:** SPEC  
**優先度:** High（Phase 2 初回スライス）  
**種別:** Feature / Phase 2 — Relationship Intelligence  
**作成日:** 2026-08-12  
**関連画面/機能:** Person Detail Drawer, Person Full Page (`/people/[personId]`)

---

## 背景・目的

Phase 2 の核心問い「**誰が紹介できる？**」に答える最初のステップ。  
現在の Person Detail には `connectionPaths`（UUIDチェーン）と `commonContext.mutualConnections` が既にAPIレスポンスとして存在するが、UIに "紹介者" として明示されていない。  
既存データのみを使い、フロントエンド追加のみで Phase 2 体験の入口を作る。

---

## スコープ

### 変更内容

#### フロントエンドのみ（バックエンド変更なし）

**Person Detail Drawer** (`apps/web/features/network/person-detail-drawer.tsx`)  
- 概要タブ（overview）の「つながりの経路」セクションを **「紹介パス」** として再設計
- `connectionType === "TWO_HOP"` の場合のみ表示
- `connectionPaths[0]` の中間ノード（`personNameById` で名前解決）を  
  「**○○さんを通じてつながれます**」として表示
- 「○○さんに紹介を依頼する」ボタンを追加（v0.1 は `disabled` + ツールチップ「近日対応予定」）

**Person Full Page** (`apps/web/app/people/[personId]/page.tsx`)
- 同様に「紹介パス」セクションを追加
- `connectionPaths[0]` の中間ノード UUIDを名前解決するため、`commonContext.mutualConnections` を利用
  （mutualConnections に一致する personId があれば displayName を使う。なければ「共通のつながり」と表示）

**CSS** (`apps/web/app/globals.css`)
- `.intro-path-section`, `.intro-path-card`, `.intro-path-btn` を追加

### 対象外

- 実際の紹介依頼送信機能（メッセージ送信、通知）
- バックエンドAPI変更
- 複数パスの表示（`connectionPaths[0]` 最短パスのみ）

---

## 受け入れ条件

- [ ] 2-hop（`connectionType === "TWO_HOP"`）のPersonを選択したとき、Drawerの概要タブに「紹介パス」セクションが表示される
- [ ] 中間ノードの名前が「○○さんを通じてつながれます」として表示される（名前解決できない場合は「共通のつながり」）
- [ ] 「○○さんに紹介を依頼する」ボタンが表示されるが、クリックしても何も起きない（disabled または未実装ツールチップ）
- [ ] 1-hop（直接つながり）の場合はこのセクションが表示されない
- [ ] Person Full Page でも同様の紹介パスが表示される
- [ ] `tsc --noEmit` PASS、既存Vitestテスト PASS

---

## 変更対象ファイル

| ファイル | 変更種別 |
|---|---|
| `apps/web/features/network/person-detail-drawer.tsx` | 修正（概要タブに紹介パスセクション追加） |
| `apps/web/app/people/[personId]/page.tsx` | 修正（紹介パスセクション追加） |
| `apps/web/app/globals.css` | 修正（紹介パス用スタイル追加） |

---

## 参照仕様

- `docs/product/future-vision-human-compatibility-engine.md` — Phase 2: 「誰が紹介できる？」
- `docs/ux/person-detail.md` — Person Detail UX 仕様
- 既存API: `PersonDetailSchema.connectionPaths`, `CommonContextSchema.mutualConnections`

---

## 備考・リスク

- `personNameById` は Drawer 側にすでに存在する（props として渡される `ReadonlyMap<string, string>`）。Full Page 側では同等のマップが不要なため `mutualConnections` から名前を引く。
- `connectionPaths` は `tuple[UUID, ...][]` で、エンドポイント（自分・相手）を含む可能性があるため、先頭・末尾を除いた中間ノードを取り出す。
- v0.1 は「依頼ボタンの存在」が重要。実際の送信は NC-03x で別途実装。
