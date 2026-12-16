# 02 画面対応表（UI-01〜36）

画像 36 枚（`docs/ux/assets/new_UI/`）と指示書 §4 を、現行のルート・機能に対応づける。**画像は視覚参照で、数値・氏名・文言は仕様ではない**（指示書 §0.2）。

- **状態**（指示書 §11.2）: reused / enhanced / implemented / planned / hold / blocked。2026-12-02 の時点（変更前）は、HOLD の UI-31 を除いて、すべて **planned**。
- **現行の対応**: ルートと API を確認した結果。「あり」＝既存の画面で足りる、「一部あり」＝土台はあるが指示書の要件に足りない、「なし」＝新規。
- **不採用**: 画像を 1 枚ずつ見た監査（`ui-audit/img_*.md`）で、そのまま実装すると不変条件・禁止事項に触れる要素の数と、先頭の数件。UI-01・02・04・10 は私が見たもので、監査の表には含めていない（下の「別枠」）。
- テスト ID・最終確認コミット・スクリーンショットは、実装の Slice で埋める（現在は空）。

| ID | 画面（推奨ルート） | 区分 | Phase | 状態 | 現行の対応 | 現行の中身 | 不採用（件数: 先頭の数件） |
|---|---|---|---|---|---|---|---|
| UI-01 NC01 | My Work Hub `/` | 再利用+新規 | 1 | **enhanced**（Slice 2） | 一部あり | `/`（推薦・気づき・Ramp・最近の動き・ギャップ）。My Work Hub の Mission・次の行動・案件カードは無い | 別枠（下記） |
| UI-02 NC02 | Team Context `/tci` | 再利用+新規 | 1 | **enhanced**（Slice 3。公開職務プロフィール・相談窓口は Slice 7） | あり | `/tci`（フラグ NETWORK_COMPASS_TCI）: 5 ブロックのブリーフ、資料の推薦、反応。公開職務プロフィール・相談窓口は無い | 別枠（下記） |
| UI-03 NC03 | Decision Flow `/dfi` | 再利用+新規 | 2 | **layout implemented（配置だけ。Brief の項目の保存は未着手。D27）** | あり | `/dfi`（フラグ NETWORK_COMPASS_DFI）: 依頼・レビュー・エスカレーション・履歴・分析。Decision Brief の入力欄・継続タスクは一部 | 9: 判断待ち一覧の各行「対応の緊急度」百分率バー／上位者向けサマリーの平均時間・件数、目標値、高優先度件数／SLAと負荷の見える化: 工程別所要時間・ボトルネック上位3の百分率 |
| UI-04 NC04 | My Network `/network` | 再利用 | 1 | **fixed（Slice 8。見た目の不具合 3 つを修正。機能は変更なし。D22）** | あり | `/network`（グラフ・交流記録・人物ドロワー）、`/network/health` | 別枠（下記） |
| UI-05 NC05 | Discovery `/people`＋タブ | 再利用+新規 | 1 | **partly implemented（Slice 5。探せるものの一覧と未実装の明記。検索の追加は無し。D21）** | あり | `/people`（検索）、`/scout`、`/connect`。知識・資産・案件の検索は無い | 9: 「おすすめ」タブの人・知識・資産・案件の混合ランキング／検索の要約の4件数タイル（人数・知識数・資産数・案件数）／「最近よく見られているもの」番号付き人気ランキング |
| UI-06 NC06 | Team Design `/tste/scenarios` | 再利用 | 2 | **enhanced（S1〜S6 の状態の帯・ガードレール・趣旨の一文を追加。新しい保存なし。D35）** | あり | `/tste/scenarios`・replanning・decisions・projects・overview・me・audit | 10: 評価サマリー: 5項目の百分率バー（ロールカバレッジ、負荷バランス、協働のしやすさ、成長／「選定理由: S2 を推奨します」と強調表示／チーム構成欄の氏名（実在風の人物名） |
| UI-07 NC07 | Growth Studio `/growth` | 新規 | 2 | **implemented（本人専用。ADR-022 P-1。D34）** | あり（フラグ NETWORK_COMPASS_GROWTH） | `/growth` | 9: 現在の能力レベル（自己評価）4項目の百分率バー／「成長スコアではなく、成長の見立て」: 挑戦量・振り返りの質・支援活用のバーとラベル／役職ラベル（「設計リード」）で人物を示す |
| UI-08 NC08 | Collaboration `/collaboration` | 新規 | 2 | planned | なし | 近い既存: TSTE の S6 介入語彙（役割・DoD・レビュー・同期時間） | 12: 摩擦の温度感: 文脈共有・役割明確性・反応速度・安心感の百分率バー／協働状況の「会議体の状態」「承認待ちリスク」の自動判定文／CA-AI トーン補正（Before/After の自動書き換え） |
| UI-09 NC09 | Sustainability `/team-improvement` | 新規 | 3 | planned | なし | — | 11: バナーの「離脱リスクを減らす」、期待される改善の「離脱予兆の早期把握」／チームの状態「心理的安全性」「疲弊リスク」、リスク・状態指標の4つの百分率バー／ヒヤリハット検知全体（返信遅延、会議での発言偏り、夕方以降の作業集中、相談行動の減少） |
| UI-10 NC10 | Privacy & Settings `/settings` | 再利用+新規 | 1 | **enhanced（Slice 6。公開範囲の一覧へのリンクを追加）** | あり | `/settings`（スキル公開・プロフィール閲覧の同意） | 別枠（下記） |
| UI-11 NC11 | Professional Context Profile `/people/[id]` | 再利用+新規 | 1 | planned | 一部あり | `/people/[personId]`（関係の概要。公開職務プロフィールは無い） | 12: 顔写真（実在人物に見える写真）／日本語名 + ローマ字名／職位ラベル（「マネージャー」）+ 部門名 |
| UI-12 NC12 | Project Onboarding（`/tci` の中。D19） | 再利用+新規 | 1 | **implemented（Slice 4）** | あり | `/tci` の「最初の 30 日」。入社 365 日の Ramp は別（変更なし） | 9: 「Project Onboarding」を独立したトップナビ項目にする／全体進捗の百分率／今日のおすすめアクション（AI） |
| UI-13 NC13 | Recommendation Studio `/recommendations` | 再利用+新規 | 1 | **implemented（Slice 5。成長・貢献は未実装と明記。D21）** | あり | ホームの推薦（RECONNECT・DISCOVER）、`GET /me/recommendations`（INVESTMENT は type で）。専用画面は無い | 10: 「高優先／中優先」の優先度バッジ（人カードにも付く）／並び替え「推奨度が高い順」／顔写真付きの実在風の氏名・役職（アーキテクト／マネージャー） |
| UI-14 NC14 | Capability Graph `/tste/...` | 再利用 | 2 | planned | あり | TSTE の Capability Graph（フラグ NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH） | 10: 熟練度「Lv.＋段階バー＋上級（リードできる）」／対象人物セレクタ（他人の能力グラフを選べる）／「関連の強さ」トグルと線の太さ |
| UI-15 NC15 | Gap Resolution Planner `/tste/...` | 再利用+新規 | 2 | planned | あり | TSTE の補完プラン CG-05（同フラグ） | 10: 解消の進捗（全体）割合バー・目標割合／ギャップのカテゴリ割合ドーナツ／担当者の氏名・顔写真、担当列に特定人物を割り当てる |
| UI-16 NC16 | Re:Align Workspace `/collaboration/realign` | 新規+再利用 | 2 | planned | 一部あり | TSTE の S6 Re:Align（フラグ NETWORK_COMPASS_TSTE_V3_SCENARIOS） | 8: チームマップの人物の顔写真・氏名・「中堅/新人」区分、リード/PM表記／切替「業務負担」（人別負荷）／「検出された協働の課題」の高/中バッジ、負荷の割合、人物名に紐づくレビュー負荷 |
| UI-17 NC17 | Responsible Challenge Canvas `/growth/challenges/[id]` | 新規 | 2 | planned | なし | — | 9: チャレンジテーマの「30%向上」のような目標数値／根拠・事実内の「平均20時間/人」「25〜40%の工数削減」／意思決定の基準の配点％（効果40%、実現性20%…） |
| UI-18 NC18 | AI Output Review `/growth/review` | 新規 | 2 | planned | なし | — | 9: 「総合評価（AI支援）」信頼度の割合ゲージ＋事実性/妥当性/網羅性/実現可能性のスコアバ／「リスク評価：低〜中」／「承認（次の工程へ）」ボタン |
| UI-19 NC19 | People Leadership Studio `/collaboration/leadership` | 新規 | 3 | planned | なし | — | 8: 「チームヘルス（総合）」ゲージ＋「良好」判定、エンゲージメント・心理的安全性・成長実感の／インサイト「業務負荷の高まりとストレス傾向」「学習意欲が高い」／1on1計画の氏名・顔写真・議題タグ（業務負荷・優先順位、キャリア・成長、役割・期待のす |
| UI-20 NC20 | Enterprise Learning & ROI `/insights` | 新規 | 3 | planned | なし | TSTE Executive Overview の KPI は別（既存・集計のみ） | 9: 「推定ROI」（倍率）、前期比、部門別ROI比較／「スキル強化・向上率」「組織の能力成長」5項目の増加率／「学習のアクティブ利用率」「継続利用率」 |
| UI-21 NC21 | Decision Rights Matrix `/dfi/policies` | 再利用+新規 | 2 | **implemented（読み取り専用。D25。規則と委任は版つきの写し。D30）** | あり | DFI のポリシー・委任（API とドメインのみ。専用画面は無い） | 8: 右上「合成データ・構想モック」だけのバッジ／役職名（上司、マネージャー、事業責任者、経営会議）を権限者として確定表示／「有効」ステータスのピルが全行に付く |
| UI-22 NC22 | Work Continuity Planner `/dfi/continuity` | 新規 | 2 | **implemented（表示のみ。依存・権限・期限は「情報未確認」。D26）** | 一部あり | — | 12: 円形ゲージの「業務継続の実行可能性」パーセンテージと「高い」判定／「想定の遅延」「品質への影響：軽微（リスク対応済み）」の見積り値／代替リソースの人物3名（写真、氏名、専門領域、「支援可」） |
| UI-23 NC23 | Decision Bottleneck Analytics `/dfi/analytics` | 再利用+新規 | 3 | **implemented（専用の画面。種類ごとの集計に差戻し・期間・見直す場所を追加。人ごとの数字なし。D37）** | あり | `/dfi` の分析（フラグ NETWORK_COMPASS_DFI_ANALYTICS。小セル秘匿） | 12: 「承認者別パフォーマンス」タブ／申請一覧表の「申請者」「承認者」列（顔写真・氏名）と、滞留日数での人別ソート／「承認者の直近の承認負荷」を割合で示す滞留要因（承認者の稼働率に類する値） |
| UI-24 NC24 | Communication Bridge `/collaboration/communication` | 新規 | 2 | planned | なし | — | 10: 「CA-AIの提案」「CA-AI 3.0」という AI ラベルとキャラクター／「伝えたいポイント」の自由記述欄（会話・出来事を書き込める）／「トーンの調整」（丁寧/簡潔/カジュアル/よりフォーマル）と「メッセージのトーン調整」テ |
| UI-25 NC25 | Career Architecture Studio `/growth/career` | 新規 | 2 | planned | なし | — | 13: 昇格を線で結んだキャリアパス（Manager、Sr. Manager 等への到達年数）／「目標ロール：Manager（最短）」／現在値・目標値・ギャップ（小数の数値）と「優先度 高/中/低」、レーダーチャート |
| UI-26 NC26 | Enterprise Asset Library `/tci/assets`（仕様は `/discovery/assets`。D38） | 新規 | 3 | **implemented（自分の案件で再利用できる資産だけ。種類の絞り込み、ファイル・管理者なし。D38）** | 一部あり | TCI の資産（合成、再利用が承認済みのものだけ） | 10: 種別カードと絞り込みの全体件数（数千件規模）／「ダウンロード」ボタン／「資産を登録」「新規作成（AI支援）」 |
| UI-27 NC27 | Expert Support Request `/tste/.../support`（`/tste/scenarios` と `/tste/me` の中。D39） | 再利用+新規 | 2 | **implemented（依頼に目的（選択式）と必要な日、送った人の取り消し。専用の画面なし。D39）** | あり | TSTE の支援依頼・Offer・承諾（`/tste/me`、シナリオ内） | 13: 専門家カードの「マッチ度」パーセンテージ／「おすすめの専門家（3名）」という絞り込み推薦と、各人への肩書・経験年数／専門家の顔写真・氏名・タグ |
| UI-28 NC28 | Rule Evolution Studio `/team-improvement/rules` | 新規 | 3 | planned | なし | — | 11: 期待効果の「承認時間 -〇〇%」「工数削減 約〇〇時間」「生産性効果 約〇〇万円」と、差／「承認フロー：平均◯日」の現行/提案の平均日数／関係者レビューの氏名・役職・部署・「承認済み」ピル |
| UI-29 NC29 | Team Capacity Planner `/tste/.../capacity` | 再利用+新規 | 2 | planned | 一部あり | TSTE の稼働・ピーク稼働の指標。専用画面は無い | 11: 個人別の稼働率ピル（％、100％超は色付き強調）／「高負荷メンバー」KPI（人数）と強調色／平均稼働率・前週比・計画比などの百分率KPI |
| UI-30 NC30 | Consent Management `/settings/privacy` | 再利用+新規 | 1 | **implemented（Slice 6。履歴・目的別公開を除く。D20）** | あり | `/settings`（スキルの公開／非公開）。目的別の公開管理は無い | 10: スキル名ごとのレベル表記（Lv）と横棒グラフ／「ネットワーク（つながりの表示）」を社内公開に設定できる項目／「活動履歴（プロジェクト・発信など）」の公開 |
| UI-31 NC31 | Career Partner Workspace | 保留 | HOLD | hold | なし | HOLD。作らない | HOLD のため監査のみ（作らない） |
| UI-32 NC32 | Human-AI Work Design `/team-design/work` | 新規 | 3 | planned | なし | — | 9: 題材が「採用業務」（候補者の選考・配置・採用の推奨内容の確認）／「機会性」の高/中/低の色付きラベル／「自動化候補」列に「承認前の論点整理（要約化）」「候補者情報のタグ付け」等の人物評価に近 |
| UI-33 NC33 | Learning Journal `/growth/journal` | 新規 | 2 | **implemented（本人専用。ADR-021 S-4b。D32）** | あり（フラグ NETWORK_COMPASS_JOURNAL） | `/growth/journal` | 9: ジャーナル一覧の「共有」状態が記録単位（記録本文を共有）／共有設定の「メンターと共有」「チームと共有」（記録そのもの）／「共有ノート（チーム・メンターと共有）」欄を記録画面に常設 |
| UI-34 NC34 | Team Agreement `/collaboration/agreement` | 新規 | 2 | planned | なし | — | 10: 承認SLA（時間目安）とエスカレーション連鎖（メンバー→リード→マネージャー→スポンサー／緊急案件で「リードの判断で事後承認」の記述／「今の摩擦ポイント」表の重要度（高/中）と担当者名（実在風） |
| UI-35 NC35 | Governance & Audit `/governance` | 再利用+新規 | 3 | **implemented（読むだけ。各機能の監査と機能の状態。D36）** | 一部あり | `/tste/audit`（admin。TSTE の監査）。DFI・TCI の監査は API のみ | 12: Feature Flags のトグルスイッチ（S1〜S6、有効/無効の切替）／S3 を有効化した監査ログ（Feature Flag変更の実行例）や「S4」の「Oppo／「同意・共有範囲」表にキャリア支援情報、ネットワーク候補、チーム設計支援を対象とした同意 |
| UI-36 NC36 | Administration `/admin` | 新規 | 3 | planned | なし | — | 13: 機能トグル（S1〜S6）の操作可能なスイッチと「一括編集」／トグルの名称・説明の誤記（S4「組織影響を評価」、S5「リスク・制約の確認」、S6「代替／データソース接続の一覧（HR Master、Project Data、Learning  |

推奨ルートは、指示書 §4 の記載のとおりで、実装時に、既存の prefix・命名規約と照らして確定する。

## 別枠: 私が見た 4 枚（UI-01・02・04・10）の不採用

| 画像 | 不採用にするもの | 置き換え |
|---|---|---|
| UI-01 My Work Hub | 「業務バランス」の百分率。おすすめの人に付く職名・実在風の氏名 | 「未計測」。合成名（メンバーA）と、公開済みの情報だけのチップ |
| UI-02 Team Context | メンバーの「グレード」、「現在の負荷」の百分率、「協働リスク 高／中」、人の「ネットワーク・支援文脈」の並び | 許可済みの稼働と Role 要件だけ。リスクの段階は出さない。人の並びは作らない |
| UI-04 My Network | 人に付く「関連度 高／中」、「相談しやすさ 5/5」、「未接続の有力候補」の並び | 関係の強さを数値や段階で出さない（HC-R1）。理由つきの一覧のみ |
| UI-10 Privacy & Settings | Teams／SharePoint の「連携中」、通知の頻度（即時・毎日）、先に「同意済み」になっている項目、人物スコア等を出さない旨のチェックリストを実際の設定のように見せること | 未承認の接続・通知は作らない。同意は本人が押すまで未同意。チェックリストは「守っている原則」の静的な説明に |

## 全画面に共通する不採用（監査 4 本の横断所見）

- 実在風の氏名・顔写真・職名・案件名・社名 → 合成名（メンバーA、サンプル案件01）。
- 人物に付く百分率バー・点数・「推奨」バッジ・「適合率」・「マッチ度」・段階（高／中／低）→ 作らない。
- 架空の効果値（改善率・ROI・金額・削減時間）→ 「未計測」。
- 「AI」ラベル → 実処理がテンプレートなら「テンプレート」と書く。
- 通知ベル、未承認の外部連携（Teams・SharePoint・HR・勤怠）、機能フラグの切替スイッチ → 作らない。
- 人気・閲覧数による並び、人別・役職別の集計 → 作らない。
- 合成データ／Shadow Mode／正式な社内システム未接続の帯が無い → 全画面に付ける（指示書 §3.1）。

