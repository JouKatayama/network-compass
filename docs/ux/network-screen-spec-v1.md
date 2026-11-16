# My Network 画面 仕様書・設計書 v1

> リバースエンジニアリングによる現状ドキュメント。2026-08-11 時点のコードに基づく。

---

## 1. 概要

| 項目 | 内容 |
|---|---|
| URL | `/network` |
| クエリパラメータ | `?focus={personId}` でノードにフォーカス（ホーム画面から遷移時に使用） |
| ルートファイル | `apps/web/app/network/page.tsx` → `NetworkScreen` コンポーネント |
| コンポーネント | `apps/web/features/network/network-screen.tsx` |
| 目的 | 自分を中心とした人のつながりをインタラクティブなグラフで可視化し、関係の記録・探索を支援する |

---

## 2. レイアウト構造

```
┌────────────────────────────────────────────────────────────────┐
│  AppRail (左サイドバー)                                         │
│  [HOME] [NETWORK] [RAMP] [SETTINGS]                            │
├────────────────────────────────────────────────────────────────┤
│  <main class="network-page">                                   │
│                                                                │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │ <header class="network-header">                         │  │
│  │   PERSONAL NETWORK    [● プライベート表示]               │  │
│  │   My Network                                            │  │
│  │   人とのつながりを、思い出しやすい形で。                  │  │
│  └─────────────────────────────────────────────────────────┘  │
│                                                                │
│  [Loading / Error / Empty] または                              │
│                                                                │
│  ┌─── network-toolbar ─────────────────────────────────────┐  │
│  │ [⌕ 名前・役割・スキルで検索]  [1-hop][2-hopまで]  XX人  │  │
│  └─────────────────────────────────────────────────────────┘  │
│                                                                │
│  ┌─── network-workspace ───────────────────────────────────┐  │
│  │                                                         │  │
│  │  ┌──── graph-panel ──────────────────────────────┐  ┌──┤  │
│  │  │                                               │  │  │  │
│  │  │  [Sigma.js グラフキャンバス]                  │  │文 │  │
│  │  │      ・ノード (人物)                          │  │脈 │  │
│  │  │      ・エッジ (関係)                          │  │パ │  │
│  │  │      ・クラスターラベル (にじみ)               │  │ネ │  │
│  │  │                                               │  │ル │  │
│  │  │  [HoverSummary] (ホバー時)                    │  │or │  │
│  │  │                                               │  │詳 │  │
│  │  │  [CameraControls] ＋ − [fit] [center]         │  │細 │  │
│  │  │                                               │  │ド │  │
│  │  │  ドラッグで移動 ・ スクロールで拡大縮小        │  │ロ │  │
│  │  │                                               │  │ワ │  │
│  │  │  [notices: 限定情報 / 大人数警告]             │  │ー │  │
│  │  └───────────────────────────────────────────────┘  └──┤  │
│  └─────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────┘
```

### 右パネル（context または drawer）

- ノード非選択時 → `network-context`（凡例 + クラスター情報 + プライバシーノート）
- ノード選択時 → `PersonDetailDrawer`（人物詳細サイドパネル）

---

## 3. ビジュアルデザイントークン

| トークン | 値 | 用途 |
|---|---|---|
| `--background` | `#0a131d` | ページ・グラフ背景 |
| 自分（focal）ノード | `#b49cff`（purple） | 中心ノード |
| 潜在ノード（2-hop） | `#8292ad`（グレー） | まだつながっていない人 |
| クラスター色 1〜6 | `#67d7c4` / `#7aa7ff` / `#f1b86b` / `#f08fba` / `#9c8df2` / `#8dd17e` | 組織クラスター |
| エッジ（通常） | `rgba(159, 177, 206, 0.92)` | 1-hop 関係エッジ |
| エッジ（潜在パス） | `rgba(145, 160, 185, 0.72)` | 2-hop エッジ |
| ノードラベル色 | `#eef3ff` | グラフ上の名前テキスト |
| ラベルフォント | `Inter, ui-sans-serif, system-ui, sans-serif` | グラフラベル |
| ラベルサイズ | `12px`、weight `600` | グラフラベル |

---

## 4. API・データフロー

### 4.1 エンドポイント一覧

| queryKey / mutation | エンドポイント | メソッド | タイミング |
|---|---|---|---|
| `["current-network"]` | `/api/network` | GET | 初回マウント時 |
| `expandNetworkProjection` | `/api/network/expand` | POST | ドロワーの「この人からつながりを広げる」押下時 |
| `["people-search", q]` | `/api/people/search?q={q}` | GET | 検索入力 180ms デバウンス後 |
| `["person-detail", personId]` | `/api/people/{personId}` | GET | ノード選択時 |
| `captureInteraction` | `/api/interactions` | POST | 接点記録フォーム送信時 |

### 4.2 主要レスポンス型

**`/api/network` → `GraphProjectionSchema`**

```typescript
{
  focalPersonId: string
  nodes: GraphPersonNodeSchema[]
  edges: GraphEdgeSchema[]
  clusters: GraphClusterSchema[]
  meta: {
    totalNetworkSize: number
    oneHopCount: number
    twoHopCount: number
    expandedFromPersonIds?: string[] | null
  }
}

GraphPersonNodeSchema {
  personId: string
  displayName: string
  shortRole?: string | null
  hop: number                // 0=自分, 1=直接, 2=潜在
  isPotential: boolean
  clusterId: string
  relevance: number          // 0.0〜1.0
  relationshipState?: "ACTIVE"|"CLOSE"|"DORMANT"|"NEW"|"RECONNECTED"|"WEAK" | null
  avatarUrl?: string | null
}

GraphEdgeSchema {
  sourcePersonId: string
  targetPersonId: string
  edgeType: "DIRECT_CONNECTION" | "POTENTIAL_PATH"
  width: "MUTED"|"THIN"|"MEDIUM"|"THICK"
  style: "SOLID"|"DASHED"|"DOTTED"
  opacity: "MUTED"|"LOW"|"MEDIUM"|"HIGH"
  relationshipState?: string | null
}

GraphClusterSchema {
  id: string
  label: string
  memberCount: number
}
```

**`/api/people/{personId}` → `PersonDetailSchema`**

```typescript
{
  person: PersonIdentitySchema
  relationship: {
    connectionType: "ONE_HOP" | "TWO_HOP"
    state?: string | null
    label: string
    lastContactAt?: string | null
    historyNote?: string | null
  }
  connectionPaths: string[][]   // personId の配列（パス）
  timeline: TimelineItemSchema[]
  commonContext: {
    mutualConnections?: PersonSummarySchema[]
    projects?: NamedContextSchema[]
    communities?: NamedContextSchema[]
    activities?: NamedContextSchema[]
    skills?: NamedContextSchema[]
  }
}
```

---

## 5. グラフ描画システム

### 5.1 使用ライブラリ

- **Sigma.js 3**: WebGL/Canvas ベースのグラフレンダラー
- **Graphology**: グラフデータ構造管理

### 5.2 ノード視覚エンコーディング

| 属性 | 値・ルール |
|---|---|
| 形状 | 全ノード円形 |
| 色（自分） | `#b49cff`（purple） |
| 色（潜在） | `#8292ad`（グレー） |
| 色（1-hop） | クラスター色 1〜6 |
| サイズ（自分） | 17px |
| サイズ（潜在） | 7px |
| サイズ（1-hop） | `8.5 + relevance × 3.5`（上限12px） |
| ラベル | 自分 = "あなた"、他 = displayName |
| z-index | 自分=3、1-hop=2、2-hop=1 |

**選択・ホバー時の変化:**

| 状態 | 色 | サイズ倍率 | ラベル強制表示 |
|---|---|---|---|
| 通常 | attributes.color | ×1.0 | Sigma 自動判定 |
| ホバー | `#f2fbff` | ×1.16 | ✓ |
| 選択 | `#b59cff` | ×1.28 | ✓ |
| パス上（connectionPaths） | `#b59cff` | ×1.16 | ✓ |
| フェード（選択時・無関係） | `#344054` | ×1.0 | - |
| モバイル(<640px)非focal 非hover | 通常色 | ×1.0 | ×（空ラベル） |

### 5.3 エッジ視覚エンコーディング

| 属性 | MUTED | THIN | MEDIUM | THICK |
|---|---|---|---|---|
| 幅（px） | 0.8 | 1.1 | 1.8 | 2.7 |

| スタイル | CSS dash |
|---|---|
| SOLID | [] |
| DASHED | [7, 6] |
| DOTTED | [2, 7] |

| 不透明度 | 値 |
|---|---|
| MUTED | 0.18 |
| LOW | 0.28 |
| MEDIUM | 0.46 |
| HIGH | 0.70 |

### 5.4 クラスターラベル（にじみ）

- 各クラスターの重心にラベルを Canvas レイヤーで描画
- 「色のにじみは所属を示します。境界ではありません。」という説明を凡例に表示
- 実装: `apps/web/features/network/graph/canvas-layers.ts`

### 5.5 カメラ設定

| パラメータ | 値 | 意味 |
|---|---|---|
| `maxCameraRatio` | 3.2 | 最大ズームアウト倍率 |
| `minCameraRatio` | 0.24 | 最大ズームイン倍率 |
| `stagePadding` | 48px | グラフ描画領域のパディング |
| `labelDensity` | 0.6 | ラベル表示密度（高いほど多く表示） |
| `labelGridCellSize` | 100px | ラベル競合回避グリッドサイズ |
| `labelRenderedSizeThreshold` | 5 | このサイズ以下のノードはラベル非表示 |

### 5.6 レイアウトアルゴリズム

- 初期配置: `calculateDeterministicLayout`（決定論的、毎回同じ配置）
- 展開後: `calculateExpandedLayout`（既存位置を保持しつつ新規ノードを追加配置）

---

## 6. コンポーネント詳細

### 6.1 NetworkScreen（最外殻）

`NetworkScreen` は `useQuery(["current-network"])` を管理し、4 状態のいずれかをレンダリング:

1. `isPending` → `NetworkLoading`
2. `isError` → `NetworkError`
3. `data` あり、1-hop ノードなし → `NetworkEmpty`
4. `data` あり、1-hop ノードあり → `NetworkReady`

### 6.2 ヘッダー

```html
<header class="network-header">
  <div>
    <p class="page-kicker">PERSONAL NETWORK</p>
    <h1>My Network</h1>
    <p>人とのつながりを、思い出しやすい形で。</p>
  </div>
  <div class="header-status">
    <span />
    プライベート表示
  </div>
</header>
```

### 6.3 ローディング状態

```html
<div class="graph-state loading-state" aria-busy="true" aria-label="ネットワークを読み込み中">
  <div class="loading-orbit">
    <span /><span /><span /><span />
  </div>
  <p>つながりを整理しています</p>
  <small>あなたのネットワークを安全に読み込んでいます</small>
</div>
```

### 6.4 エラー状態

```html
<div class="graph-state error-state" role="alert">
  <div class="state-icon">!</div>
  <h2>ネットワークを表示できませんでした</h2>
  <p>接続を確認して、もう一度お試しください。</p>
  <button class="primary-button" type="button">再読み込み</button>
</div>
```

### 6.5 空状態

```html
<div class="graph-state empty-state">
  <div class="state-icon">◌</div>
  <h2>あなたのNetworkはここから始まります</h2>
  <p>表示できるつながりが増えると、ここに人との関係が広がります。</p>
  <button class="secondary-button" type="button">更新する</button>
</div>
```

### 6.6 ツールバー（NetworkReady 内）

```html
<div class="network-toolbar">
  <!-- 人物検索 -->
  <PeopleSearch onSelect={selectSearchResult} />

  <!-- hop 切り替え -->
  <div class="hop-switch" role="group" aria-label="表示するつながりの範囲">
    <button aria-pressed="false">1-hop</button>
    <button aria-pressed="true">2-hopまで</button>
  </div>

  <!-- 表示人数 -->
  <div class="network-count" aria-live="polite">
    <span>42</span>人を表示
    <small>全体 120人</small>
  </div>
</div>
```

**PeopleSearch コンポーネント詳細** (`apps/web/features/network/people-search.tsx`):

- `<input type="search">` + combobox ARIA パターン
- 180ms デバウンスで検索クエリ確定
- 結果ドロップダウン: 名前（bold）+ 役職・組織（small）+ 関係ラベル（em）
- キーボード: ↑↓ でリスト移動、Enter で選択、Escape で閉じる
- 選択後: `setProjection` でグラフを更新、60ms 後に `graphController.focusPerson()`

### 6.7 グラフパネル

```html
<section class="graph-panel" aria-labelledby="network-canvas-title">
  <h2 class="sr-only">つながりのグラフ</h2>
  <div class="graph-atmosphere" />              <!-- 背景のにじみ演出 -->
  <NetworkGraphCanvas ... />                   <!-- Sigma.js レンダラー -->
  <div class="network-notices">                <!-- 注意書き -->
    <p class="network-notice" role="status">   <!-- 一部情報限定的 -->
    <p class="large-network-notice" role="status"> <!-- 60人以上の場合 -->
  </div>
  <HoverSummary ... />                         <!-- ホバー時吹き出し -->
  <CameraControls ... />                       <!-- カメラ操作ボタン群 -->
  <div class="canvas-hint">ドラッグで移動 ・ スクロールで拡大縮小</div>
</section>
```

**NetworkGraphCanvas:**
- `<div role="img" tabIndex={0}>` でキャンバスコンテナ
- aria-label: "あなたを中心とした人のつながりのグラフ。ドラッグで移動、ホイールで拡大縮小できます。"
- Sigma インスタンスは lazy import（パフォーマンス最適化）
- モデルが変わると Sigma を完全再構築（カメラ状態は `cameraStateRef` で保持）

### 6.8 ホバーサマリー

ノードホバー時にキャンバス上に表示:

```html
<div class="graph-hover-summary" aria-live="polite">
  <p>あなたのつながり</p>           <!-- or "2-hop先の人" -->
  <b>山田 太郎</b>
  <span>Senior Manager</span>
  <small>久しぶりのつながり・クリックで詳細</small>
</div>
```

**RELATIONSHIP_STATE → 表示ラベル:**

| state | ラベル |
|---|---|
| `ACTIVE` | 今もつながっている |
| `CLOSE` | 近いつながり |
| `DORMANT` | 久しぶりのつながり |
| `NEW` | 新しいつながり |
| `RECONNECTED` | 再びつながった |
| `WEAK` | ときどき思い出すつながり |
| null / 2-hop | つながり方を確認できます |

### 6.9 カメラコントロール

```html
<div class="camera-controls" role="group" aria-label="グラフ表示操作">
  <button aria-label="拡大">＋</button>
  <button aria-label="縮小">−</button>
  <span />   <!-- 区切り -->
  <button aria-label="全体を表示">
    <svg>...</svg>   <!-- フルスクリーンアイコン -->
  </button>
  <button class="center-control">
    <svg>...</svg>   <!-- ターゲットアイコン -->
    自分を中心に
  </button>
</div>
```

### 6.10 文脈パネル（ノード非選択時）

```html
<aside class="network-context" aria-label="グラフの補足情報">
  <!-- 凡例 -->
  <section class="context-card legend-card" aria-labelledby="relationship-legend-title">
    <div class="context-card-heading">
      <span>表示の見かた</span>
      <span class="card-heading-line" />
    </div>
    <ul class="legend-list">
      <li>
        <span class="legend-edge legend-edge-strong" />  <!-- 太い実線 -->
        <span><b>今も近い</b><small>太さは関係の深さ</small></span>
      </li>
      <li>
        <span class="legend-edge legend-edge-dormant" />  <!-- 破線 -->
        <span><b>久しぶり</b><small>破線で穏やかに表示</small></span>
      </li>
      <li>
        <span class="legend-edge legend-edge-potential" />  <!-- 点線 -->
        <span><b>つながる可能性</b><small>2-hop先の人</small></span>
      </li>
    </ul>
  </section>

  <!-- クラスター -->
  <section class="context-card cluster-card" aria-labelledby="cluster-title">
    <div class="context-card-heading">
      <span>所属のまとまり</span>
      <span class="card-heading-line" />
    </div>
    <p class="cluster-note">色のにじみは所属を示します。境界ではありません。</p>
    <ul class="cluster-list">
      <li>
        <span class="cluster-swatch cluster-swatch-1" />
        <span>チームA</span>
        <b>12</b>
      </li>
      ...
    </ul>
  </section>

  <!-- プライバシーノート -->
  <div class="privacy-note">
    <svg>...</svg>   <!-- 鍵アイコン -->
    <span>
      <b>あなただけのネットワーク</b>
      <small>関係性の表示は他の人には見えません</small>
    </span>
  </div>
</aside>
```

---

## 7. PersonDetailDrawer（人物詳細ドロワー）

ファイル: `apps/web/features/network/person-detail-drawer.tsx`

ノード選択時に右パネルとして表示される `<aside role="dialog">`。

### 7.1 構造

```
┌─── PersonDetailDrawer ────────────────────────────┐
│  [× 詳細を閉じる]                                  │
│                                                    │
│  [ローディング中] or [エラー]                       │
│                                                    │
│  --- 接点記録フォーム表示時 (capturing=true) ---    │
│  AnalogInteractionForm                             │
│                                                    │
│  --- 通常詳細表示 (capturing=false) ---            │
│  .detail-content                                   │
│   ┌── .detail-identity ──────────────────────┐    │
│   │  [Avatar 64px]  つながる可能性のある人     │    │
│   │                 山田 太郎                  │    │
│   │                 Senior Manager · 組織名 · 場所│   │
│   └──────────────────────────────────────────┘    │
│                                                    │
│   .relationship-summary                           │
│     [relationship-badge] 久しぶりのつながり         │
│     最後に確認できた接点 2024年3月5日              │
│     (historyNote)                                  │
│                                                    │
│   .connection-path                                │
│     つながり方                                     │
│     1. あなた                                      │
│     2. 田中 花子                                   │
│     3. 山田 太郎                                   │
│                                                    │
│   .timeline-section                               │
│     関係の記憶                                     │
│     [date] イベントタイトル (context)              │
│     ...                                            │
│                                                    │
│   .detail-section (mutualConnections)             │
│     共通のつながり                                  │
│     田中 花子 <small>役職</small>                  │
│                                                    │
│   ContextList × 4                                 │
│     共通のプロジェクト                              │
│     共通のコミュニティ                              │
│     共通のアクティビティ                            │
│     共通のスキル                                   │
│                                                    │
│   [接点を記録 ＋]                                  │
│   [この人からつながりを広げる ＋]                   │
└────────────────────────────────────────────────────┘
```

### 7.2 アバター

```html
<div class="detail-avatar"
     style="background-image: url(avatarUrl)"  <!-- URLある場合 -->
     aria-label="山田 太郎のプロフィール画像">
  <span>YT</span>   <!-- イニシャル（背景なし時に表示） -->
</div>
```

- サイズ: CSS で定義（概ね 64px）
- イニシャル生成: `name.trim().split(/\s+/).slice(-2).map(w => w[0]).join('').toUpperCase()`

### 7.3 relationship-badge クラス

```
relationship-badge relationship-{state.toLowerCase() | "potential"}
```

| state | CSS クラス |
|---|---|
| `ACTIVE` | `relationship-active` |
| `DORMANT` | `relationship-dormant` |
| `CLOSE` | `relationship-close` |
| null / TWO_HOP | `relationship-potential` |

### 7.4 タイムライン

```html
<ol class="timeline-list">
  <li>
    <span />   <!-- タイムラインドット -->
    <div>
      <time>2024年3月5日</time>
      <b>ランチミーティング</b>
      <small>プロジェクトA</small>
    </div>
  </li>
  ...
</ol>
```

タイムラインアイテムがない場合:

```html
<p class="limited-history">
  <!-- 2-hop: -->
  まだ直接話した記録はありません。共有されている文脈だけを表示しています。
  <!-- 1-hop: -->
  確認できる履歴はまだ多くありません。分かっている事実だけを表示しています。
</p>
```

### 7.5 アクションボタン

**接点を記録:**
```html
<button class="capture-interaction-button">
  <span>
    <b>接点を記録</b>
    <small>実際に話したことを追加</small>
  </span>
  <span aria-hidden="true">＋</span>
</button>
```

**つながりを広げる:**
```html
<button class="expand-connections-button"
        disabled={expanded || expanding}>
  <!-- pending -->  つながりを広げています…
  <!-- expanded --> この人から展開済み
  <!-- default -->  この人からつながりを広げる
  <span aria-hidden="true">＋</span>
</button>
```

`onExpand()` → `POST /api/network/expand` → `calculateExpandedLayout` で既存位置保持しつつ新規ノード追加

### 7.6 スクロール

```css
.detail-content {
  padding-bottom: 3.5rem;   /* NC-026: ボタン群が画面下で切れないよう拡張 */
}
```

### 7.7 キーボード・アクセシビリティ

- ドロワーが開くと `drawerRef.current.focus()` で自動フォーカス
- Escape キー: 接点記録フォーム表示中 → フォームを閉じる、それ以外 → ドロワーを閉じる
- ドロワーを閉じると開く前にフォーカスしていた要素に戻る

---

## 8. AnalogInteractionForm（接点記録フォーム）

ファイル: `apps/web/features/network/analog-interaction-form.tsx`

`PersonDetailDrawer` 内に `capturing=true` のときインライン表示される。

### 8.1 フォーム構造

```
┌─── AnalogInteractionForm ───────────────────────┐
│  [← 詳細へ戻る]                                  │
│  ANALOG CONTACT                                  │
│  接点を記録                                       │
│  山田 太郎                                        │
│                                                   │
│  --- 誰と話しましたか？ ---                        │
│  [山田 太郎] (固定、削除不可)                      │
│  [田中 花子 ×]  (追加済みの人)                    │
│  [🔍 他の参加者を検索…]                           │
│  [検索結果リスト]                                  │
│  X 名選択中（最大 5 名）                           │
│                                                   │
│  --- どんな接点でしたか？ ---                      │
│  ○ オフィスで会話  ○ コーヒー  ○ ランチ           │
│  ○ ディナー  ○ コミュニティ  ○ アクティビティ     │
│  ○ その他                                         │
│                                                   │
│  --- どのくらい話しましたか？ ---                  │
│  ○ 少し  ○ しっかり  ○ 長く                      │
│                                                   │
│  --- いつの接点ですか？ ---                        │
│  [datetime-local input]                           │
│  現在時刻を入れています。必要なときだけ変更できます。│
│                                                   │
│  [この接点を保存]                                  │
└──────────────────────────────────────────────────┘
```

### 8.2 インタラクションタイプ

| value | 表示ラベル |
|---|---|
| `OFFICE_CHAT` | オフィスで会話 |
| `COFFEE` | コーヒー |
| `LUNCH` | ランチ |
| `DINNER` | ディナー |
| `COMMUNITY` | コミュニティ |
| `ACTIVITY` | アクティビティ |
| `OTHER` | その他 |

### 8.3 所要時間

| value | 表示ラベル |
|---|---|
| `SHORT` | 少し |
| `MEDIUM` | しっかり |
| `LONG` | 長く |

### 8.4 バリデーション

| フィールド | ルール |
|---|---|
| 接点タイプ | 必須（ラジオ選択） |
| 所要時間 | 必須（ラジオ選択） |
| 日時 | 必須、30日前〜現在時刻 |
| 参加者 | アンカー人物は必須・削除不可、追加は最大5名 |

送信前に全フィールドをチェック。エラー時は各フィールドに `capture-field-error` メッセージを表示。

### 8.5 送信フロー

1. `POST /api/interactions` → `captureInteraction`
2. 成功: 対象 personId の `["person-detail", personId]` クエリを refetch
3. `onCaptured()` → `fetchNetworkProjection()` → グラフ全体を更新
4. フォームを閉じ、ドロワーに戻る
5. sr-only 領域にアナウンス: `{displayName}との接点を保存しました。`

---

## 9. 状態管理（NetworkReady 内）

| state | 型 | 説明 |
|---|---|---|
| `hopMode` | `"ONE_HOP" \| "TWO_HOP"` | 表示するノードの範囲 |
| `projection` | `GraphProjectionSchema` | 現在のグラフデータ |
| `positions` | `Map<string, {x, y}>` | ノード座標（保持される） |
| `hoveredPersonId` | `string \| null` | ホバー中のノード ID |
| `selectedPersonId` | `string \| null` | 選択中のノード ID |
| `emphasizedPathPersonIds` | `ReadonlySet<string>` | 強調表示するパス上の ID 群 |
| `announcement` | `string` | スクリーンリーダー向けアナウンス |

---

## 10. ユーザーインタラクション一覧

| アクション | 操作 | 結果 |
|---|---|---|
| ノードクリック | マウスクリック / タップ | PersonDetailDrawer を開く |
| ノードホバー | マウスオーバー | HoverSummary 表示 |
| 背景クリック | グラフ背景クリック | ドロワーを閉じる |
| 検索して選択 | PeopleSearch combobox | グラフに追加・フォーカス移動 |
| 1-hop / 2-hop 切り替え | トグルボタン | 表示ノードを絞り込み（座標保持） |
| ズームイン | ＋ボタン / スクロール | カメラ拡大 |
| ズームアウト | −ボタン / スクロール | カメラ縮小 |
| 全体を表示 | fitボタン | 全ノードが見えるようにカメラ調整 |
| 自分を中心に | centerボタン | focal ノードにカメラを移動 |
| ドラッグ | グラフドラッグ | カメラパン |
| ドロワーを閉じる | × ボタン / Escape | ドロワーを閉じ、フォーカスを戻す |
| つながりを広げる | expand ボタン | `/api/network/expand` → グラフ更新 |
| 接点を記録 | capture ボタン | AnalogInteractionForm 表示 |
| 接点を保存 | フォーム送信 | `/api/interactions` → グラフ・詳細を更新 |
| Escape（フォーム中） | Escape キー | フォームを閉じ詳細へ戻る |

---

## 11. アクセシビリティ

- グラフキャンバス: `role="img"` + `tabIndex={0}` でフォーカス可能
- `aria-live="polite"` で操作後のアナウンスをスクリーンリーダーへ通知
- ドロワー: `role="dialog"` + `aria-labelledby`
- hop スイッチ: `role="group"` + `aria-pressed`
- 人数表示: `aria-live="polite"` + `aria-label`
- 各セクション: `aria-labelledby` で h2/h3 と紐付け

---

## 12. 既知の課題・改善余地（NCチケット参照）

| NC番号 | 内容 | 優先度 | 状態 |
|---|---|---|---|
| NC-021 | 2-hopノードのラベルが表示されない | 高 | ✅ DONE |
| NC-022 | モバイルでノードラベルが全く表示されない | 中 | IDEA |
| NC-023 | サイドパネルにフルページ表示リンクがない | 中 | IDEA |
| NC-025 | network-update-item がアバターなし | 中 | ✅ DONE |
| NC-026 | ドロワー下部のボタンが切れる | 中 | ✅ DONE |
| NC-027 | 「YOUR CONNECTION」が英語表記 | 低 | ✅ DONE |
| - | PeopleSearch でヒットなし時に「追加」できない | - | 未起票 |
| - | 大人数時（60人以上）のパフォーマンス | - | 未起票 |

---

## 13. ファイルマップ

| ファイル | 役割 |
|---|---|
| `apps/web/features/network/network-screen.tsx` | メインコンポーネント、状態管理 |
| `apps/web/features/network/person-detail-drawer.tsx` | 人物詳細サイドパネル |
| `apps/web/features/network/analog-interaction-form.tsx` | 接点記録フォーム |
| `apps/web/features/network/people-search.tsx` | 人物検索コンボボックス |
| `apps/web/features/network/graph/network-graph-canvas.tsx` | Sigma.js ラッパー |
| `apps/web/features/network/graph/build-network-graph.ts` | Graphology グラフ構築 |
| `apps/web/features/network/graph/semantic-values.ts` | 視覚定数（色・サイズ・エッジ幅） |
| `apps/web/features/network/graph/deterministic-layout.ts` | 初期レイアウト計算 |
| `apps/web/features/network/graph/expanded-layout.ts` | 展開後レイアウト計算 |
| `apps/web/features/network/graph/canvas-layers.ts` | クラスターラベル Canvas 描画 |
| `apps/web/features/network/graph/camera-controller.ts` | カメラ操作実装 |
| `apps/web/features/network/graph/interaction-controller.ts` | Sigma イベントハンドラ |
| `apps/web/features/network/graph/search-projection.ts` | 検索結果をグラフに追加 |
| `apps/web/lib/api/network.ts` | ネットワーク API クライアント |
| `apps/web/lib/api/people.ts` | 人物検索・詳細 API クライアント |
| `apps/web/lib/api/interactions.ts` | 接点記録 API クライアント |
| `apps/web/app/globals.css` | 全スタイル |
