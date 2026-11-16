# ホーム画面 仕様書・設計書 v1

> リバースエンジニアリング + `docs/ux/assets/Home.png` デザイン参照による現状ドキュメント。
> 2026-08-11 時点のコードに基づく。

![現状スクリーンショット](assets/home-screen-current.png)

---

## 1. 概要

| 項目 | 内容 |
|---|---|
| URL | `/` |
| コンポーネント | `apps/web/features/home/home-screen.tsx` |
| 目的 | 週次のネットワーキング推薦を提示し、My Network へ誘導する |
| 認証 | セッション必須 |

---

## 2. レイアウト構造

```
┌─────────────────────────────────────────────────────────────────┐
│  AppRail (左サイドバー)                                          │
├─────────────────────────────────────────────────────────────────┤
│  <main class="home-page">                                       │
│                                                                 │
│  ┌────────────────────────────── home-header ──────────────┐   │
│  │  HOME                           [🔒 プライベート表示]    │   │
│  │  おかえりなさい                                           │   │
│  │  今週、思い出してほしい人がいます。                        │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────── home-grid-top (3カラムグリッド) ────────────────┐    │
│  │  [まずつながりたい人]  [再びつながりたい人]  [新しくつながれそうな人] │
│  └────────────────────────────────────────────────────────┘    │
│                                                                 │
│  ┌─────── home-grid-bottom (3カラムグリッド) ─────────────┐    │
│  │  [最近の動き]  [あなたのネットワークインサイト]  [おすすめアクション] │
│  └────────────────────────────────────────────────────────┘    │
│                                                                 │
│  ████████████████ My Network を開く → ████████████████████     │
└─────────────────────────────────────────────────────────────────┘
```

### グリッドブレークポイント

| 画面幅 | カラム数 |
|---|---|
| > 1100px | 3カラム |
| 681〜1100px | 2カラム |
| ≤ 680px | 1カラム（縦積み） |

---

## 3. ビジュアルデザイントークン

| トークン | 値 | 用途 |
|---|---|---|
| `--background` | `#0a131d` | ページ背景 |
| `--surface` | CSS変数 | セクションカード背景 |
| `--surface-raised` | CSS変数 | フォトカード背景 |
| `--border` | CSS変数 | カード罫線 |
| `--mint` / `--accent-bright` | `#67d7c4` / purple | バッジ・リンク色 |
| CTA ボタン | `#3730a3`（ホバー `#4338ca`） | My Network ボタン |
| フォント | `Inter, ui-sans-serif` | 全文字 |

---

## 4. API・データフロー

| queryKey | エンドポイント | 読み込み制御 |
|---|---|---|
| `["recommendations"]` | `GET /api/recommendations` | isLoading / isError でローディング/エラー状態を制御 |
| `["home-feed"]` | `GET /api/home-feed` | 取得できれば表示、失敗時は非表示 |
| `["network-ramp"]` | `GET /api/network-ramp` | 取得できれば表示、失敗時は非表示 |

### データ分岐

```
recommendations.items
  ├── category === "RECONNECT"  → 再びつながりたい人セクション
  └── category === "DISCOVER"  → 新しくつながれそうな人セクション

rampData.eligible && recommendations.length > 0
  → まずつながりたい人セクション

feedData.networkUpdates.length > 0
  → 最近の動きセクション

feedData.insight (常に存在)
  → ネットワークインサイトカード
```

---

## 5. コンポーネント詳細

### 5.1 ヘッダー

```html
<header class="home-header">
  <div class="home-header-left">
    <p class="page-kicker">HOME</p>
    <h1>おかえりなさい</h1>
    <p>今週、思い出してほしい人がいます。</p>
  </div>
  <div class="home-privacy-badge">
    <svg>...</svg>  <!-- 鍵アイコン -->
    プライベート表示
  </div>
</header>
```

- ヘッダーは `display: flex; justify-content: space-between` で左テキスト・右バッジ

### 5.2 ローディング / エラー状態

| 状態 | トリガー | 表示 |
|---|---|---|
| Loading | `recommendations` pending | orbit アニメーション + "つながりを整理しています" |
| Error | `recommendations` isError | "読み込みに失敗しました。ページを更新してください。" |

### 5.3 まずつながりたい人（RAMP セクション）

表示条件: `rampData.eligible === true && rampRecommendations.length > 0`

**カード構造（縦型フォトカード × 最大3件）:**

```html
<article class="ramp-home-card">
  <div class="ramp-home-photo"
       style="background-image: url(avatarUrl)">  <!-- URLがある場合 -->
    <span class="ramp-home-photo-initials">YT</span>  <!-- URLがない場合 -->
  </div>
  <div class="ramp-home-info">
    <p class="ramp-home-name">山田 太郎</p>
    <p class="ramp-home-role">Senior Manager</p>
    <div class="ramp-card-codes">
      <span class="ramp-reason-code">同じ組織</span>
      <span class="ramp-reason-code">共通コミュニティ</span>
    </div>
  </div>
</article>
```

- フォトエリア: `aspect-ratio: 3/4`、背景画像またはイニシャル表示
- `.ramp-home-list`: `grid-template-columns: repeat(3, 1fr)`（セクション内3列）
- 「詳細を見る →」リンク → `/ramp`

**reasonCode → ラベルマッピング:**

| reasonCode | ラベル |
|---|---|
| `ORG_PROXIMITY` | 同じ組織 |
| `COMMON_COMMUNITY` | 共通コミュニティ |
| `MUTUAL_CONNECTION` | 人気コネクター |
| `COMMON_SKILL` | 共通スキル |

### 5.4 再びつながりたい人（RECONNECT セクション）

表示条件: `reconnectItems.length > 0`（最大3件）

**リスト構造:**

```html
<ul class="rec-list-reconnect">
  <li>
    <button class="rec-reconnect-item" type="button">
      <div class="rec-reconnect-avatar"
           style="background-image: url(avatarUrl)">  <!-- or イニシャル -->
        <span>SE</span>
      </div>
      <div class="rec-reconnect-body">
        <p class="rec-reconnect-name">Shimizu Emi</p>
        <p class="rec-reconnect-meta">Corporate Specialist · Technology / AI & Data</p>
        <p class="rec-reconnect-note">最近疎遠になりつつある方です</p>
      </div>
      <span class="rec-reconnect-time">11ヶ月前</span>
    </button>
  </li>
</ul>
```

- クリック → `/network?focus={personId}` へナビゲート
- `lastContactAt` の表示フォーマット: `X日前` / `X週間前` / `Xヶ月前` / `X年以上前`

### 5.5 新しくつながれそうな人（DISCOVER セクション）

表示条件: `discoverItems.length > 0`（最大3件）

**カード構造（RAMPと同じ縦型フォトカード）:**

```html
<article class="ramp-home-card">
  <div class="ramp-home-photo" style="background-image: url(avatarUrl)">
    <span class="ramp-home-photo-initials">YM</span>
  </div>
  <div class="ramp-home-info">
    <p class="ramp-home-name">Yoshioka Misato</p>
    <p class="ramp-home-role">Corporate Specialist · Global / Regional</p>
    <button class="discover-card-link" type="button">プロフィールを見る →</button>
  </div>
</article>
```

- 「プロフィールを見る →」クリック → `/network?focus={personId}`

### 5.6 空状態

RAMP 非対象 かつ RECONNECT・DISCOVER 両方 0 件の場合:

```html
<p class="rec-empty">
  現時点では特にご提案できる相手がいません。<br/>
  接点を記録することで、より良いご提案ができるようになります。
</p>
```

### 5.7 最近の動き

表示条件: `networkUpdates.length > 0`（最大5件）

```html
<li class="network-update-item">
  <div class="network-update-avatar"
       style="background-image: url(avatarUrl)">
    <span>KM</span>
  </div>
  <div class="network-update-body">
    <span class="network-update-name">
      Kurata Miyuさんと
      <span class="network-update-type-badge">再接続</span>
    </span>
    <span class="network-update-label">Kurata Miyuさんと再びつながりました</span>
  </div>
  <span class="network-update-time">2日前</span>
</li>
```

**UPDATE_TYPE → バッジラベル:**

| type | バッジ |
|---|---|
| `INTERACTION_RECORDED` | 話しました |
| `RELATIONSHIP_RECONNECTED` | 再接続 |
| `RELATIONSHIP_DORMANT` | 久しぶり |

- `occurredAt` のフォーマット: `今` / `X時間前` / `X日前` / `Xヶ月前`
- セクション下部に「すべての動きを見る →」→ `/network`

### 5.8 ネットワークインサイト

表示条件: `insight` が存在する場合

```html
<div class="rec-section insight-card" role="note">
  <p class="insight-heading">あなたのネットワークインサイト</p>
  <p class="insight-big-text">
    アクティブなつながりは<em>23</em>人です。
  </p>
  <p class="insight-sub">定期的に交流しているつながりの状況を把握しましょう。</p>
  <div class="insight-stats">
    <div class="insight-stat">
      <span class="insight-stat-label">アクティブ</span>
      <span class="insight-stat-value">23人</span>
    </div>
    <div class="insight-stat">
      <span class="insight-stat-label">休眠中</span>
      <span class="insight-stat-value insight-stat-dormant">1人</span>
    </div>
  </div>
  <a class="insight-cta" href="/ramp">ランプを確認する →</a>
</div>
```

- `insight.activeCount` / `insight.dormantCount` を統計として表示
- 「ランプを確認する →」→ `/ramp`

### 5.9 おすすめアクション

常に表示（静的コンテンツ、APIなし）:

```html
<section class="rec-section">
  <h2 class="rec-section-heading">おすすめアクション</h2>
  <ul class="action-list">
    <li class="action-item">
      <div class="action-icon">💬</div>
      <div class="action-body">
        <p class="action-title">今週中に3人にメッセージを送る</p>
        <p class="action-desc">関係構築の第一歩を踏み出しましょう。</p>
      </div>
      <span class="action-arrow">›</span>
    </li>
    <!-- + 今後の予定を登録する, プロフィールを更新する -->
  </ul>
</section>
```

現状クリック不可（将来的にアクション実行機能として実装予定）。

### 5.10 My Network CTA

常に表示（ページ最下部、全幅ボタン）:

```html
<a class="home-cta-link" href="/network">
  My Network を開く <span aria-hidden="true">→</span>
</a>
```

- 背景: `#3730a3`（ホバー: `#4338ca`）
- 高さ: `padding: 1.25rem 2rem`

---

## 6. インタラクション一覧

| アクション | 操作 | 結果 |
|---|---|---|
| RAMP カード（なし） | - | クリック不可（プロフィールリンクは `/ramp` へ） |
| RECONNECT アイテムクリック | ボタン押下 | `/network?focus={personId}` |
| DISCOVER「プロフィールを見る」 | ボタン押下 | `/network?focus={personId}` |
| 「詳細を見る →」（RAMP） | リンク | `/ramp` |
| 「すべての動きを見る →」 | リンク | `/network` |
| 「ランプを確認する →」 | リンク | `/ramp` |
| My Network CTA | リンク | `/network` |

---

## 7. 既知の課題・改善余地

| NC番号 | 内容 | 優先度 |
|---|---|---|
| NC-024 | reasonText が全カード同文 | 中 |
| NC-028 | （解消済み：全幅CTAボタンに変更） | ✅ DONE |
| - | おすすめアクション がクリック不可（機能なし） | 未起票 |
| - | ヘッダーのコピーが固定（ユーザー名未表示） | 未起票 |
| - | RAMP カードにクリックインタラクションがない | 未起票 |
| - | network-update-item がクリック不可 | 未起票 |

---

## 8. ファイルマップ

| ファイル | 役割 |
|---|---|
| `apps/web/features/home/home-screen.tsx` | メインコンポーネント |
| `apps/web/features/home/recommendation-card.tsx` | 未使用（参照用に残存） |
| `apps/web/lib/api/recommendations.ts` | 推薦 API |
| `apps/web/lib/api/home-feed.ts` | フィード API |
| `apps/web/lib/api/network-ramp.ts` | RAMP API |
| `apps/web/app/globals.css` | 全スタイル（home-grid-*, ramp-home-*, rec-reconnect-*, action-* クラス） |
| `docs/ux/assets/home-screen-current.png` | 実装済みスクリーンショット（2026-08-11） |
