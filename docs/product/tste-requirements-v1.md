# 要件定義書：Talent Scenario & Team Design Engine

**副題：Network Compass × Growth Compass × Project Compassで実現する、AI時代の複数シナリオ型チーム設計・配置意思決定支援**

| 文書属性 | 内容 |
|---|---|
| 文書ID | TSTE-REQ-001 |
| バージョン | v1.0（PoV実施前ドラフト） |
| 作成日 | 2026年11月7日 |
| 対象 | Accenture社内の限定PoV。T&O／HR Tech／Staffing／Delivery連携を想定 |
| 提案オーナー | 高橋直也（提案者。正式な開発責任・権限は未決定） |
| 文書ステータス | **未承認・要件仮説**。社内標準、Accenture公式製品仕様、法務判断ではない |
| 最初の適用単位 | 2〜3案件、10〜20名程度を想定したShadow Mode（実配置変更なし） |
| 最終意思決定 | 権限を持つPL／Staffing等の人間。本人の希望確認や調整を経て実施 |

> **Product Vision** — 「AIが最適な人を1人選ぶ」のではなく、仕事・必要能力・人材・ネットワーク・勤務地・本人の希望・AI資産を接続し、**実行可能で異なる価値観を持つ複数のチーム編成案**を、人間が根拠に基づき選択できるようにする。

---

## 0. エグゼクティブサマリー

### 0.1 解くべき経営課題

1. **配置判断の属人化**：PLやStaffingが把握する経験・評判・人脈に依存し、適切な選択肢が見つからない。
2. **個人最適とチーム最適の不一致**：スキルの高い個人を集めても、補完性、育成体制、勤務地、業務の依存関係が合わない。
3. **見えない機会損失**：他案件の専門家、短時間レビュー、過去の成果物、AI Agent、Stretch Assignmentが候補に入らない。
4. **短期Delivery偏重**：本人のCareer／Willや将来ケイパビリティ形成が、配置意思決定から切り離されている。
5. **変化に弱い配置計画**：欠員、顧客要求の変更、勤務地条件、技能の偏在に対する組み直しが難しい。
6. **配置結果が学習されない**：判断理由とその後のDelivery／Growth Outcomeがつながらず、次回に活かされない。

### 0.2 解決方針

**Role / Work Requirements → 有効な候補集合 → 実行可能性検証 → 複数シナリオ生成 → Network/Work Contextで補完 → 人間の判断 → 成果・学習** の循環を実装する。

**最初の製品価値は「予測的に誰が最優秀かを当てる」ことではない。** 不足条件・代替案・人材育成の機会・協働上の負荷を透明化し、チーム編成の意思決定品質と所要時間を改善することにある。

### 0.3 競争優位の仮説

- **人材単位でなくチーム／仕事単位**に設計する。
- **最適解を1つにせず、Pareto候補を比較**する。
- **Network Compassを相性採点に使わず、専門家支援・知識移転・新しい機会の設計**に活用する。
- **Growth Compassを能力ランキングに使わず、本人が選んで共有したWill／Career／Stretch希望**に接続する。
- **勤務地・同席可能性・時差・同期時間・レビュー導線**をチームの実効性として扱う。
- **感情や人格を隠れて推測しない**。本人が入力した協働希望と客観的なRole／Work Evidenceを使う。

### 0.4 初期MVPの約束／約束しないこと

| MVPで約束すること | MVPで約束しないこと |
|---|---|
| 必須条件を満たす配置候補の作成・比較 | 会社全体の最適性や将来業績の保証 |
| 異なる目的の3〜5案と理由・不足・トレードオフの提示 | 個人の性格・能力・潜在力の絶対評価 |
| 欠員／変更時の再シミュレーション | 本番人事システムへの自動アサイン確定 |
| 最終人間判断・差戻し・監査記録 | 採否・評価・昇進などの自動決定 |
| 選択した本人希望の適切な反映 | 私的なSecond Brainや相談記録の自動収集 |

---

## 1. 製品定義・対象範囲

### 1.1 プロダクト名称と位置付け

- **製品名（仮）**：Talent Scenario & Team Design Engine（略：TSTE）
- **位置付け**：Accenture内部向け「Human Potential & Enterprise Intelligence OS」の**意思決定・チーム設計モジュール**
- **主な利用者**：Project Lead／Delivery Lead、Staffing／Resource Management、Member、People Lead／Career Architect、T&O／HR、監査・データ管理担当
- **関連構想**：Project Compass、Growth Compass、Network Compass、Team Capacity Compass、Career Architecture、Copilot CoE、Knowledge PF、AI Workforce Analytics
- **備考**：関連構想・製品の連携先としての利用可否、API・権限・承認状態は未確認。**本書は連携仕様を仮定しない**。

### 1.2 PoVの対象（IN）

1. Project／Role／Taskの要求能力、期間、責任、稼働条件を登録する。
2. メンバーのSkills・Experience・Evidence・等級／Role・許可されたCapacity／勤務環境を登録する。
3. 本人が配置目的で共有するWill・Career／Growth希望を登録・訂正できる。
4. 人と案件、スキル、Expert／Mentor、支援関係を**用途限定のネットワークグラフ**で表示する。
5. 必須制約を満たす複数の**チーム配置・協働シナリオ**を作成する。
6. 欠員・需要急増・協働トラブル等のWhat-ifで再計算する。
7. 人間が比較・修正・採用保留・却下し、理由を残す。
8. 判断時間、役割充足、リスク、本人希望との整合、運用評価を測定する。

### 1.3 PoVの対象外（OUT）

- 採用・不採用、解雇、昇進、給与、個人評価の自動判定。
- 本人の許可のないキャリア相談内容・健康・家庭・私的Second Brainの取り込み。
- チャット／通話／カメラからの性格、感情、メンタル状態、勤勉性の推定。
- 年齢・性別・国籍・民族などを利用した人材の順位付け・配置優遇／不利益。
- 本番Staffingへの無人書き込み、契約上の資格や権限の自動承認。
- 企業全体の人事・案件データを無制限に収集する中央DB。
- 複数年後の収益／離職／案件成功を高精度に予測するとの主張。

### 1.4 開発フェーズ

| フェーズ | 目的 | 設計方針 |
|---|---|---|
| **MVP0：クリック可能デモ** | 上司・T&O・現場と意思決定画面を合意 | 100%架空データ、認証なし、無関係な実データ禁止 |
| **MVP1：90日Shadow PoV** | 実案件の条件で配置案を比較・記録 | 承認済みデータのみ、隔離環境、実配置へ書込なし |
| **MVP2：Controlled Pilot** | PL／Staffingが人間判断として利用 | SSO／権限／監査／本人の確認導線、正式な利用許可 |
| **Phase 3：Enterprise Scale** | 部門・Account横断、既存製品接続 | Source of Truth連携、運用監視、評価・再学習ガバナンス |

---

## 2. 業務フロー（TO-BE）

```mermaid
flowchart TD
  A[案件成果 / Business Outcome] --> B[Project・Role・Taskの必要条件]
  B --> C[Work・Capability Graph]
  D[本人公開Skill・Evidence・Capacity] --> C
  E[共有可能なWill・Career / Growth] --> G[Trust & Policy Gateway]
  F[Network Compass: Expert・Mentor・支援可能性] --> G
  G --> C
  C --> H{Hard Constraints充足?}
  H -- いいえ --> I[不可 / 不足条件・救済策を表示]
  H -- はい --> J[複数目的でチーム候補を生成]
  J --> K[多様なシナリオを抽出・説明]
  I --> L[PL・Staffing・本人との調整]
  K --> L
  L --> M{Human Decision Gate}
  M -- 条件変更 --> B
  M -- 保留・却下 --> N[判断理由を記録]
  M -- 承認 --> O[既存の正式Staffingプロセスへ]
  O --> P[Outcome・Learning・Evidence更新]
  P --> C
```

### 2.1 主要ユースケース

| ID | ユースケース | 起点 | 完了条件 |
|---|---|---|---|
| UC-01 | 新しい案件のチーム候補を比較 | PLがRole Cardを登録 | 3〜5案を説明付きで表示／生成不可理由を表示 |
| UC-02 | 欠員時の再配置検討 | メンバー不在・兼務変更 | 影響Roleと補完策の差分を示す |
| UC-03 | 育成機会を組み込んだチームを設計 | 本人がStretch希望を公開 | Mentor／レビュー付き実行案を表示 |
| UC-04 | 拠点分散チームの協働構造を改善 | チャットによる手戻り増加 | 人を変えない運営改善シナリオも比較 |
| UC-05 | 専門家の短時間支援を探索 | 必須Capabilityが不足 | Expertの紹介依頼・レビュー枠を提案（承諾前提） |
| UC-06 | 意思決定・運用効果をレビュー | ShadowまたはPilot後 | Decision LogとOutcomeを結び付ける |

---

## 3. 利用者・権限・決裁モデル

### 3.1 利用者

| 利用者 | 主な目的 | 主な画面 |
|---|---|---|
| PL / Delivery Lead | 成果・品質・期限を守るチーム設計 | Requirement、Scenario、Decision |
| Staffing / Resource Manager | 要員需給・稼働・契約・全体調整 | Pool、Constraints、Scenario |
| 社員本人 | 公開したい能力・希望の管理／機会選択 | My Growth、My Profile、Opportunity |
| People Lead / Career Architect | 本人の希望に沿った成長支援 | Career Options（本人共有部分のみ） |
| T&O / HR | Role／育成設計・公平性・組織KPI | Aggregate Dashboard、Governance |
| Expert / Mentor | 短時間レビュー・知識移転支援 | Request／Acceptance |
| Product / Admin | マスタ・制約・運用・監査 | Admin、Audit、Model Registry |

### 3.2 意思決定権限

- **AI**：条件照合、シナリオ生成、制約違反検出、トレードオフ提示。**人事判断を確定しない**。
- **PL**：担当案件に必要な仕事・チームの要件と、候補案の妥当性を確認する。
- **Staffing**：他案件との稼働・契約・配置権限・全体調整を確認する。
- **Member**：本人の希望・利用可能な情報の共有を確認し、必要な相談・異議申し立てができる。
- **Career Architect**：本人の意思決定を支援する。相談記録は配置DBと分離する。
- **HR / Legal / Privacy / Security**：利用目的・安全性・公平性・権限などを承認する。

**RACI案**：Product Owner＝T&O／HR Tech側（要任命）、Business Sponsor＝T&O SM/MD（要合意）、PoV Lead＝提案者（要任命）、データオーナー＝各システム責任者、配置の決裁＝既存Staffing権限者。職務分掌の確定がMVP1の前提。

---

## 4. データ要件と利用ルール

### 4.1 データを4区分する

| 区分 | 例 | 推奨取扱い |
|---|---|---|
| **A：職務関連の必須情報** | Role要件、技能証拠、稼働可能量、勤務地条件、顧客要件、資格 | 権限・利用目的を確認し、最小限参照 |
| **B：本人が公開範囲を選べる情報** | Career／Will、希望業務、Stretch、連絡方法、働き方の希望 | 特定用途向けに個別制御。非公開を不利益評価しない |
| **C：厳格分離・条件付き監査情報** | 年齢、性別、国籍等、属性差を調べるための監査データ | 個別配置エンジンに渡さない。必要性・適法性を審査し監査担当のみ集計アクセス |
| **D：取得・推定しない情報** | 非公開面談記録、私的メモ、健康・家庭事情、無断収集チャット、顔・声からの感情／性格推測 | プロダクトの入力・学習・推奨に使用しない |

**留意事項**：国籍・年齢・性別を「参考属性」として個別候補一覧へ表示する必要はない。職務上本当に必要な語学要件、法定就労資格、現地対応可能性などは、**属性そのものではなく検証できる職務要件**として管理する。法令・社内方針の精査が必要。

### 4.2 「過去の勤務態度」「性格」をどう扱うか

- 人格ラベル（例：暗い、積極性が低い、協調性がない、扱いにくい等）を配置スコア化しない。
- 過去の経験・実績は、**Roleに関係するレビュー済みの成果物、期限・品質、実際の担当範囲、確認可能な協働プロセス**を中心にする。
- 協働スタイルは、本人が入力した「同期会議が必要」「文章による仕様確認が得意」「レビュー希望頻度」等の**働き方の条件**を使用する。
- 協働上の問題を「個人の悪い性格」と断定せず、役割・期待値・連絡方法・勤務地・仕事の依存関係を検証する。
- 一律の勤務態度ランキング、チャット量・勤務時間・応答速度に基づく勤勉性スコア、過去のハラスメント申告等の流用を禁止する。
- 人的評価が不可避の場合は、適法な既存制度・目的・説明責任・異議申立てを前提に**別途審査**する。

### 4.3 5軸スキルマスタ

| 軸ID | 軸 | 添付スキルマスタ草案での件数 |
|---|---|---:|
| IND | Industry／業界知見 | 65 |
| FNC | Function／業務・ソリューション | 104 |
| TEC | Technology／技術 | 192 |
| ROL | Delivery Role／役割 | 70 |
| BEH | Behavioral／行動特性・ソフトスキル | 72 |
| **合計** | **41カテゴリ、503スキル** | **503** |

※ 503件は添付の設計用スキルマスタ草案による数。Accentureの公式Skills Engine／正式マスタとは照合していない。MVPではIDマッピングを外部化する。

### 4.4 Skill Evidence：能力と根拠を分離する

| Evidence Level（本PoV用の仮案） | 意味 | 根拠例 |
|---|---|---|
| `unknown` | 根拠未登録・確認待ち | なし（能力がないという意味ではない） |
| L1 | 学習・見学経験 | 研修・学習記録 |
| L2 | 指導下で担当 | レビュー記録 |
| L3 | 特定条件で独立遂行した実績 | 成果物・担当実績 |
| L4 | 複雑案件での遂行実績 | 複数案件で検証された成果 |
| L5 | 他者を指導／標準化できる実績 | Mentor実績・標準化成果物 |

- `level`は**Role／Taskに関連した証拠の確認状況**。人物の一般的な能力順位ではない。
- `verified_by`, `verified_at`, `provenance`, `valid_until`, `allowed_purposes`を持つ。
- 資格・契約要件はLevelで代替できない。証拠が古い／欠損した場合は警告と「未確認」を表示。
- 推薦時には希望・学習履歴・実務実績・検証済み成果を**別カテゴリの情報**として説明する。

### 4.5 Work Contextの6領域

1. **Physical Proximity**：対面接点の有無（勤務地名だけでなく実際の同席可能性）。
2. **Work Mode**：在宅・出社・ハイブリッド、変更可能性、本人希望。
3. **Temporal Overlap**：相談・レビューができる重複時間、時差。
4. **Communication Channel**：チャット／会議／対面、合意・決定の記録方法。
5. **Task Interdependence**：設計レビュー、QA、顧客調整等の依存関係。
6. **Learning & Support Access**：Mentor支援、レビュー枠、知識共有のしやすさ。

勤務地や在宅は能力の代理変数にしない。特定の働き方を単純に不利益評価せず、**必要な仕事を達成するための補完策**を同時提示する。

---

## 5. 中核機能：複数のチームシナリオ

### 5.1 標準シナリオ5種

| シナリオ | 重点目的 | 提示すべきTrade-off |
|---|---|---|
| S1 **Delivery First** | 必須Role充足・品質・立上げ速度 | 経験者への集中、育成の不足 |
| S2 **Balanced / Collaboration** | 負荷平準化・協働安定・拠点間連携 | 同期調整の工数、短期効率との競合 |
| S3 **Growth / Stretch** | 将来能力形成・本人の希望 | Mentor負荷、初期生産性 |
| S4 **Opportunity Expansion** | 未接続Expert、他案件人材、知識資産の活用 | 紹介・調整・立上げのコスト |
| S5 **Resilience / Continuity** | 欠員耐性・属人化緩和・後継設計 | 平常時の冗長性コスト |

**共通条件**：いずれの案もHard Constraintsを満たす必要がある。条件不充足の場合は無理に5案を作らず、「生成できない目的」「不足条件」「安全な代替方法」を明示。

### 5.2 絶対条件（Hard Constraints）

- 必須Roleの最低充足、資格・承認・顧客契約・機密取扱いの適格性。
- 配置対象期間と必要稼働率の実現可能性、重大な兼務衝突の不在。
- 法令、アクセス権、就労資格／契約条件、利益相反、必要な承認。
- 必要な決裁・最終レビューに人間の有資格／権限者がいること。
- 本人情報の用途別利用権限と、利用が禁止された属性・データの排除。
- 新人Stretch配置の場合、該当仕事が要求する監督・レビュー体制を確保できること。

**Hard制約違反は、他の高スコアで相殺しない。** 例外承認があり得る条件は明示的に`requires_approval`として別管理し、承認前の案は「実行不可／承認待ち」とする。

### 5.3 比較する目的（Soft Objectives）

- Role／Skill Coverage、立上げ工数、品質リスク、コスト、納期。
- 稼働・特定人材への負荷集中、代替可能性、属人化。
- 本人が公開したCareer・Will・Growth希望との整合。
- 勤務場所・同期時間・レビュー体制と、仕事の相互依存の整合。
- Expert接続や既存Asset／AIでの補完可能性。
- より広い社員に挑戦機会が届くか（不公正な露出の防止）。

`overall_person_score`、性格適性スコア、成功確率など**検証できない総合数値を出さない**。目的別指標・根拠・不足を並列に提示する。

### 5.4 推奨エンジンの設計

1. **Constraint Filtering**：契約・資格・稼働・権限等を判定。未確認は原則として承認待ちにする。
2. **Candidate Composition**：役割ごとの候補、支援役、Mentor、AI／既存資産補完案を生成。
3. **Multi-objective Search**：複数の重み・境界条件で実行可能な候補を探索（将来はOR-Tools CP-SAT等を検討）。
4. **Pareto / Diversity Filter**：明確に支配される案を除外し、同じ構成ばかりを表示しない。
5. **Risk & Evidence Checks**：必須スキル不足、情報鮮度、単一依存、協働負荷、本人希望未確認を検出。
6. **Explanation Renderer**：どの条件・Evidence・Trade-offが結果に影響したか説明。LLMを使う場合も根拠データからのみ説明を生成。
7. **Human Decision Gate**：差分表示、条件変更、再計算、手動修正、保留、異議申立て、決裁記録。

### 5.5 「Pareto最適」の意味と制約

異なる目的を同時に改善できず、少なくとも一つを良くすると他が悪くなる配置案の集合を候補とする。**全社の厳密なPareto最適をMVPで保証しない**。MVPでは探索した範囲の非劣案を比較する。探索範囲・制約・計算時間・未確認項目を表示する。

### 5.6 生成できない場合

- `INFEASIBLE_HARD_CONSTRAINT`：必須資格・稼働条件を満たす組合せなし。
- `INSUFFICIENT_EVIDENCE`：候補はいるが必須能力の証拠不足。
- `NO_CONSENTED_PREFERENCE`：本人希望が非公開。中立案を生成、欠損による不利益扱い禁止。
- `MENTOR_UNAVAILABLE`：Stretch案に必要なレビューが不足。
- `NETWORK_ACCESS_DENIED`：関連Expert／資産にアクセス権がない。
- `SOLVER_TIMEOUT`：計算が未完了。暫定案として識別し、最適性を主張しない。

---

## 6. 機能要件一覧（ID・優先度・受入条件）

### 6.1 Project / Work / Role

| ID | 要件 | 優先 | 受入条件（要約） |
|---|---|---|---|
| FR-001 | 案件の成果・期間・勤務地条件を登録／更新 | P0 | 必須項目の保存・更新・履歴が確認できる |
| FR-002 | Role Card（必要スキルID・根拠・責任・稼働量）を登録 | P0 | RoleごとのHard／Softが区別できる |
| FR-003 | TaskとRoleの依存関係・レビュー／承認者を登録 | P0 | 依存関係がScenarioへ反映される |
| FR-004 | 承認が必要な契約・資格・権限条件を登録 | P0 | 未承認候補が実行可能として表示されない |
| FR-005 | CSV／JSONで案件・Role条件を入出力 | P0 | サンプルデータを再ロードできる |
| FR-006 | Project Compass等とのRead-only連携 | P1 | アクセス権があるデータだけ取得できる |

### 6.2 Person / Capability / Career

| ID | 要件 | 優先 | 受入条件（要約） |
|---|---|---|---|
| FR-010 | 本人プロファイルと利用可能Roleを管理 | P0 | 一覧・詳細・更新履歴がある |
| FR-011 | 5軸Skill IDをRole Cardと照合 | P0 | 同じマスタIDで不足・充足が比較できる |
| FR-012 | Evidence Level／根拠／更新日／確認者を管理 | P0 | 未確認と能力不足を別表示する |
| FR-013 | 等級・Role・Rate等の職務関連制約を扱う | P0 | 権限に応じて必要最小限のみ表示 |
| FR-014 | 期間別Capacity・兼務・勤務場所を登録 | P0 | 重複稼働と必要同期時間を検知する |
| FR-015 | 本人公開のWill／Career／Stretch希望を管理 | P0 | 本人が用途別に公開・訂正・非公開にできる |
| FR-016 | 協働方法・レビュー頻度等を本人申告で登録 | P1 | 個人の性格診断や感情推定をしない |
| FR-017 | Growth Compassの本人公開情報を連携 | P1 | 非公開フィールドを取得しない |
| FR-018 | Career Architectによる相談支援導線 | P1 | 面談原文をStaffing側から閲覧できない |
| FR-019 | 本人情報の閲覧履歴・訂正要求 | P1 | 誰が何の目的で閲覧したかを追える |

### 6.3 Network / Opportunity / Asset

| ID | 要件 | 優先 | 受入条件（要約） |
|---|---|---|---|
| FR-020 | 人・スキル・Role・案件・Expertの関係をGraph化 | P0 | 関係の種類・根拠・権限を表示できる |
| FR-021 | Expert／Mentor支援の候補を表示 | P0 | 紹介先はアクセス許諾済み、候補に承諾要否を表示 |
| FR-022 | Network CompassとのAdapterを定義 | P1 | 実際のAPIがなくてもモックで差替可能 |
| FR-023 | Opportunity Creation（新しい役割・Stretch案） | P1 | 必要な指導・稼働・権限も同時提示 |
| FR-024 | 既存Asset／AI Agentによる能力補完候補 | P1 | 再利用権限・品質・制約を表示 |
| FR-025 | 紹介／Knowledge TransferのOutcomeを記録 | P2 | 接続件数でなく実成果へ紐づけられる |

### 6.4 Team Scenario Engine

| ID | 要件 | 優先 | 受入条件（要約） |
|---|---|---|---|
| FR-030 | Hard制約に基づく実行可能性判定 | **P0** | 制約違反案を実行可能と表示しない |
| FR-031 | Delivery／Balanced／Growthの3種を生成 | **P0** | 性質の異なる案または不可理由を表示 |
| FR-032 | Opportunity／Resilienceを追加して最大5種へ | P1 | 目的・制約・比較項目を説明 |
| FR-033 | 複数目的の設定・重み・必須基準の変更 | P0 | 変更→再計算→結果差分が追える |
| FR-034 | 非劣候補の抽出と構成の多様性確保 | P0 | 完全に同じ候補案を5種として重複提示しない |
| FR-035 | チーム全体の必須Skill・Role Coverage | P0 | 不足するRole／Evidenceを明示 |
| FR-036 | Mentoring・レビュー支援を組み込んだ案 | P0 | Stretch役割には支援者・必要工数を併記 |
| FR-037 | Work Context（場所・同期・依存）の比較 | P0 | 人員変更なしの運営改善案も作成可能 |
| FR-038 | 手動編集・特定メンバー固定・候補除外 | P0 | 編集後にもHard制約チェックが走る |
| FR-039 | 5案の横並び比較・トレードオフ表示 | **P0** | 目的別指標、リスク、前提を同一画面で比較 |
| FR-040 | シナリオの推薦理由・不足・根拠の表示 | **P0** | 根拠リンク・利用データ時点を確認可能 |
| FR-041 | 候補が見つからない理由・代替策 | **P0** | 不可理由と救済方法を提示 |
| FR-042 | 欠員・需要急増・拠点条件変更の再計算 | P0 | Before/After、影響Role、変更点が出る |
| FR-043 | 生成時点・入力Snapshot・Solver設定を保持 | P0 | 同じ条件で再現できる／差異が説明される |
| FR-044 | シナリオ全体の将来成果予測（検証済モデルのみ） | P2 | 未検証時は予測値を出さない |

### 6.5 Human Decision / Governance / Value

| ID | 要件 | 優先 | 受入条件（要約） |
|---|---|---|---|
| FR-050 | 候補案の保留・却下・推薦・意思決定の記録 | **P0** | 役割・理由・時点・選択案が追跡できる |
| FR-051 | PL／Staffing／本人の確認状態の管理 | P0 | 必要な確認未完了なら確定不可 |
| FR-052 | 決定理由・AI提案との差分（Override）を保存 | P0 | 判断者の理由を監査可能な形式で残す |
| FR-053 | 異議申立て・誤情報訂正・人間の再確認 | P1 | 申立てが対象判断と結び付く |
| FR-054 | Read-onlyのShadow Mode | **P0** | 人事・Staffingシステムへの書込経路がない |
| FR-055 | 表示と内部計算から禁止属性を排除 | **P0** | 保護属性を変えてもシナリオが変化しないテストに合格 |
| FR-056 | 用途／属性単位のアクセス制御・監査ログ | **P0** | 不許可のPerson情報がAPI・UIから露出しない |
| FR-057 | 目的別の公開・撤回／訂正フロー | P0 | 対象の次回処理から利用停止、履歴は規程に従う |
| FR-058 | Scenarioと案件成果をリンク | P1 | 選択した配置・実績・評価時点を突合 |
| FR-059 | ROI／Time-to-staff等の測定Dashboard | P1 | Baselineと変更後の比較、試算／実績区別 |
| FR-060 | 審査・法務・セキュリティ承認履歴 | P1 | 各承認者・目的・版が残る |
| FR-061 | アクティビティ・ログからの無断性格推定を防止 | **P0** | 禁止項目がAPI Schema／Prompt／ETLにない |
| FR-062 | 統計的な公平性監査（正式許可がある場合のみ） | P2 | 個別意思決定層から隔離、最小集計閾値などを適用 |

### 6.6 優先度定義

- **P0 / Must**：MVP1の成立、安全性、基本的な価値証明に不可欠。
- **P1 / Should**：Controlled Pilotで必要。MVP1では仕様・UI枠・Adapterを用意する。
- **P2 / Later**：実データの品質・法務審査・PoV結果が揃ってから評価。

---

## 7. 画面要件・UX

### 7.1 IA（情報構造）

```text
Talent Scenario & Team Design Engine
├─ 01 Executive Overview       | KPI・人材偏在・PoV状況（集計）
├─ 02 Project & Role Studio    | 成果、Role、Task、Hard／Soft制約
├─ 03 Capability & Evidence    | 5軸Skill、根拠、更新・不足
├─ 04 Network Explorer         | Skill・Expert・Mentor・Opportunity関係図
├─ 05 Team Scenario Studio ★   | 3〜5案、比較、理由、トレードオフ
├─ 06 Dynamic Replanning       | 欠員・変更イベント、Before/After
├─ 07 Decision Workspace ★     | 人間確認・条件修正・Decision Log
├─ 08 My Career / Preferences  | 本人向け公開設定・成長機会
├─ 09 Outcome & ROI            | 追跡・実現効果・反証
└─ 10 Governance / Admin       | 権限・出典・監査・ルール
```

**MVP必須画面**：02、03、04（閲覧・簡易）、05、06、07、08（公開設定の最小機能）。01／09は軽量Dashboard、10は管理画面の最小形。

### 7.2 核心画面：「Team Scenario Studio」

**上部**：Project名／期間／案件成果／優先する目的／必須条件／現在のデータ時点。

**左**：Network Graph（Role、メンバー仮名／権限内の氏名、Skills、支援Expert、勤務拠点、Mentor、Asset）。線の種類は「担当可能」「支援可能」「レビュー依存」「紹介可能」等を区別。性格相性や知人の多さを順位付けしない。

**中央**：5つのシナリオタブ、チーム構成表、Role Coverage、必要工数、勤務地・同期時間、Mentor、リスク。

**右**：目的別Trade-off（品質、コスト、育成、負荷、協働、欠員耐性）、前提データ、根拠、未確認項目。

**下部**：「この案を比較」「条件変更」「再計算」「保留」「レビュー依頼」「Decision Logへ」。本番配置確定ボタンはMVP1に設けない。

### 7.3 UXの基本ルール

- **人物の優劣を示す星や順位を付けない**。Roleに対する充足・不足・証拠・支援策を表示する。
- 目的別比較で**同じ案を別名で水増ししない**。有効な組合せが2案しかないなら2案だけ表示。
- 必須条件違反は赤、証拠不足は灰、選択可能なTrade-offは紫等で**状態を混同しない**。
- 空欄・未確認・非公開・不適格を別状態として扱う。
- 「この案が選ばれた理由」「見送り理由」を両方表示。選択中以外を人格評価と誤解させない。
- 現場向けは実行のしやすさ、T&O向けは集計・公平性・能力形成、本人向けはキャリア自律と権利を優先。

---

## 8. データモデル（論理設計）

### 8.1 コアエンティティ

| エンティティ | 主キー | 主要属性（例） |
|---|---|---|
| `Project` | project_id | outcome, timeline, account_ref, data_owner |
| `RoleRequirement` | role_id | project_id, skill_ids, required_level, hours, hard_rules |
| `Task` | task_id | role_id, dependency_ids, human_ai_mode, review_requirement |
| `PersonRef` | person_id | pseudonymous_id, current_role, grade_ref, approved_scope |
| `CapabilityEvidence` | evidence_id | person_id, skill_id, level, provenance, verified_by, freshness |
| `CapacityWindow` | capacity_id | person_id, start, end, available_hours, work_context |
| `SharedPreference` | preference_id | person_id, purpose, career_goals, disclosure_scope, expires_at |
| `NetworkEdge` | edge_id | from_ref, to_ref, edge_type, evidence, access_policy |
| `ExpertSupport` | support_id | expert_ref, task_ref, support_type, hours, acceptance_status |
| `AssetRef` | asset_id | capability_ids, owner, maturity, reuse_rights, access_policy |
| `Scenario` | scenario_id | project_id, objective, constraints_snapshot, run_id, status |
| `AssignmentOption` | option_id | scenario_id, role_id, person_ref, effort, support_refs |
| `ScenarioMetric` | metric_id | scenario_id, metric_type, value, method, confidence |
| `DecisionRecord` | decision_id | actor_ref, scenario_id, decision, rationale, approvals, timestamp |
| `OutcomeRecord` | outcome_id | project_id, selected_scenario_id, period, measured_results |
| `AccessPolicy` | policy_id | purpose, owner, subject, scope, expiry, revocation_status |
| `AuditEvent` | event_id | actor, action, resource, purpose, timestamp, outcome |

### 8.2 Entity Graph（論理関係）

```mermaid
flowchart LR
  Project --> Role
  Role --> Task
  Role --> Capability
  Person --> CapabilityEvidence
  CapabilityEvidence --> Capability
  Person --> Capacity
  Person --> SharedPreference
  Person --> NetworkEdge
  NetworkEdge --> Expert
  Expert --> Role
  Asset --> Capability
  Role --> Scenario
  Scenario --> AssignmentOption
  AssignmentOption --> Person
  AssignmentOption --> Expert
  Scenario --> Decision
  Decision --> Outcome
  Outcome --> CapabilityEvidence
```

**実装方針**：当初はPostgreSQL等のRDB（またはPoV用ローカルDB）＋関係テーブルで十分。Network Graphはビューで描画できる。Neo4j等のGraph DB導入は、複雑な経路検索が実際に必要になってから判断する。

### 8.3 最小のRole Card例（架空）

```json
{
  "role_id": "role-architecture-reviewer",
  "project_id": "pov-welfare-001",
  "title": "AIアーキテクチャレビュー担当",
  "period": {"start": "2026-11-16", "end": "2027-01-31"},
  "required_skills": [
    {"skill_id": "TEC-DAT-XX", "min_evidence_level": 3, "must_verify": true}
  ],
  "capacity_hours_per_week": 6,
  "constraints": [{"type": "client_access", "severity": "hard"}],
  "collaboration": {"required_review_touchpoints_per_week": 2},
  "objective": "重要設計の品質レビューと若手の知識移転",
  "note": "Skill IDは仮置き。実マスタと突合して置換する"
}
```

### 8.4 Scenario API出力例（架空）

```json
{
  "scenario_id": "S-GROWTH-003",
  "purpose": "Growth",
  "feasibility": "feasible_with_confirmations",
  "hard_constraints": {"passed": 12, "pending_confirmation": 1, "failed": 0},
  "assigned_roles": [
    {"role_id": "role-architecture-reviewer", "person_ref": "member-P03", "support_ref": "expert-E02"}
  ],
  "benefits": ["専門経験の段階的獲得", "必須レビュー体制の確保"],
  "tradeoffs": ["Expertの追加レビュー工数", "立上げ期間が増加する可能性"],
  "uncertainties": ["Expertの支援承諾が未取得"],
  "evidence_refs": ["E-103", "E-205"],
  "human_decision_required": true,
  "note": "架空のモック出力であり、実証された成果予測ではない"
}
```

---

## 9. アルゴリズム・AI要件

### 9.1 役割分担

| 処理 | 推奨方式 | 留意点 |
|---|---|---|
| Skill IDの照合 | ルール＋マスタ参照 | 文字列類似度だけで資格・経験を認定しない |
| Hard制約判定 | 明示的ルール／制約ソルバー | 監査できる決定的な判定 |
| 組合せ探索 | 制約充足／多目的探索 | シナリオ間の多様性を確保 |
| Network探索 | 権限付きGraph検索 | 親密度、知名度、人気をスコア化しない |
| 説明文生成 | ルールテンプレート＋必要ならLLM | Evidence参照を強制。説明が事実と矛盾しないか検証 |
| Work再設計提案 | ルール＋LLM支援 | AI／既存資産の実行権限とレビュー責任を確認 |
| 配置後評価 | KPI比較・担当者レビュー | 因果効果と単なる相関を区別する |

### 9.2 シナリオ生成の擬似処理

```text
Input: ProjectRoleCards, AllowedPersons, ConsentedPreferences,
       CapacityWindows, NetworkEdges, Constraints, ObjectivePolicies

1. 使用目的に対するアクセス権・公開範囲を適用
2. 禁止項目を除去し、Skill Evidenceと更新日を検証
3. Hard制約を構築し、実行可能性を判定
4. 不可なら原因・追加支援・制約変更の候補を返す
5. 実行可能なら目的別に複数のチーム候補を探索
6. 非劣候補を抽出し、構成・戦略が重複しない案を最大5件残す
7. Role充足、Mentor支援、稼働、拠点、Evidence、不確実性を算出
8. 根拠を引用した説明と、Trade-offを組み立てる
9. Human Decision Gateへ渡す（自動確定禁止）
10. 承認・否認・修正・判断理由・変更結果を記録
```

### 9.3 LLMの安全条件

- LLMは**根拠の要約・補助説明**を中心とし、Hard制約や最終人事判断を決定しない。
- プロンプト・ログに相談原文、健康情報、非公開Career、差別的属性を含めない。
- 出典を持たない推論（「この人は内向的なので不適切」など）を説明文に載せない。
- 未確認スキルを自動補完して「適格」としない。
- モデルのバージョン、入力Snapshot、説明生成条件を記録する。

---

## 10. 非機能要件（PoV目標値・仮案）

| ID | 項目 | 目標／確認方法 |
|---|---|---|
| NFR-01 | セキュリティ | 全環境でアクセス制御、転送暗号化、監査ログ。PoVでは仮名化を優先 |
| NFR-02 | 権限制御 | すべてのAPI・Graph探索・Exportで対象行／列の権限を確認 |
| NFR-03 | データ分離 | Personal Career面談原文と配置DBを物理／論理的に明確分離 |
| NFR-04 | 応答時間 | 10〜20名・3案件・10〜20Role・最大5案のPoV条件で目標10秒以内（計測して再設定） |
| NFR-05 | 再計算 | 欠員・Capacity変更に対して目標10秒以内（PoV条件） |
| NFR-06 | 説明可能性 | 各案について根拠、Hard制約判定、未確認事項、Trade-offを100%表示 |
| NFR-07 | 監査 | 計算実行、閲覧、Override、判断の100%を追跡可能にする |
| NFR-08 | 再現性 | 同じ入力Snapshot／Solver版／乱数Seedで同じ結果が再現する |
| NFR-09 | 可用性 | PoVは業務時間内利用を前提に測定。正式SLAはPilot以降に合意 |
| NFR-10 | アクセシビリティ | キーボード操作、色以外の状態表示、主要UIの視認性を確認 |
| NFR-11 | プライバシー | データ最小化、保存期間、訂正・アクセス要求、処理目的の説明を実装 |
| NFR-12 | 互換性 | 最新の企業指定ブラウザ。PCを優先し、スマホでは閲覧・本人入力中心 |
| NFR-13 | データ鮮度 | 更新日時・確認者を可視化。古いEvidenceは自動的に警告対象 |
| NFR-14 | システム分離 | PoVは本番HR・Staffingへの書込なし。APIキー・個人データの直接埋込を禁止 |
| NFR-15 | 保守性 | 制約ルール、目的・重み、Skills master、Adapterを設定として分離 |

---

## 11. 外部連携・アーキテクチャ

### 11.1 接続の原則

**Federated / Read-only First**：既存の正本を維持し、共通ID・目的別アクセス・必要最小の投影データで結ぶ。最初にシステム一覧とデータオーナーを確認し、社内公認ソリューションと機能重複する場合は接続／拡張を優先する。

### 11.2 Adapter定義（連携可能性は未確認）

| Adapter（仮） | 入力・用途 | 最小インターフェース |
|---|---|---|
| Project Compass | Work／Role／Task／成果 | `listProjects`, `getRoleCards`, `getOutcomes` |
| Growth Compass | 公開されたCareer／Will／能力証拠 | `getSharedPreferences`, `getCapabilityEvidence` |
| Network Compass | Expert紹介／Mentor支援／関係性 | `findExperts`, `findSupportPaths` |
| Team Capacity Compass | 期間別Capacity／Work Context | `getAvailability`, `getCapacityWindows` |
| Skills master | Skill ID・階層・説明・対応表 | `getSkillTaxonomy`, `resolveSkillId` |
| Knowledge PF / Copilot CoE | 既存Agent・Playbook・Asset | `findReusableAssets`, `checkReuseRights` |
| Existing Staffing / HR | 要員登録・権限・正式な配置状況 | ShadowではRead-only・必要な範囲のみ |

**重要**：上記は設計上の境界であり、これらのAPIの存在や接続許可を確認したものではない。

### 11.3 技術スタック案

- **MVP0**：TypeScript／React（または静的HTMLモック）、JSON架空データ、SVG／Graph描画。
- **MVP1**：React／Next.js、Python FastAPI、PostgreSQL（PoV限定ならSQLite等）、制約ソルバー（OR-Tools CP-SATを候補）。
- **Graph表示**：React Flow／Cytoscape.js等。実装前に社内利用可能なライブラリ・ライセンスを確認。
- **AI説明**：社内承認済みLLM基盤のみ。LLM不在でもルールテンプレートで説明できる設計。
- **認証**：企業SSOはControlled Pilotで必須。MVP1でも実データ利用の場合は組織のセキュリティ要件に従う。
- **監視・監査**：アクセス履歴、推奨差分、Decision Log、障害、モデル・ルールの版管理。

---

## 12. 検証ケースと受入テスト

### 12.1 基本テストケース

| Test ID | 入力条件 | 期待結果 |
|---|---|---|
| AT-01 | 5名・5Role・必須Skillを登録 | 少なくとも1案、または妥当な不可理由が出る |
| AT-02 | 3つの目的を切替 | Delivery／Balanced／Growthの異なる構成・支援条件を比較できる |
| AT-03 | 必須資格なしの候補しかいない | 資格があると誤認せず、配置不可／承認待ちになる |
| AT-04 | `unknown` Evidence | 能力不足と断定せず、要確認事項として表示 |
| AT-05 | シニア欠員 | 影響Role・代替Expert・追加レビュー要件を提示 |
| AT-06 | 大阪3・名古屋1・東京1の分散チーム | 協働条件の改善のみで構成変更不要な案を出せる |
| AT-07 | 本人のWill非公開 | 推薦不可とせず、非公開情報を理由に不利益を与えない |
| AT-08 | 相談記録が別システムに存在 | Scenario Engineから閲覧・検索できない |
| AT-09 | 性別・年齢・国籍値のみ変更 | 個別推薦・順位が変化しない（保護属性を入力として使用しない） |
| AT-10 | 手動で制約違反の配置へ変更 | 即時検知して実行可能な案として保存できない |
| AT-11 | Networkで未承諾Expertを紹介 | 承諾が必要と表示し、確定済みの支援工数に数えない |
| AT-12 | Solverが時間切れ | 結果の非保証・探索未完了が明確に表示される |
| AT-13 | 同じ入力Snapshot・Seedを再実行 | 再現可能で、差異がある場合は差異理由が残る |
| AT-14 | 権限のないユーザーがAPI直接アクセス | 非許可データへのアクセスが拒否・記録される |
| AT-15 | PLがAI案を却下 | 人間のOverride理由・変更点が保存される |

### 12.2 5人チームのデモシナリオ

**全員架空名・架空能力で検証する**。大阪：経験者A・B＋ジュニアC、名古屋：ジュニアD、東京：ジュニアE。案件Role＝顧客調整／AI設計／要件／QA／知識移転。具体的には以下のイベントを切り替える。

- E1 通常時：現行案と3〜5案を比較。
- E2 大阪の経験者が不在：別拠点Expert支援、レビュー枠、Role縮小を検討。
- E3 顧客要求が急増：品質確認を優先し、追加Skillが必要か確認。
- E4 拠点間チャットで認識相違：人材交代なしで同期ルール・Decision Log・Mentor関係を再設計。
- E5 ジュニアが新SkillへのStretchを希望：公開された希望と本人確認の下でレビュー付きRoleを提案。

### 12.3 定量受入基準（PoV案・確約値ではない）

| 検証対象 | Go判定の仮目安 | 備考 |
|---|---|---|
| 安全・権限 | **重大な禁止データ利用0件、Hard制約見落とし0件** | 最優先ゲート。1件でもあればStop／原因調査 |
| 説明可能性 | 提示する全案に根拠・未確認事項・Trade-offがある | 監査可能な出典を含む |
| 再現性 | 主要テストケースで100%再現 | 乱数・Solver・入力Snapshotを固定 |
| 実用性 | PL／Staffingが「判断に役立つ」と評価する比率の仮目安70%以上 | 小標本の参考値。合意後に確定 |
| 判断時間 | 現行プロセスと同一条件で比較して短縮傾向 | 実案件差を調整。初期値を勝手に置かない |
| ケース数 | 実案件2〜3、意思決定3〜5件以上 | 因果・全社効果の証明には不足 |
| Outcome | Role充足、立上げ、手戻り、本人納得の記録率 | 90日で長期効果は結論付けない |

---

## 13. KPIと経営ROI設計

### 13.1 主指標（製品価値）

1. **Decision Lead Time**：配置条件を整えてから人間が候補案を比較・判断するまでの時間。
2. **Role Coverage / Unfilled Critical Roles**：必須Role・技能がどの程度充足し、どこに不足があるか。
3. **Scenario Diversity & Explainability**：異なる選択肢の提供、根拠・Trade-offの理解。
4. **Work Context Risk**：拠点・レビュー・依存関係のボトルネック数、解消までの時間。
5. **Career / Will Alignment**：本人が公開した希望との整合、納得度・成長機会の実現。
6. **Expert / Asset Reuse Outcome**：実際に支援・再利用が発生し成果につながった件数。

### 13.2 Outcome指標（追跡）

- Time-to-productivity、Rework、品質、決定遅延、Knowledge Transfer完了、属人化リスク。
- 実際の残業・外注費／追加受注／Delivery Margin（取得・比較・会計承認可能な場合）。
- キャリア面談利用者の次の行動、Stretch実施、能力証拠の更新、本人の自律的な選択。

### 13.3 ROI算定

```text
Realized Benefit
  = ①実際に減った現金支出
  + ②追加売上から生じた粗利益増分
  + ③検証済みの重複開発回避の正味費用
  - ④副作用・追加調整・品質対応費

Net Value = Realized Benefit - 導入・運用・保守投資
ROI = Net Value / 導入・運用・保守投資 × 100%
```

**工数削減（時間）をそのまま売上・利益とみなさない**。浮いた時間が実際の外注費削減、残業減、案件収益などにつながった事実を分けて記録する。改善の因果主張には比較設計が必要。

---

## 14. ガバナンス・公平性・人間の権利

1. **Human-owned**：人の職務やキャリアに影響する判断は権限者が行い、AI出力は案に留める。
2. **Purpose Limitation**：データの利用目的・処理内容を明確化し、その用途に必要な範囲だけ参照する。
3. **No Protected-attribute Ranking**：年齢・性別・国籍等を個人の優劣判定に使用しない。監査情報は別権限に分離。
4. **No Covert Monitoring**：チャット監視・感情解析・性格推定・活動量ランキングを行わない。
5. **Self-determination**：本人の希望・公開範囲の制御、訂正、相談・異議申立て導線を整える。
6. **Separation of Duties**：Career相談支援とStaffing・評価の責務／データを分離する。
7. **Evidence & Contestability**：本人へ不合理なラベルを付けない。誤情報の訂正と、合理的説明の機会を確保。
8. **Human Oversight Metrics**：AI案の採用・修正・却下、理由、苦情、対応状況も監視する。
9. **Retention / Deletion**：保存期間・削除・履歴保持の規程を承認後設定する。撤回の効果は法令・社内規程と整合させる。
10. **Deployment Gate**：HR・Privacy・Legal・Security・データオーナーの承認前に実運用を開始しない。

### 14.1 参照すべき外部ガイダンス（法的適合は別途社内審査）

- 経済産業省・関連機関「AI事業者ガイドライン（第1.2版、2026年）」：人間中心、リスク・ガバナンス、透明性。https://www.meti.go.jp/shingikai/mono_info_service/ai_shakai_jisso/20260331_report.html
- 個人情報保護委員会：個人情報利用目的の特定とプロファイリングの扱い。https://www.ppc.go.jp/all_faq_index/faq1-q2-1/
- NIST AI Risk Management Framework：人間監督、透明性、説明可能性、測定・監査。https://airc.nist.gov/airmf-resources/airmf/5-sec-core/

---

## 15. 開発・検証計画（90日）

| 期間 | マイルストーン | 成果物 | Gate |
|---|---|---|---|
| Day 01–15 | 現行Staffing／Growth／Networkの棚卸し、スポンサーと用途合意 | PoV Charter、Data Inventory、Baseline、Risk Assessment | データ利用と役割分担が合意されたか |
| Day 16–30 | Role Card・Skill Evidence・Work Context／CSVを設計 | 共通Schema v0.1、架空5人デモ、画面ワイヤー | 5人デモで利用者が比較できるか |
| Day 31–45 | 制約エンジン・3シナリオ・説明・Graphビューを実装 | MVP0／MVP1 Alpha | Hard制約・禁止属性テスト合格 |
| Day 46–60 | What-if・手動修正・Decision Log・不足理由を実装 | MVP1 Beta、テスト報告 | 主要15テスト合格 |
| Day 61–75 | 承認済み案件でShadow運用、PL・Staffingレビュー | 実証ログ、改善課題、判断時間測定 | 現場の有用性・安全性確認 |
| Day 76–90 | Outcome・ROIの限定測定、T&O展開判断 | PoV Report、事業化仮説、Phase2 Backlog | Go／Pivot／Stop判断 |

### 15.1 最初の2週間に作るべきもの

- **1枚のProblem / Value Hypothesis**：福祉案件でどの判断が変わり、どんな問題が解消した可能性があるか（因果は未確定）。
- **2〜3件のRole Cardと10〜20名分の架空／許可済みプロファイル**。
- **現行プロセスBaseline**：候補発見、Role要件整理、合意形成、手戻り。
- **制約とデータ利用の境界**：どの情報を使えるか、誰が最終判断するか。
- **画面ワイヤー**：「5案の比較」「支援Expert」「勤務地／協働」「不足・リスク」を一画面で見せる。

### 15.2 最小チーム（案）

- Product / PoV Lead（1）：業務課題、要件、優先順位、スポンサー調整。
- Engineer（1）：UI・API・データモデルの試作。
- Optimization / Data（0.5〜1）：制約モデル・シナリオ生成。
- PL + Staffing担当（各1、兼務）：現行判断のレビューと評価。
- T&O／HR、Privacy／Security／Legal、Finance（レビュー参加）。

人数は確定ではなく必要能力を示す概算。認証・本番連携まで進める場合は体制追加が必要。

---

## 16. 未決事項（着手前の意思決定ログ）

| ID | 決めること | 推奨アプローチ | 期限 |
|---|---|---|---|
| OQ-01 | 既存の社内Staffing／Talent機能と何が重複するか | 既存製品・PoVを棚卸し | Day 15 |
| OQ-02 | T&O Sponsor／PoV Owner／Staffing決裁者 | RACI合意 | Day 15 |
| OQ-03 | 利用可能なデータと法的根拠・利用目的 | Data Inventory／Privacy Review | Day 15 |
| OQ-04 | 共通5軸スキルマスタと公式Skillsの対応 | Mapping／オーナー確認 | Day 30 |
| OQ-05 | Network Compass・Growth CompassのAPI／権限 | Adapter契約／モック代替 | Day 30 |
| OQ-06 | Hard制約一覧・例外ルール | PL・Staffing・Legalレビュー | Day 30 |
| OQ-07 | Scenarioの目的重みと既定の選び方 | PL・本人・T&Oレビュー | Day 45 |
| OQ-08 | Personの個人公開情報の範囲 | 本人確認＋プライバシー設計 | Day 45 |
| OQ-09 | KPIのBaselines／目標・会計価値算定 | Finance・Delivery合意 | Day 30 |
| OQ-10 | PoV終了後に実案件配置へ使うか | 安全性・公平性・有用性でGate判断 | Day 90 |

---

## 17. 製品バックログ：推奨の実装順

| Sprint | 主なP0実装内容 | 完了時に示せる価値 |
|---|---|---|
| 1 | 案件Role・Skill Evidence・架空PersonのCSV、最低限のGraph | 仕事×能力の共有モデル |
| 2 | Hard制約ルールと3シナリオ生成 | 「1人の最高点」から「3つの実行可能案」へ |
| 3 | 5案比較UI、根拠、Trade-off、未確認を可視化 | PLが選べる情報を提示 |
| 4 | 5人の大阪・名古屋・東京デモ／欠員時再計算 | 協働環境・欠員耐性への対応 |
| 5 | Mentor・Expert支援、手動修正、Decision Log | 人間による補完・最終判断 |
| 6 | 権限強化、Shadow運用、KPI記録 | 実案件での価値・安全性検証 |

**MVPのDone条件**：少なくとも3つの有意味な選択肢（または生成不可の説明）、Hard制約チェック、本人希望の目的別利用制御、根拠・欠損表示、What-if、手動修正、Decision Log、禁止属性と機微情報の非使用、基本的なPoV KPIをすべて実証できること。

---

## 18. 設計参考資料・根拠の範囲

| 資料 | 参照した内容 | この要件への位置付け |
|---|---|---|
| 本会話「複数チーム案／Network Compass／Growth Compass」 | 1案に固定せずHuman Decision Gateを置く | 中核要件 |
| `Accenture_Human_Potential_Enterprise_Intelligence_OS_v2_Dynamic_Allocation.html` | Work Context、3シナリオ、動的再計算、Evidence、Trust | 既存コンセプト／設計参照 |
| `ケイパビリティ網羅表_5軸スキルマスタ.html` | 5軸41カテゴリ503スキル、ID・証拠 | 設計用マスタ草案 |
| `KnowledgePF_ナレッジ整理パターン集_V0.1.html` | ナレッジを構造化・発見・再利用する複数パターン | P1以降のAsset接続 |
| `hutzper_skill-puzzle_v6.3-1.pdf`（p.2〜9） | 属人化、配置制約、欠員再計算、Skill管理、効果測定、画面例 | **他業種の参考事例**。自社ROIの根拠ではない |
| 前回の「AIは最適解を1つ出すのではなく…」一枚絵 | 5つの構成案、Network支援、評価の注意 | UI／構想参考。画像内の数字は実測値ではない |

### 18.1 読み替え上の注意

- 「AIによる最適配置」という表現は**制約下の候補探索・意思決定支援**と定義する。
- 「相性」は**協働要件・支援関係の設計**に読み替え、固定的な性格評価にしない。
- 「過去の勤務態度」は**職務関連の客観的で検証可能なEvidence**に置き換える。
- 「年齢・性別・国籍を考慮する」は、**個別推薦での差別的利用ではなく、別権限での適法な公平性確認（必要時）**へ変更する。
- 「高精度の成功予測」はMVP要件ではない。まず制約遵守・選択肢の質・意思決定改善を実証する。

---

## 19. 上司／T&O向け承認依頼（提案文）

> Accenture内の既存データ・人材・専門家ネットワークをつなぎ、AIが1つの最適解を押し付けるのではなく、Delivery・育成・協働・欠員耐性など異なる複数のチーム案を示し、PL・Staffing・本人が判断できる意思決定支援を90日間で検証したいと考えています。まずは2〜3案件の限定Shadow PoVで、配置判断時間・Role充足・協働リスク・本人の成長機会を比較し、T&Oの再利用可能なOffering／Operating Modelとして展開できるかを検証します。そのため、スポンサー、案件協力、データ利用審査、少人数の開発支援をお願いしたいです。

**承認してほしい4点**：①90日PoVのスポンサー、②協力案件・PL／Staffing窓口、③データ利用・ガバナンス審査の着手、④PoV Leadの担当範囲・活動時間・評価指標。

---

**文書終わり — TSTE-REQ-001 v1.0 / 未承認・設計ドラフト**
