# NC-020 Playwright E2E カバレッジ拡充 — VS003

## 背景

VS003 GO 時の残存リスク。NC-012〜016（Home/Recommendations/Ramp/GroupCapture）に Playwright E2E カバレッジがなかった。

## 実装内容

### `tests/e2e/vs003.spec.ts`

| テスト | カバー NC |
|---|---|
| home screen renders heading and navigation | NC-012 |
| RECONNECT section appears with recommendation cards | NC-012 |
| DISCOVER section appears with recommendation cards | NC-013 |
| home feed shows network updates section | NC-014 |
| insight card appears on home screen | NC-014 |
| clicking RECONNECT card navigates to /network with focus param | NC-012 |
| /ramp redirects to / for non-eligible user | NC-015 |
| /ramp renders ramp page for eligible new joiner (mocked) | NC-015 |
| RAMP section on home is hidden for non-eligible P001 | NC-015 |
| capture form shows initial candidates without search input | NC-016 / NC-017 |
| capture form anchor person is pre-selected | NC-016 |
| capture form allows selecting additional people | NC-016 |
| capture form enforces 5-person maximum | NC-016 |

計 13 テスト追加。

## 注意点

- NC-015 ramp page test はAPIレスポンスをモックして eligible=true の画面を検証
- 5-person max test もモックで6名の候補を返し、5名選択後に6人目が disabled になることを確認
- すべてのテストは serial モードで順次実行

## 実行方法

```bash
# サーバーが起動済みの場合
PLAYWRIGHT_EXTERNAL_SERVERS=1 npx playwright test tests/e2e/vs003.spec.ts

# サーバー自動起動の場合（pnpm dev が必要）
npx playwright test tests/e2e/vs003.spec.ts
```
