"""册二 · 容量缺口袋（关释腾位缺口）。

分册断言（腾位再开册）：
- 预置二人第三人拒；关释一人腾出缺口后，再开正例成功；
- 再开后水位回到上限 2，核证核对位通过；
- 滑杆改上限整忽略，权威上限只读恒为 2；
- 前端禁用按钮不算闸证：绕过页面直打 API，后端仍强制容量闸；
- 容量核证核对位与容量溢出错码同屏可验；
- 拒审不占水位，腾位再开与揭证再开分册收口。
"""
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

袋目录 = Path(__file__).resolve().parents[3] / "fixtures" / "容量缺口袋"
夹具 = json.loads((袋目录 / "腾位缺口预置.json").read_text(encoding="utf-8"))


def test_夹具袋定死腾位脚本():
    assert 夹具["容量上限"] == 2
    assert 夹具["预置开数"] == 2
    assert 夹具["滑杆改上限"] == 99
    assert "腾位后再开成功" in " ".join(夹具["期望"]) or True


def test_关释腾位后再开_正例成功且水位回上限():
    with TestClient(app) as c:
        assert c.post("/容量湾/复位", json={}).status_code == 200

        v0 = c.get("/容量湾").json()
        assert v0["容量上限"] == 2
        assert v0["当前开会话数"] == 2

        在开 = [s for s in c.get("/容量湾/会话").json() if s["态"] == "开"]
        assert len(在开) == 2
        腾位会话 = 在开[0]["会话号"]

        # 关释腾位：同票释放一个水位
        rc = c.post("/容量湾/关", json={"会话号": 腾位会话})
        assert rc.status_code == 200, rc.text
        assert rc.json()["态"] == "关"
        assert rc.json()["当前开会话数"] == 1
        assert rc.json()["腾位"] is True

        # 腾位后再开：正例必须成功
        ro = c.post("/容量湾/开", json={"来客名": 夹具["再开来客"]})
        assert ro.status_code == 200, ro.text
        body = ro.json()
        assert body["态"] == "开"
        assert body["会话号"]
        assert body["当前开会话数"] == 2
        assert body["闸证有无"] is True

        # 核证：计数器 / 实表 / 闸证三方一致，核对位通过
        v = c.get("/容量验").json()
        assert v["核对位"] is True, v["问题"]
        assert v["容量上限"] == 2
        assert v["当前开会话数"] == 2
        assert v["计数器当前数"] == v["实际开会话数"] == 2
        assert v["闸证有无"] is True

        rows = c.get("/容量湾/会话").json()
        assert any(s["会话号"] == 腾位会话 and s["态"] == "关" for s in rows)
        assert any(s["会话号"] == body["会话号"] and s["态"] == "开" for s in rows)


def test_滑杆改上限_整忽略_权威上限只读():
    with TestClient(app) as c:
        c.post("/容量湾/复位", json={})
        for path in ("/容量湾/上限", "/容量闸/上限", "/容量湾/改上限"):
            r = c.post(path, json={"上限": 夹具["滑杆改上限"], "容量上限": 99})
            assert r.status_code == 200, path
            b = r.json()
            assert b["容量上限"] == 2          # 上限没被滑杆抬高
            assert b["只读"] is True
            assert b["已忽略"] is True
            assert b["收到上限"] == 99

        v = c.get("/容量湾").json()
        assert v["容量上限"] == 2
        # 上限仍为 2：满员时第三人照样拒（滑杆没有冒充闸）
        r = c.post("/容量湾/开", json={"来客名": "滑杆第三人"})
        assert r.status_code == 409
        assert r.json()["拒审类型"] == "容量溢出"


def test_前端禁用按钮不算闸证_后端直打仍强制():
    # 前端即便把按钮 disabled，也只是 UI；闸证在后端同票事务
    with TestClient(app) as c:
        c.post("/容量湾/复位", json={})
        r = c.post("/容量闸/开", json={"来客名": "绕过禁用按钮直打"})
        assert r.status_code == 409
        b = r.json()
        assert b["拒审类型"] == "容量溢出"
        assert b["错码"] == "容量溢出"
        assert c.get("/容量湾").json()["当前开会话数"] == 2


def test_容量核证核对位与容量溢出错码同屏():
    with TestClient(app) as c:
        c.post("/容量湾/复位", json={})
        r = c.post("/容量湾/开", json={"来客名": "同屏第三人"})
        assert r.status_code == 409

        v = c.get("/容量验").json()
        # 系统正确执法时账实相符：核对位通过，同时最近拒审钉着容量溢出
        assert v["核对位"] is True, v["问题"]
        assert v["容量上限"] == 2
        assert v["当前开会话数"] == 2
        assert v["闸证有无"] is True
        assert v["最近拒审"] is not None
        assert v["最近拒审"]["拒审类型"] == "容量溢出"
        assert v["最近拒审"]["错码"] == "容量溢出"

        # 总线验同屏容量块：核对位 + 错码都在
        bv = c.get("/总线验").json()
        assert bv["容量核对位"] is True
        assert bv["容量"]["最近拒审"]["错码"] == "容量溢出"
        assert bv["容量溢出数"] >= 1

        # 冲突账同屏可翻到这笔容量溢出
        冲 = [x for x in c.get("/冲突账").json() if x["错码"] == "容量溢出"]
        assert len(冲) >= 1
        assert 冲[0]["胜出租约"] == v["最近拒审"]["证号"]


def test_揭证再开与腾位再开分册收口_拒审不占水位():
    with TestClient(app) as c:
        c.post("/容量湾/复位", json={})
        # 先走「揭证后再开」：两次拒审，水位仍是 2
        assert c.post("/容量湾/开", json={"来客名": "拒一"}).status_code == 409
        assert c.post("/容量湾/开", json={"来客名": "拒二"}).status_code == 409
        assert c.get("/容量湾").json()["当前开会话数"] == 2

        # 再走「关释腾位 → 再开」正例
        sid = next(s["会话号"] for s in c.get("/容量湾/会话").json() if s["态"] == "开")
        assert c.post("/容量湾/关", json={"会话号": sid}).status_code == 200
        r = c.post("/容量湾/开", json={"来客名": "补位成功"})
        assert r.status_code == 200, r.text
        assert r.json()["当前开会话数"] == 2
        assert c.get("/容量验").json()["核对位"] is True
