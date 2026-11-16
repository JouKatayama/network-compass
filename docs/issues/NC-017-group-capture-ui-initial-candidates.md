# NC-017 グループキャプチャUI — 検索なし初期候補表示

## 背景

VS003 GO 時の残存リスク。グループキャプチャフォームで検索ボックスに文字を入力しないと候補が表示されず、ユーザーが操作方法を把握しにくい。

## 問題

- `GET /api/v1/people/search` が `q` パラメータ `min_length=1` を要求するため、空クエリが 422 になる
- フロントエンドも `enabled: deferredQuery.length >= 1` でクエリなしのフェッチを抑制
- フォームを開いた直後は候補ゼロの空欄が表示される

## 解決方針

1. **Backend**: `q` パラメータの `min_length` を `0` に緩和。空クエリ時は全員を返す（空文字はすべての文字列の部分文字列）
2. **Frontend**: `enabled: true` に変更し、フォーム表示時に初期候補リストを即時取得

## 受け入れ条件

- AC-1: フォームを開いた直後（入力なし）に候補リストが最大 8 件表示される
- AC-2: 1 文字以上入力するとフィルタリングされた結果が表示される
- AC-3: `GET /api/v1/people/search?q=` が 200 を返す
- AC-4: 既存の `q` 必須テストを更新し、空クエリ動作テストを追加
- AC-5: 全品質ゲート通過

## 影響範囲

- `services/api/app/application/people.py` — `PersonSearchCriteria` バリデーション
- `services/api/app/api/routes/people.py` — `q` Query パラメータ定義
- `apps/web/features/network/analog-interaction-form.tsx` — useQuery `enabled`
- `services/api/tests/` — 検索テストの更新
