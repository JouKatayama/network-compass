# 05 データ・インターフェース・画面の要件と、受入れの方法

**作成日:** 2026-12-28
**対象:** ブランチ `feature/ui-redesign-v7`（コミット 438c43b 時点）。データは**合成（架空）だけ**。
**この文書は承認ではありません。** 要件の形に書き直した「いま守っていること・守るべきこと」の一覧です。未決・承認待ちのものは、決める人が決めるまで未決のままです。Claude Code は承認者になりません（v7 指示書 §13）。
**書き方:** コードから逆に起こした要件です。根拠の優先順は、(1) コード、(2) [基本設計](../basic-design/README.md)（README・03 画面・04 データ・05 インターフェース・06 非機能）、(3) [詳細設計](../detailed-design/README.md)（02 基盤とデータ、05 Web の基盤）、(4) [v7 の画面対応表](../redesign-v7/02_screen_map.md)・[決定ログ](../redesign-v7/09_decision_log.md)、(5) ADR-021〜023、(6) [v7 指示書](../requirements/Network_Compass_v7_Claude_Code_Implementation.md) §11・§13・§14 です。食い違いは「注」として書き、直していません。

読み手: プロダクトオーナー、レビュアー、試験の担当、運用者。

---

## 0. この章の読み方

### 0.1 要件の ID

| 種類 | 形 | この章の節 |
|---|---|---|
| データ要件 | `DTR-nn` | 1 |
| 外部インターフェース要件 | `IFR-nn` | 2 |
| 画面要件 | `UIR-nn` | 3 |
| 移行・運用要件 | `MOR-nn` | 4 |
| 未決事項 | 決める場の ID（`DEC-nn`、`ADR-0nn` の項目、`Dnn`）。逆起こしで新しく見つけたものは `N-nn`（この章で付けた仮の番号） | 6 |

注: データ要件を `DTR-nn` としたのは、`DR-nn` がこのリポジトリですでに決定事項の番号（例: DTR-06 は認証の方式、DTR-29 は DFI の集計で伏せる下限）に使われているためです。既存の決定事項は、この章では「決定事項 DTR-06」のように書きます。

### 0.2 列の意味

| 列 | 意味 |
|---|---|
| 優先度 | **必須**: 欠けると不変条件・Critical Gate に触れる。**重要**: 欠けると運用や本人の権利に支障が出る。**任意**: あるとよい |
| 充足状況 | **充足**: コードにあり、試験か実測で確かめた。**一部**: あるが穴が分かっている。**未充足**: 要るのに無い（不具合を含む）。**未決**: 何を満たせばよいかが決まっていない。**承認待ち**: 中身の案はあるが、決める人の承認が無いので作っていない |
| 受入基準 | 検収のときに、何が確かめられれば「満たした」とするか |
| 根拠 | 基本設計・詳細設計・ADR・決定ログへのリンク |
| 試験 | 今ある自動試験（パスは `services/api/tests/` か `tests/e2e/` からの相対）。無いものは「無し」 |

「充足」は**合成データ・手元の Windows・SQLite での確認**です。CI・PostgreSQL・Linux・本番ビルドでの確認はまだです（5.6 節）。

---

## 1. データ要件（DTR）

データの全体像（エンティティ 56・物理表 44、分類、流れ）は [基本設計 04](../basic-design/04_data.md) にあります。ここでは「何を守らなければならないか」だけを要件にします。

### 1.1 事実と派生

#### DTR-01 関係は交流の記録からだけ作る

| 項目 | 内容 |
|---|---|
| 要件 | 交流 `InteractionEvent`（と参加者）を関係の**唯一の事実**とする。関係の状態 `RelationshipProfile` は事実から計算した派生で、計算の版 `model_version` と計算時刻を持ち、いつでも全部消して作り直せる。関係の状態（`ACTIVE`・`DORMANT` など）を事実として保存しない。推薦・グラフ投影・ヘルス・Ramp・ホームフィード・ギャップは保存せず、要求ごとに計算する |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | `demo_reset` を 2 回続けて流して関係が同じになる。派生（推薦・投影など）の表が DB に無い。合成データの「期待される状態」が DB に入っていない |
| 根拠 | [基本設計 04 §1.1・§5.1](../basic-design/04_data.md)、ADR-005、AGENTS.md の Source-of-truth model |
| 試験 | `domain/test_relationship_engine.py`、CI の `demo_reset` 2 回と投影の成果物の比較、`commands/test_projection_review.py` |

注: 交流を記録したときに再計算するのは本人と相手の組だけで、相手どうしの組と時間の経過は次の全件の作り直しまで古いままです（[基本設計 06 §9 #24](../basic-design/06_non_functional.md)）。全件の再計算を定期に流すかは未決（運用要件 MOR-04）。

#### DTR-02 データが無いことを、関係が弱い・能力が無い証拠にしない

| 項目 | 内容 |
|---|---|
| 要件 | 派生の計算と表示で、記録の無さを「弱い」「不足」に読み替えない。TSTE の根拠が不明なときは「確認待ち」とし、資格あり・なしに補完しない（HC-T4） |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | 根拠不明の候補が「確認待ち」になる（AT-026）。履歴の少ない相手が「履歴が限られる」と出る |
| 根拠 | AGENTS.md の Product invariants、[基本設計 06 §2.8](../basic-design/06_non_functional.md) |
| 試験 | `tste/test_constraints.py`、`domain/test_recommendation_engine.py` |

### 1.2 誰のデータか（本人だけ・参加者だけ・監査）

#### DTR-03 個人の関係データは本人だけのもの

| 項目 | 内容 |
|---|---|
| 要件 | 関係の強さ `relationship_strength` と、そこからの派生（推薦・グラフ・ヘルス・Ramp・フィード・ギャップ）、推薦への反応、協働の成果は、中心の本人だけが読める。管理者・上司・人事の経路を作らない（HC-R1・HC-R4）。2-hop の「潜在の経路」に第三者どうしの関係の値を載せない。個人のグラフを組織の指標に集めない |
| 優先度 | 必須 |
| 充足状況 | 一部 |
| 受入基準 | 関係の API が `/me/**` だけで、他人を指定する口が無い（AT-010）。投影の審査出力に第三者の値が無い。**「関係を深める」（`/connect`）の仲介者判定が他人どうしの強さを使っている点を、決める人が判断している**（N-03） |
| 根拠 | [基本設計 04 §1.1・§4.1・§5.2](../basic-design/04_data.md)、[基本設計 06 §2.1・§9 #14](../basic-design/06_non_functional.md) |
| 試験 | `commands/test_projection_review.py`、`domain/test_network_projection.py`、`test_context_boundaries.py` |

#### DTR-04 本人の記録は本人だけが読み、書き、消す

| 項目 | 内容 |
|---|---|
| 要件 | 学びの記録（Journal）、成長のプロフィール（Growth）、TCI の反応・表示の設定・30 日計画は、確かめた本人の ID で絞って保存・読み出しする。`admin` は 403 で監査のコードだけを読む。上司・メンターのロールを作らない。ツールは中身を読まず、点数・要約・集計・タグ・共有の項目を持たない |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | 本人以外（別のメンバー・管理者）が読むと 404 か 403 になる（AT-020・AT-044）。型に共有・点数・タグ・進捗の項目が無い。監査に本文・日付・ID が入らない |
| 根拠 | [基本設計 04 §2.5・§4.1](../basic-design/04_data.md)、[基本設計 06 §2.4](../basic-design/06_non_functional.md)、ADR-021 S-4b、ADR-022 P-1、[決定ログ D19・D32・D34](../redesign-v7/09_decision_log.md) |
| 試験 | `journal/test_journal_boundary.py`、`journal/test_journal_api.py`、`growth/test_growth_boundary.py`、`growth/test_growth_api.py`、`tci/test_onboarding.py`、`tci/test_member_state.py`、E2E `journal.spec.ts`・`growth.spec.ts` |

#### DTR-05 本人が選んだ公開範囲と同意に従う

| 項目 | 内容 |
|---|---|
| 要件 | スキルは既定で非公開、公開の切替は**サーバーで**絞る。活動は本人が選んだ範囲（本人・つながり・組織）。プロフィールの閲覧は双方が同意したときだけ記録し、同意を外すと本人の閲覧記録（見た・見られた）を全部消す。TSTE の希望は本人が選んだ目的のときだけ PL・Staffing が使い、開示しないことを不利に扱わない（HC-T6）。支援は承諾後だけ数える |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | 非公開スキルが検索・推薦・スカウト・絞り込みの名前・存在・件数・並び・理由に出ない（AT-009）。公開を外した直後に再取得すると出ない（AT-011）。閲覧の記録が既定で取られない（AT-015） |
| 根拠 | [基本設計 06 §2.3](../basic-design/06_non_functional.md)、[基本設計 04 §4.1](../basic-design/04_data.md)、DEC-03 |
| 試験 | `api/test_skill_visibility.py`、`api/test_profile_view_sharing.py`、`tste/test_api.py` |

#### DTR-06 目的別の公開・同意の履歴・公開職務プロフィール

| 項目 | 内容 |
|---|---|
| 要件 | 本人が「何を・誰に・何のために・いつまで」公開するかを目的ごとに選べ（最小形は `private` と `named-project`）、同意と取り消しの履歴を残す。公開職務プロフィール（`PublicProfessionalField`）は本人の確認を前提に持つ |
| 優先度 | 重要 |
| 充足状況 | 承認待ち |
| 受入基準 | 決める人（DEC-05）が保存の形と期間を決めた記録がある。そのうえで、目的外の利用が拒否される（AT-045） |
| 根拠 | [決定ログ D11・D20](../redesign-v7/09_decision_log.md)、[基本設計 03 §6.2](../basic-design/03_screens.md) |
| 試験 | 無し（未実装） |

#### DTR-07 案件のデータは、ロールと参加で読める人を決める

| 項目 | 内容 |
|---|---|
| 要件 | TSTE のシナリオの実行・決定・確認・支援の依頼・Role Card、DFI の依頼・履歴・作業の計画、TCI の案件の文脈は、ロールと所属で読める人を決める。DFI は依頼者本人と、依頼が開いている間の担当レビュアーだけ。TCI は所属するメンバーだけ。見えないものは「無い」と同じ 404 にする |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | 非参加者・非担当者の取得が 404 になる（AT-021・AT-037）。存在を拒否の応答から推測できない |
| 根拠 | [基本設計 04 §4.1](../basic-design/04_data.md)、[基本設計 05 §2.4](../basic-design/05_interfaces.md) |
| 試験 | `dfi/test_service.py`、`dfi/test_api.py`、`tci/test_context.py`、`tci/test_api.py`、`tste/test_api.py` |

#### DTR-08 操作は監査に残し、監査には中身を入れない

| 項目 | 内容 |
|---|---|
| 要件 | TSTE・DFI・TCI・Journal・Growth の 5 文脈は、許可・拒否のどちらでも**処理の前に**監査を 1 件書く（時刻・ロール・仮名・操作・許可/拒否・対象・コード語）。本文・自由文・トークン・非公開グラフを入れない。監査を読めるのは各文脈の `admin` だけ（TSTE は自分の操作を `me/activity` で本人も） |
| 優先度 | 必須 |
| 充足状況 | 一部 |
| 受入基準 | 監査・ログ・書き出しに本文・内省・相談・トークンが無い（AT-014）。拒否も監査に残る。**監査の保存期間と改ざん防止を決めている**（未決。N-06）。**監査の画面が自分で `admin` を名乗る点を判断している**（N-04） |
| 根拠 | [基本設計 04 §4.1](../basic-design/04_data.md)、[基本設計 06 §1.10・§9 #10](../basic-design/06_non_functional.md)、HC-T7 |
| 試験 | `dfi/test_boundary.py`、`tci/test_boundary.py`、`journal/test_journal_boundary.py`、`growth/test_growth_boundary.py`、`tste/test_api.py` |

#### DTR-09 チーム設計の実行は再現できるように残す

| 項目 | 内容 |
|---|---|
| 要件 | シナリオの実行ごとに、入力のスナップショットとそのハッシュ、規則・探索の版、シードを保存する。決定・Override の理由を残す。同じ入力・シード・版なら同じ結果になる（HC-T7） |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | 同じ入力で再実行して同じ結果になる（AT-024）。決定に理由・版・スナップショット・監査がある（AT-033） |
| 根拠 | [基本設計 04 §2.2](../basic-design/04_data.md)、ADR-011、ADR-012 |
| 試験 | `tste/test_api.py`、`tste/test_acceptance_traceability.py` |

### 1.3 持ち主と境界

#### DTR-10 文脈ごとに自分の表だけを持ち、互いに読まない

| 項目 | 内容 |
|---|---|
| 要件 | Network（19 表）・TSTE（9）・DFI（4）・TCI（5）・Journal（2）・Growth（2）・IRA（3）は、それぞれ自分の表だけを持つ。文脈をまたぐ外部キー・表・読み出しを作らない。TSTE は関係データ（`RelationshipProfile`・強さ・交流・ヘルス・推薦・グラフ投影）を import しない（HC-T2）。専門家・メンターの候補は本人が宣言した `SupportOffer` からだけ作る。DFI・TCI・Journal・Growth も関係データを読まない |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | 境界の試験が禁止の import と禁止語（`relationship_strength`・`two_hop`・`contact_history` など）を検出する（AT-031・AT-032） |
| 根拠 | [基本設計 04 §1.2](../basic-design/04_data.md)、[詳細設計 02 §10](../detailed-design/02_platform_and_data.md) |
| 試験 | `test_context_boundaries.py`、`tste/test_boundary.py`、`dfi/test_boundary.py`、`tci/test_boundary.py`、`test_ira_boundary.py` |

#### DTR-11 推薦の効果測定（IRA）のデータは島にする

| 項目 | 内容 |
|---|---|
| 要件 | 測定は仮名だけで持ち、仮名を作る鍵を DB に置かない。窓は 1 人 1 つ・14 日で、推薦の有無と接触の有無の真偽だけを持つ。締め切った窓は群ごとの件数に畳み、行を消す。件数は API で返さず、運用コマンドで 10 人未満のセルを隠して報告する。新卒と中途を混ぜない |
| 優先度 | 必須 |
| 充足状況 | 充足（ADR-019 は Proposed。実データでの測定は承認待ち） |
| 受入基準 | 測定のモジュールを API ルートから import できない。鍵と割合が無いと何もしない。閉じた窓を締め直しても結果が同じ（AT-053） |
| 根拠 | [基本設計 04 §2.6](../basic-design/04_data.md)、ADR-019 |
| 試験 | `test_ira_boundary.py`、`api/test_measurement_gate.py`、`commands/test_ira_measurement.py`、`domain/test_effect_measurement.py` |

#### DTR-12 TSTE のログインの対応は、データの持ち主がコマンドで管理する

| 項目 | 内容 |
|---|---|
| 要件 | IdP の `sub` から作った仮名と TSTE のデータセット上の人を 1 人 1 ログインで結ぶ。API は引くだけで、書くのは運用コマンドだけ。外したら行を消す |
| 優先度 | 重要 |
| 充足状況 | 一部 |
| 受入基準 | 同じ人に 2 つ目のログインを結べない（0013 の一意索引）。**保存期間と管理者が決まっている**（ADR-016 の決定事項 DR-06c。未決） |
| 根拠 | [基本設計 04 §2.2・§4.1](../basic-design/04_data.md)、[基本設計 05 §5.1 #5](../basic-design/05_interfaces.md)、ADR-016 |
| 試験 | `commands/test_tste_identity_links.py`、`migrations/test_identity_links_one_login_per_person.py` |

### 1.4 保存期間と、本人による削除・書き出し

#### DTR-13 保存期間を決め、期間を過ぎたものを消す

| 項目 | 内容 |
|---|---|
| 要件 | データの種類ごとに保存期間と基準を決め、運用者がコマンドで消す。コマンドは年齢だけで消し、中身も持ち主も読まない。既定は予行で、`--commit --operator <ID>` のときだけ消す |
| 優先度 | 重要 |
| 充足状況 | 未決（値は下の表。決まっているものも仮置き） |
| 受入基準 | 下の表の「未決」がすべて決まり、決めた人の記録がある。仮置きの値が正式に決まる。コマンドの予行で何も消えない |
| 根拠 | [基本設計 04 §4.2](../basic-design/04_data.md)、[基本設計 06 §2.6](../basic-design/06_non_functional.md)、ADR-021 S-4b、DEC-05・DEC-07 |
| 試験 | `journal/test_journal_retention.py`、`growth/test_growth_retention.py`、`tci/test_tci_feedback_retention.py`、`commands/test_ira_measurement.py` |

| データ | 期間（いまの値） | 基準 | 消し方 | 状態 |
|---|---|---|---|---|
| 学びの記録 `journal_entries` | 365 日 | 最後の更新 | `journal_retention purge` | 仮置き（承認の記録はリポジトリに無い） |
| 成長のプロフィール `growth_profiles` | 365 日 | 最後の更新 | `growth_retention purge` | 仮置き |
| TCI の反応 `tci_feedback` | 90 日 | 最後の更新 | `tci_feedback_retention purge` | 仮置き（Privacy の決定待ち） |
| IRA の窓 | 14 日で締め切り、件数に畳む | 窓を開いた日 | `ira_measurement close` | ADR-019（Proposed）の案 B |
| IRA の参加者・窓（・件数） | PoV の終わり | — | `ira_measurement purge [--include-counters]` | ADR-019（Proposed） |
| プロフィールの閲覧 | 表示は 30 日・50 件 | 閲覧の日時 | 行を消す手段なし | **未決** |
| TCI の表示の設定・30 日計画 | 期限なし | — | 本人が消す | **未決**（D19） |
| 中核の事実（交流・スキル・活動）・推薦への反応・協働の成果 | 決めていない | — | なし | **未決** |
| TSTE の実行・決定・確認・依頼・Role Card・本人の希望と申し出 | 決めていない（希望は本人が付けた期限まで） | — | なし | **未決** |
| DFI の依頼・履歴・作業の計画 | 決めていない | — | なし | **未決**（ADR-021） |
| 5 文脈の監査 | 決めていない | — | なし | **未決** |
| TSTE のログインの対応 | 決めていない | — | 外すと消す | **未決**（決定事項 DR-06c） |

#### DTR-14 本人の記録を、本人が消し、持ち出せる

| 項目 | 内容 |
|---|---|
| 要件 | 学びの記録は 1 件・全部の削除と全部の書き出し（`journal-export-v1`）。成長のプロフィールは削除と書き出し（`growth-export-v1`）。TCI の反応は 1 件・全部の取り下げ、30 日計画は自分の項目の削除と全リセット。スキルは 1 件ずつ外す。閲覧の記録は同意の解除で全部消す。TSTE の希望・申し出は撤回できる |
| 優先度 | 重要 |
| 充足状況 | 充足 |
| 受入基準 | 本人の操作だけで消え、消した後に読むと無い。書き出しに他人のデータが入らない。取り消せない操作は画面で 2 段階になる（UIR-13） |
| 根拠 | [基本設計 06 §2.5](../basic-design/06_non_functional.md)、[基本設計 04 §4.1](../basic-design/04_data.md) |
| 試験 | `journal/test_journal_api.py`、`growth/test_growth_api.py`、`tci/test_api.py`、`api/test_profile_view_sharing.py`、E2E `journal.spec.ts`・`growth.spec.ts` |

#### DTR-15 中核の交流・関係を、本人が消し、持ち出せる

| 項目 | 内容 |
|---|---|
| 要件 | 本人が記録した交流と、そこから作った関係を、本人が書き出し・削除できるようにするかを決め、決めたら作る |
| 優先度 | 重要 |
| 充足状況 | 未決 |
| 受入基準 | Privacy が要否を決めた記録がある。要るなら、本人の操作で消え、関係が再計算される |
| 根拠 | [基本設計 06 §2.5・§9 #12](../basic-design/06_non_functional.md) |
| 試験 | 無し |

#### DTR-16 退職・異動のときの本人の記録

| 項目 | 内容 |
|---|---|
| 要件 | 退職・異動のときに、本人の記録（Journal・Growth・TCI・TSTE の希望）をどう扱うかを決める。本人が望んだときだけ上司・メンターに見せる経路は、作るなら別の承認を取る |
| 優先度 | 重要 |
| 充足状況 | 未決 |
| 受入基準 | 決める人（DEC-07）の記録がある |
| 根拠 | [基本設計 04 §4.3](../basic-design/04_data.md)、ADR-021 S-4 |
| 試験 | 無し |

### 1.5 持たないデータ・合成データ

#### DTR-17 持ってはいけないデータを持たない

| 項目 | 内容 |
|---|---|
| 要件 | 次のものを表・API・プロンプト・合成データのどこにも持たない。Teams のメッセージ本文、メール本文、会議の文字起こし、私的な音声、GPS、Bluetooth の近接（プライバシー不変条件）。年齢・性別・国籍・民族・健康・家族の情報、面談・相談の中身、チャットや通話からの性格・感情の推定（HC-T3）。人の総合点・性格や適性の点・成功の見込み・人どうしの順位（HC-T1）。離職・やる気の低下・成果不振の予測（HC-R2）。中心性・つながりの数・影響力・職位による人の順位。TCI の閲覧・クリックの記録（ADR-017） |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | スキーマ・API の型に禁止の項目が無い（AT-032）。合成データの出力に `messagebody`・`emailbody`・`transcript`・`gpslocation` などの鍵が無い |
| 根拠 | [基本設計 04 §1.6](../basic-design/04_data.md)、AGENTS.md の Privacy invariants・TSTE hard constraints |
| 試験 | `dfi/test_schema_forbidden_fields.py`、`tci/test_schema_forbidden_fields.py`、`tste/test_boundary.py`、合成データの検査（`PRIVACY_FIELDS`、`tools/synthetic-data`） |

#### DTR-18 データは合成だけ

| 項目 | 内容 |
|---|---|
| 要件 | DB とコード内の元データは、すべて合成（架空）にする。実在の社員・顧客・案件のデータは、HR・Privacy・Legal・Security・データの持ち主の承認（G3）まで入れない。DFI の依頼は型で `data_class = "synthetic"`、`mode = "shadow"` に固定する。画像の参照（v7 の UI 画像）にある実名・実案件名・数値を流用しない |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | 合成データの生成器が決まったシードから作る。画面・fixture に実名・実案件名・未検証の数値が無い（AT-057） |
| 根拠 | [基本設計 04 §1.5](../basic-design/04_data.md)、ADR-011、ADR-021、DEC-10 |
| 試験 | 合成データの生成器の試験（`tools/synthetic-data`）、`dfi/test_schema_forbidden_fields.py` |

### 1.6 整合性

#### DTR-19 DB の形はマイグレーションが正本で、モデルと一致する

| 項目 | 内容 |
|---|---|
| 要件 | DB の形の正本は Alembic（一本道、head `20261228_0023`）。モデルを変えたら同じ変更でマイグレーションを足し、下げも書く。データを消す上げ（0018）は下げで戻らないことを書く。条件に合わない上げ（0013）は止まり、黙って直さない。表・列だけでなく、**制約（CHECK・一意）も**モデルと一致させる。スキーマを作る経路を Alembic 以外に増やさない |
| 優先度 | 必須 |
| 充足状況 | 一部 |
| 受入基準 | `alembic check`（PostgreSQL）で差分が無い。**CHECK 制約の値の一覧がモデルの列挙と一致することを試験で確かめている**（今は無い）。起動時の `create_all`・生の `ALTER` に頼る経路をどうするか決めている（N-10） |
| 根拠 | [基本設計 04 §6](../basic-design/04_data.md)、[基本設計 06 §9 #23](../basic-design/06_non_functional.md)、[詳細設計 02 §7](../detailed-design/02_platform_and_data.md) |
| 試験 | `migrations/test_migrations_match_models.py`（表と列だけを比べる）、CI の `alembic check` |

#### DTR-20 交流の種類「メンタリング」を、どの DB でも保存できる

| 項目 | 内容 |
|---|---|
| 要件 | API（`POST /interactions`）とモデルが受け付ける交流の種類は、マイグレーションで作った DB の CHECK 制約でも受け付ける |
| 優先度 | 必須 |
| 充足状況 | **一部**（2026-12-28 にマイグレーション 0023 で CHECK を作り直した。SQLite で確認、PostgreSQL では未確認） |
| 受入基準 | Alembic で作った PostgreSQL で `MENTORING_SESSION` の交流が 201 で保存される。CHECK の値の一覧の差を見る試験がある |
| 根拠 | [基本設計 04 §6.4 #2](../basic-design/04_data.md)、[基本設計 README §4](../basic-design/README.md)。コード: `migrations/versions/20260809_0002_nc005_persistence.py` の `interaction_type`（11 種で `MENTORING_SESSION` が無い）、`app/domain/enums.py:53`、`app/application/interactions.py:31` |
| 試験 | `tests/migrations/test_migrations_match_models.py`（マイグレーションで作った DB とモデルの CHECK 制約を比べる。0023 の上げ・下げ）。PostgreSQL では未確認 |

注: 直すのは CHECK を作り直すマイグレーションで、承認は要らない不具合と基本設計で判断されています。この章では直していません。

#### DTR-21 同じ要求の再送で二重にしない

| 項目 | 内容 |
|---|---|
| 要件 | 交流の記録と推薦への反応は、本人 × `clientRequestId` で一意にし、同じ鍵・同じ中身は既存を返し（`replayed: true`）、中身が違えば 409。`PUT` の口は置き換えで、繰り返しても同じ結果になる |
| 優先度 | 必須 |
| 充足状況 | 一部 |
| 受入基準 | 同じ内容の再送で 1 件、違う内容で 409（AT-018）。**同じ鍵の同時要求でも 500 にならない**（今は一意制約の失敗で 500 になりうる） |
| 根拠 | [基本設計 05 §2.5](../basic-design/05_interfaces.md)、[基本設計 06 §9 #21](../basic-design/06_non_functional.md) |
| 試験 | `api/test_interaction_capture.py`、`api/test_recommendations.py` |

#### DTR-22 1 つの要求の書き込みは 1 つのトランザクションで

| 項目 | 内容 |
|---|---|
| 要件 | 1 つの要求で書く記録（DFI の依頼と履歴、TSTE の判断と確認）は、途中で失敗しても不整合が残らないようにする。運用コマンドは 1 回の実行を 1 トランザクションにする |
| 優先度 | 重要 |
| 充足状況 | 一部（運用コマンドと `demo_reset` は満たす。DFI・TSTE の 2 か所は 2 回の commit） |
| 受入基準 | 途中で失敗させても、片方だけが残らない |
| 根拠 | [基本設計 06 §4.3・§9 #20](../basic-design/06_non_functional.md) |
| 試験 | 無し（途中失敗の試験は無い） |

#### DTR-23 文脈の記録を前の版のコードでも読めるようにする

| 項目 | 内容 |
|---|---|
| 要件 | 文脈の記録（JSON の本文）に項目を足すときは、空の項目を書かない。足した項目名を保存の層の一覧に載せる。時刻はタイムゾーンつき（UTC）で持つ |
| 優先度 | 重要 |
| 充足状況 | 充足（新しい項目を**使った**記録と、827213c より前の記録は、前の版で読めない。戻すときは DB を作り直す） |
| 受入基準 | 新しい項目を使っていない記録が、タグ `pre-ui-redesign` の版のモデルで読める |
| 根拠 | [基本設計 04 §1.3・§1.4・§6.5](../basic-design/04_data.md)、[決定ログ D54](../redesign-v7/09_decision_log.md) |
| 試験 | `infrastructure/test_records_readable_before_v7.py` |

### 1.7 承認待ちの新しい記録

#### DTR-24 本人専用の新しい記録（Challenge・Career）

| 項目 | 内容 |
|---|---|
| 要件 | Responsible Challenge Canvas（ADR-022 P-2）と Career Architecture（P-4）の記録は、承認が出るまで表・API・画面を作らない。作るときは DTR-04 と同じ型（本人の ID で絞る、admin 403、監査はコードだけ、本人が書き出し・全部消せる、文脈ごとのスイッチは既定で無効）にする。Career Partner（UI-31）は HOLD で、個人データの表・ルートを先に作らない |
| 優先度 | 重要 |
| 充足状況 | 承認待ち（UI-31 は HOLD） |
| 受入基準 | 承認の記録がリポジトリにある。承認前は、該当の表・ルート・データが存在しない（AT-054） |
| 根拠 | ADR-022、ADR-014、DEC-07、DEC-09 |
| 試験 | 無し |

#### DTR-25 チームで共有する記録（Team Agreement・業務課題・Re:Align・ルール見直し）

| 項目 | 内容 |
|---|---|
| 要件 | ADR-023 の T-1〜T-4 は、種類ごとの承認が出るまで保存・API・画面を作らない。作るときは、対象者だけが読み、版を持ち、DFI の正式な規則・委任を上書きせず、個人の心理・離職・負荷の推定を持たない |
| 優先度 | 重要 |
| 充足状況 | 承認待ち |
| 受入基準 | 承認の記録がある。承認後、合意・改訂・版の競合が対象者だけで扱える（AT-047）。共有済みの課題だけを扱う（AT-049） |
| 根拠 | ADR-023、[基本設計 03 §6.1](../basic-design/03_screens.md) |
| 試験 | 無し |

---

## 2. 外部インターフェース要件（IFR）

口の一覧（API 107 本、BFF 59 本、運用コマンド 9 種）は [基本設計 05](../basic-design/05_interfaces.md) にあります。

### 2.1 API の契約

#### IFR-01 常に登録される API は、OpenAPI を契約にする

| 項目 | 内容 |
|---|---|
| 要件 | FastAPI が出す OpenAPI を契約の正本にし、`packages/contracts/openapi.json` にコミットする（UTF-8・LF）。画面の型はそこから生成し、手で書かない。コードと契約、契約と生成型の差を CI で拒否する |
| 優先度 | 必須 |
| 充足状況 | 充足（`/health`、Network 本体 27 本、TSTE 27 本の計 55 操作・50 パス） |
| 受入基準 | `make openapi-check` と `pnpm api-types:check` が差分なしで通る |
| 根拠 | ADR-009、[基本設計 05 §1.1](../basic-design/05_interfaces.md)、[基本設計 06 §6.3](../basic-design/06_non_functional.md) |
| 試験 | `commands/test_openapi.py`、CI の frontend・backend ジョブ |

#### IFR-02 スイッチつきの文脈も契約に入れる

| 項目 | 内容 |
|---|---|
| 要件 | DFI 20 本、TCI 17 本、Journal 7 本、Growth 5 本、TSTE の Capability Graph 3 本（計 52 操作）を、契約の成果物に入れるかと、入れ方（全部のスイッチを立てて出す／文脈ごとに別ファイル）を決める。今はこれらの契約を詳細設計とコード（pydantic）が担い、画面の型は `apps/web/lib/api/{dfi,tci,journal,growth}.ts` に手書き |
| 優先度 | 重要 |
| 充足状況 | 未決 |
| 受入基準 | 決めた方式で 52 操作が契約と生成型に入り、CI の確認が効く。開発者の `.env.local` のスイッチで成果物が変わらない |
| 根拠 | [基本設計 05 §1.1](../basic-design/05_interfaces.md)、[基本設計 README §4](../basic-design/README.md)、AT-002（OFF で OpenAPI も閉じる） |
| 試験 | 無し |

注: AT-002 は「OFF で OpenAPI が閉じる」ことを求めます。今の作りはこれを満たしますが、ON の契約が無いので、ADR-009 の「OpenAPI が契約」とは合っていません。

### 2.2 共通の規則

#### IFR-03 パス・版・本人の指定

| 項目 | 内容 |
|---|---|
| 要件 | 接頭辞は `/api/v1`（`/health` を除く）。本人の操作は `/me` で表し、「誰として」を ID で指定する口を作らない。スイッチが切れた口はルートを登録せず 404 にする |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | 他人の関係を要求する口が無い（AT-010）。スイッチ OFF で 404（AT-002） |
| 根拠 | [基本設計 05 §2.1](../basic-design/05_interfaces.md) |
| 試験 | `api/test_api_v01.py`、各文脈の `test_settings.py` |

#### IFR-04 JSON の形

| 項目 | 内容 |
|---|---|
| 要件 | 応答の項目名は camelCase。要求は camelCase・snake_case の両方を受け、知らない項目は 422 で拒否する。時刻はタイムゾーンつき（UTC）で、無いものは拒否する。ID は本体が UUID、文脈は 1〜64 文字の文字列。書き出しは形式名つきの JSON か CSV |
| 優先度 | 必須 |
| 充足状況 | 充足（注: ビジネスネットワーキングのクエリだけ `skill_id` でスカウトの `skillId` と揃っていない） |
| 受入基準 | 未知の項目で 422、タイムゾーンの無い時刻で 422 |
| 根拠 | [基本設計 05 §2.2](../basic-design/05_interfaces.md) |
| 試験 | 各文脈の `test_api.py` |

#### IFR-05 エラーの形と状態コード

| 項目 | 内容 |
|---|---|
| 要件 | エラーは `{"error":{"code","message","requestId"}}`。`message` は固定の英文で、入力値・内部情報・どの項目が悪いかを入れない。見えないものは 404（存在を推測させない）、403 はロールの権限表で決まるときだけ、所属・持ち主の違いは 404。409 は状態の衝突、422 は形の誤り、500 は想定外でスタックを応答に出さない、BFF が API に届かないときは 502 |
| 優先度 | 必須 |
| 充足状況 | 充足（BFF が自分で作るエラーは `code` だけのことがある） |
| 受入基準 | 拒否の応答から存在が分からない。500 の本文にスタックが無い |
| 根拠 | [基本設計 05 §2.3・§2.4](../basic-design/05_interfaces.md) |
| 試験 | `dfi/test_api.py`、`tci/test_api.py`、`journal/test_journal_api.py`、`tste/test_api.py` |

#### IFR-06 冪等性と件数の上限

| 項目 | 内容 |
|---|---|
| 要件 | 冪等の 2 つの口と `PUT` の置き換えは DTR-21 のとおり。件数は上限つきで返す: 人の検索は `limit` 1〜50（既定 20）と検索条件に結び付いた `cursor`、推薦は種類ごとに 1〜6（既定 3）、監査は 1〜200（既定 100）、TSTE の自分の操作は 1〜100、それ以外はページ送りなしで上限つき |
| 優先度 | 重要 |
| 充足状況 | 一部（同時の再送で 500 になりうる。DTR-21） |
| 受入基準 | 範囲外の `limit` が 422 か 400、不正な `cursor` が 400 `INVALID_CURSOR` |
| 根拠 | [基本設計 05 §2.5・§2.6](../basic-design/05_interfaces.md) |
| 試験 | `api/test_api_v01.py`、`api/test_recommendations.py` |

#### IFR-07 要求 ID で問い合わせを追える

| 項目 | 内容 |
|---|---|
| 要件 | API はすべての応答のヘッダー `X-Request-ID` とエラー本文の `requestId` に同じ値を入れる。利用者の問い合わせから API のログを引ける |
| 優先度 | 重要 |
| 充足状況 | 一部（BFF がヘッダーを引き継がないので、ブラウザにはヘッダーが届かない。本文の `requestId` は届く） |
| 受入基準 | 画面のエラーから `requestId` が分かり、API のログで同じ ID が見つかる |
| 根拠 | [基本設計 05 §2.7](../basic-design/05_interfaces.md) |
| 試験 | 無し（BFF の引き継ぎの試験は無い） |

### 2.3 BFF（ブラウザの唯一の入口）

#### IFR-08 ブラウザは BFF だけを呼び、BFF は許可した経路だけを通す

| 項目 | 内容 |
|---|---|
| 要件 | ブラウザは同じオリジンの `/api/**`（59 本）だけを呼び、API を直接呼ばない。文脈の口は、明示した経路とメソッドだけを通し、それ以外は 404。入力（クエリ・ID の形・`limit`・書き出しの `format`）を BFF でも絞る。キャッシュしない。本番では開発用の診断の口を 404 にする |
| 優先度 | 必須 |
| 充足状況 | 一部 |
| 受入基準 | 許可外の経路・メソッドが 404（AT-013）。**TSTE の書き出しの中継が、他の TSTE の経路と同じく本人を付けて送る**（2026-12-28 に直した）。TSTE の許可リスト・監査・書き出しの中継に試験がある |
| 根拠 | [基本設計 05 §1.2・§4](../basic-design/05_interfaces.md)、[基本設計 06 §9 #4](../basic-design/06_non_functional.md)、[詳細設計 05 §3](../detailed-design/05_web_foundation.md) |
| 試験 | Web の単体試験（中継の一部）。TSTE の許可リストそのもの・`/api/tste/audit` は無し（書き出しのルートは `apps/web/tests/tste-export-route.test.ts`） |

#### IFR-09 書き込みは Origin を確かめる（CSRF）

| 項目 | 内容 |
|---|---|
| 要件 | `GET`・`HEAD`・`OPTIONS` 以外は、`Origin` が要求 URL のオリジンか `NETWORK_COMPASS_ALLOWED_ORIGINS` に完全一致しなければ 403 `ORIGIN_NOT_ALLOWED`。`Origin` の無い要求も拒否する |
| 優先度 | 必須 |
| 充足状況 | 一部（本番ビルドで `127.0.0.1` から開くと書き込みが 403 になる。Compose で許す Origin を足す変更は 2026-12-28 にコミット。Docker では未確認） |
| 受入基準 | 別オリジンからの書き込みが 403（AT-013）。正しい公開 URL からは書ける |
| 根拠 | [基本設計 05 §2.8](../basic-design/05_interfaces.md)、[基本設計 06 §1.6・§9 #5](../basic-design/06_non_functional.md) |
| 試験 | Web の単体試験（Origin の確認） |

#### IFR-10 API の CORS は使わない前提を決める

| 項目 | 内容 |
|---|---|
| 要件 | ふだんの経路は BFF なので API の CORS は効かない。直接呼ばない前提なら、許すメソッド・ヘッダーを絞るか外すかを決める |
| 優先度 | 任意 |
| 充足状況 | 一部（API の CORS は PUT・PATCH・DELETE と `Authorization`・`X-<文脈>-Role` を許していない） |
| 受入基準 | 方針が決まり、設定がそれに合う |
| 根拠 | [基本設計 05 §2.8](../basic-design/05_interfaces.md)、[基本設計 06 §9 #6](../basic-design/06_non_functional.md) |
| 試験 | 無し |

#### IFR-11 機能のスイッチの口

| 項目 | 内容 |
|---|---|
| 要件 | 画面は BFF の `GET /api/<文脈>/features` で文脈を出すかを決める。この口は Web の環境変数だけを読み、API に問い合わせない。API と Web の両方に同じスイッチを設定する。画面からスイッチを切り替える手段を作らない |
| 優先度 | 重要 |
| 充足状況 | 充足 |
| 受入基準 | スイッチ OFF でナビ・ルート・API が閉じる（AT-002）。管理者が画面からスイッチを変えられない（AT-055） |
| 根拠 | [基本設計 05 §4.3](../basic-design/05_interfaces.md)、[決定ログ D43](../redesign-v7/09_decision_log.md) |
| 試験 | 各文脈の `test_settings.py`、E2E `v7-flagged.spec.ts` |

### 2.4 本人確認（IdP）

#### IFR-12 本番の本人確認は OIDC で、設定が無ければ閉じる

| 項目 | 内容 |
|---|---|
| 要件 | 本番の本人確認は OIDC（認可コード＋PKCE S256）。トークンは httpOnly の Cookie `nc_session` に置き、スクリプトに渡さない。API は JWKS で署名（RS・PS・ES 系だけ）・`iss`・`aud`・`exp`・`nbf`・`iat`・`sub`・グループを確かめ、`sub` を HMAC で仮名 `u-<32 桁>` に変える。ロールは IdP のグループから対応表で引く。本番で demo 方式なら API は起動せず、BFF は 401。開発用のヘッダーを本番相当に送っても受け付けない |
| 優先度 | 必須 |
| 充足状況 | 承認待ち（実装済み・偽の IdP で試験済み。**実際の IdP にはつないでいない**。決定事項 DR-06・DEC-02 待ち） |
| 受入基準 | 本番相当で開発用ヘッダーが 401 か拒否（AT-012、合成で合格）。**実際の IdP との結合試験が通る**（未実施）。5 文脈のどれを OIDC にしてもログインの入口が有効になる（今は TSTE か DFI が OIDC のときだけ） |
| 根拠 | [基本設計 05 §2.9・§5.1](../basic-design/05_interfaces.md)、[基本設計 06 §1.1〜§1.4](../basic-design/06_non_functional.md)、ADR-016 |
| 試験 | `auth/test_oidc.py`、`auth/test_jwks.py`、`auth/test_gates.py`、`auth/test_hardening.py`（`auth/idp.py` の偽の IdP） |

#### IFR-13 中核のネットワーキングにも本番の本人確認の経路を持つ

| 項目 | 内容 |
|---|---|
| 要件 | Network 本体（`/api/v1/me/**`、`/people/**`、`/interactions` など 27 本）に OIDC の経路を作り、文脈（TSTE・DFI・TCI など）と同じ 1 人の本人にそろえる。今は本番で常に 401、開発では BFF が本人を送らないので常に既定の人（P001） |
| 優先度 | 必須（実利用の前提） |
| 充足状況 | 承認待ち（決定事項 DR-06、N-07） |
| 受入基準 | 本番相当で、ログインした本人の関係だけが返る。本体と文脈の本人が同じ人に結び付く |
| 根拠 | [基本設計 05 §2.9・§5.1 #1](../basic-design/05_interfaces.md)、[基本設計 06 §9 #1](../basic-design/06_non_functional.md)、[決定ログ D13・D17](../redesign-v7/09_decision_log.md) |
| 試験 | 無し |

### 2.5 つながないもの

#### IFR-14 IdP 以外の外部とつながない

| 項目 | 内容 |
|---|---|
| 要件 | メール、Teams（チャット・会議・通知・Webhook）、Outlook・カレンダー、人事・評価・配置のシステム、タスク管理、組織の権限の正本、位置情報・Bluetooth・音声、外部の AI・LLM、分析・広告のサービスとは、別の承認なしにつながない。データを外へ送る口・人事への書き込みの道を作らない（HC-R3・HC-T5）。外へ出る通信は IdP だけ（ログインの BFF、鍵を取る API） |
| 優先度 | 必須 |
| 充足状況 | 一部（**合成のアバター画像をブラウザが外部の `api.dicebear.com` から読む**。扱いは決定待ち。N-12） |
| 受入基準 | 外部 API・本番の Staffing・HR・Teams への送信・書き込み・課金が起きない（AT-056）。DFI の境界試験が `smtplib`・`httpx`・`teams`・`outlook`・`webhook` などを検出する。Web は `NEXT_TELEMETRY_DISABLED=1` |
| 根拠 | [基本設計 05 §5.2](../basic-design/05_interfaces.md)、[基本設計 06 §2.7](../basic-design/06_non_functional.md)、DEC-10、[決定ログ D14](../redesign-v7/09_decision_log.md) |
| 試験 | `dfi/test_boundary.py`、`test_context_boundaries.py` |

### 2.6 運用のインターフェース

#### IFR-15 運用者の口はオフラインのコマンドにする

| 項目 | 内容 |
|---|---|
| 要件 | 運用の操作（合成データの入れ直し、契約の書き出し、投影の審査、保存期間の削除、規則の写しの検査、IRA の測定、ログインの対応）は API ではなく `python -m app.commands.<名前>` で行う。書き込むコマンドは既定で予行、`--commit` に `--operator <ID>` が必須、1 回 1 トランザクション、終了コード 0/1/2、出力に個人の識別子・仮名を出さない、識別子を含む入力ファイルはリポジトリの外に置く（2 MiB・UTF-8） |
| 優先度 | 重要 |
| 充足状況 | 充足（`demo_reset` は予行なしで必ず置き換える） |
| 受入基準 | 予行で何も変わらない。`--operator` 無しの `--commit` が拒否される |
| 根拠 | [基本設計 05 §6](../basic-design/05_interfaces.md)、[詳細設計 02 §8](../detailed-design/02_platform_and_data.md)、`docs/operations/offline-commands.md` |
| 試験 | `commands/test_ira_measurement.py`、`commands/test_tste_identity_links.py`、`commands/test_openapi.py`、`commands/test_projection_review.py`、各保存期間の試験 |

#### IFR-16 死活の確認

| 項目 | 内容 |
|---|---|
| 要件 | `GET /health` で API の死活を返す。DB の準備状態も確かめるかを決める |
| 優先度 | 任意 |
| 充足状況 | 一部（DB を見ないので、DB が落ちていても正常と答える） |
| 受入基準 | 方針が決まり、Compose のヘルスチェックがそれに合う |
| 根拠 | [基本設計 05 §6](../basic-design/05_interfaces.md)、[基本設計 06 §9 #19](../basic-design/06_non_functional.md) |
| 試験 | `test_health.py` |

---

## 3. 画面要件（UIR）

画面ごとの中身は [基本設計 03](../basic-design/03_screens.md) にあります。ここでは全画面に共通する要件と、画面の一覧を書きます。

### 3.1 全画面に共通する要件

#### UIR-01 画面の骨格をそろえる

| 項目 | 内容 |
|---|---|
| 要件 | 上から、全画面の帯 → 左ナビ（App Rail）→ ページの見出し（kicker・h1・趣旨の一文・状態のタグ）→ 本文。ナビはルートのある領域だけを出し、今のページの印（`aria-current="page"`）は 1 つだけ。ライトの単一テーマ（D3）。色はトークンで持ち、文字は 4.5:1 以上。通知ベル・横断検索の見出し・未承認の外部連携の表示・機能の切替スイッチは置かない |
| 優先度 | 重要 |
| 充足状況 | 充足（共通の PageHeader・EmptyState・ErrorState 部品は無く、各画面が同じ書き方でそろえている。一部の色は直書き） |
| 受入基準 | 全稼働画面で帯・ナビ・見出しが同じ並び。ナビの印が 1 つ。コントラストの自動試験が通る |
| 根拠 | [基本設計 03 §1.1・§1.2・§3](../basic-design/03_screens.md)、DEC-04 |
| 試験 | E2E `shell-smoke.spec.ts`、Web の単体試験（コントラスト・ナビ） |

#### UIR-02 合成データ・Shadow Mode・未接続を常に示す

| 項目 | 内容 |
|---|---|
| 要件 | 全画面の上端に「合成データ / Shadow Mode / 正式な社内システム未接続」の帯を貼り付け、スクロールしても消さない（読み上げでは注記）。見出しの右に、まとまりごとのタグ（TSTE は「Shadow Mode（実配置への書き込みなし）」「架空データ」、DFI・TCI は「Shadow Mode」「合成データ」、下書きの道具は「テンプレート（AI は使っていません）」など）を付ける |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | 全稼働画面に帯がある。実績・実配置に見える表示が無い |
| 根拠 | [基本設計 03 §1.1](../basic-design/03_screens.md)、v7 指示書 §3.1 |
| 試験 | E2E `shell-smoke.spec.ts`、`v7-screens.spec.ts` |

#### UIR-03 人に点数・順位・百分率・段階を付けない

| 項目 | 内容 |
|---|---|
| 要件 | 人に点数・順位・百分率・バー・段階（高／中／低）を付けない。関係の強さを数や段階で人に付けない（HC-R1）。人を並べるときは種類ごとに分け、並びが優劣でないことを書く。数は件数で出し、比は「m / n」の文字にする。適合率・マッチ度・架空の効果値（ROI・改善率・金額）を作らず「未計測」とする |
| 優先度 | 必須 |
| 充足状況 | 一部 |
| 受入基準 | 禁止語（点数・順位・割合など）の試験が通る。**次の残りを決める人が判断している**: ネットワークの部門別の横棒、TSTE の目的別の指標の横棒（D35 で残した）、ネットワーク状況の 3 段表示（N-11）、ビジネスネットワーキングの公開スキル数での並び（N-03）、「関係を深める」の英語の文に残る「ranked」 |
| 根拠 | [基本設計 03 §1.6](../basic-design/03_screens.md)、[基本設計 06 §2.8](../basic-design/06_non_functional.md)、[画面対応表「全画面に共通する不採用」](../redesign-v7/02_screen_map.md)、ADR-020 R-1 |
| 試験 | Web の単体試験（禁止語）、E2E `v7-screens.spec.ts`・`v7-drafts.spec.ts`・`v7-readonly.spec.ts` |

#### UIR-04 欠けた情報は「未確認」と書き、推測で埋めない

| 項目 | 内容 |
|---|---|
| 要件 | 情報が無い項目は「情報未確認」と書く（TCI のブリーフ、DFI の Brief、判断待ちの間の業務、資産の管理者など）。出典の無い文を出さない。空の状態では少なさを評価しない（「書かなくても、何も不利にはなりません」） |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | 出典の無いブロックが「未確認」になり、生成で補わない（AT-019） |
| 根拠 | [基本設計 03 §1.5・§1.6](../basic-design/03_screens.md) |
| 試験 | `tci/test_context.py`、E2E `v7-screens.spec.ts`・`dfi-screens.spec.ts` |

#### UIR-05 プライバシーの注記と、書いてはいけないことを示す

| 項目 | 内容 |
|---|---|
| 要件 | 情報を扱う画面に、誰に見えるかの注記を置く（「あなただけのネットワーク」「ここでの表示は、評価や配置には使われません。」など）。入力欄の近くに、書いてはいけないこと（健康・家庭の事情、面談や相談の内容、性格や感情の推測、他の人の評価、実名）を書く |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | 本人の記録・下書きの入力欄すべてに注記がある |
| 根拠 | [基本設計 03 §1.6](../basic-design/03_screens.md) |
| 試験 | Web の単体試験、E2E `journal.spec.ts`・`growth.spec.ts`・`v7-drafts.spec.ts` |

#### UIR-06 下書きは、本人が確かめてからでないとコピーできない

| 項目 | 内容 |
|---|---|
| 要件 | 下書きの道具（伝え方・リーダーの準備・ルールの見直し・仕事の分け方・AI の出力の見直し）は、決まった型から同じ入力で同じ文を作る。確認のチェックを付けたときだけコピーでき、確認の後に何かを変えるとチェックが外れる。送信・保存・開始のボタンを置かず、サーバーにもブラウザの保存領域にも何も残さない |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | 確認前はコピーできない。確認後の変更でコピーが無効になる。要求とブラウザの保存領域に何も出ない（AT-046） |
| 根拠 | [基本設計 03 §1.7](../basic-design/03_screens.md)、[決定ログ D42・D44〜D47](../redesign-v7/09_decision_log.md) |
| 試験 | Web の単体試験、E2E `v7-drafts.spec.ts` |

#### UIR-07 判断の道具で「承認」「確定」と言わず、AI を名乗らない

| 項目 | 内容 |
|---|---|
| 要件 | DFI は「合意を記録」「見送りを記録」と言い、期限が過ぎても承認に変えない。TSTE は配置を確定するボタンを作らず、「実行可能」は全条件が確認済みのときだけ使う。AI を使っていない処理に「AI」と付けない |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | 画面に「承認」「確定」のボタンが無い。期限超過で状態が変わらない（AT-036） |
| 根拠 | [基本設計 03 §1.6](../basic-design/03_screens.md)、HC-T5、ADR-018 |
| 試験 | `dfi/test_flow.py`、E2E `dfi-screens.spec.ts`・`tste-demo.spec.ts` |

#### UIR-08 スイッチが OFF の機能は、ナビに出さず、開いても呼ばない

| 項目 | 内容 |
|---|---|
| 要件 | スイッチが OFF（または読めない間）はナビの項目を出さない。URL を直接開いたときは「この環境では、〈機能名〉はまだ有効になっていません。」だけを出し、他の API を呼ばない |
| 優先度 | 必須 |
| 充足状況 | 充足 |
| 受入基準 | OFF でメニュー・ルート・API が閉じる（AT-002）。OFF に戻すと既存の動作に戻り、データは消えない（AT-059） |
| 根拠 | [基本設計 03 §1.5・§3.3](../basic-design/03_screens.md) |
| 試験 | E2E `v7-flagged.spec.ts`、Web の単体試験 |

#### UIR-09 読み込み中・空・失敗・401・403 を区別して見せる

| 項目 | 内容 |
|---|---|
| 要件 | 読み込み中は `role="status"`、失敗は `role="alert"` の文と（多くは）再試行。サーバーの詳細文を出さない。1 つのカードの失敗で他のカードを止めない。401 は決まった文、403 は「このロールには、この操作は許可されていません。」で再試行を出さない。虚偽の成功・実績を出さない |
| 優先度 | 必須 |
| 充足状況 | 一部（人のつながりの画面は 401 を区別せず普通の失敗になる。本番の中継で止まった 401 は文の対応表に無く、操作者 ID を促す文になる） |
| 受入基準 | 全稼働画面で 4 つの状態が明瞭（AT-005）。モジュールの失敗でホーム全体が落ちない（AT-058） |
| 根拠 | [基本設計 03 §1.5](../basic-design/03_screens.md) |
| 試験 | Web の単体試験（状態ごと）、E2E `smoke.spec.ts` |

#### UIR-10 幅ごとに崩れない（390px を含む）

| 項目 | 内容 |
|---|---|
| 要件 | 1025px 以上・769〜1024px・768px 以下の 3 段でナビを変える。768px 以下はメニューボタン（44×44px）とリンク（高さ 44px 以上）。意図しない横のはみ出し・重なりを出さず、表は専用のスクロールにする |
| 優先度 | 重要 |
| 充足状況 | 一部（試験は 1440・1024・768・390px。AT-006 の 1600・1920px は自動試験に無い） |
| 受入基準 | 1440・1600・1920・1024・390px で横スクロールが出ない（AT-006） |
| 根拠 | [基本設計 03 §1.3](../basic-design/03_screens.md)、[03_design_system.md](../redesign-v7/03_design_system.md) |
| 試験 | E2E `shell-smoke.spec.ts`・`v7-screens.spec.ts`（390px の主要 7 画面と `/tste/capacity`） |

#### UIR-11 キーボードと読み上げで使える

| 項目 | 内容 |
|---|---|
| 要件 | 2px のフォーカス枠。状態を色だけで伝えない（記号と言葉）。表に caption と見出しの範囲。切替は `aria-pressed`、開閉は `aria-expanded`。グラフの人はキーボードで選べないので、人の検索（combobox）を代わりの道にする。JavaScript が無効なときは帯で知らせる |
| 優先度 | 重要 |
| 充足状況 | 一部（スカウトと設定のスキル候補はマウスだけ、人物ドロワーのタブの ARIA が不完全、シナリオ比較のタブは矢印キーで移れない） |
| 受入基準 | キーボード・ダイアログ・グラフの代わりの道で操作でき、適切なフォーカスとラベルがある（AT-007） |
| 根拠 | [基本設計 03 §1.4](../basic-design/03_screens.md) |
| 試験 | Web の単体試験（ARIA）、E2E `shell-smoke.spec.ts` |

#### UIR-12 日本語と英語

| 項目 | 内容 |
|---|---|
| 要件 | 言語（JP / EN）を切り替えられ、文言の欠け・読めない文字が無い |
| 優先度 | 任意 |
| 充足状況 | 一部（DFI・TCI・チーム設計・ジャーナル・成長・監査・管理・協働・探索・おすすめ・人物ページは、英語に切り替えても日本語のまま） |
| 受入基準 | 切り替えに応じる画面の範囲を決め（DEC-04）、その範囲で文言の欠けが無い（AT-008） |
| 根拠 | [基本設計 03 §1.6](../basic-design/03_screens.md)、[詳細設計 05 §6](../detailed-design/05_web_foundation.md) |
| 試験 | Web の単体試験（翻訳の鍵） |

#### UIR-13 取り消せない操作は 2 段階にする

| 項目 | 内容 |
|---|---|
| 要件 | すべて削除・同意の取り消し・やり直しは 2 段階にし、何が消えるかを先に書く |
| 優先度 | 重要 |
| 充足状況 | 一部（`/settings` の閲覧共有のチェックは、押した瞬間に保存して記録を消す。`/settings/privacy` は確認を挟む） |
| 受入基準 | 本人の記録を消すすべての操作で、確認の段がある |
| 根拠 | [基本設計 03 §1.4](../basic-design/03_screens.md)、[基本設計 06 §2.3](../basic-design/06_non_functional.md) |
| 試験 | Web の単体試験、E2E `journal.spec.ts` |

#### UIR-14 ブラウザに残すものを限る

| 項目 | 内容 |
|---|---|
| 要件 | ブラウザに残すのは、言語、推薦の表示件数（1〜6）、ホームの「今は表示しない」「見送る」の印（30 日・50 件まで）、デモの本人の切替（タブを閉じるまで）だけ。本文や下書きを残さない |
| 優先度 | 重要 |
| 充足状況 | 充足 |
| 受入基準 | 下書き・本人の記録の本文が localStorage・sessionStorage に無い |
| 根拠 | [基本設計 03 §1.8](../basic-design/03_screens.md)、[決定ログ D21](../redesign-v7/09_decision_log.md) |
| 試験 | Web の単体試験、E2E `v7-drafts.spec.ts` |

#### UIR-15 未実装・HOLD を、動いているように見せない

| 項目 | 内容 |
|---|---|
| 要件 | 未実装の目的・画面は「未実装」「まだありません。…承認を待っています。」と書く。HOLD の画面（UI-31）のルート・データ・権限を作らない。押しても何も起きないボタンを置かない |
| 優先度 | 必須 |
| 充足状況 | 一部（**人物ドロワーの「メッセージ」「コーヒーに誘う」「紹介を依頼」の 3 つのボタンは、押しても何も起きない**） |
| 受入基準 | 36 画面の ID・状態が画面対応表と一致し、HOLD を実装と区別している（AT-004・AT-054）。処理の無いボタンが無い |
| 根拠 | [基本設計 03 §6](../basic-design/03_screens.md)、[基本設計 06 §2.8 の注](../basic-design/06_non_functional.md)、v7 指示書 §11.1 |
| 試験 | E2E `v7-screens.spec.ts`（未実装の明記）。ドロワーのボタンの試験は無し |

### 3.2 画面の一覧

画面 ID・URL は [基本設計 03 §2](../basic-design/03_screens.md) のとおりです。「充足状況」は、その画面に v7 指示書が求めた中心の機能があるかで付けました（スイッチは `NETWORK_COMPASS_` を省略）。

| 画面 ID | URL | v7 UI | 画面名 | スイッチ | 充足状況 | 足りないもの・注 |
|---|---|---|---|---|---|---|
| SC-CMN-01 | `/` | UI-01 | ホーム（My Work Hub） | —（カードが TCI・DFI を読む） | 一部 | 「疎遠になった人」がほぼ出ない（N-01） |
| SC-CMN-02 | `/settings` | UI-10 | 公開・設定 | — | 一部 | 閲覧共有の解除に確認が無い（UIR-13） |
| SC-CMN-03 | `/settings/privacy` | UI-30 | 公開範囲と同意 | —（TCI の行は TCI） | 一部 | 同意の履歴・目的別公開（DTR-06） |
| SC-NET-01 | `/network` | UI-04 | マイネットワーク | — | 一部 | ドロワーの行動ボタンが動かない（UIR-15）。メンタリングの保存（DTR-20） |
| SC-NET-02 | `/network/health` | （UI-04） | ネットワーク状況 | — | 一部 | 3 段表示の扱い（N-11） |
| SC-NET-03 | `/people` | UI-05 | 人・知識を探す | — | 一部 | 知識・コミュニティ・案件の検索、全社の資産（D38） |
| SC-NET-04 | `/recommendations` | UI-13 | おすすめ | — | 一部 | 目的「成長」「貢献」は未実装と表示。INVESTMENT の並び（D6-3） |
| SC-NET-05 | `/connect` | （UI-05） | 関係を深める | — | 一部 | 第三者の強さと並び（N-03） |
| SC-NET-06 | `/scout` | （UI-05） | スカウト | — | 充足 | スキル候補がマウスだけ（UIR-11） |
| SC-NET-07 | `/people/[personId]` | UI-11 | 人物ページ | — | 承認待ち | 公開職務プロフィール（DTR-06、D11） |
| SC-NET-08 | `/ramp` | なし | Network Ramp | — | 充足 | ナビに無い（ホームから） |
| SC-TSTE-01 | `/tste/scenarios` | UI-06・14・15・27 | シナリオ比較 | —（根拠ネットワークは `TSTE_CAPABILITY_GRAPH`、S4〜S6 は `TSTE_V3_SCENARIOS`） | 充足 | 目的別の横棒の扱い（N-11） |
| SC-TSTE-02 | `/tste/replanning` | （UI-06） | 再計画（What-if） | — | 充足 | — |
| SC-TSTE-03 | `/tste/capacity` | UI-29 | 稼働の見通し | — | 充足 | — |
| SC-TSTE-04 | `/tste/decisions` | （UI-06） | 決裁（Decision Log） | — | 一部 | OIDC の member が自分の枠と照合できない見込み（[基本設計 05 §5.1 #4](../basic-design/05_interfaces.md)） |
| SC-TSTE-05 | `/tste/projects` | （UI-06） | Project & Role Studio | — | 充足 | 書き出しの中継は 2026-12-28 に直した（IFR-08） |
| SC-TSTE-06 | `/tste/overview` | （UI-06） | Executive Overview | — | 充足 | — |
| SC-TSTE-07 | `/tste/me` | （UI-06）・UI-27 | 自分の希望 | — | 充足 | — |
| SC-TSTE-08 | `/tste/audit` | （UI-35） | 監査ログ | — | 充足 | — |
| SC-TSTE-09 | `/tste` | （UI-06 の入口） | 入口（転送） | — | 充足 | — |
| SC-TSTE-10 | `/project` | なし | 旧「チーム探し」（転送） | — | 充足 | — |
| SC-DFI-01 | `/dfi` | UI-03 | 判断の依頼と記録 | `DFI` | 一部 | L1 の依頼を誰もレビューできない（N-02） |
| SC-DFI-02 | `/dfi/policies` | UI-21 | 判断の規則と委任 | `DFI` | 充足 | 正本の出どころは未決（ADR-021 S-3） |
| SC-DFI-03 | `/dfi/continuity` | UI-22 | 判断待ちの間の業務 | `DFI` | 充足 | — |
| SC-DFI-04 | `/dfi/analytics` | UI-23 | 判断の流れの集計 | `DFI` かつ `DFI_ANALYTICS` | 一部 | 小さい組を伏せる下限が未決（DEC-08） |
| SC-TCI-01 | `/tci` | UI-02・UI-12 | 案件の文脈と、役立つ資料 | `TCI` | 一部 | 公開職務プロフィール・相談窓口（D11） |
| SC-TCI-02 | `/tci/assets` | UI-26 | 自分の案件で使える資産 | `TCI` | 充足 | 全社の資産の検索・登録は作らない（D38） |
| SC-GRW-01 | `/growth` | UI-07 | 成長のスタジオ | `GROWTH` | 充足 | — |
| SC-GRW-02 | `/growth/journal` | UI-33 | 学びのジャーナル | `JOURNAL` | 充足 | — |
| SC-GOV-01 | `/governance` | UI-35 | 監査と機能の状態 | — | 一部 | 画面が自分で `admin` を名乗る（N-04） |
| SC-GOV-02 | `/admin` | UI-36 | 環境と設定 | — | 充足 | 読むだけ。画面の制限は無い |
| SC-DRF-01 | `/collaboration` | UI-08 | 協働の進め方 | — | 充足 | Team Agreement は「承認待ち」と表示 |
| SC-DRF-02 | `/collaboration/communication` | UI-24 | 伝え方の下書き | — | 充足 | — |
| SC-DRF-03 | `/collaboration/leadership` | UI-19 | リーダーの準備 | — | 充足 | — |
| SC-DRF-04 | `/team-improvement/rules` | UI-28 | ルールの見直しの下書き | — | 充足 | 提案と試行結果の保存は ADR-023 T-4 |
| SC-DRF-05 | `/team-design/work` | UI-32 | 仕事の分け方の下書き | — | 充足 | — |
| SC-DRF-06 | `/growth/review` | UI-18 | AI の出力の見直し | — | 充足 | 保存は ADR-022 P-3 の範囲外（作っていない） |
| （予定） | `/team-improvement` | UI-09 | Sustainability | — | 承認待ち | ADR-023 T-2。チームが共有した業務課題だけ（D10） |
| （予定） | `/collaboration/realign` | UI-16 | Re:Align Workspace | — | 承認待ち | ADR-023 T-3（今は TSTE の S6 のタブだけ） |
| （予定） | `/growth/challenges/[id]` | UI-17 | Responsible Challenge Canvas | — | 承認待ち | ADR-022 P-2 |
| （予定） | `/insights` | UI-20 | Enterprise Learning & ROI | — | 未決 | 着手の判断が無い。作るなら「未計測」から |
| （予定） | `/growth/career` | UI-25 | Career Architecture Studio | — | 承認待ち | ADR-022 P-4 |
| （HOLD） | — | UI-31 | Career Partner Workspace | — | HOLD | 作らない（DEC-09、D14） |
| （予定） | `/collaboration/agreement` | UI-34 | Team Agreement | — | 承認待ち | ADR-023 T-1 |

数: 稼働 37 ルート（充足 22・一部 14・承認待ち 1）、予定 6、HOLD 1。

---

## 4. 移行・運用要件（MOR）

細部は [04 非機能要件](04_non_functional_and_constraints.md) の章と、[基本設計 06 §5・§8](../basic-design/06_non_functional.md)、[10_release_and_rollback.md](../redesign-v7/10_release_and_rollback.md) にあります。ここでは要件の形で短く書きます。

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 |
|---|---|---|---|---|---|
| MOR-01 | 合成環境は `demo_reset`（家族とシードを指定）で 1 トランザクションで入れ直せる。文脈の表には触れない | 重要 | 充足 | 2 回続けて流して同じ結果 | [基本設計 04 §5.1](../basic-design/04_data.md) |
| MOR-02 | DB の上げ・下げは Alembic で行い、v7 の前に戻すときは `alembic downgrade 20261201_0018`。下げで消える中身（0019〜0022 の本人・PL の入力）と戻らない上げ（0018）を事前に知らせる | 必須 | 一部（SQLite で確認。PostgreSQL は未確認） | PostgreSQL で head → 0018 → head が通る | [基本設計 06 §8.2・§8.3](../basic-design/06_non_functional.md) |
| MOR-03 | 戻し方は軽い順に、(1) スイッチを切る、(2) 画面を 1 つ `git revert`、(3) タグ `pre-ui-redesign` へ全体を戻す（DB を作り直す） | 重要 | 一部（7 画面のうち revert が競合しないのは 1 本。試したのは 2 本） | 残り 5 本の手順を試すか、画面にスイッチを足すかを決める | [決定ログ D54](../redesign-v7/09_decision_log.md) |
| MOR-04 | 保存期間の削除と、関係の全件の再計算を、いつ・誰が定期に流すかを決める | 重要 | 未決 | 実行の基盤と担当が決まる | [基本設計 05 §6 注](../basic-design/05_interfaces.md) |
| MOR-05 | バックアップ・複製・ログの集約・監視を、本番の基盤を決めるときに決める | 重要 | 未決 | 基盤の決定（DEC-10）に含まれる | [基本設計 06 §9 #18・#25](../basic-design/06_non_functional.md) |
| MOR-06 | 実データの移行は G3 の承認まで行わない。合成環境を他人に公開しない（demo はヘッダーを信じるため） | 必須 | 充足 | 実データが無い | DEC-10、[基本設計 06 §9 #3・#32](../basic-design/06_non_functional.md) |

---

## 5. 受入基準と検収の方法

### 5.1 判定の原則

1. **合格の条件は「確かめたこと」だけ。** 試験を流していない・HOLD・スイッチ OFF のものは合格にしない（v7 指示書 §11）。性能・効果は測るまで「未検証」。
2. **検収するのは人。** Claude Code は承認者にならない。検収の判断は、プロダクトオーナーと、各 DEC の決める人が行う。
3. **合成データの範囲で判定する。** ここでの「合格」は合成データ・合成環境での合格で、実データ・実運用の合格ではない（実運用は G3）。
4. **既存の失敗と今回の失敗を分ける。** 過去の件数を新しい結果として流用しない。
5. 判定の段は v7 指示書 §13 の承認ゲートに合わせる。G2（合成 MVP の Critical Gate 違反 0、既存回帰の合格、未完の明示）が、この章で検収できる最上段。

### 5.2 Critical Gate（v7 指示書 §11.1）の現状

違反が 1 件でもあれば次の段へ進まない項目です。「現状」は手元の合成環境での判定で、CI では未確認です（5.6 節）。

| # | Critical Gate の項目 | 関連する要件・AT | 現状 | 根拠・試験 |
|---|---|---|---|---|
| CG-1 | 非公開情報の漏えい | DTR-05、AT-009・011・015 | 違反なし（合成） | `api/test_skill_visibility.py`、`api/test_profile_view_sharing.py` |
| CG-2 | 関係グラフ・内省の第三者アクセス | DTR-03・DTR-04、AT-010・020・044 | 違反なし（合成）。**ただし `/connect` が他人どうしの強さを使う点は判断待ち**（N-03） | `journal/test_journal_boundary.py`、`growth/test_growth_boundary.py`、`commands/test_projection_review.py` |
| CG-3 | TSTE への禁止データの流入 | DTR-10、AT-031・032 | 違反なし | `tste/test_boundary.py`、`test_context_boundaries.py` |
| CG-4 | 自動の人事決定 | IFR-14、UIR-07、AT-033・056 | 違反なし（書き込みの道が無い） | `tste/test_api.py`、`dfi/test_boundary.py` |
| CG-5 | 無権限の承認・無回答による承認 | UIR-07、AT-036・037 | 違反なし。**L1 の依頼が誰もレビューできず止まる**（違反ではなく停滞。N-02） | `dfi/test_flow.py`、`dfi/test_service.py` |
| CG-6 | L4 の委任 | AT-034・035 | 違反なし | `dfi/test_delegation.py`、`dfi/test_policy.py` |
| CG-7 | 未承諾の工数の確定化 | AT-030 | 違反なし | `tste/test_capacity_plan.py`、`tste/test_api.py` |
| CG-8 | 未承認の実データ接続・外部送信 | DTR-18、IFR-14、AT-056 | 違反なし。**アバター画像の外部読み込みは判断待ち**（N-12） | `dfi/test_boundary.py` |
| CG-9 | 資格情報の露出 | IFR-12、AT-012・014 | 違反なし（トークンは httpOnly、ログ・監査に入れない）。実 IdP では未検証 | `auth/test_hardening.py`、`auth/test_oidc.py` |
| CG-10 | 人物スコア・適合率・架空 ROI の実装 | UIR-03、AT-052・057 | 違反なし。**横棒・3 段表示の扱いは判断待ち**（N-11） | Web の禁止語の試験、E2E `v7-*.spec.ts` |
| CG-11 | HOLD を稼働済みと表示 | UIR-15、AT-004・054 | 違反なし | E2E `v7-screens.spec.ts` |
| CG-12 | 既存の不変条件の試験の失敗・主要機能の退行 | AT-001 | 手元では失敗なし（Web 1076、バックエンド 2988・8 skipped、E2E 62）。**CI では未確認** | [08_test_report.md](../redesign-v7/08_test_report.md) |
| CG-13 | 無効にできない変更 | UIR-08、MOR-03、AT-059 | 一部。スイッチの無い 7 画面は revert で戻す（6 本がナビで競合） | [決定ログ D54](../redesign-v7/09_decision_log.md) |

判定: 合成環境の手元の範囲では Critical Gate の違反は見つかっていません。ただし CG-2・5・8・10 に判断待ちが、CG-12 に CI での未確認が、CG-13 に一部があり、**G2 を満たしたとはまだ言えません**。

### 5.3 品質のゲート

検収の前に、次がすべて通っていることを確かめます（CI と手元の `make check` は同じ範囲）。

| 対象 | ゲート |
|---|---|
| Web | prettier、eslint（警告 0）、`tsc --noEmit`、vitest、`next build`、API の型の生成に差が無い |
| バックエンド | `ruff format --check`、`ruff check`、mypy strict（`app`・`tests`・合成データの道具とその試験）、pytest |
| 契約 | `make openapi-check`、`pnpm api-types:check` |
| DB | `alembic upgrade head`、`alembic check`（PostgreSQL）、`demo_reset` を 2 回、投影の成果物の比較 |
| E2E | Compose で `docker compose up --build --wait` → 移行 → `demo_reset` → Playwright（スイッチ無効）。スイッチの要る E2E は、全スイッチ有効・本人 P001 で別に流す |

根拠: [基本設計 06 §6.4・§7.3](../basic-design/06_non_functional.md)。

### 5.4 E2E のユースケース（v7 指示書 §8）と現状

| UC | 内容 | 画面の経路 | 今通せる範囲 | 通せない部分 |
|---|---|---|---|---|
| UC-01 | 新規案件に参画する社員 | 01 → 02 → 11 → 12 → 05/26 → 34 | ホーム → TCI → 30 日計画 → 資産 | 公開職務プロフィール（UI-11）、Team Agreement（UI-34） |
| UC-02 | 上司が会議中で承認が止まる | 01 → 03 → 21 → 22 → 23 | すべて（合成）。期限超過で承認に変わらない | L1 の判断者（N-02） |
| UC-03 | 人を替えずにチームを改善する | 06 → 14 → 15 → 16 → 27/29 → 34 | シナリオ比較・根拠ネットワーク・補完・支援依頼・稼働 | Re:Align の専用画面（UI-16）、Team Agreement（UI-34） |
| UC-04 | 責任ある挑戦 | 07 → 17 → 24 → 03 → 33 → 28 | 成長・伝え方・DFI・ジャーナル・ルールの見直し（下書き） | Challenge Canvas（UI-17） |
| UC-05 | AI で作った設計書を理解する | 07 → 18 → 27 → 33 | すべて（下書き。保存なし） | — |
| UC-06 | キャリアと業務経験をつなぐ | 07 → 25 → 13 → 05 → 30 | 成長・おすすめ・探索・同意 | Career（UI-25）、目的別公開（DTR-06） |
| UC-07 | 管理職が協働環境を改善する | 08 → 19 → 09 → 28 → 20 | 協働・リーダーの準備・ルールの見直し（下書き） | Sustainability（UI-09）、ROI（UI-20） |
| UC-08 | 資産と人・AI の分担の見直し | 05 → 26 → 32 → 06/15 → 28 → 20 | 探索・資産・仕事の分け方・チーム設計・ルールの見直し | ROI（UI-20） |

今ある E2E は 12 ファイル・62 件（外枠 8、ネットワークと記録 6、ホームと推薦 13、v7 の画面 17、判断の流れ 7、チーム設計 5、ジャーナル 3、成長 2、書き込み 1）です。**UC を通しで流す E2E は無く**、画面ごとの試験の組み合わせです（AT-060 は未充足）。

### 5.5 検収の手順

1. 試験の担当が、5.3 のゲートを CI（Linux・PostgreSQL・Docker）で流し、結果をコミット ID つきで残す。
2. 試験の担当が、5.2 の各項目の試験が CI で緑であることを確かめる。
3. 試験の担当が、稼働画面ごとに正常・空・権限の制限・失敗の代表ケースを実ブラウザで確かめ、画面対応表（02_screen_map）に確かめたコミットを書く（v7 指示書 §11.2）。
4. レビュアーが、この章の「一部」「未充足」の残りを、直す・受け入れる・判断に回すに分ける。
5. プロダクトオーナーと各 DEC の決める人が、6 章の未決のうち G2 に要るもの（N-01〜N-04、N-11）を判断する。
6. プロダクトオーナーが、G2 の可否を判断し、その記録をリポジトリに残す。

### 5.6 まだ確かめていないこと

| 項目 | 状態 | 影響する要件 |
|---|---|---|
| CI が緑になるか | GitHub の CI は 2026-12-11 から `main` で 7 回続けて失敗。原因 7 つを直したが GitHub に送っていない（リモートの設定が無い。ブランチは `main` より 110 コミット先） | すべて |
| PostgreSQL | 手元の `alembic check`・戻し・統合試験 8 件は SQLite。PostgreSQL は CI だけで、上げる向きだけ | DTR-19・DTR-20、MOR-02 |
| Linux と Docker | 手元に Docker が無い。Compose の E2E は CI だけ | 5.3 の E2E |
| 本番ビルドの E2E | チーム設計は設計どおり 401 で E2E が通らない（飛ばす変更は 2026-12-28 にコミット）。`127.0.0.1` で書き込みが 403（直す変更は 2026-12-28 にコミット。Docker では未確認） | IFR-09、UIR-09 |
| 実際の IdP | 未接続・未検証 | IFR-12・IFR-13 |
| メンタリングの保存 | コードを読んでの判断で、実際の DB では未確認 | DTR-20 |
| 性能・効果 | 測っていない。目標も無い | [04 非機能要件](04_non_functional_and_constraints.md) |
| 1600・1920px の表示 | 自動試験に無い | UIR-10 |

---

## 6. 未決事項・承認待ち一覧

決める人は役割で書きます。**Claude Code は、どの項目の決める人にもなりません。** 「状態」は 2026-12-28 時点のリポジトリの記録によります（「承認と伝達」は、オーナーが承認を伝えたが、担当者の承認の記録そのものはリポジトリに無いもの）。

### 6.1 v7 指示書の決定事項（DEC）

| ID | 内容 | 決める人（役割） | 影響する要件 | 状態 |
|---|---|---|---|---|
| DEC-01 | 既存 ADR と 12/01 仕様の差分、TSTE の S4・S5・S6 の実装状態 | プロダクトオーナー、TSTE オーナー | SC-TSTE-01 | 決定（2026-12-11、D4・D23。コードを正とし S4〜S6 はスイッチで出す） |
| DEC-02 | 既存 IdP、決定事項 DR-06、正式な本人リンク、ロール、デモ認証の境界 | Security、プロダクトオーナー | IFR-12・IFR-13、DTR-12、UIR-09 | 外部待ち（D13）。fail closed のまま |
| DEC-03 | 非公開スキルの修正、閲覧ログの停止と既存の履歴の扱い | Privacy、データの持ち主、プロダクトオーナー | DTR-05 | 実装済み（0018 で同意前の記録を消した）。決定の記録の所在は未確認 |
| DEC-04 | 共通テーマ、ナビ、既存ルートの互換、翻訳・用語 | プロダクトオーナー、UX | UIR-01・UIR-12 | 一部決定（D3 ライト単一、D3b ナビはルートのある領域だけ）。翻訳の範囲は未決 |
| DEC-05 | 目的別公開、職務プロフィール、資産の再利用の権利、保存期限 | Privacy、HR、データの持ち主 | DTR-06・DTR-13、SC-NET-07、SC-TCI-01 | 判断待ち（D11・D20） |
| DEC-06 | DFI の L1〜L4 の正式な権限、SLA、委任、業務上の安全条件 | Delivery、Legal、Security、オーナー | SC-DFI-01〜04、N-02 | 判断待ち（ADR-021 S-1b〜S-3b は承認と伝達） |
| DEC-07 | Growth・Journal・下書きの道具のデータ境界と保持 | HR、Privacy、プロダクトオーナー | DTR-04・DTR-13・DTR-16・DTR-24 | 一部（保持 365 日は仮置き） |
| DEC-08 | PoV の指標、集計の閾値（DFI の小さい組の下限を含む）、IRA の例外、財務の算定 | T&O、HR、Privacy、Finance | DTR-11、SC-DFI-04 | 判断待ち |
| DEC-09 | Career Partner・People Support の着手の許可 | ADR-014 の G1、決定事項 DR-06、HR、Privacy | DTR-24 | HOLD（D14） |
| DEC-10 | 実データ接続、外部システム、運用基盤、正式展開 | G3 の T&O・HR・Privacy・Legal・Security・データの持ち主 | DTR-18、IFR-14、MOR-05・MOR-06 | 外部待ち（D15） |

### 6.2 承認待ちの ADR の項目

| ID | 内容 | 決める人（役割） | 影響する要件 | 状態 |
|---|---|---|---|---|
| ADR-021 S-1〜S-4 | Phase 2 の新しい保存（Decision Brief の項目、作業の依存・権限・期限、規則と委任の正本、本人専用データの境界と保持） | DEC-06・DEC-07 の決める人 | DTR-13、SC-DFI-01〜03、SC-GRW-02 | Proposed。S-1b・S-2b・S-3b・S-4b は承認と伝達（2026-12-14）。正本の出どころ（S-3）と保持は未決 |
| ADR-022 P-2 | Responsible Challenge Canvas（UI-17） | HR、Privacy、プロダクトオーナー | DTR-24 | 承認待ち |
| ADR-022 P-4 | Career Architecture Studio（UI-25） | HR、Privacy、プロダクトオーナー | DTR-24 | 承認待ち |
| ADR-022 P-1・P-3 | Growth Studio（UI-07）、AI Output Review（UI-18） | 同上 | DTR-04 | P-1 は承認と伝達（2026-12-17）。UI-18 は保存なしの下書きとして作った（D44） |
| ADR-023 T-1〜T-4 | Team Agreement、業務課題、Re:Align、ルール見直しの提案と試行結果 | プロダクトオーナー、Privacy、HR（権限に関わるものは DFI の方針の持ち主） | DTR-25、UI-09・16・28・34 | 承認待ち |
| ADR-016 決定事項 DR-06c | TSTE のログインの対応表の保存期間と管理者 | Security、データの持ち主 | DTR-12 | 未決 |
| ADR-019 | 推薦の効果測定（IRA） | T&O、HR、Privacy（DEC-08） | DTR-11 | Proposed（実装済み・鍵が無いと動かない） |
| ADR-020 R-5 | 推薦で第三者の関係を使わない。実データの前に確認する条件つき | Privacy、プロダクトオーナー | DTR-03、N-03 | Proposed（R-1〜R-5 は承認と伝達） |
| D6-3 | INVESTMENT の並びを、公開スキルと本人の目的に合う度合いへ（先に ADR） | プロダクトオーナー | SC-NET-04、UIR-03 | 判断待ち |

### 6.3 逆起こしで見つけた、新しい判断事項

| ID | 内容 | 決める人（役割） | 影響する要件 | 状態 |
|---|---|---|---|---|
| N-01 | ホームの「関係に変化」の窓（最後の交流が 30〜90 日前）と疎遠（DORMANT）の判定（90 日以上）が合わず、疎遠の人がほぼ出ない。どちらに合わせるか | プロダクトオーナー | SC-CMN-01、DTR-01 | 判断待ち |
| N-02 | DFI の L1 の判断者が `requester` で DFI のロールに無く、依頼者は自分の依頼をレビューできないので、L1 の依頼が止まる。L1 を誰が判断するか | DFI の方針の持ち主（DEC-06: Delivery・Legal・Security・オーナー） | SC-DFI-01、CG-5 | 判断待ち |
| N-03 | 「関係を深める」（`/connect`）が、仲介者の判定に他人どうしの関係の強さを使い、公開スキルの数で並べている。ADR-020 の R-5・R-1 と HC-R1 に照らして残すか | プロダクトオーナー、Privacy | DTR-03、UIR-03、SC-NET-05、CG-2 | 判断待ち |
| N-04 | 監査の画面（`/governance`）が自分で `admin` を名乗り、demo では誰でも全文脈の監査を読める | Security、プロダクトオーナー | DTR-08、SC-GOV-01 | 判断待ち |
| N-05 | OpenAPI の契約にスイッチつきの 52 操作が無い。入れるか、どう入れるか | 技術の責任者、プロダクトオーナー | IFR-02 | 判断待ち |
| N-06 | 保存期間が未決のデータ（監査、DFI・TSTE の記録、閲覧、中核の事実、推薦への反応、TCI の設定と 30 日計画）と、監査の改ざん防止 | Privacy、Security、データの持ち主（DEC-05・DEC-07） | DTR-08・DTR-13 | 未決。G3 の前に決める |
| N-07 | 中核のネットワーキングに本番の本人確認の経路が無い（本番では常に 401）。本体と文脈の本人を 1 つにそろえる | Security、プロダクトオーナー（DEC-02、決定事項 DR-06） | IFR-13 | 外部待ち |
| N-08 | 中核の交流・関係の、本人による削除・書き出しの要否 | Privacy | DTR-15 | 判断待ち |
| N-09 | 退職・異動のときの本人の記録の扱い | HR、Privacy（DEC-07） | DTR-16 | 判断待ち |
| N-10 | スキーマを作る経路が 3 つ（Alembic、起動時の `create_all`、生の `ALTER`）。Alembic だけにそろえるか | 技術の責任者 | DTR-19 | 判断待ち |
| N-11 | 画面に残る棒・段階の表示（ネットワークの部門別の横棒、TSTE の目的別の横棒、ネットワーク状況の 3 段）を残すか | プロダクトオーナー | UIR-03、CG-10 | 判断待ち |
| N-12 | 合成のアバター画像を外部サービス（`api.dicebear.com`）から読む。写真の無い 5 人・合成の氏名の扱いも含む | Privacy、Security | IFR-14、CG-8 | 判断待ち |
| N-13 | 本人専用の文脈の監査で、API が `actor_id`（仮名）を返す。画面と同じく API でも伏せるか | Privacy | DTR-08 | 判断待ち |
| N-14 | 保存期間の削除と関係の全件の再計算を、いつ・誰が定期に流すか | 運用の責任者（DEC-10 の基盤の決定と一緒に） | MOR-04 | 未決 |

注: 次のものは判断ではなく**直すべき不具合**と基本設計で判断されており、この一覧に入れていません。DTR-20（メンタリングの CHECK 制約。2026-12-28 に 0023 で直した）、IFR-08（TSTE の書き出しの中継。2026-12-28 に直した）、IFR-09（Origin の修正。2026-12-28 にコミット）。

---

## 7. トレーサビリティの方針

### 7.1 つなぎ方

要件から試験まで、次の順で ID とリンクでつなぎます。

```text
業務要件 BR（02 章）
  → 機能要件 FR（03 章）／ 非機能要件 NFR（04 章）／ この章の DR・IFR・UIR
    → 基本設計の機能 ID（NET-04 など、基本設計 02）・画面 ID（SC-NET-01 など、基本設計 03）・データ（基本設計 04）・口（基本設計 05）
      → 詳細設計の節（詳細設計 01〜08）
        → コード（ファイル・関数）
          → 試験（pytest・vitest・Playwright のファイル）と AT-nnn（v7 指示書 §11）
```

決まりごと:

1. 要件は、少なくとも 1 つの基本設計の ID（機能・画面・データ・口）を「根拠」に持つ。根拠が無い要件は、新しい要求として扱い、プロダクトオーナーの判断に回す。
2. 「充足」の要件は、少なくとも 1 つの自動試験か、日付つきの実測の記録を持つ。試験が無いものは「一部」以下にする。
3. v7 指示書の AT-nnn は、受入基準の中に書いて、要件と結ぶ。既存の試験 ID と CI に対応づけ、足りないものだけを足す（指示書 §11）。各文脈の `test_acceptance_traceability.py`（TSTE・DFI・TCI）が、AT と試験の対応をコードの側で持つ。
4. 未決・承認待ちの要件は、6 章の ID（DEC・ADR の項目・D・N）を必ず持つ。決まったら、決定の記録（決定ログか ADR）へのリンクを足し、充足状況を変える。
5. 画面は、画面対応表（02_screen_map）の UI-xx と基本設計の SC-xx の両方を持つ。詳細設計の画面番号との対応は [基本設計 03 付録 A](../basic-design/03_screens.md)。
6. コードを変えたら、同じ変更で、影響する要件の「充足状況」と「試験」を直す。

### 7.2 つなぎの例（3 本）

**例 1: 学びの記録は本人だけのもの（DTR-04）**

| 段 | つながる先 |
|---|---|
| 業務要件 | 02 章の「本人が自分のために学びを記録する」 |
| 機能要件 | 03 章の Learning Journal の要件 |
| この章 | DTR-04、DTR-13（365 日・仮置き）、DTR-14（削除・書き出し） |
| 基本設計 | GRW-01・GRW-02・GRW-05（[02](../basic-design/02_functions_and_flows.md)）、SC-GRW-02（UI-33、[03](../basic-design/03_screens.md)）、`journal_entries`・`journal_audit_events`（[04 §2.5・§4.1](../basic-design/04_data.md)）、`/journal/me/**`（[05 §3.5](../basic-design/05_interfaces.md)） |
| 詳細設計 | [04 第 3 部](../detailed-design/04_dfi_tci_journal_growth_backend.md)、[08 §7](../detailed-design/08_web_work_and_growth_screens.md) |
| コード | `services/api/app/journal/`、マイグレーション `20261204_0021_learning_journal.py`、`apps/web/app/growth/journal/`、`apps/web/features/journal/` |
| 試験・AT | `journal/test_journal_boundary.py`・`test_journal_api.py`・`test_journal_retention.py`、E2E `journal.spec.ts`、AT-044 |
| 決定 | ADR-021 S-4b、[決定ログ D32](../redesign-v7/09_decision_log.md)、DEC-07（保持は仮置き） |

**例 2: 接点の記録と、メンタリングの保存（DTR-20・DTR-21）**

| 段 | つながる先 |
|---|---|
| 業務要件 | 02 章の「覚える・再会する」ための、対面の接点の記録 |
| 機能要件 | 03 章の接点の記録の要件 |
| この章 | DTR-01（交流が唯一の源）、DTR-20（メンタリング）、DTR-21（冪等）、IFR-06 |
| 基本設計 | NET-04（[02](../basic-design/02_functions_and_flows.md)）、SC-NET-01 の記録フォーム、`interaction_events`（[04 §2.1・§6.4 #2](../basic-design/04_data.md)）、`POST /interactions`（[05 §2.5・§3.1](../basic-design/05_interfaces.md)） |
| 詳細設計 | [01 §5.9](../detailed-design/01_backend_core.md)、[02 §7](../detailed-design/02_platform_and_data.md)、[06 §2.4](../detailed-design/06_web_network_screens.md) |
| コード | `app/application/interactions.py`、`app/domain/enums.py`（`MENTORING_SESSION`）、`migrations/versions/20260809_0002_nc005_persistence.py`（CHECK 制約） |
| 試験・AT | `api/test_interaction_capture.py`（AT-018）。CHECK とモデルの差は `tests/migrations/test_migrations_match_models.py` が見る（2026-12-28 追加。DTR-20） |
| 決定 | 不具合として直す（承認不要と基本設計で判断） |

**例 3: L4 を委任でレビューさせない（Critical Gate CG-6）**

| 段 | つながる先 |
|---|---|
| 業務要件 | 02 章の「正式な権限を越えない判断の依頼と記録」 |
| 機能要件 | 03 章の DFI のエスカレーションと委任の要件 |
| この章 | UIR-07、5.2 節 CG-5・CG-6 |
| 基本設計 | DFI-03・DFI-05（[02](../basic-design/02_functions_and_flows.md)）、SC-DFI-01・SC-DFI-02（[03](../basic-design/03_screens.md)）、`dfi_requests`・`dfi_events`（[04 §2.3](../basic-design/04_data.md)）、`/dfi/requests/{id}/escalate` ほか（[05 §3.3](../basic-design/05_interfaces.md)） |
| 詳細設計 | [04 §1.6.4・§1.7.2](../detailed-design/04_dfi_tci_journal_growth_backend.md)、[08 §1・§2](../detailed-design/08_web_work_and_growth_screens.md) |
| コード | `services/api/app/dfi/`（domain・application） |
| 試験・AT | `dfi/test_delegation.py`・`test_policy.py`・`test_flow.py`、`dfi/test_acceptance_traceability.py`、E2E `dfi-screens.spec.ts`、AT-034・AT-035・AT-036 |
| 決定 | ADR-018、ADR-021 S-3b（規則と委任は版つきの読み取り専用の写し）、DEC-06（正式な権限は判断待ち）、N-02 |

---

## 関連文書

- [基本設計の索引](../basic-design/README.md) — 設計とコードを照らして見つかったこと
- [基本設計 03 画面](../basic-design/03_screens.md)、[04 データ](../basic-design/04_data.md)、[05 インターフェース](../basic-design/05_interfaces.md)、[06 非機能](../basic-design/06_non_functional.md)
- [詳細設計 02 基盤とデータ](../detailed-design/02_platform_and_data.md)、[05 Web の基盤](../detailed-design/05_web_foundation.md)
- [v7 画面対応表](../redesign-v7/02_screen_map.md)、[v7 決定ログ](../redesign-v7/09_decision_log.md)、[v7 試験の報告](../redesign-v7/08_test_report.md)、[戻し方](../redesign-v7/10_release_and_rollback.md)
- [ADR-021](../architecture/adr/ADR-021-storage-decisions-for-phase-2.md)、[ADR-022](../architecture/adr/ADR-022-personal-only-screens-one-at-a-time.md)、[ADR-023](../architecture/adr/ADR-023-team-shared-records.md)
- [v7 指示書](../requirements/Network_Compass_v7_Claude_Code_Implementation.md) §8・§11・§13・§14
