# TSTE-004 — Team Scenario Studio UI（比較画面）と Project & Role Studio

**ステータス:** ✅ DONE（2026-11-09）※Role Card の登録・編集と取り込みは後続チケットへ
**優先度:** High
**作成日:** 2026-11-09
**依存:** TSTE-001〜003（API は本 issue で公開）
**関連:** FR-039, 040 / 要件 §7.1, §7.2, §7.3 / AT-02 / 画面 02・05

---

## 背景・目的

PL が3案（将来5案）を横並びで比較し、理由・不足・Trade-off を確認できる中核画面。既存 `/project` の置き換え先。

## 画面設計

### ワイヤーフレーム（デスクトップ、`/tste/scenarios`）

```
┌ AppRail ┬──────────────────────────────────────────────────────────────┐
│         │ 福祉PoV案件（架空） 2026-11-16〜2027-01-31   データ時点: 11/09  │
│         │ 優先目的: [Delivery][Balanced][Growth]   必須条件: 12件 ✓      │
│         ├─────────────┬──────────────────────────────┬─────────────────┤
│         │ Network     │ [S1 Delivery][S2 Balanced]   │ Trade-off       │
│         │ (支援関係)   │ [S3 Growth]  [+S4][+S5 準備中]│ 品質  ●●●○      │
│         │  Role ─ Expert│ ┌ チーム構成表 ───────────┐ │ コスト ●●○○     │
│         │  (承諾待ち:破線)│ │Role | 担当 | Evidence  │ │ 育成  ●○○○      │
│         │             │ │顧客調整| A  | L4 ✓       │ │ 負荷  ●●●○      │
│         │ ※ 関係の強さ │ │QA   | C  | 確認待ち(灰) │ │ 協働  ●●○○      │
│         │  人気は表示  │ └────────────────────────┘ │ ── 前提・根拠 ── │
│         │  しない      │ Role Coverage / 工数 / 拠点 │ 未確認: 2件      │
│         │             │ 採用理由 / 見送り理由        │ 探索: 全列挙 3s  │
│         ├─────────────┴──────────────────────────────┴─────────────────┤
│         │ [この案を比較] [条件変更] [再計算] [保留] [レビュー依頼] [Decision Logへ] │
└─────────┴──────────────────────────────────────────────────────────────┘
```
※「配置確定」ボタンは設けない（HC-T5）。

### 画面要素・ルール

| 要素 | 内容 |
|---|---|
| シナリオタブ | 有効な案のみ表示。重複構成は統合し「S1/S2 は同一構成」と注記。生成不可の目的は理由コード＋救済策を表示 |
| チーム構成表 | Role 単位の充足・Evidence・支援策。星・順位・総合点は出さない（HC-T1） |
| Trade-off パネル | 目的別指標を並列表示（統合スコアなし）。ドット数は相対比較用で、人物評価ではない旨を注記 |
| 状態の色 | 必須違反＝赤、確認待ち（unknown）＝灰、選択可能な Trade-off＝紫。色以外にアイコン／文言でも区別（NFR-10） |
| Network 領域 | 本人申告 `SupportOffer` のみ。未承諾は破線＋「承諾要」。親密度・知人数は表示しない（HC-T2） |
| 比較 | 最大3案の差分表示 |
| 左ペインの注記 | 「この画面は関係データを使っていません」を常時表示 |

### 状態パターン

| 状態 | 表示内容 |
|---|---|
| ローディング | 探索中（経過時間表示） |
| データあり | 上記 |
| 生成不可 | 理由コード・不足条件・安全な代替策 |
| タイムアウト | 暫定案バッジ「探索未完了・最適性は保証されません」 |
| 空 | Role Card 未登録 → Project & Role Studio へ誘導 |

### Project & Role Studio（`/tste/projects`）

案件・Role Card・Task 依存の登録／編集／CSV・JSON 入出力（FR-001〜005）。Role ごとに Hard / Soft を区別して入力。

## スコープ

### 変更内容

- API: `GET/POST /api/v1/tste/projects`, `.../roles`, `POST /api/v1/tste/projects/{id}/scenarios`（生成）、`GET .../scenarios/{run_id}`
- Frontend: `apps/web/app/tste/**`, `apps/web/features/tste/**`、AppRail に「チーム設計」を追加
- 既存 `/project` からのリダイレクトは TSTE-005 完了時（本 issue では `/project` を変更しない）

### 対象外

- 再計算・What-if（TSTE-005）、Decision Log（TSTE-006）、本人画面（TSTE-007）

## 受け入れ条件

- [x] 3案が横並びで比較でき、各案に理由・見送り理由・不足・未確認・Trade-off が100%表示される（NFR-06）
- [x] 画面・API レスポンスに人物の星・順位・総合点・関係指標がない（pytest のワイヤー形式検査と Vitest の画面検査で検証。Playwright E2E は未追加）
- [x] 色のみに依存せず状態が識別できる（アイコン＋文言＋色）。キーボード操作は標準の button / link / select のみで構成（専用のキーボードテストは未追加）
- [ ] Vitest / tsc / ESLint / Next build が通る — TSTE の追加分は Vitest・tsc・ESLint とも通過。**プロジェクト全体では既存の不具合（下記）により `tsc` / `next build` が失敗し、Vitest は既存6件が失敗**。Playwright E2E は未追加

## 参照仕様

- ADR-011 / HC-T1, T2, T5 / 要件 §7

## 実装結果（2026-11-09）

- **API**（`/api/v1/tste`）: `GET /datasets`、`GET /datasets/{id}/overview`、`GET /datasets/{id}/export?format=json|roles_csv|evidence_csv`、`POST /datasets/{id}/scenarios`（生成して保存）、`GET /scenarios/{run_id}`。OpenAPI 成果物を再生成（追加のみ。既存のパス・スキーマに変更なし）
- **永続化**（TSTE-001 から繰り延べていた分）: `tste_scenario_runs` テーブル＋Alembic `20261109_0007`。関係データへの外部キーなし。実行ごとに Snapshot・seed・結果を保存（HC-T7 のうち「実行の保存」）
- **アプリケーション層**（TSTE-003 から繰り延べていた分）: `ScenarioService`（保存先は `RunStore` インターフェース。DB 実装は infrastructure 側）。`app/tste` は引き続き標準ライブラリ・pydantic 以外を import しない（境界テスト通過）
- **画面**: `/tste/scenarios`（Team Scenario Studio）、`/tste/projects`（Project & Role Studio）、`/tste` は前者へリダイレクト。AppRail に「チーム設計」を追加。既存の `/project` は変更していない（TSTE-005 で廃止）
- **検証**: pytest（TSTE 132件）、Vitest（TSTE 28件）、TSTE の ruff / mypy strict / tsc / ESLint。実際に API と Next を起動し、Playwright で表示・タブ切替・比較・データセット切替・書き出しを確認し、スクリーンショットで目視確認

### ワイヤーフレームからの差異・未実装

1. **Project & Role Studio は閲覧と書き出しのみ**。Role Card の登録・編集（FR-001〜003）、CSV/JSON の取り込み（FR-005 の入力側）は未実装。画面にもその旨を明記。**後続チケット（TSTE-004b 相当）が必要**
2. **Network 領域は一覧表示**。グラフ描画はせず、Role と Expert の関係を「実線＝承諾済み／破線＝承諾待ち」の行で表現
3. **Trade-off はドットではなく数値＋メーター**。ドットは星のような評価と誤解されやすいため
4. **「条件変更」「保留」「レビュー依頼」「Decision Log へ」は無効ボタン**（TSTE-005/006 で提供）。「配置確定」の操作は設けていない（HC-T5）。「再計算」は seed を指定して再実行
5. **未実装（TSTE-006 の担当）**: ロール別アクセス制御、閲覧の監査ログ。現状 TSTE の API は認証なし（MVP0・架空データのみ）
6. Playwright の E2E スペック（`tests/e2e`）は追加していない。ブラウザ確認は手動のスクリプトで実施

### 実装中に見つけて直した問題

- **JSON エクスポートが、本人が公開していない希望（Will / Career）までそのまま出力していた**。HC-T6 に反するため、エクスポートから希望を除外し、テストで固定
- 既存の `network-screen` テストが、`usePathname` を未定義で返すため、追加したナビで落ちた。未定義でも動くよう修正

### 既存の不具合（本チケットと無関係・変更前から存在）

- `app/providers.tsx` の型エラー（NC-DEBUG コード）により `tsc` と `next build` が失敗
- Vitest の `network-screen.test.tsx` 6件が失敗
- ESLint（プロジェクト全体）に既存の指摘 5件

（2026-11-24 に、上の 3 件はすべて解消した。NC-DEBUG のコードと `/api/nc-ping`・`.nc-hydration-log.txt` も撤去し、`tsc`・`next build`・eslint・ruff・mypy は指摘なし。）
