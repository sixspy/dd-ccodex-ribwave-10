"""切口 10 正文：版本戳未登记禁升正式播出。

台站协议表（version_registry）登记的是本台解码表能认的版本戳字节。
编排系统送来的分组若挂着未登记的版本戳，老款车载收音机的解码表对不上号，
只能解成乱码，因此这种分组不能升入正式播出册。

**选定路径：甲路径（严格整帧拒收）。**

- 携带未备案版本戳字节的分组整帧丢弃，不保留载荷副本；
- 正式播出册零增；
- 只递增未知版本拒收数（version_rejects）；
- 等待编排源重发受支持版本流。

不采用乙路径（入废组匣、派生修订帧、核准映射后重跑）。两条路径不得并用：
一旦在这一个切口上选定甲路径，废组匣就不会为未备案版本留下任何原始字节副本。

三个面共用本模块的 ``evaluate`` 作为唯一判定来源：

- 版本准入面（提交/推进）
- 正式播出册（on_air_slots，另有库级触发器兜底）
- 交割预览栏（分组预览）

任何一面各写一份判断都可能出现假绿，所以只认这一份。
"""

from __future__ import annotations

CUT_ID = 10
TITLE = "版本戳未登记禁升正式播出"
SYMPTOM = "版本戳未登记仍升正式播出"

# 未登记版本戳的判语代码。预览、拒收计数、时间线都用同一个代码。
REASON_CODE = "VERSION_UNREGISTERED"

# 没有显式版本戳字节时，按台站标准 A/B 组型记成 01。
DEFAULT_STAMP = "01"

# 台站协议表初始登记项。只有这里列出的戳才是本台解码表认得的。
# 运行期以 version_registry 表为准，这张常量只用于冷启动播种。
SUPPORTED = (
    {
        "stamp": "01",
        "label": "标准 RDS A/B 组",
        "note": "台站解码表登记的标准组型版本戳",
    },
)

_HEX = "0123456789ABCDEF"


def normalize_stamp(value: object) -> str | None:
    """把版本戳字节折成两位大写十六进制。

    空值折回 ``None`` 表示没带版本戳；带了但不是一个字节，抛 ``ValueError``。
    """

    if value is None:
        return None
    text = str(value).strip().upper()
    if text.startswith("0X"):
        text = text[2:]
    if not text:
        return None
    if len(text) == 1:
        text = "0" + text
    if len(text) != 2 or any(char not in _HEX for char in text):
        raise ValueError("版本戳必须是一个字节的十六进制")
    return text


def evaluate(stamp: str, registered: object) -> dict:
    """判定一个版本戳字节是否准入。

    ``registered`` 是已登记戳的集合（或可迭代对象）。返回体是稳定的纯数据，
    同样的输入永远得到同样的输出，方便复现拒升判定。
    """

    known = {str(item).upper() for item in registered}
    registered_flag = stamp in known
    return {
        "stamp": stamp,
        "registered": registered_flag,
        "admitted": registered_flag,
        "reason_code": None if registered_flag else REASON_CODE,
        "reason_text": (
            ""
            if registered_flag
            else f"版本戳 {stamp} 未在协议表登记，禁止升入正式播出册"
        ),
    }


def wired() -> bool:
    return True
