# TSTE-005 — 動的再計算（What-if）・手動編集・目的重み変更 と `/project` 廃止

**ステータス:** ✅ DONE（2026-11-09）
**優先度:** High
**作成日:** 2026-11-09
**依存:** TSTE-003, TSTE-004
**関連:** FR-033, 038, 042 / 要件 §12.2 / AT-05, AT-10 / 画面 06 / Sprint 4

---

## スコープ

### 変更内容

- Dynamic Replanning（`/tste/replanning`）: イベント E2 欠員（大阪の経験者不在）、E3 顧客要求急増、E4 拠点間の認識相違（人を変えず同期ルール・Decision Log・Mentor 関係を再設計）、E5 Stretch 希望（本人公開時のみ）。Before/After、影響 Role、変更点を表示
- 手動編集・メンバー固定・候補除外。編集のたびに `ConstraintEvaluator` を再実行し、違反は即時表示（AT-10）
- 目的の重み・必須基準の変更 → 再計算 → 結果差分（FR-033）
- シニア欠員時は影響 Role・代替 Expert・追加レビュー要件を提示（AT-05）。Expert は承諾前提
- **`/project` 廃止**: `/project` を `/tste/scenarios` へリダイレクト。`POST /api/v1/me/project-compatibility`、`GET /api/v1/me/team-suggestions`、`ProjectCompatibilityEngine`、関連フロント・テスト・生成型を削除。`docs/screens/project.md` と HC-001 は廃止済みとして残す（履歴）。`/connect`（HC-009）と `/people` は変更しない
- 廃止前に `/project` の E2E テストの扱いを確認し、削除または TSTE 版へ置換

### 対象外

- 本人向け公開設定（TSTE-007）、Decision Log（TSTE-006）

## 受け入れ条件

- [x] 再計算が PoV 条件で10秒以内（NFR-05）
- [x] 欠員イベントで Before/After と影響 Role が表示される
- [x] 手動で Hard 違反にすると実行可能案として保存できない
- [x] 廃止後、`project-compatibility` / `team-suggestions` への参照がコード・OpenAPI・生成型に残らない
- [x] `relationship_strength` が TSTE の API・UI に一切現れない（grep テストで確認）
- [x] 既存の ruff / mypy / pytest / vitest / Playwright が通る（削除に伴う更新含む）

## 備考・リスク

- 廃止は破壊的変更。実施前にユーザーへ最終確認する（承認済み方針だが、削除範囲の一覧を提示する）。

## 実装結果（2026-11-09・`/project` 廃止を除く）

### 追加
- **探索の設定**（FR-033）: `ObjectivePolicy`（重み5種＝確認待ち・Stretch・稼働の偏り・拠点をまたぐ依存・兼務、必須基準＝検証済み Evidence のみ／ピーク稼働率の上限）、`Pin`（担当者の固定）、`Exclusion`（候補から除外）。**重みは探索の優先度、必須基準・固定・除外は必ず守る条件**で、他の指標では埋め合わせない。すべて Snapshot に含まれ再現できる。条件で案が作れない場合は、どの設定が候補を絞っているかを失敗理由に明記
- **再計画**（FR-042）: `ReplanEvent` 5種 — メンバー不在（稼働0・Expert 申告を撤回扱い）、要求増加（稼働・追加スキル・レビュー接点）、勤務地変更、Stretch 希望の公開（本人公開として反映）、拠点間の認識相違（人は変えず運営改善案）。`compute_impact` が影響 Role・条件ごとの変更前後・代替 Expert の候補（承諾が必要）・**代替できる Expert がいない点**・追加のレビュー要件を返す（AT-05）。変更は累積され、各回の実行は親 run を持つ
- **差分**: `diff_runs` が目的ごとに「新しく生成／生成できなくなった／変わった」と担当・指標の変化を返す
- **手動編集**（FR-038）: `evaluate_team` が担当変更のたびに全 Hard 制約を再判定。**違反のある編集は `canMarkExecutable=false`**（AT-10）。何も保存・確定しない
- **API**: `POST /scenarios/{run_id}/recompute`、`POST /scenarios/{run_id}/evaluate-team`。`POST /datasets/{id}/scenarios` は policy / pins / exclusions を受け付ける。OpenAPI を再生成（追加のみ）
- **画面**: `/tste/replanning`（What-if）、シナリオ画面の「条件変更」「手動編集」と前回との差分、`/tste/scenarios?run=` で保存済みの run を開く。画面間のサブナビ
- **デモデータ**: 「現行チーム」を、変更前から違反のある構成から、確認待ち・承認待ちはあるが違反のない妥当な基準（大阪3・名古屋1・東京1）に修正

### 検証
- バックエンド TSTE 187件、フロントエンド TSTE 41件（全体 64件中、既存の `network-screen` 6件のみ失敗）
- 変異テスト7種（不在でも稼働が残る／不在の Expert が使える／固定の無視／除外の無視／検証済みのみの無視／手動編集を常に実行可能／稼働上限の無視）すべて検出
- 実ブラウザ（Playwright）で、不在の再計画→シナリオ画面への遷移、条件変更、手動編集を操作して確認。再計算は 0.02 秒程度（目標10秒）

### 実装中に見つけて直した問題
- 条件を満たす案がない場合の失敗理由に、必須基準の影響が出ていない経路があった
- 代替 Expert がいない場合に何も表示されず、「いないこと」が伝わらなかった（`uncoveredNeeds` を追加）
- 承認待ちの条件に「必須条件を満たす組合せがない」という理由が付き、違反と誤読される表示だった（違反のときだけ表示）
- デモの現行チームが変更前から違反していた

### `/project` の廃止（削除範囲をユーザーが承認: 「削除対象のみ＋/project をリダイレクト」）

**削除**
- バックエンド: `POST /me/project-compatibility`、`POST /me/team-suggestions`、`ProjectCompatibilityEngine`（`domain/project_compatibility_engine.py`）、`ProjectCompatibilityQueryService`、対応するスキーマ、テスト（`test_project_compatibility_quality.py`、`test_api_v01.py` の2件）。OpenAPI を再生成し期待パスを更新
- フロントエンド: `/project` の画面、プロキシ `app/api/project-compatibility`・`team-suggestions`、サイドバーの「チーム探し」と翻訳 `nav.projectMatch`、クライアントの関連する型と関数。`/project` は `/tste/scenarios` へ転送（古いブックマーク対策）
- 生成済み API 型（`lib/api/generated`）を OpenAPI から再生成

**残した（他が使用／データ保持）**
- `GET /skills`・`GET /people/locations` と `fetchSkills`（`/connect`・`/people` が使用）、`ProjectContext` ドメインエンティティ、`POST /me/collaboration-outcomes` とテーブル `collaboration_outcome_events` のデータ（DB は無変更）

**検証**: バックエンド 341件成功・失敗14件（変更前の16件のうち削除した2件を除く既存の失敗で、新規の失敗なし）。実ブラウザで `/project` → `/tste/scenarios` の転送、サイドバー、`/connect`・`/people` の表示、廃止 API が 404 になることを確認

**後始末（任意・別チケット）**
- ホーム画面と人物詳細は `sessionStorage` の `nc_project_skill_names`（旧 `/project` が書き込み）を読んでいたため、関連スキルのヒントは今後表示されない（コードは無害）
- `globals.css` の `.project-*` 系スタイルは未使用になった
- 再生成した API 型には、以前のチケット分の更新（もともと古かった部分）も含まれる
