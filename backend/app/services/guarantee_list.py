"""馆际保证清单领域服务：签出、续保确认、签发档归档与附加费幂等。

馆际交接时签出保证清单作为随外借分件核保的凭据：
- 签出清单：按清单所写实际借用单位检查险期与额度，归档签发档供查回；
- 提交续保：以暂保或原报价方式把续保条目外发给承保方；
- 续保确认：核对旧馆原保单凭证与新馆保额后完成接管，同一文物同一新馆
  同一险期只产生一笔有效附加费，重投或重复条目不再产生第二笔。
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from app.services.base import BaseModuleService
from app.store import store

COVERAGE_MODES = ("暂保", "原报价")


def _to_float(value: Any) -> float:
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return 0.0


def _artifact_code(text: Any) -> str:
    match = re.match(r"\s*([A-Za-z]+-\d+)", str(text or ""))
    return match.group(1) if match else ""


class GuaranteeListService(BaseModuleService):
    MODULE = "guarantee_list"
    ENTITY = "馆际保证清单"
    OPERATION_TERM = "签出清单"
    ACTION_HOLD = None
    LIST_FIELDS = ["清单编号", "关联文物", "旧馆单位", "新馆单位", "保险期限", "保险金额",
                   "承保方式", "附加费", "签发档号", "备注说明"]
    REQUIRED_FIELDS = ["清单编号", "关联文物", "旧馆单位", "新馆单位", "保险期限", "保险金额", "承保方式"]
    STATUS_ORDER = ["待签发", "已签发", "待确认", "已接管", "已作废"]
    ACTION_RULES = {"签出清单": "已签发", "提交续保": "待确认", "续保确认": "已接管", "作废条目": "已作废"}
    NEGATIVE_ACTIONS = ["作废条目"]
    SOURCE_RULES = {"提交续保": {"已签发"}, "作废条目": {"待签发", "已签发", "待确认"}}

    # 附加费 = 保险金额 × 0.1%，确认时由系统核算，保证重投结果一致。
    SURCHARGE_RATE = 0.001

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        mode = str(values.get("承保方式") or "").strip()
        if mode and mode not in COVERAGE_MODES:
            return None, ["承保方式（须为暂保或原报价）"]
        entry, missing = super()._create_entry(values)
        if entry is not None:
            entry["保险金额"] = _to_float(entry.get("保险金额"))
            entry["附加费"] = _to_float(entry.get("附加费"))
            entry["签发档号"] = str(entry.get("签发档号") or "")
        return entry, missing

    def _run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        if action == "签出清单":
            return self._issue(entry_id)
        if action == "续保确认":
            return self._confirm_renewal(entry_id)
        allowed = self.SOURCE_RULES.get(action)
        if allowed is not None:
            entry = store.find(self.MODULE, entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            if entry.get("status") not in allowed:
                return None, f"清单当前状态为{entry.get('status')}，无法执行{action}"
        return super()._run_action(entry_id, action)

    # ── 签出清单：检查险期与额度，归档签发档 ──────────────────────

    def _issue(self, entry_id: int) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        if entry.get("status") != "待签发":
            return None, f"清单当前状态为{entry.get('status')}，仅待签发清单可签出"
        problem = self._check_period_amount(entry)
        if problem:
            return None, problem
        file_no = self._next_file_no()
        entry["签发档号"] = file_no
        entry["status"] = "已签发"
        entry["pending"] = True
        store.archive_issuance(file_no, self._archive_payload(entry, file_no, "已签发"))
        return entry, f"{self.ENTITY}已签出，签发档号{file_no}，可供保险人员续保核对"

    def _check_period_amount(self, entry: dict[str, Any]) -> str | None:
        """每个出馆件按清单所写实际借用单位检查险期与额度。"""
        if not str(entry.get("保险期限") or "").strip():
            return f"清单{entry.get('清单编号')}缺少保险期限，无法核对{entry.get('新馆单位')}的覆盖"
        if _to_float(entry.get("保险金额")) <= 0:
            return f"清单{entry.get('清单编号')}缺少保险金额，无法核对{entry.get('新馆单位')}的覆盖"
        return None

    def _next_file_no(self) -> str:
        seq = len(store.list_issuances()) + 1
        while store.find_issuance(f"QF-{seq:04d}") is not None:
            seq += 1
        return f"QF-{seq:04d}"

    def _archive_payload(self, entry: dict[str, Any], file_no: str, status: str) -> dict[str, Any]:
        return {
            "签发档号": file_no,
            "清单id": entry.get("id"),
            "清单编号": entry.get("清单编号"),
            "关联文物": entry.get("关联文物"),
            "旧馆单位": entry.get("旧馆单位"),
            "新馆单位": entry.get("新馆单位"),
            "保险期限": entry.get("保险期限"),
            "当时保额": _to_float(entry.get("保险金额")),
            "承保方式": entry.get("承保方式"),
            "附加费": _to_float(entry.get("附加费")),
            "签出时间": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "确认时间": "",
            "状态": status,
        }

    # ── 续保确认：核对旧馆原凭证与新馆保额，附加费幂等 ─────────────

    def _confirm_renewal(self, entry_id: int) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        status = entry.get("status")
        if status == "已接管":
            return entry, (f"清单{entry.get('清单编号')}已续保确认，附加费"
                           f"{_to_float(entry.get('附加费'))}已存在，重投不再产生第二笔")
        if status != "待确认":
            return None, f"清单当前状态为{status}，仅待确认清单可续保确认"
        problem = self._check_period_amount(entry)
        if problem:
            return None, problem
        coverage = self._original_coverage(entry)
        if coverage is None:
            return None, f"未找到{entry.get('关联文物')}的旧馆原保单凭证，无法核对有效覆盖"
        amount = _to_float(entry.get("保险金额"))
        if amount > coverage:
            return None, f"新馆保额{amount}超出旧馆原凭证有效覆盖{coverage}，无法完成接管"
        holder = self._confirmed_holder(entry)
        if holder is not None:
            entry["status"] = "已作废"
            entry["pending"] = False
            entry["abnormal"] = False
            entry["附加费"] = 0
            note = f"同件同馆同险期已由清单{holder.get('清单编号')}承保，本条目不重复产生附加费"
            remark = str(entry.get("备注说明") or "")
            entry["备注说明"] = f"{remark}；{note}" if remark else note
            self._sync_archive(entry, "已作废")
            return entry, (f"同一文物同一新馆同一险期已有一笔有效附加费（清单"
                           f"{holder.get('清单编号')}），本条目作废，未重复计费")
        surcharge = round(amount * self.SURCHARGE_RATE, 2)
        entry["附加费"] = surcharge
        entry["status"] = "已接管"
        entry["pending"] = False
        self._sync_archive(entry, "已接管")
        return entry, (f"续保确认完成，新馆{entry.get('新馆单位')}已按实际有效覆盖接管，"
                       f"产生附加费{surcharge}")

    def _confirmed_holder(self, entry: dict[str, Any]) -> dict[str, Any] | None:
        """同一文物、同一新馆、同一险期下已接管（已持有效附加费）的其他清单。"""
        key = (str(entry.get("关联文物") or ""), str(entry.get("新馆单位") or ""),
               str(entry.get("保险期限") or ""))
        for other in store.rows(self.MODULE):
            if other.get("id") == entry.get("id"):
                continue
            other_key = (str(other.get("关联文物") or ""), str(other.get("新馆单位") or ""),
                         str(other.get("保险期限") or ""))
            if other_key == key and other.get("status") == "已接管":
                return other
        return None

    def _original_coverage(self, entry: dict[str, Any]) -> float | None:
        """旧馆原保单凭证的有效覆盖额度；找不到凭证时返回 None。"""
        code = _artifact_code(entry.get("关联文物"))
        ref = str(entry.get("关联文物") or "")
        policies = []
        for policy in store.rows("insurance_policy"):
            policy_ref = str(policy.get("关联文物") or "")
            if code and code in policy_ref:
                policies.append(policy)
            elif ref and (ref in policy_ref or policy_ref in ref):
                policies.append(policy)
        if not policies:
            return None
        return max((_to_float(policy.get("保险金额")) for policy in policies), default=0.0)

    def _sync_archive(self, entry: dict[str, Any], status: str) -> None:
        """把确认结果写回签发档，当时保额保持签出时的数值。"""
        file_no = str(entry.get("签发档号") or "").strip()
        if not file_no:
            return
        payload = store.find_issuance(file_no) or self._archive_payload(entry, file_no, status)
        payload.update({
            "清单id": entry.get("id"),
            "清单编号": entry.get("清单编号"),
            "承保方式": entry.get("承保方式"),
            "附加费": _to_float(entry.get("附加费")),
            "状态": status,
            "确认时间": datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        payload["当时保额"] = _to_float(payload.get("当时保额")) or _to_float(entry.get("保险金额"))
        store.archive_issuance(file_no, payload)
