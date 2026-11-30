# 09 Decision Required — 推測で決めずに残す論点

| 項目 | 内容 |
|---|---|
| 作成日 | 2026-11-16 |
| 関連 | `01_fit_gap_matrix.md`、v3.0 §15（Open Questions）、[ADR-013](../architecture/adr/ADR-013-tste-s4-s6-assetref-whatif-extension.md)（案 A）/ [ADR-014](../architecture/adr/ADR-014-people-support-confidential-isolation.md)（案 B） |
| 使い方 | 「推奨」は提案であって決定ではない。決定したら ADR か本書に結果と日付を書く |

## 決定記録

| 日付 | 決定 |
|---|---|
| 2026-11-16 | DR-01〜DR-05 の推奨をそのまま確定（ユーザー承認）。DR-01 = HC-T2 を維持、DR-02 = S6 を正式な 6 案目、DR-03 = Support 側を `SupportCase` に改名、DR-04 = Feasibility の語彙は現行維持、DR-05 = Support 担当ロールは Track A のときだけ新設 |
| 2026-11-16 | ADR-013 を Accepted。ADR-014 は設計方針のみ Accepted（実装は G1 と DR-06 の後） |
| 2026-11-16 | ADR-013 Slice 2〜4（What-if 10 種、`keep_team_fixed`、AssetRef、S4・S5）を実装。ADR-013 は全スライス完了 |
| 2026-11-28 | **TCI Slice 2（反応と表示の選択）を、ユーザーの指示で、推奨の設計を既定にして暫定で実装した。** 各推薦に「役に立った・不要・誤情報」を付けられ（本人の分だけ。本人以外は読めず、集計も無い）、自分の一覧に出す種類を選べる。反応は表示を変えず、誤情報も記録するだけで隠さない。監査は操作と対象の ID だけで、ラベルも選択も残さない。DB 2 表（移行 0015）。**「通知設定」は、通知を送る仕組みが無いため作らず、効く「表示の選択」にした。** 対応は `docs/testing/tci-acceptance.md` §5。**ADR-017 は Proposed のまま（承認ではない）。未決: 反応・選択の保存期間と消し方（Privacy）、誤情報での推薦の保留（FR-020）、全体の集計を作るか、通知の仕組み** |
| 2026-11-27 | **TCI Slice 1（案件の文脈・担当・推薦理由・権限内の資産）を、ユーザーの指示で、推奨の決定（DR-19・22・23・24・25）を既定にして暫定で実装した。** `app/tci/`、`/api/v1/tci`（Flag `NETWORK_COMPASS_TCI`）、`/tci`、移行 0014（監査の 1 表）。読み取りだけ。メンバー向けは、再利用が承認された資産だけを、名称・存在・件数・所有者を伏せて出す。参加していない案件と存在しない案件は同じ 404。import の許可表を全体に広げた。対応は `docs/testing/tci-acceptance.md`。**ADR-017 は Proposed のまま（承認ではない）。未決: DR-18・20・21・26〜29 のうち TCI に関わるもの、人物の公開情報（Slice 3。DR-06 の後）、案件の所属の出どころ（DR-21）** |
| 2026-11-27 | **CGSM Slice 4（補完の計画、CG-05）を、ユーザーの指示で、推奨の設計を既定にして暫定で実装した。** 足りない・確認が要るスキルごとに、その案とほかの案がすでに持つ補完（支援・資産の再利用・副担当・レビューの追加）を並べる純関数（`capability_plan.py`）と、`GET /api/v1/tste/scenarios/{run_id}/capability-graph/complements`（同じ Flag、`view_run`、監査 `capability_complements`）、画面の「補完の計画」。新しい依頼・配置は作らず、判定を変えず、順位・点数・「最良」を持たない。副担当は、そのスキルの確認済みの根拠がある人だけ。**未決: 補完を作る提案（新しい支援依頼・Role の分担の提案）をするか。するなら設計の承認が要る** |
| 2026-11-27 | **サンプル社員（Accenture Japan 40 人）の写真と氏名の構成（ユーザー指示）。** 氏名は日本人 32・中国系 4・その他 4（インド・韓国・欧米）。写真はフリー素材のローカルファイル（`apps/web/public/avatars/`、256px）に替え、外部サイトへの直リンクをやめた（33 人。ぱくたそ 30・Pixabay 3）。ぱくたその規約（二次配布・サンプル人物としての利用）は、ユーザーが 2026-11-27 に確認済み。写真から国籍は判断していない。中国系 4 人と David Kim は、使える写真が見つかるまで頭文字表示。出典は `docs/ux/avatar-photo-credits.md`。**未決: 5 人分の写真の入手、リポジトリを社外に出すときの規約の再確認** |
| 2026-11-25 | **DR-06c（結び付きの表の登録）: 案 A を、決定 7 点の推奨を既定にして、暫定で実装した（ユーザー指示）。** `python -m app.commands.tste_identity_links`（`apply`・`revoke`・`list`）。ドライランが既定、`--commit --operator` で 1 トランザクション、1 行でも問題があれば何も書かない、`sub` はどこにも残さない、入力はリポジトリ・アプリのフォルダの外のみ、1 人に 1 ログイン（コマンドの中と、DB の一意索引＝マイグレーション 0013 の両方。0013 は同日に推奨どおり追加）。監査は件数だけ（仮名・`person_id` は入れない。案の文から変更）。新しい Action `manage_identity_links` を足し、API 契約と生成型を更新。**未決（DR-06c）: 運用する人、鍵の保管、CSV の扱い、保存期間、`person_id` の出どころ** |
| 2026-11-25 | AppRail にログイン・ログアウトのボタンを追加（`oidc` のときだけ表示。`GET /api/session/status` が「ログインできるか」と「ログイン済みか」だけを返す）。失敗したログインの理由（取り消し／完了できなかった／失敗）をレールに表示する。結び付きの表の登録操作の設計案（A: データ所有者がオフラインのコマンドで登録）を ADR-016 に追記した（実装は、1 つ上の行）。決めること 7 点は未決（DR-06c） |
| 2026-11-25 | ADR-016 の段階 3 を完了: ログイン（認可コード＋PKCE）とセッションの発行（`/api/session/login`・`/callback`、httpOnly の `nc_session`）を実装。トークンのグループの claim 名を `NETWORK_COMPASS_OIDC_GROUPS_CLAIM` で変えられるようにし（既定 `groups`）、`.env.example` に認証の環境変数を追記。自己署名 https の偽の IdP・実際の API・実際の Next で通し検証した（ブラウザ操作は、同日に Edge で確認した。DR-09）。**限界: 更新トークンなし（期限で再ログイン）、アイドル失効なし、IdP 側の失効なし（ログインのボタンは、次の行で追加）。DR-06d（セッションの期限・アイドル）は、この方式を暫定とする** |
| 2026-11-25 | **DR-06（署名検証の方法）: 実績のある JWT ライブラリを API に追加する案 A に決定（ユーザー）。** PyJWT 2.15.1（`pyjwt[crypto]`、`cryptography` を伴う）を追加し、JWKS による RS256／ES256 系の検証を実装（`app/auth/jwks.py`、設定 `NETWORK_COMPASS_OIDC_JWKS_URL`）。実際の IdP との接続はまだ。**未決: 社内の許可パッケージの確認（Security）、IdP の issuer・audience・JWKS の URL・グループの claim 名、ログインの方式（段階 3 の残り）、DR-06b〜e の確定** |
| 2026-11-24 | ADR-016 の Web 側（段階 3 の一部。セッション Cookie→Bearer の転送、Origin 確認、ログアウト。`oidc` のときは名乗られたアクターを転送しない）を、段階 1・2 とともにコミット。**ログイン・セッションの発行と期限・実際の IdP は未着手**で、`oidc` をブラウザから通す手段はまだ無い。あわせて、要件書・ADR・Fit-Gap の、認証と DFI の実装状況の記述のずれを直した |
| 2026-11-18 | DFI S1〜S4（判断依頼の API と画面、DB 3 表と移行 0011、委任（合成の台帳）、継続できる作業（読み取りのみ）、少数セルの抑止つきの集約分析）を、Flag 配下で実装（DR-28）。DR-27 は推奨どおり、DR-29 は閾値を未設定のまま。**ADR-018 は Proposed のまま（承認ではない）**。対応は `docs/testing/dfi-acceptance.md` |
| 2026-11-18 | **DR-06a: 認証方式は推奨 A（OIDC + BFF）で進める（ユーザー指示）。** ADR-016 は Proposed のまま、段階 1・2（差し込み口・`demo` の明示・偽の IdP での OIDC 検査・ロール対応・仮名化・本人の結び付き）を実装。DR-06b〜e は推奨どおりの暫定: b = ロールは IdP のグループを設定の表で対応づけ、c = HMAC の仮名と結び付きの表（管理はデータ所有者、操作は未実装）、d・e = 未実装。**署名検証の暗号ライブラリの採否が段階 4 の前提（未決）** |
| 2026-11-17 | 提案書 `TSTE_Capability_Graph_Matching_Integration_v1.md`（CGSM）の取り込み方針を確認: 登録（Fit-Gap §7・DR-11〜17）、ADR-015 を **Proposed** で起案、最初の Slice は CG-02 + CG-04（+ `alias_of` のみの CG-01）、状態の語彙は既存を正本、TSTE-008 を先に整備。**コードは未着手** |
| 2026-11-17 | DFI S0（純ドメイン。`app/dfi/domain/`）を実装（DR-28 = (a)）。ADR-018 は Proposed のまま。DR-26（状態の語）・DR-19（境界テスト）は推奨どおり暫定で適用。API・画面・DB・Flag は無い。S1 以降は指示待ち |
| 2026-11-17 | 提案書 TCI-REQ-001・DFI-REQ-001 を取り込み: Fit-Gap §8・§9 に登録、ADR-017・018 を **Proposed** で起案、決める項目 DR-18〜29 を D-6 に追加。**コードは未着手。** 着手の順序（DR-28）はユーザーの指示待ち |
| 2026-11-17 | CGSM Slice 3b（Project & Role の要求能力マップ）を実装。新しい API は作らず、既存の概要（overview）から画面で組み立てる（人・根拠・点数は含まない）。補完の計画（CG-05）・本人向け（CG-06）は着手の指示待ち |
| 2026-11-17 | 認証（DR-06）: 本番の TSTE が、名乗られたロールを信用して通していた問題を是正（本番は常に 401。ADR-016 段階 0）。認証方式の設計を ADR-016（Proposed）に起案。DR-06a〜e は未決 |
| 2026-11-17 | CGSM Slice 3（Scenario 差分の重ね表示。案の比較・再計画の前後）を実装。`GET /capability-graph/diff`（Flag 配下）。優劣や点数は出さない。Project & Role の要求能力マップ・CG-05・CG-06 は着手の指示待ち |
| 2026-11-17 | CGSM Slice 2（S4〜S6・資産・介入・副担当のノード）を実装。投影の版は `capgraph-2`。`422 TSTE_GRAPH_UNSUPPORTED` は廃止。差分の重ね表示（CG-07）ほかは着手の指示待ち |
| 2026-11-17 | CGSM Slice 1（CG-01〜04、S1〜S3）を実装。Flag `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`（API と Web の両方、既定 無効）。role-coverage の専用エンドポイントは作らず案ごとの投影に含めた。Slice 2 以降は着手の指示待ち |
| 2026-11-17 | DR-11〜17 を確定し、ADR-015 を Accepted にした（ユーザー承認）。DR-14 = 軽量な階層図（Sigma.js は使わない）、DR-15 = 利用できない資産は件数と匿名参照のみ、DR-13 = `alias_of` のみ、DR-16 = Slice 1 では決裁記録に版を残さない。**CGSM のコードは着手の指示を待つ** |
| 2026-11-17 | TSTE-008 完了（受入対応表と実在検査、E1〜E5 の実ブラウザ E2E、Executive Overview）。KPI の基準値・目標値・Outcome の入力・財務効果の算定は未決（OQ-09） |
| 2026-11-16 | DR-08（Feature Flag）を S6 について実装（`NETWORK_COMPASS_TSTE_V3_SCENARIOS`、既定 無効）。TSTE 全体・Track A のフラグは未実装。DR-06・DR-07 は未決 |

## D-1 仕様どうしの食い違い（**DR-01〜05 は 2026-11-16 に確定**）（決定が無いと実装できない）

| ID | 論点 | 選択肢 | 推奨 | 決める人（仮） |
|---|---|---|---|---|
| DR-01 | **関係データの扱い。** v3.0 §2.2 は Network の 2-hop・紹介経路を TSTE の入力にする。ADR-011 / HC-T2 は関係データを一切読まず、`SupportOffer` のみ | (a) HC-T2 を維持し v3 側を読み替える (b) 別 ADR で HC-T2 を緩める | (a)。v3.0 §6.5 も「人気度・中心性を能力・優劣に使わない」としており、HC-T2 のほうが厳しく矛盾しない。Network Equity も構造的に守れる | Network Compass Owner / TSTE Owner |
| DR-02 | **案の数。** ADR-011・要件書は 5 案、v3.0 は 6 案（S6 を追加） | (a) S6 を正式な 6 案目にする (b) S6 を各案への付帯提案のままにする | (a)。v3.0 §3.1「S6 は S1〜S5 と同じ比較単位」に沿う。ADR 案 A | TSTE Owner |
| DR-03 | **`SupportRequest` の名前の衝突。** TSTE では Expert への工数依頼、v3.0 §7.2 では People Support の相談案件 | (a) 後者を `SupportCase` / `SupportTicket` に改名 (b) TSTE 側を改名 | (a)。TSTE の既存 API・DB・画面は変えない | TSTE Owner |
| DR-04 | **Feasibility の語彙。** v3.0 は `pending_validation` / `requires_approval`、現行は `feasible_with_confirmations` / `awaiting_approval` | (a) 現行維持 + 対応表を文書化 (b) 現行を改名 | (a)。意味は同じで、改名は API・OpenAPI・画面を巻き込む | TSTE Owner |
| DR-05 | **ロール体系。** v3.0 は Manager / Staffing / Support 担当 / HR Executive。現行は pl / staffing / member / tno_hr / admin | Support 担当ロールを新設するか | Track A を進めるときだけ新設。権限表を先に作る | Privacy / Security |

## D-2 品質・運用の前提（実装の前に決める）

| ID | 論点 | 推奨 |
|---|---|---|
| DR-06 | **認証が自己申告。** `X-TSTE-Role` / `X-TSTE-Actor` を名乗るだけで任意の role・本人になれる（`routes/tste.py`）。本番以外は role 無指定で `pl` が既定。**本番でもヘッダーの中身は検証されていなかった（`X-TSTE-Role: admin` と名乗れば通った）ため、2026-11-17 に本番を閉じた**（`TSTE_AUTH_NOT_CONFIGURED`。Network 本体と同じ姿勢）。設計は [ADR-016](../architecture/adr/ADR-016-tste-verified-identity.md)（Proposed） | **実データ・実ユーザーの前（G3）に、検証された本人確認が必須**。決める項目: **DR-06a** 方式（推奨: OIDC のトークン検証 + Next の BFF にセッション Cookie。代替: 認証プロキシ。デモの切替は `NETWORK_COMPASS_TSTE_AUTH=demo` に限り、本番では不可）／**DR-06b** ロールの出どころ（IdP のグループか、HR 側の表か）／**DR-06c** 仮名の作り方・鍵の管理・本人（`person_id`）との結び付けを管理する人／**DR-06d** セッション（期限・アイドル・ログアウト）／**DR-06e** Network 本体の認証と共通にするか。段階 1〜3 は偽の IdP・合成ユーザーで進められる |
| DR-07 | **回帰ベースラインが赤。** Network 画面 6 件・型エラー・API 16 件（401）ほか。git 管理外 | PROS-FR-003 を保証するには先に直すか、「既知の失敗」として固定して悪化だけを検知する。**git 管理を始めることを強く推奨**（ロールバック不能は PROS-NFR-10 違反） |
| DR-08 | **Feature Flag の方式。** 設定（環境変数）で TSTE / Track A をまるごと無効化できるようにするか | ルータ登録を設定で切る最小実装。`AT-29` を満たす |
| DR-09 | **ブラウザでの目視確認。** 2026-11-16 にデスクトップ幅の主要操作を実施し、見つかった問題は修正済み。スマホ幅・キーボード操作・スクリーンリーダーは未確認。**2026-11-25 に、ログイン・ログアウトのボタン、失敗したログインの表示、言語の保存、ドロワーの展開失敗の表示を、Edge（デスクトップ幅）で確認した**（ADR-016 に詳細）。同日に、幅 375〜1440px（18 通り）とキーボード操作（27 項目）も確認し、見つかった不具合（狭い画面でボタンが画面の外に出る、エラー文が閉じられない、640px 以下のバーが横にはみ出す）を直した。スクリーンリーダー、実機のスマホ、Edge 以外は、未確認 | 次の UI 変更でも、同じ手順（使い捨て DB + Playwright）で確認する。確認の項目は、見出しの文字ではなく、実データが出ていることを確かめるものにする |
| DR-10 | **ストレージ。** 作業環境のディスクが満杯になることがあり、2026-11-16 には、満杯の状態で文書を書き換えて `tste-requirements-current.md` が空になる事故が起きた（会話の記録から復元済み）。以後、文書の更新は「別ファイルへ書いてから置き換える」方式で行う | ディスクの空きを確保する。**git 管理（DR-07）を始めれば、このような事故は復元できる** |

## D-3 データ・権限・制度（v3.0 §15 への現時点の回答。**未確定は未確定のまま**）

| v3.0 §15 | 現時点 |
|---|---|
| 1 対象リポジトリ | モノレポ（`apps/web`、`services/api`、`packages/contracts`）。Next.js + FastAPI。確定 |
| 2 Network の実装範囲 | Graph・Ramp は実装済みの記録あり。2-hop・Consent の詳細は**未確認** |
| 3 TSTE・Growth・Capacity の実装 | TSTE は S1〜S3 まで。Growth Compass・Team Capacity Compass は連携なし（TSTE 内の `CapacityWindow` のみ） |
| 4 既存の Staffing・Skills・HRBP と重複 | **未確認**（OQ-01）。重複調査は T&O 側の協力が必要 |
| 5 Private Career と Support Case の確実な隔離 | **現状は保証不能**（Case 無し・認証が自己申告）。ADR-014 で設計 |
| 6 データ分類・外部 LLM・Retention・同意撤回の条件 | **未確定**。外部 LLM は使っていない |
| 7 最初の合成 Work Package | 福祉 AI 導入 PoV（5 人）、拡張版（10〜20 名）が既にある |
| 8 Hard 制約の正本・Decision Authority・例外承認 | **未確定**（OQ-06）。現在は PL / Staffing が決める想定（要件 §3.2） |
| 9 承認済み Expert / Agent / Asset | **未確認**。Asset は ADR-013 で `AssetRef` を設計するが、実在の承認済み一覧は無い |
| 10 スポンサー・Finance・HR・Privacy 責任者 | **未確定**（OQ-02） |
| 11 最初の評価対象 | 推奨は**TSTE の意思決定品質を先**（P0B はほぼ到達済みで、Track A は新ストアが要る） |
| 12 Stop / Pivot / Go | 要件 §12.3 の仮目安（重大違反 0 件、再現性 100%、PL/Staffing の有用評価 70%以上）。確定ではない |

## D-4 次の承認を求めること

1. ADR-013（S4〜S6・AssetRef・What-if 拡張）を採択するか。
2. ADR-014（People Support の隔離）を採択するか。**採択だけでは実装に入らない**。G1（プライバシー・ADR・回帰計画の承認）が先。
3. DR-01〜DR-05 の推奨をそのまま確定してよいか。
4. DR-06〜DR-08（認証・ベースライン・Feature Flag）を、P0A / P0B の追加実装の**前**に済ませるか。
5. ADR-015（Capability Graph）を承認するか。DR-12〜17（D-5）を先に決める。**承認済み・全項目確定（2026-11-17）。**
6. ADR-017（TCI）・ADR-018（DFI）を採択するか。DR-18〜29（D-6）を先に決める。**Proposed（2026-11-17）。** 着手の順序（DR-28）の指示が要る。

## D-5 Capability Graph & Scenario Match（[ADR-015](../architecture/adr/ADR-015-tste-capability-graph-projection.md) Accepted。実装は未着手）

2026-11-17 に取り込み方針を確認した。「方針確認済み」は進め方への同意であって、個別項目の確定ではない。**未確定は未確定のまま**残す。

| ID | 論点 | 選択肢 | 推奨 | 状態 |
|---|---|---|---|---|
| DR-11 | **ADR-015 の採否。** 新しい ADR として承認するか | (a) 承認 (b) 修正して再提案 (c) 見送り | (a)。ただし今は Proposed のまま、決定 DR-12〜17 が揃ってから承認する | **承認（Accepted）**（2026-11-17） |
| DR-12 | **状態の語彙。** 提案の 5 状態を新設するか、既存の `SkillCoverageStatus` を正本にするか | (a) 既存を正本にし、表示名だけ対応 (b) 提案の 5 状態を新設 | (a)。DR-04 と同じ理由（API・OpenAPI・画面を巻き込まない）。`blocked` は Skill の状態にせず Role の Hard 制約の失敗として別に出す。`stretch_needs_support` の境目は Slice 1 で調べて確定 | **確定**（2026-11-17）。`blocked`・`stretch_needs_support` の境目は Slice 1 の最初に調べて確定 |
| DR-13 | **スキル辞書。** どこまで正規化するか | (a) `alias_of` のみ（版つき静的辞書）(b) `related_to` も照合に使う | (a)。関連語は説明専用で、必須技能の充足には使わない。公式 Skills（ESCO・SFIA 9）との対応は OQ-04 に残し、外部 API には接続しない | **確定**（2026-11-17）。辞書の内容は未決（OQ-04） |
| DR-14 | **描画手段。** グラフをどう描くか | (a) 軽量な階層図（Project→Role→Skill→Evidence。DOM/SVG）(b) Network 画面と同じ Sigma.js（ADR-002） | (a)。仕事のグラフは規模が小さく階層的で、Network の個人グラフと混ざらない。Sigma.js は依存が重い。ただし見た目の統一を重視するなら (b) | **確定**（2026-11-17）: 軽量な階層図（DOM/SVG）。Sigma.js は使わない |
| DR-15 | **利用できない資産の扱い。** 提案書 AT-CG-08 は「どこにも現れない」、ADR-013 の現行挙動は「件数と匿名参照のみ」 | (a) 現行（件数と匿名参照）を維持 (b) 件数も出さず完全に非表示 | (a)。件数があることで「資産が使えないから不足している」と PL が理解できる。(b) にする場合は ADR-013 の改訂と画面・テストの変更が要る | **確定**（2026-11-17）: 件数と匿名参照のみ（ADR-013 の現行挙動を維持） |
| DR-16 | **決裁記録に GraphProjection の版を残すか。** 提案書 §7 | (a) Slice 1 では残さない（スナップショットから再現できる）(b) 決裁に列を追加して残す | (a)。DB の列追加を伴うため、必要性が出てから | **確定**（2026-11-17）: Slice 1 では決裁記録に版を残さない。必要になったときに別途決める |
| DR-17 | **着手の順序。** TSTE-008 と CGSM | (a) TSTE-008 を先に整備し AT-CG をそこに載せる (b) CGSM を先に作る | (a)。AT-CG は受入テストの対応表に載るべきもので、先に枠を作れば手戻りが少ない。認証（DR-06）には依存しない | **方針確認済み**（2026-11-17） |

本人専用の CG-06 は、DR-06（認証）と G1 の承認が前提。それまでは設計のみとする。

## D-6 TCI・DFI（[ADR-017](../architecture/adr/ADR-017-tci-team-context-intelligence.md)・[ADR-018](../architecture/adr/ADR-018-dfi-decision-flow-intelligence.md)。Proposed）

2026-11-17 に、提案書 `Accenture_People_Reinvention_OS_TCI_Implementation_Spec_v1.md`・`..._DFI_Integration_Spec_v1.md` を現行仕様と突き合わせ、登録した。**登録の時点ではコードは未着手だった。その後、DFI は S0〜S4 を Flag 配下で実装した（上の決定記録）。TCI は未着手。** 状態が「未決」のものは、推奨を決定として扱わない。

| ID | 論点 | 選択肢 | 推奨 | 状態 |
|---|---|---|---|---|
| DR-18 | **取り込み方針と ADR-017・018 の採否** | (a) Proposed のまま、決定 DR-19〜29 が揃ってから承認 (b) 今すぐ承認 (c) 見送り | (a)。CGSM と同じ手順（登録 → 決定 → 承認 → 実装） | 未決 |
| DR-19 | **context 間の import の許可表。** 現行の境界テストは `app/tste` だけを守る | (a) TSTE・TCI・DFI・Network の相互参照を許可表で全体検査する (b) 各 context が個別に検査する | (a)。共通部品を作るときは、許可表への追加を意識して決める | 未決 |
| DR-20 | **共通の不変条件の一般化。** HC-T1〜T7 は TSTE 専用 | (a) 「AI は権限を決めない」「無回答は承認ではない」「利用履歴を評価に使わない」「閲覧者別の存在秘匿」を、全機能の不変条件として `AGENTS.md` に書く (b) 各 ADR に個別に書く | (a)。**`AGENTS.md` の変更は承認後に行う** | 未決 |
| DR-21 | **認証の範囲。** ADR-016 は TSTE の 5 ロールが前提。TCI・DFI は案件の所属・受任関係など、静的なロールで決まらない権限が要る | (a) ADR-016 を、共通の本人確認＋案件所属の判定に広げる。DR-06e（Network と共通か）を前倒しで決める (b) context ごとに別の認証を持つ | (a)。実在の人の代理決裁・本人の公開情報は、認証が決まるまで扱わない | 未決（DR-06 に含める） |
| DR-22 | **利用できない資産の見せ方（閲覧者別）。** TSTE は DR-15 で件数と匿名参照。TCI の提案書は件数も出さない | (a) TSTE（PL・Staffing）は DR-15 のまま。TCI（メンバー向け）は名称・存在・件数とも出さない (b) どちらかに統一 | (a)。見る人の目的が違う。規則は閲覧者の種類ごとに ADR に書く | 未決 |
| DR-23 | **TCI・DFI の入力データの出どころ。** この環境の案件・Task の合成データは TSTE のデータセットにしか無い | (a) TCI・DFI それぞれの合成データを持ち、TSTE とは識別子の整合を**テストだけ**で確認する。TSTE の決裁を参加・合意の根拠にしない (b) TSTE のデータセットを実行時に読む | (a)。(b) は context の分離と、「決裁が配置確定に見える」危険を招く | 未決 |
| DR-24 | **TCI の最初の範囲** | (a) Catch-up・担当 Role と責任・推薦理由・権限内の資産。人物の公開情報は認証の後 (b) 提案書の P0 すべて | (a)。同意の仕組みと認証に依存する部分を後ろに回し、既存の素材（Role Card・AssetRef・理由コード）で足りる範囲から | 未決 |
| DR-25 | **ルートと Flag。** 提案書は `/network/team-context`、`TCI_ENABLED`、`DFI_ENABLED` | (a) `/tci`・`/dfi` を独立して置き、Flag は `NETWORK_COMPASS_TCI`・`NETWORK_COMPASS_DFI`（既定 無効。API と Web の両方に設定）(b) 提案書のまま | (a)。Network の私的グラフの画面と混ぜない。既存の Flag の規約に合わせる | 未決 |
| DR-26 | **DFI の状態の語と用語** | (a) `agreed_on_record` 系（「承認」を使わない）、`overdue` は算出表示、画面の用語は TSTE の「決裁」に対し DFI は「判断依頼」、コードの名前は TSTE と重ねない (b) 提案書のまま（`APPROVED_IN_SHADOW`・保存する `OVERDUE`） | (a)。TSTE の流儀に合わせ、記録が正式承認に見える危険を避ける | 未決 |
| DR-27 | **Task の作業の種類。** 継続できる作業の判定に要るが、現行の `Task` に無い | (a) PL が明示する属性にし、未設定は `unknown_dependency`（ブロック）(b) 依存関係から推定する | (a)。安全の誤判定は Critical Stop 条件 | 未決 |
| DR-28 | **着手の順序** | (a) DFI の S0（純ドメイン。認証・個人データに依存しない）を先に (b) TCI の Slice 1（Catch-up）を先に (c) 認証（DR-06）を先に | (a)。決定論の流儀に合い、依存が最も少ない。ただし (c) を先にすれば、後続すべてが楽になる | **確定（2026-11-17）: (a)。** ユーザーの「進めて」による。DFI の S0 のみ実装済み |
| DR-29 | **少数セルの抑止の閾値。** DFI の分析と、現行の KPI（母数を併記するだけ）の両方に関わる | (a) 実データの前（G3）までに、Privacy・Data Owner が閾値を決める。合成データでは警告つきで表示 (b) 今、仮の閾値を置く | (a)。数値を勝手に決めない。5 人のデモでは、閾値を置くと何も出なくなる | 未決（OQ-07 と連動） |

提案書の未決事項（OQ-TCI-01〜12、OQ-DFI-01〜10）は、それぞれ提案書の「当面の安全な既定値」（合成データ限定・実連携なし）のまま保留する。
