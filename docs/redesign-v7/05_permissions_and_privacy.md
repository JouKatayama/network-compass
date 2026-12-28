# 05 権限とプライバシー（v7 の UI 刷新）

**対象:** ブランチ `feature/ui-redesign-v7`（コミット a00cf86 時点）。合成データだけ。
**書き方:** 指示書 §7 の「概念の権限表（提案）」に対して、**今のコードが実際にどう守っているか**を書いた。出典は `services/api/app/` と `apps/web/` からの相対パス。全体の方針は `docs/architecture/privacy-security.md` と ADR-014・016〜023、不変条件は `AGENTS.md`（HC-R1〜R4・HC-T1〜T7）。構成と API は [04_architecture_and_api.md](04_architecture_and_api.md)。

**この文書は承認ではない。** ロール・保存期間・小さい組を伏せる下限などは、決める人（指示書 §13 の DEC-02・05〜08）の判断を待つ。Claude は承認者にならない。

## 1. 本人の確かめ方

| 方式 | どこで使う | 本人とロールの決まり方 |
|---|---|---|
| **デモ**（`demo`） | 本番以外の既定 | 画面が送るヘッダー（`X-TSTE-Role`・`X-DFI-Actor` など）を、そのまま信じる。TSTE はロールが無ければ `pl` とみなす（`api/routes/tste.py:160-170`）。DFI はロールを仮定せず、ロールか操作者のどちらかが無ければ 401（`api/routes/dfi.py:64-111`） |
| **OIDC**（`oidc`） | 本番で使える唯一の方式（ADR-016） | Bearer の JWT だけを受ける（`auth/oidc.py:68-74`）。本人は、発行者と `sub` から作る HMAC の仮名（`auth/pseudonym.py:13-18`）。ロールは IdP のグループを `<文脈>_ROLE_MAP` で読み替えたもの。画面が送るロールは、**IdP が与えたロールの中から 1 つを選ぶ**ときだけ使う（`api/auth_gate.py:35-52`）。与えられていなければ 403 |
| **中核のつながり** | 常に | 本番以外は、開発用の本人（`X-Network-Compass-Persona` か `NETWORK_COMPASS_DEVELOPMENT_PERSONA`、既定 `A001`）。本番では、すべて 401 `AUTHENTICATION_REQUIRED`（`api/dependencies.py:35-40`）。正式な本人確認は DR-06 の後（D13） |

**本番では閉じる（fail closed）:** 本番で方式が指定されていない文脈は、すべて拒む（`auth/modes.py:6-10`）。本番で `demo` を指定すると、API が起動しない（`settings.py:147-148`）。本番で OIDC なのに署名を確かめる鍵の URL が無いと、起動しない（`main.py:82-97`）。Web の中継も、本番では `demo` の本人を渡さず 401 を返す（`lib/server/identity-forward.ts`）。**例外:** TSTE の書き出しのルート（`app/api/tste/datasets/[datasetId]/export/route.ts`）だけは、401 を返さず、本人のヘッダー無しで API に送る（2026-12-28 に見つけた。直す予定）。

**ブラウザの側:** セッションの Cookie は `HttpOnly; SameSite=Lax`、本番では `Secure`。ログインは認可コード＋PKCE、`state` を確かめる（`lib/server/oidc-login.ts`）。GET 以外は `Origin` を確かめる（04 の §4）。

## 2. ロール

| 文脈 | ロール | 本人の範囲 |
|---|---|---|
| チーム設計（TSTE） | `pl`・`staffing`・`member`・`tno_hr`・`admin`（`tste/domain/governance.py:16-21`、許可表は `:64-77`） | OIDC の `member` は、`tste_identity_links` で合成データの人に結ばれていないと 403 `TSTE_PERSON_NOT_LINKED` |
| 判断の流れ（DFI） | `member`・`pl`・`peer_reviewer`・`sponsor`・`admin`（`dfi/domain/governance.py:19-24`、許可は `:52-59`） | 起票した依頼と、レビューする権限のある依頼だけ。ほかは 404 |
| チームの文脈（TCI） | `member`・`admin`（`tci/domain/governance.py:19-21`） | 参加している案件だけ（`tci/domain/context.py:66-75`）。ほかは 404。拒んだことは監査に残す |
| 学びのジャーナル・成長のスタジオ | `member`・`admin` | **本人だけ**。保存も読み出しも、確かめた本人の ID で絞る（`journal/application/service.py`、`growth/application/service.py`）。`admin` が見られるのは監査だけで、本文は見られない |
| 中核のつながり | ロールなし | 本人の分だけ。管理者の経路は無い |

v7 では、**ロールを増やしていない**し、既存のロールの許可も広げていない。

## 3. 誰が何を見られるか（今のコード）

指示書 §7.2 の行に合わせた。「—」は、その経路がそもそも無いこと。

| データ | 本人 | PL・Staffing など | T&O・HR | 管理（admin） |
|---|---|---|---|---|
| 個人の関係・交流・つながりの健康 | 本人の分 | 不可（経路が無い） | 不可（同じ） | 不可（同じ） |
| スキル | 自分のものすべて | 本人が公開したものだけ（推薦・検索・スカウト・共通のスキルの全部で、サーバーが `is_public` で絞る） | 同じ | — |
| 誰が自分の人物ページを見たか | 両方が共有に同意しているときだけ、30 日分（`infrastructure/persistence/repositories.py:984-1033`） | 不可 | 不可 | 不可 |
| ジャーナル・成長のスタジオ | 本人だけ（書き出し・全部消すも本人） | 不可 | 不可 | 監査のコードだけ |
| TCI の案件の概要・推薦・資産 | 参加している案件だけ | 参加している本人としてだけ | 自動では不可 | 監査だけ |
| TCI への反応・表示の選び方・30 日計画 | 本人だけ | 不可 | 不可 | 監査だけ |
| TSTE のシナリオ | 既存の `member` の許可 | 既存の `pl`・`staffing` の許可 | 既存の集約だけ | 監査のメタデータだけ |
| TSTE の本人の希望・支援の申し出 | 本人だけ。撤回できる | 本人が目的ごとに開示したものだけ（HC-T6） | 同じ | 監査だけ |
| DFI の判断の依頼 | 起票したもの・レビューできるもの | 正式な権限がある依頼だけ | 自動では不可 | 監査のメタデータだけ |
| DFI の集計（UI-23） | 不可（`member` には説明だけを出す） | PL とスポンサーだけ。判断の種類ごとで、人ごとではない | 不可 | 不可 |
| 機能の状態（UI-36） | 誰でも読める（スイッチの有効・無効と、ロールの説明の固定文だけ。人数は出さない） | 同じ | 同じ | 同じ |

## 4. 同意と、公開の撤回

| 対象 | 既定 | 撤回したとき |
|---|---|---|
| スキルの公開 | 非公開（`infrastructure/persistence/models.py:215`。新しく足したスキルも非公開） | その時点から、推薦・検索・スカウト・共通のスキルに出なくなる（サーバーで絞る） |
| 人物ページの閲覧の共有 | 同意なし（同意の行が無ければ「いいえ」） | 本人が見た記録・見られた記録を、すべて消す（`repositories.py:966-982`）。同意の仕組みの前に集めた記録は、マイグレーション 0018 で消した |
| TSTE の本人の希望 | 開示なし | `POST /tste/me/preferences/revoke`。開示しないことを不利に扱わない（HC-T6） |
| TSTE の支援 | — | 支援は、相手が承諾してから数える（HC-T6）。依頼は、送った本人が取り消せる（UI-27） |
| TCI の反応 | — | `DELETE /tci/me/feedback`（全部）、30 日計画は `DELETE /tci/projects/{id}/onboarding` |
| ジャーナル・成長 | — | 本人が 1 件ずつ、または全部を消せる。書き出しもできる |

チームで共有する記録（Team Agreement など）と、目的ごとの公開（`private`・`internal-discovery`・`named-project`・`purpose-specific`）は、**作っていない**（ADR-023 Q-1/T-1、Slice 7。承認待ち）。

## 5. 保存の期間と、消し方

保存期間は、**すべて仮置き**で、データの持ち主の決定を待つ（DEC-05・07）。消すのは、運用者がコマンドで行う。既定は試し（何も消さない）で、`--commit` と `--operator` を付けたときだけ消す。

| データ | コマンド | 仮置きの期間 |
|---|---|---|
| ジャーナル | `app.commands.journal_retention purge` | 365 日（`journal/domain/entry.py:18`） |
| 成長のスタジオ | `app.commands.growth_retention purge` | 365 日（`growth/domain/profile.py:16`） |
| TCI の反応 | `app.commands.tci_feedback_retention purge` | 90 日（`tci/domain/preferences.py:17`） |
| 推薦の効果の測定（IRA） | `app.commands.ira_measurement purge [--include-counters]` | 期間の既定は無い。PoV の終わりに運用者が消す。報告は 10 未満の組を必ず伏せ、下げる設定は無い |

どれも、最後に更新した日からの経過だけで消す（中身を読んで選ばない）。

## 6. 監査

- **表:** `tste_audit_events`・`dfi_audit_events`・`tci_audit_events`・`journal_audit_events`・`growth_audit_events`。
- **残すもの:** いつ、どのロールの誰が、何の操作をして、許されたか拒まれたか、対象の ID。`detail` は `^[A-Za-z0-9_:.\-]{1,80}$` に限るので、本文・自由記述・相談の理由は入らない（`tste/domain/governance.py:94-107` ほか）。拒んだ試みも残す。
- **DFI の状態の履歴:** `dfi_events` は追記だけで、決まった項目だけを持つ。
- **見る画面（UI-35）:** 監査を読むだけ。本人専用の文脈（ジャーナル・成長・TCI の本人の記録）は、操作者の列を出さない。

## 7. データの流れ

```mermaid
flowchart LR
  subgraph 本人だけ
    NET[つながり・交流・関係の強さ]
    JR[ジャーナル]
    GR[成長のスタジオ]
    FB[TCI への反応・30 日計画]
  end
  subgraph 案件の参加者・正式な権限
    TCI[TCI の概要・資産]
    DFI[DFI の依頼]
    TSTE[TSTE のシナリオ]
  end
  NET -. 流さない .-> TSTE
  JR -. 流さない .-> TSTE
  GR -. 流さない .-> TSTE
  NET -. 流さない .-> DFI
  TSTE -->|書かない| HR[(人事・配置のシステム)]
```

- 文脈どうしは、互いのコード・表を読まない（04 の §2 の試験）。チーム設計は関係データに届かない（HC-T2）。
- 人事・配置のシステムへ書く経路は無い。配置を確定する操作も無い（HC-T5）。
- チャット・メールの本文、文字起こし、音声、位置は取り込まない。外部へ送る経路も無い。

## 8. 不変条件と、それを守る試験

| 不変条件 | 守り方 | 主な試験 |
|---|---|---|
| HC-R1 関係の強さは本人だけ | 中核に管理者の経路が無い。本人は自分の分しか読めない | `tests/api/test_api_v01.py`、`test_recommendations.py`、`test_home_feed.py` |
| HC-R2 個人の不利益を予測しない | 離職・不調などを出す計算と項目が無い。新しい画面に点数・順位・割合を出さない | 画面の禁止語の試験（`apps/web/tests/`、E2E の `v7-*.spec.ts`） |
| HC-R3 評価に流さない | 交流の記録を読む文脈を限る | `tests/test_ira_boundary.py`、`tests/test_context_boundaries.py` |
| HC-R4 組織の信号に集めない | DFI の集計は判断の種類ごとで、人を入れない。関係データを入れない | `tests/dfi/test_analytics.py`、`tests/dfi/test_boundary.py` |
| HC-T1 人物の総合点なし | 役割ごとの根拠・不足と、シナリオごとの指標を並べるだけ | `tests/tste/test_api.py`、`test_schema_forbidden_fields.py` |
| HC-T2 関係データ遮断 | import の許可リスト | `tests/tste/test_boundary.py` |
| HC-T3 保護属性なし | 禁止項目の検査 | `tests/tste/test_schema_forbidden_fields.py`、`test_personal.py` |
| HC-T4 Hard 制約を相殺しない | 不明は確認待ち | `tests/tste/test_constraints.py`、`test_decisions.py`、`test_capacity_plan.py` |
| HC-T5 人間が決める | 配置を確定する経路が無い | `tests/tste/test_decisions.py`、`test_capacity_plan.py` |
| HC-T6 同意と公開範囲 | 開示・承諾したものだけ | `tests/tste/test_api.py`、`tests/api/test_skill_visibility.py` |
| HC-T7 再現性・監査 | シナリオの入力の写し・版・seed、操作の監査 | `tests/tste/` の監査とシナリオの試験 |

## 9. わかっている弱いところ

| 項目 | 内容 | 扱い |
|---|---|---|
| デモでは、画面が送るロールを信じる | 本番以外では、ヘッダーを変えれば誰にでもなれる。監査の画面（UI-35）も、画面が自分で `admin` を送っている（`lib/api/governance.ts:118-121`） | デモと開発だけの仕組み。本番では `demo` が起動しない（§1）。実データの前に OIDC と IdP の接続（DR-06、D13）が要る |
| 本人専用の監査の操作者 | UI-35 で操作者の列を伏せるのは画面だけで、API は `actor_id` を返す（`lib/api/governance.ts:101-104`） | 読めるのは `admin` だけ。OIDC では `actor_id` は仮名。API でも伏せるかは、Privacy の判断 |
| DFI の小さい組の下限 | `NETWORK_COMPASS_DFI_MIN_CELL` が無いと、何も伏せず、画面に「下限は未決」と出す（`dfi/domain/analytics.py:177-179`） | 下限は DEC-08 で決める。合成データだけ |
| TCI の参加の確かめ方（OIDC） | 参加者は合成データの ID で照らす。OIDC の仮名と結ぶ仕組みは、TCI には無い | 確かめていない。OIDC で TCI を使う前に、TSTE と同じ本人の結び付けが要る |
| UI-36 の権限 | `/admin` は誰でも開ける | 出すのはスイッチの状態とロールの説明の固定文だけで、人のデータは無い |

**今回直したもの:** ジャーナルか成長だけを OIDC にすると、本人を確かめる部品が作られず、本番以外ではいつも 401、本番では起動しなかった（閉じる側に倒れていたが、設定が効かなかった）。5 つの文脈のどれが OIDC でも作るようにし、試験を足した（a00cf86）。
