# NC-018 openapi-ts 自動生成の復活

## 背景

VS003 GO 時の残存リスク。`openapi-ts` の `postProcess: ["prettier"]` が `prettier` を PATH から解決しようとするが、pnpm ワークスペース環境でルート `node_modules/.bin` が参照されずスポーンに失敗していた。Node.js バージョンの問題ではなかった。

## 問題

- `openapi-ts.config.ts` の `postProcess: ["prettier"]` が `spawnSync prettier ENOENT` で失敗
- `prettier` はルートの `node_modules/.bin` に存在するが、`apps/web` 内部からのスポーン時に PATH に含まれない
- 結果として `types.gen.ts` は手動更新に頼っていた

## 解決

1. `openapi-ts.config.ts` から `postProcess: ["prettier"]` を削除（openapi-ts が prettier をスポーンしない）
2. `apps/web/package.json` の `api-types` スクリプトを `openapi-ts && prettier --write lib/api/generated` に変更（prettier をスクリプトレベルで明示実行）

## 実行方法

```bash
# ルートから実行（prettier が node_modules/.bin に存在するディレクトリ）
cd apps/web
npx openapi-ts
# または root から prettier を明示指定
node_modules/.bin/prettier --write apps/web/lib/api/generated
```

## 受け入れ条件

- AC-1: `npx openapi-ts` が apps/web から正常実行される
- AC-2: `types.gen.ts` が openapi.json から自動生成される
- AC-3: 生成後に tsc --noEmit が通る
- AC-4: 全品質ゲート通過

## 影響ファイル

- `apps/web/openapi-ts.config.ts` — `postProcess` 削除
- `apps/web/package.json` — `api-types` スクリプト更新
- `apps/web/lib/api/generated/types.gen.ts` — 自動再生成
