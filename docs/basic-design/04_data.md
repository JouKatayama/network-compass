# 04 データ設計

この章は、Network Compass が持つデータの**論理的な形**と、その**扱いの約束**を書きます。コードを読まなくても、「何を、どこに、誰のものとして、どれだけの間持つか」が分かることを目指します。

- 列の型・制約・索引など**列の細部は詳細設計**にあります: [02 基盤とデータ](../detailed-design/02_platform_and_data.md) の 6.4 節（全 44 表）・6.5 節（ER 図）・7 章（マイグレーション一覧）。
- 文脈ごとのモデル（pydantic）の項目は [01 バックエンド中核](../detailed-design/01_backend_core.md) 3 章、[03 TSTE](../detailed-design/03_tste_backend.md) 4 章、[04 DFI・TCI・Journal・Growth](../detailed-design/04_dfi_tci_journal_growth_backend.md) の各「データ設計」節にあります。
- 上位の方針は [data-model.md](../architecture/data-model.md)、[ADR-005（InteractionEvent を事実の源にする）](../architecture/adr/ADR-005-interaction-event-source.md)、[ADR-011（TSTE）](../architecture/adr/ADR-011-team-design-module-tste.md)、[ADR-021（Phase 2 の保存の決定）](../architecture/adr/ADR-021-storage-decisions-for-phase-2.md) です。
- 根拠の優先順位は「コード → 詳細設計 → architecture 文書」です。食い違いは本文中に「注」として書き、直してはいません。

読み手: プロダクトオーナー、レビュアー、開発者、運用者。

---

## 1. データ設計の方針

### 1.1 事実と派生を分ける

データは「事実（source）」と「派生（derived）」に分けます。事実は起きたこと・本人が宣言したことの記録で、派生は事実からいつでも計算し直せるものです。

| 区分 | 例 | 扱い |
|---|---|---|
| 事実 | 交流の記録 `InteractionEvent`、人 `Person`、所属・参加、本人が宣言したスキル・活動 | 消さない限り変わらない。派生を作り直しても書き換えない |
| 派生（保存する） | 関係の状態 `RelationshipProfile` | 事実から計算して表に保存。いつでも全部消して作り直せる。計算の版 `model_version` と計算時刻 `calculated_at` を持つ |
| 派生（保存しない） | 推薦 `Recommendation`、グラフ投影 `GraphProjection`、ネットワークヘルス、Network Ramp、ホームフィード、ギャップ・気づき | 要求のたびに事実と `RelationshipProfile` から計算して返す。表はない |
| 読み取り用の形 | 人物詳細 `PersonDetail`、検索結果 | 派生と事実を合わせて、画面に必要な分だけ返す |

決まりごと:

- **`InteractionEvent` が関係の唯一の源**です。関係の状態（`NEW`・`ACTIVE`・`DORMANT` など）を事実として保存することはしません。合成データの「期待される状態」も検査用の目録にとどめ、DB には入れません。
- **データがないことは、関係が弱いことの証拠ではありません**（AGENTS.md の不変条件）。派生の計算は「不明」を「弱い」に読み替えません。
- 関係の強さ `relationship_strength` は**本人だけの値**です（HC-R1）。管理者・上司・人事の画面、評価・配置のための出力には出しません。2-hop の「潜在の経路」には第三者どうしの関係の値を載せません。

### 1.2 文脈ごとにデータを持ち、互いに読まない

API の中は「境界づけられた文脈」に分かれ、**それぞれが自分の表だけを持ちます**。文脈をまたぐ外部キーはなく、文脈をまたいで読むこともしません。これは import の規則として試験で縛っています（[02 詳細設計](../detailed-design/02_platform_and_data.md) 10.1〜10.3 節）。

| 文脈 | 何のためのデータか | 表の数 | 起動スイッチ |
|---|---|---|---|
| Network（本体） | 人を中心にしたつながり（覚える・再会・見つける・会う・紹介する） | 19 | 常時 |
| TSTE（チーム設計） | チーム編成の判断を人が下すための材料と記録（ADR-011） | 9 | 常時（Capability Graph だけスイッチ） |
| DFI（判断の流れ） | 判断の依頼・レビュー・記録（Shadow Mode） | 4 | `NETWORK_COMPASS_DFI` |
| TCI（チーム文脈） | 案件に入った人のキャッチアップと 30 日計画 | 5 | `NETWORK_COMPASS_TCI` |
| Learning Journal | 本人だけが読む学びの記録 | 2 | `NETWORK_COMPASS_JOURNAL` |
| Growth Studio | 本人だけが読む成長の方向づけ | 2 | `NETWORK_COMPASS_GROWTH` |
| IRA（推薦の効果測定） | 推薦が接触につながったかを群ごとの件数で測る（ADR-019） | 3 | 鍵と割合を設定したときだけ動く |
| 合計 | | **44** | |

特に強い境界:

- **TSTE は関係データを読みません**（HC-T2）。`app/tste/` は `RelationshipProfile`・`relationship_strength`・`InteractionEvent`・ネットワークヘルス・推薦・グラフ投影を import できません。専門家・メンターの候補は、本人が宣言した `SupportOffer` からだけ作ります。
- **DFI・TCI・Journal・Growth も関係データを読みません**。境界試験が `relationship_strength`・`two_hop`・`contact_history` などの語を禁じています。
- **IRA は島**です。測定の表に触れてよいのは、測定ゲート（推薦一覧と交流記録の 2 か所から呼ばれる）と運用コマンド `ira_measurement` だけです。

### 1.3 文脈の記録は「鍵＋索引列＋JSON の本文」

TSTE・DFI と各文脈の監査の表は、**検索に使う列だけを列として持ち、記録の本体は `payload`（JSON 文字列）に入れる**形です。

- 例: `tste_scenario_runs` は `run_id`・`dataset_id`・`snapshot_hash`・`created_at` を列に持ち、シナリオの結果全体を `payload` に持ちます。
- 本文のスキーマは各文脈のモデル（pydantic、`extra="forbid"` で未知の項目を拒否）が決めます。DB はスキーマを強制しません。
- このため、**記録の形を変えるときはマイグレーションではなくモデルの互換性で守ります**（6.5 節の「記録の互換の決まり」）。
- Journal・Growth・TCI の本人の記録は、項目が少ないので普通の列で持ちます（`journal_entries.learned` など）。

### 1.4 時刻は UTC で持つ

- 時刻の列はすべて「タイムゾーンつき」（PostgreSQL の `timestamptz`）で、アプリは `datetime.now(UTC)` で書きます。
- SQLite（ローカル開発）ではタイムゾーンが落ちるので、ストアが読むときに UTC を付け直します。
- 日付だけの値（Journal の `entry_on`、IRA の `opened_on`）は `DATE` です。
- 注: Network Ramp の日数計算だけはサーバーのローカル日付 `date.today()` を使っています（[01 詳細設計](../detailed-design/01_backend_core.md) 12 章 #18）。

### 1.5 データは合成だけ

- いま DB に入るのは**すべて合成（架空）のデータ**です。実在の人のデータは、HR・Privacy・Legal・Security・データの持ち主の承認（G3）が出るまで入れません（ADR-011、ADR-021）。
- 本体の人・所属・交流は、合成データ生成器（`tools/synthetic-data`）が決まったシードから作り、`demo_reset` で入れます。
- TSTE・DFI・TCI の「案件・役割・候補者・規則」などの元データは、**DB ではなくコードの中の合成の固定データ**（fixtures）です。DFI の依頼は `data_class = "synthetic"`、`mode = "shadow"` に型で固定されています。
- 合成データの出力にメッセージ本文・メール本文・文字起こし・音声・GPS・Bluetooth の項目が一つもないことを、生成器の検査（`PRIVACY_FIELDS`）で確かめています。

### 1.6 持たないデータ

次のものは、表にも API にも持ちません。

| 持たないもの | 根拠 |
|---|---|
| Teams のメッセージ本文、メール本文、会議の文字起こし、私的な音声、GPS、Bluetooth の近接 | AGENTS.md のプライバシー不変条件 |
| 年齢・性別・国籍・民族・健康・家族の情報、面談・相談の中身、チャットや通話からの性格・感情の推定 | HC-T3 |
| 人の総合点、性格・適性の点、成功の見込み、人どうしの順位 | HC-T1 |
| 離職の危険・やる気の低下・成果不振の予測 | HC-R2 |
| 中心性・つながりの数・影響力・職位による人の順位 | AGENTS.md の product invariants |
| TCI の閲覧・クリックの記録 | ADR-017 |

---

## 2. エンティティ一覧

「種類」の意味:

- **事実**: 起きたこと・宣言されたことの記録。
- **派生**: 事実から計算したもの。作り直せる。
- **設定**: 本人や担当者が選んだ表示・同意・対応づけ。
- **本人の記録**: 本人が自分のために書いたもの。本人だけが読む。
- **監査**: 誰がいつどの操作をしたか（中身は持たない）。
- **合成の固定データ**: コードの中にある架空の元データ。DB の表はない。

### 2.1 Network（本体）

| エンティティ | 意味 | 主な項目 | 物理表 | 種類 | 所有する文脈 |
|---|---|---|---|---|---|
| 人 Person | 社員 1 人 | 表示名、入社日、入社の区分（新卒・中途・その他）、主な組織、役割、勤務地、写真 | `people` | 事実 | Network |
| 外部の識別子 | 人と外部の ID の対応（いまは合成の ID `P001` など） | 出どころ、外部 ID | `person_external_identifiers` | 事実 | Network |
| 組織 OrganizationUnit | 主な所属の単位 | 名前 | `organization_units` | 事実 | Network |
| コミュニティ Community | 社内のコミュニティ | 名前 | `communities` | 事実 | Network |
| コミュニティの所属 | 人がコミュニティにいた期間 | 加入日、退会日 | `community_memberships` | 事実 | Network |
| 活動 Activity | 部活・趣味などの活動 | 名前 | `activities` | 事実 | Network |
| 活動の宣言 PersonActivity | 本人が宣言した活動と公開範囲 | 宣言日、公開範囲（本人だけ・つながり・組織） | `person_activities` | 事実（本人の宣言） | Network |
| スキル Skill | スキルの辞書 | 名前 | `skills` | 事実 | Network |
| スキルの宣言 PersonSkill | 本人が宣言したスキルと公開の有無 | 宣言日、公開（既定は非公開） | `person_skills` | 事実（本人の宣言） | Network |
| プロジェクト ProjectContext | 一緒に働いた文脈としてのプロジェクト | 名前、開始・終了 | `project_contexts` | 事実 | Network |
| プロジェクトの参加 | 人がプロジェクトにいた期間 | 開始・終了 | `project_participations` | 事実 | Network |
| 交流 InteractionEvent | 1 回の交流（関係の**唯一の源**） | 日時、経路（デジタル・対面）、種類、出どころ（システム・本人申告ほか）、確からしさ、長さ、文脈（活動・コミュニティ・プロジェクト）、きっかけの人、二重登録を防ぐ外部 ID | `interaction_events` | 事実 | Network |
| 交流の参加者 | 交流に参加した人 | 交流、人 | `interaction_participants` | 事実 | Network |
| 関係への本人の訂正 UserRelationshipFeedback | 本人が関係について付けた訂正 | 2 人の組、作った人 | `user_relationship_feedback` | 事実 | Network（注: 表はあるがコードからは使われていない） |
| 推薦へのフィードバック | 推薦に対する本人の反応（不要・後で など） | 本人、相手、分類、理由コード、要求 ID | `recommendation_feedback_events` | 事実（本人の記録） | Network |
| 協働の成果 CollaborationOutcomeEvent | 本人が記録した協働の成果（価値台帳の元） | 本人、種類、チームの人、スキル、記録日時 | `collaboration_outcome_events` | 事実 | Network |
| プロフィールの閲覧 ProfileView | 誰が誰の人物詳細を開いたか（双方が同意したときだけ記録） | 見た人、見られた人、日時 | `profile_views` | 事実（同意つき） | Network |
| 閲覧共有の同意 ProfileViewConsent | 閲覧の記録を共有することへの本人の同意 | 本人、同意の日時（行がある＝同意） | `profile_view_consents` | 設定 | Network |
| 関係 RelationshipProfile | 2 人の組ごとの関係の状態と内訳 | 今の活発さ、これまでの深さ、デジタル・対面の根拠、相互性、強さ、状態、最初と最後の交流、計算の版、計算時刻 | `relationship_profiles` | 派生（保存） | Network |
| 推薦 Recommendation | 再会・発見・投資の候補と根拠 | 種類、相手、根拠、文面 | なし | 派生（都度） | Network |
| グラフ投影 GraphProjection | 本人中心の 1-hop・2-hop の図 | 中心の人、ノード、辺、クラスタ、件数の上限 | なし | 派生（都度） | Network |
| ネットワークヘルス | 本人のつながりの状態の内訳 | 状態ごとの数、更新の数 | なし | 派生（都度） | Network |
| Network Ramp | 新しく入った人の段階と次の一歩 | 段階、候補 | なし | 派生（都度） | Network |
| ホームフィード・ギャップ・気づき | 本人向けの今日の提案 | 項目、文面 | なし | 派生（都度） | Network |

### 2.2 TSTE（チーム設計）

| エンティティ | 意味 | 主な項目 | 物理表 | 種類 | 所有する文脈 |
|---|---|---|---|---|---|
| データセット（案件・役割・作業・候補者・能力の根拠・稼働・資産） | チーム設計の元になる架空の案件と人 | 案件の期間、Role の必要スキル、Hard 条件、候補者の根拠レベル（unknown・L1〜L5）、稼働の枠 | なし（コード内の `demo-five`・`demo-extended`） | 合成の固定データ | TSTE |
| Role Card | PL が編集した Role の定義（データセットの上に重ねる） | データセット、Role、必要スキル・条件 | `tste_role_cards` | 設定 | TSTE |
| シナリオの実行 ScenarioRun | 1 回の探索の結果と、その時の入力の写し | データセット、入力のスナップショットとそのハッシュ、規則・探索の版、シード、シナリオ群、元の実行（再計算時） | `tste_scenario_runs` | 派生（再現のために保存） | TSTE |
| 決定 Decision | PL・Staffing が記録した判断（推す・保留・却下・変更依頼）と、AI 案と違うときの理由 | 実行、シナリオ、種類、理由（Override） | `tste_decisions` | 事実（人の判断） | TSTE |
| 決定の確認 DecisionConfirmation | 決定に対する各担当の確認・辞退（追記のみ） | 決定、枠（pl・staffing・member:人）、応答 | `tste_decision_confirmations` | 事実 | TSTE |
| 本人の希望 SharedPreference | 本人が目的を選んで公開した希望（Stretch・働き方など） | データセット、本人、公開の目的、期限、撤回 | `tste_person_preferences` | 本人の記録（公開範囲つき） | TSTE |
| 支援の申し出 SupportOffer | 本人が宣言した「レビュー・メンター・知識移転を引き受けられる」 | 本人、種類、スキル、上限時間、期限、撤回 | `tste_support_offers` | 本人の記録（公開） | TSTE |
| 支援の依頼 SupportRequest | PL から申し出への依頼と、本人の承諾・辞退 | 実行、Role、申し出、目的、必要な日、状態、取り下げ日時 | `tste_support_requests` | 事実（案件の参加者） | TSTE |
| ログインの対応 IdentityLink | ログインの仮名と、データセット上の人の対応 | 仮名（`u-…`）、人 ID（1 人に 1 ログイン） | `tste_identity_links` | 設定 | TSTE（運用コマンドだけが書く） |
| TSTE の監査 | 操作の記録 | 時刻、ロール、仮名、操作、許可・拒否、対象、コード語 | `tste_audit_events` | 監査 | TSTE |
| Capability Graph・キャパシティ・KPI・概要 | 実行から作る図・週ごとの需要・指標 | ノード、辺、週、指標 | なし | 派生（都度） | TSTE |

### 2.3 DFI（判断の流れ）

| エンティティ | 意味 | 主な項目 | 物理表 | 種類 | 所有する文脈 |
|---|---|---|---|---|---|
| 判断の依頼 JudgmentRequest | 誰かに判断を求める依頼（Shadow Mode） | 案件、作業、依頼者、問い、選択肢、根拠の出典、目的、判断しない場合の影響、期限、版、状態、分類（L1〜L4）、レビューの返事 | `dfi_requests` | 事実 | DFI |
| 依頼の履歴 JudgmentEvent | 状態の移り変わり（提出・差し戻し・記録など） | 依頼、時刻、遷移 | `dfi_events` | 事実（追記のみ） | DFI |
| 作業の計画 TaskPlan | PL が宣言した作業の依存・必要な権限の段階・期限 | 作業、案件、依存（10 件まで）、段階（L1〜L3）、期限 | `dfi_task_plans` | 設定（PL の宣言） | DFI |
| 作業・出典の目録 | 案件の作業と、根拠に使える出典 | 作業の種類、出典 | なし（コード内） | 合成の固定データ | DFI |
| 規則と委任の写し PolicyCopy | 組織の正式な規則・委任の読み取り専用の写し | 出どころの名前・版・更新日・写した日、規則、委任 | なし（コード内の合成の写し、または起動時に読むファイル） | 合成の固定データ（写し） | DFI |
| 分析 | 依頼の状態・段階ごとの件数（少数のセルは隠す） | セル、件数 | なし | 派生（都度） | DFI |
| DFI の監査 | 操作の記録 | 時刻、ロール、仮名、操作、許可・拒否、対象、コード語 | `dfi_audit_events` | 監査 | DFI |

### 2.4 TCI（チーム文脈）

| エンティティ | 意味 | 主な項目 | 物理表 | 種類 | 所有する文脈 |
|---|---|---|---|---|---|
| 案件の文脈（案件・メンバー・所属・役割・作業・決定・出典・資産） | キャッチアップの元になる架空の案件 | 案件、メンバー、所属、資産の再利用の可否 | なし（コード内） | 合成の固定データ | TCI |
| キャッチアップ・おすすめ・説明・資産一覧 | 所属する案件について本人に出すもの | 項目、根拠 | なし | 派生（都度） | TCI |
| おすすめへの反応 Feedback | 本人が付けた「役に立った・違う」など | 本人、おすすめ、ラベル、更新日時 | `tci_feedback` | 本人の記録 | TCI |
| 表示の設定 Settings | 本人が選んだ「出してほしい種類」 | 本人、種類 | `tci_preferences` | 設定 | TCI |
| 30 日計画の自分の項目 | 本人が足した項目（1 案件 10 件まで） | 本人、案件、項目、期間、文 | `tci_onboarding_own_items` | 本人の記録 | TCI |
| 30 日計画のチェック | 本人が付けた済みの印 | 本人、案件、項目、日時 | `tci_onboarding_checks` | 本人の記録 | TCI |
| TCI の監査 | 操作の記録 | 時刻、ロール、仮名、操作、許可・拒否、対象、コード語 | `tci_audit_events` | 監査 | TCI |

### 2.5 Learning Journal と Growth Studio

| エンティティ | 意味 | 主な項目 | 物理表 | 種類 | 所有する文脈 |
|---|---|---|---|---|---|
| 学びの記録 JournalEntry | 本人だけが読む「学んだこと」と「次の一歩」（1 人 500 件まで） | 本人、日付、学んだこと（1000 字）、次の一歩（500 字、任意）、作成・更新日時 | `journal_entries` | 本人の記録 | Journal |
| Journal の監査 | 操作の記録（本文・日付・ID は入らない） | 時刻、ロール、仮名、操作、許可・拒否、コード語 | `journal_audit_events` | 監査 | Journal |
| 成長のプロフィール GrowthProfile | 本人だけが読む、支援の受け方・焦点・経験・選んだ機会（1 人 1 件） | 本人、支援の受け方（任意）、焦点、経験、選んだ機会、作成・更新日時 | `growth_profiles` | 本人の記録 | Growth |
| Growth の監査 | 操作の記録 | 時刻、ロール、仮名、操作、許可・拒否、コード語 | `growth_audit_events` | 監査 | Growth |

点数・タグ・スキル・進捗・共有の項目は、どちらの型にもありません（境界試験で固定）。

### 2.6 IRA（推薦の効果測定）

| エンティティ | 意味 | 主な項目 | 物理表 | 種類 | 所有する文脈 |
|---|---|---|---|---|---|
| 測定の参加者 | 同意して登録された人（仮名だけ） | 仮名、群（新卒・中途を混ぜない）、登録日時 | `ira_participants` | 事実（仮名） | IRA |
| 観察の窓 | 1 人 1 つの 14 日の窓。推薦を出したか・接触したかの真偽だけ | 仮名、腕（推薦あり・holdout）、群、開始日、推薦の有無、接触の有無 | `ira_windows` | 事実（一時） | IRA |
| 群ごとの件数 | 締め切った窓を畳み込んだ人数と接触数 | 腕、群、月、人数、接触数 | `ira_counters` | 派生（集計） | IRA |

仮名を作る鍵（`NETWORK_COMPASS_IRA_KEY`）は DB に置きません。測定の数字は API では返さず、運用コマンドの報告だけで見ます（10 人未満のセルは隠す）。

### 2.7 数のまとめ

| 文脈 | 論理エンティティ | うち表を持つ | 物理表 |
|---|---|---|---|
| Network | 24 | 19 | 19 |
| TSTE | 11 | 9 | 9 |
| DFI | 7 | 4 | 4 |
| TCI | 7 | 5 | 5 |
| Journal | 2 | 2 | 2 |
| Growth | 2 | 2 | 2 |
| IRA | 3 | 3 | 3 |
| 合計 | **56** | **44** | **44** |

---

## 3. 概念 ER 図

線は「論理的に関係する」ことを示します。Network の線の多くは DB の外部キーでもありますが、**ほかの文脈の線は DB の外部キーではなく、文字列の ID の値で結び付いているだけ**です（文脈の表はどれも外部キーを持ちません）。列の一覧は [02 詳細設計](../detailed-design/02_platform_and_data.md) 6.5 節を見てください。

### 3.1 Network（本体）

```mermaid
erDiagram
  ORGANIZATION_UNIT ||--o{ PERSON : "主な所属"
  PERSON ||--o{ EXTERNAL_IDENTIFIER : "持つ"
  PERSON ||--o{ COMMUNITY_MEMBERSHIP : "所属する"
  COMMUNITY ||--o{ COMMUNITY_MEMBERSHIP : "受け入れる"
  PERSON ||--o{ PERSON_ACTIVITY : "宣言する"
  ACTIVITY ||--o{ PERSON_ACTIVITY : "対象"
  PERSON ||--o{ PERSON_SKILL : "宣言する"
  SKILL ||--o{ PERSON_SKILL : "対象"
  PERSON ||--o{ PROJECT_PARTICIPATION : "参加する"
  PROJECT_CONTEXT ||--o{ PROJECT_PARTICIPATION : "受け入れる"
  INTERACTION_EVENT ||--|{ INTERACTION_PARTICIPANT : "参加者"
  PERSON ||--o{ INTERACTION_PARTICIPANT : "参加する"
  ACTIVITY |o--o{ INTERACTION_EVENT : "文脈"
  COMMUNITY |o--o{ INTERACTION_EVENT : "文脈"
  PROJECT_CONTEXT |o--o{ INTERACTION_EVENT : "文脈"
  INTERACTION_EVENT }o--|| RELATIONSHIP_PROFILE : "計算の元"
  PERSON ||--o{ RELATIONSHIP_PROFILE : "2人の組"
  PERSON ||--o{ RECOMMENDATION_FEEDBACK : "付ける"
  PERSON ||--o{ COLLABORATION_OUTCOME : "記録する"
  PERSON ||--o{ PROFILE_VIEW : "見る・見られる"
  PERSON ||--o| PROFILE_VIEW_CONSENT : "同意する"
  PERSON ||--o{ USER_RELATIONSHIP_FEEDBACK : "訂正する"

  PERSON { uuid id PK }
  INTERACTION_EVENT { uuid id PK }
  RELATIONSHIP_PROFILE { uuid person_a_id PK
    uuid person_b_id PK }
```

`RELATIONSHIP_PROFILE` は 2 人の組（ID の小さい方が `person_a`）ごとに 1 行で、交流から計算し直せる派生です。推薦・グラフ投影・ヘルスなどの派生は表を持たないので図にありません。

### 3.2 TSTE（チーム設計）

```mermaid
erDiagram
  DATASET ||--o{ ROLE_CARD : "上書きされる"
  DATASET ||--o{ SCENARIO_RUN : "元になる"
  SCENARIO_RUN ||--o{ SCENARIO_RUN : "再計算の親"
  SCENARIO_RUN ||--o{ DECISION : "記録される"
  DECISION ||--o{ DECISION_CONFIRMATION : "確認される"
  DATASET ||--o{ SHARED_PREFERENCE : "本人が公開"
  DATASET ||--o{ SUPPORT_OFFER : "本人が宣言"
  SCENARIO_RUN ||--o{ SUPPORT_REQUEST : "PLが送る"
  SUPPORT_OFFER ||--o{ SUPPORT_REQUEST : "宛先"
  IDENTITY_LINK }o--|| DATASET_PERSON : "ログインを結ぶ"
  DATASET ||--o{ DATASET_PERSON : "含む"
  AUDIT_EVENT }o--o| IDENTITY_LINK : "仮名で結び付く"

  DATASET { string dataset_id PK }
  SCENARIO_RUN { string run_id PK
    string snapshot_hash }
  DECISION { string decision_id PK }
  IDENTITY_LINK { string actor_id PK
    string person_id UK }
```

`DATASET` と `DATASET_PERSON` はコードの中の合成の固定データで、表はありません。Network の `PERSON` とは**つながっていません**（TSTE の人 ID は文字列で、`people.id` ではない）。

### 3.3 DFI（判断の流れ）

```mermaid
erDiagram
  JUDGMENT_REQUEST ||--o{ JUDGMENT_EVENT : "履歴"
  TASK ||--o{ JUDGMENT_REQUEST : "対象（任意）"
  TASK ||--o| TASK_PLAN : "PLが宣言"
  TASK_PLAN }o--o{ TASK : "依存"
  POLICY_COPY ||--o{ JUDGMENT_REQUEST : "分類する"
  SOURCE ||--o{ JUDGMENT_REQUEST : "根拠"

  JUDGMENT_REQUEST { string request_id PK
    string requester_ref
    string status }
  TASK_PLAN { string task_id PK
    string project_ref }
```

`TASK`・`SOURCE`・`POLICY_COPY` は合成の固定データ（または起動時に読む写しのファイル）で、表はありません。

### 3.4 TCI・Journal・Growth

```mermaid
erDiagram
  TCI_PROJECT ||--o{ TCI_MEMBERSHIP : "所属"
  TCI_MEMBER ||--o{ TCI_MEMBERSHIP : "所属"
  TCI_MEMBER ||--o{ TCI_FEEDBACK : "付ける"
  TCI_MEMBER ||--o| TCI_SETTINGS : "選ぶ"
  TCI_MEMBERSHIP ||--o{ ONBOARDING_OWN_ITEM : "足す"
  TCI_MEMBERSHIP ||--o{ ONBOARDING_CHECK : "印を付ける"
  MEMBER_SELF ||--o{ JOURNAL_ENTRY : "書く"
  MEMBER_SELF ||--o| GROWTH_PROFILE : "書く"

  TCI_FEEDBACK { string actor_id PK
    string recommendation_id PK }
  ONBOARDING_OWN_ITEM { string actor_id PK
    string project_id PK
    string item_id PK }
  JOURNAL_ENTRY { string actor_id PK
    string entry_id PK }
  GROWTH_PROFILE { string actor_id PK }
```

`MEMBER_SELF` は「ログインした本人（仮名、または demo の操作者 ID）」で、表はありません。本人の記録はすべて `actor_id` を主キーの頭に持ち、本人の ID で絞ってしか読めません。

### 3.5 IRA と監査

```mermaid
erDiagram
  IRA_PARTICIPANT ||--o| IRA_WINDOW : "1人1つ"
  IRA_WINDOW }o--|| IRA_COUNTER : "締め切ると畳み込む"
  TSTE_AUDIT_EVENT }o--|| ACTOR : "操作した人"
  DFI_AUDIT_EVENT }o--|| ACTOR : "操作した人"
  TCI_AUDIT_EVENT }o--|| ACTOR : "操作した人"
  JOURNAL_AUDIT_EVENT }o--|| ACTOR : "操作した人"
  GROWTH_AUDIT_EVENT }o--|| ACTOR : "操作した人"

  IRA_PARTICIPANT { string pseudonym PK }
  IRA_COUNTER { string arm PK
    string cohort PK
    string period PK }
```

監査の表は 5 つの文脈で同じ形（時刻・ロール・仮名・操作・許可/拒否・対象・コード語）です。`ACTOR` は表ではありません。窓は締め切るとカウンタに足され、行は消えます。

---

## 4. データの分類と取り扱い

### 4.1 分類

| 分類 | 入るエンティティ | 読める人 | 保持 | 本人による削除・書き出し |
|---|---|---|---|---|
| **本人だけ** | 関係 `RelationshipProfile` とそこからの派生（推薦・グラフ・ヘルス・Ramp・フィード・ギャップ）、推薦へのフィードバック、協働の成果 | 本人（中心の人）だけ。管理者・上司・人事は読めない（HC-R1、HC-R4） | 関係は派生なので作り直しで置き換わる。フィードバック・成果は期限なし（未決） | 削除・書き出しの API はない（未決） |
| 本人だけ | 学びの記録（Journal） | 本人だけ。管理者は 403、上司・メンターのロールはない | **365 日**（最後の更新から。**仮置き**、ADR-021 S-4b） | 1 件・全部の削除、全部の書き出し（JSON `journal-export-v1`）ができる |
| 本人だけ | 成長のプロフィール（Growth） | 本人だけ。管理者は 403 | **365 日**（最後の更新から。**仮置き**） | 削除、書き出し（JSON `growth-export-v1`）ができる |
| 本人だけ | TCI のおすすめへの反応 | 本人だけ | **90 日**（最後の更新から。Privacy の決定待ちの**仮置き**） | 1 件・全部の取り下げができる。書き出しはない |
| 本人だけ | TCI の表示の設定、30 日計画（自分の項目・チェック） | 本人だけ | 期限なし（未決） | 自分の項目の削除、計画の全リセットができる。書き出しはない |
| 本人だけ（公開範囲つき） | 活動・スキルの宣言、TSTE の本人の希望・支援の申し出 | 宣言は公開範囲（本人・つながり・組織、スキルは公開の有無）に従う。TSTE の希望は本人が選んだ目的（シナリオ比較）のときだけ PL・Staffing に使われる（HC-T6） | 期限なし（未決）。TSTE の希望は本人が付けた期限まで | スキルは本人が削除・非公開にできる。TSTE の希望・申し出は本人が撤回できる（取り下げても非開示を不利に扱わない） |
| 本人だけ（同意つき） | プロフィールの閲覧、閲覧共有の同意 | 閲覧は双方が同意したときだけ記録し、見られた本人に直近 30 日・最大 50 件を見せる | 表示は 30 日。行を消す運用はない（未決）。同意を外すと本人の閲覧記録（見た・見られた）を全部消す | 同意の解除で全削除。書き出しはない |
| **案件の参加者** | TSTE のシナリオの実行・決定・確認・支援の依頼・Role Card、DFI の依頼・履歴・作業の計画、TCI の案件の文脈 | ロールと所属で決まる。TSTE は PL・Staffing（決定の確認は member も、概要・KPI は TNO/HR も）。DFI は依頼者本人と、担当のレビュアー（依頼が開いている間だけ）。TCI は所属するメンバーだけ（所属外は 404） | 期限なし（**未決**。DFI の保持は ADR-021 で未決、TSTE の再現用の記録も未決） | 本人による削除・書き出しはない。TSTE の支援の依頼は送った PL が取り下げられる。DFI の依頼は依頼者が取り下げ・取り消しできる |
| **正式な権限** | DFI の規則と委任の写し | 依頼に関わるロール（member・PL・レビュアー・スポンサー）が読む。**このツールからは変えられない** | 版ごとの写し（正本は組織の記録、S-3b） | 対象外 |
| 正式な権限 | TSTE のログインの対応（IdentityLink） | API は「この仮名は誰か」を引くだけ。書くのは運用コマンドだけ | 外したら行を消す（ADR-016 の推奨） | 対象外（データの持ち主が管理） |
| **監査** | 5 つの文脈の監査イベント | 各文脈の admin だけ（TSTE は自分の操作だけを `me/activity` で本人も見られる） | 期限なし（**未決**） | 対象外。中身は操作のコード語だけで、本文・自由文は入らない |
| 監査（測定） | IRA の参加者・窓・カウンタ | 誰も API では読めない。運用者がコマンドで件数だけ見る（10 人未満のセルは隠す） | 窓は 14 日で締め切りカウンタに畳む。参加者と窓は PoV の終わりに `purge` で消す。カウンタは指定したときだけ消す | 本人の取り下げは `revoke` で窓・参加を外す（運用者が実行） |
| **合成の固定データ** | Network の人・所属・交流（`demo_reset` が入れる）、TSTE・DFI・TCI のコード内の元データ | 各 API の規則どおり | `demo_reset` で毎回置き換わる（Network の事実 15 表と関係だけ） | 対象外 |

### 4.2 保持期間の運用

保持期間による削除は、**運用者がコマンドで行います**。API や画面からは行いません（6 章の運用インターフェースも参照）。

| 対象 | 期間 | 基準 | コマンド | 状態 |
|---|---|---|---|---|
| 学びの記録 `journal_entries` | 365 日 | `updated_at` | `journal_retention purge` | 仮置き（HR・Privacy の承認の記録はリポジトリにない） |
| 成長のプロフィール `growth_profiles` | 365 日 | `updated_at` | `growth_retention purge` | 仮置き |
| TCI の反応 `tci_feedback` | 90 日 | `updated_at` | `tci_feedback_retention purge` | 仮置き（Privacy の決定待ち） |
| IRA の窓 `ira_windows` | 14 日で締め切り | `opened_on` | `ira_measurement close` | ADR-019 で決定（暫定の案 B） |
| IRA の参加者・窓（・カウンタ） | PoV の終わり | — | `ira_measurement purge [--include-counters]` | ADR-019 |
| そのほか（監査、DFI・TSTE の記録、閲覧、フィードバック） | 決まっていない | — | なし | **未決**。実データを使う承認（G3）の前に決める |

コマンドは**年齢だけで消し、中身も持ち主も読みません**。既定は予行（何も消さない）で、`--commit --operator <ID>` のときだけ消します。

### 4.3 退職・異動、他者への共有

- 退職・異動のときの本人の記録の扱いは**未決**です（ADR-021 S-4 の未決事項）。
- 「本人が望んだときだけ上司・メンターに見せる」経路は作っていません。作るなら別の承認が要ります。

---

## 5. データの流れ

### 5.1 合成データから画面まで

```mermaid
flowchart LR
  subgraph Offline["オフライン（運用者・CI）"]
    GEN["合成データ生成器<br/>tools/synthetic-data<br/>（家族 demo / edge_cases / accenture、シード固定）"]
    VAL["検査<br/>（人数・端のケース・<br/>本文や GPS の項目がないこと）"]
    RESET["demo_reset<br/>1 トランザクション"]
  end

  subgraph DB["DB（PostgreSQL / 開発は SQLite）"]
    FACTS[("事実 15 表<br/>people, interaction_events ほか")]
    REL[("関係 relationship_profiles<br/>（派生・保存）")]
    CTX[("文脈の表<br/>tste_* / dfi_* / tci_* /<br/>journal_* / growth_*")]
    IRA[("ira_*")]
  end

  subgraph API["API（FastAPI）"]
    ENG["関係の計算<br/>RelationshipEngine"]
    DER["派生の計算（都度）<br/>推薦・グラフ投影・ヘルス・<br/>Ramp・フィード"]
    FIX["コード内の合成の固定データ<br/>TSTE・DFI・TCI"]
    SVC["文脈のサービス<br/>（認可→監査→処理）"]
    GATE["測定ゲート"]
  end

  BFF["中継（BFF）<br/>Next.js /api/**"]
  UI["画面"]

  GEN --> VAL --> RESET
  RESET -- "全削除して入れ直す" --> FACTS
  RESET -- "全部作り直す" --> ENG
  ENG --> REL
  FACTS --> DER
  REL --> DER
  DER --> BFF
  FIX --> SVC
  CTX <--> SVC
  SVC --> BFF
  BFF --> UI
  UI -- "交流の記録" --> BFF -- "POST /interactions" --> FACTS
  FACTS -. "記録した 2 人の組だけ再計算" .-> REL
  DER -. "推薦を出した・接触した（真偽だけ）" .-> GATE --> IRA
```

流れの要点:

1. **合成データの投入**: `demo_reset` が生成器で決まった家族とシードのデータを作り、検査に通したうえで、1 トランザクションで「関係を全削除 → 事実 15 表を全削除して入れ直し → 関係を全部計算して保存」します。TSTE 以下の文脈の表には触れません。
2. **交流の記録**: 本人が `POST /interactions` で交流を記録すると、事実（交流と参加者）を書き、同じトランザクションで本人と相手の組の関係を計算し直します。相手どうしの組は、次の全件の作り直しまで前のままです。
3. **派生の計算**: 推薦・グラフ投影・ヘルス・Ramp・フィードは、要求のたびに事実と関係から計算します。保存しません。
4. **文脈のデータ**: TSTE・DFI・TCI はコード内の合成の元データに、DB の本人の入力（希望・申し出・依頼・計画など）を重ねて計算します。どの操作も先に監査を 1 件書きます。
5. **効果測定**: 推薦の一覧と交流の記録の要求の中で、測定ゲートが「推薦を出したか」「接触したか」の真偽だけを `ira_windows` に書きます（鍵と割合が設定されているときだけ）。

### 5.2 流れないもの

```mermaid
flowchart LR
  REL[("関係データ<br/>RelationshipProfile・強さ・<br/>InteractionEvent・グラフ")]
  TSTE["TSTE"]
  DFI["DFI・TCI・Journal・Growth"]
  ADMIN["管理者・上司・人事の画面"]
  HR["人事・評価・配置のシステム"]
  ANY["Network Compass のどのデータ"]
  IRA[("IRA の件数")]
  APIR["API の応答"]
  PRIV[("Journal・Growth の本文")]
  OTHERS["本人以外（admin を含む）"]

  REL -- "×（HC-T2。import を試験で禁止）" --> TSTE
  REL -- "×（境界試験で禁止）" --> DFI
  REL -- "×（HC-R1、HC-R4）" --> ADMIN
  ANY -- "×（HC-R3、HC-T5。書き込みの道がない）" --> HR
  IRA -- "×（コマンドの報告だけ）" --> APIR
  PRIV -- "×（読む口がない）" --> OTHERS
```

| 流れないもの | どう守っているか |
|---|---|
| 関係データ → TSTE | `app/tste/` の import の規則と、ソースに `relationship_strength` を含まないことを試験で固定（HC-T2）。TSTE の候補は本人の宣言した申し出からだけ |
| 関係データ → DFI・TCI・Journal・Growth | 各文脈の境界試験（禁止語と import の規則） |
| 関係の強さ → 管理者・上司・人事の画面 | 関係の API は本人中心の `/me/**` だけで、他人の関係を指定する口がない。2-hop の経路には第三者どうしの値を載せない |
| どのデータ → 人事・評価・配置のシステム | 外部への書き込みの道がない。TSTE には「配置を確定する」操作がない（HC-T5）。DFI の境界試験は `smtplib`・`httpx`・`teams`・`outlook`・`webhook` などを禁止 |
| 交流の記録 → 評価の流れ | HC-R3。出力や連携を作らない |
| 個人のグラフ → 組織の指標 | HC-R4。組織単位の集計を作らない（IRA の件数は群ごとで、人ごとではない） |
| IRA の件数 → API | 測定のモジュールを API ルートから import できないことを試験で固定 |

---

## 6. マイグレーションの方針

### 6.1 正本は Alembic

- DB の形の正本は **Alembic のマイグレーション**（`services/api/migrations/versions/`）です。モデル（`app/infrastructure/persistence/models.py`）と食い違わないことを CI で確かめます（SQLite での表・列の比較と、PostgreSQL での `alembic check`）。
- 版の系列は一本道（分岐なし）で、いまの head は `20261228_0023` です。
- 接続先は `DATABASE_URL` が優先されます。
- 1 本のマイグレーションは 1 つの機能のまとまりで、表を足すものがほとんどです。既存の表を変えるものは列の追加に限っています（0005・0006・0009・0017）。

### 6.2 22 本のまとめ

| まとまり | 版 | 中身 |
|---|---|---|
| 基準点 | 0001 | 何もしない基準点 |
| Network の事実と関係 | 0002〜0006 | 事実の 14 表と関係の表（0002）、推薦へのフィードバック（0003）、協働の成果（0004）、交流の文脈タグ（0005）と業務の文脈の参照（0006）の列を追加 |
| TSTE | 0007〜0010、0012〜0013 | シナリオの実行（0007）、決定・確認・監査（0008）、本人の希望・申し出・依頼と監査の操作者列（0009）、Role Card（0010）、ログインの対応（0012）、1 人 1 ログインの一意索引（0013） |
| DFI | 0011、0020 | 依頼・履歴・監査（0011）、作業の計画（0020） |
| TCI | 0014、0015、0019 | 監査（0014）、反応と表示の設定（0015）、30 日計画（0019） |
| IRA | 0016 | 参加者・窓・カウンタ |
| 閲覧と公開範囲 | 0017〜0018 | スキルの公開の列と閲覧の表（0017。モデルにあったが移行がなかったものの後追い）、閲覧共有の同意（0018。**同意なしで集めた閲覧の記録を全部消す**） |
| Learning Journal | 0021 | 記録と監査 |
| Growth Studio | 0022 | プロフィールと監査 |

注意の要る版:

- **0013** は、同じ人に 2 つ以上のログインがあると止まります（データは変えない）。先に運用コマンドで直します。
- **0018** の上げは閲覧の記録を消し、下げても戻りません。

表ごとの詳細は [02 詳細設計](../detailed-design/02_platform_and_data.md) 7 章にあります。

### 6.3 戻すときの目標（v7 の前）

- v7（UI の作り直し）で足したのは **0019〜0022 の 4 本**（TCI の 30 日計画、DFI の作業の計画、Journal、Growth）です。
- v7 の前に戻すときは `alembic downgrade 20261201_0018` です。4 本で足した表は 1 つも残りません（実際に戻して上げ直す確認をしています。[redesign-v7/10_release_and_rollback.md](../redesign-v7/10_release_and_rollback.md)）。
- 戻す前の版のコードは v7 の表を知らないので、表を残したまま戻すことも考えられますが、**残すかどうかは戻す前に決めます**（残すと、もう一度上げたときに中身が戻る）。

### 6.4 わかっているスキーマの穴

| # | 穴 | 影響 | 状態 |
|---|---|---|---|
| 1 | **起動時にもスキーマを作る**: API は起動のたびに `create_all`（モデルにあってない表を作る）と、生の `ALTER TABLE person_skills ADD COLUMN is_public ...` を流し、失敗は警告ログだけで続けます。Docker の起動コマンドは先に `alembic upgrade head` も実行します。ローカルの `dev.ps1` は `create_all` だけで Alembic を使いません | スキーマを作る経路が 3 つあり、Alembic を通らない形の差が生まれうる（0017 はこの差の後追いだった） | 未対応 |
| 2 | **`MENTORING_SESSION` が CHECK 制約にない**: 交流の種類の列は、値を並べた CHECK 制約です。0002 の一覧（`TEAMS_CHAT` 〜 `OTHER` の 11 種）に `MENTORING_SESSION` がなく、後の版でも足していません。一方モデルと API（`POST /interactions`）はこの種類を受け付けます（コードで確認: `20260809_0002_nc005_persistence.py` の `interaction_type`、`app/domain/enums.py:53`、`app/application/interactions.py:31`） | Alembic で作った PostgreSQL では、この種類の交流の保存が CHECK 違反で 500 になると読める（`create_all` で作った DB では起きない）。CI の比較は表と列しか見ないので見つからない。実 DB では未確認 | 2026-12-28 にマイグレーション 0023 で CHECK を作り直した（SQLite で確認、PostgreSQL では未確認） |
| 3 | **SQLite では外部キーが効かない**: `PRAGMA foreign_keys=ON` を設定していません | 開発 DB では `demo_reset` の後に、存在しない人を指す協働の成果・閲覧の行が残りうる | 未対応（開発用のみ） |
| 4 | **ファイル名の日付と Create Date の違い**: 0020〜0022 はファイル名が 12/03〜05、Create Date が 12/15〜17 | 版の順序には影響しない（revision ID はファイル名側） | 記録のみ |

### 6.5 記録の互換の決まり

文脈の記録は JSON の本文（1.3 節）なので、項目を足すとき、表の形は変わらなくても**古いコードが新しい記録を読めなくなる**ことがあります（モデルが未知の項目を拒否するため）。そこで次の決まりを置いています。

- **新しく足した項目は、空（None）のときは JSON に書かない**。こうすると、空のままの記録は前の版のコードでも読めます。
- 実装は保存の層にあり、足した項目の名前を一覧で持っています。
  - DFI の依頼: `purpose`、`impact_if_undecided`（`app/infrastructure/persistence/dfi.py` の `ADDED_IN_V7_REQUEST`）
  - TSTE の支援の依頼: `purpose`、`needed_by`、`withdrawn_at`（`app/infrastructure/persistence/tste_person.py` の `ADDED_IN_V7_REQUEST`）
- 新しい項目を**使った**記録は、前の版のコードでは読めません。戻すときは、その記録が残っていないかを確かめます。
- 試験 `test_records_readable_before_v7.py` が、前の版のモデルで読めることを固定しています。
- これからも、文脈の記録に項目を足すときは同じ決まりに従い、一覧に名前を足します。

### 6.6 マイグレーションを書くときの約束

1. モデルを変えたら、同じ変更でマイグレーションを足す（`alembic check` が通ること）。
2. 下げ（downgrade）も書く。データを消す上げは、下げで戻らないことを docstring に書く。
3. 既存のデータを前提にする上げ（0013 のような）は、条件に合わなければ止める。黙って直さない。
4. 起動時の `create_all` と生の `ALTER` に頼らない（6.4 節 #1 の穴を広げない）。
5. 文脈の表に外部キーを張らない（1.2 節）。文脈をまたぐ表を作らない。
