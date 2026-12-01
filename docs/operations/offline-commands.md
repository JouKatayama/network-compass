# 運用者のオフラインのコマンド（暫定の手順書）

**状態:** 暫定。いまはダミーデータで試す段階で、実運用の基盤（cron・タスクスケジューラ・CI など）は決まっていない。そのため、**自動の定期実行は作らず、運用者が手で実行する**。基盤が決まったら、ここに追記する。
**共通:** どちらも、API と同じ環境変数（`DATABASE_URL` など）で動く。**既定は予行**（何も消さない）。書き込むときは `--commit` と `--operator <id>`（英数字と `_.:@-`、64 字まで）が要る。実行した人の ID だけを記録し、個人の ID・名前・反応の中身は、表示も記録もしない。

## 1. TCI の反応の保存期間

反応（「役に立った」「不要」「誤情報」）を、最後に更新してから **90 日（仮置き。Privacy の確認が要る）** を過ぎたものから消す。表示の選択（種類）は、期限なし。本人は、画面の「自分の反応をすべて消す」で、いつでも消せる。

```
cd services/api
python -m app.commands.tci_feedback_retention purge                              # 予行: 消える件数だけ出る
python -m app.commands.tci_feedback_retention purge --commit --operator ops-01   # 実行
python -m app.commands.tci_feedback_retention purge --days 60                    # 日数を変えて予行（1 日以上）
```

- 手順: ① 予行で件数を見る → ② 想定外に多ければ、止めて担当に確認 → ③ `--commit` で実行 → ④ もう一度予行を実行して、0 件になったことを確かめる。
- 目安の頻度: **月 1 回**（仮置き）。反応は、90 日を過ぎても次の実行までは残る。実際に残りうる最長は、90 日＋実行の間隔。短くしたいときは、頻度を上げる。
- 失敗したとき: データベースが拒むと、何も消さずに終了コード 2。再実行してよい（1 回の実行が 1 つの取引）。

## 2. IRA の測定（ADR-019。実データには、Privacy・Network の担当の承認が済むまで使わない）

```
cd services/api
python -m app.commands.ira_measurement register --file <同意した人の person_id の CSV>   # 予行。--commit --operator ... で登録
python -m app.commands.ira_measurement revoke   --file <CSV>                              # 同意の取り消し（開いた窓は、数えずに消す）
python -m app.commands.ira_measurement status                                             # 人数だけ
python -m app.commands.ira_measurement close                                              # 窓の終わったものを集計に足す。予行が既定
python -m app.commands.ira_measurement report [--by-month]                                # 集計を読む。10 人未満は隠す
python -m app.commands.ira_measurement purge                                              # PoV の終了。--include-counters で結果も消す
```

- 要る設定: `NETWORK_COMPASS_IRA_KEY`（秘密、32 バイト以上）、`NETWORK_COMPASS_IRA_HOLDOUT_PER_MILLE`（0〜1000。ダミーデータの試行は **100＝10%** を推奨。未設定のあいだは、誰も群に入らず、推薦も変わらない）。
- CSV はリポジトリの外に置く。1 行でも不正なら、全体を書かない。
- 目安の頻度: `close` は、観測の窓（14 日）が終わるごとに（**2 週間に 1 回**。仮置き）。`report` は、必要なときだけ。`close` が遅れても、窓の終わりを過ぎた人には推薦が出る（比較群を 14 日より長く止めない）。ただし、その間は新しい窓が始まらず、測定の母数が増えない。
- 最小人数（10）を下げるオプションは無い。

## 決まっていないこと

- 定期実行の方法（cron・タスクスケジューラ・手動のまま）。実運用の基盤が決まってから。
- 運用者の本人確認（DR-06）。いまは、`--operator` に書いた ID を、そのまま信じる。
- 90 日・最小人数 10・14 日の窓の数字は、いずれも Privacy が決めるまでの仮置き。
