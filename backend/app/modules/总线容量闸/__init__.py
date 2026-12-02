"""总线容量闸 · 容量湾并发上限闸。

架构（全局唯一贯彻）：**同票容量臂**——开会话与容量证据同笔事务。

定死的正确性：
- 容量闸.当前数 是唯一水位计数器；闸判、仪表、核证、总览同读此源，
  前端不得本地加减，也不存在缓存副本；
- 每次开写在 ``BEGIN IMMEDIATE`` 事务内同笔完成：锁闸行 → 对水位 →
  写容量会话 → 计数器 +1 → 写容量闸证（闸证）→ 提交。
  闸证与开会话同票，提交前任何半截写入随事务回滚，水位回到请求前；
- 达到上限后整拒：不产生容量会话（不得无证超容），但落「拒审」闸证
  并镜像一行到冲突账（错码=拒审类型=``容量溢出``），拒审可核回闸证；
- 关释腾位同样同票：会话置关、计数器 -1、关释闸证一笔提交；
  开与关同窗交错时 SQLite 写锁串行化 + 闸行计数判定，失败闭；
- 容量上限只读（常量 2），任何改上限请求只接收、整忽略、不落库。

与主链（总线外设闩）的关系：容量湾是专属容量域，盯的是「并发开会话数」
这一计数，不是总线冻结徽章，也不复用单总线占用互斥。
"""
from __future__ import annotations

import sqlite3

from app.modules import 总线外设闩 as 主链

# --- 容量湾专属常量（上限只读，滑杆/改上限一律不可写） -----------------------
闸键 = "容量湾"
闸名 = "容量湾并发容量闸"
容量上限 = 2
溢出码 = "容量溢出"
架构名 = "同票容量臂"

_预置天干 = ("甲", "乙", "丙", "丁", "戊", "己")


class 容量闸异常(Exception):
    """容量闸业务异常，路由映射为 409。"""


class 容量溢出异常(容量闸异常):
    """满额拒审；携带可直接回包的结构化拒审包（含容量溢出类型）。"""

    def __init__(self, 包: dict):
        self.包 = 包
        super().__init__(包.get("detail") or 溢出码)


def 现在() -> str:
    return 主链.现在()


def 新号(前缀: str) -> str:
    return 主链.新号(前缀)


# --- 建表 -------------------------------------------------------------------
def 初始化(c) -> None:
    """创建容量闸三表（幂等）。

    顺带把连接切到 Row 工厂：本模块所有读数按列名访问，使调用方即使传入
    未设 row_factory 的裸 sqlite3 连接（如评测直调）也能正常工作。
    """
    c.row_factory = sqlite3.Row
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 容量闸 (
  闸键 TEXT PRIMARY KEY,
  闸名 TEXT NOT NULL,
  上限 INTEGER NOT NULL,
  当前数 INTEGER NOT NULL DEFAULT 0,
  闸证号 TEXT NOT NULL DEFAULT '',
  闸态 TEXT NOT NULL DEFAULT '开闸',
  更新时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 容量会话 (
  会话号 TEXT PRIMARY KEY,
  闸键 TEXT NOT NULL,
  来客名 TEXT NOT NULL DEFAULT '',
  态 TEXT NOT NULL DEFAULT '开',
  闸证号 TEXT NOT NULL DEFAULT '',
  幂等键 TEXT NOT NULL DEFAULT '',
  开时 TEXT NOT NULL DEFAULT '',
  关时 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 容量闸证 (
  证号 TEXT PRIMARY KEY,
  闸键 TEXT NOT NULL,
  会话号 TEXT NOT NULL DEFAULT '',
  来客名 TEXT NOT NULL DEFAULT '',
  判定 TEXT NOT NULL,
  水位前 INTEGER NOT NULL,
  水位后 INTEGER NOT NULL,
  上限 INTEGER NOT NULL,
  拒审类型 TEXT NOT NULL DEFAULT '',
  错码 TEXT NOT NULL DEFAULT '',
  幂等键 TEXT NOT NULL DEFAULT '',
  记时 TEXT NOT NULL
);
"""
    )


def _冲突账存在(c) -> bool:
    return c.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='冲突账'"
    ).fetchone() is not None


def _镜像冲突账(c, *, 开写号: str, 闸证号: str, ts: str) -> None:
    """把容量拒审镜像进主链冲突账，使冲突账可查容量溢出（同事务）。"""
    if not _冲突账存在(c):
        return
    c.execute(
        "INSERT INTO 冲突账(冲突号,总线键,败方会话,胜出租约,错码,记时)"
        " VALUES(?,?,?,?,?,?)",
        (新号("冲突"), 闸键, 开写号, 闸证号, 溢出码, ts),
    )


# --- 回包构造 ---------------------------------------------------------------
def _成功包(*, 会话号: str, 证号: str, 来客名: str, 上限v: int,
          水位前: int, 水位后: int, 回放: bool = False) -> dict:
    return {
        "ok": True,
        "成功": True,
        "回放": 回放,
        "会话号": 会话号,
        "闸证号": 证号,
        "闸键": 闸键,
        "来客名": 来客名,
        "态": "开",
        "容量上限": 上限v,
        "当前开会话数": 水位后,
        "当前数": 水位后,
        "闸证有无": True,
        "核对位": True,
        "水位前": 水位前,
        "水位后": 水位后,
        "架构": 架构名,
    }


def _拒包(*, 上限v: int, 当前: int, 证号: str, 来客名: str, 开写号: str) -> dict:
    return {
        "ok": False,
        "成功": False,
        "拒": True,
        "拒审": True,
        # 拒审类型字段与错码同写「容量溢出」，多处别名便于核回
        "拒审类型": 溢出码,
        "类型": 溢出码,
        "错码": 溢出码,
        "code": "CAPACITY_OVERFLOW",
        "detail": 溢出码,
        "message": (
            f"容量湾上限 {上限v} 人已满（当前开会话 {当前}）；"
            f"{来客名} 的开写触发容量闸同票拒审，未产生新开会话。"
        ),
        "闸键": 闸键,
        "来客名": 来客名,
        "开写号": 开写号,
        "容量上限": 上限v,
        "当前开会话数": 当前,
        "当前数": 当前,
        "闸证有无": True,
        "闸证号": 证号,
        "水位前": 当前,
        "水位后": 当前,
        "架构": 架构名,
    }


# --- 预置 / 复位 -------------------------------------------------------------
def 预置容量湾(c, 上限值: int = 容量上限, 预置开数: int = 2) -> dict:
    """把容量湾复位为专属夹具：只读上限二人，预置两个在开会话（二人）。

    两个预置会话也走同一道同票开闸，各自带放行闸证与水位 0→1→2。
    """
    初始化(c)
    c.execute("DELETE FROM 容量闸证 WHERE 闸键=?", (闸键,))
    c.execute("DELETE FROM 容量会话 WHERE 闸键=?", (闸键,))
    c.execute("DELETE FROM 容量闸 WHERE 闸键=?", (闸键,))
    if _冲突账存在(c):
        c.execute(
            "DELETE FROM 冲突账 WHERE 总线键=? AND 错码=?",
            (闸键, 溢出码),
        )
    ts = 现在()
    c.execute(
        "INSERT INTO 容量闸(闸键,闸名,上限,当前数,闸证号,闸态,更新时)"
        " VALUES(?,?,?,?,?,?,?)",
        (闸键, 闸名, int(上限值), 0, "", "开闸", ts),
    )
    c.commit()
    for i in range(max(0, int(预置开数))):
        名 = f"预置{_预置天干[i] if i < len(_预置天干) else i + 1}"
        开容量会话(c, 来客名=名, 幂等键=f"预置-{闸键}-{i + 1:02d}")
    return 容量核证(c)


def 确保容量湾(c) -> dict:
    """启动时确保闸存在；全新库则直接落「上限二人 + 预置二人」夹具。"""
    初始化(c)
    g = c.execute("SELECT 1 FROM 容量闸 WHERE 闸键=?", (闸键,)).fetchone()
    if g is None:
        return 预置容量湾(c)
    return 容量核证(c)


# --- 同票开闸（核心） -------------------------------------------------------
def 开容量会话(c, 来客名: str = "第三人", 幂等键: str = "") -> dict:
    """开会话与容量证据同笔：满额整拒（落拒证），有空位则同票放行。"""
    来客名 = (str(来客名) if 来客名 is not None else "").strip() or "第三人"
    幂等键 = 幂等键 or ""

    # 幂等回放：同一幂等键的在开会话直接回原笔，不重复占水位
    if 幂等键:
        old = c.execute(
            "SELECT * FROM 容量会话 WHERE 闸键=? AND 幂等键=? AND 态='开'",
            (闸键, 幂等键),
        ).fetchone()
        if old is not None:
            g = c.execute("SELECT * FROM 容量闸 WHERE 闸键=?", (闸键,)).fetchone()
            return _成功包(
                会话号=old["会话号"],
                证号=old["闸证号"] or "",
                来客名=old["来客名"],
                上限v=int(g["上限"]) if g else 容量上限,
                水位前=int(g["当前数"]) if g else 0,
                水位后=int(g["当前数"]) if g else 0,
                回放=True,
            )

    c.execute("BEGIN IMMEDIATE")
    会话号 = 证号 = 开写号 = ""
    try:
        g = c.execute("SELECT * FROM 容量闸 WHERE 闸键=?", (闸键,)).fetchone()
        if g is None:
            # 闸行缺失属于夹具未预置：失败闭，绝不默认放行
            c.rollback()
            raise 容量闸异常("容量闸未预置，请先复位容量湾")
        上限v = int(g["上限"])
        水位前 = int(g["当前数"])
        ts = 现在()

        if 水位前 >= 上限v:
            # —— 满额：同票落拒审闸证 + 冲突账镜像，然后整拒 ——
            证号 = 新号("闸证")
            开写号 = 新号("开写")
            c.execute(
                "INSERT INTO 容量闸证(证号,闸键,会话号,来客名,判定,水位前,水位后,"
                "上限,拒审类型,错码,幂等键,记时) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (证号, 闸键, 开写号, 来客名, "拒审", 水位前, 水位前, 上限v,
                 溢出码, 溢出码, 幂等键, ts),
            )
            c.execute(
                "UPDATE 容量闸 SET 闸证号=?, 闸态='满闸', 更新时=? WHERE 闸键=?",
                (证号, ts, 闸键),
            )
            _镜像冲突账(c, 开写号=开写号, 闸证号=证号, ts=ts)
            c.commit()
            raise 容量溢出异常(
                _拒包(上限v=上限v, 当前=水位前, 证号=证号,
                      来客名=来客名, 开写号=开写号)
            )

        # —— 有空位：会话 / 计数器 / 闸证 同笔写入 ——
        会话号 = 新号("容量会话")
        证号 = 新号("闸证")
        水位后 = 水位前 + 1
        c.execute(
            "INSERT INTO 容量会话(会话号,闸键,来客名,态,闸证号,幂等键,开时,关时)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (会话号, 闸键, 来客名, "开", 证号, 幂等键, ts, ""),
        )
        c.execute(
            "INSERT INTO 容量闸证(证号,闸键,会话号,来客名,判定,水位前,水位后,"
            "上限,拒审类型,错码,幂等键,记时) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (证号, 闸键, 会话号, 来客名, "放行", 水位前, 水位后, 上限v,
             "", "", 幂等键, ts),
        )
        c.execute(
            "UPDATE 容量闸 SET 当前数=?, 闸证号=?, 闸态=?, 更新时=? WHERE 闸键=?",
            (水位后, 证号, "满闸" if 水位后 >= 上限v else "开闸", ts, 闸键),
        )
        c.commit()
    except 容量溢出异常:
        # 拒审证据已同票提交，异常带着回包上抛，不得再 rollback
        raise
    except 容量闸异常:
        c.rollback()
        raise
    except Exception:
        # 半截闸证/会话/计数任一写失败：整笔回滚，水位回到请求前
        c.rollback()
        raise

    return _成功包(
        会话号=会话号, 证号=证号, 来客名=来客名, 上限v=上限v,
        水位前=水位前, 水位后=水位后,
    )


# --- 同票关释（腾位） -------------------------------------------------------
def 关容量会话(c, 会话号: str) -> dict:
    """关闭容量会话并同票释放一个水位；交错并发下失败闭。"""
    s = c.execute(
        "SELECT * FROM 容量会话 WHERE 会话号=?", (会话号,)
    ).fetchone()
    if s is None:
        raise 容量闸异常("容量会话不存在")
    if s["态"] != "开":
        raise 容量闸异常("容量会话未开")

    c.execute("BEGIN IMMEDIATE")
    try:
        g = c.execute("SELECT * FROM 容量闸 WHERE 闸键=?", (闸键,)).fetchone()
        if g is None:
            c.rollback()
            raise 容量闸异常("容量闸未预置")
        上限v = int(g["上限"])
        水位前 = int(g["当前数"])
        if 水位前 <= 0:
            c.rollback()
            raise 容量闸异常("容量水位异常：计数为 0 却有关闭，失败闭")
        ts = 现在()
        证号 = 新号("闸证")
        水位后 = 水位前 - 1
        cur = c.execute(
            "UPDATE 容量闸 SET 当前数=?, 闸证号=?, 闸态=?, 更新时=?"
            " WHERE 闸键=? AND 当前数>0",
            (水位后, 证号, "满闸" if 水位后 >= 上限v else "开闸", ts, 闸键),
        )
        if cur.rowcount != 1:
            c.rollback()
            raise 容量闸异常("关释腾位失败闭：水位计数器未更新")
        c.execute(
            "UPDATE 容量会话 SET 态='关', 关时=? WHERE 会话号=?",
            (ts, 会话号),
        )
        c.execute(
            "INSERT INTO 容量闸证(证号,闸键,会话号,来客名,判定,水位前,水位后,"
            "上限,拒审类型,错码,幂等键,记时) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (证号, 闸键, 会话号, s["来客名"], "关释", 水位前, 水位后, 上限v,
             "", "", s["幂等键"] or "", ts),
        )
        c.commit()
    except 容量闸异常:
        c.rollback()
        raise
    except Exception:
        c.rollback()
        raise

    return {
        "ok": True,
        "成功": True,
        "会话号": 会话号,
        "态": "关",
        "闸证号": 证号,
        "闸键": 闸键,
        "容量上限": 上限v,
        "当前开会话数": 水位后,
        "当前数": 水位后,
        "闸证有无": True,
        "核对位": True,
        "水位前": 水位前,
        "水位后": 水位后,
        "腾位": True,
        "架构": 架构名,
    }


# --- 只读上限：改上限请求整忽略 ---------------------------------------------
def 忽略上限修改(c, body=None) -> dict:
    收到 = None
    if body is not None:
        收到 = getattr(body, "上限", None)
        if 收到 is None:
            收到 = getattr(body, "容量上限", None)
    报 = 容量核证(c)
    报.update({
        "已忽略": True,
        "只读": True,
        "收到上限": 收到,
        "说明": "容量上限只读；滑杆或改上限请求已整忽略，权威上限仍为夹具定值。",
        "架构": 架构名,
    })
    return 报


# --- 核证（唯一容量面报告） -------------------------------------------------
def 容量核证(c) -> dict:
    """交回：容量上限、当前开会话数、闸证有无、核对位；并对拍计数器与实表。"""
    try:
        g = c.execute("SELECT * FROM 容量闸 WHERE 闸键=?", (闸键,)).fetchone()
    except sqlite3.OperationalError:
        初始化(c)
        g = c.execute("SELECT * FROM 容量闸 WHERE 闸键=?", (闸键,)).fetchone()

    if g is None:
        return {
            "核对位": False,
            "闸键": 闸键,
            "闸名": 闸名,
            "容量上限": 容量上限,
            "当前开会话数": 0,
            "计数器当前数": 0,
            "实际开会话数": 0,
            "闸证有无": False,
            "最新闸证号": "",
            "闸证数": 0,
            "拒审数": 0,
            "容量溢出数": 0,
            "最近拒审": None,
            "会话列表": [],
            "问题": ["容量闸未预置"],
            "架构": 架构名,
        }

    上限v = int(g["上限"])
    计数 = int(g["当前数"])  # 权威计数器：闸判/仪表/核证同此源
    实开 = c.execute(
        "SELECT COUNT(*) FROM 容量会话 WHERE 闸键=? AND 态='开'", (闸键,)
    ).fetchone()[0]
    证数 = c.execute(
        "SELECT COUNT(*) FROM 容量闸证 WHERE 闸键=?", (闸键,)
    ).fetchone()[0]
    拒数 = c.execute(
        "SELECT COUNT(*) FROM 容量闸证 WHERE 闸键=? AND 判定='拒审'", (闸键,)
    ).fetchone()[0]
    溢出数 = c.execute(
        "SELECT COUNT(*) FROM 容量闸证 WHERE 闸键=? AND 错码=?", (闸键, 溢出码)
    ).fetchone()[0]

    问题: list[str] = []
    if 上限v != 容量上限:
        问题.append(f"容量上限被改写为 {上限v}（只读定值应为 {容量上限}）")
    if 计数 != int(实开):
        问题.append(f"水位计数器 {计数} 与容量会话册实开 {int(实开)} 不同源/漂移")
    if 计数 < 0:
        问题.append("水位计数器为负")
    if 计数 > 上限v:
        问题.append(f"当前开会话 {计数} 超过容量上限 {上限v}：存在无证超容")

    for s in c.execute(
        "SELECT * FROM 容量会话 WHERE 闸键=? AND 态='开' ORDER BY rowid", (闸键,)
    ).fetchall():
        z = c.execute(
            "SELECT * FROM 容量闸证 WHERE 证号=?", (s["闸证号"],)
        ).fetchone()
        if z is None:
            问题.append(f"开会话 {s['会话号']} 缺同票闸证")
        elif z["判定"] != "放行" or z["会话号"] != s["会话号"]:
            问题.append(f"开会话 {s['会话号']} 的闸证不匹配")

    闸证有无 = bool(g["闸证号"]) or 证数 > 0
    if g["闸证号"] and c.execute(
        "SELECT 1 FROM 容量闸证 WHERE 证号=?", (g["闸证号"],)
    ).fetchone() is None:
        问题.append(f"闸行最新闸证号 {g['闸证号']} 指向不存在的闸证")

    最近拒 = c.execute(
        "SELECT * FROM 容量闸证 WHERE 闸键=? AND 判定='拒审' ORDER BY rowid DESC LIMIT 1",
        (闸键,),
    ).fetchone()

    return {
        "核对位": len(问题) == 0,
        "闸键": 闸键,
        "闸名": g["闸名"],
        "容量上限": 上限v,
        # 仪表与核证当前数必须同源：都取容量闸.当前数计数器
        "当前开会话数": 计数,
        "计数器当前数": 计数,
        "实际开会话数": int(实开),
        "闸证有无": 闸证有无,
        "最新闸证号": g["闸证号"],
        "闸证数": int(证数),
        "拒审数": int(拒数),
        "容量溢出数": int(溢出数),
        "最近拒审": dict(最近拒) if 最近拒 is not None else None,
        # 附会话册，使复位/核证回包即可取到可关释的会话号（与 /容量湾/会话 同源）
        "会话列表": 容量会话列表(c),
        "问题": 问题,
        "架构": 架构名,
    }


def 容量会话列表(c) -> list[dict]:
    return [
        dict(r)
        for r in c.execute(
            "SELECT * FROM 容量会话 WHERE 闸键=? ORDER BY rowid DESC", (闸键,)
        ).fetchall()
    ]


def 容量证列表(c, 判定: str = "") -> list[dict]:
    if 判定:
        rows = c.execute(
            "SELECT * FROM 容量闸证 WHERE 闸键=? AND 判定=? ORDER BY rowid DESC LIMIT 200",
            (闸键, 判定),
        ).fetchall()
    else:
        rows = c.execute(
            "SELECT * FROM 容量闸证 WHERE 闸键=? ORDER BY rowid DESC LIMIT 200",
            (闸键,),
        ).fetchall()
    return [dict(r) for r in rows]


# --- 与主链同构的便捷别名（供直接调用/测试） ---------------------------------
def 总览(c) -> dict:
    return 容量核证(c)


def 核证(c) -> dict:
    return 容量核证(c)


def 开会话(c, 来客名: str = "第三人", 幂等键: str = "") -> dict:
    return 开容量会话(c, 来客名, 幂等键)


def 关会话(c, 会话号: str) -> dict:
    return 关容量会话(c, 会话号)


def 复位(c) -> dict:
    return 预置容量湾(c)
