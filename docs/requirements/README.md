# ソースコードから逆抽出した要件（2026-12-01 時点）

コードを読んで、実際の挙動から要件を書き起こしたもの。**コードが正で、設計文書（ADR・issue）とは独立。** 設計文書との食い違いを探すときの基準になる。件数は ID の付いた要件行の数で、番号には欠番がある。

| ファイル | 範囲 | 件数 |
|---|---|---|
| [network-compass-spec.md](network-compass-spec.md) | **全体の要件仕様書（外部レビュー用の 1 本）。まずこれを読む** | — |
| [A_core.md](A_core.md) | バックエンドのコア: ドメイン、関係性エンジン、推薦、交流の記録、人物、ホーム、投影、Ramp、健全性、API 共通 | 221 |
| [B_infra.md](B_infra.md) | 設定、起動、OIDC、DB・移行、IRA の測定、運用コマンド、合成データ、開発環境、境界テスト | 232 |
| [C_tste.md](C_tste.md) | チーム設計（TSTE）。ロール×操作の権限表つき | 261 |
| [D_dfi_tci.md](D_dfi_tci.md) | 意思決定の流れ（DFI）と、案件の文脈（TCI）。権限表つき | 201 |
| [E_web_network.md](E_web_network.md) | Web: ホーム、ネットワーク、人物、接続、Ramp、Scout、設定、中継 | 240 |
| [F_web_modules.md](F_web_modules.md) | Web: TSTE・DFI・TCI の画面、中継の許可表 | 209 |
| 合計 | | 1364 |

各ファイルの形式: 機能ごとの章、要件の ID（CORE / INF / TSTE / DFI / TCI / WEB / WEBM）、検証できる 1 文、具体的な値、出どころ `path:line`、種別（機能・データ・API・制約・非機能・エラー処理・プライバシー・権限など）。末尾に「コードから読み取れない／曖昧な点」がある（合計 約 110 件）。

## 抽出中に見つかった欠陥（3 件とも 2026-12-01 に修正し、回帰テストを足した。以下は修正前の記述）

1. **TCI だけを oidc にすると、検証器が作られない。** [factory.py:15](../../services/api/app/auth/factory.py#L15) は `tste_auth` と `dfi_auth` だけを見るが、[main.py:80-83](../../services/api/app/main.py#L80) の本番チェックは `tci_auth` も見る。`NETWORK_COMPASS_TCI_AUTH=oidc` だけを設定すると、本番は JWKS の URL を設定しても起動に失敗し、本番以外は誰も通らない。
2. **移行に、`profile_views` 表と `person_skills.is_public` 列が無い。** ORM（[models.py:215-235](../../services/api/app/infrastructure/persistence/models.py#L215)）にはあるが、`migrations/versions` に該当が無い。開発は `create_all` で動くため気づきにくい。移行で作った DB では、プロフィール閲覧の記録とスキルの公開設定が失敗する可能性がある。
3. **IRA の窓は、運用者が `close` を実行するまで切り替わらない。** `open_window` は期限の過ぎた窓も返す。比較群の人は、窓が終わっても、`close` までは推薦が空のまま。運用手順書（[offline-commands.md](../operations/offline-commands.md)）は 2 週間に 1 回の `close` としているが、実行が遅れると、14 日を超えて推薦が止まる。

修正: 1 は `build_authenticator` が `tci_auth` も見るようにした。2 は移行 0017 を足し、移行とモデルの差を調べるテスト（`tests/migrations/test_migrations_match_models.py`）を追加した。3 は、終わりを過ぎた窓の人に推薦を出すようにした（`close` を待たない）。
