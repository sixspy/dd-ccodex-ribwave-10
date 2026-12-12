"""推进一条带轴。

甲路径（本台选定，禁与乙路径并用）：携带未备案版本戳的分组整帧丢弃，
不写带轴、不写废组匣、不保留载荷副本；正式播出册零增，只递增未知版本拒收数。
其余情况照旧：预览可播就写播出槽，否则写废组堆。

同一笔连接提交。版本准入由预览与库级触发器共用
``rds.cuts.cut_10_version_stamp``，这里只做一次最终判定，不另写清单。
"""

from __future__ import annotations

from ribwave.config import Settings, isoformat, utc_now
from ribwave.repos.air_repo import AirRepo
from ribwave.repos.base import DeskConnection
from ribwave.repos.reel_repo import ReelRepo
from ribwave.repos.scrap_repo import ScrapRepo
from ribwave.repos.staff_repo import StaffRepo
from ribwave.repos.version_repo import VersionRepo
from ribwave.rds.cuts import cut_10_version_stamp as version_gate
from ribwave.usecases.faults import DeskFault
from ribwave.usecases.preview_group import PreviewGroup

LANES = {
    "主值": "主编码",
    "备值": "备编码",
    "夜班": "监听编码",
}

# 版本准入失败时的处理路径。只留一条，不允许甲乙并用。
VERSION_POLICY = "甲"


class SubmitReel:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.preview = PreviewGroup(settings)
        self.reels = ReelRepo()
        self.air = AirRepo()
        self.scrap = ScrapRepo()
        self.staff = StaffRepo()
        self.versions = VersionRepo()

    def push(
        self,
        badge: str,
        reel_no: str,
        hex_body: str,
        note: str = "",
        when: str | None = None,
        version_stamp: object = None,
    ) -> dict:
        cleaned_no = (reel_no or "").strip()
        if not cleaned_no:
            raise DeskFault(400, "带号是空的")
        if len(cleaned_no) > 40:
            raise DeskFault(400, "带号太长")
        moment = when or isoformat(utc_now())
        remark = (note or "").strip()[:200]
        with DeskConnection(self.settings.db_path) as con:
            view = self.preview.run(con, hex_body, version_stamp)
            # 版本准入面与预览、库级触发器同源。预览已把未备案戳折进 reasons，
            # 这里只认 version_state，不重复判断登记表。
            if view["version_state"] != "registered":
                reject = self.versions.record_reject(
                    con,
                    stamp=str(view.get("version_stamp") or ""),
                    reel_no=cleaned_no,
                    badge=badge,
                    channel=VERSION_POLICY,
                    rejected_at=moment,
                )
                return {
                    "reel": None,
                    "on_air": None,
                    "scrap": None,
                    "version_reject": reject,
                    "version_total": self.versions.reject_total(con),
                    "preview": view,
                }
            person = self.staff.get_by_badge(con, badge)
            lane = LANES.get(str(person["desk"]), "未排班") if person else "未排班"
            segment_addr, segment_text = _segment(view)
            verdict = "aired" if view["airable"] else "scrapped"
            reel = self.reels.insert(
                con,
                reel_no=cleaned_no,
                hex_body=str(view.get("normalized") or ""),
                note=remark,
                badge=badge,
                received_at=moment,
                verdict=verdict,
                pi_hex=str(view.get("pi_hex") or ""),
                group_label=str(view.get("group_code") or ""),
                ps_text=segment_text,
                version_stamp=str(view.get("version_stamp") or ""),
                version_registered=1,
            )
            aired = None
            piled = None
            if view["airable"]:
                slot = self.air.place(
                    con,
                    {
                        "reel_id": reel["id"],
                        "pi_hex": view["pi_hex"],
                        "group_code": view["group_code"],
                        "group_type": int(view["group_type"]),
                        "version": view["version"],
                        "version_stamp": str(view.get("version_stamp") or ""),
                        "version_registered": 1,
                        "pty": int(view["pty"]),
                        "pty_name": view["pty_name"],
                        "tp": int(view["tp"] or 0),
                        "ta": -1 if view["ta"] is None else int(view["ta"]),
                        "music": -1 if view["music"] is None else int(view["music"]),
                        "segment_addr": segment_addr,
                        "segment_text": segment_text,
                        "af_codes": ",".join(str(item["code"]) for item in view["af"]),
                        "af_text": " / ".join(str(item["label"]) for item in view["af"]),
                        "encoder_lane": lane,
                        "crc_mode": view["crc_mode"],
                        "aired_at": moment,
                    },
                )
                aired = slot.as_dict()
            else:
                reasons = view["reasons"] or [{"code": "REJECT", "text": "不能进槽"}]
                ticket = self.scrap.pile(
                    con,
                    reel_id=int(reel["id"]),
                    reason_code=str(reasons[0]["code"]),
                    reason_text="；".join(str(item["text"]) for item in reasons),
                    pi_hex=str(view.get("pi_hex") or ""),
                    hex_body=str(view.get("normalized") or ""),
                    piled_at=moment,
                )
                piled = ticket.as_dict()
                piled["reel_no"] = cleaned_no
        return {"reel": reel, "on_air": aired, "scrap": piled, "version_reject": None, "preview": view}


def _segment(view: dict) -> tuple[int, str]:
    if view.get("ps_address") is not None and view.get("ps_pair"):
        return int(view["ps_address"]), str(view["ps_pair"])
    radio = view.get("radiotext") or None
    if radio and radio.get("clean") and radio.get("text"):
        return int(radio["address"]), str(radio["text"])
    clock = view.get("clock") or None
    if clock and clock.get("ok") and clock.get("iso"):
        return 0, str(clock["iso"])
    if view.get("ps_pair"):
        return int(view.get("ps_address") or 0), str(view["ps_pair"])
    return 0, ""
