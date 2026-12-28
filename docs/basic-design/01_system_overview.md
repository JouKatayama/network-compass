# 01 システム概要（基本設計）

**作成日:** 2026-12-28
**対象:** ブランチ `feature/ui-redesign-v7`（詳細設計と同じ作業ツリー。基点はコミット cb01011 に、未コミットの変更 3 ファイルを含む）
**根拠の優先順:** ① コード → ② 詳細設計 [`docs/detailed-design/`](../detailed-design/README.md) → ③ `AGENTS.md` → ④ ADR（`docs/architecture/adr/`。目的と制約のため。Accepted と Proposed を区別する） → ⑤ `docs/redesign-v7/`
**データ:** 合成データだけ。実在の社員・顧客・案件のデータは扱わない。

この章は、Network Compass が **何をするシステムか、誰のためか、どこまでが範囲か、どんな制約の下にあるか** を、コードを読まなくても分かる粒度で書く。項目・行・定数の細部は詳細設計に任せ、該当する章へリンクする。書いてあるのは **いま動いているもの** で、計画中・保留・未承認のものはその旨を明記する。

---

## 1. 目的と背景

### 1.1 目的

Network Compass は、社内の **人を中心にしたネットワーキング** の道具である。社員一人ひとりが、自分のつながりを **思い出し（remember）、つなぎ直し（reconnect）、見つけ（discover）、会い（meet）、紹介する（introduce）** のを助ける（`AGENTS.md` の Product invariants）。

- 既定のグラフは **人 ↔ 人**。組織・コミュニティ・活動・スキル・案件は、人と人の関係を説明する「文脈」として扱う。
- 中途入社と新卒の **両方の新しい人** が早く社内のつながりを作れるようにする（Network Ramp）。
- 推薦や関係の状態は **決まった規則で計算し、理由を示す**。不透明な機械学習の順位付けは使わない（ADR-004 Accepted）。

v0.1 の人中心の機能に加えて、同じ画面の外枠の中に、チームの仕事を支える **境界づけられた文脈**（互いのデータを読まない独立した部分）が並んでいる。

| 文脈 | 何を支えるか | ADR の状態 |
|---|---|---|
| 人中心のネットワーキング（中核） | 自分のつながりの把握・推薦・新しい人の立ち上がり | ADR-001〜010 Accepted |
| TSTE チーム設計 | チーム編成の **人の判断** を、比べられる複数の案で支える | ADR-011・012・013・015 Accepted、ADR-016（本人確認）Proposed |
| DFI 判断の流れ | 判断を誰に頼むかを規則で分け、依頼と結果を **記録** する | ADR-018 **Proposed（未承認）**。フラグの下で実装済み |
| TCI チームの文脈 | 案件に入った人に、要点・資料・最初の 30 日を見せる | ADR-017 **Proposed（未承認）**。フラグの下で実装済み |
| Learning Journal・Growth Studio | 本人だけが読む学びの記録と成長のプロフィール | ADR-021（S-4b）・ADR-022（P-1）**Proposed（未承認）**。オーナーの指示で該当部分だけ実装 |

Proposed の ADR は **承認されていない**。コードがあるのは、オーナーの指示で「推奨案を暫定で」実装したからで、承認の代わりにはならない（各 ADR の Status 欄）。実データでの利用は、どの文脈も承認の後である。

### 1.2 これは何ではないか

次のことは、このシステムの目的ではなく、設計上も **してはならない**（`AGENTS.md` の Product / Privacy invariants、TSTE hard constraints）。

| してはならないこと | 根拠 |
|---|---|
| 人を中心性・つながりの数・ネットワークの点数・影響力・年次で順位付けする | Product invariants |
| 関係のグラフを人事評価・監視・配置の決定・営業 CRM に使う | Product invariants、HC-R3 |
| 本人の関係の強さを、管理者・上司・人事の画面や書き出しに出す | HC-R1 |
| 離職・意欲低下・成果不振などの **個人の不利益の予測** を出す | HC-R2 |
| 個人の関係のグラフを組織の指標に集めて、上司の監視の道具にする | HC-R4 |
| Teams・メールの本文、文字起こし、音声、GPS、Bluetooth の近接を取り込む | Privacy invariants |
| 人の総合点・適性点・成功確率・人同士の順位を出す（チーム設計で） | HC-T1 |
| 人事・配置のシステムに書き込む、「配置を確定する」操作を置く | HC-T5 |
| 「データが無い」ことを「関係が弱い」証拠として扱う | Product invariants |

AI（自動処理）に関しては `docs/product/ai-design-principles.md` の 4 原則に従う: ① 案を出すのは機械、決めるのは人。取り消せない自動の操作はしない ② 個人を評価・予測しない ③ 不確かさを正直に出し、推薦には必ず根拠を付ける ④ 取り消せる行動を「軽い → 中 → 重い」の順に出す。

---

## 2. 対象範囲

### 2.1 範囲内（いま動いているもの）

画面は URL と v7 の ID（UI-xx）で示す。ページは全部で 37 本（[05 の 2 章](../detailed-design/05_web_foundation.md)）。

| 機能領域 | 主な画面 | 中身の要約 | 詳細設計 |
|---|---|---|---|
| **NET** 人中心のネットワーキング | `/`（UI-01）、`/network`（UI-04）、`/network/health`、`/people`（UI-05）、`/people/[personId]`、`/recommendations`（UI-13）、`/scout`、`/connect`、`/ramp`、`/settings`（UI-10）、`/settings/privacy`（UI-30） | 交流の記録から関係の状態を計算し、自分を中心にしたグラフ、推薦、Ramp、ネットワークの状態、検索、公開範囲と同意を出す | [01](../detailed-design/01_backend_core.md)、[06](../detailed-design/06_web_network_screens.md) |
| **TSTE** チーム設計 | `/tste/scenarios`（UI-06。UI-14・UI-15・UI-27 を含む）、`/tste/replanning`、`/tste/capacity`（UI-29）、`/tste/decisions`、`/tste/projects`、`/tste/overview`、`/tste/me`、`/tste/audit`、`/tste`（ロール別に転送）、`/project`（`/tste/scenarios` へ転送） | 合成データセットから、目的の違う複数のチーム案を決定的に作って並べ、人が比べて選ぶ。判断・確認・Override の記録、本人の希望と支援の申し出 | [03](../detailed-design/03_tste_backend.md)、[07](../detailed-design/07_web_team_design_screens.md) |
| **DFI** 判断の流れ | `/dfi`（UI-03）、`/dfi/policies`（UI-21）、`/dfi/continuity`（UI-22）、`/dfi/analytics`（UI-23） | 判断依頼を規則で L1〜L4 に分け、担当のロールがレビューし、結果を「記録」する。正式な承認ではない | [04 第1部](../detailed-design/04_dfi_tci_journal_growth_backend.md)、[08](../detailed-design/08_web_work_and_growth_screens.md) |
| **TCI** チームの文脈 | `/tci`（UI-02、UI-12 を含む）、`/tci/assets`（UI-26） | 所属する案件の要点（5 ブロック）、資料の推薦と理由、反応、最初の 30 日、再利用できる資産 | [04 第2部](../detailed-design/04_dfi_tci_journal_growth_backend.md)、[08](../detailed-design/08_web_work_and_growth_screens.md) |
| **GRW** 本人の成長 | `/growth/journal`（UI-33）、`/growth`（UI-07） | 本人だけが読み書きする学びの記録と成長のプロフィール。書き出しと全消去ができる | [04 第3・4部](../detailed-design/04_dfi_tci_journal_growth_backend.md)、[08](../detailed-design/08_web_work_and_growth_screens.md) |
| **GOV** 統制 | `/governance`（UI-35）、`/admin`（UI-36） | 各文脈の監査の閲覧と機能の状態（読むだけ）、環境の前提と設定の一覧（読むだけ） | [08](../detailed-design/08_web_work_and_growth_screens.md) |
| **DRF** 下書きの道具 | `/collaboration`（UI-08）、`/collaboration/communication`（UI-24）、`/collaboration/leadership`（UI-19）、`/team-improvement/rules`（UI-28）、`/growth/review`（UI-18）、`/team-design/work`（UI-32） | 決まった型に本人が書き込み、下書きをコピーする。ブラウザの中だけで動き、**保存・送信・AI なし** | [08](../detailed-design/08_web_work_and_growth_screens.md) |
| **CMN** 共通 | 全画面の外枠・左のナビ・合成データの帯、ログイン（`/api/session/*`）、中継（`/api/**`） | 外枠、本人確認、BFF の中継 | [02](../detailed-design/02_platform_and_data.md)、[05](../detailed-design/05_web_foundation.md) |

画面のほかに、範囲内に入るもの:

- 運用コマンド 9 本（デモデータの入れ直し、OpenAPI の書き出し、保持期間を過ぎた記録の削除、DFI の規則の写しの検査、推薦の効果の測定、TSTE のログインと人の対応づけ など。[02 の 8 章](../detailed-design/02_platform_and_data.md)）。
- 合成データの生成器（`tools/synthetic-data/`）。
- 推薦の効果の測定（IRA、ADR-019 **Proposed**）の **純粋な中核** と、推薦一覧・交流記録の要求の中で動く測定の入口。鍵と割合が設定されたときだけ動き、API のルート・画面は無い。

### 2.2 範囲外（作らない・入っていない）

| 項目 | 状態 |
|---|---|
| 実データ（実在の社員・案件） | 使わない。TSTE は ADR-011 で「HR・Privacy・Legal・Security・データの持ち主の承認まで合成データのみ」。他の文脈も各 ADR の承認が前提 |
| 外部の仕組みとの接続（人事・配置、Teams・メール・カレンダー、学習の記録、勤怠、通知の配信、SharePoint） | すべて **未接続**。`/admin` にもそう出す（D43）。DFI は境界の試験で `smtplib`・`httpx`・`teams`・`webhook` などの語を禁止している |
| 実際の IdP との接続 | OIDC の仕組みは偽の IdP で通し検証済みだが、実際の IdP にはつないでいない（ADR-016 Proposed） |
| 人中心の機能（NET）の本番の本人確認 | 無い。本番モードでは NET の API は常に 401。DR-06 の決定待ち |
| 機能スイッチを画面から切り替える操作、変更申請の仕組み | 無い（環境変数だけ。`/admin` は読むだけ） |
| 通知ベル、ヘッダーの検索窓、知識・案件の横断検索 | 無い（D21、2026-12-02 のオーナー決定） |
| 紹介の依頼の送信 | 人物ページのボタンは無効（「近日対応予定」） |
| 機微な相談の分離（ADR-014） | 設計方針だけ Accepted。実装は G1 承認と DR-06 の後 |
| チームで共有する記録（ADR-023 Proposed） | 未承認のため、保存・API・画面は作らない |

### 2.3 計画中・保留（v7 の画面対応表より）

[`docs/redesign-v7/02_screen_map.md`](../redesign-v7/02_screen_map.md) で、まだコードが無いもの。

| ID | 画面（推奨ルート） | 状態 |
|---|---|---|
| UI-09 | Sustainability `/team-improvement` | planned |
| UI-11 | Professional Context Profile（`/people/[personId]` の公開職務プロフィール） | planned。ページ自体はあるが、公開職務プロフィールは無い。Slice 7 は保留 |
| UI-16 | Re:Align Workspace `/collaboration/realign` | planned（TSTE の S6 として一部あり） |
| UI-17 | Responsible Challenge Canvas `/growth/challenges/[id]` | planned |
| UI-20 | Enterprise Learning & ROI `/insights` | planned |
| UI-25 | Career Architecture Studio `/growth/career` | planned |
| UI-34 | Team Agreement `/collaboration/agreement` | planned（チームで共有する保存が要り、ADR-023 が未承認。`/collaboration` は「承認待ち」と出すだけ） |
| UI-31 | Career Partner Workspace | **HOLD。作らない** |

ADR-022 の本人専用の画面のうち、承認が伝えられたのは P-1（Growth Studio）だけで、ほかは未承認のためコードが無い。

---

## 3. 利用者とロール

### 3.1 利用者（ペルソナ）

| 利用者 | 目的 | 主に使う領域 |
|---|---|---|
| 一般の社員（メンバー） | 自分のつながりを思い出し・深め・広げる。自分の学びを記録する | NET、GRW、DRF |
| 新しく入った人（新卒・中途の両方） | 最初の 1 年で社内のつながりを作る（Network Ramp）。案件の最初の 30 日をつかむ | NET（`/ramp`、ホーム）、TCI |
| 案件のメンバー | 所属案件の要点・資料・資産を知る。判断を依頼する。チーム案への確認に答え、支援を申し出る | TCI、DFI、TSTE（`/tste/me`） |
| PL（案件リーダー）・スタッフィングの担当 | チーム案を比べて選ぶ。判断依頼をレビューし、判断待ちの間の作業を計画する | TSTE、DFI |
| 人事（tno_hr） | 案件の概要と指標を読む（人の評価には使えない） | TSTE（`/tste/projects`、`/tste/overview`） |
| スポンサー・同僚のレビュアー | 担当の判断依頼をレビューし、記録する。集計を読む（スポンサー） | DFI |
| 管理者 | 監査と機能の状態を読む。**個人の関係のグラフや本人専用の記録は読めない** | GOV、各文脈の監査 |
| プロダクトオーナー・レビュアー・開発者 | 合成データの上で機能を確かめる | 全体（デモのロール切り替え） |

デモで使う合成の人: Compose と CI の既定は `P001`（demo 家族 250 人の 1 人）、コードの既定は `A001`（accenture 家族 40 人の 1 人）。新卒の例が `P201`、中途の例が `P202`（[02 の 9 章](../detailed-design/02_platform_and_data.md)）。

### 3.2 文脈ごとのロールと、できること（要約）

詳しい権限表は、TSTE が [03 の 2 章](../detailed-design/03_tste_backend.md)、DFI・TCI・Journal・Growth が [04](../detailed-design/04_dfi_tci_journal_growth_backend.md) の各「権限」。v7 で増えた権限の要約は [`docs/redesign-v7/05_permissions_and_privacy.md`](../redesign-v7/05_permissions_and_privacy.md)。

**NET（中核）— ロールなし、本人だけ**

| ロール | できること |
|---|---|
| （本人） | 自分のグラフ・推薦・関係の状態・Ramp・ネットワークの状態を見る。交流を記録する。推薦を外す・後で・関係なしにする。スキルの公開と、プロフィール閲覧の共有に同意する。公開された情報の範囲で人を探す |

管理者のロールは無く、他人のグラフを見る口も無い。本人は「現在の人」1 人で、開発時はペルソナ（既定 `P001`／`A001`）で決まる。

**TSTE チーム設計 — 5 ロール**

| ロール | できること | 使える画面 |
|---|---|---|
| `pl` | データセットと案件を見る、チーム案を作る・再計算する、判断と Override を記録する、確認する、支援を依頼する、Role Card を直す、書き出す、指標を見る | scenarios, replanning, capacity, decisions, projects, overview |
| `staffing` | `pl` と同じ | 同上 |
| `member` | 自分の希望・支援の申し出を管理する、届いた支援依頼に答える、自分に関わる判断を確認する | me |
| `tno_hr` | 案件の概要と指標を見る（チーム案・判断は見られない） | projects, overview |
| `admin` | TSTE の監査を見る（チーム案・案件は見られない） | audit |

**DFI 判断の流れ — 5 ロール**

| ロール | できること |
|---|---|
| `member` | 判断依頼を作る・出す・取り下げる・出し直す、自分の依頼を見る、規則を見る |
| `pl` | member の操作に加えて、担当の依頼をレビュー（情報の依頼・合意の記録・見送りの記録）、委任を見る、集計を見る、判断待ちの作業を計画する |
| `peer_reviewer` | member の操作に加えて、担当の依頼をレビュー、委任を見る |
| `sponsor` | peer_reviewer の操作に加えて、集計を見る |
| `admin` | DFI の監査を見るだけ（依頼そのものは見られない） |

レビューできるのは、規則が決めた担当のロールか、有効な委任を持つ人だけで、自分の依頼はレビューできない。L4 は誰もレビューできない（正式な手続きへ）。

**TCI チームの文脈・Learning Journal・Growth Studio — 2 ロール**

| 文脈 | `member` | `admin` |
|---|---|---|
| TCI | 自分が所属する案件の要点・推薦・理由・資産・最初の 30 日を見る。自分の反応・表示設定・30 日のチェックを書く | TCI の監査を見るだけ |
| Learning Journal | 自分の記録を読む・書く・書き出す・消す | Journal の監査を見るだけ（記録は読めない） |
| Growth Studio | 自分のプロフィールを読む・書く・書き出す・消す | Growth の監査を見るだけ（プロフィールは読めない） |

TCI に PL・リードのロールは無い。所属の外の案件は「無い」と同じ扱い（404）。Journal・Growth は他人を指定する口が無い。

**GOV・DRF・CMN**

- GOV の `/governance` は各文脈の監査を `admin` として読み、`/admin` は環境変数の状態を読むだけ。書き込みは無い。
- DRF は API を呼ばないので、ロールの区別は無い。
- 監査は、どの文脈も「許可」「拒否」の両方を、操作の前に 1 件ずつ記録する。監査に入るのは決まったコード語だけで、自由記述は入らない。

---

## 4. 業務の全体像

### 4.1 6 つの機能領域

業務の領域は NET・TSTE・DFI・TCI・GRW・DRF の 6 つで、それを GOV（統制）と CMN（共通）が支える。

| 領域 | 利用者の問い | 典型の流れ |
|---|---|---|
| NET | 「誰と最近話していないか」「誰とつながるとよいか」 | ホームで推薦を見る → `/network` のグラフで人を選ぶ → 人物ドロワーで経緯を見る → 接点を記録する → 関係の状態が計算し直される |
| TSTE | 「この案件のチームをどう組むか」 | 案件と Role Card を確かめる → チーム案（S1〜S6）を作る → 目的ごとの指標と制約の結果を並べて比べる → 判断を記録する → メンバーが確認する |
| DFI | 「この判断は誰が決めるのか、待つ間に何ができるか」 | 依頼を下書き → 提出（規則で L1〜L4 に分類） → 担当がレビュー（情報の依頼・エスカレーション） → 合意／見送りを記録 |
| TCI | 「入った案件の要点と、まず読むものは何か」 | 所属案件を選ぶ → 要点の 5 ブロックを読む → 推薦された資料と理由を見る → 最初の 30 日をチェックする |
| GRW | 「自分は何を学び、次に何をするか」 | 学びの記録を書く → 成長のプロフィールを更新する → 必要なら書き出す・全部消す |
| DRF | 「伝え方・1on1・ルール案・仕事の分け方を整理したい」 | 型を選ぶ → 項目を埋める → 下書きをコピーして、外の手段で人に渡す |

### 4.2 利用者の動き

```mermaid
flowchart TB
  subgraph CMN["CMN 共通: 外枠・左のナビ・合成データの帯・ログイン"]
    HOME["ホーム /（UI-01）<br/>推薦・気づき・Ramp・最近の動き<br/>作業ハブ（TCI・DFI が有効なとき）"]
  end

  subgraph NET["NET 人中心のネットワーキング"]
    NW["/network グラフ（UI-04）"] --> PD["人物ドロワー / 人物ページ"]
    PD --> LOG["接点の記録"]
    REC["/recommendations（UI-13）"]
    DIS["/people・/scout・/connect（UI-05）"]
    RAMP["/ramp"]
    SET["/settings・/settings/privacy（UI-10・30）"]
  end

  subgraph TSTE["TSTE チーム設計"]
    SC["/tste/scenarios（UI-06）"] --> DEC["/tste/decisions"]
    DEC --> ME["/tste/me（確認・支援）"]
    RP["/tste/replanning"]
    CAP["/tste/capacity（UI-29）"]
  end

  subgraph DFI["DFI 判断の流れ（スイッチ）"]
    D1["/dfi（UI-03）"] --> D2["/dfi/continuity（UI-22）"]
    D3["/dfi/policies（UI-21）"]
    D4["/dfi/analytics（UI-23）"]
  end

  subgraph TCI["TCI チームの文脈（スイッチ）"]
    T1["/tci（UI-02・12）"] --> T2["/tci/assets（UI-26）"]
  end

  subgraph GRW["GRW 本人の成長（スイッチ）"]
    G1["/growth/journal（UI-33）"]
    G2["/growth（UI-07）"]
  end

  subgraph DRF["DRF 下書きの道具（保存なし）"]
    C0["/collaboration（UI-08）"] --> C1["伝え方・リーダーの準備・ルールの見直し"]
    R1["/growth/review（UI-18）"]
    W1["/team-design/work（UI-32）"]
  end

  subgraph GOV["GOV 統制（読むだけ）"]
    GV["/governance（UI-35）"] --> AD["/admin（UI-36）"]
  end

  HOME --> NW & REC & RAMP
  HOME -. 作業ハブ .-> T1 & D1
  NW --> DIS
  T2 -. 資産 .-> DIS
  SC -. 支援の申し出は本人申告のみ .-> ME
  C0 -. S6 が有効なとき案内 .-> SC
```

- 左のナビは 4 つのグループに分かれる: **ワークスペース**（ホーム、チーム・案件、判断・業務継続、協働）、**つながりを探す**（マイネットワーク、人・知識を探す）、**チームづくり**（チーム設計、成長のスタジオ、学びのジャーナル、AI の出力の見直し）、**設定**（監査と機能の状態、公開・設定）。スイッチが切れている文脈の項目は出ない（[05 の 5 章](../detailed-design/05_web_foundation.md)）。
- `/ramp` はナビに無く、ホームからだけ行ける。
- 領域の間でデータは流れない。たとえば TSTE は NET の関係データを読まず（HC-T2）、支援の候補は本人が申し出た `SupportOffer` だけから作る。ホームの作業ハブや Discovery から TCI・DFI に行けるのは **画面のリンク** で、データの受け渡しではない。

---

## 5. システム構成

### 5.1 論理構成

```mermaid
flowchart LR
  B["ブラウザ<br/>Next.js の画面（React）<br/>TanStack Query"]
  subgraph WEB["Next.js サーバー"]
    PG["ページ 37 本<br/>app/** ・ features/**"]
    BFF["中継（BFF）/api/**<br/>許可表・Origin 確認・本人の転送"]
    SS["/api/session/*<br/>OIDC ログイン"]
    FT["/api/&lt;ctx&gt;/features<br/>スイッチの値"]
  end
  subgraph API["FastAPI（モジュラーモノリス）/api/v1"]
    CORE["中核 NET<br/>（常時）"]
    TS["TSTE<br/>（常時。一部スイッチ）"]
    DF["DFI（スイッチ）"]
    TC["TCI（スイッチ）"]
    JR["Journal（スイッチ）"]
    GR["Growth（スイッチ）"]
    IRA["IRA 測定<br/>（ルートなし）"]
  end
  DB[("データベース<br/>PostgreSQL 17 / 開発は SQLite")]
  IDP["IdP（OIDC）<br/>実接続はまだ無い"]
  CMD["運用コマンド<br/>python -m app.commands.*"]

  B -->|"同じオリジン"| PG
  B -->|"fetch /api/**"| BFF
  B -->|"302"| SS
  SS -->|"認可コード + PKCE"| IDP
  BFF -->|"サーバー間 HTTP"| CORE & TS & DF & TC & JR & GR
  CORE --- IRA
  CORE & TS & DF & TC & JR & GR & IRA --> DB
  API -. "JWKS（OIDC のとき）" .-> IDP
  CMD --> DB
```

- ブラウザは API を直接呼ばない。画面は同じオリジンの `/api/**` を呼び、BFF がサーバー側から FastAPI に転送する。
- 外枠（左のナビ）は各画面が自分で置き、全画面の先頭に「合成データ / Shadow Mode / 正式な社内システム未接続」の帯が出る。
- 文脈ごとのデータは別の表の島にある（中核 19 表、TSTE 9、DFI 4、TCI 5、Journal 2、Growth 2、IRA 3。合わせて 44 表。[02 の 6 章](../detailed-design/02_platform_and_data.md)）。文脈の表は、ほかの文脈の表を外部キーで指さない。

### 5.2 配置の形

| 形 | Web | API | DB | 本人確認 | 用途 |
|---|---|---|---|---|---|
| ホストでの開発（`dev.ps1`） | `next dev`（開発モード） | `uvicorn --reload`（development） | SQLite のファイル（`create_all` で作る。Alembic なし） | 全文脈 demo | 日常の開発。全画面が動く |
| Docker Compose（`docker compose up`） | `next start`（**本番モード**のイメージ） | uvicorn（development。起動時に `alembic upgrade head`） | PostgreSQL 17 | Web が本番モードなので、demo の本人ヘッダーを中継しない | 通しの確認。**文脈の画面（TSTE・DFI など）は 401 になり、データが出ない**（設計どおり） |
| CI（GitHub Actions） | frontend ジョブ: 型の生成の差分・整形・lint・型検査・Vitest・ビルド | backend ジョブ: 整形・lint・mypy（strict）・pytest・OpenAPI の差分・合成データ・Alembic・デモの入れ直し 2 回・投影の審査データの差分・`alembic check` | PostgreSQL 17（サービス） | — | すべての PR と `main` への push |
| CI の compose-e2e ジョブ | Compose 上で Playwright の E2E | 同左 | 同左 | 同左 | 画面の通し試験 |
| 本番（想定） | 本番モード | `NETWORK_COMPASS_ENVIRONMENT=production` | PostgreSQL | OIDC だけ。未設定の文脈は閉じる | **まだ運用していない**。NET は本番の本人確認の経路が無い |

```mermaid
flowchart LR
  subgraph Host["ホストの開発（dev.ps1）"]
    HW["next dev :3000"] --> HA["uvicorn :8000"] --> HS[("SQLite")]
  end
  subgraph Compose["Docker Compose"]
    CW["web: next start :3000<br/>NODE_ENV=production"] --> CA["api: uvicorn :8000<br/>development"] --> CD[("db: postgres:17-alpine")]
  end
  subgraph CI["GitHub Actions"]
    J1["frontend"]
    J2["backend<br/>+ PostgreSQL 17"]
    J3["compose-e2e<br/>Compose + Playwright"]
  end
```

起動・ヘルスチェック・環境変数の全一覧は [02 の 2・3・10 章](../detailed-design/02_platform_and_data.md)。

---

## 6. 方式設計

### 6.1 モジュラーモノリスと境界

- API は **1 つのプロセス** で、中に文脈（中核・TSTE・DFI・TCI・Journal・Growth）が並ぶ（ADR-003 Accepted）。マイクロサービスへの分割はしない。
- 文脈は互いのコードと表を読まない。これを **試験で守る**: 文脈の本体は自分の文脈と外部ライブラリだけを import でき、文脈をつなぐのは組み立ての根（`main.py`・`router.py`）とアダプタだけ（`test_context_boundaries.py`）。さらに文脈ごとに禁止語の試験があり、たとえば TSTE のソースは `relationship_strength` を含めない（HC-T2）、DFI は外部送信のライブラリ名を含めない。
- IRA（推薦の効果の測定）も島として隔離し、import してよい場所を試験で限っている（[02 の 10 章](../detailed-design/02_platform_and_data.md)）。

### 6.2 層

バックエンドは `api → application → domain → infrastructure` の順に依存する（`AGENTS.md` の Layering）。

| 層 | 役割 |
|---|---|
| api（FastAPI のルーター） | HTTP の入口、本人とロールの確定、エラーの形の統一 |
| application | ユースケース。認可と監査（AccessGate）、リポジトリは Protocol で受ける |
| domain | 純粋な規則と計算（関係の計算、推薦、Ramp、制約の評価、状態遷移）。FastAPI・SQLAlchemy に依存しない |
| infrastructure | SQLAlchemy のリポジトリとストア |

業務の規則を React の部品や FastAPI のルーターに置かない、が原則。ただし中核の一部のルーター（ネットワークの状態、スカウト など）は、リポジトリを直接読んでその場で集計している（[01 の 1 章](../detailed-design/01_backend_core.md)）。

データの流れは **事実 → 派生 → 画面用の読み取りモデル**。交流イベント（`InteractionEvent`）などの事実が正本で、関係プロファイル・推薦・ネットワークの状態は計算し直せる派生データ（ADR-005 Accepted）。合成データの「期待される関係の状態」は検査用の目録で、データベースには入れない。

### 6.3 決定的で説明できる計算（機械学習なし）

| 計算 | 方式 | 根拠 |
|---|---|---|
| 関係の状態・強さ・活性 | 交流の種類ごとの重みと半減期による規則の計算（`relationship-v1` の定数） | ADR-004・005 |
| 推薦（RECONNECT・DISCOVER・INVESTMENT） | 規則と理由コード。理由の文を必ず付ける | ADR-004、ADR-020（Proposed。並びと文言の R-1〜R-5 を PO が承認と伝え実装） |
| グラフの投影 | NetworkX。1-hop 24 人・2-hop 12 人・展開 8 人・可視 60（ソフト）／80（ハード） | ADR-006 |
| TSTE のチーム案 | 決定的な有界の深さ優先探索とパレートの絞り込み。総合点にしない。説明はテンプレート（LLM なし）。OR-Tools・CP-SAT は不承認 | ADR-012 |
| DFI の分類 | 規則の写し（版つき）による分類。リスクがあれば必ず L4 | ADR-018（Proposed） |
| TCI の推薦 | 出典つきの規則。理由を説明できる | ADR-017（Proposed） |
| 合成データ | シードからの決定的な生成（乱数の状態を使わない） | — |

同じ入力なら同じ出力になる。TSTE は各実行の入力のスナップショット・規則の版・シードを保存して再現できる（HC-T7）。

### 6.4 機能のスイッチ

スイッチは環境変数で 7 つ。無効のとき、API はその経路を **登録しない**（404）。Web は `/api/<ctx>/features` で同じ環境変数を読み、ナビの項目と画面の中身を出し分ける。

| スイッチ（環境変数） | 有効にするもの | 既定 |
|---|---|---|
| `NETWORK_COMPASS_TSTE_V3_SCENARIOS` | TSTE の S4〜S6 のシナリオ | 無効 |
| `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH` | TSTE の根拠ネットワーク（Capability Graph）と補完の計画 | 無効 |
| `NETWORK_COMPASS_DFI` | DFI 全体 | 無効 |
| `NETWORK_COMPASS_DFI_ANALYTICS` | DFI の集計（DFI も有効のときだけ） | 無効 |
| `NETWORK_COMPASS_TCI` | TCI 全体 | 無効 |
| `NETWORK_COMPASS_JOURNAL` | Learning Journal | 無効 |
| `NETWORK_COMPASS_GROWTH` | Growth Studio | 無効 |

**TSTE の基本の経路と中核（NET）にはスイッチが無く、いつも登録される。** S1〜S3 はいつも作れる。スイッチを画面から切り替える操作は無い。

### 6.5 本人確認: demo と OIDC、閉じる側に倒す

本人の決め方は 2 系統ある（[02 の 4 章](../detailed-design/02_platform_and_data.md)）。

| 系統 | 本番以外 | 本番 |
|---|---|---|
| 中核（NET） | 開発用ペルソナ（ヘッダーか既定値） | **常に 401**（本番の経路が無い。DR-06 待ち） |
| 文脈（TSTE・DFI・TCI・Journal・Growth） | 方式を設定しなければ **demo**（画面が送るロールと操作者のヘッダーを信じる） | **OIDC だけ**。設定しなければその文脈は 401 |

閉じる側に倒す決まり（fail-closed）:

- 本番で demo を設定すると、API は起動しない。
- 本番で OIDC を設定して署名の検証先（JWKS）が無い、仮名化の鍵が短い、issuer・audience が空、のどれかなら起動しない。
- Web も本番モードでは demo の本人ヘッダーを中継せず、401 を返す。
- OIDC では、IdP の `sub` を鍵つきハッシュで **仮名** にし、生の ID はアプリに入れない。ロールは IdP のグループを環境変数の対応表で変換して決める。
- Web のログインは認可コード＋PKCE。セッションはアクセストークンを httpOnly の Cookie に入れるだけで、更新トークン・アイドルでの失効・IdP 側での失効は無い（ADR-016 Proposed の段階 3 まで）。

### 6.6 中継（BFF）: 許可表と Origin 確認

- 文脈ごとの中継は **許可表** にある経路とメソッドだけを通し、ほかは 404。
- 状態を変える要求（GET・HEAD・OPTIONS 以外）は、`Origin` ヘッダーが自分のオリジンか `NETWORK_COMPASS_ALLOWED_ORIGINS` に完全一致しないと 403。
- 本人の転送: OIDC なら Cookie のトークンを `Authorization: Bearer` にして送る（操作者のヘッダーは送らない）。demo（本番以外）ならブラウザの申告をそのまま送る。
- API に届かないときは 502 `NETWORK_UNAVAILABLE`。API の成功・失敗はそのまま返す。エラーの本文は全体で `{ error: { code, message, requestId } }` の形にそろえる。

### 6.7 OpenAPI の契約

- API の型の正本は FastAPI が出す OpenAPI で、`packages/contracts/openapi.json` にコミットする（ADR-009 Accepted）。Web の型は `@hey-api/openapi-ts` でそこから生成し、CI が差分の無いことを確かめる。
- ただし、書き出しは起動時のスイッチで登録された経路だけを書くので、コミット済みの契約には **DFI・TCI・Journal・Growth・Capability Graph の経路が入っていない**。これらの Web の型は手書き（[02 の 12 章](../detailed-design/02_platform_and_data.md)）。

### 6.8 合成データ

- 中核は合成データの生成器で作る（demo 家族 250 人、edge_cases、accenture 家族 40 人）。生成物には本文・音声・GPS などの鍵が一つも無いことを検査する。
- TSTE・DFI・TCI は、それぞれのコードの中に合成のデータセット（フィクスチャ）を持ち、データベースには利用者の操作の記録（判断・確認・反応・監査など）だけが入る。
- 画面には合成の名前（メンバーA、サンプル案件01 など）と、合成データ・Shadow Mode の帯とタグを出す。

### 6.9 画面の約束

- デスクトップ優先（ADR-007）、暗い配色が既定（ADR-008）。グラフは Sigma.js と Graphology（ADR-002）。
- グラフは利用者の頭の中の地図を保つ: クリックのたびに全体を並べ直さない。ノードの大きさは今の関連度で、職位ではない。線の太さは関係の強さ、線の濃さは今の活性。休眠は破線・薄く、2-hop は点線・控えめ。詳しい中身はグラフの上ではなく人物ドロワーに出す。
- 日本語と英語を切り替えられる（一部の画面は日本語だけ）。

---

## 7. 技術スタック

版は `package.json`・`apps/web/package.json`・`services/api/pyproject.toml`・各 Dockerfile・`docker-compose.yml`・`.github/workflows/ci.yml` のもの。

### 7.1 フロントエンド（`apps/web`）

| 技術 | 版 | 用途 |
|---|---|---|
| Node.js | 24（`>=24 <25`。イメージは `node:24-bookworm-slim`） | 実行環境 |
| pnpm | 10.34.5（`>=10 <11`） | パッケージ管理（モノレポ） |
| Next.js | 16.3.0 | 画面と中継（App Router、Route Handler） |
| React / React DOM | 19.2.8 | 画面 |
| TypeScript | 6.0.3 | 言語 |
| TanStack Query | 5.101.4 | データの取得とキャッシュ |
| Sigma.js | 3.0.3 | グラフの描画 |
| Graphology | 0.26.0 | グラフのデータ構造 |
| @hey-api/openapi-ts | 0.99.0 | OpenAPI からの型の生成 |
| Vitest | 4.1.10 | 単体試験 |
| React Testing Library | 16.3.2（`@testing-library/react`） | 部品の試験 |
| jsdom | 30.0.1 | 試験の DOM |
| ESLint | 9.39.5（`eslint-config-next` 16.3.0） | lint |
| Prettier | 3.9.6 | 整形 |
| Playwright | 1.61.1 | E2E 試験 |

### 7.2 バックエンド（`services/api`）

| 技術 | 版 | 用途 |
|---|---|---|
| Python | 3.13（`>=3.13,<3.14`。イメージは `python:3.13-slim-bookworm`） | 言語 |
| uv | 0.11.16 | パッケージ管理 |
| FastAPI | 0.139.2 | API |
| Uvicorn | 0.51.0 | ASGI サーバー |
| Pydantic | 2.13.4 | 入出力の型と検証 |
| SQLAlchemy | 2.0.51 | データベースの操作 |
| Alembic | 1.18.5 | マイグレーション（22 本） |
| psycopg（binary） | 3.3.4 | PostgreSQL のドライバー |
| NetworkX | 3.6.1 | グラフの計算 |
| PyJWT（crypto） | 2.15.1 | OIDC のトークンの署名検証（ADR-016 Proposed の一部） |
| pytest | 9.1.1 | 試験 |
| mypy | 2.3.0（strict） | 型検査 |
| Ruff | 0.15.22 | 整形と lint |

### 7.3 データと実行環境

| 技術 | 版 | 用途 |
|---|---|---|
| PostgreSQL | 17（`postgres:17-alpine`、digest 固定） | Compose・CI・本番想定 |
| SQLite | Python 標準 | ホストの開発と一部の試験 |
| Docker Compose | — | db・api・web の 3 サービス |
| GitHub Actions | — | CI（frontend・backend・compose-e2e） |

---

## 8. 前提条件・制約

### 8.1 製品の不変条件（`AGENTS.md`）

- 既定のグラフは人 ↔ 人。組織などは文脈。
- 人を中心性・つながりの数・点数・影響力・年次で順位付けしない。
- データが無いことを、関係が弱い証拠にしない。
- 新しく入った人は新卒と中途の両方。
- 推薦と関係の状態は決定的で説明できる。不透明な ML の順位付けをしない。

### 8.2 プライバシーの不変条件

| ID | 内容 |
|---|---|
| — | 個人の関係のグラフは本人にだけ見え、管理者には見えない |
| — | 見える範囲はサーバー側で守る。画面で隠すことに頼らない |
| — | Teams・メールの本文、文字起こし、私的な音声、GPS、Bluetooth の近接を取り込まない・出さない |
| — | 活動・関心は、本人が宣言し、公開範囲が許すときだけ使う |
| HC-R1 | 関係の強さは本人だけのもの。管理者・上司・人事の画面や、評価・配置の書き出しに出さない |
| HC-R2 | グラフから個人の不利益（離職リスク・意欲低下・成果不振など）を予測しない |
| HC-R3 | ここで記録した交流を、人事評価・業績評価・雇用の判断に流さない |
| HC-R4 | 個人の関係のグラフを組織の指標に集めない。上司の監視の道具にしない |

### 8.3 TSTE の制約（HC-T1〜T7）

| ID | 内容 | コードでの守り方（要約） |
|---|---|---|
| HC-T1 | 人の総合点・適性点・成功確率・人同士の順位を出さない | 目的ごとの指標を横に並べる。総合点の項目が無い |
| HC-T2 | 関係データを読まない | `app/tste/` の import と禁止語を試験で縛る。支援の候補は本人が申し出た Offer だけ |
| HC-T3 | 保護属性（年齢・性別・国籍など）と、ログからの性格・感情の推定を持たない | 型に該当する項目が無い |
| HC-T4 | 未確認の根拠は「適格」でも「不適格」でもなく「確認待ち」。Hard 制約の違反は高い点で相殺しない | 制約の評価は Hard の違反があれば案にしない |
| HC-T5 | 人事・配置への書き込み経路を持たない。「配置を確定」操作を置かない。AI の出力は提案。Override の理由を保存する | 判断は「記録」。書き込み経路が無いことを試験で確かめる |
| HC-T6 | Will・キャリア・働き方のデータは本人が目的を決めて公開したときだけ使う。非公開を不利にしない。支援は承諾後に数える | 公開範囲の目的で絞る |
| HC-T7 | 実行ごとに入力のスナップショット・規則の版・シードを保存する。実行・閲覧・Override・判断を監査に残す | スナップショットのハッシュと監査表 |

MVP0（TSTE）は 100% 合成データ。実在の人のデータは、HR・Privacy・Legal・Security・データの持ち主の承認まで使わない（ADR-011）。

### 8.4 承認済みの技術と、使ってはいけない技術

- **承認済み（v0.1）:** Next.js、React、TypeScript、Sigma.js、Graphology、TanStack Query／FastAPI、Python、Pydantic、SQLAlchemy 2.x／PostgreSQL、Alembic／NetworkX／Vitest、React Testing Library、pytest、Playwright／Docker Compose／FastAPI の OpenAPI。
- **承認された ADR なしに足さない:** Neo4j、Redis、Kafka・RabbitMQ、Kubernetes、GraphQL、ベクトルデータベース、エージェントのフレームワーク、マイクロサービスへの分割。
- TSTE の探索は決定的な純 Python。OR-Tools・CP-SAT は不承認（ADR-012）。TSTE の説明に LLM を使うことも不承認。

### 8.5 規模の制約

- 中核のリポジトリは、要求のたびに人・スキル・交流の **全行を読む** 作りで、部署単位のパイロット（**〜500 人**）を想定している。人数にほぼ比例して遅くなる（目安: 〜300 人で 100ms 未満、〜1,000 人で 200〜500ms、3,000 人以上で 1 秒〜）。
- 全社展開（数万人）が決まったときに、`docs/architecture/scaling.md` の Phase 1〜3 を行う。新しいリポジトリのメソッドを足すときは、全行を読んでいないかを確かめ、`WHERE`・`LIMIT` を SQL 側に入れることを考える（`AGENTS.md`）。

### 8.6 ADR の状態

| ADR | 題 | 状態 |
|---|---|---|
| 001 | PostgreSQL を先に、Neo4j なし | Accepted |
| 002 | Sigma.js | Accepted |
| 003 | モジュラーモノリス | Accepted |
| 004 | 規則による推薦 | Accepted |
| 005 | 交流イベントを正本に | Accepted |
| 006 | グラフの投影 | Accepted |
| 007 | デスクトップ優先 | Accepted |
| 008 | 暗い配色が既定 | Accepted |
| 009 | OpenAPI の契約 | Accepted |
| 010 | モノレポの道具 | Accepted |
| 011 | チーム設計モジュール（TSTE） | Accepted（2026-11-09） |
| 012 | TSTE の決定的な探索、OR-Tools なし | Accepted（2026-11-09） |
| 013 | TSTE の S4〜S6、資産の参照、What-if の拡張 | Accepted（2026-11-16） |
| 014 | 人の支援・機微な相談の分離 | Accepted（設計方針のみ。実装は G1 承認と DR-06 の後） |
| 015 | TSTE の Capability Graph | Accepted（2026-11-17）。Slice 5 は DR-06 の後 |
| 016 | TSTE の本人確認（OIDC＋BFF） | **Proposed**。段階 1〜3 と署名検証を実装、実際の IdP は未接続 |
| 017 | TCI | **Proposed（未承認）**。Slice 1・2 を暫定で実装 |
| 018 | DFI | **Proposed（未承認）**。S0〜S4 をスイッチの下で実装。S5 は未着手 |
| 019 | 推薦の効果の測定（IRA） | **Proposed（未承認）**。純粋な中核だけ実装 |
| 020 | 推薦の並びと文言 | **Proposed（未承認）**。R-1〜R-5 を PO が承認と伝え実装（R-5 は実データ前に確認が条件） |
| 021 | Phase 2 の保存の決定 | **Proposed（未承認）**。S-1b（DFI の Brief）・S-4b（Journal）を実装 |
| 022 | 本人専用の画面を 1 つずつ | **Proposed（未承認）**。P-1（Growth Studio）だけ実装、ほかは未承認 |
| 023 | チームで共有する記録 | **Proposed（未承認）**。何も作らない |

Proposed の ADR は、コードがあっても承認されていない。Claude Code は承認者にならない（各 ADR の Status 欄）。

### 8.7 運用上の前提

- 本番の運用は始まっていない。中核（NET）の本番の本人確認が無いので、本番モードでは中核の画面は使えない。
- Docker Compose では Web が本番モードで API が開発モードのため、文脈の画面は 401 になる。全画面を確かめるのはホストの開発（`dev.ps1`）。
- 詳細設計の逆起こしで、挙動に効く既知の問題が見つかっている（メンタリングの交流がマイグレーションで作った DB に保存できない、ホームに休眠の人がほぼ出ない、DFI の L1 を誰もレビューできない など。[詳細設計 README の 4 章](../detailed-design/README.md)）。直すのは別の作業。

---

## 9. 用語集

| 用語 | 意味 |
|---|---|
| 焦点の人（focal user） | グラフの中心に置く本人。グラフは常にこの人から見たもの |
| 1-hop | 本人と直接の交流がある人。初めの表示は最大 24 人 |
| 2-hop（ティーザー） | 本人と直接の交流は無いが、1-hop の人を通じてつながる人。初めの表示は最大 12 人で、点線・控えめに描く |
| 投影（projection） | 関係の派生データから、画面に出す人と線を選んだもの。展開は 1 回で最大 8 人、可視は 60 人（ソフト）・80 人（ハード）まで |
| 交流イベント（InteractionEvent） | 誰と誰が、いつ、どんな種類（チャット・1on1・コーヒー・昼食など）で接したかの事実。関係の計算の正本 |
| デジタル／アナログ | 交流の経路。オンラインの接点と、対面の接点（本人が記録する） |
| 関係プロファイル（RelationshipProfile） | 2 人の交流から計算する派生データ。状態・強さ・活性・深さなど。いつでも計算し直せる |
| 関係の強さ（relationship_strength） | 関係の太さを表す 0〜1 の値。**本人にだけ** 意味を持ち、他人には出さない（HC-R1）。線の太さに使う |
| 活性 | 最近どれだけ交流があるか。線の濃さに使う |
| NEW | 関係の状態。最近始まった新しいつながり |
| CLOSE | 関係の状態。深く、今も続いているつながり |
| ACTIVE | 関係の状態。今も交流があるつながり |
| WEAK | 関係の状態。ときどき思い出す程度の薄いつながり |
| DORMANT | 関係の状態。以前は交流があったが、長く（90 日以上）途絶えているつながり。破線・薄く描く |
| RECONNECTED | 関係の状態。休眠のあと、再び交流が起きたつながり |
| RECONNECT（推薦） | 以前は深かったが疎遠になった人に、もう一度連絡することをすすめる推薦 |
| DISCOVER（推薦） | 共通の活動・コミュニティ・組織の近さなどから、まだつながっていない人をすすめる推薦 |
| INVESTMENT（推薦） | スキルの観点から、関係を育てる価値がある人をすすめる推薦 |
| 推薦の理由 | 推薦に必ず付ける根拠（理由コードと文）。理由の無い推薦は出さない |
| 推薦への反応 | 本人が推薦を外す・後で・関係なし・似たものを減らす・連絡したと返すこと。以後の推薦を抑える |
| Network Ramp | 新しく入った人の最初の 1 年を、所属 → 学ぶ・つながる → 広げる → 活かす → 定着、の段階に分け、段階に合う人をすすめる仕組み |
| ネットワークの状態（Network Health） | 本人のつながりの広がり（組織・拠点の偏りなど）を本人にだけ見せるもの。点数で人を比べない |
| 気づき | 本人の記録とスキルだけから作る、行動のきっかけ（最大 3 件）。何も保存しない |
| 公開スキル | 本人が公開を選んだスキル。スカウト（スキルで人を探す）の対象はこれだけ |
| プロフィール閲覧の共有 | 誰が自分のプロフィールを見たかを共有するかの、本人の同意 |
| シナリオ（チーム案） | TSTE で、目的ごとに作るチーム編成の案。複数を同格に並べ、人が比べて選ぶ |
| S1〜S6 | シナリオの目的。S1 Delivery First、S2 Balanced（協働）、S3 Growth（挑戦）、S4 Opportunity、S5 Resilience、S6 Re:Align（人を変えず運営を見直す）。S1〜S3 は常に、S4〜S6 はスイッチで有効 |
| Hard 制約 | チーム案が必ず守るべき条件（必須の役割・稼働の上限など）。違反は点で相殺しない |
| Role Card | 案件の役割ごとの要件（必要なスキル・時間など）。PL・スタッフィングが直す |
| Capability Graph（根拠ネットワーク） | 役割の要件と、人の根拠（確認済み・未確認）の関係を見せる図と、不足の補完の計画。スイッチで有効 |
| 支援の申し出（SupportOffer）・支援の依頼 | 本人が「こういう支援ならできる」と申し出たもの。チーム案の専門家・メンターの候補はこれだけから作り、本人が承諾して初めて数える |
| Override | 人が、提案された案を変えて決めること。変えた内容と理由を保存する |
| 確認（Confirmation） | 判断の記録に対して、関わる人が確かめること。「配置の確定」ではない |
| What-if・再計画 | 欠員・期間の変更などの出来事を入れて、チーム案への影響を見ること |
| Shadow Mode | 結果を正式な業務の仕組みに反映せず、影で試す動かし方。TSTE・DFI・TCI は常にこのモードで、画面にタグを出す |
| 判断依頼（DFI） | 誰かに判断を頼むための記録。結果は「合意の記録」「見送りの記録」で、正式な承認ではない |
| L1〜L4 | 判断依頼の段階。規則が決める。L1・L2・L3 は規則が決めた担当のロールがレビューする（L3 はエスカレーションの担当も）。L4 はリスク（セキュリティ・契約など）があるもので、ツールの中では誰もレビューできず、正式な手続きに回す |
| 規則の写し・委任 | DFI の分類に使う規則と、レビューの権限を別の人に任せる記録。版つきの写しを読み込み、画面では読むだけ |
| エスカレーション | 期限切れや担当不明のときに、判断依頼を次の担当に上げること |
| 少数セルの秘匿 | 集計で人数が少ない区分を隠し、個人が特定されないようにすること（DFI の集計・IRA の報告） |
| TCI brief（要点） | 所属案件の要点を 5 ブロック（目的と背景、自分の担当、決まったこと、必読、レビューの仕方）で見せるもの。各項目に出典が付く |
| 最初の 30 日 | TCI で、案件に入った人に見せるチェックリスト。本人のチェックと、本人が足した項目だけを保存する |
| 再利用資産 | TCI で、自分の案件で再利用が承認された資料。使えないものは数にも出さない |
| Learning Journal | 本人だけが読み書きする学びの記録。管理者も読めない。保持は 365 日（暫定） |
| Growth Studio | 本人だけが持つ 1 枚の成長のプロフィール（取り組みたいこと・経験・ほしい支援・選んだ機会）。点数・照合・比較をしない |
| 下書きの道具（DRF） | 決まった型に書き込んで下書きをコピーする画面。保存・送信・AI なし |
| 機能のスイッチ（Feature Flag） | 文脈や機能を環境変数で有効・無効にする仕組み。7 つ。無効なら API の経路が無い |
| demo（本人確認） | 本番以外で、画面が送るロールと操作者を信じる方式。本番では使えない |
| OIDC（本人確認） | IdP のトークンを検証して本人とロールを決める方式。本番で使える唯一の方式 |
| 仮名 | IdP の利用者 ID を鍵つきハッシュに変えた `u-…` の ID。アプリの中ではこれだけを使う |
| BFF（中継） | Next.js サーバーの `/api/**`。許可表・Origin 確認・本人の転送をして、FastAPI に送る |
| AccessGate | 各文脈で、認可と監査を 1 か所で行う部品。許可・拒否の両方を記録する |
| IRA | 推薦の効果の測定。推薦を出さない比較群を作り、14 日の窓で連絡の有無を比べる。Proposed で、中核だけ実装 |
| 合成データ | 生成器やフィクスチャで作った架空のデータ。このリポジトリが扱うのはこれだけ |
| DR-06 | 認証方式（本番の本人確認）の決定事項。中核の本番の本人確認、ADR-014 の実装、ADR-015 の Slice 5 がこれ待ち |
