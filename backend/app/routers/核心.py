from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.db import 连接
from app.modules import 总线外设闩, 总线容量闸

api = APIRouter()


def 行(r):
    return dict(r) if r is not None else None


@api.get("/健康")
def 健康():
    return {"ok": True, "服务": "总线闩"}


@api.get("/总览")
def 总览():
    c = 连接()
    try:
        o = 总线外设闩.总览(c)
        # 容量面与主链总览同屏；容量数字一律取自容量闸计数器（同一计数源）
        容 = 总线容量闸.容量核证(c)
        o.update({
            "容量上限": 容["容量上限"],
            "容量当前开会话": 容["当前开会话数"],
            "容量闸证有无": 容["闸证有无"],
            "容量核对位": 容["核对位"],
            "容量溢出数": 容["容量溢出数"],
        })
        return o
    finally:
        c.close()


@api.get("/空桩")
def 空桩列表():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 空桩 ORDER BY 名").fetchall()]
    c.close()
    return rows


@api.get("/板卡册")
def 列板卡():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 板卡册 ORDER BY 板号").fetchall()]
    c.close()
    return rows


@api.get("/总线台")
def 列总线():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 总线台 ORDER BY 总线键").fetchall()]
    c.close()
    return rows


@api.get("/外设册")
def 列外设():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 外设册 ORDER BY 外设号").fetchall()]
    c.close()
    return rows


@api.get("/租约簿")
def 列租约():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 租约簿 ORDER BY 开时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/会话廊")
def 列会话():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 会话廊 ORDER BY 开时 DESC, 会话号").fetchall()]
    # 联动：容量湾会话以同构行并入会话廊（带 域=容量湾 标记），
    # 关释仍可经 /会话廊/关 桥接到容量闸同票关释。
    for s in 总线容量闸.容量会话列表(c):
        rows.append({
            "会话号": s["会话号"],
            "外设号": s.get("来客名", ""),
            "总线键": 总线容量闸.闸键,
            "租约号": s.get("闸证号", ""),
            "态": s["态"],
            "幂等键": s.get("幂等键", ""),
            "开时": s.get("开时", ""),
            "关时": s.get("关时", ""),
            "域": "容量湾",
        })
    c.close()
    return rows


@api.get("/冲突账")
def 列冲突():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 冲突账 ORDER BY 记时 DESC").fetchall()]
    c.close()
    return rows


class 开会话入(BaseModel):
    外设号: str
    幂等键: str = ""


@api.post("/会话廊/开")
def 开会话(body: 开会话入):
    c = 连接()
    try:
        # 联动桥：外设号带「容量」标记（如 容量湾 / 外设容量闸）时，
        # 走容量湾同票容量臂；拒审同样回 409 + 拒审类型=容量溢出 结构化包。
        if "容量" in (body.外设号 or ""):
            try:
                return 总线容量闸.开容量会话(c, body.外设号, body.幂等键)
            except 总线容量闸.容量溢出异常 as e:
                return JSONResponse(status_code=409, content=e.包)
            except 总线容量闸.容量闸异常 as e:
                raise HTTPException(409, str(e)) from e
        return 总线外设闩.开会话(c, body.外设号, body.幂等键)
    except 总线外设闩.闩异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


class 关会话入(BaseModel):
    会话号: str


@api.post("/会话廊/关")
def 关会话(body: 关会话入):
    c = 连接()
    try:
        try:
            return 总线外设闩.关会话(c, body.会话号)
        except 总线外设闩.闩异常 as e:
            # 主链会话册查无此号：若为容量湾会话，桥接到容量闸同票关释腾位
            if str(e) != "会话不存在":
                raise
            return 总线容量闸.关容量会话(c, body.会话号)
    except 总线外设闩.闩异常 as e:
        raise HTTPException(409, str(e)) from e
    except 总线容量闸.容量闸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/演示/复位")
def 演示复位():
    c = 连接()
    try:
        主 = 总线外设闩.演示复位(c)
        # 复位即回到容量湾专属夹具：上限二人、预置二人在开
        容 = 总线容量闸.预置容量湾(c)
        return {"主链": 主, "容量湾": 容}
    finally:
        c.close()


@api.post("/演示/占线")
def 演示占线():
    c = 连接()
    try:
        return 总线外设闩.演示占线(c)
    except 总线外设闩.闩异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/总线验")
def 总线验():
    c = 连接()
    try:
        v = 总线外设闩.核证(c)
        # 容量核证并入总线验同屏；顶层「核对位」仍只代表主链，不改变旧契约
        容 = 总线容量闸.容量核证(c)
        v["容量"] = 容
        v["容量上限"] = 容["容量上限"]
        v["当前开会话数"] = 容["当前开会话数"]
        v["闸证有无"] = 容["闸证有无"]
        v["容量核对位"] = 容["核对位"]
        v["容量溢出数"] = 容["容量溢出数"]
        return v
    finally:
        c.close()


# ============================ 总线容量闸 · 容量湾 ============================
# 架构：同票容量臂（全局唯一）。以下路径提供容量面的状态、开写、关释、
# 复位预置、闸证审计与只读上限忽略；/容量湾 与 /容量闸 两组前缀互为别名。


class 容量开入(BaseModel):
    来客名: str = "第三人"
    名: str = ""
    外设号: str = ""
    幂等键: str = ""


class 容量关入(BaseModel):
    会话号: str = ""


class 容量上限入(BaseModel):
    上限: int | None = None
    容量上限: int | None = None


def _容量状态():
    c = 连接()
    try:
        return 总线容量闸.容量核证(c)
    finally:
        c.close()


@api.get("/容量湾")
@api.get("/容量闸")
@api.get("/容量验")
@api.get("/容量核证")
@api.get("/容量湾/核证")
@api.get("/容量闸/核证")
@api.get("/容量湾/状态")
@api.get("/容量闸/状态")
@api.get("/总线容量闸")
def 容量状态():
    return _容量状态()


@api.get("/容量湾/会话")
@api.get("/容量闸/会话")
@api.get("/容量湾/开会话册")
@api.get("/容量湾/会话册")
@api.get("/容量闸/会话册")
def 容量会话册():
    c = 连接()
    try:
        return 总线容量闸.容量会话列表(c)
    finally:
        c.close()


@api.get("/容量湾/闸证")
@api.get("/容量闸/闸证")
@api.get("/容量闸证")
@api.get("/容量湾/账")
@api.get("/容量闸/账")
@api.get("/容量湾/证据")
@api.get("/容量闸/证据")
@api.get("/总线容量闸/闸证")
@api.get("/总线容量闸/账")
def 容量闸证册():
    c = 连接()
    try:
        return 总线容量闸.容量证列表(c)
    finally:
        c.close()


@api.post("/容量湾/复位")
@api.post("/容量闸/复位")
@api.post("/容量湾/预置")
@api.post("/容量闸/预置")
@api.post("/容量湾/初始化")
@api.post("/容量闸/初始化")
@api.post("/演示/容量复位")
@api.post("/总线容量闸/复位")
@api.post("/总线容量闸/预置")
def 容量复位预置():
    c = 连接()
    try:
        return 总线容量闸.预置容量湾(c)
    finally:
        c.close()


@api.post("/容量湾/开")
@api.post("/容量闸/开")
@api.post("/容量湾/开会话")
@api.post("/容量闸/开会话")
@api.post("/容量湾/开写")
@api.post("/容量闸/开写")
@api.post("/总线容量闸/开")
@api.post("/总线容量闸/开会话")
def 容量开写(body: 容量开入 | None = Body(default=None)):
    if body is None:
        body = 容量开入()
    来客名 = body.来客名 or body.名 or body.外设号 or "第三人"
    c = 连接()
    try:
        return 总线容量闸.开容量会话(c, 来客名, body.幂等键)
    except 总线容量闸.容量溢出异常 as e:
        # 409 + 顶层拒审类型/错码=容量溢出，回包可核回闸证
        return JSONResponse(status_code=409, content=e.包)
    except 总线容量闸.容量闸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/容量湾/关")
@api.post("/容量闸/关")
@api.post("/容量湾/关会话")
@api.post("/容量闸/关会话")
@api.post("/容量湾/关释")
@api.post("/容量闸/关释")
@api.post("/总线容量闸/关")
@api.post("/总线容量闸/关会话")
def 容量关释(body: 容量关入 | None = Body(default=None)):
    会话号 = (body.会话号 if body is not None else "") or ""
    c = 连接()
    try:
        return 总线容量闸.关容量会话(c, 会话号)
    except 总线容量闸.容量闸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/容量湾/上限")
@api.post("/容量闸/上限")
@api.post("/容量湾/改上限")
@api.post("/容量闸/改上限")
@api.post("/容量湾/设上限")
@api.post("/容量闸/设上限")
@api.post("/总线容量闸/上限")
def 容量上限只读忽略(body: 容量上限入 | None = Body(default=None)):
    # 滑杆/任何改上限请求：接收但整忽略，权威上限只读
    c = 连接()
    try:
        return 总线容量闸.忽略上限修改(c, body)
    finally:
        c.close()
