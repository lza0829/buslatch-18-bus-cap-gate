import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { 取, 递包 } from "../api.js";
import Table from "../Table.jsx";
import "../容量湾.css";

export default function 容量湾() {
  // 容量核证报告：容量上限 / 当前开会话数 / 闸证有无 / 核对位 的唯一来源
  // 仪表与核证同读这一份服务器计数，页面不做任何本地加减
  const [证, set证] = useState(null);
  const [会话, set会话] = useState([]);
  const [闸证, set闸证] = useState([]);
  const [容冲, set容冲] = useState([]);
  const [来客, set来客] = useState("第三人");
  const [杆值, set杆值] = useState(2); // 滑杆仅本地态，改上限绝不请求后端
  const [杆注, set杆注] = useState("");
  const [拒包, set拒包] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const 重载 = useCallback(async () => {
    const [v, s, z, k] = await Promise.all([
      取("/容量湾").catch(() => null),
      取("/容量湾/会话").catch(() => []),
      取("/容量湾/闸证").catch(() => []),
      取("/冲突账").catch(() => []),
    ]);
    set证(v);
    set会话(Array.isArray(s) ? s : []);
    set闸证(Array.isArray(z) ? z : []);
    set容冲(Array.isArray(k) ? k.filter((r) => r.错码 === "容量溢出") : []);
    if (v && Number.isInteger(v.容量上限)) set杆值(v.容量上限); // 权威值回位
  }, []);

  useEffect(() => {
    重载();
  }, [重载]);

  const 开写 = async () => {
    setBusy(true);
    setErr("");
    set拒包(null);
    // 按钮不因容量满而 disabled 冒充闸证：永远直打后端，由同票容量闸裁决
    const r = await 递包("/容量湾/开", { 来客名: 来客 || "第三人" });
    setBusy(false);
    if (r.ok) {
      set来客("");
    } else {
      const d = r.data || {};
      set拒包(d);
      setErr(d.message || d.detail || `开写被拒（HTTP ${r.status}）`);
    }
    await 重载();
  };

  const 关释 = async (会话号) => {
    setErr("");
    const r = await 递包("/容量湾/关", { 会话号 });
    if (!r.ok) {
      const d = r.data || {};
      setErr(d.message || d.detail || `关闭失败（HTTP ${r.status}）`);
    }
    await 重载();
  };

  const 复位预置 = async () => {
    setBusy(true);
    setErr("");
    set拒包(null);
    const r = await 递包("/容量湾/复位", {});
    setBusy(false);
    if (!r.ok) setErr(`复位失败（HTTP ${r.status}）`);
    set来客("第三人");
    set杆注("");
    await 重载();
  };

  const 上限 = 证?.容量上限 ?? 2;
  const 当前 = 证?.当前开会话数 ?? 0;
  const 满 = 当前 >= 上限;
  const 在开会话 = 会话.filter((s) => s.态 === "开");
  const 最近拒 = 证?.最近拒审 || null;

  return (
    <div>
      <h1 className="题">容量湾 · 总线容量闸</h1>
      <p className="述">
        专属容量域：上限只读二人，预置二人在开；第三人开写由后端同票容量臂拒审，
        拒审类型与错码均为「容量溢出」并落闸证、进冲突账。关释腾位后再开成功。
        闸盯的是开会话计数，与冻结徽章无关；前端禁用按钮不算闸证。
      </p>

      <div className="行">
        <button className="主钮" onClick={复位预置} disabled={busy}>复位为预置二人</button>
        <button className="次" onClick={重载}>重新核证</button>
        <Link className="次" to="/总线验" style={{ textDecoration: "none" }}>总线验同屏 →</Link>
        <Link className="次" to="/冲突账" style={{ textDecoration: "none" }}>冲突账 →</Link>
      </div>

      <div className="容顶格 容区">
        <section className="容卡" aria-label="容量水位仪表">
          <h2 className="容卡标题">开会话数仪表（与核证同一计数源）</h2>
          <div className="容仪表">
            <span className={`容大数${满 ? " 满" : ""}`}>{当前}</span>
            <span className="容上限数">/ {上限} 人</span>
            <span className="容仪表注">{满 ? "已达上限：新开写将整拒" : "尚有腾位"}</span>
            <span className="容只读戳">上限只读</span>
          </div>
          <div className="容条壳" aria-hidden="true">
            <div className={`容条${满 ? " 满" : ""}`} style={{ width: `${Math.min(100, (当前 / Math.max(1, 上限)) * 100)}%` }} />
          </div>

          <div className="容滑行">
            <label htmlFor="上限滑杆">滑杆改上限</label>
            <input
              id="上限滑杆"
              type="range"
              min={1}
              max={6}
              step={1}
              value={杆值}
              onChange={(e) => {
                const v = Number(e.target.value);
                set杆值(v);
                set杆注(`滑杆改动已整忽略：权威上限只读，仍为 ${证?.容量上限 ?? 2} 人（不上行、不落库）`);
              }}
            />
            <span className="容滑值">{杆值}</span>
          </div>
          <p className="容滑注">{杆注 || "拖动滑杆不会修改服务器容量上限。"}</p>

          <div className="容操作行">
            <input
              value={来客}
              onChange={(e) => set来客(e.target.value)}
              placeholder="来客名（默认第三人）"
              aria-label="来客名"
            />
            <button className="主钮" onClick={开写} disabled={busy}>开写会话</button>
          </div>
          {err && <pre className="码">{err}</pre>}

          {(拒包 || 最近拒) && (
            <div className="容拒包" role="alert">
              <div className="容拒题">
                <span className="容chip 溢">拒审类型：容量溢出</span>
                <span className="容chip 溢">错码：容量溢出</span>
                <span className="容chip">HTTP {拒包?.status || 409}</span>
              </div>
              <div className="容chips">
                <span className="容chip">容量上限 <b>{拒包?.容量上限 ?? 最近拒?.上限 ?? 上限}</b></span>
                <span className="容chip">当前开会话 <b>{拒包?.当前开会话数 ?? 证?.当前开会话数}</b></span>
                <span className="容chip 通">闸证有无：有</span>
                <span className="容chip">闸证号 <b>{拒包?.闸证号 ?? 最近拒?.证号}</b></span>
              </div>
              {拒包?.message && <pre className="码">{拒包.message}</pre>}
            </div>
          )}
        </section>

        <section className="容卡" aria-label="容量核证">
          <h2 className="容卡标题">容量核证（核对位与容量溢出错码同屏）</h2>
          {证 ? (
            <>
              <p className={证.核对位 ? "通" : "断"}>
                {证.核对位 ? "核对位通过：计数器 / 会话册 / 闸证三方同票" : "核对位失败"}
              </p>
              <div className="格">
                <div className="格项"><b>{证.容量上限}</b><span>容量上限（只读）</span></div>
                <div className="格项"><b>{证.当前开会话数}</b><span>当前开会话数</span></div>
                <div className="格项"><b>{证.闸证有无 ? "有" : "无"}</b><span>闸证有无</span></div>
                <div className="格项"><b>{证.核对位 ? "真" : "假"}</b><span>核对位</span></div>
              </div>
              <div className="容chips">
                <span className="容chip">计数器当前数 <b>{证.计数器当前数}</b></span>
                <span className="容chip">实开会话 <b>{证.实际开会话数}</b></span>
                <span className="容chip">闸证数 <b>{证.闸证数}</b></span>
                <span className={`容chip ${证.容量溢出数 > 0 ? "溢" : ""}`}>容量溢出拒审 <b>{证.容量溢出数}</b></span>
              </div>
              {证.最近拒审 && (
                <pre className="码">
{`最近拒审：类型=${证.最近拒审.拒审类型} 错码=${证.最近拒审.错码}
闸证=${证.最近拒审.证号} 水位=${证.最近拒审.水位前}→${证.最近拒审.水位后} 记时=${证.最近拒审.记时}`}
                </pre>
              )}
              {!!证.问题?.length && <pre className="码">{证.问题.join("\n")}</pre>}
              <p className="容说明">
                仪表数字与本核证都取自后端「容量闸.当前数」计数器，页面不做加减、无缓存副本。
              </p>
            </>
          ) : (
            <p className="空">核证加载中…</p>
          )}
        </section>
      </div>

      <h2 className="容册题">容量会话廊（{在开会话.length} 人在开）</h2>
      <Table
        rows={会话}
        cols={["会话号", "来客名", "态", "闸证号", "幂等键", "开时", "关时"]}
      />
      <div className="行" style={{ marginTop: "0.8rem" }}>
        {在开会话.map((s) => (
          <button key={s.会话号} className="次" onClick={() => 关释(s.会话号)}>
            关释腾位 {s.来客名} · {s.会话号}
          </button>
        ))}
      </div>

      <h2 className="容册题">容量闸证账（每笔开/拒/关都可核回闸证）</h2>
      <Table
        rows={闸证}
        cols={["证号", "判定", "来客名", "水位前", "水位后", "上限", "拒审类型", "错码", "记时"]}
      />

      <h2 className="容册题">冲突账联动 · 容量溢出镜像（{容冲.length} 行）</h2>
      <Table
        rows={容冲}
        cols={["冲突号", "总线键", "败方会话", "胜出租约", "错码", "记时"]}
      />
      <p className="容联动">
        <span>链路：容量湾开写 → 同票闸证 → 满额整拒（容量溢出）→ 冲突账镜像 → 总线验容量核证。</span>
        <Link to="/总线台">总线台</Link>
        <Link to="/会话廊">会话廊</Link>
        <Link to="/冲突账">冲突账</Link>
        <Link to="/总线验">总线验</Link>
      </p>
    </div>
  );
}
