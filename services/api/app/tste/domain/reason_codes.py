from enum import StrEnum

from app.tste.domain.base import TsteModel


class ReasonCode(StrEnum):
    INFEASIBLE_HARD_CONSTRAINT = "INFEASIBLE_HARD_CONSTRAINT"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    NO_CONSENTED_PREFERENCE = "NO_CONSENTED_PREFERENCE"
    MENTOR_UNAVAILABLE = "MENTOR_UNAVAILABLE"
    NETWORK_ACCESS_DENIED = "NETWORK_ACCESS_DENIED"
    SOLVER_TIMEOUT = "SOLVER_TIMEOUT"
    # Extension to the six codes in requirements §5.6: an expert exists but has not yet accepted.
    SUPPORT_ACCEPTANCE_PENDING = "SUPPORT_ACCEPTANCE_PENDING"
    # ADR-013: the Re:Align scenario keeps the current team, so it needs one to exist.
    NO_BASELINE_TEAM = "NO_BASELINE_TEAM"
    # ADR-013: an asset exists but may not be reused. Nothing about it is ever shown.
    ASSET_NOT_PERMITTED = "ASSET_NOT_PERMITTED"


class ReasonInfo(TsteModel):
    code: ReasonCode
    meaning: str
    safe_alternatives: tuple[str, ...]


REASON_CATALOG: dict[ReasonCode, ReasonInfo] = {
    info.code: info
    for info in (
        ReasonInfo(
            code=ReasonCode.INFEASIBLE_HARD_CONSTRAINT,
            meaning="必須資格・稼働・権限などの絶対条件を満たす組合せがない",
            safe_alternatives=(
                "Role の稼働量や期間を見直す",
                "別の担当者候補を追加する",
                "必要な承認を依頼する（承認前は実行不可）",
            ),
        ),
        ReasonInfo(
            code=ReasonCode.INSUFFICIENT_EVIDENCE,
            meaning="候補はいるが、必須能力の証拠が不足または未確認",
            safe_alternatives=(
                "Evidence の登録・再確認を依頼する（未確認は能力不足を意味しない）",
                "検証済みの Expert によるレビューを組み込む",
            ),
        ),
        ReasonInfo(
            code=ReasonCode.NO_CONSENTED_PREFERENCE,
            meaning="本人が希望を公開していない（非公開による不利益は与えない）",
            safe_alternatives=(
                "本人希望を使わない中立案で比較する",
                "本人が望む場合に限り、希望の公開を案内する",
            ),
        ),
        ReasonInfo(
            code=ReasonCode.MENTOR_UNAVAILABLE,
            meaning="Stretch やレビューに必要な支援者が確保できていない",
            safe_alternatives=(
                "適格な Expert / Mentor に支援を依頼する（承諾が必要）",
                "Stretch をやめ、検証済みの担当者を配置する",
            ),
        ),
        ReasonInfo(
            code=ReasonCode.NETWORK_ACCESS_DENIED,
            meaning="関連 Expert の支援は、公開範囲・有効期限・撤回により利用できない",
            safe_alternatives=("別の Expert に依頼する", "本人に支援公開の意向を確認する"),
        ),
        ReasonInfo(
            code=ReasonCode.SOLVER_TIMEOUT,
            meaning="探索が時間内に完了していない（暫定案であり最適性は保証されない）",
            safe_alternatives=("探索時間を延ばして再計算する", "条件を絞って再計算する"),
        ),
        ReasonInfo(
            code=ReasonCode.SUPPORT_ACCEPTANCE_PENDING,
            meaning="Expert / Mentor が支援依頼をまだ承諾していない（確定工数に数えない）",
            safe_alternatives=("承諾を待つ", "承諾前提で並行して代替の支援者を探す"),
        ),
        ReasonInfo(
            code=ReasonCode.ASSET_NOT_PERMITTED,
            meaning="再利用が許可されていない資産がある（名称・内容・所有者は表示しない）",
            safe_alternatives=(
                "資産の所有者に再利用の可否を確認する",
                "別の資産や人のレビューで補う",
            ),
        ),
        ReasonInfo(
            code=ReasonCode.NO_BASELINE_TEAM,
            meaning="人員を変えない案の基準となる現行チームが登録されていない",
            safe_alternatives=("現行チームを登録して再計算する", "他の案を比較する"),
        ),
    )
}
