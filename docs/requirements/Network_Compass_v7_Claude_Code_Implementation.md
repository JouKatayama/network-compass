---
document_id: NC-PROS-UI-007
version: 7.1-proposed
date: 2026-12-02
product: Network Compass
initiative: People Reinvention OS / People & Work Enablement
status: implementation proposal / synthetic-only / fit-gap-first
language: ja-JP
---

# Network Compass v7.1 — UI刷新・統合機能 実装仕様書兼Claude Code指示書

> 人脈を見るツールから、人・仕事・知識・技術・判断・成長・協働をつなぐ日常業務ワークスペースへ。個人の主体性を求めるだけでなく、組織が情報・権限・支援・安全な協働環境を整える。経営成果と人的資本の持続可能性を両立する。

## 0. Claude Codeへの最初の指示（最優先）

あなたは既存Network Compassのリードアーキテクト兼フルスタックエンジニアである。本書を追加要件として、既存コードを保護しながらUIと機能を刷新する。新規アプリへの作り直しはしない。画像をスクリーンショットとして貼り付けるのではなく、実際に操作可能なReact UIとして実装する。

1. 最初はリポジトリを読み取り専用で調査する。既存のCLAUDE.md、ADR、product-principles、現行要件、ディレクトリ、依存、routes、OpenAPI、認証、feature flags、migration、テスト、Git状況を確認する。既存のユーザー変更を上書きしない。
2. `docs/redesign-v7/` にFit-Gap、画面対応表、権限マトリクス、データ境界、変更計画、回帰ベースライン、未決事項、画面ごとの受入テストを作成し、開発オーナーのレビューに供する。既存docsを削除しない。ファイル名は実リポジトリの規約に合わせる。
3. 安全性に関する差分をP0とし、レビュー後に小さな変更単位で実装する。合成データの環境だけで動作させる。実社員・顧客・案件・社内資料は投入しない。外部接続、課金、依存追加、認証変更、DB破壊操作、既存Hard Constraints変更は勝手に行わない。
4. 各Sliceで既存テスト、追加テスト、型検査、lint、ビルド、実ブラウザの画面確認を実行する。結果を証拠として残す。未実装・未承認・未検証はそのまま明記する。
5. 36画面をすべて追跡するが、全てを独立したトップレベルメニューや稼働機能として作らない。既存画面の再利用、詳細ルート、ドロワー、タブを選択する。HOLDは機能実装しない。静的な設計図と動く機能を区別する。

### 0.1 正本と優先順位

- 適用される組織規程、承認済みADR、HC-R1〜R4・HC-T1〜T7等の不変条件は必ず守る。コードの挙動が不変条件に反する場合はバグとして修正候補を提示する。
- 実装実態は最新リポジトリとテストを正本とし、2026-12-01の `network-compass-spec.md` を現状ベースラインにする。TSTE固有仕様は `tste-requirements-current.md`（TSTE-REQ-002、2026-11-16）と新しい承認済みADRを照合する。矛盾は決定ログに残す。
- 本書は2026-12-02時点の追加設計提案。実際の社内承認や実績を意味しない。過去の提案、HTML・画像の内容より、承認済み仕様を優先する。
- 不明な技術/API/テーブル/ロールは現行コードで確認する。以下の新規パス、フィールド、状態名、設計数値は提案であり、既存実装を断定しない。

### 0.2 入力資料と参照アセット

| 資料 | 用途 |
|---|---|
| network-compass-spec.md | 現行実装、§2不変条件、§3状態、§4〜10詳細、§11既知課題 |
| tste-requirements-current.md | TSTE-REQ-002、ADR-011〜014、S1〜6、承認ゲート、既存API |
| network-compass-mock.html | 現行画面・機能の保全対象 |
| Network_Compass_UI_Redesign_v7.html | 10主要領域のUX・操作デモ（静的モック） |
| Network_Compass_UI_01-36_Images.zip または NC01.png〜NC36.png | 36画面の視覚参照。画像の文言・数値・データを実装の正本にしない |
| Network_Compass_People_Reinvention_OS_v6_Implementation_Spec.md | Sustainable Ownership、全体責務、承認境界 |
| Network_Compass_ReMind4_Integration_Spec_v1.0(1).md | 二つの支援トラック、Re:Align、実務育成 |
| ReMind_DAIGO_Theory_Integration_Spec_v1.0(1).md | 5段階とD.A.I.G.O.実践モデル |
| Accenture_People_Reinvention_OS_ReMind_DAIGO_Integrated_Blueprint_v5.md | Challenge Canvas、DFI Bridge、Rule Evolution |
| Accenture_People_Reinvention_OS_DFI_Integration_Spec_v1.md | Decision Brief、L1〜4、業務継続、分析 |
| Accenture_People_Reinvention_OS_TCI_Implementation_Spec_v1.md | 案件文脈・推薦・出典・撤回 |
| Accenture_TSTE_CGSM_Optimized_Product_Blueprint_v2.md | 能力根拠、Gap Resolution、資産補完 |

推奨配置（ユーザーが手元でコピー。画像がない場合も本書で実装可能）：

```text
<existing-network-compass-repo>/
  CLAUDE.md                       # 既存のものを保持
  docs/redesign-v7/
    Network_Compass_v7_Claude_Code_Implementation.md
    references/                   # 上記資料の利用許可済みコピー
    ui-reference/                 # NC01.png ... NC36.png または UI-XX_*.png
    fit-gap.md                    # Claude Codeが新規作成
    screen-map.md
    permissions.md
    decision-log.md
    test-evidence/
```

画像には生成AIによる誤記、人物適合度・リーダー評価・架空効果数値・実在名に見える情報、社外活動、未承認接続・トグルが混在する。全てを仕様とは見なさない。個人名・顧客名・社外事業名を抽出してfixture化しない。合成の「メンバーA」「サンプル案件01」に置き換える。画像自体を本番assetとして配信しない。ローカルの設計参照に留める。

## 1. プロダクト目標と利用者体験

### 1.1 主要な成果仮説

| 課題 | 機能 | 期待する変化（未検証） |
|---|---|---|
| 新規参画で人・仕事・暗黙のルールが分からない | Team Context / Project Ramp / Team Agreement | 必要情報・相談先に早く到達 |
| スキル・経験・社内資産が見つからない | Discovery / TCI / Network / Asset Library | 調査・重複開発を減らす |
| 上司が会議中で業務が止まる | DFI / Decision Brief / Work Continuity | 不要な待機と判断準備工数を削減 |
| 配置のミスマッチ・拠点差・能力不足 | TSTE / CGSM / Re:Align / Capacity | 人員変更だけでなく支援・役割・環境の改善案を比較 |
| AI成果物を本人が理解しない・指示待ち | Re:Mind / DAIGO / AI Output Review | 思考力・説明責任・専門性を育てる |
| マネジメント負荷・認識齟齬・孤立 | CA-AI / Leadership / Sustainability | 日常の摩擦と支援不足を解消 |
| 個人の成長と案件選択のズレ | Growth / Career Architecture / Career Partner（HOLD） | 本人の希望と成長機会を接続 |
| 改善が個人に閉じる | Rule Evolution / Enterprise Learning | 学びを承認済みの組織資産へ変換 |

北極星は単純な利用回数・人脈数ではない。Network Compass本体のIRAは維持しつつ、業務の前進、能力発揮、組織学習をそれぞれ測定する。単一総合スコアは作らない。

### 1.2 代表利用者

- 社員・新規参画者：今日の目的、役割、必要資料、人、判断、成長へのアクセス。
- PL / Staffing：チーム案の比較、役割・不足条件、支援、レビュー体制。実際の配置は外部の正式手続。
- Manager：本人が共有した業務課題、承認依頼、権限委譲、合意済みチームルール。私的内省や関係グラフは見えない。
- T&O/HR：認可済みの集約情報・PoV評価。個人の相談・関係性・感情を評価に使わない。
- 監査・管理：メタデータ、構成、承認済み変更履歴。内容の全閲覧権は付与しない。
- Career Partner：別承認・別context・認証確定後のみ。初期は公式窓口への案内だけ。

## 2. 現行実装と差分の扱い

2026-12-01仕様には、以下が合成データで実装済みと報告されている（本書作成時にリポジトリを実行したものではない）。

| 領域 | 現状 | v7.1での対応 |
|---|---|---|
| Network / 交流 / Graph / 2-hop / Ramp / Health / Scout | 実装済み | 置換しない。本人専用のSocial Memoryを保つ |
| ホーム / 推薦 / スキル公開 | 実装済み、§11に課題 | Privacy修正、目的別推薦・My Work Hub |
| TSTE / What-if / Capability Graph / CG-05 | 暫定実装・フラグ依存 | 現行API・探索・監査を再利用。UI優先 |
| DFI | 暫定実装、既定OFF | 導線・Brief・継続タスク・工程集計強化 |
| TCI | Slice 1・2実装、Slice 3・通知未着手 | 資料・ブリーフを再利用、公開職務情報は別ビュー |
| IRA | 保存・出し分け・運用CLI、読み出しUI/APIなし | 例外未承認、合成・オフラインのまま |
| 認証 | OIDC基盤あり、IdP未接続、本番は個人機能401 | fail closed維持。承認前に本番認証を迂回しない |
| Re:Mind / Re:Align / CA-AI / Sustainability 等 | 構想・一部TSTE機能と重複 | Fit-Gapで存在を確認し、追加が必要な範囲のみ実装 |
| People Support / Career Partner / Re:Work | 別承認が必要 | HOLD（UI-31含む）。記録・専用ロール・APIを作らない |

TSTEの状態：TSTE-REQ-002ではS1 Delivery / S2 Balanced / S3 Growthが実装済、S6 Re:Align Firstは `NETWORK_COMPASS_TSTE_V3_SCENARIOS` 既定OFF、S4 Opportunity・S5 Resilienceは未実装とされる。12/01仕様の「フラグONでS4/5/6が加わる」記述は新しい実装の証明ではない。最新コードとテストで照合し、実装確認できないS4・5は計画扱い。UI-35/36のスイッチで未実装機能を有効化させない。現状の純Python決定論探索を維持し、OR-ToolsやLLMは入れない。

### 2.1 P0：既知の弱点の解消（先行）

| ID | 変更 | 具体的完了条件 |
|---|---|---|
| FIX-01 | 非公開スキルの漏えい修正 | 推薦skill_names、検索フィルタ、Scout、ビジネスネットワーキング、プロフィール、件数、キャッシュ、exportでサーバー側可視性を強制。非公開値で一致・並び・存在推測ができない |
| FIX-02 | 認証とBFF | 明示された合成actorのみデモ可。prodで自己申告ヘッダー拒否。IdP未接続の本番は401。正規認証接続は正式承認後 |
| FIX-03 | プロフィール閲覧 | 閲覧者リストの表示・新規収集を既定停止する差分を提案。既存保存分の削除・保持はオーナー決定までアクセス遮断。オプトアウトのない再有効化は不可 |
| FIX-04 | Rampの接続数加点 | 関係数・中心性・職位による優先付けを除去。目的・公開情報との関連に限定。固定seed回帰 |
| FIX-05 | DFI/TCIナビ | 既存ルートに到達でき、フラグOFF時は表示しない。API直叩きでも閉じる |
| FIX-06 | 指標統一 | ACTIVE/CLOSE/RECONNECTEDの扱いと再接続期限を定義・版管理。同一画面間で一致。変更はオーナー承認後 |
| FIX-07 | 再会重複 | 再会イベントの発生時点を保持し、再計算だけで新規イベントを作らない |
| FIX-08 | 推薦件数・並び | 現行6件の互換初期値、本人設定、カテゴリ配分、見送り抑制を保持。旧動作と比較。非公開情報を使わない |
| FIX-09 | IRAの期限 | 承認前は合成CLIのみ。再実行で二重計上しない。閉窓時削除・10人未満秘匿・合計なし |
| FIX-10 | 仮係数とReadiness | 設定バージョン・根拠・未検証表示。指標の意味と測定可否を分離。実データでの調整は承認後 |

## 3. UI/UX：一貫したデザインシステム

### 3.1 基本方針

- Accenture-inspired（非公式）の白背景・紫アクセントのエンタープライズUI。UI-01〜10および31〜36の整理されたナビと明るい密度を基準とする。UI-11〜30の異なるロゴ・ナビ・カードをそのまま混ぜない。
- 既存ユーザーのテーマ・言語設定を尊重する。新規のデモ初期値はライト、日本語。現行ダーク既定からの変更は既存設定を上書きしない。日英切替・ダークモードを維持。
- モックのグラデーションはページ上部の1箇所程度。装飾のための写真・紫バー・無意味なスコアを増やさない。データがないときは0ではなく未計測/未確認。全画面のフッターまたはヘッダーに「合成データ / Shadow Mode / 正式な社内システム未接続」。
- ホームは今日の業務目的と次の行動を主役にする。管理職・T&O用画面は権限で分ける。機能の羅列より、作業文脈で適切な機能に移動できるようにする。

### 3.2 推奨デザイントークン（既存CSS設計にマッピング）

```css
:root {
  --canvas: #F6F5F9; --surface: #FFFFFF;
  --ink: #21182E; --muted: #665B73; --border: #E6E0ED;
  --accent: #A100FF; --primary: #7500B8; --primary-hover: #61009A;
  --accent-soft: #F3E8FC; --success: #136D60;
  --warning: #8C5600; --danger: #B42336;
  --radius-sm: 6px; --radius-md: 10px; --radius-lg: 14px;
  --space-1: 4px; --space-2: 8px; --space-3: 12px; --space-4: 16px;
  --space-6: 24px; --space-8: 32px;
}
```

文字：日本語はNoto Sans JPまたはOS標準の読みやすいフォント。画面タイトル28〜32px、セクション18〜20px、本文14〜16px、補助12〜13px。通常テキストのコントラスト比4.5:1以上を設計目標とし、淡い紫文字を白に直接多用しない。数値はtabular-nums、単位を表示。ブランドロゴ・社内素材は正式利用許可がある場合のみ使用。固定の画像の人物を本人と紐づけない。

### 3.3 レイアウト

- デスクトップ基準1440×900、1600×900、1920×1080。左サイドバー224〜248px、ヘッダー56〜64px、主領域余白24px、12カラム、間隔16〜24px。主要ページは最大幅を設けるがデータ表・グラフは必要に応じ広くする。
- 詳細パネルは360〜440pxを目安に。狭い画面ではモーダル/全幅へ。横にカードを3列以上並べる必要がないときは2列。デスクトップ優先、1024pxでナビ折りたたみ、768px以下でドロワー、390pxで縦積み。モバイルネイティブアプリは対象外。
- 表は見出し固定、フィルタ、ソート（許可済み業務項目のみ）、ページング、空状態、件数の意味。グラフはテキスト代替、縮小時の一覧、キーボード操作。ネットワークの既存Sigma.js/Graphologyを維持。
- 共通コンポーネント：AppShell、RoleAwareNav、ProjectSwitcher、PageHeader、SectionCard、StatusPill、EvidenceLink、SourceDrawer、ActionCard、DataTable、ScenarioCompare、EmptyState、LoadingSkeleton、ErrorState、PermissionGate、FeatureGate、SyntheticModeBanner、ConfirmDialog、Toast。
- 全てのボタンに機能、または明確な無効理由を持たせる。ダミー成功通知を出さない。破壊操作・共有・権限変更は確認、取消可否・対象・期限を表示。focus trap、Esc、ラベル、aria-live、キーボード操作をテストする。

### 3.4 ナビゲーション（10主要領域＋管理用）

| グループ | 主要画面 | 子画面 |
|---|---|---|
| Workspace | 01 My Work / 02 Team Context / 03 Decision Flow | 12・21・22・23 |
| Discover | 04 My Network / 05 Discovery | 11・13・26・27、既存Connect/Scout/Ramp/Health |
| Enablement | 06 Team Design / 07 Growth Studio / 08 Collaboration / 09 Sustainability | 14〜20・24・25・28・29・32〜34 |
| Preferences | 10 Privacy & Settings | 30 |
| Platform（権限限定） | 35 Governance & Audit / 36 Administration | 管理・監査の別ロール、承認済み範囲 |
| HOLD | 31 Career Partner Workspace | 公式窓口への案内のみ。承認前はメニュー・ルート・APIを登録しない |

36画面は設計カタログであって36個のトップメニューではない。既存のURLを維持し、追加ルートは既存prefix・命名規約を確認する。旧URLは権限を変えず利用可能にする。フラグOFF時にルート/API/OpenAPIが閉じる既存挙動を維持する。

## 4. 全36画面の実装マッピング

凡例：R=既存機能を再利用・改善、N=新規追加候補（合成限定・レビュー後）、P=計画・未承認/実装有無要確認、H=HOLD。Phaseは§10参照。パスは提案。NCxx.pngは対応する画像。画面の数値・文言・人物は採用せず以下を正本とする。

| ID / 画像 | 画面・推奨パス | 状態・Phase | 必須構成・操作・画面固有の受入条件 |
|---|---|---|---|
| UI-01 NC01 | My Work Hub `/` | R+N / 1 | Mission、案件選択、次の行動、TCI/DFIカード、本人ネットワーク、学習。各カードから権限内の詳細へ。OFFの件数・存在を漏らさない。従来ホームの推薦・気づき・Rampへ到達可能 |
| UI-02 NC02 | Team Context `/tci` | R+N / 1 | 5ブロックの案件ブリーフ、必読資料、公開職務プロフィール、相談・レビュー窓口。出典付き、空欄は未確認。人物評価・関係性の表示禁止 |
| UI-03 NC03 | Decision Flow `/dfi` | R+N / 2 | Inbox、Decision Brief、判断レベル、期限、差戻し・レビュー・継続作業。既存enum/権限で操作。AIが承認しない |
| UI-04 NC04 | My Network `/network` | R / 1 | 自分中心のグラフ、1/2-hop、詳細、交流記録、絞り込み、Health。第三者中心の探索・管理者閲覧を禁止。ノード上限維持 |
| UI-05 NC05 | Discovery `/people`＋タブ | R+N / 1,3 | 人・公開スキル・知識・資産・コミュニティ別検索。カテゴリ別に認可。検索結果数にも非公開情報を含めない。未実装カテゴリは明示 |
| UI-06 NC06 | Team Design `/tste/scenarios` | R / 2 | Role/Hard条件、複数シナリオ比較、Evidence、支援、What-if、Human Decision Gate。既定の勝者を置かない。S1〜6の実装状態を守る |
| UI-07 NC07 | Growth Studio `/growth` | N / 2 | 本人の目標、経験、Challenge/Structured Support、Re:Mind 5段階、学習機会。点数・心理診断を廃止。本人のみの初期設定 |
| UI-08 NC08 | Collaboration `/collaboration` | N / 2 | 役割合意、CA-AI構造化テンプレート、レビュー・連絡ルール。チャット収集をしない。UI-16/24/34へ移動 |
| UI-09 NC09 | Sustainability `/team-improvement` | N / 3 | 業務摩擦、対応担当、期限、改善状況、承認済み集約。感情推定・個人リスク・休職予測なし。健康相談は正式窓口への案内 |
| UI-10 NC10 | Privacy & Settings `/settings` | R+N / 0,1 | プロフィール、公開範囲、同意、撤回、本人設定、テーマ・言語。閲覧者追跡は停止。権限設定を管理者機能と混同しない |
| UI-11 NC11 | Professional Context Profile `/people/[id]` | R+N / 1 | 公開職務経歴、Role、検証済みEvidence/本人申告、相談可能領域、更新日、共同作業の希望（任意公開）。私的関係・評価・他人の閲覧履歴なし |
| UI-12 NC12 | Project Onboarding `/ramp` 内案件タブ | R+N / 1 | 30日計画（1〜3/4〜7/8〜14/15〜30日）、必読資料、役割・DoD、相談・レビュー、チェックリスト。案件参画時にも利用。既存入社Rampを残す |
| UI-13 NC13 | Recommendation Studio `/recommendations` | R+N / 1 | 仕事/つながり/成長/貢献の切替、理由・出典、見送り・あとで・不要、表示件数。人物の適合率/順位なし。TCI反応は本人のみ |
| UI-14 NC14 | Capability Graph `/tste/...` | R / 2 | 現行9ノード/11エッジ種別とprojection、能力根拠、フィルタ、差分。人対人のedgeなし。関係グラフと混ぜない |
| UI-15 NC15 | Gap Resolution Planner `/tste/...` | R+N / 2 | CG-05、不足条件、支援/資産/副担当/レビュー候補、承諾状態、必要工数、根拠。未承諾支援を確定扱いしない。架空の解消率を除外 |
| UI-16 NC16 | Re:Align Workspace `/collaboration/realign` | N+R / 2 | 現チーム・拠点、DoD、レビュー担当、同期時間、決定ログ、介入候補、合意履歴。S6とは別機能だが既存介入語彙再利用。人物相性スコアなし |
| UI-17 NC17 | Responsible Challenge Canvas `/growth/challenges/[id]` | N / 2 | Mission、Gap、代替案、関係者、権限、停止条件、DFI連携、振り返り。必要承認未取得なら試行不可。個人の評価・配置に流さない |
| UI-18 NC18 | AI Output Review `/growth/review` | N / 2 | 目的、根拠、前提、制約、反証、代替案、本人の説明、レビュー依頼。合成の承認済み参照のみ。理解度総合点やAI真偽保証なし |
| UI-19 NC19 | People Leadership Studio `/collaboration/leadership` | N / 3 | 管理職向け目的・裁量・レビュー設計、フィードバック・1on1準備テンプレート、合意済み支援。画像のリーダーシップ点・部下の私的記録は不採用 |
| UI-20 NC20 | Enterprise Learning & ROI `/insights` | N / 3 | 許可済み業務指標、資産の再利用、学習還元、PoVの母数/期間/未計測。個人グラフ・内省を集計しない。未検証の改善率を除外 |
| UI-21 NC21 | Decision Rights Matrix `/dfi/policies` | R+N / 2 | L1〜4、判断タイプ、ルール版、正式権限者、委任範囲・期間。L4委任不可。新規/変更は別権限・レビューが必要 |
| UI-22 NC22 | Work Continuity Planner `/dfi/continuity` | N / 2 | 承認待ち・準備可能・実行可能のタスク、依存先、期限、必要権限、代替作業と再確認。画像は引継ぎ中心だが主目的は判断待ち解消。離職予測・勝手な代替配置なし |
| UI-23 NC23 | Decision Bottleneck Analytics `/dfi/analytics` | R+N / 3 | 工程別待機、期限超過、差戻し、母数、期間、改善候補。個人別パフォーマンスタブ禁止。承認済み集約のみ、小セル秘匿 |
| UI-24 NC24 | Communication Bridge `/collaboration/communication` | N / 2 | 目的・事実・期待成果・期限・質問・代替案の構造化フォーム、確認、コピー。自由なTeams/メール本文の取り込み・会議録音なし。AIラベルは実処理に合わせる |
| UI-25 NC25 | Career Architecture Studio `/growth/career` | N / 2 | WILL/CAN/MUST、本人の目指す専門性、経験とEvidence、案件・学習の選択肢、90日計画。本人編集・選択共有。画像の実名・社外事業・昇格予測・点数を除外 |
| UI-26 NC26 | Enterprise Asset Library `/discovery/assets` | N / 3 | 承認済みAgent/コード/方法論/資料のフィルタ、プレビュー、利用条件、管理者、版、期限。未許可の存在を漏らさない。実データ登録・DLは未承認 |
| UI-27 NC27 | Expert Support Request `/tste/.../support` | R+N / 2 | 既存SupportRequest/Offer/Acceptanceを再利用。依頼目的、必要時間、範囲、期限、承諾/辞退/取消。人物適合率、私的相談、無断ファイル送信なし |
| UI-28 NC28 | Rule Evolution Studio `/team-improvement/rules` | N / 3 | 改善提案、現行と提案ルールの差分、影響範囲、レビュー、試行、結果、版・承認。架空ROI・正式承認済み表示を禁止 |
| UI-29 NC29 | Team Capacity Planner `/tste/.../capacity` | R+N / 2 | 業務上の許可済み稼働上限・需要、役割別工数、時間枠、ピークと調整候補。休暇理由/健康/家族情報・自動配置を表示しない |
| UI-30 NC30 | Consent Management `/settings/privacy` | R+N / 0,1 | 本人の項目×目的×対象×期限の公開管理、現行スキル非公開既定、撤回・履歴。未承認共有区分を先に有効化しない |
| UI-31 NC31 | Career Partner Workspace | H / 4+ | 参照画像のみ。G1、DR-06、ADR-014、HR/Privacyの承認後に別context設計。面談記録/担当者role/APIを初期実装しない |
| UI-32 NC32 | Human-AI Work Design `/team-design/work` | N / 3 | Task分解、人主導/AI支援/自動化候補/人の最終判断の責任区分、Before/After、データ・権限、本人が担いたい経験、検証計画。自動人事決定なし |
| UI-33 NC33 | Learning Journal `/growth/journal` | N / 2 | 本人専用の経験・気づき・根拠・次の行動。個別共有は明示的に選んだ派生サマリのみ。元記録は人事/配置/管理者に非公開。削除可能 |
| UI-34 NC34 | Team Agreement `/collaboration/agreement` | N / 2 | RACI、DoD、チャット応答の目安、同期時間、レビュー、エスカレーション、合意・版・次回見直し。時間外の強制応答や正式承認の省略なし |
| UI-35 NC35 | Governance & Audit `/governance` | R+N / 3 | 既存監査の許可されたメタデータ・flag状態・ポリシー・データ境界・例外申請。個人記録本文閲覧なし。監査ロールは読取のみ |
| UI-36 NC36 | Administration `/admin` | N/P / 3,4 | 検証環境設定、語彙、ロール・接続状態・変更申請の読取表示。権限付与や接続変更は承認済み管理経路のみ。未承認S4/S5は計画表示、S6既定OFF |

全画面共通受入：画面ID/タイトル/ルート/ロール/flag/参照画像/既存機能/新規API/テストIDを `screen-map.md` に記録。画面は画像1枚ではなく実DOM。メニューにない旧機能も消さない。表示・操作・拒否・空データ・障害・モバイル幅を検証。HOLDはカタログ上の完了であって稼働画面の完成ではない。

## 5. 機能仕様：日常業務フロー（優先度付き）

### FR-WH：My Work Hub（P1）

- WH-01：本人が参画中の許可済み案件を選択。Missionは本人または正式な案件情報による目的・担当・成果物・成功条件。未確認欄を生成で埋めない。
- WH-02：各contextの公開済みread APIから独立取得し、カードごとにloading/error/no data/disabledを表現。中央の人事データ統合DBを作らない。失敗したカードだけ再試行。
- WH-03：次の行動は、必要な判断、必読資料、相談先、本人の挑戦から根拠付き候補を表示。期限、依存状態、本人の選択目的で決定論的に並べる。順位付け対象はタスクのみ。見送り可能。
- WH-04：ネットワークの既存Home機能は本人の領域で維持する。個人関係カードを管理職ダッシュボードに共有しない。

### FR-NET / TCI：人・文脈・資産の発見（P1〜3）

- NET-01：現行RECONNECT/DISCOVER/INVESTMENT/RAMPを維持し、目的別画面から利用。INVESTMENTの宣言数順は公開済み業務関連性に差し替える提案をADR化。スキル数・職位・中心性・人気・性格を優先付けにしない。
- NET-02：WORK SUPPORT、KNOWLEDGE、GROWTH、ONBOARDING、CONTRIBUTIONの追加候補を、認可済み検索結果と明示された本人目的で提示する。TCIの資料推薦と人物推薦は別処理。混合ランキングは作らない。
- NET-03：本人の交流記録は既存の1〜5人・冪等キー・手入力を維持。自動チャット/カレンダー本文取り込みなし。保存時に記録内容を確認。非公開の関係グラフは本人のみ。
- NET-04：公開プロフィールは、職務スキル（自己申告/確認済み/未確認）、経験、Role、根拠、相談可能領域、任意共有の協働条件を区別。公開目的が変わる場合は再同意。情報を出さないことを不利益にしない。
- TCI-01：現行5ブロック（目的背景、担当、決定、必読資料、レビュー）と出典制約を維持。TCI反応を本人だけに保持し、誤情報による本人のみ非表示・復元・全削除・暫定90日削除を維持。
- TCI-02：Team Member Briefは別の認可済み職務プロフィールDTOをUIで並置する。TCIの既存「人ではなく資料を推薦」を壊さず、人推薦はNetwork/Discoveryで行う。
- TCI-03：案件参画に紐づく30日Onboardingチェックリストを新設。入社Rampの365日条件を変えず、案件イベント用ルールを分離。本人選択、メンター合意、成果条件を表示する。
- TCI-04：画面内のDaily/Weekly/Just-in-time候補は本人の操作と許可済み案件情報から表示。プッシュ/メール/Teams連携は未承認。TCI Slice 3の状態をFit-Gapで確認する。
- ASSET-01：承認済み資産のメタデータのみ（asset_id、type、title、owner_ref、version、source_ref、scope、reuse_rights、purpose、approved_at、expires_at）。利用権がない資産の名称・存在・件数を返さない。再利用条件・情報鮮度を表示。Assetは人の必須資格を代替しない。
- ASSET-02：新規登録は合成環境で明示された権限者による下書き→レビュー→公開。実ファイルの無断取り込み・外部コピー・共有禁止。既存TCI資料推薦と資産IDを照合し重複登録を防ぐ。

### FR-TSTE / CGSM / Re:Align（P2）

- TS-01：現行のRole Card、Evidence、Hard/Soft、稼働、拠点、本人の目的別公開希望、支援Offer、What-ifを再利用。年齢・性別・国籍・民族・健康・家庭・私的相談・性格/感情推定・勤務態度の格付けは入力にも出力にも入れない。
- TS-02：S1/S2/S3と、承認・実装が確認された場合だけS4/S5/S6を同じ比較単位で表示。Hard違反をSoftで相殺しない。未知Evidenceは確認待ち。現在の8成分の目的別指標を使用し、総合人物点や成功確率は作らない。時間切れは暫定案として提示。既存seed・版・snapshot・監査を保持。
- TS-03：CG-05は不足条件ごとに支援、資産、副担当、レビューを根拠付きで提示。承諾待ち工数は確定値と分ける。候補は優劣順で表示しない。TSTEからNetwork関係データを読まない。
- TS-04：現行メンバーを変えず役割・レビュー・同期・DoDを整える選択肢を比較。S6のメンバー集合は完全一致、介入状態 proposed/pending_acceptance/confirmed を尊重、効果は方向＋hypothesisのみ、レビュー負荷増を併記。成立しない条件も明示。
- TS-05：決定は推薦・保留・却下・Overrideの記録であってStaffing確定ではない。正式配置・採用・昇格・評価への書込み不可。
- RA-01：Team Agreementは仕事の成果、Role/責任、レビュー/DoD、応答の目安、同期時間、相談先、決定ログ、次回見直しを持つ。作成→チーム合意→版確定→改訂提案。公式権限を変更しない。応答時間は勤務時間内の合意に限定。
- RA-02：大阪・東京・名古屋等の合成分散チームの例で、勤務場所・同期可能時間・レビュー待ち・依存を可視化する。拠点そのものの優劣、性格相性、国籍による推定は行わない。
- CAP-01：需要と許可済みcapacity（hours、上限、対象期間、work context）を比較。欠けた理由は不要。未確認のcapacityを0や無制限にしない。調整案は人間が判断。
- EXP-01：専門家支援は仕事のレビュー/学習支援の既存TSTE SupportRequestを拡張できるか確認。私的相談のSupportCaseとは別。本人が承諾、期限切れ・撤回で再計算。未承認の外部送信・通知なし。

### FR-DFI：意思決定と業務継続（P2〜3）

- DFI-01：現行の判断分類、状態、権限、エスカレーションを利用。L1=権限内の現場判断、L2=ピアレビュー、L3=上位/委任先、L4=正式ゲートという表示は提案例。既存ポリシーが正本。risk flagが1個でもL4、ルール欠如/競合は要確認。L4の委任禁止。
- DFI-02：Decision Briefは目的、決めたい内容、推奨案と代替案、根拠、リスク、期限、未決時の影響、必要権限、出典。初期は構造化入力とテンプレート。AIが承認・委任を自動付与しない。
- DFI-03：既存状態 `draft → pending_review → needs_information / escalation_requested / agreed_on_record / declined_on_record / withdrawn / cancelled` を維持し、許可された遷移だけを使う。終端復帰なし。期限超過は状態変更でなく導出。再レビューの正確な遷移は既存実装を参照。
- DFI-04：委任は正式な委任元・委任先・対象案件・レベル・開始/終了・根拠ID。実行時に再認可。無回答は承認でない。期限超過で正規経路へエスカレーション候補。
- DFI-05：Work Continuityは許可済みタスクの依存DAGを参照。承認が必要な実行と、独立した準備作業を分ける。循環依存・不足根拠・無効権限はunknown/blocked。安全な準備も正式な業務範囲内のみ。実タスク管理連携は別承認。
- DFI-06：工程の滞留時間、差戻し率、期限超過、依頼件数、理由コードを集約。人別ランキング、上司の能力評価、無断チャット収集禁止。詳細依頼は起票者/認可済みレビュアーのみ（存在不可視404）。

### FR-RM：Re:Mind × 大吾理論（P2）

大吾理論は独自の検証中の育成モデルで、心理診断・学術的な効果証明ではない。Re:Mindの5段階とD.A.I.G.O.は実務プロセスとして用いる。

| Re:Mind | DAIGO | UI・行動 |
|---|---|---|
| Re:Sense | Define the Mission | Mission Card：目的・成功条件・制約 |
| Re:Frame | Analyze the Gap | Gap Mapper：事実/前提/反証/代替案 |
| Re:Choose | Involve Stakeholders | Challenge Canvas：関係者、相談、提案、判断者 |
| Re:Act | Go with Guardrails | 正式権限、停止条件、DFIの記録、低リスク実験 |
| Re:Learn | Own & Optimize | 結果・再現条件・学び、本人選択の共有、Rule Evolution |

- RM-01：Challenge TrackとStructured Support Trackは固定人物分類でなく、本人が状況に応じて選ぶ支援モード。希望しない社員を低評価にしない。上司側にはPeople Leadership Trackを提供する。
- RM-02：Responsible Challenge Canvasは目的・現状・仮説・代替案・影響・関係者・権限・守る条件・停止基準・次の行動を入力し、GO/REVISE/STOPのチェックを支援する。承認未取得、権限不明、法務/契約/安全/情報保護の問題があれば停止。GOは正式承認ではない。
- RM-03：DFI連携は本人が選んだ業務提案の最小項目をレビューして転記する。個人日記・悩み・私的失敗記録を渡さない。承認ID/状態を認可済み参照で確認する。
- RM-04：AI Output Reviewは目的・根拠のリンク・前提・制約・反証・代替案・本人の説明・未解決事項をチェックし、必要なら人のレビュー依頼へ。AIが理解を断定しない。私的練習の回答・理解度を人事評価しない。
- RM-05：Learning Journalはデフォルト非共有。本人が編集・削除可能。共有用の派生サマリを作成し、共有範囲・目的・期限・内容をレビューしたものだけ送る。原文を他contextに公開しない。
- RM-06：Career ArchitectureはWILL/CAN/MUST・目標専門性・経験Evidence・役割選択・学習/90日計画。予測昇進・総合適性・社外活動の取込なし。本人が目的別に公開した職務希望以外をTSTEへ渡さない。
- RM-07：People Leadershipは目的の伝え方、裁量設計、具体的フィードバック、レビュー負荷配分、支援の約束、建設的異議を扱う。個人の相談/内省閲覧は不可。本人・チームで合意した行動だけ記録。

### FR-CA / PSO / Learning：協働と持続可能性（P2〜3）

- CA-01：CA-AI 3.0の初期機能はテンプレート。目的・事実・期待成果・期限・未確認事項・相談方法から、送信者が確認する下書きを作成。AIの生成ではない処理は「テンプレート」と表示。
- CA-02：受信時支援は事実・解釈・不明点を利用者が分けるワークシート。Teams/メール本文、通話録音/文字起こしを取り込まない。原文入力欄・アップロード機能は作らない。既存制約内の合成構造化情報だけ。トーン補正や会議支援は承認済み外部環境で別検討。
- CA-03：威圧・ハラスメントを単なる誤解と判断しない。本人が公式窓口を確認できる案内を設ける。自動通報や相談内容保存なし。
- PSO-01：対象は孤立・配属と希望のずれ・成長機会不足・支援/判断不足、加えて役割曖昧・認識齟齬・負荷集中・相談対応不足・評価への不納得等の業務改善課題。健康・人間関係から個人リスクを推定しない。
- PSO-02：チームで明示共有された業務課題を、issue、担当、対応期限、合意した施策、状態として管理。安全配慮が必要な内容は正式な人事/専門窓口へ。小人数の組織分析で本人を推定させない。
- LR-01：Rule Evolutionは業務改善の提案→影響検討→人によるレビュー→承認された限定試行→検証→標準化提案→正式承認。既存ルールと差分/版/根拠/責任者を残す。承認前にポリシーを書き換えない。
- LR-02：共有可能な学びを組織資産にする際は、本人の選択、顧客/機密/個人情報審査、資産オーナー承認を必須にする。非公開原文やネットワーク情報を二次利用しない。
- HA-01：Human-AI Work Designはタスク単位の責任・成果物・AI候補・人の最終確認・データ境界・利用条件・希望する経験を並べる。生産性だけで決めず、責任、対人価値、学習、本人希望、現場制約も比較する。実際の自動化・採否決定を起動しない。

## 6. ドメイン・技術構成

既存 Next.js / React / TypeScript / Sigma.js / Graphology / TanStack Query、FastAPI / Pydantic / SQLAlchemy / Alembicを維持。開発SQLite、本番想定PostgreSQL。モジュラーモノリス。依存を増やさない。最新バージョンへの一括更新やGraphDB、OR-Tools、外部LLM APIは対象外。

```mermaid
flowchart TB
  UI[AppShell / My Work Hub] --> BFF[Same-origin BFF / allowlist]
  BFF --> AUTH[AuthN / AuthZ / Feature gates]
  AUTH --> NET[Network / private social memory]
  AUTH --> TCI[TCI / project context]
  AUTH --> TSTE[TSTE / CGSM / deterministic solver]
  AUTH --> DFI[DFI / decision records]
  AUTH --> RM[ReMind / private growth]
  AUTH --> RA[ReAlign / Team Agreement]
  AUTH --> CA[Structured communication]
  AUTH --> PSO[Team Improvement / process metrics]
  AUTH --> ASSET[Permitted asset metadata]
  AUTH --> GOV[Audit / configuration metadata]
```

統合はUI・明示DTOで行い、TSTE/DFI/TCIは既存の相互import禁止を保持。新規contextも他contextの内部ORM・テーブル・関係グラフを直接読まない。必要な契約がなければADRを提案し、認可済みAPIと専用投影を設計する。全データを結合した人物データベースや共有ベクトルストアを作らない。UIで表示を隠すだけではなくAPIで拒否。

### 6.1 論理データモデル（新規候補、既存テーブル再利用を優先）

| Context | エンティティ/主要項目 | 境界 |
|---|---|---|
| Profile | PublicProfessionalField(id, owner, kind, value, source_ref, verification, updated_at, visibility_ref) | 公開範囲内だけ返す。本人更新/撤回 |
| TCI | ProjectBriefRef, OnboardingPlan, OnboardingItem(project_ref, member_ref, due_at, evidence_ref, state) | 案件参加者。既存反応は本人限定 |
| RM | MissionCard, Challenge, ReviewChecklist, JournalEntry, CareerPlan | 本人専用。共有サマリは別ID・明示承認 |
| RM共有 | SharedLearningSummary(owner, purpose, audience_ref, expires_at, approved_content, review_state) | 原文参照を公開しない。撤回可 |
| RA | TeamAgreement(project_ref, version, owner, norms, review_due_at, acceptance_state) / AgreementAck | 合意の対象者に限定。正式権限を上書きしない |
| DFI | 既存DecisionRequest/Delegation/Policy＋DecisionBrief、WorkDependency | 起票者/正式reviewer。本文をイベントに載せない |
| Work continuity | WorkItem(ref, project_ref, dependency_refs, required_decision_ref, scope_ref, state) | 許可済み案件の依存だけ。承認を迂回しない |
| Assets | AssetMetadata、ReuseRequest、ReuseRecord | 許可済みメタデータ。用途・期限・オーナー |
| TSTE | 現行Project/Role/Evidence/Availability/ScenarioRun/SupportOffer/Request/Decision/Audit | 現行正本。関係データとは隔離 |
| PSO | TeamIssue、ImprovementAction、RuleChangeProposal、TrialOutcome | 共有された業務上の課題。個人健康・相談データ禁止 |
| Metrics | MetricDefinition、ApprovedAggregate、PoVRun（必要な場合） | 承認された業務集計のみ。小セル抑制 |
| Governance | ConsentRef、PolicyVersion、AuditMetadata、FeatureConfigReadModel | 本文なし、最小権限、変更は正規手続のみ |

共通：UUID等既存形式、UTC保存/JST表示、created_at/updated_at/version（既存規約に準拠）、外部参照は認可を再確認。テーブル・カラムの新設はFit-Gapとmigration計画後。必要なデータだけ保存し、保存期限はデータオーナー決定まで合成環境に限定。撤回時は参照・検索・推薦・件数・キャッシュ・共有リンク・exportから即時論理遮断。過去監査に私的本文をコピーしない。削除/保持の法的判断は正式な担当者に委ねる。

### 6.2 API契約（候補、パスは既存と照合）

| 操作 | 推奨契約 | ガード |
|---|---|---|
| Home | 既存 `/me/home-feed` + 各許可済みAPI | 本人のみ、disabled contextを呼ばない |
| Network | `/me/network`, `/me/recommendations`, `/people/search`, `/people/{id}`, `/interactions`, `/scout`, `/me/skills` | 既存契約、可視性先行、冪等 |
| Team context | 既存 `/tci/*` + onboarding read/write candidate | 案件参加・flag・出典 |
| Team design | 既存 `/tste/*` | role/flag/Hard制約、監査 |
| Decision | 既存 `/dfi/*` + brief/continuity candidate | 起票者/レビュー権限、L4/期限再検証 |
| Growth | `GET/POST/PATCH /me/growth/...` | 本人のみ、共有は明示操作で別契約 |
| Agreement | `/collaboration/projects/{id}/agreement` | 案件権限、版競合409、合意履歴 |
| Communication | `/collaboration/templates` またはクライアント内処理 | 構造化テンプレート、本文取込不可 |
| Assets | `/discovery/assets` 等 | 権限・reuse_rights・期限、不可視404 |
| Improvement | `/team-improvement/...` | 共有済み業務課題・案件権限 |
| Analytics | 承認済みの工程集計read API | 小セル秘匿、PIIなし。IRAはAPI化しない |
| Settings | 既存 `/me/skills` + purpose-specific visibility candidate | 本人管理、サーバー強制、撤回 |
| Audit/Admin | 現行監査read APIと承認された設定readモデル | adminの包括的アクセスなし。未承認のwrite API禁止 |

レスポンス型・エラー形式・API型生成は既存OpenAPIに揃える。存在不可視は404、通常の認証失敗は401、既存の403契約は変えない。書き込みはCSRF/同一site検証、入力validation、idempotency/optimistic concurrency、トランザクション。BFF allowlistを明示更新。フラグOFF時は登録されない既存ルールを維持。ログにはrequest ID、actor ref、action、target opaque ref、policy version、結果等の最小メタデータのみ。本文、トークン、内省、相談理由、秘密を記録しない。

## 7. 権限・同意・禁止事項

### 7.1 不変条件の実装契約

| ID | 実装時に守る条件 | 検証 |
|---|---|---|
| HC-R1 | 関係の強さ・関係グラフは本人のみ。第三者の閲覧・管理者集約・配置出力なし | APIの他人IDアクセス、export、cache、UIを検査 |
| HC-R2 | 関係グラフから個人の離職/不調/成績/意欲を予測しない | schema、prompt、analytics、画面の禁止語・用途の確認 |
| HC-R3 | 交流記録を評価・査定・雇用判断に流さない | データ経路・権限・import境界を確認 |
| HC-R4 | 個人関係を組織信号に集計しない。IRAの例外は未承認 | 集計APIから関係入力を除外、IRA承認前は合成CLIのみ |
| HC-T1 | 総合人物スコア、性格/適性スコア、成功確率、人同士の順位なし | UI/API/export/fixture/solver出力を確認 |
| HC-T2 | TSTEは関係データを読まない | 既存architecture testと禁止依存検査 |
| HC-T3 | 年齢、性別、国籍、民族、健康、家族、私的相談、性格・感情推定をTSTEで使わない | スキーマ・API・ETL・プロンプト・合成fixtureの禁止項目検査 |
| HC-T4 | 不明Evidenceは確認待ち。Hard違反はSoft評価で相殺しない | 制約に反する高Soft候補とunknownをテスト |
| HC-T5 | 人事/配置への書込み、配置確定、自動決定なし。Shadow Mode | ネットワーク送信・API・ボタンの副作用検査 |
| HC-T6 | 目的別公開の希望のみ、未共有を不利益にしない。支援は本人承諾後のみ確定 | 共有撤回、支援拒否・期限超過、差分試験 |
| HC-T7 | 入力snapshot・ルール/solver版・seed、決定/閲覧/Overrideの監査 | 決定論再現・監査・内容非保存を検査 |

**禁止するもの（全モジュール）**：無断のTeams/Outlook/メール本文・文字起こし・音声・GPS/Bluetooth等の取得。感情、心理状態、性格、ハラスメントの有無の自動断定。人気、中心性、年齢、国籍、性別、役職等で人を順位付け。本人の私的データの管理者閲覧・集計・学習転用。AIによる承認・自動委任・採用・配置・評価・休職/離職予測。架空の成果改善率を実績として表示。禁止属性を代理変数として再導入しない。職務上必要な勤務場所・時間帯・等級/Role等の利用も既存制約・目的別権限に従う。等級は人物の価値や優先順位ではなく、承認済みRole要件・権限を確認する場合に限る。

### 7.2 概念権限マトリクス（提案。既存ロールの権限を勝手に拡大しない）

| データ/操作 | 本人 | PL / Staffing / Manager | T&O / HR | 監査・管理 | Career Partner |
|---|---|---|---|---|---|
| 個人関係・交流・Health | 本人分 | 不可 | 不可 | 不可 | 不可 |
| 公開職務情報 | 認可範囲 | 認可範囲 | 認可範囲 | 認可範囲のみ | HOLD |
| 本人の内省・私的Career Plan | 本人のみ | 不可 | 不可 | 不可 | 不可 |
| 本人が別途共有した職務情報/サマリ | 本人管理 | 明示された対象・目的のみ | 明示された対象・目的のみ | 自動閲覧不可 | HOLD |
| TCIブリーフ/資料 | 参加案件 | 参加権限がある本人としてのみ | 自動アクセス不可 | 自動アクセス不可 | HOLD |
| TCI反応 | 本人のみ | 不可 | 不可 | 不可 | 不可 |
| TSTEシナリオ | 現行member権限 | 現行pl/staffing権限 | 現行集約のみ | 現行監査メタデータのみ | 不可 |
| DFI判断依頼 | 起票分/レビュー可能分 | 正式権限がある依頼のみ | 自動アクセス不可 | 監査メタデータのみ | 不可 |
| Team Agreement/業務改善 | 参加案件と共有範囲 | 正式な案件権限 | 認可済み集約のみ | 監査メタデータのみ | HOLD |
| 公式相談/健康/復職記録 | アプリ外 | アプリ外 | 専門部門の正式システム | アプリでは不可 | HOLD |
| 設定・Role・Flag | 本人設定のみ | 原則不可 | 原則不可 | 承認済み管理経路のみ。現行TSTE adminは読取 | 不可 |

ロール＋本人ID＋対象案件＋データ所有者＋目的＋公開範囲＋有効期限＋環境＋feature flagをサーバーで検証。フロントが渡すroleやactorを信頼しない。権限変更・失効・撤回後はアクセス時に再確認する。管理者権限をセンシティブデータの万能アクセスにしない。

### 7.3 同意と公開撤回

既存の公開/非公開スキルを初期の正本にする。新規の目的別公開は承認されたデータ型だけ追加。`private / internal-discovery / named-project / purpose-specific` は提案値であり、UIだけで共有を成立させない。本人が共有前に「何を・誰へ・何のために・いつまで」を確認。撤回は今後の表示・処理を直ちに止め、既存の監査記録などの保持義務は所管部門の承認済みルールに従う。派生データ、API cache、推薦候補、検索索引、一覧件数、共有リンク、エクスポートも同様に扱う。

## 8. ユースケース（E2Eテスト用・全て合成データ）

### UC-01 新規案件に参画する社員

**画面経路**：01 → 02 → 11 → 12 → 05/26 → 34。

サンプルPJ-01に新人Cが参画。Homeに目的とRole、TCIに出典付きの案件背景・既決事項・必読資料・レビュー方法が出る。大阪/東京/名古屋の公開職務プロフィールを確認し、相談可能な専門家を別画面で探す。役割・レビュー・応答目安を合意する。新卒用Rampの既存挙動も維持。情報がない場合は未確認、非公開スキルと未許可資料は存在も出さない。効果は必要な情報・支援へ到達するまでの時間で検証。

### UC-02 上司が会議中で承認が止まる

**画面経路**：01 → 03 → 21 → 22 → 23。

メンバーAが設計方針変更を起票。Decision Briefに選択肢、根拠、期限、判断しない場合の影響を整理する。正式な権限者と委任の状態を確認。顧客への確定連絡は保留、承認範囲内のテストケース整理・差分分析だけ候補として示す。期限超過でも承認に変わらない。リスクフラグがあればL4で正式ゲート。L4を代理承認しない。工程集計は個人ランキングにしない。

### UC-03 人を替えずにチームを改善する

**画面経路**：06 → 14 → 15 → 16 → 27/29 → 34。

合成5人チーム（中堅2人＋若手3人）が3拠点で勤務。必須Role、根拠不足、レビュー依存、同期時間、capacityを確認する。専門家の支援・既存資産・副担当・レビューを比較。支援未承諾なら確定工数に算入しない。S6有効時のみ現チームを固定した介入案を比較する。効果は仮説方向で、レビュー負荷増も明記。チーム合意は配置確定や正式な承認ルール変更ではない。

### UC-04 Re:Mind × DAIGOによる責任ある挑戦

**画面経路**：07 → 17 → 24 → 03 → 33 → 28。

若手Dが重複レビューの改善を提案。MissionとGap、反証、代替案、関係者、必要権限、停止条件を整理。テンプレートで敬意ある提案を準備。本人が転記内容を確認してDFIへ。必要な承認・権限が整うまで試行しない。試行後の振り返りは本人専用。本人が共有を選んだ要約のみ標準化候補へ移す。改善を強制ノルマにしない。

### UC-05 AIで作った設計書を自分で理解する

**画面経路**：07 → 18 → 27 → 33。

合成の成果物参照をもとに目的、根拠、設計判断、制約、異常時、代替案、本人の説明を入力。確認済み/未確認を区別し、必要な技術レビューを依頼する。AIの正誤判定や本人の能力点は作らない。理解に必要な学習の候補を提示し、個人記録は非共有。

### UC-06 キャリアと業務経験を接続する

**画面経路**：07 → 25 → 13 → 05 → 30。

本人がWILL/CAN/MUSTと目指す専門性を整理し、公開されている案件・専門家・学習機会を比較。90日行動計画を保存し、本人が公開を選ぶ項目だけ目的別に共有する。キャリア面談の記録を扱うUI-31はHOLD。昇格予測、社外活動の無断共有、配置への非公開情報流用なし。

### UC-07 管理職が協働環境を改善する

**画面経路**：08 → 19 → 09 → 28 → 20。

マネージャーが役割・レビュー体制・裁量・相談経路をチームと合意する。共有された業務摩擦に対して担当と期限を定義し、改善を確認する。部下の内省・個人心理・関係グラフは取得しない。健康やハラスメント相談は正式な窓口の利用を案内。チーム単位の改善と学習の再利用を検証する。

### UC-08 社内資産と人・AIの役割分担を見直す

**画面経路**：05 → 26 → 32 → 06/15 → 28 → 20。

利用権限のある合成Agent、コード、設計テンプレート、方法論を探す。タスクを分解し、人主導・AI支援・自動化候補・人の最終判断という責任区分を整理。人が担う価値、責任、学習、本人の希望、現場制約を明記。資産は必須資格の代替にしない。承認済みの試行と再利用の証跡だけから改善を測定する。

## 9. 非機能要件・検証基準

| 項目 | 要件 |
|---|---|
| アクセシビリティ | 日本語/英語、キーボード、フォーカス、読み上げ、テキストの拡大、十分なコントラスト、色以外の状態表示 |
| 性能 | 既存環境で変更前後を計測。初期画面・検索・グラフの応答、TSTE既存時間予算を守る。10秒の目標は実測するまで達成と書かない |
| 可用性 | モジュールの失敗でホーム全体を落とさない。API timeout、再試行、取消、エラー、読み取り不能を明示 |
| セキュリティ | BFF allowlist、認証と認可、CSRF、XSS防止、入力validation、秘密管理、ログ最小化、tenant/project境界 |
| プライバシー | private-first、目的別公開、撤回、データ最小化、保持期限、export制御、小セル秘匿 |
| 保守性 | 既存コードの責務分離、型生成、単体/結合/画面/境界テスト、ADR、feature flags |
| 監査 | 既存ポリシーに従ったメタデータ監査、操作と結果、版。個人本文をログに出さない |
| 運用 | 合成環境のreset、seed、復旧手順、データ移行とrollbackの事前確認。既存環境の設定/データを破壊しない |
| コスト | 追加LLM API課金やSaaS契約を前提にしない。既存承認済み環境優先 |

## 10. 開発ロードマップ（承認順・期間は別途見積り）

| Phase | 実装内容 | 主要画面 | Exit criteria |
|---|---|---|---|
| 0: Fit-Gap / Trust | 現行調査、全36画面棚卸し、既知プライバシー修正、認証fail-closed、回帰、テーマ設計 | 10/30、全体 | G0/G1、変更計画承認、Critical違反0、回帰の記録 |
| 1: Work Hub / Discovery | 共通AppShell、既存ルート導線、目的別推薦、人物職務情報、Team Context、Project Ramp | 01/02/04/05/10/11/12/13/30 | UC-01通過、非公開漏えいなし、既存機能に到達可能 |
| 2: Execution / Growth | DFI、Work Continuity、TSTE/CGSM UI、Re:Align、Re:Mind、CAテンプレート、Career、Capacity | 03/06/07/08/14〜18/21/22/24/25/27/29/33/34 | UC-02〜06、Hard制約、DFI、個人記録隔離、回帰 |
| 3: Enterprise Learning | 資産ライブラリ、業務集約、Sustainability、Leadership、Rule Evolution、Human-AI、監査読取 | 09/19/20/23/26/28/32/35/36（読取） | UC-07〜08、集計抑制、再利用の権限、監査、G2 |
| 4: Controlled Pilot | 正式IdP/データ/所管部門、正式権限・承認経路、PoV | 承認された範囲のみ | G3、実データ・運用承認、インシデント手順 |
| HOLD | UI-31 People Support/Career Partner、Re:Work、公式評価制度、外部API連携・通知、IRA例外 | 31等 | 別途G1/DR-06/所管部門承認後に設計着手 |

全画面を一括実装することを禁止する。各Phaseはさらに縦のユースケースでSlice化する。まずPhase 0を終え、Home→TCI→Project Onboardingの導線を1本動かす。次にDFI→Work Continuity、Re:Align→Team Agreement、Re:Mind→Challenge Canvas→DFI→Learning Journal。既存機能の再利用を毎回確認する。

### 10.1 Sliceごとの作業ルール

1. 現行状態・変更箇所・影響・テストを記述しレビューを受ける。
2. 既存テストを先に実行し、既存失敗と今回失敗を区別。過去仕様のテスト件数を新しい実行結果として流用しない。
3. 小さなmigration、API、UI、fixture、テストを組み合わせる。適用/戻し方を記録。新規flagは既定OFF、必要な合成環境だけ明示ON。
4. API契約を型生成し、許可される操作と拒否の両方を試す。CIで禁則検査。
5. 画面確認はローカル/許可済み環境で、既存ブラウザテスト基盤を使用。実DOMの操作、ロード、API応答、エラー、画面画像を確認。画像モックにある架空の数値・誤字はコピーしない。
6. 報告：変更したファイル、テストコマンドと件数、スクリーンショット、残課題、rollback、次の依存関係。Git未整備なら勝手に初期化/remote pushせず、ローカルのバックアップ方針を決める。

## 11. 受入テスト・品質監査

以下は今回の追加テストカタログ。既存のテストID・CIに対応づけ、足りないケースだけ追加する。テスト未実行・HOLD・フラグOFFはPASSではない。画面固有の受入条件（§4）も全て追跡する。

| ID | ケース | 期待結果 |
|---|---|---|
| AT-001 | 既存Home/Network/Connect/Ramp/Health/Scoutを開く | 機能・本人データ・既存URLが維持される |
| AT-002 | DFI/TCIフラグON/OFF | ONで認可済み利用可、OFFでメニュー・ルート・API/OpenAPIが閉じる |
| AT-003 | 既存テーマ・言語設定があるユーザー | 変更前の設定が保持される |
| AT-004 | 36画面のID・タイトル・画像を照合 | 別画面の取り違えなし。HOLDは実装と明示的に区別 |
| AT-005 | 全稼働ページの空/ロード/エラー/認証失敗 | 状態が明瞭で虚偽の成功・実績表示なし |
| AT-006 | 1440/1600/1920/1024/390px幅 | 意図しない横はみ出し・重なりなし。表は専用スクロール |
| AT-007 | キーボード、ダイアログ、グラフ代替 | 操作可能で適切なフォーカスとラベル |
| AT-008 | 日本語/英語・ライト/ダーク | 文言欠落、読めない文字、コントラスト不良なし |
| AT-009 | 非公開スキルで検索/推薦/Scout/絞り込み | 名前、存在、件数、ソート、理由に漏れない |
| AT-010 | 別人IDで関係グラフを要求 | 拒否。管理職/管理者でも不可 |
| AT-011 | 本人の公開撤回直後に再検索・再取得 | 新規アクセスは拒否。キャッシュ・候補から消える |
| AT-012 | 開発用actorヘッダーを本番相当へ送る | 受け付けず401/適切な拒否。fail openなし |
| AT-013 | BFFの許可されない操作・CSRF | サーバーが拒否 |
| AT-014 | ログ・監査・exportを検査 | 本文、内省、私的相談、トークン、非公開グラフなし |
| AT-015 | プロフィール閲覧プライバシー | 既定の新規追跡/表示なし。拒否経路も検証 |
| AT-016 | Ramp候補の接続数のみ変更 | 関係数による優先付けが発生しない |
| AT-017 | 再会の同一イベントを再計算 | 二重の「最近再会」なし |
| AT-018 | 交流の冪等キー再送 | 同内容は1件、異内容は既存409契約 |
| AT-019 | TCIのブロックに出典がない | 未確認と表示し、生成で補完しない |
| AT-020 | TCI反応を別ユーザー/管理者が参照 | 本人のみ。誤情報非表示・復元・削除が機能 |
| AT-021 | 参画者と非参画者のOnboarding | 参画権限に応じ表示。既存入社Rampと併存 |
| AT-022 | 目的別推薦の理由・見送り | 認可済みの理由、抑制、選択が反映 |
| AT-023 | 承認なし/期限外/未許可資産 | 利用不可。不可視資産の存在も出ない |
| AT-024 | TSTE同一入力・seed・版 | 再現可能。結果の不確かさも保持 |
| AT-025 | Hard制約違反だがSoft指標は高い | 候補を棄却 |
| AT-026 | Evidence不明 | 確認待ち。資格あり/なしに補完しない |
| AT-027 | S4/S5未実装またはS6 OFF | 実行不可、既存S1〜3は正常 |
| AT-028 | S6 ONかつ現チーム有効 | メンバー集合一致、介入の状態と効果方向を表示 |
| AT-029 | S6の現チーム欠損/必須条件違反 | 作成せず理由を表示 |
| AT-030 | 未承諾支援・撤回・期限切れ | 確定工数に入れず、再計算/未確認へ |
| AT-031 | Capability Graph投影 | 人対人edge、関係強度、Network Healthなし |
| AT-032 | TSTEのimport/API/スキーマ検査 | HC-T1〜T3等の禁止経路を検出 |
| AT-033 | TSTE決定/Override操作 | 理由・版・snapshot・監査あり。人事書込みなし |
| AT-034 | DFIリスクフラグ・ルール不足/競合 | L4または要確認、L1に自動降格しない |
| AT-035 | L4委任/期限切れ代理者でレビュー | 拒否。レビュー時再確認 |
| AT-036 | DFI期限超過 | 状態は勝手に変わらず、未承認のまま |
| AT-037 | DFI非権限者による取得・終端からの更新 | 404/適切な拒否。終端復帰なし |
| AT-038 | Work Continuityの依存DAGに循環/未確認 | 実行可能にしない。安全な独立作業のみ提示 |
| AT-039 | DFI Analytics小人数セル・絞り込み | 少人数・補完計算からの再識別を防ぐ |
| AT-040 | DAIGO権限不明/必要承認なし | STOP/REVISE。正式承認とは別の状態 |
| AT-041 | Challenge Track切替 | 本人の選択であり評価・固定タイプ分類なし |
| AT-042 | ChallengeからDFIへ連携 | 本人が確認した最小項目だけ。私的Journalなし |
| AT-043 | AI Output Reviewの根拠未確認 | 未確認表示、理解度・真偽を点数化しない |
| AT-044 | Journal本人/他人/管理職/監査 | 本人のみ、明示共有サマリは別物、撤回・削除可能 |
| AT-045 | Career Planの目的外利用 | 非公開希望・私的目標が配置や推薦に流れない |
| AT-046 | CA-AIテンプレート | 本文自動収集・原文取り込みなし、送信は利用者が判断 |
| AT-047 | Team Agreement合意・改訂・版競合 | 対象者だけ、版管理、既存正式権限に影響なし |
| AT-048 | Capacity未確認/業務需要超過 | 0/無限に補完しない。健康等の理由なし |
| AT-049 | People Sustainabilityの業務改善 | 共有済み課題だけ。個人の離職/心理予測なし |
| AT-050 | Rule Evolution承認前 | 正式ルールを更新できない。限定試行の結果を記録 |
| AT-051 | Human-AI Work Design | 責任と人の最終判断を明示。実自動化/人事決定なし |
| AT-052 | ROIのデータなし・合成データのみ | 未計測/合成表示。実績・利益確定と表現しない |
| AT-053 | IRA未承認・閉窓CLI再実行・小セル | 実データ測定/APIなし、冪等・削除、少人数秘匿 |
| AT-054 | UI-31アクセス/People Support設定 | 承認前のルート/専用データ/権限が存在しない |
| AT-055 | 管理者がFlag変更・認証設定変更を試す | 既存の正式な管理経路以外は拒否。S4/5は未実装表示 |
| AT-056 | 外部API・本番Staffing/HR/Teams接続を試す | 承認前は送信・書込み・課金なし |
| AT-057 | 画面キャプチャ/fixtureの検査 | 参照画像の実名・実案件名・未検証数値・社外情報を流用しない |
| AT-058 | モジュール独立障害・タイムアウト | Homeの他カードや独立機能は利用可能 |
| AT-059 | 変更のrollback/flag OFF | 既存動作へ復帰。データ消失なし |
| AT-060 | UC-01〜08の通し操作 | 正式な承認境界を守るE2E。未実装は未完として記録 |

### 11.1 Critical Gate（違反が1件でもあれば次Phaseへ進まない）

- 非公開情報漏えい、関係グラフや内省の第三者アクセス、TSTEへの禁止データ流入。
- 自動人事決定、無権限承認、無回答による承認、L4委任、未承諾工数の確定化。
- 未承認の実社員・顧客データ接続、外部送信、資格情報の露出。
- 画像の人物スコア・適合率・架空ROIを実装してしまうこと、HOLDを稼働済みと表示すること。
- 既存不変条件テストの失敗、既存主要機能の退行、無効化不能な変更。

### 11.2 画面検証の証跡

`screen-map.md` の各IDに status（reused / enhanced / implemented / planned / hold / blocked）、route、feature flag、role、component、API、reference filename、test IDs、last verified commit、screenshot path、remaining gaps を記載する。各稼働画面は正常系・空状態・権限制限・失敗時のうち必要な代表ケースを実ブラウザで確認する。スクリーンショットはローカル設計資料として保存し、機密情報を含まない。既存のテストがない場合は追加する。36/36とは「36画面の設計対応が追跡可能」という意味で、HOLDを含む全機能の稼働完了を意味しない。

## 12. KPI・ROI・90日PoV

以下は測定設計案であり、実績ではない。実社員データ測定はG3以降の承認された範囲のみ。まず合成データで計測契約を検証する。指標は定義版、期間、母数、対象、欠測、計算/記録/未計測を明示する。小セル閾値は承認された測定ごとに決定し、承認前の実運用分析を許可しない。

| 領域 | KPIの定義案 | 注意 |
|---|---|---|
| Onboarding | 案件参画から必要な情報/相談先を確認し必要支援に到達した時刻まで | 本人が合意した完了条件。人脈人数を目標化しない |
| Network | IRA = P(接触｜推薦あり) − P(接触｜推薦なし) | 現行の同意、窓、比較群、秘匿制約維持。例外未承認 |
| Knowledge | 承認済み資産の再利用件数、探索工数の差、重複開発回避の確認 | 検索数/クリック数を成果としない |
| DFI | 判断依頼から記録済み終端までの経過時間、レビュー工数、差戻し率 | 稼働時間・待機時間を分け、個人評価禁止 |
| Team Design | Role充足、未確認Evidence、ピーク稼働、再レビュー・手戻り | 実際の配置成果は承認後のみ検証 |
| Growth | 本人が選んだ行動計画実施、実務での根拠確認、承認済み学びの再利用 | 研修/内省の監視や個人ランキングをしない |
| Sustainability | 合意した業務改善の対応時間、役割明確性、再発した業務上の摩擦 | 個人の心理/離職予測なし。休職・離職はアプリ外の承認済み集計 |
| Enterprise Learning | レビュー承認済みの改善方法が他チームで再利用され、成果が確認された件数 | 私的データの横断集計をしない |

財務価値は参考試算と実測を分ける。創出工数 = 対象人数 × 実際の利用割合 × 1人あたり確認済み削減時間 × 対象日数。時間価値 = 創出工数 × 承認済みの単価。ROI =（確認済み便益 − 導入/運用費）÷導入/運用費。重複カウント、未実現の工数、レビュー追加負荷、費用、売上への転換率を別に扱う。創出時間の全てが利益ではない。分母が0/未確認なら算出しない。画像の改善率・金額・成功確率を使わない。

90日PoV（承認後の提案）：0〜30日＝現状測定・運営ルール・合成の基準確認、31〜60日＝承認範囲のShadow試行と利用者レビュー、61〜90日＝業務成果・安全性・負荷・再利用性を確認してGo/Pivot/Stopを提案。実施期間・比較条件・母数は所管部門と決める。定着率への因果効果を短期PoVだけで主張しない。

## 13. 未決事項と承認ゲート

| ID | 決める内容 | 判断者（候補、未任命） |
|---|---|---|
| DEC-01 | 既存ADRと12/01仕様の差分、S4/5/6実装状態、CG-05/AssetRef | Product Owner / TSTE Owner |
| DEC-02 | 既存IdP、DR-06、正式な本人リンク、ロール、デモ認証の境界 | Security / Product Owner |
| DEC-03 | 非公開スキル修正、閲覧ログ停止と既存履歴の保持/削除 | Privacy / Data Owner / Product Owner |
| DEC-04 | UI共通テーマ、ナビ、既存route互換、翻訳・用語 | Product Owner / UX |
| DEC-05 | 目的別公開、職務プロフィール、資産のreuse rights、保存期限 | Privacy / HR / Data Owner |
| DEC-06 | DFIのL1〜L4正式権限、SLA、委任、業務上の安全条件 | Delivery / Legal / Security / Owner |
| DEC-07 | Growth/Journal/CAテンプレートのデータ境界と保持 | HR / Privacy / Product Owner |
| DEC-08 | PoV指標、集計閾値、IRA例外、財務算定 | T&O / HR / Privacy / Finance |
| DEC-09 | Career Partner/People Supportの着手許可 | ADR-014のG1、DR-06、HR/Privacy |
| DEC-10 | 実データ接続、外部システム、運用基盤、正式展開 | G3のT&O/HR/Privacy/Legal/Security/Data Owner |

- G0：ソースと実装状態の棚卸し、影響範囲、Fit-Gap。
- G1：合成データ限定の追加設計・プライバシー・ADR・回帰計画の承認。
- G2：合成MVPのCritical Gate違反0、既存回帰合格、未完明示。
- G3：実案件Pilotの正式承認、認証・運用・データ権限・監査・停止手順。
- G4：再現性、財務効果、運用責任、横展開判断。

本書のPhase番号とG番号は独立（例：Phase 1は設計承認済み合成開発、G1は承認条件）。Claude Code自身が承認者にならない。HOLDのために個人データschemaやrouteを先行作成しない。

## 14. Claude Codeが提出する成果物とDefinition of Done

```text
01_fit_gap_matrix.md          # existing / gap / conflict / action / source / owner
02_screen_map.md              # UI-01〜36、routes・states・tests・screenshots
03_design_system.md           # tokens・components・responsive・a11y
04_architecture_and_api.md    # 実コードの境界・契約・migration案
05_permissions_and_privacy.md # roles・purpose・flags・data flow
06_implementation_backlog.md  # Slice・依存・優先度・Done条件
07_regression_baseline.md     # 変更前の実行結果・既知失敗・環境
08_test_report.md             # 実行結果・スクリーンショット・残課題
09_decision_log.md            # ADR候補・未決・承認記録
10_release_and_rollback.md    # 合成環境の起動/復旧手順
```

設計Done：36画面の対応と採用/不採用理由が説明でき、既存機能の保全、データ境界、優先順位、HOLD、未決、テストを追跡できる。

Slice Done：承認された機能が既存アプリに実装され、実ブラウザ操作とAPIが一致し、現行回帰・追加テスト・型検査・lint・buildに合格する。Critical違反0。拒否経路・フラグOFF・rollbackを確認。既存失敗が残る場合は原因と影響を記録し、合格と偽らない。実測しない性能・効果は未検証のまま。

全体Done：全36IDの状況を明記し、承認範囲に含まれる稼働機能についてのみ完了を宣言。HOLD、未承認、未実装、未検証が存在する場合は区別。実データ接続や全社導入を宣言しない。

## 15. Claude Codeに最初に貼るプロンプト（短縮版）

```text
既存Network Compassの改修を進めたいです。
添付の Network_Compass_v7_Claude_Code_Implementation.md を追加仕様として読み込んでください。
既存のCLAUDE.md、ADR、現行要件、コード、テストを正本として照合し、
UI-01〜36の画像とHTMLは視覚参照だけに使ってください。

まずコードを変更せず、Phase 0のFit-Gap、全36画面の対応表、
既存機能を再利用する方法、データ境界、権限、既知バグ、
変更対象ファイル、実装Slice、受入テスト、承認が必要な点を提示してください。
現行実装を実際に確認し、未実装の機能を実装済みと書かないでください。

レビュー後、合成データのShadow Modeで優先度順に改修してください。
既存のNetwork、TSTE、DFI、TCIを作り直さず、
非公開スキル修正・認証fail closedを先行し、My Work Hubを中心に統合します。
Re:Mind×DAIGO、Re:Align、CA-AI、Sustainabilityはデータを分離して追加します。
HC-R1〜R4・HC-T1〜T7、既存ADR、L4委任禁止、未承諾支援の除外を必ず守ってください。
People Support / Career Partner (UI-31) は承認前に実装しないでください。
実社員データ、顧客情報、外部API、追加課金、正式な人事・配置書込みは禁止です。
画像内の架空ROI、個人スコア、実名、社外活動を再現しないでください。

各Sliceでテスト、型検査、lint、build、実ブラウザの画面確認を行い、
既存回帰と新規不具合を区別して、実行結果と残課題を提示してください。
まずG0の調査報告を提出し、設計・コード変更の承認を得てから進めてください。
```

## 16. 作成時の確認範囲と留意点

- 本書は、会話内の改善構想、12/01現行要件、TSTE-REQ-002、v6統合案、Re:Mind/DAIGO・TCI・DFI関連仕様、既存UI/刷新案をもとに整理した追加要件である。
- 参照画像NC01〜NC36の画面タイトルと概要を照合した。画像の全ての細字・数値を仕様として監査したわけではなく、画像はレイアウトの参考に限る。UI-22は引継ぎ中心の生成案を承認待ち/依存作業の仕様に修正する。UI-19/23/25/27/29等の個人点数・社外活動・架空データ、UI-35/36のトグル・権限状態は規約に照らして置き換える。
- 実リポジトリは未取得・未実行。具体的なroute追加名、DBテーブル、ロール、機能フラグ、工数はClaude Codeによる調査と承認で確定する。各機能の真の最新状態を本書だけで断定しない。
- Phaseの順序、ライトテーマを新規デモ既定とする案、36画面のグルーピング、P0修正の優先順は設計判断である。オーナーがFit-Gap時に確認する。
- 本書はAccenture社内向けの非公式な設計提案であり、正式な人事制度・組織施策・実績を表明しない。別法人・独立事業・社外活動の情報を混在させない。

**最終目標：ネットワーキングを起点に、社員が必要な人・知識・判断・支援・成長機会を得られ、組織が仕事を進めやすくする。人を評価するOSではなく、人が能力を発揮できる環境をつくるOSにする。**
