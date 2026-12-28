# 02 機能要件（NET 人中心のネットワーキング、CMN 共通、GOV 統制、DRF 下書きの道具）

**作成日:** 2026-12-28
**対象:** ブランチ `feature/ui-redesign-v7`（基本設計・詳細設計と同じ基点。コミット 438c43b 時点の作業ツリー）
**正本の順:** コード → [基本設計 02](../basic-design/02_functions_and_flows.md) → [基本設計 03](../basic-design/03_screens.md) → [基本設計 05](../basic-design/05_interfaces.md) → 詳細設計 01・02・05・06・08
**データ:** すべて合成データ。実在の社員・顧客・案件のデータは扱っていない。

この章は、今のシステムが持っている振る舞いを「要件」の形に書き直したもの（逆起こし）である。**承認の記録ではない。** 要件に書いた数や規則はコードにある値で、まだ承認されていない ADR（Proposed）に基づくものを含む。まだ無いもの・承認を待っているものも、要件として並べ、充足状況で区別する。コードが規則を満たしていない所は、和らげずに「一部」「未充足」と書き、表の下の「注」に理由を書く。

---

## 1. この章の見方

### 1.1 要件 ID と欄

- **要件 ID:** `FR-<機能 ID>.<番号>`。機能 ID は [基本設計 02 §1](../basic-design/02_functions_and_flows.md) の NET-nn・CMN-nn・GOV-nn・DRF-nn をそのまま使う（例 FR-NET-02.3）。
- **要件:** 1 文で確かめられる形にする。「〜できること」（できるべきこと）と「〜しないこと」（禁止）の両方を書く。
- **優先度:**

  | 値 | 意味 |
  |---|---|
  | Must | 製品の不変条件・プライバシー・安全に関わる。満たさないまま実データに進めない |
  | Should | 主な体験と正しさに関わる。満たさないと利用者が誤解するか、操作が通らない |
  | Could | あるとよい。後回しにできる |

- **充足状況:**

  | 値 | 意味 |
  |---|---|
  | 充足 | 今のコードが要件どおりに動く（試験の有無は「試験」欄で別に示す） |
  | 一部 | 主な場合は満たすが、条件・経路・画面によって満たさない所がある |
  | 未充足 | 今のコードは満たさない（実装済みの機能の中の欠け・規則との食い違いを含む） |
  | 承認待ち | ADR などの承認が出るまで作らないと決めている |
  | HOLD | 作らないと決めて保留している（この章の範囲には該当なし） |

- **受入基準:** Given / When / Then か、具体的な確かめ方。
- **根拠:** 設計書の節と、主なコードの場所。
- **試験:** その要件を確かめている既存の試験のファイル名。無ければ「なし」。OpenAPI の契約試験（全エンドポイントがあること）にしか名前が出ないものも「なし」とする。

### 1.2 根拠の略号

| 略号 | 文書 |
|---|---|
| BD02 | [基本設計 02 機能設計と業務の流れ](../basic-design/02_functions_and_flows.md) |
| BD03 | [基本設計 03 画面設計](../basic-design/03_screens.md) |
| BD05 | [基本設計 05 インターフェース設計](../basic-design/05_interfaces.md) |
| DD01 | [詳細設計 01 バックエンド中核](../detailed-design/01_backend_core.md) |
| DD02 | [詳細設計 02 基盤とデータ](../detailed-design/02_platform_and_data.md) |
| DD03 | [詳細設計 03 TSTE バックエンド](../detailed-design/03_tste_backend.md)（GOV-02 だけ） |
| DD05 | [詳細設計 05 Web の基盤](../detailed-design/05_web_foundation.md) |
| DD06 | [詳細設計 06 Web: 人中心のネットワーク画面](../detailed-design/06_web_network_screens.md) |
| DD07 | [詳細設計 07 Web: チーム設計画面](../detailed-design/07_web_team_design_screens.md)（GOV-02 だけ） |
| DD08 | [詳細設計 08 Web: 仕事と成長の画面](../detailed-design/08_web_work_and_growth_screens.md)（GOV・DRF の部分） |

コードの場所は、`api:` が `services/api/`、`web:` が `apps/web/` から見たパス。試験のファイルは、API が `services/api/tests/`、Web の単体が `apps/web/tests/`、E2E が `tests/e2e/` から見たパスで書く。

### 1.3 NET 全体に通じる約束

次の約束は NET のどの機能にも効く。個々の要件としては、括弧内の行で確かめる。

- 見るのは本人の関係だけ。どの API も「誰の」を引数に取らず、本人を本人確認から決める。管理者・上長向けの集計 API と組織単位の集計を持たない（HC-R1・HC-R4。FR-NET-02.11、FR-NET-08.3、FR-NET-09.5、FR-NET-18.3）。
- 関係の強さ・活性は、本人と直接の相手の線にだけ載せる。2-hop の経路と推薦の応答には出さない（FR-NET-02.12、FR-NET-06.6）。
- 推薦・投影・状態は決まった式だけで計算し、機械学習を使わない（FR-NET-02.14、FR-NET-06.2〜06.4）。
- 欠けたデータを「関係が弱い」証拠にしない（FR-NET-03.3、FR-NET-06.2）。
- 人を中心性・関係の数・役職で並べない。点数・順位・百分率を人に付けない（FR-NET-02.7、FR-NET-06.7、FR-NET-08.1、FR-NET-11.1）。

---

## 2. NET 人中心のネットワーキング

### NET-01 ホーム（My Work Hub とつながり）

- **概要:** 上段に仕事の状況（案件の目的・役割、次の行動、判断の件数）を TCI・DFI から読んで出し、下段に本人のつながり（Ramp・再接続・新しい出会い・関係を育てる・気づき・ギャップ・最近の動き・行動の記録）を出す。
- **利用者・ロール:** 本人
- **画面:** SC-CMN-01 `/`（UI-01）
- **API:** `GET /me/home-feed`、`/me/recommendations`、`/me/network-ramp`、`/me/insights`、`/me/network-gaps`、`/me/action-outcomes`（上段は TCI・DFI の API を読むだけ）
- **スイッチ:** 常時（上段のカードは F-TCI・F-DFI に従う）
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-01.1 | 上段の作業ハブは TCI・DFI の結果を読むだけで、次の行動を期限の早い順に最大 5 件並べ、人を並べないこと | Must | 充足 | Given 判断の依頼と必読資料がある When ホームを開く Then 次の行動が期限順に最大 5 件で、人の一覧・順位が無い | BD02 §2.1.6、BD03 SC-CMN-01、DD06 §2.1 | `work-hub.test.tsx`、`work-hub-model.test.ts` |
| FR-NET-01.2 | 作業ハブの各カードは独立に読み込み・失敗・再試行し、TCI・DFI が無効なら「この環境では…有効になっていません」とだけ出すこと | Should | 充足 | 1 枚のカードの API を失敗させても、ほかのカードが表示される。F-TCI を切るとカードは注記だけになる | DD06 §2.1.7 | `work-hub.test.tsx` |
| FR-NET-01.3 | 次の行動の「見送る」と気づきの「今は表示しない」は、このブラウザにだけ 30 日（最大 50 件）残し、サーバーに送らないこと | Must | 充足 | 見送った後、ネットワーク要求が出ず、localStorage に id と時刻だけが残り、30 日後に消える | BD03 §1.8、DD06 §6.2 | `insight-dismissals.test.tsx`、`next-action-dismissals.test.ts` |
| FR-NET-01.4 | つながりの区画に、まずつながりたい人（Ramp の対象者だけ）・再びつながりたい人・新しくつながれそうな人・関係を育てておくと良さそうな人を、各 3 件まで出すこと | Should | 充足 | P001（対象外）では Ramp 区画が無く、新入社員のペルソナでは出る。RECONNECT・DISCOVER の区画がある | BD03 SC-CMN-01、DD06 §2.1.2 | `vs003.spec.ts` |
| FR-NET-01.5 | 最近の動きに、14 日以内に本人が記録した 1 対 1 の交流、30 日以内の再会、休眠に入った関係を、1 人 1 行・新しい順に最大 5 件出すこと | Should | 一部 | Given 最後の交流から 100 日たった DORMANT の相手がいる When ホームを開く Then 最近の動きに「関係に変化がありました」の行が出る | BD02 §2.1.6、DD01 §5.4・§12 #3、`api:app/application/home_feed.py:111-115` | `application/test_home_feed_updates.py`、`api/test_home_feed.py` |
| FR-NET-01.6 | ホームに百分率・点数・順位・バーを出さず、Ramp の点数も出さないこと | Must | 充足 | 画面の文字に %・点・位が無く、progressbar の役割を持つ要素が無い | BD03 SC-CMN-01、DD06 §2.1.10 | `work-hub.test.tsx`、`home-insights.test.tsx` |
| FR-NET-01.7 | 推薦の読み込みに失敗しても、気づき・ギャップ・最近の動き・行動の記録は、それぞれの取得結果に従って出ること | Should | 未充足 | `/api/recommendations` だけを失敗させても、気づきとギャップの区画が出る | DD06 §8 #19、`web:features/home/home-screen.tsx:399-403` | なし |
| FR-NET-01.8 | おすすめのカードから「グラフで確認」を押すと、その人を選んだ状態でマイネットワークが開くこと | Should | 未充足 | `/network?focus=<id>` を開くと、その人のドロワーが開いている | BD02 §3.1、DD06 §8 #1、`web:features/home/home-screen.tsx:349` | `vs003.spec.ts`（URL だけを確認） |
| FR-NET-01.9 | ホームのおすすめを外す「×」ボタンに、読み上げられる名前を付け、送信の成否を知らせること | Should | 未充足 | 「×」に `aria-label` があり、送信後に結果の文が出る | DD06 §8 #21 | なし |

注:
- FR-NET-01.5: 休眠（DORMANT）は「最後の交流から 90 日以上」で決まるのに、フィードは「最後の交流が 30〜90 日前」の DORMANT だけを出す。重なるのは 90 日ちょうどだけで、休眠の行はほぼ出ない。
- FR-NET-01.7: `["recommendations"]` の失敗で下段をまとめて隠している。
- FR-NET-01.8: `/network` は `focus` のクエリを読まない（FR-NET-02.13 と同じ原因）。

### NET-02 マイネットワーク（自分中心のグラフ）

- **概要:** 本人を中心に 1-hop・2-hop の人をグラフで出し、選んだ人から広げる。配置は保ったまま足していく。
- **利用者・ロール:** 本人
- **画面:** SC-NET-01 `/network`（UI-04）
- **API:** `GET /me/network`、`POST /me/network/expand`
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-02.1 | 最初の投影は、中心 1 人、1-hop 最大 24 人、2-hop の予告 最大 12 人（最大 37 点）にすること | Must | 充足 | P001 の投影で 1-hop ≤ 24、teaser ≤ 12 | BD02 §2.1.4、DD01 §5.3.1・§9.3、`api:app/domain/network_projection.py:35-36` | `domain/test_network_projection.py`、`commands/test_projection_review.py` |
| FR-NET-02.2 | 1 回の展開で増える人を最大 8 人にすること | Must | 充足 | 展開の前後で、新しく見える人の数が 8 以下 | DD01 §5.3.7、`network_projection.py:37` | `domain/test_network_projection.py`、`application/test_network_projection.py` |
| FR-NET-02.3 | 見えている人が 60 人（ソフト上限）に達したら知らせ、展開は止めないこと | Should | 充足 | 60 人の投影で通知が出て、展開のボタンが押せる | DD01 §9.3、DD06 §3.8 | `smoke.spec.ts`、`network-screen.test.tsx` |
| FR-NET-02.4 | 見えている人が 80 人（ハード上限）を超える投影を作らないこと（展開の残り枠は 80 − 今の数） | Must | 一部 | 79 人の状態で展開しても 80 を超えない。検索から人を足しても 80 を超えない | DD01 §5.3.2、DD06 §8 #4、`api:app/domain/projections.py:248` | `domain/test_network_projection.py` |
| FR-NET-02.5 | 2-hop の人 1 人あたりの経路を最大 3 本にすること | Must | 充足 | 投影の各 teaser の経路が 3 本以下 | DD01 §9.3、`network_projection.py:40` | `domain/test_network_projection.py` |
| FR-NET-02.6 | 1-hop は状態ごと・組織ごとに 1 人ずつ入れてから関連度で埋め、強い人だけで埋めないこと（休眠ほど「思い出す価値」を高く見る） | Should | 充足 | 状態が 3 種以上ある本人の投影に、DORMANT と WEAK の人が含まれる | BD02 §2.1.4、DD01 §5.3.4 | `domain/test_network_projection.py` |
| FR-NET-02.7 | 点の大きさを「今の関連度」で決め、職位（`career_level`）を使わないこと | Must | 充足 | 投影の計算に `career_level` が使われていない（コードで確かめる） | DD01 §10.8 | `domain/test_network_projection.py` |
| FR-NET-02.8 | 線の太さを強さ（0.64 / 0.35 で 3 段）、濃さを活性（0.60 / 0.25 で 3 段）で決め、DORMANT は破線、2-hop は点線で控えめに描くこと | Should | 充足 | 強さ 0.70 の線が THICK、活性 0.30 の線が MEDIUM | DD01 §5.3.8、DD06 §3.3、`network_projection.py:719-731` | `domain/test_network_projection.py`、`graph-foundation.test.ts` |
| FR-NET-02.9 | 展開と検索で人を足すとき、既にある点を消さず、並べ替えず、座標を動かさないこと | Must | 充足 | 展開の前後で、既存の点の座標が一致する | BD02 §2.1.4、DD06 §3.7 | `graph-interaction.test.ts`、`graph-foundation.test.ts` |
| FR-NET-02.10 | 接点を記録した後も、展開・検索で足した人をグラフに残すこと | Should | 一部 | 2 回展開した後に接点を記録しても、展開で出た人が消えない | DD06 §8 #3、`web:features/network/network-screen.tsx:555-566` | なし |
| FR-NET-02.11 | サーバーは展開の状態を持たず、展開の履歴から毎回作り直し、他人を中心にした投影を作らないこと | Must | 充足 | 履歴に見えていない人を入れると 400 `INVALID_NETWORK_EXPANSION` | DD01 §4.15・§10.1 | `application/test_network_projection.py` |
| FR-NET-02.12 | 2-hop の経路の線に、本人以外どうしの関係の強さ・活性・状態を載せないこと | Must | 充足 | 投影の経路エッジに指標の項目が無い（型で禁止） | DD01 §10.1、`api:app/domain/projections.py:159-174` | `domain/test_network_projection.py`、`commands/test_projection_review.py` |
| FR-NET-02.13 | 他の画面から `/network?focus=<人>` で来たとき、その人を選んだ状態にし、接点の記録を始められること | Should | 未充足 | `/network?focus=<P018 の id>` を開くとドロワーが P018 で開いている | BD02 §3.1、DD06 §8 #1 | `vs003.spec.ts`（URL だけを確認） |
| FR-NET-02.14 | 同じ入力とデータからは同じ投影を返すこと（乱数・機械学習を使わない） | Must | 充足 | 同じ履歴で 2 回展開し、結果が一致する | DD01 §4.15・§10.8 | `domain/test_network_projection.py`、`graph-foundation.test.ts` |

注:
- FR-NET-02.4: サーバーは 80 を超える投影を作れないが、Web の検索結果の追加（`graph/search-projection.ts`）は上流を通らずに点を足すので 80 を超えうる。60 人の通知も上流の `meta.softLimitExceeded` でなく画面の直書き（`visibleCount >= 60`）で判定している。
- FR-NET-02.10: 保存後に引数なしの既定の投影で置き換える。既定の投影に展開の結果が入るかはコードから確定できない（要確認）。
- FR-NET-02.13: `NetworkScreen` がクエリを読まない。ホームと `/connect` の導線（FR-NET-01.8、FR-NET-11.4）がこれに頼っている。

### NET-03 人物の詳細

- **概要:** 選んだ人との関係の事実（いつから・最後の接点・共通の文脈・タイムライン）をドロワーと人物ページに出す。条件つきで閲覧を記録する（NET-13）。
- **利用者・ロール:** 本人
- **画面:** SC-NET-01 のドロワー、SC-NET-07 `/people/[personId]`（UI-11 は関係の概要のみ）
- **API:** `GET /people/{personId}`
- **スイッチ:** 常時
- **状態:** 実装済み（公開職務プロフィールは未実装）

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-03.1 | 選んだ人との最後の接点・つながり開始・知っている期間・共通の文脈（知人・活動・コミュニティ・スキル・プロジェクト 各 8 件まで）・タイムライン（12 件まで）を出すこと | Should | 充足 | P018 の詳細で、共通の文脈が各 8 件以下、タイムラインが 12 件以下 | DD01 §5.8.3〜§5.8.5、§9.6 | `api/test_api_v01.py`、`network-screen.test.tsx` |
| FR-NET-03.2 | 関係の強さを数・段階・バーで出さないこと | Must | 充足 | ドロワーと人物ページに強さの数値・段階が無い | BD03 SC-NET-07、DD06 §2.3.6 | `network-screen.test.tsx` |
| FR-NET-03.3 | 履歴が少ない相手（2 人だけの交流 1 件以下か確からしさ 0.45 未満）を「弱い」と言わず、「記録されている履歴が限られています」と書くこと | Must | 充足 | 交流 1 件の相手の詳細に履歴の注記が出て、「弱い」の語が無い | DD01 §5.8.3 | `network-screen.test.tsx`、`api/test_api_v01.py` |
| FR-NET-03.4 | 他人のスキルは公開したものだけ、活動は公開範囲（非公開・つながりのある人・同じ組織）に従って出すこと | Must | 充足 | 相手の非公開スキルが共通のスキルに出ない | DD01 §5.8.1・§10.4・§10.5 | `api/test_skill_visibility.py` |
| FR-NET-03.5 | 関係の状態を日本語の言葉で出すこと | Should | 一部 | ドロワーの状態バッジが「久しぶりのつながり」などで、`DORMANT` などの内部値が出ない | DD06 §8 #10、`web:features/network/person-detail-drawer.tsx:426-430` | なし |
| FR-NET-03.6 | 処理の無いボタン（「メッセージ」「コーヒーに誘う」「紹介を依頼」「すべてを見る」）を押せる状態で出さないこと | Should | 一部 | 押せるボタンはどれも何かが起きる。未対応のものは無効で「近日対応予定」 | BD03 SC-NET-01、DD06 §8 #2 | なし |
| FR-NET-03.7 | 人物ページに公開職務プロフィール（自己申告／確認済み／未確認のスキル、経験、Role、相談できる領域、更新日）を出せること | Could | 承認待ち | — | BD02 §5.1、BD03 §6.2（UI-11。Slice 7 の判断・DEC-05 待ち） | なし |

注:
- FR-NET-03.5: 人物ページは日本語に変換しているが、ドロワーは内部値をそのまま出す。
- FR-NET-03.6: 紹介パスの小さいボタンは無効と「近日対応予定」で明示しているが、ドロワー上部の 3 つの行動ボタンなどには `onClick` が無い。

### NET-04 接点の記録

- **概要:** 対面の接点を本人が記録し、その相手との関係を計算し直す。
- **利用者・ロール:** 本人
- **画面:** SC-NET-01 のドロワー内フォーム（SC-NET-01 の記録）
- **API:** `POST /interactions`
- **スイッチ:** 常時
- **状態:** 実装済み（「メンタリング」は CI・本番想定の DB で保存に失敗する）

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-04.1 | 本人が記録する対面の 8 種類（立ち話・コーヒー・ランチ・ディナー・コミュニティ・活動・その他・メンタリング）だけを受け付け、チャット・メールの本文、位置、音声の項目を持たないこと | Must | 充足 | 種類 `TEAMS_CHAT` は 422/400。未知の項目（本文など）は 422 | BD02 §2.1.3、DD01 §9.7・§10.8 | `application/test_interaction_capture.py`、`api/test_interaction_capture.py` |
| FR-NET-04.2 | 相手を 1〜5 人にすること | Should | 充足 | 6 人目を足せない（画面）、6 人の要求は 422 | DD01 §9.7、`api:app/models/interactions.py:27` | `vs003.spec.ts`、`api/test_interaction_capture.py` |
| FR-NET-04.3 | 日時は過去 30 日以内で未来でなく、本人と相手の入社日より後であること | Should | 充足 | 31 日前・未来・入社前の日時は 400 `INVALID_INTERACTION` | DD01 §5.9 | `application/test_interaction_capture.py` |
| FR-NET-04.4 | 本人を相手にした記録を受け付けないこと | Should | 充足 | 相手に本人を入れると 400 | DD01 §5.9 | `application/test_interaction_capture.py` |
| FR-NET-04.5 | 同じ依頼 ID の再送は二重に保存せず（同じ内容なら 200 で再送扱い）、内容が違えば 409 `IDEMPOTENCY_CONFLICT` を返すこと | Should | 一部 | 同じ `clientRequestId` で文脈タグだけ変えた要求が 409 になる | DD01 §4.20・§12 #20、`api:app/application/interactions.py:222-244` | `api/test_interaction_capture.py`、`capture-writes.spec.ts` |
| FR-NET-04.6 | 記録と、本人と各相手のペアの関係の再計算を 1 つのトランザクションで行うこと | Must | 充足 | 休眠の P018 とのコーヒーを記録すると P001–P018 が RECONNECTED になる | DD01 §5.9 | `capture-writes.spec.ts`、`application/test_interaction_capture.py` |
| FR-NET-04.7 | 「メンタリング」の接点を、マイグレーションで作った DB（CI・本番想定）にも保存できること | Should | 未充足 | Alembic で作った PostgreSQL に `MENTORING_SESSION` を記録すると 201 になる | BD02 §2.1.3、DD02 §12 #1、`api:migrations/versions/20260809_0002_nc005_persistence.py:132-148` | なし |

注:
- FR-NET-04.5: 再送の照合が `context_tag` と `business_context_ref` を比べないので、それだけが違う要求は 409 でなく 200（再送）になる。
- FR-NET-04.7: API とモデルの Enum は `MENTORING_SESSION` を持つが、マイグレーション 0002 の CHECK 制約の値に無く、後でも直していない。保存は CHECK 違反で 500 になると読める（`create_all` の DB では起きない）。実際の DB では未確認。
- 相手が複数のとき、相手どうしの関係は全件再計算まで古いまま（要件ではなく既知の動き。DD01 §12 #19）。

### NET-05 メンバーを探す

- **概要:** 名前・公開スキル・本部で人を探す。何が探せて何が未実装かを画面に一覧する。
- **利用者・ロール:** 本人
- **画面:** SC-NET-03 `/people`（UI-05）
- **API:** `GET /people/search`、`GET /skills`
- **スイッチ:** 常時
- **状態:** 実装済み（コミュニティ・知識・案件の検索は未実装）

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-05.1 | 表示名・役割・拠点・主組織名・見えるスキル名の部分一致で探し、表示名順に 1 回 1〜50 件（既定 20、画面は 30 件）を返し、続きはカーソルで読めること | Should | 充足 | `limit=51` は 422。改ざんしたカーソルは 400 `INVALID_CURSOR` | DD01 §4.18・§5.8.6〜§5.8.7 | `api/test_api_v01.py` |
| FR-NET-05.2 | 人気・閲覧数・混合のランキングで並べず、画面にそう書くこと | Must | 充足 | 画面に「人気や閲覧数での並びは、ありません。」があり、並びは表示名順 | BD02 §2.1.7、BD03 SC-NET-03 | `discovery-categories.test.tsx` |
| FR-NET-05.3 | 他人の非公開スキルでは見つからないこと | Must | 充足 | 相手が非公開にしたスキルの ID で探すと 0 件 | DD01 §10.4 | `api/test_skill_visibility.py` |
| FR-NET-05.4 | 本人を検索結果に出さないこと | Could | 充足 | 空の検索語で本人が含まれない | DD01 §4.18 | `api/test_api_v01.py` |
| FR-NET-05.5 | 探せるもの（人・公開スキル・資産）と未実装のもの（コミュニティ・知識・案件）を画面に一覧すること | Should | 充足 | 未実装の行に「未実装」と出る。F-TCI のときだけ資産のリンクが出る | BD03 SC-NET-03 | `discovery-categories.test.tsx` |
| FR-NET-05.6 | 気づきから来たとき本部で絞り込み、外せること | Could | 充足 | `?organizationId=` で開くと絞り込みの印が出て、外せる | DD06 §2.12 | `explore-organization-filter.test.tsx`、`people-page.test.tsx` |
| FR-NET-05.7 | コミュニティ・知識・案件を探せること | Could | 未充足 | — | BD02 §5.1、BD03 §6.2 | なし |
| FR-NET-05.8 | 検索の失敗を、空の結果と区別して表示すること | Should | 未充足 | 検索 API を失敗させると、失敗の文が出る | DD06 §8 #18 | なし |

注:
- FR-NET-05.7: 未着手。画面には未実装と明記している（FR-NET-05.5）。
- FR-NET-05.8: 今は失敗の表示が無く、空と区別できない。

### NET-06 おすすめと反応

- **概要:** RECONNECT（つながりを取り戻す）・DISCOVER（新しく出会う）・INVESTMENT（関係を築き始める）を種類ごとに分けて理由つきで出し、本人が「あとで・見送り・不要・連絡済み」で外す。
- **利用者・ロール:** 本人
- **画面:** SC-NET-04 `/recommendations`（UI-13）、SC-CMN-01 `/`
- **API:** `GET /me/recommendations`、`POST /me/recommendations/feedback`
- **スイッチ:** 常時
- **状態:** 実装済み（目的「成長」「貢献」は未実装）

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-06.1 | おすすめを RECONNECT・DISCOVER・INVESTMENT の区画に分け、種類をまたいで並べ替えないこと（ADR-020 R-4） | Must | 充足 | 応答で RECONNECT の後に DISCOVER がつながるだけで、画面は 3 区画に分かれる | BD02 §2.1.5、DD01 §10.7 | `api/test_recommendations.py`、`recommendation-studio.test.tsx`、`v7-screens.spec.ts` |
| FR-NET-06.2 | RECONNECT の候補は、交流の記録があり本人との状態が DORMANT か WEAK で過去の深さが 0.3 以上の人だけとし、深さ×（1−活性）×確からしさの大きい順に並べること（記録の無い人を「疎遠」として出さない） | Must | 充足 | 交流の記録が無い人が RECONNECT に出ない | BD02 §2.1.5、DD01 §5.2.1 | `domain/test_recommendation_engine.py`、`api/test_recommendations.py` |
| FR-NET-06.3 | DISCOVER の候補は、まだ関係が浅い人（NEW、深さ 0.3 未満の WEAK、記録なし）で共通のプロジェクト・コミュニティ・活動があるか同じ組織の人とし、共通のプロジェクト 3 点・コミュニティ 2 点・活動 1 点で並べ、本人以外どうしの関係を使わないこと（ADR-020 R-5） | Must | 充足 | 候補の計算に第三者の関係の強さが入らない。非公開の活動は使わない | DD01 §5.2.2・§10.7、`api:app/domain/discover_engine.py:102-113` | `domain/test_discover_engine.py`、`api/test_recommendations.py` |
| FR-NET-06.4 | INVESTMENT の候補は本人との強さが 0.4 未満で公開スキルが 1 つ以上ある人とし、順位を付けず週ごとに入れ替わる決まった並びにし、理由文は事実だけにすること（ADR-020 R-1・R-2） | Must | 充足 | 同じ週の 2 回の要求で並びが同じ。公開スキルの数で並ばない | DD01 §5.2.4・§10.7 | `api/test_recommendations.py`、`recommendation-studio.test.tsx` |
| FR-NET-06.5 | 件数を種類ごとに既定 3 件、1〜6 件で選べ、選んだ件数はこのブラウザに残すこと | Should | 充足 | `limit=7` は 422。BFF は 1〜6 以外を渡さない | BD02 §2.1.5、DD01 §9.4 | `recommendation-limit.test.ts`、`recommendations-proxy.test.ts`、`api/test_recommendations.py` |
| FR-NET-06.6 | 応答に関係の強さ・活性・確からしさ・休眠比を出さないこと（過去の深さは RECONNECT だけ） | Must | 充足 | DISCOVER・INVESTMENT の応答に `historicalDepth` が無い | DD01 §4.21・§10.1 | `api/test_recommendations.py` |
| FR-NET-06.7 | 人の点数・順位・優先度・役割を画面に出さず、「どれも、人の優劣を示すものではありません。」と書くこと | Must | 充足 | カードに点・順位が無く、注記がある | BD03 SC-NET-04 | `recommendation-studio.test.tsx` |
| FR-NET-06.8 | 反応で同じ人を一定期間外すこと: 見送り 28 日、あとで 60 日、不要 90 日、連絡済み 28 日、同じ理由の候補をまとめて外す（API のみ）180 日 | Should | 充足 | 「あとで」を送ると 59 日目まで出ず、61 日目に候補に戻りうる | BD02 §2.1.5、DD01 §5.2.5 | `api/test_recommendations.py`、`recommendation-studio.test.tsx` |
| FR-NET-06.9 | 反応は `(本人, clientRequestId)` で冪等にし、本人への反応を受け付けないこと | Should | 充足 | 同じ ID の再送は 200、内容違いは 409、本人宛ては 400 `SELF_FEEDBACK` | DD01 §4.22 | `api/test_recommendations.py` |
| FR-NET-06.10 | 外した人の分を次の候補で埋め、指定した件数まで出すこと | Could | 一部 | 3 件のうち 1 人を外した後も、候補が残っていれば 3 件出る | DD01 §12 #7、`api:app/application/recommendations.py:216-254` | なし |
| FR-NET-06.11 | おすすめに出すスキル名と INVESTMENT のスキルの絞り込みは公開スキルだけにし、絞り込みの値を保存しないこと | Must | 充足 | 非公開のスキル名で絞ると 0 件 | DD01 §10.4 | `api/test_skill_visibility.py`、`recommendations-proxy.test.ts` |
| FR-NET-06.12 | 人と資料を混ぜた一覧を作らず、目的「仕事」は TCI の画面へのリンクにすること | Should | 充足 | 目的「仕事」は F-TCI のときだけリンクになる | BD02 §2.1.5 | `recommendation-studio.test.tsx` |
| FR-NET-06.13 | 目的「成長」「貢献」のおすすめを出せること | Could | 未充足 | — | BD02 §5.1、BD03 §6.2 | なし |

注:
- FR-NET-06.3: R-5 は ADR-020（Proposed）の規則で、実データの前に Privacy・Network の担当の確認が条件（BD02 §5.2）。
- FR-NET-06.10: RECONNECT・DISCOVER は件数を絞った後に反応で外すので、外した分だけ件数が減る（INVESTMENT は外してから絞る）。基本設計はこの動きをそのまま書いている。
- FR-NET-06.13: 画面には「未実装」「出ていないのは、該当する人がいないからではありません。」と書いている（充足）。

### NET-07 Network Ramp

- **概要:** 入社 365 日以内の人（新卒・経験者の両方）に、フェーズと「まずつながりたい人」を出す。
- **利用者・ロール:** 本人（入社 365 日以内）
- **画面:** SC-NET-08 `/ramp`（ナビに無く、ホームから）、SC-CMN-01 `/`
- **API:** `GET /me/network-ramp`
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-07.1 | 新卒と経験者の両方を、入社から 365 日未満の間 Ramp の対象にすること | Must | 充足 | 入社 364 日の経験者は `eligible: true`、365 日は false | BD02 §2.1.6、DD01 §5.5 | `domain/test_ramp_engine.py`、`api/test_network_ramp.py` |
| FR-NET-07.2 | フェーズを次で決めること。新卒: 30 日未満 BELONG、90 日未満かつ活発 5 人未満 LEARN_CONNECT、180 日以上かつ活発 5 人以上 ACTIVATE、ほか EXPAND。経験者: 30 日未満 LAND_CONNECT、90 日未満 EXPAND、活発 3 人以上 ACTIVATE、ほか EXPAND | Should | 充足 | 入社 60 日・活発 2 人の新卒は LEARN_CONNECT | DD01 §5.5、`api:app/domain/ramp_engine.py:99-117` | `domain/test_ramp_engine.py` |
| FR-NET-07.3 | まずつながりたい人を、同じ組織 3 点＋共通コミュニティ 1 つあたり 2 点で上位 3 人選び、点数を画面に出さないこと | Should | 充足 | 応答・画面に点数が無く、理由のタグだけが出る | DD01 §5.5、BD03 SC-NET-08 | `domain/test_ramp_engine.py`、`api/test_network_ramp.py` |
| FR-NET-07.4 | 対象外の人が `/ramp` を開いたら、ホームへ戻すこと | Should | 充足 | P001 で `/ramp` を開くと `/` に移る | BD02 §2.1.6 | `vs003.spec.ts` |
| FR-NET-07.5 | 読み込みに失敗したとき、失敗の文とナビを出すこと | Should | 未充足 | API を失敗させると、ナビと失敗の文が出る | DD06 §8 #18、`web:features/ramp/network-ramp-view.tsx:62-64` | なし |
| FR-NET-07.6 | 入社からの日数を、ほかの計算と同じ UTC の日付で数えること | Could | 一部 | サーバーのローカル日付と UTC がずれる時間帯でも、フェーズが変わらない | DD01 §12 #18 | なし |

注:
- FR-NET-07.3: 既に交流を始めた NEW の相手と、点が 0 の人も上位 3 人に入りうる（DD01 §12 #16。意図か不明）。
- FR-NET-07.5: 失敗時は何も描かず、ナビも出ない。
- FR-NET-07.6: `date.today()`（サーバーのローカル日付）と `joined_at.date()`（UTC）を比べている。

### NET-08 ネットワーク状況

- **概要:** 自分のつながりの件数と、平均値を言葉で出す。
- **利用者・ロール:** 本人
- **画面:** SC-NET-02 `/network/health`
- **API:** `GET /me/network-health`
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-08.1 | 件数は「数 / 総数」の文字で出し、百分率・進捗バー・メーターを出さないこと | Must | 充足 | 画面に % と progressbar・meter の役割が無い | BD02 §2.1.6、BD03 SC-NET-02 | `network-health-view.test.tsx`、`v7-screens.spec.ts` |
| FR-NET-08.2 | 平均の強さ・相互性・経路の多様性を数値で出さず、3 段の言葉で出すこと | Should | 充足 | 画面に小数が無い | DD06 §2.7 | `network-health-view.test.tsx` |
| FR-NET-08.3 | 本人を含む関係だけを数え、本人にだけ返すこと | Must | 充足 | API が「誰の」を引数に取らない | DD01 §5.6・§10.1 | `api/test_network_health_renewal.py` |
| FR-NET-08.4 | 「活発」＝ACTIVE＋CLOSE、「再会」＝30 日以内の RECONNECTED、「再接続の目安」＝DORMANT か WEAK で深さ 0.3 以上・最後の交流から 60 日超、を `metrics-v1` の 1 か所で決めること | Should | 充足 | 推薦の RECONNECT と「再接続の目安」が同じ条件を使う | BD02 §2.1.2、DD01 §9.2 | `domain/test_metrics_definitions.py`、`api/test_network_health_renewal.py` |
| FR-NET-08.5 | 冒頭に「接点の多寡がその人の価値を示すものではありません。」と書くこと | Must | 充足 | 文がある | BD03 SC-NET-02 | `network-health-view.test.tsx` |
| FR-NET-08.6 | 読み込みの失敗を `role="alert"` で知らせ、再試行できること | Could | 一部 | API を失敗させると alert と再試行のボタンが出る | DD06 §8 #18 | なし |

注:
- FR-NET-08.2: 平均値の 3 段の言葉（良好・普通・確認中など）が、UI-04 の不採用事項「関係の強さを数値や段階で出さない（HC-R1）」とどう整理されるかは、コードから読み取れない（DD06 §8 #11）。本人だけが見る平均である点を含め、確認が要る。
- FR-NET-08.6: 失敗の文は出るが、alert の役割も再試行も無い。

### NET-09 ギャップと気づき

- **概要:** つながりの無い組織・他拠点との接点の少なさ（ギャップ）と、そこから作る気づき（組織への橋渡し・スキルの公開の提案）を出す。
- **利用者・ロール:** 本人
- **画面:** SC-CMN-01 `/`
- **API:** `GET /me/network-gaps`、`GET /me/insights`
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-09.1 | ギャップとして、つながりの無い組織（先頭 2 件。3 つ以上欠けると重要度 HIGH）と、他拠点の相手が 30% 未満であることを、合わせて最大 3 件出すこと | Should | 充足 | 4 組織とつながりの無い本人で、組織のギャップが 2 件・HIGH | DD01 §5.7・§9.5 | `api/test_api_v01.py` |
| FR-NET-09.2 | 気づきとして、組織への橋渡し（その組織のメンバーを探す）と、スキルが全部非公開のときの公開の提案を、最大 3 件出し、保存しないこと | Should | 充足 | 気づきを開いても、DB に何も書かれない | DD01 §5.7・§10.3 | `domain/test_insights.py`、`api/test_insights_api.py`、`home-insights.test.tsx` |
| FR-NET-09.3 | 「つながりが無いことは評価と関係ない」と明記し、判断・予測・順位の言葉を使わないこと（HC-R2） | Must | 充足 | 注記があり、「リスク」「低い」などの語が無い | DD01 §10.2、`api:app/domain/insights.py:66-69` | `home-insights.test.tsx`、`domain/test_insights.py` |
| FR-NET-09.4 | 気づきの「今は表示しない」は、このブラウザにだけ 30 日（最大 50 件）残し、サーバーに送らないこと | Must | 充足 | 押してもネットワーク要求が出ない | BD02 §2.1.6 | `insight-dismissals.test.tsx` |
| FR-NET-09.5 | ギャップ・気づきを組織単位の集計として管理者・上長に出さないこと（HC-R4） | Must | 充足 | 管理者向けのギャップの API が無い | DD01 §10.1 | `test_context_boundaries.py` |

注: ギャップの重要度 `LOW` は作られない（HIGH か MEDIUM だけ。DD01 §12 #24）。要件ではないので表に入れていない。

### NET-10 スカウト

- **概要:** スキルを 1 つ選び、そのスキルを公開している人を出す。
- **利用者・ロール:** 本人
- **画面:** SC-NET-06 `/scout`（UI-05 の一部）
- **API:** `GET /scout/search`
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-10.1 | そのスキルを公開した人と、その人の公開スキルだけを出すこと | Must | 充足 | 非公開にした人は出ず、カードに非公開のスキルが無い | DD01 §5.12・§10.4、`api:app/api/routes/scout.py:33,41-44` | なし |
| FR-NET-10.2 | 結果を決まった順に並べること | Should | 未充足 | 同じ条件で 2 回呼ぶと同じ順になる（並びの規則がコードにある） | DD01 §12 #14、`api:app/infrastructure/persistence/repositories.py:394-401` | なし |
| FR-NET-10.3 | 本人を結果に出さないこと | Could | 未充足 | 本人が公開したスキルで探しても、本人が出ない | DD01 §5.12・§12 #14 | なし |
| FR-NET-10.4 | スキルの候補をキーボードで選べること | Should | 未充足 | ↓と Enter で候補を選べる | DD06 §8 #17、`web:features/scout/scout-view.tsx:146-151` | なし |
| FR-NET-10.5 | 取得の失敗を、0 人の結果と区別して表示すること | Should | 未充足 | API を失敗させると失敗の文が出る | DD06 §8 #18 | なし |

注:
- FR-NET-10.2: SQL に ORDER BY が無く、DB の返す順になる。件数の上限も無い。
- FR-NET-10.4: 候補は `onMouseDown` だけで選ぶ。

### NET-11 関係を深める

- **概要:** スキル領域を選ぶと、そのスキルを公開している人を「直接声をかけられる」「紹介経由」「今から育てたい」の 3 区分で出す。
- **利用者・ロール:** 本人
- **画面:** SC-NET-05 `/connect`（UI-05 の一部）
- **API:** `GET /me/business-networking-candidates`
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-11.1 | そのスキルを公開した人だけを 3 つの区分（直接・紹介経由・育てたい）に分け、各区分 5 人までにし、点数を出さず、0 件の区分は出さないこと | Must | 充足 | 応答の各区分が 5 人以下で、カードに点数が無い | BD02 §2.1.7、DD01 §5.11 | `api/test_skill_visibility.py` |
| FR-NET-11.2 | 区分の判定に、本人以外どうしの関係の強さを使わないこと（HC-R1、ADR-020 R-5 と同じ方針） | Must | 未充足 | 仲介者と相手の関係の強さを変えても、区分が変わらない | BD02 §2.1.7、DD01 §5.11・§12 #4、`api:app/api/routes/business_networking.py:150-156,184-189` | なし |
| FR-NET-11.3 | 区分の中を公開スキルの数で並べず、順位を付けないこと（ADR-020 R-1 と同じ方針） | Must | 未充足 | 公開スキルの多い人が常に先頭に来ない | DD01 §12 #5、`business_networking.py:208-215` | なし |
| FR-NET-11.4 | 「接点を記録 →」で、その人を選んだ状態のマイネットワークを開くこと | Should | 未充足 | 押すと `/network` でその人のドロワーと記録フォームが開く | DD06 §8 #1、`web:features/connect/connect-view.tsx:77` | なし |
| FR-NET-11.5 | 「紹介を依頼」は外部への送信が承認されるまで無効にし、「近日対応予定」と書くこと | Must | 充足 | ボタンが disabled で文がある | BD02 §2.1.7・§5.1 | なし |
| FR-NET-11.6 | 取得の失敗を、0 件の結果と区別して表示すること | Should | 未充足 | API を失敗させると失敗の文が出る | DD06 §8 #18 | なし |

注:
- FR-NET-11.2: 本人との強さが 0.4〜0.5 か記録なしのとき、「本人と 0.5 以上の仲介者 m が、相手 p と 0.4 以上」で「紹介経由」にする。m–p は本人以外どうしの関係で、DISCOVER が ADR-020 R-5 でやめた使い方。HC-R1 の解釈が要る。
- FR-NET-11.3: `sort_key = -len(skill_names)`。対象が集合なので同点の順も実行ごとに変わりうる。英語の文言には「ranked in 3 tiers」とある（DD06 §8 #24）。
- FR-NET-11.4: FR-NET-02.13 と同じ原因。

### NET-12 スキルの自己申告と公開

- **概要:** 本人がスキルを登録し、1 つずつ公開・非公開を切り替える。登録した時点は非公開。
- **利用者・ロール:** 本人
- **画面:** SC-CMN-02 `/settings`（UI-10）
- **API:** `GET/POST /me/skills`、`PATCH/DELETE /me/skills/{skill_id}`
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-12.1 | 登録したスキルを非公開で作り、本人が 1 つずつ公開するまで他人に見せないこと | Must | 充足 | 登録直後のスキルが、検索・おすすめ・スカウトに出ない | BD02 §2.1.8、DD01 §10.4 | `api/test_skill_visibility.py` |
| FR-NET-12.2 | 本人は自分のスキルを公開・非公開とも全部見られ、公開の切替と削除ができること | Should | 充足 | 切り替えた後の一覧で `isPublic` が変わる。削除で一覧から消える | DD01 §4.6〜§4.9 | なし |
| FR-NET-12.3 | 追加・公開切替の応答が、保存された行の値と一致すること | Could | 一部 | 2 回目の追加の応答が、1 回目の `declaredAt` と公開状態を返す。持っていないスキルの公開切替は 404 | DD01 §12 #10、`api:app/api/routes/me.py:169-174,192-201` | なし |
| FR-NET-12.4 | スキルの追加の候補をキーボードで選べること | Should | 未充足 | ↓と Enter で候補を選べる | DD06 §8 #17、`web:features/settings/settings-view.tsx:277-282` | なし |
| FR-NET-12.5 | スキルが全部非公開でも不利益は無いと書き、公開は提案するだけにすること | Must | 充足 | 気づきの文に不利益なしの注記がある | DD01 §10.4、`api:app/domain/insights.py:77-91` | `home-insights.test.tsx` |

注:
- FR-NET-12.3: 既存でも 201・`isPublic=false`・`declaredAt=今` を返す。持っていないスキルの公開切替も 200 を返す。削除は存在を見ずに 204。
- 試験: スキルの追加・公開切替・削除の振る舞いの試験は無い（OpenAPI の契約試験だけ）。

### NET-13 プロフィール閲覧の相互表示

- **概要:** 双方が同意しているときだけ、誰が自分のプロフィールを見たかを本人に出す。同意の取り消しで記録を全部消す。
- **利用者・ロール:** 本人
- **画面:** SC-CMN-02 `/settings`（UI-10）、SC-CMN-03 `/settings/privacy`（UI-30）
- **API:** `GET /me/profile-views`、`GET/PUT /me/profile-view-sharing`（記録の契機は `GET /people/{personId}`）
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-13.1 | 同意の既定を「未同意」にし、チェックを先に入れないこと | Must | 充足 | 初めて開くとチェックが外れていて、`enabled: false` | BD02 §2.1.8、DD01 §10.6 | `api/test_profile_view_sharing.py`、`settings-profile-view-sharing.test.tsx`、`privacy-view.test.tsx` |
| FR-NET-13.2 | 見た人と見られた人の両方が同意しているときだけ閲覧を記録し、同じ相手は 1 時間に 1 回までにすること（同意前に閲覧を記録しない） | Must | 充足 | 片方だけ同意の状態で人物ページを開いても、記録が増えない | DD01 §4.19・§5.13 | `api/test_profile_view_sharing.py` |
| FR-NET-13.3 | 閲覧者の一覧は、過去 30 日・最大 50 人・今も同意している人だけを、見られた本人にだけ出し、見た側には何も返さないこと | Must | 充足 | 同意を取り消した人の過去の閲覧が一覧に出ない | DD01 §4.10・§10.6 | `api/test_profile_view_sharing.py` |
| FR-NET-13.4 | 同意を取り消したら、同意の行と、本人が見た記録・見られた記録を全部消すこと | Must | 充足 | 取り消し後、本人に関わる閲覧の行が 0 件 | DD01 §4.12、`repositories.py:966-982` | `api/test_profile_view_sharing.py`、`v7-screens.spec.ts` |
| FR-NET-13.5 | 取り消しの前に、記録が全部消えることを示して確認を挟むこと | Should | 一部 | `/settings` と `/settings/privacy` のどちらで外しても、確認が出る | BD03 SC-CMN-02、DD06 §8 #16 | `privacy-view.test.tsx`、`settings-profile-view-sharing.test.tsx` |
| FR-NET-13.6 | 本人が開いていない相手の閲覧を記録しないこと | Must | 一部 | 接点を 3 人で記録した後、同席者の詳細の再取得で閲覧が記録されない | DD06 §8 #30、`api:app/api/routes/people.py:150-157` | なし |

注:
- FR-NET-13.5: `/settings/privacy` は 2 段階で確認するが、`/settings` のチェックボックスは押した瞬間に PUT して記録が消える（注意文は出す）。
- FR-NET-13.6: 接点の保存後に同席者全員の `["person-detail", id]` を再取得し、それが上流で閲覧の記録の契機になる。双方同意かつスロットル外なら、本人が「見た」とは言えない閲覧が記録されうる。上流側での確認が要る。

### NET-14 公開範囲と同意の一覧

- **概要:** 公開スキル・閲覧の相互表示・TCI の反応と 30 日計画について、誰に・何のために・いつまで見えるかと今の状態を一覧し、同意と取り消しをする。
- **利用者・ロール:** 本人
- **画面:** SC-CMN-03 `/settings/privacy`（UI-30）
- **API:** NET-12・NET-13 の API（TCI の行は F-TCI のときだけ）
- **スイッチ:** 常時
- **状態:** 実装済み（同意の履歴・目的別の公開は未実装）

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-14.1 | 情報の種類ごとに「誰に見えるか／何のために／いつまで／いまの状態」を出すこと | Must | 充足 | 各カードに 4 つの事実がある | BD03 SC-CMN-03、DD06 §2.14 | `privacy-view.test.tsx` |
| FR-NET-14.2 | 同意は本人が押したときだけ成立させ、状態を色だけでなく文字で書くこと | Must | 充足 | 押す前は「未同意」、押した後だけ「同意」 | BD03 SC-CMN-03 | `privacy-view.test.tsx`、`v7-screens.spec.ts` |
| FR-NET-14.3 | TCI の反応と最初の 30 日の計画の行は、F-TCI が有効なときだけ出すこと | Should | 充足 | F-TCI を切ると TCI の行が無い | DD06 §2.14 | `privacy-view.test.tsx` |
| FR-NET-14.4 | 「ここに無いもの」（外部連携・通知はしていない、同意の履歴はまだ記録していない、チーム設計への希望の共有は別画面）を書き、未承認の外部連携・通知の設定を作らないこと | Must | 充足 | 一覧に「ここに無いもの」があり、通知の設定が無い | BD03 SC-CMN-03 | `privacy-view.test.tsx` |
| FR-NET-14.5 | カードごとに独立して読み込み・失敗・再試行し、状態が分かるまで同意のボタンを出さないこと | Should | 充足 | 1 枚の API を失敗させても、ほかのカードは出る | BD03 SC-CMN-03 | `privacy-view.test.tsx` |
| FR-NET-14.6 | 点数・順位・百分率を出さないこと | Must | 充足 | 画面に % と順位の語が無い | DD06 §2.14.4 | `privacy-view.test.tsx` |
| FR-NET-14.7 | 同意と取り消しの履歴、目的別の公開を管理できること | Could | 承認待ち | — | BD02 §5.1（DEC-05）、BD03 §6.2（D20） | なし |

### NET-15 行動の記録（価値台帳）

- **概要:** 14〜90 日前に「連絡済み」にした相手のうち、関係が深まった人数を出す。
- **利用者・ロール:** 本人
- **画面:** SC-CMN-01 `/`
- **API:** `GET /me/action-outcomes`
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-15.1 | 14〜90 日前に本人が「連絡済み」にした相手のうち、今 ACTIVE・CLOSE・RECONNECTED の人数を数えること | Should | 充足 | 20 日前に連絡済みにした 2 人のうち 1 人が ACTIVE なら「2 人のうち 1 人」 | BD02 §2.1.6、DD01 §5.10 | なし |
| FR-NET-15.2 | 本人の記録だけを数え、本人にだけ返し、人ごとの評価に使わないこと | Must | 充足 | API が「誰の」を引数に取らない | DD01 §10.1 | なし |

注: 振る舞いの試験が無い（OpenAPI の契約試験だけ）。計算はルーターの中にあり、application を通っていない（DD01 §12 #6）。

### NET-16 推薦の効果の測定（IRA）

- **概要:** 登録した参加者を推薦あり／なし（holdout）に分け、14 日の窓で「連絡したか」だけを数え、10 人未満の組を伏せて報告する。行動の記録は残さない。
- **利用者・ロール:** 運用者（コマンド）
- **画面:** なし
- **API:** 推薦 API の中のゲート、コマンド `ira_measurement`
- **スイッチ:** 鍵と割合を設定したときだけ（未設定なら何もしない）
- **状態:** 実装済み（ADR-019 は Proposed）

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-16.1 | 鍵（32 バイト以上）と holdout の割合（千分率）が設定されていなければ、測定を何もしないこと | Must | 充足 | 未設定で推薦を取っても、IRA の表に行が増えない | BD02 §2.1.9、DD01 §9.8 | `api/test_measurement_gate.py` |
| FR-NET-16.2 | 運用者がコマンドで登録した参加者だけを対象にすること | Must | 充足 | 未登録の人が推薦を取っても窓が開かない | DD02 §8.6 | `commands/test_ira_measurement.py`、`api/test_measurement_gate.py` |
| FR-NET-16.3 | 参加者ごとの窓は 14 日で、「推薦を見たか」「交流を記録したか」の 2 つの真偽値だけを持ち、行動の記録を残さないこと（HC-R3） | Must | 充足 | 窓の表の列が真偽値 2 つと時刻だけ。ゲートは人の ID しか受け取らない | DD01 §10.3、`api:app/domain/effect_measurement.py:1-9` | `domain/test_effect_measurement.py`、`test_ira_boundary.py` |
| FR-NET-16.4 | holdout の群には推薦を出さないこと（空の一覧を返す） | Must | 充足 | holdout の参加者の推薦が 0 件 | DD01 §4.21 | `api/test_measurement_gate.py` |
| FR-NET-16.5 | 窓を閉じたら月×群×コホートの人数に足して窓を捨て、報告は 10 人未満の組を伏せ、合計を出さないこと | Must | 充足 | 9 人の組が「(非表示)」で、合計の行が無い | DD02 §8.6、`effect_measurement.py:192-221` | `domain/test_effect_measurement.py`、`commands/test_ira_measurement.py` |
| FR-NET-16.6 | 書き込むコマンドは既定でドライランにし、`--commit` には `--operator` を求め、出力に個人の識別子を出さないこと | Must | 充足 | `--commit` だけでは終了コード 1。出力に UUID が無い | DD02 §8 共通 | `commands/test_ira_measurement.py` |
| FR-NET-16.7 | 実際の参加者で測る前に、ADR-019 の承認と Privacy・Network の担当の承認を得ること | Must | 承認待ち | 承認の記録がリポジトリにある | BD02 §5.2 | なし |

注: `.env.example` は IRA の変数を「コマンドだけが使う」と書くが、API のゲートも読んで書き込む（DD02 §12 #9）。

### NET-17 協働の成果の記録

- **概要:** 協働の成果のイベントを本人の記録として保存する API。呼ぶ画面は無い。
- **利用者・ロール:** 本人
- **画面:** なし（中継とクライアント関数はあるが、呼ぶ画面が無い）
- **API:** `POST /me/collaboration-outcomes`
- **スイッチ:** 常時
- **状態:** 実装済み（API のみ）

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-17.1 | 協働の成果を、行為者＝本人の記録として保存すること | Could | 充足 | 201 で `eventId` が返り、行為者が本人 | DD01 §4.13 | なし |
| FR-NET-17.2 | 保存した成果を外部（人事評価・配置）へ送る経路を持たないこと（HC-R3） | Must | 充足 | 送信先の設定・コードが無い | DD01 §10.3 | `test_context_boundaries.py` |
| FR-NET-17.3 | 受け付けたメンバー・スキルの ID が実在することを確かめること | Could | 未充足 | 存在しない人の ID を送ると 404 | DD01 §4.13 | なし |

注: FR-NET-17.3 は、今は存在を確かめずに JSON 文字列で保存する。冪等でもない（毎回新しい `event_id`）。

### NET-18 拠点の一覧・本人の情報

- **概要:** 本人の基本情報（氏名・役割・所属）と、拠点の一覧を返す。外枠・設定・検索が使う。
- **利用者・ロール:** 本人
- **画面:** 外枠（CMN-01）、SC-CMN-02 `/settings`
- **API:** `GET /me`、`GET /people/me`、`GET /people/locations`
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-NET-18.1 | 本人の表示名・役割・主組織・拠点・写真を返すこと | Should | 充足 | P001 で `/people/me` を呼ぶと 200 | DD01 §4.3・§4.17 | なし |
| FR-NET-18.2 | 拠点の一覧を、重複なし・昇順で、空を除いて返すこと | Could | 充足 | 応答に空文字と重複が無い | DD01 §4.16 | なし |
| FR-NET-18.3 | 本人の情報は本人確認から決め、他人を指す引数を取らないこと | Must | 充足 | API の引数に人の ID が無い | DD01 §10.1 | `api/test_api_v01.py` |

注: `/me` と `/people/me` は同じ内容を別の実装で返す（DD01 §12 #12）。`/api/locations` は画面から呼ばれていない（DD05 §11 #7）。

---

## 3. CMN 共通

### CMN-01 外枠

- **概要:** 全ページの先頭に「合成データ / Shadow Mode / 正式な社内システム未接続」の帯、左に共通のナビ、日本語・英語の切替、本人の表示を置く。
- **利用者・ロール:** 全員
- **画面:** 全ページ
- **API:** `GET /me`（BFF は `/api/people/me`）
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-CMN-01.1 | 全ページの先頭に「合成データ / Shadow Mode / 正式な社内システム未接続」の帯を出すこと | Must | 充足 | `/`・`/network`・`/settings`・`/settings/privacy` に帯がある | BD02 §2.8、DD05 §5 | `synthetic-banner.test.tsx`、`shell-smoke.spec.ts` |
| FR-CMN-01.2 | 左に共通のナビと本人の表示を置き、狭い画面ではメニューに収め、Escape で閉じられること | Should | 充足 | 390px 幅でメニューのボタンから開き、Escape で閉じる | DD05 §5.2 | `app-rail-session.test.tsx`、`shell-smoke.spec.ts` |
| FR-CMN-01.3 | 1440・1024・768・390px の幅で、横にはみ出さないこと | Should | 充足 | 各幅で `scrollWidth <= clientWidth` | DD05 §10 | `shell-smoke.spec.ts` |
| FR-CMN-01.4 | 文字と面の組み合わせで、コントラスト 4.5:1 以上を保つこと | Should | 充足 | トークンの組み合わせの試験が通る | DD05 §7.2 | `design-tokens-contrast.test.ts`、`network-dark-areas.test.ts` |
| FR-CMN-01.5 | 日本語・英語の切替が、全画面の文言と `<html lang>` に効くこと | Could | 一部 | EN に切り替えると、DFI・TCI・チーム設計などの画面も英語になる | BD03 §1.6、DD05 §11 #14 | `locale-context.test.tsx` |

注: FR-CMN-01.5 は、`translations.ts` を使う 12 部品だけが切り替わる。DFI・TCI・チーム設計・ジャーナル・成長・監査・管理・協働・探索・おすすめ・人物ページは日本語のまま。`<html lang="ja">` も変わらない。

### CMN-02 ナビの出し分け

- **概要:** 4 つのグループ（ワークスペース・つながりを探す・チームづくり・設定）に 12 の親項目を並べ、スイッチが切れた機能は出さない。
- **利用者・ロール:** 全員
- **画面:** 全ページ
- **API:** 各 `/api/<文脈>/features`（BFF）
- **スイッチ:** —
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-CMN-02.1 | 4 つのグループに 12 の親項目を並べ、ホームを先頭、公開・設定を最後にすること | Should | 充足 | すべて有効の環境でナビの親項目が 12 個 | DD05 §5.3 | `nav-model.test.ts` |
| FR-CMN-02.2 | スイッチが切れた機能（チーム・案件、判断・業務継続、判断の流れの集計、学びのジャーナル、成長のスタジオ）をナビに出さないこと | Must | 充足 | F-TCI を切るとチーム・案件の項目が無い。F-DFIA だけでは集計が出ない | BD02 §1.9、DD05 §5.3 | `nav-model.test.ts`、`app-rail-session.test.tsx` |
| FR-CMN-02.3 | スイッチが切れた機能の URL を直接開いたら、「この環境では、〈機能名〉はまだ有効になっていません。」とだけ出し、ほかの API を呼ばないこと | Must | 充足 | F-DFI を切って `/dfi` を開くと、注記だけで `/api/dfi/requests` を呼ばない | BD03 §1.5、DD05 §8.3 | `dfi-workspace.test.tsx`、`journal-view.test.tsx`、`growth-view.test.tsx`、`tci-workspace.test.tsx` |
| FR-CMN-02.4 | 今のページを示す `aria-current` を、最も長く一致する 1 項目だけに付けること | Should | 充足 | `/team-design/work` で「仕事の分け方」だけに付く | DD05 §5.4 | `nav-model.test.ts`、`app-rail-session.test.tsx` |
| FR-CMN-02.5 | 存在しないルートへのリンクと、重複した項目を出さないこと | Should | 充足 | ナビの全リンク先にページがある | DD05 §10 | `nav-model.test.ts` |

注: `/ramp` はナビに項目が無く、開いてもどれにも印が付かない（DD05 §5.4）。チーム設計にはスイッチが無く、常にナビに出る（DD05 §11 #17）。

### CMN-03 本人確認

- **概要:** 開発・試験はデモの本人（ペルソナ、各文脈のロールと操作者のヘッダー）、本番は OIDC だけ。本番で設定が無ければ閉じる。Web 側はログイン（認可コード＋PKCE）とセッションを持つ。
- **利用者・ロール:** 全員
- **画面:** 外枠のログイン・ログアウト
- **API:** `/api/session/*`（BFF）
- **スイッチ:** 文脈ごとの `*_AUTH`
- **状態:** 実装済み（中核の本番の本人確認と実 IdP の接続は承認待ち。DR-06）

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-CMN-03.1 | 開発・試験では、中核はペルソナ（ヘッダー `X-Network-Compass-Persona` か既定値）、各文脈はロールと操作者のヘッダーで本人を決めること | Should | 充足 | 存在しないペルソナは 401 `INVALID_DEVELOPMENT_PERSONA` | BD02 §2.8、DD02 §4.2・§4.5 | `api/test_api_v01.py`、`auth/test_gates.py` |
| FR-CMN-03.2 | 本番では各文脈を OIDC だけで使い、設定が無ければ 401 `<P>_AUTH_NOT_CONFIGURED`、`demo` の指定・JWKS の URL が無い・仮名化鍵が 32 バイト未満・issuer か audience が空なら起動しないこと | Must | 充足 | 本番で `TSTE_AUTH=demo` にすると起動に失敗する | DD02 §2.5・§4.3〜§4.4 | `auth/test_hardening.py`、`auth/test_gates.py`、`auth/test_oidc.py`、`auth/test_jwks.py` |
| FR-CMN-03.3 | 中核のネットワーキング（NET）も、本番で本人確認をして使えること | Must | 未充足 | 本番で正しいトークンを持つ本人が `/me/network` を呼ぶと 200 | BD02 §2.8・§5.2、DD01 §12 #1、`api:app/api/dependencies.py:35-40` | `api/test_api_v01.py`（本番で 401 になることだけ） |
| FR-CMN-03.4 | Web のログインは認可コード＋PKCE で行い、state を確かめ、短命の httpOnly Cookie を使い、戻り先を自サイトに限ること | Must | 充足 | 改ざんした戻り先は拒否される。トークンがブラウザに返らない | DD02 §4.6、DD05 §3.2 | `oidc-login.test.ts`、`session-status.test.ts` |
| FR-CMN-03.5 | どの文脈を OIDC にしても、Web にログインの入口が出ること | Should | 一部 | TCI だけを `oidc` にした環境でもログインのボタンが出る | DD02 §12 #4、DD05 §11 #5、`web:lib/server/oidc-login.ts:59-62` | `oidc-login.test.ts` |
| FR-CMN-03.6 | Web と API で本人確認の方式の判定を揃えること（綴り違いを `demo` とみなさない） | Should | 一部 | Web の `TSTE_AUTH=oidcx` が起動時か要求時に拒否される | DD02 §12 #5 | `identity-forward.test.ts` |
| FR-CMN-03.7 | 本番の Web は、ブラウザが申告したデモの本人ヘッダーを中継しないこと | Must | 充足 | 本番で `X-DFI-Actor` を付けた要求が、そのまま API に届かない | DD05 §3.5、DD02 §5.3 | `identity-forward.test.ts` |
| FR-CMN-03.8 | 実際の社内 IdP と接続すること | Must | 承認待ち | — | BD02 §5.2（DR-06、DEC-02、ADR-016 Proposed）、BD05 §5.1 | なし |

注:
- FR-CMN-03.3: `resolve_current_person_id` は本番で常に 401 `AUTHENTICATION_REQUIRED` を返し、OIDC を使う分岐が無い。BFF も中核のルートに本人の情報を何も渡さないので、画面は常に API 側の既定ペルソナ（コード既定 `A001`、Compose `P001`）として動く。DR-06 の決定待ち。
- FR-CMN-03.5: `loginConfig` は `TSTE_AUTH` か `DFI_AUTH` が `oidc` のときだけ有効。
- FR-CMN-03.6: Web は `oidc` 以外の値をすべて `demo` とみなし、API は不正値で起動しない。

### CMN-04 中継（BFF）

- **概要:** ブラウザからの要求を、許可表に当たるものだけ API に転送する。書き込みは Origin を確かめ、本人の情報を文脈ごとの規則で渡す。
- **利用者・ロール:** 全員
- **画面:** —
- **API:** `web:app/api/**`（59 ルート）
- **スイッチ:** —
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-CMN-04.1 | ブラウザは API を直接呼ばず、すべて BFF を通すこと | Must | 充足 | 画面のコードに API の直の URL が無い | BD05 §1.2、DD05 §3.1 | `api-proxy-writes.test.ts` |
| FR-CMN-04.2 | 文脈ごとの許可表（メソッドとパスの組）に当たらない要求を 404 にすること | Must | 一部 | `PUT /api/tste/me/activity` が 404 になる | BD02 §2.8、DD05 §11 #1 | `dfi-proxy.test.ts`、`tci-proxy.test.ts`、`journal-proxy.test.ts`、`growth-proxy.test.ts` |
| FR-CMN-04.3 | 書き込みは Origin が自サイト（と許可した追加の Origin）のときだけ転送し、ほかは 403 `ORIGIN_NOT_ALLOWED` にすること | Must | 充足 | Origin の無い POST は転送されず 403 | DD02 §5.2 | `api-proxy-writes.test.ts`、`identity-forward.test.ts` |
| FR-CMN-04.4 | `oidc` の文脈では、セッションのトークンを Bearer で渡し、ブラウザが申告したロール以外の本人ヘッダーを捨てること | Must | 充足 | `oidc` で `X-DFI-Actor` が API に届かない | DD02 §5.3 | `identity-forward.test.ts` |
| FR-CMN-04.5 | 本番で本人の分からない要求を、どのルートからも API に中継しないこと | Must | 一部 | 本番・本人確認未設定で `/api/tste/datasets/<id>/export` が 401 になる | BD02 §5.3、DD05 §3.4・§11 #4 | なし |
| FR-CMN-04.6 | 監査ルートの `limit` を 1〜200 に限ってから転送すること | Should | 一部 | `/api/tste/audit?limit=abc` と `/api/dfi/audit?limit=9999` が BFF で拒否される | DD05 §11 #2〜#3、DD08 §22 #5 | `governance-audit-route.test.ts` |

注:
- FR-CMN-04.2: TSTE の catch-all（`web:app/api/tste/[...path]/route.ts:8-15`）はパスだけを見て、メソッドを見ない。ほかの文脈はメソッドとパスの組で判定している。
- FR-CMN-04.5: 書き出しのルートだけが `identityHeaders ?? {}` で、本人の無いまま API に転送する。最終の判断は API 側。
- FR-CMN-04.6: TCI・ジャーナル・成長は検査するが、TSTE と DFI は検査しない。

### CMN-05 チーム設計の本人リンク

- **概要:** OIDC のログインと TSTE データセット上の人を結ぶ表を、データの持ち主がコマンドで管理する（1 人に 1 ログイン）。
- **利用者・ロール:** 運用者（コマンド）
- **画面:** なし
- **API:** コマンド `tste_identity_links`（`apply`・`revoke`・`list`）
- **スイッチ:** —
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-CMN-05.1 | 1 人に 1 ログインだけを結び、DB でも一意を強制すること | Must | 充足 | 同じ人に 2 つ目のログインを結ぼうとすると拒否される | DD02 §8.7 | `commands/test_tste_identity_links.py`、`migrations/test_identity_links_one_login_per_person.py` |
| FR-CMN-05.2 | ログイン（subject）を API と同じ方法で仮名化して保存し、出力にログイン ID を出さないこと | Must | 充足 | `list` の出力に subject が無い（仮名の先頭 8 文字だけ） | DD02 §8.7 | `commands/test_tste_identity_links.py` |
| FR-CMN-05.3 | 既定はドライランにし、`--commit` には `--operator` を求め、既存のログインの付け替えは `--allow-change` のときだけ行うこと | Must | 充足 | `--allow-change` なしの付け替えは終了コード 2 で何も書かない | DD02 §8 共通・§8.7 | `commands/test_tste_identity_links.py` |
| FR-CMN-05.4 | データセットに実在する人だけを受け付け、変更をチーム設計の監査に `MANAGE_IDENTITY_LINKS` として残すこと | Must | 充足 | 実行後、監査に追加・変更・削除の件数のコードが 1 件増える | DD02 §8.7、DD03 §9.1 | `commands/test_tste_identity_links.py` |
| FR-CMN-05.5 | 識別子を含む入力ファイルは、リポジトリの外・2 MiB 以下・UTF-8 のものだけ読むこと | Must | 充足 | リポジトリ内のファイルを渡すと拒否される | DD02 §8 共通 | `commands/test_tste_identity_links.py` |

### CMN-06 旧ルートの転送

- **概要:** 旧「チーム探し」`/project` を `/tste/scenarios` へ転送する（関係の強さで人を採点していたため廃止）。
- **利用者・ロール:** 全員
- **画面:** SC-TSTE-10 `/project`
- **API:** なし
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-CMN-06.1 | `/project` を開いたら `/tste/scenarios` へ転送すること | Should | 充足 | `/project` を開くと URL が `/tste/scenarios` になる | DD06 §2.15、`web:app/project/page.tsx` | なし |
| FR-CMN-06.2 | 関係の強さで人を採点してチームを作る画面を持たないこと（HC-R1、ADR-011） | Must | 充足 | 関係データを読んで人を並べる画面が無い | BD02 §1.9 | `tste/test_boundary.py` |

### CMN-07 エラーの形と要求 ID

- **概要:** すべてのエラーを `{error: {code, message, requestId}}` の形で返し、応答に要求 ID を付ける。画面はサーバーの詳細文を出さず、決まった日本語を出す。
- **利用者・ロール:** 全員
- **画面:** 全ページ
- **API:** 全 API
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-CMN-07.1 | API と BFF のすべてのエラーを `{"error": {"code", "message", "requestId"}}` の形で返すこと | Should | 一部 | `/api/business-networking` を `skillId` なしで呼ぶと、`error.code` を持つ本文が返る | DD02 §3.5、DD05 §11 #11 | `api/test_api_v01.py` |
| FR-CMN-07.2 | 入力の検査エラー（422）で、どの項目が悪いかなどの内部の詳細を応答に出さないこと | Must | 充足 | 422 の本文が `INVALID_REQUEST` と決まった文だけ | DD02 §3.5 | `api/test_api_v01.py` |
| FR-CMN-07.3 | 予期しない失敗は 500 `INTERNAL_ERROR` と決まった文で返し、詳細はログにだけ残すこと | Must | 充足 | 例外を起こすと、本文にスタックトレースが無い | DD02 §3.5 | `api/test_api_v01.py` |
| FR-CMN-07.4 | すべての応答に要求 ID（`X-Request-ID` ヘッダーと本文の `requestId`）を付け、ブラウザまで届けること | Could | 一部 | ブラウザが受けた応答に `X-Request-ID` ヘッダーがある | DD02 §3.4・§12 #16 | `api/test_api_v01.py` |
| FR-CMN-07.5 | 画面はサーバーの `message` を出さず、状態コードとコードから決まった日本語を出すこと | Must | 充足 | 各画面の失敗の文が固定文で、API の英文が出ない | BD02 §2.8、DD05 §8.1 | `dfi-workspace.test.tsx`、`tci-workspace.test.tsx`、`network-screen.test.tsx` |
| FR-CMN-07.6 | 本番で BFF が返す 401 `AUTH_NOT_CONFIGURED` を、「本人確認がまだ設定されていない」旨の文で出すこと | Should | 一部 | 本番・未設定で `/dfi` を開くと、操作者 ID の入力を促す文でなく、本人確認未設定の文が出る | BD03 §1.5、DD08 §22 #2 | `governance-view.test.tsx`（監査の画面だけ） |

注:
- FR-CMN-07.1: `/api/business-networking` だけが `422 {"detail": "skillId is required"}` を返す。502 も、汎用中継は `message` と `requestId` つき、書き出しは `code` だけ。
- FR-CMN-07.4: BFF の汎用中継が API の応答ヘッダーを落とすので、`X-Request-ID` はブラウザに届かない（本文の `requestId` は届く）。
- FR-CMN-07.6: 各文脈の文言表は `DFI_AUTH_NOT_CONFIGURED` のような接頭辞つきのコードしか見ないため、BFF 自身の 401（接頭辞なし）は「操作者IDを指定してください。」などの誤った文になる。監査の画面の `auditErrorText` だけは両方を拾う。

---

## 4. GOV 統制

### GOV-01 監査と機能の状態

- **概要:** 5 つの文脈（チーム設計・判断・チームの文脈・ジャーナル・成長）の監査の新しい 50 件と、任意機能の有効・無効を読むだけで出す。本人専用の記録を持つ文脈では「誰の操作か」を出さない。
- **利用者・ロール:** 管理者
- **画面:** SC-GOV-01 `/governance`（UI-35）
- **API:** `GET /tste/audit`、`/dfi/audit`、`/tci/audit`、`/journal/audit`、`/growth/audit`、各 `/api/<文脈>/features`（BFF）
- **スイッチ:** 常時（各文脈は自分のスイッチ）
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-GOV-01.1 | 5 つの文脈の監査を、新しい順に最大 50 件、日時・ロール・操作者・操作・結果・詳細コードの列で出すこと | Should | 充足 | 各文脈の表が 50 行以下で、列見出しとセル数が一致する | BD02 §1.7、DD08 §9.3 | `governance-view.test.tsx`、`v7-readonly.spec.ts` |
| FR-GOV-01.2 | 画面にボタン・入力欄・選択欄を 1 つも置かず、書き込みの要求を出さないこと | Must | 充足 | 画面の入力要素が 0 個で、GET/HEAD 以外の要求が 0 件 | DD08 §9.4 | `governance-view.test.tsx`、`v7-readonly.spec.ts` |
| FR-GOV-01.3 | 本人専用の記録を持つ文脈（チームの文脈・ジャーナル・成長）では、操作者の列を出さず、その旨を書くこと | Must | 充足 | TCI の表に操作者の列が無く、注記がある | BD02 §2.6、DD08 §9.3 | `governance-view.test.tsx`、`v7-readonly.spec.ts` |
| FR-GOV-01.4 | 本人専用の記録を持つ文脈の監査 API も、誰の操作かを管理者に返さないこと | Should | 一部 | `/tci/audit` の応答に操作者の ID が無い | BD02 §2.6 | なし |
| FR-GOV-01.5 | 監査には、問い・理由・本文などの文章を入れず、コードだけを残すこと | Must | 充足 | 監査の行の項目がロール・操作者・操作・結果・対象 ID・詳細コードだけ | BD02 §2.6、DD03 §9.1 | `tste/test_decisions.py`、`dfi/test_api.py` |
| FR-GOV-01.6 | 無効な文脈の監査は読まず、「この環境では有効になっていません。」と出すこと。読めなかったスイッチは無効として扱うこと | Should | 充足 | F-DFI を切ると `/api/dfi/audit` を呼ばない | DD08 §9.5〜§9.6 | `governance-view.test.tsx` |
| FR-GOV-01.7 | 読めなかった理由を、本人確認の未設定・管理者でない・本人確認ができない・その他の 4 つの文で出すこと | Should | 充足 | 403 で「管理者のロールでないため、読めません。」 | DD08 §9.6 | `governance-view.test.tsx` |
| FR-GOV-01.8 | 監査を読めるのを各文脈の管理者だけにすること（画面が閲覧者の代わりに管理者を名乗らないこと） | Must | 一部 | demo の環境で、メンバーを選んだブラウザから `/governance` を開くと読めない | BD02 §2.6、DD05 §11 #24、DD08 §22 #4 | `governance-view.test.tsx`、`auth/test_gates.py` |

注:
- FR-GOV-01.4: API は操作者を返し、画面で伏せているだけ（BD02 §2.6 に明記）。
- FR-GOV-01.8: API は各文脈で `admin` のロールを要求する。ただし画面の `fetchAudit` は閲覧者が誰でも `Role: admin`・`Actor: admin-demo` を送るので、demo の環境では誰でも読める。本番（OIDC）ではロールの主張は API がトークンに対して判定するが、この章の範囲では確かめていない。
- `/governance` が出す機能の状態は 5 つで、`/admin` は 7 つ（DD08 §22 #19）。

### GOV-02 チーム設計の監査ログ

- **概要:** チーム設計のすべての操作（許可・拒否）を新しい順に出す。
- **利用者・ロール:** TSTE の admin
- **画面:** SC-TSTE-08 `/tste/audit`
- **API:** `GET /tste/audit`
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-GOV-02.1 | チーム設計の操作は、許可・拒否のどちらでも、業務処理の前に監査を 1 件残すこと | Must | 充足 | ロールに許されない操作をすると、拒否の行が 1 件増える | DD03 §9.1、`api:app/tste/application/access.py:70-88` | `tste/test_decisions.py`、`tste/test_personal.py` |
| FR-GOV-02.2 | 監査の詳細は決まったコード（`^[A-Za-z0-9_:.\-]{1,80}$`）だけにし、自由記述（理由・目的の文面）を入れないこと | Must | 充足 | Override の理由を書いた判断の監査に、理由の文が無い | DD03 §9.1 | `tste/test_decisions.py` |
| FR-GOV-02.3 | 監査は TSTE の admin だけが、新しい順に 1〜200 件読めること | Must | 充足 | PL で `/tste/audit` を呼ぶと 403。画面は 403 の文を出す | DD03 §9.1、DD07 §3.8 | `tste/test_decisions.py`、`tste-decisions.test.tsx` |

### GOV-03 環境と設定

- **概要:** この環境の前提、7 つのスイッチの状態と環境変数名、S1〜S6 の目的、ロールとできること（人数なし）、外部の仕組みが未接続であることを読むだけで出す。
- **利用者・ロール:** 管理者（画面の制限は無い）
- **画面:** SC-GOV-02 `/admin`（UI-36）
- **API:** 各 `/api/<文脈>/features`（BFF）
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-GOV-03.1 | この環境の前提（データ・配置や人事への書き込み・本人確認・言語）、7 つのスイッチの状態と環境変数名、チーム設計の S1〜S6 の目的と有効・無効を出すこと | Should | 充足 | 機能の表が 7 行で、各行に環境変数名がある | DD08 §10.3 | `admin-view.test.tsx` |
| FR-GOV-03.2 | ロールとできることを出し、ロールごとの人数を出さないこと | Must | 充足 | ロールの表に数字の列が無い | DD08 §10.3・§10.5 | `admin-view.test.tsx` |
| FR-GOV-03.3 | 外部の仕組み（人事・配置、Teams・メール・カレンダー、学習の記録、通知の配信）をすべて「未接続」と出すこと | Must | 充足 | 4 行すべてが「未接続」で始まる | BD02 §2.6、DD08 §10.3 | `admin-view.test.tsx`、`v7-drafts.spec.ts` |
| FR-GOV-03.4 | 切替・保存・ロールの付与の操作を置かないこと | Must | 充足 | チェックボックスとボタンが 0 個 | DD08 §10.5 | `admin-view.test.tsx`、`v7-drafts.spec.ts` |
| FR-GOV-03.5 | 読めなかったスイッチを「無効（既定）」として出すこと | Should | 充足 | features の取得を失敗させると「無効（既定）」 | DD08 §10.3 | `admin-view.test.tsx` |
| FR-GOV-03.6 | 管理者だけがこの画面を開けること | Could | 一部 | メンバーとして開くと内容が出ない | BD02 §1.7 | なし |

注: FR-GOV-03.6 は、画面の制限が無く誰でも開ける。出すのは設定の事実だけで、個人のデータは無い。

### GOV-04 機能のスイッチ

- **概要:** 7 つの環境変数で任意機能を出し入れする。切れていれば API は経路を登録せず、Web は「有効になっていません」と出す。画面から切り替える手段は無い。
- **利用者・ロール:** 運用者（設定）
- **画面:** なし
- **API:** `/api/<文脈>/features`（BFF）
- **スイッチ:** —
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-GOV-04.1 | 7 つの環境変数（`NETWORK_COMPASS_DFI`・`_DFI_ANALYTICS`・`_TCI`・`_JOURNAL`・`_GROWTH`・`_TSTE_V3_SCENARIOS`・`_TSTE_CAPABILITY_GRAPH`）で任意機能を出し入れし、既定はすべて無効にすること。真の値は `1`・`true`・`yes`・`on`（前後の空白と大小を無視） | Must | 充足 | 何も設定しないと 7 つとも無効 | BD02 §1.1、DD02 §2、DD08 §20 | `tci-proxy.test.ts`、`admin-view.test.tsx` |
| FR-GOV-04.2 | スイッチが切れていれば、API はその経路を登録せず 404 を返すこと | Must | 充足 | F-DFI なしで `/api/v1/dfi/requests` が 404 | DD02 §3.6 | `dfi/test_api.py`、`tste/test_capability_graph.py` |
| FR-GOV-04.3 | 判断の流れの集計（F-DFIA）は、F-DFI も有効なときだけ有効にすること | Should | 充足 | F-DFIA だけでは集計の経路が無い | DD02 §3.6 | `dfi/test_api.py`、`nav-model.test.ts` |
| FR-GOV-04.4 | 画面から機能を切り替える手段を持たないこと | Must | 充足 | `/governance`・`/admin` に切替の操作が無い | BD02 §2.6 | `governance-view.test.tsx`、`admin-view.test.tsx` |
| FR-GOV-04.5 | Web と API でスイッチの値が食い違ったとき、どちらの画面も決まった文を出すこと | Could | 未充足 | Web だけ F-DFI を有効にした環境で `/dfi` を開くと、決まった文が出る | DD08 §22 #21 | なし |

注: FR-GOV-04.5 は、今の挙動がコードから読み取れない（API の応答コード次第）。API と Web の両方に同じ値を設定する前提で運用している（BD02 §1.1）。

### GOV-05 運用コマンド

- **概要:** 合成データの入れ直し（`demo_reset`）、API 契約の書き出しと照合（`export_openapi`）、グラフ投影の審査用出力（`projection_review`）。
- **利用者・ロール:** 運用者・開発者
- **画面:** なし
- **API:** コマンド
- **スイッチ:** —
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-GOV-05.1 | `demo_reset` は合成データを生成して検査し、失敗が 1 つでもあれば入れ替えず、通れば 1 つのトランザクションで事実を入れ替えて関係を計算し直すこと | Should | 充足 | 検査に失敗する家族を指定すると何も変わらない | DD02 §8.1 | `infrastructure/test_persistence.py`、`api/test_api_v01.py` |
| FR-GOV-05.2 | `demo_reset` の後に、消した人を指す古い行（協働の成果・閲覧・閲覧の同意）を残さないこと | Could | 一部 | SQLite の開発 DB で入れ直した後、`profile_views` に存在しない人を指す行が無い | DD02 §8.1・§12 #12 | なし |
| FR-GOV-05.3 | `export_openapi --check` で、コミット済みの API 契約と今のコードの差を検出すること | Should | 一部 | DFI のルートを変えると `--check` が失敗する | DD02 §8.2・§12 #8 | `commands/test_openapi.py` |
| FR-GOV-05.4 | `projection_review` は投影の上限（1-hop ≤ 24、teaser ≤ 12、可視 ≤ 80）と、経路の線に第三者の関係値が無いことを審査用に出し、何も書き込まないこと | Must | 充足 | CI が審査用の JSON と差分 0 で一致する | DD02 §8.3 | `commands/test_projection_review.py` |
| FR-GOV-05.5 | 個人のデータに書き込むコマンドは既定でドライランにし、`--commit` には `--operator`（1〜64 文字）を求め、出力に個人の識別子を出さないこと | Must | 充足 | 保持のコマンドを `--commit` なしで実行すると件数だけ出て何も消えない | DD02 §8 共通・§8.4 | `journal/test_journal_retention.py`、`growth/test_growth_retention.py`、`tci/test_tci_feedback_retention.py` |

注:
- FR-GOV-05.2: SQLite では外部キーが効かないので、CASCADE で消えるはずの行が残りうる（PostgreSQL では消える）。
- FR-GOV-05.3: `export_openapi` は実行時の環境のスイッチで登録された経路だけを書く。コミット済みの契約には DFI・TCI・ジャーナル・成長・根拠ネットワークの経路が無いので、それらの変更は `--check` で検出されない。
- `demo_reset` は合成データ専用で、ドライランを持たない（入れ替え専用のため要件にしない）。

### GOV-06 Enterprise Learning & ROI

- **概要:** 組織の学習・効果を集計する画面。
- **利用者・ロール:** —
- **画面:** UI-20 `/insights`（ルートなし）
- **API:** —
- **スイッチ:** —
- **状態:** 未実装（planned）

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-GOV-06.1 | 組織の学習と効果を集計して見る画面を持つこと | Could | 未充足 | — | BD02 §1.7・§5.1（Phase 3、DEC-08）、BD03 §6.1 | なし |
| FR-GOV-06.2 | 作る場合も、人ごとの数字・架空の効果値（ROI・向上率・利用率）を出さず、測っていない値は「未計測」とし、小さい組を伏せること | Must | 承認待ち | — | BD03 §6.1（UI-20）、BD02 §5.1（DEC-08 の集計の下限・財務の算定） | なし |

---

## 5. DRF 下書きの道具

DRF-02〜DRF-06 の 5 画面は同じ作りをしている（BD02 §2.7、BD03 §1.7、DD08 §12）。各画面の表の最後の行（共通）で、この共通の要件を確かめる。

- ブラウザの中だけで完結し、API・保存（localStorage・sessionStorage・サーバー）・送信・AI を持たない。タブを閉じると消える。
- 下書きが作れる状態で、本人が確認のチェックを入れたときだけ「コピー」を押せる。何かを変えるとチェックが外れる。
- 同じ入力からは同じ下書きになる。各欄 400 文字まで。送る・出すのは本人が自分のメールやチャット、正式な手続きで行う。

### DRF-01 協働の入口

- **概要:** 伝え方・リーダーの準備・ルールの見直しへの入口。Re:Align は S4〜S6 が有効なときだけチーム設計へリンクし、Team Agreement は「承認待ち」とだけ出す。
- **利用者・ロール:** 全員
- **画面:** SC-DRF-01 `/collaboration`（UI-08）
- **API:** `/api/tste/features`（BFF）だけ
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DRF-01.1 | 伝え方の下書き・リーダーの準備・ルールの見直しのカードを出し、各カードに「ブラウザの中だけで使います。保存も送信もしません。」と書くこと | Should | 充足 | 3 枚のカードとリンク先が正しい | DD08 §11.2 | `collaboration-hub.test.tsx` |
| FR-DRF-01.2 | 働き方の見直し（Re:Align）は、S4〜S6 のスイッチが有効なときだけチーム設計のシナリオ比較へのリンクにし、無効・読めないときは「この環境では有効になっていません。」とすること | Should | 充足 | `v3Scenarios: false` でリンクが無い | DD08 §11.2 | `collaboration-hub.test.tsx` |
| FR-DRF-01.3 | Team Agreement はリンクなしで「まだありません。…承認を待っています。」とだけ出し、未承認の保存を作らないこと | Must | 充足 | Team Agreement のカードにリンクが無い | BD03 SC-DRF-01 | `collaboration-hub.test.tsx` |
| FR-DRF-01.4 | チャットや会話の中身を集めず、チームや人の点数を出さないこと | Must | 充足 | 画面に点数が無く、会話を読む API を呼ばない | DD08 §11.1 | `collaboration-hub.test.tsx` |

### DRF-02 伝え方の下書き

- **概要:** 型（共有・依頼・判断の相談・指示の確認）を選び、目的・事実・まだ確かでないこと・期限などを分けて書くと、決まった型の連絡文の下書きになる。
- **利用者・ロール:** 全員
- **画面:** SC-DRF-02 `/collaboration/communication`（UI-24）
- **API:** なし
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DRF-02.1 | 4 つの型ごとに決まった欄を並べ、書いた欄だけで決まった型の下書きを作ること（同じ入力からは同じ文） | Should | 充足 | 同じ入力で `composeDraft` を 2 回呼ぶと同じ文字列 | DD08 §13.3 | `communication-bridge.test.tsx` |
| FR-DRF-02.2 | 宛先は種類（チームのメンバー・上司・関係者）だけで選び、人の名前を選ばせないこと | Must | 充足 | 宛先の選択肢に人名が無い | DD08 §13.3 | `communication-bridge.test.tsx` |
| FR-DRF-02.3 | 「AI」「トーン調整」「送信」を画面に出さないこと | Must | 充足 | 画面の文字にこれらの語が無い | DD08 §13.5 | `communication-bridge.test.tsx` |
| FR-DRF-02.4 | 健康・家族・人事評価など機微な内容を書かないよう示し、ハラスメントなどの相談は会社の公式窓口へ案内すること | Must | 充足 | 注記がある | DD08 §13.5 | `communication-bridge.test.tsx` |
| FR-DRF-02.5 | 確認の後に何かを変えたら、確認のチェックと「コピーしました」の表示を両方戻すこと | Should | 一部 | コピーした後に宛先を変えると、「コピーしました」が消える | DD08 §22 #7、`web:features/collaboration/communication-bridge.tsx:108-111` | `communication-bridge.test.tsx` |
| FR-DRF-02.6 | 共通（API・保存・送信・AI を持たない、確認の後だけコピー、各欄 400 文字） | Must | 充足 | 操作の間に fetch と Storage への書き込みが 0 件。確認前はコピーが無効 | DD08 §12.1 | `communication-bridge.test.tsx`、`v7-drafts.spec.ts` |

注: FR-DRF-02.5 は、宛先の変更だけが `setCopy("idle")` を呼ばない。

### DRF-03 リーダーの準備

- **概要:** 1on1 の準備・目的と任せる範囲・具体的なフィードバック・支援の約束の 4 つの型で、リーダー自身の準備を書く。
- **利用者・ロール:** リーダー
- **画面:** SC-DRF-03 `/collaboration/leadership`（UI-19）
- **API:** なし
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DRF-03.1 | 4 つの型ごとに決まった欄を並べ、型を切り替えたら値をすべて空に戻すこと | Should | 充足 | 型を変えると全欄が空 | DD08 §14.3〜§14.4 | `leadership-studio.test.tsx` |
| FR-DRF-03.2 | 確認のチェックの文言を「相手の私的な事情や評価を書いていないことを確かめました」にし、相手の健康・家族・私的な事情・人事評価を書かないよう注記すること | Must | 充足 | チェックと注記の文がある | DD08 §14.5 | `leadership-studio.test.tsx` |
| FR-DRF-03.3 | チームやメンバーの点数・気持ちの推定・メンバーの一覧・AI の要約を出さず、メンバーの記録やつながりを読まないこと | Must | 充足 | 画面に点数とメンバー一覧が無く、API を呼ばない | DD08 §14.1・§14.5 | `leadership-studio.test.tsx` |
| FR-DRF-03.4 | 共通（API・保存・送信・AI を持たない、確認の後だけコピー、各欄 400 文字） | Must | 充足 | 操作の間に fetch と Storage への書き込みが 0 件 | DD08 §12.1 | `leadership-studio.test.tsx`、`v7-drafts.spec.ts` |

### DRF-04 ルールの見直しの下書き

- **概要:** 合成のルール 3 件から選び、今の文の横に案を書き、理由・方向だけの見込み・試す範囲（サンプル案件のみ）・期間を添えて提案の下書きにする。
- **利用者・ロール:** 全員
- **画面:** SC-DRF-04 `/team-improvement/rules`（UI-28）
- **API:** なし
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DRF-04.1 | 合成のルール 3 件の今の文と案を並べ、空でなく今と違う項目だけを変更として数えること | Should | 充足 | 今と同じ文を案に書いても変更に数えない | DD08 §15.3 | `rule-evolution.test.tsx` |
| FR-DRF-04.2 | 試す範囲をサンプル案件 A か B だけにし、組織全体を選べないこと | Must | 充足 | 範囲の選択肢が 2 つだけ | DD08 §15.3 | `rule-evolution.test.tsx` |
| FR-DRF-04.3 | 見込みは方向だけにし、効果の数値を書かせないこと（効果は未計測） | Should | 一部 | 見込みの欄に数字を入れると、下書きが出ないか注意が出る | DD08 §15.5・§22 #8 | `rule-evolution.test.tsx` |
| FR-DRF-04.4 | 下書きの末尾を「承認されるまで、今のルールのままです。この下書きは何も変えていません。」とし、承認ボタンを置かないこと | Must | 充足 | 下書きの末尾の文と、承認ボタンが無いこと | DD08 §15.3・§15.5 | `rule-evolution.test.tsx` |
| FR-DRF-04.5 | 変える項目・理由・試す範囲が無いとき、または期間の終わりが始まりより前のときは下書きを出さず、足りないものを示すこと | Should | 充足 | 終わり < 始まりで「まだ足りないもの: 正しい期間…」 | DD08 §15.3 | `rule-evolution.test.tsx` |
| FR-DRF-04.6 | 共通（API・保存・送信・AI を持たない、確認の後だけコピー、各欄 400 文字） | Must | 充足 | 操作の間に fetch と Storage への書き込みが 0 件 | DD08 §12.1 | `rule-evolution.test.tsx`、`v7-drafts.spec.ts` |

注: FR-DRF-04.3 は、「数字は書かず、方向だけ」とプレースホルダーで促すだけで、数字の入力を止めない。

### DRF-05 AI の出力の見直し

- **概要:** 合成の AI 下書き 3 件から選び、6 つの観点（目的・根拠・前提・制約・反証・代替案）を本人が確認済み／未確認／未解決で印し、本人の説明を書くと、人へのレビュー依頼の下書きになる。
- **利用者・ロール:** 本人
- **画面:** SC-DRF-06 `/growth/review`（UI-18）
- **API:** なし
- **スイッチ:** 常時
- **状態:** 実装済み（見直しの保存は承認待ち）

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DRF-05.1 | 合成の下書き 3 件を、6 つの観点ごとに未確認・確認済み・未解決で印し、メモを書けること（初期はすべて未確認） | Should | 充足 | 6 つの観点にラジオ 3 つとメモがある | DD08 §16.3 | `ai-output-review.test.tsx` |
| FR-DRF-05.2 | 正誤の判定・点数・信頼度・承認を出さず、印の数は「自分で付けた印の数」で評価ではないと書くこと | Must | 充足 | 画面に「%」「スコア」「信頼度」が無い | DD08 §16.4〜§16.5 | `ai-output-review.test.tsx`、`v7-drafts.spec.ts` |
| FR-DRF-05.3 | 「私の説明」が空なら、レビュー依頼の下書きを出さないこと | Should | 充足 | 説明が空のとき「『私の説明』を書くと…」 | DD08 §16.3 | `ai-output-review.test.tsx` |
| FR-DRF-05.4 | ファイルの取り込みと持ち出しを持たず、実際の資料や社外秘を貼らないよう示すこと | Must | 充足 | 注記があり、ファイル入力が無い | DD08 §16.4 | `ai-output-review.test.tsx` |
| FR-DRF-05.5 | 見直しの内容を本人用に保存できること | Could | 承認待ち | — | BD02 §5.1（ADR-022 P-3、DEC-07） | なし |
| FR-DRF-05.6 | 共通（API・保存・送信・AI を持たない、確認の後だけコピー、各欄 400 文字） | Must | 充足 | 操作の間に fetch と Storage への書き込みが 0 件 | DD08 §12.1 | `ai-output-review.test.tsx`、`v7-drafts.spec.ts` |

### DRF-06 仕事の分け方の下書き

- **概要:** 合成の仕事 3 件から選び、作業ごとに「人が主導／AI が支援／自動化の候補／人の最終判断」を選んで下書きにする。正式な判断と個人の連絡先を扱う作業は自動化の候補にできない。
- **利用者・ロール:** 全員
- **画面:** SC-DRF-05 `/team-design/work`（UI-32）
- **API:** なし
- **スイッチ:** 常時
- **状態:** 実装済み

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DRF-06.1 | 合成の仕事 3 件を作業に分け、作業ごとに 4 つの分け方から選べること | Should | 充足 | 作業ごとの選択肢が「未定」＋4 つ | DD08 §17.3 | `work-design.test.tsx` |
| FR-DRF-06.2 | 正式な判断を含む作業と、個人の連絡先を扱う作業は、自動化の候補を選べなくし、理由を表示すること | Must | 充足 | 該当の作業で「自動化の候補」が disabled で、理由の文がある | BD02 §2.7、DD08 §17.3〜§17.4 | `work-design.test.tsx` |
| FR-DRF-06.3 | 題材に人の評価・配置・採用を含めないこと | Must | 充足 | 3 件の題材の文にこれらの語が無い | DD08 §17.5 | `work-design.test.tsx` |
| FR-DRF-06.4 | 開始のボタン・順位・点数を置かず、「自分で続けたい」は付けなくても不利にならないと書くこと | Must | 充足 | 開始ボタンが無く、注記がある | DD08 §17.5 | `work-design.test.tsx` |
| FR-DRF-06.5 | 全作業の分け方が決まるまで、または期間が逆向きの間は下書きを出さず、何を直すかを書くこと | Should | 充足 | 1 つでも未定なら「すべての作業の分け方を決めると…」 | DD08 §17.4 | `work-design.test.tsx` |
| FR-DRF-06.6 | 共通（API・保存・送信・AI を持たない、確認の後だけコピー、各欄 400 文字） | Must | 充足 | 操作の間に fetch と Storage への書き込みが 0 件 | DD08 §12.1 | `work-design.test.tsx`、`v7-drafts.spec.ts` |

### DRF-07 Team Agreement

- **概要:** チームの役割・レビュー・応答の目安の取り決めを、版つきで合意して残す。
- **利用者・ロール:** —
- **画面:** UI-34 `/collaboration/agreement`（ルートなし）
- **API:** —
- **スイッチ:** —
- **状態:** 承認待ち（ADR-023 T-1）

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DRF-07.1 | チームの役割・レビュー・応答の目安の取り決めを、版つきで合意して残せること | Could | 承認待ち | — | BD02 §1.8・§5.1（ADR-023 T-1、その前に Q-1 置き場所） | なし |
| FR-DRF-07.2 | 承認が出るまで、チームで共有して残す保存を作らず、入口には「承認を待っています」とだけ出すこと | Must | 充足 | `/collaboration/agreement` のルートが無く、入口にリンクが無い | BD03 §6.1 | `collaboration-hub.test.tsx` |

### DRF-08 Sustainability（業務の課題と施策）

- **概要:** チームで共有した業務の摩擦に、担当と期限を決めて改善を確かめる。
- **利用者・ロール:** —
- **画面:** UI-09 `/team-improvement`（ルートなし）
- **API:** —
- **スイッチ:** —
- **状態:** 承認待ち（ADR-023 T-2）

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DRF-08.1 | チームが明示的に共有した業務の課題に、担当と期限を決めて改善を確かめられること | Could | 承認待ち | — | BD02 §1.8・§5.1（ADR-023 T-2）、BD03 §6.1（D10） | なし |
| FR-DRF-08.2 | 離職リスク・心理的安全性・疲弊リスク・応答や夜間作業の監視を、個人にもチームにも出さないこと（HC-R2・HC-R4） | Must | 充足 | これらを計算・表示するコードと画面が無い | BD03 §6.1 | なし |

### DRF-09 Re:Align Workspace

- **概要:** S6 の見直しを、チームで記録して進める専用画面。
- **利用者・ロール:** —
- **画面:** UI-16 `/collaboration/realign`（ルートなし）
- **API:** —
- **スイッチ:** —
- **状態:** 承認待ち（ADR-023 T-3。今は TSTE-03 のタブだけ）

| ID | 要件 | 優先度 | 充足状況 | 受入基準 | 根拠 | 試験 |
|---|---|---|---|---|---|---|
| FR-DRF-09.1 | S6 の見直しを、チームで記録して進められること | Could | 承認待ち | — | BD02 §1.8・§5.1（ADR-023 T-3。T-1 の後） | なし |
| FR-DRF-09.2 | 承認が出るまで、S6 はチーム設計のシナリオ比較の中のタブ（F-S46 が有効なとき）と協働の入口からのリンクだけにすること | Should | 充足 | `/collaboration/realign` のルートが無い | BD03 §6.1、DD08 §11.2 | `collaboration-hub.test.tsx`、`tste-realign.test.tsx` |

---

## 6. 機能要件の集計表

### 6.1 機能ごと

| 機能 ID | 機能名 | 要件数 | 充足 | 一部 | 未充足 | 承認待ち |
|---|---|---|---|---|---|---|
| NET-01 | ホーム（My Work Hub とつながり） | 9 | 5 | 1 | 3 | 0 |
| NET-02 | マイネットワーク（自分中心のグラフ） | 14 | 11 | 2 | 1 | 0 |
| NET-03 | 人物の詳細 | 7 | 4 | 2 | 0 | 1 |
| NET-04 | 接点の記録 | 7 | 5 | 1 | 1 | 0 |
| NET-05 | メンバーを探す | 8 | 6 | 0 | 2 | 0 |
| NET-06 | おすすめと反応 | 13 | 11 | 1 | 1 | 0 |
| NET-07 | Network Ramp | 6 | 4 | 1 | 1 | 0 |
| NET-08 | ネットワーク状況 | 6 | 5 | 1 | 0 | 0 |
| NET-09 | ギャップと気づき | 5 | 5 | 0 | 0 | 0 |
| NET-10 | スカウト | 5 | 1 | 0 | 4 | 0 |
| NET-11 | 関係を深める | 6 | 2 | 0 | 4 | 0 |
| NET-12 | スキルの自己申告と公開 | 5 | 3 | 1 | 1 | 0 |
| NET-13 | プロフィール閲覧の相互表示 | 6 | 4 | 2 | 0 | 0 |
| NET-14 | 公開範囲と同意の一覧 | 7 | 6 | 0 | 0 | 1 |
| NET-15 | 行動の記録（価値台帳） | 2 | 2 | 0 | 0 | 0 |
| NET-16 | 推薦の効果の測定（IRA） | 7 | 6 | 0 | 0 | 1 |
| NET-17 | 協働の成果の記録 | 3 | 2 | 0 | 1 | 0 |
| NET-18 | 拠点の一覧・本人の情報 | 3 | 3 | 0 | 0 | 0 |
| CMN-01 | 外枠 | 5 | 4 | 1 | 0 | 0 |
| CMN-02 | ナビの出し分け | 5 | 5 | 0 | 0 | 0 |
| CMN-03 | 本人確認 | 8 | 4 | 2 | 1 | 1 |
| CMN-04 | 中継（BFF） | 6 | 3 | 3 | 0 | 0 |
| CMN-05 | チーム設計の本人リンク | 5 | 5 | 0 | 0 | 0 |
| CMN-06 | 旧ルートの転送 | 2 | 2 | 0 | 0 | 0 |
| CMN-07 | エラーの形と要求 ID | 6 | 3 | 3 | 0 | 0 |
| GOV-01 | 監査と機能の状態 | 8 | 6 | 2 | 0 | 0 |
| GOV-02 | チーム設計の監査ログ | 3 | 3 | 0 | 0 | 0 |
| GOV-03 | 環境と設定 | 6 | 5 | 1 | 0 | 0 |
| GOV-04 | 機能のスイッチ | 5 | 4 | 0 | 1 | 0 |
| GOV-05 | 運用コマンド | 5 | 3 | 2 | 0 | 0 |
| GOV-06 | Enterprise Learning & ROI | 2 | 0 | 0 | 1 | 1 |
| DRF-01 | 協働の入口 | 4 | 4 | 0 | 0 | 0 |
| DRF-02 | 伝え方の下書き | 6 | 5 | 1 | 0 | 0 |
| DRF-03 | リーダーの準備 | 4 | 4 | 0 | 0 | 0 |
| DRF-04 | ルールの見直しの下書き | 6 | 5 | 1 | 0 | 0 |
| DRF-05 | AI の出力の見直し | 6 | 5 | 0 | 0 | 1 |
| DRF-06 | 仕事の分け方の下書き | 6 | 6 | 0 | 0 | 0 |
| DRF-07 | Team Agreement | 2 | 1 | 0 | 0 | 1 |
| DRF-08 | Sustainability（業務の課題と施策） | 2 | 1 | 0 | 0 | 1 |
| DRF-09 | Re:Align Workspace | 2 | 1 | 0 | 0 | 1 |

HOLD の要件はこの章の範囲に無い（GRW-08 は別の章）。

### 6.2 領域ごと

| 領域 | 機能の数 | 要件数 | 充足 | 一部 | 未充足 | 承認待ち |
|---|---|---|---|---|---|---|
| NET | 18 | 119 | 85 | 12 | 19 | 3 |
| CMN | 7 | 37 | 26 | 9 | 1 | 1 |
| GOV | 6 | 29 | 21 | 5 | 2 | 1 |
| DRF | 9 | 38 | 32 | 2 | 0 | 4 |
| 計 | 40 | 223 | 164 | 28 | 22 | 9 |

### 6.3 先に見るべきもの（優先度 Must で、充足していない要件）

| ID | 充足状況 | 要点 |
|---|---|---|
| FR-NET-02.4 | 一部 | ハード上限 80 をサーバーは守るが、Web の検索の追加が上流を通らず超えうる |
| FR-NET-11.2 | 未充足 | 関係を深めるの「紹介経由」の判定に、本人以外どうしの関係の強さを使っている（HC-R1・ADR-020 R-5） |
| FR-NET-11.3 | 未充足 | 関係を深めるの区分の中を公開スキルの数で並べている（ADR-020 R-1） |
| FR-NET-13.6 | 一部 | 接点の保存後の再取得が、本人が開いていない相手の閲覧の記録の契機になりうる |
| FR-CMN-03.3 | 未充足 | 中核のネットワーキングは本番で常に 401。本番の本人確認の経路が無い（DR-06 待ち） |
| FR-CMN-04.2 | 一部 | TSTE の中継がメソッドを見ずに転送する |
| FR-CMN-04.5 | 一部 | 本番で TSTE の書き出しだけが本人なしで中継される |
| FR-GOV-01.8 | 一部 | 監査の画面が閲覧者の代わりに管理者を名乗る（demo の環境では誰でも読める） |

このほか、承認待ちの Must として FR-NET-16.7（IRA の実運用の承認）、FR-CMN-03.8（実 IdP の接続）、FR-GOV-06.2（集計画面を作る場合の条件）がある。
