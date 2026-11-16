# Information Architecture

## 現在の実装（Phase 5 完了時点 / 2026-08-14）

### ナビゲーション項目（AppRail）

| 順序 | ラベル | URL | 表示条件 | 実装チケット |
|---|---|---|---|---|
| 1 | ホーム | `/` | 常時 | NC-012 |
| 2 | マイネットワーク | `/network` | 常時 | NC-008 |
| 3 | ネットワーク健全性 | `/network/health` | 常時 | NC-037 |
| 4 | メンバーを探す | `/people` | 常時 | NC-038 |
| 5 | チーム探し | `/project` | 常時 | HC-001 |
| 6 | 関係を深める | `/connect` | 常時 | HC-009 |
| 7 | ランプ | `/ramp` | `eligible: true` のみ | NC-015 |
| 8 | 設定 | `/settings` | 常時（未実装） | — |

### 画面一覧（全画面）

| URL | 画面名 | 画面仕様書 |
|---|---|---|
| `/` | ホーム | [docs/screens/home.md](../screens/home.md) |
| `/network` | My Network（グラフ） | [docs/screens/network.md](../screens/network.md) |
| `/network/health` | Network Health | [docs/screens/network-health.md](../screens/network-health.md) |
| `/people` | メンバーを探す | [docs/screens/explore.md](../screens/explore.md) |
| `/people/[personId]` | 人物詳細 | [docs/screens/person-detail.md](../screens/person-detail.md) |
| `/project` | チーム探し | [docs/screens/project.md](../screens/project.md) |
| `/connect` | 関係を深める | [docs/screens/connect.md](../screens/connect.md) |
| `/ramp` | Network Ramp | [docs/screens/ramp.md](../screens/ramp.md) |
| `/settings` | 設定 | 未実装 |

---

## v0.1 MVP スコープ（当初計画）

Vertical Slice 001 では **My Network + 人物詳細** のみ実装。
その後のフェーズで段階的に全画面を追加した。

| フェーズ | 追加画面 |
|---|---|
| VS001 | My Network, Person Detail（ドロワー） |
| Phase 1 (NC-011〜020) | Home, Network Ramp, 接点記録フォーム |
| Phase 2 (NC-029〜032) | 紹介パス, タイミングバッジ, ギャップ分析 |
| Phase 3 (HC-001〜008) | チーム探し（/project） |
| Phase 4 (NC-033〜038) | People/Explore（/people）, Network Health（/network/health） |
| Phase 5 (HC-009〜011) | 関係を深める（/connect） |
