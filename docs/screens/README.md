# 画面設計書 インデックス

各画面の現在の仕様・ワイヤーフレーム・要素一覧を管理します。

**このディレクトリの位置づけ:**
- `docs/ux/` → UXコンセプト・インタラクション原則・ジャーニー（概念レベル）
- `docs/screens/` → **実装済み画面の詳細仕様・ワイヤーフレーム**（本ディレクトリ）
- `docs/issues/NC-XXX.md` → 新機能・変更のチケット（この仕様書を参照して設計する）

新しい機能追加時は、このディレクトリの対応する画面仕様書を先に更新（または新規作成）し、ユーザーの承認を得てから実装します。

---

## 画面一覧

| 画面 | URL | 仕様書 | 最終更新 |
|---|---|---|---|
| ホーム | `/` | [home.md](home.md) ([詳細: docs/ux/home-screen-spec-v1.md](../ux/home-screen-spec-v1.md)) | Phase 5 (2026-08-14) |
| My Network | `/network` | [network.md](network.md) ([詳細: docs/ux/network-screen-spec-v1.md](../ux/network-screen-spec-v1.md)) | NC-036 (2026-08-13) |
| Network Health | `/network/health` | [network-health.md](network-health.md) | NC-037 (2026-08-14) |
| メンバーを探す | `/people` | [explore.md](explore.md) | NC-038 (2026-08-14) |
| 人物詳細 | `/people/[personId]` | [person-detail.md](person-detail.md) | NC-034 (2026-08-13) |
| チーム探し | `/project` | [project.md](project.md) | HC-007 (2026-08-13) |
| 関係を深める | `/connect` | [connect.md](connect.md) | HC-009 (2026-08-14) |
| Network Ramp | `/ramp` | [ramp.md](ramp.md) | NC-015 (2026-08-10) |

---

## 共通レイアウト

すべての画面は `app-shell` グリッドを共有します。

```
┌──────────────────┬──────────────────────────────────────────────┐
│   AppRail        │   メインコンテンツ（各画面固有）               │
│   216px          │                                              │
│   (980px未満は   │                                              │
│    アイコンのみ) │                                              │
└──────────────────┴──────────────────────────────────────────────┘
```

### AppRail — ナビゲーション項目

| アイコン | ラベル | URL |
|---|---|---|
| 🏠 | ホーム | `/` |
| 🕸 | マイネットワーク | `/network` |
| 📊 | ネットワーク健全性 | `/network/health` |
| 👥 | メンバーを探す | `/people` |
| 🏗 | チーム探し | `/project` |
| 🔗 | 関係を深める | `/connect` |
| 🌱 | ランプ（新入社員のみ） | `/ramp` |
| ⚙️ | 設定 | `/settings` |
