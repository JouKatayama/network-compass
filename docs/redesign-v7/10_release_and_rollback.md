# 10 合成環境の起動・復旧と、戻し方

**範囲:** v7 の UI 刷新（ブランチ `feature/ui-redesign-v7`）を、**合成データだけの環境**で動かし、戻すための手順。実データ・実運用の手順ではない（G3 の承認が先。`09_decision_log.md` の D15）。
**戻り先:** タグ `pre-ui-redesign`（コミット 1443194）。
**確かめた日:** 2026-12-22（下の「確かめたこと」）。

## 1. 起動

### Docker Compose（CI の `compose-e2e` と同じ）

```
docker compose up --build --wait
docker compose exec -T api alembic upgrade head
docker compose exec -T api python -m app.commands.demo_reset --family demo
```

- Web は 3000、API は 8000。止めるのは `make stop`（`docker compose down`）。データも消すときは `docker compose down --volumes`。
- API の本人（開発用）は `P001`（デモデータの中心の人）。コードの既定の `A001` は別の合成データの人なので、Compose では `P001` を既定にしている（2026-12-24）。ホストで直接動かすときは `NETWORK_COMPASS_DEVELOPMENT_PERSONA=P001` を付ける（付けないと、本人として見る画面が 401 になる）。
- 機能のスイッチ（下の 3.）は、`docker-compose.yml` で API と Web の両方に渡している（7 つすべて。2026-12-22 までは、集計と根拠ネットワークの 2 つを渡していなかった）。既定は空（**すべて無効**）。有効にするときは、起動する前にシェルか `.env` で、同じ名前の環境変数を `1` にする。

### ホストで直接（Docker の無い PC）

```
# API（services/api）
export DATABASE_URL="sqlite:///<書き込める場所>/demo.db"
alembic upgrade head
PYTHONPATH=".;../../tools/synthetic-data" python -m app.commands.demo_reset --family demo   # Windows。ほかは ":" で区切る（make demo-reset-host）
NETWORK_COMPASS_ALLOWED_ORIGINS=http://127.0.0.1:3100 python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Web（apps/web）
NETWORK_COMPASS_ALLOWED_ORIGINS=http://127.0.0.1:3100 npx next dev --hostname 127.0.0.1 --port 3100
```

- **スイッチは API と Web の両方に同じ値で渡す。** Web の中継は自分の環境変数を見て画面を出し分け、API は自分の環境変数で経路を開く。片方だけ有効にしたときの見え方は、まだ試していない。
- `NETWORK_COMPASS_ALLOWED_ORIGINS` は、書き込み（POST など）を受け付ける画面の出どころ。開く URL と一致しないと、書き込みは 403 になる。
- Web の既定の中継先は `http://127.0.0.1:8000`。別の場所にあるときは `NETWORK_COMPASS_API_INTERNAL_URL`。
- 本番の設定（`NETWORK_COMPASS_ENVIRONMENT=production`）では、本人確認が設定されるまで閉じたまま（ADR-016、fail closed）。合成環境では設定しない。

## 2. 復旧

| 症状 | 原因 | 戻し方 |
|---|---|---|
| つながりのデモ（人・交流・推薦）の数がずれた | 画面での操作（見送り・交流の記録など） | `demo_reset --family demo` で入れ直す。**入れ直すのは、つながりの元データと派生データだけ**（人・スキル・交流・関係・推薦への反応など） |
| My Network・ホーム・記録の画面が 401、または「つながりを取り戻す」が出ない | 本人が `P001` でない。または、書き込む E2E（`capture-writes`）が P018 を「再びつながった」にした後 | 本人を `P001` にする。データベースを作り直す。E2E の全体では、書き込む試験は最後に流れる（`playwright.config.ts` のプロジェクト） |
| 試験が送った依頼や、書いた記録が残っている | E2E の一部は書き込む（`dfi-screens`・`v7-flagged`・`v7-readonly`。提出した判断の依頼、取り消した支援の依頼が記録として残る）。**`demo_reset` は、DFI・チーム設計・TCI の 30 日計画・ジャーナル・成長のスタジオの記録を消さない** | データベースを作り直す。SQLite はファイルを消す。Docker は `docker compose down --volumes`。そのあと `alembic upgrade head` と `demo_reset` |
| データベースの形が古い | マイグレーションを当てていない | `alembic upgrade head`。今の head は `20261205_0022` |
| 開発サーバーで、ある API だけが 404（`{"error":{"code":"NOT_FOUND"}}`）になり、API には届いていない | `next dev` が古いルートの対応を持ったまま、汎用の中継（`app/api/*/[...path]`）に回している（2026-12-22 に 1 回起きた） | 開発サーバーを起動し直す。本番のビルドでは起きていない |
| `tsc` が `.next/dev/types` の型で失敗する | 動いている開発サーバーが書いた型 | サーバーを止めて `apps/web/.next/dev/types` を消す。`next-env.d.ts` の変更は戻す |
| 画面が「読み込みに失敗しました」 | API が止まっている、または中継先が違う | API の `/health` を見る。`NETWORK_COMPASS_API_INTERNAL_URL` を確かめる |

## 3. 機能のスイッチ（戻し方の第一の手段）

既定はすべて無効。切ると、画面は「この環境では有効になっていません」と出し、API はその機能の経路を 404 で閉じる。**データは消えない**（切っても、次に有効にしたとき同じものが見える）。

| 環境変数 | 出るもの（v7 の画面） | 保存 |
|---|---|---|
| `NETWORK_COMPASS_TCI` | チーム・案件（UI-02）、案件の 30 日計画（UI-12）、使える資産（UI-26）。探せるもの（UI-05）の資産の行のリンク | 30 日計画の表 2 つ（0019） |
| `NETWORK_COMPASS_DFI` | 判断の依頼と Brief（UI-03）、規則と委任（UI-21）、作業の計画（UI-22） | 作業の計画の表（0020）。Brief の目的・影響は依頼の中（S-1b。移行なし） |
| `NETWORK_COMPASS_DFI_ANALYTICS` | 判断の流れの集計（UI-23）。DFI が有効なときだけ | なし（読むだけ） |
| `NETWORK_COMPASS_JOURNAL` | 学びのジャーナル（UI-33） | 表 2 つ（0021） |
| `NETWORK_COMPASS_GROWTH` | 成長のスタジオ（UI-07） | 表 2 つ（0022） |
| `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH` | チーム設計の根拠ネットワーク（UI-14） | なし |
| `NETWORK_COMPASS_TSTE_V3_SCENARIOS` | チーム設計の S4〜S6、Re:Align（協働の入口 UI-08 のリンクも） | なし |

スイッチの今の状態は、環境と設定（`/admin`、UI-36）と、監査と機能の状態（`/governance`、UI-35）で読める。どちらの画面からも変えられない。

**スイッチの無い変更**（切れない。戻すときは 4.）:
- ブラウザの中だけで完結する画面: 伝え方の下書き（UI-24）、AI の出力の見直し（UI-18）、仕事の分け方（UI-32）、ルールの見直し（UI-28）、リーダーの準備（UI-19）、協働の入口（UI-08）、環境と設定（UI-36）、監査と機能の状態（UI-35）。どれも API に書き込まない。
- 外枠（ナビ・帯・メニュー。Slice 1）、ホーム（UI-01）、おすすめ（UI-13）、設定と同意（UI-10・30）、My Network の見た目の修正（UI-04）、チーム設計の画面の変更（UI-06・15・27・29）。
- 支援の依頼の目的・必要な日・取り消し（UI-27）は、既存の支援依頼の保存に、省略できる項目を足したもの（移行なし）。

## 4. 戻し方

### 4.1 全体を戻す（推奨）

v7 の前に戻すときは、タグ `pre-ui-redesign` の版をそのまま配る。

```
git switch --detach pre-ui-redesign
```

データベースは、先に 4.3 で `20261201_0018` まで戻す。**戻す前の版のコードは、v7 で足した表を知らない**ので、表が残っていても使われないが、残すかどうかは決めてから戻す（残すと、もう一度 v7 に上げたときに中身が戻る）。

### 4.2 画面を 1 つだけ戻す

- スイッチのある機能は、3. のスイッチを切る。これがいちばん安全。
- スイッチの無い画面は、その画面を足したコミットを `git revert` する。**ナビ（`features/shared/nav-model.ts`・`app-rail.tsx`・訳語・アイコン）を同じコミットで変えているので、ナビの試験（`nav-model.test.ts`・`app-rail-session.test.tsx`）も一緒に戻る。** 後から足した画面がナビの同じ場所を触っていると、競合する。1 画面だけの revert は、**まだ試していない**。

| 画面 | 足したコミット |
|---|---|
| UI-24 伝え方の下書き | 87ad5fb |
| UI-36 環境と設定 | 825aa1c |
| UI-18 AI の出力の見直し | a35a3e7 |
| UI-32 仕事の分け方 | f345455 |
| UI-28 ルールの見直し | 59928ff |
| UI-19 リーダーの準備 | 54cfeeb |
| UI-08 協働の入口（ナビの「協働」もここ） | b78c966 |

### 4.3 データベースを戻す

v7 で足したマイグレーションは 4 本。どれも表を足すだけで、既存の表は変えない。

| revision | 足す表 | 戻すと消えるもの |
|---|---|---|
| `20261202_0019` | `tci_onboarding_own_items`・`tci_onboarding_checks` | 本人が足した 30 日計画の項目とチェック |
| `20261203_0020` | `dfi_task_plans` | PL が宣言した作業の計画 |
| `20261204_0021` | `journal_entries`・`journal_audit_events` | 学びのジャーナルと、その監査 |
| `20261205_0022` | `growth_profiles`・`growth_audit_events` | 成長のスタジオと、その監査 |

```
alembic downgrade 20261201_0018   # v7 の前の head
alembic upgrade head              # もう一度 v7 に
```

- **戻すと、上の表の中身は消える。** どれも本人や PL が画面で書いたもので、`demo_reset` では作り直せない（合成データなので、失っても困らない前提）。
- 既存の保存に足した省略できる項目（DFI の依頼の目的・影響、支援の依頼の目的・必要な日・取り消した日時）は、マイグレーションが無いので、戻しても消えない。**v7 の前のコードが、これらの項目を含む記録を読めるかは、まだ試していない。** 確実に消すには、データベースを作り直す（2. の表）。

## 5. 確かめたこと（2026-12-22、Windows、合成データ）

| 何を | 結果 |
|---|---|
| Web の本番のビルド（`next build`） | 通った。v7 の新しいルートを含め、すべて生成された |
| マイグレーションの戻しと上げ直し（空の SQLite → head → `demo_reset` → 0021・0020・0019・0018 と 1 本ずつ戻す → head） | どれも成功。0018 まで戻すと、4 本で足した表は 1 つも残らない。上げ直して head（`20261205_0022`）に戻った |
| スイッチを切った画面 | 単体試験で、各画面の「有効になっていません」と、API の 404 を確かめている。E2E は、スイッチの切れた環境では自分で飛ばす |

## 6. まだ確かめていないこと

- 1 画面だけの `git revert`（4.2）。
- v7 の前のコードが、省略できる項目を含む記録を読めるか（4.3）。
- PostgreSQL での戻しと上げ直し（上の確認は SQLite）。CI の `compose-e2e` は PostgreSQL で上げる向きだけを通している。
- 実データ・実運用での手順（承認が先）。
