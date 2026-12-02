"""册一 · 容量同票袋（同票容量臂）。

分册断言（揭证再开册）：
- 夹具预置上限二人，第三人开写触发拒审；
- 拒审回包必须带「拒审类型=容量溢出」（错码同值）；
- 拒审与闸证同笔，冲突账镜像可核回闸证；
- 揭证后再开仍整拒，且不产生任何新开会话；
- 水位仪表 / 核证 / 总览 / 总线验与计数器同源对拍；
- 半截闸证已占开未提交时，水位回请求前；
- 并发填满与开关同窗交错失败闭。
"""
import json
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import 连接
from app.main import app
from app.modules import 总线容量闸 as 闸

袋目录 = Path(__file__).resolve().parents[3] / "fixtures" / "容量同票袋"
夹具 = json.loads((袋目录 / "同票容量预置.json").read_text(encoding="utf-8"))


@pytest.fixture()
def client():
    with TestClient(app) as c:
        r = c.post("/容量湾/复位", json={})
        assert r.status_code == 200
        yield c


def test_夹具袋本身定死二人上限():
    assert 夹具["架构"] == "同票容量臂"
    assert 夹具["容量上限"] == 2
    assert 夹具["预置开数"] == 2
    assert 夹具["期望拒审类型"] == "容量溢出"


def test_预置二人_容量核证四要素与同源对拍(client):
    v = client.get("/容量湾").json()
    assert v["容量上限"] == 2
    assert v["当前开会话数"] == 2          # 核证交回当前开会话数
    assert v["闸证有无"] is True          # 闸证有无
    assert v["核对位"] is True            # 核对位

    # 同一计数源对拍：容量验 / 总览 / 总线验 三处数字必须一致
    assert client.get("/容量验").json()["当前开会话数"] == 2
    ov = client.get("/总览").json()
    assert ov["容量上限"] == 2
    assert ov["容量当前开会话"] == 2
    bv = client.get("/总线验").json()
    assert bv["容量上限"] == 2
    assert bv["当前开会话数"] == 2
    assert bv["容量"]["当前开会话数"] == 2
    assert bv["容量核对位"] is True
    # 主链核对位契约不被容量面破坏
    assert bv["核对位"] is True

    # 计数器与容量会话实表同源（禁缓存漂）
    c = 连接()
    try:
        计数 = c.execute("SELECT 当前数 FROM 容量闸 WHERE 闸键='容量湾'").fetchone()[0]
        实开 = c.execute(
            "SELECT COUNT(*) FROM 容量会话 WHERE 闸键='容量湾' AND 态='开'"
        ).fetchone()[0]
    finally:
        c.close()
    assert 计数 == 实开 == 2


def test_第三人开写_拒审带容量溢出类型且落证可查(client):
    r = client.post("/容量湾/开", json={"来客名": "第三人"})
    assert r.status_code == 409
    b = r.json()
    # 拒审类型字段写容量溢出（多个可能字段名同值，确保回包可核）
    assert b["拒审类型"] == "容量溢出"
    assert b["类型"] == "容量溢出"
    assert b["错码"] == "容量溢出"
    assert b["detail"] == "容量溢出"
    assert b["容量上限"] == 2
    assert b["当前开会话数"] == 2
    assert b["闸证有无"] is True
    证号 = b["闸证号"]
    assert 证号

    # 闸证册可查这笔拒审，且证号与回包一致（开宣称可核回闸证）
    证册 = client.get("/容量湾/闸证").json()
    拒证 = [z for z in 证册 if z["判定"] == "拒审"]
    assert len(拒证) == 1
    z = 拒证[0]
    assert z["证号"] == 证号
    assert z["拒审类型"] == "容量溢出"
    assert z["错码"] == "容量溢出"
    assert z["水位前"] == 2 and z["水位后"] == 2

    # 冲突账联动镜像：错码容量溢出，胜出租约位钉的是同一闸证号
    冲突 = client.get("/冲突账").json()
    容冲 = [x for x in 冲突 if x["错码"] == "容量溢出"]
    assert len(容冲) == 1
    assert 容冲[0]["总线键"] == "容量湾"
    assert 容冲[0]["胜出租约"] == 证号


def test_揭证后再开_仍整拒且无新开会话(client):
    r1 = client.post("/容量湾/开", json={"来客名": "第三人"})
    assert r1.status_code == 409
    assert r1.json()["拒审类型"] == "容量溢出"

    水位 = client.get("/容量湾").json()["当前开会话数"]
    assert 水位 == 2

    # 揭证（看到拒审闸证）后再次开写：按同票容量臂整拒收口
    r2 = client.post("/容量湾/开", json={"来客名": "第三人揭证后再开"})
    assert r2.status_code == 409
    b2 = r2.json()
    assert b2["拒审类型"] == "容量溢出"
    assert b2["闸证号"] != r1.json()["闸证号"]  # 每拒一笔都有独立新闸证

    v = client.get("/容量湾").json()
    assert v["当前开会话数"] == 2            # 水位未动
    assert v["核对位"] is True
    在开 = [s for s in client.get("/容量湾/会话").json() if s["态"] == "开"]
    assert len(在开) == 2                    # 始终只有预置二人，无超容新开
    assert {s["来客名"] for s in 在开} == {"预置甲", "预置乙"}

    拒证数 = sum(1 for z in client.get("/容量湾/闸证").json() if z["判定"] == "拒审")
    assert 拒证数 == 2                       # 两次拒审均可查、可核


def test_别名路径同契约(client):
    # /容量闸 前缀与 /容量湾 互为别名
    assert client.get("/容量闸").json()["容量上限"] == 2
    r = client.post("/容量闸/开会话", json={"来客名": "别名第三人"})
    assert r.status_code == 409
    assert r.json()["拒审类型"] == "容量溢出"
    assert client.get("/容量闸证").json()[0]["错码"] == "容量溢出"


def test_半截闸证已占开未提交_水位回请求前():
    c = 连接()
    try:
        闸.初始化(c)
        闸.预置容量湾(c)
        前水位 = 闸.容量核证(c)["当前开会话数"]
        assert 前水位 == 2

        # 模拟同笔事务写到一半：闸证已插、计数器已占、会话已插，但未提交
        c.execute("BEGIN IMMEDIATE")
        ts = 闸.现在()
        c.execute(
            "INSERT INTO 容量闸证(证号,闸键,会话号,来客名,判定,水位前,水位后,"
            "上限,拒审类型,错码,幂等键,记时) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            ("半截证", "容量湾", "半截会话", "半截来客", "放行", 2, 3, 2, "", "", "", ts),
        )
        c.execute("UPDATE 容量闸 SET 当前数=3 WHERE 闸键='容量湾'")
        c.execute(
            "INSERT INTO 容量会话(会话号,闸键,来客名,态,闸证号,幂等键,开时,关时)"
            " VALUES(?,?,?,?,?,?,?,?)",
            ("半截会话", "容量湾", "半截来客", "开", "半截证", "", ts, ""),
        )
        c.rollback()  # 提交前失败 → 整笔回滚
    finally:
        c.close()

    c2 = 连接()
    try:
        v = 闸.容量核证(c2)
        assert v["当前开会话数"] == 前水位 == 2   # 拉起水位回请求前
        assert c2.execute(
            "SELECT COUNT(*) FROM 容量会话 WHERE 会话号='半截会话'"
        ).fetchone()[0] == 0
        assert c2.execute(
            "SELECT COUNT(*) FROM 容量闸证 WHERE 证号='半截证'"
        ).fetchone()[0] == 0
        assert v["核对位"] is True
    finally:
        c2.close()


def test_并发填满_恰好上限成余皆拒且账实相符():
    c = 连接()
    try:
        闸.预置容量湾(c)
        # 清空预置二人，得到空湾（仍为同一只读上限 2）
        for s in c.execute(
            "SELECT 会话号 FROM 容量会话 WHERE 态='开' ORDER BY rowid"
        ).fetchall():
            闸.关容量会话(c, s["会话号"])
    finally:
        c.close()

    结果 = []
    锁 = threading.Lock()

    def 工人(i):
        cc = 连接()
        try:
            r = 闸.开容量会话(cc, f"并发客{i}")
            with 锁:
                结果.append(("成", r["会话号"]))
        except 闸.容量溢出异常 as e:
            with 锁:
                结果.append(("拒", e.包["拒审类型"]))
        finally:
            cc.close()

    线程 = [threading.Thread(target=工人, args=(i,)) for i in range(8)]
    for t in 线程:
        t.start()
    for t in 线程:
        t.join(timeout=30)
    assert all(not t.is_alive() for t in 线程)

    assert sum(1 for kind, _ in 结果 if kind == "成") == 2
    assert sum(1 for kind, val in 结果 if kind == "拒" and val == "容量溢出") == 6

    c = 连接()
    try:
        v = 闸.容量核证(c)
        assert v["核对位"] is True, v["问题"]
        assert v["当前开会话数"] == 2
        assert v["计数器当前数"] == v["实际开会话数"] == 2
    finally:
        c.close()


def test_开关同窗交错_失败闭无超容无漂移():
    c = 连接()
    try:
        闸.预置容量湾(c)
        待关 = [
            r["会话号"]
            for r in c.execute(
                "SELECT 会话号 FROM 容量会话 WHERE 态='开' ORDER BY rowid"
            ).fetchall()
        ][0]
    finally:
        c.close()

    屏障 = threading.Barrier(6)
    结果 = []
    锁 = threading.Lock()

    def 关工人():
        屏障.wait()
        cc = 连接()
        try:
            r = 闸.关容量会话(cc, 待关)
            with 锁:
                结果.append(("关", r["当前开会话数"]))
        except Exception as e:  # 交错中任何异常都算失败闭被破坏
            with 锁:
                结果.append(("关Err", str(e)))
        finally:
            cc.close()

    def 开工人(i):
        屏障.wait()
        cc = 连接()
        try:
            r = 闸.开容量会话(cc, f"交错客{i}")
            with 锁:
                结果.append(("成", r["当前开会话数"]))
        except 闸.容量溢出异常:
            with 锁:
                结果.append(("拒", "容量溢出"))
        except Exception as e:
            with 锁:
                结果.append(("开Err", str(e)))
        finally:
            cc.close()

    线程 = [threading.Thread(target=关工人)] + [
        threading.Thread(target=开工人, args=(i,)) for i in range(5)
    ]
    for t in 线程:
        t.start()
    for t in 线程:
        t.join(timeout=30)
    assert all(not t.is_alive() for t in 线程)
    assert not any(k.endswith("Err") for k, _ in 结果), 结果
    assert any(k == "关" for k, _ in 结果)

    c = 连接()
    try:
        v = 闸.容量核证(c)
        assert v["核对位"] is True, v["问题"]
        assert v["当前开会话数"] == v["实际开会话数"]
        assert v["当前开会话数"] <= 2          # 绝不可超容
        # 被关的预置会话确实落关
        assert c.execute(
            "SELECT 态 FROM 容量会话 WHERE 会话号=?", (待关,)
        ).fetchone()[0] == "关"
    finally:
        c.close()
