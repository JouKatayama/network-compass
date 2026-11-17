# TSTE-009 — Capability Graph Slice 1〜3（ADR-015）

**ステータス:** ✅ DONE 2026-11-17（Flag 既定 無効）
**優先度:** Medium
**作成日:** 2026-11-17
**依存:** TSTE-001〜008、[ADR-015](../architecture/adr/ADR-015-tste-capability-graph-projection.md)（Accepted）
**関連:** `docs/product/tste-requirements-current.md` §5.12、`docs/testing/tste-acceptance.md` §5

---

## スコープ

- S1〜S3 の案について、既存の判定結果を**読み取り専用で投影**する（GraphProjection）。判定は再実装せず、結果を変えない。
- Role ごとの能力充足（既存の `SkillCoverageStatus` を正本）、根拠の状態・確認日・期限・出典、支援の状態を示す。
- `alias_of` のみの辞書の仕組み（中身は空）。
- `GET /api/v1/tste/scenarios/{run_id}/capability-graph?scenarioId=…`（`view_run`。Flag 有効のときだけ登録）。
- `/tste/scenarios` に、Flag 有効のときだけ「根拠ネットワーク」の区画（階層図。開くまで要求しない）。
- Feature Flag `NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH`（API と Web の両方、既定 無効）。

### Slice 2（同日）

S4〜S6 の案も投影する: 資産（利用できるものだけ名称つき。利用できないものは匿名参照と件数のみ）、見直し（状態は案の値のまま）、副担当（合意は未取得の案）。投影の版は `capgraph-2`。AT-CG-08・12 を満たす。

### Slice 3（同日）

Scenario 差分の重ね表示（CG-07）: `GET /api/v1/tste/capability-graph/diff`（Flag 配下）。案の比較に 2 案以上あるとき、および再計画の結果（同じ目的の案どうしの変更前後）に、変わった点だけを示す。優劣・点数は出さない。

### 対象外（Slice 4 以降）

Project & Role の要求能力マップ、補完の計画（CG-05）、決裁への版の記録、本人向けの機会マップ（DR-06 の後）。

## 受け入れ条件

- [x] 表示する状態がすべて、その案の判定から写したものと一致する（AT-CG-06）
- [x] 同じ入力・版で、ノードとエッジの順序まで同じ投影になる（AT-CG-01）
- [x] 未確認・期限切れを能力不足として表示しない（AT-CG-03）
- [x] 承諾されていない支援を、承諾済みとして表示しない（AT-CG-07）
- [x] 権限のない者に、run の存在が分かる応答をしない（AT-CG-09）
- [x] Flag を無効にすると、画面にも API にも現れない（AT-CG-10）
- [x] 人物の点数・順位・相性、人物どうしのつながりを作らない（AT-CG-05、11）
- [x] テストの変異（バックエンド 43 件・画面 32 件）を検出できる。同値の 1 件（評価が全 Role の結果を返すため到達しない既定値）を除く
- [x] 実ブラウザで、Flag ON・OFF の両方を確認した（S4〜S6 も）
- [x] 利用できない資産の名称・ID が、どの案の応答・画面にも出ない（AT-CG-08）
- [x] 副担当を足しても、各 Role の判定・案の実行可否が変わらない
- [x] 差分は、入れ替えると逆になり、取りこぼしも作り出した違いもない。優劣・点数・順位を出さない（Slice 3）

## 参照仕様

- ADR-015、要件 §5.12
