from app.db import 连接
from app.modules import 总线外设闩, 总线容量闸

STUBS = ['总线双开互斥', '半截占线回滚', '租约世代钉', '跨板串线禁', '会话关释同票', '地址冲突闸', '热插拨总线', '协议混开拒', '租约超时作废', '外设迁线闸', '总线冻结写', '会话幂等键', '半截关释撕裂', '邻板租约禁串', '地址掩码继承', '多主仲裁账', '休眠唤醒占线', '总线容量闸']

建表附 = """
CREATE TABLE IF NOT EXISTS 空桩 (
  名 TEXT PRIMARY KEY,
  状态 TEXT NOT NULL DEFAULT '空桩'
);
"""


def 现在() -> str:
    return 总线外设闩.现在()


def 初始化库() -> None:
    c = 连接()
    总线外设闩.初始化(c)
    总线容量闸.初始化(c)
    c.executescript(建表附)
    for 名 in STUBS:
        c.execute("INSERT OR IGNORE INTO 空桩(名,状态) VALUES(?, '空桩')", (名,))
    # 总线容量闸已由空桩落为同票容量臂实现：登记状态翻为已实现（每次启动幂等校正）
    c.execute("UPDATE 空桩 SET 状态='已实现' WHERE 名='总线容量闸'")
    if c.execute("SELECT COUNT(*) FROM 板卡册").fetchone()[0] == 0:
        总线外设闩.演示复位(c)
    # 容量湾专属夹具：全新库即预置上限二人、二人在开（已存在则保留现场）
    总线容量闸.确保容量湾(c)
    c.commit()
    c.close()
