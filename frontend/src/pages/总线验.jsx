import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { 取 } from "../api.js";

export default function 总线验() {
  const [v, setV] = useState(null);
  const reload = () => 取("/总线验").then(setV);
  useEffect(() => { reload(); }, []);
  const 容 = v?.容量 || null;
  return (
    <div>
      <h1 className="题">总线验</h1>
      <p className="述">占用态、开会话、有效租约三方同票。核对位失败则列问题。容量湾核证并入同屏：上限、当前数、闸证有无与容量溢出错码。</p>
      <div className="行"><button className="次" onClick={reload}>重新核证</button></div>
      {v && (
        <>
          <p className={v.核对位 ? "通" : "断"}>{v.核对位 ? "主链核对位通过" : "主链核对位失败"}</p>
          <div className="格">
            <div className="格项"><b>{v.占用总线数}</b><span>占用总线数</span></div>
            <div className="格项"><b>{v.开会话数}</b><span>开会话数（主链）</span></div>
            <div className="格项"><b>{v.有效租约数}</b><span>有效租约数</span></div>
          </div>
          {!!v.问题?.length && <pre className="码">{v.问题.join("\n")}</pre>}
        </>
      )}

      {容 && (
        <section className="容验块">
          <h2 className="题">容量闸核证 · 容量湾</h2>
          <p className={容.核对位 ? "通" : "断"}>
            {容.核对位 ? "容量核对位通过：水位计数器与开会话册、闸证同源" : "容量核对位失败"}
          </p>
          <div className="格">
            <div className="格项"><b>{容.容量上限}</b><span>容量上限（只读）</span></div>
            <div className="格项"><b>{容.当前开会话数}</b><span>当前开会话数（计数同源）</span></div>
            <div className="格项"><b>{容.闸证有无 ? "有" : "无"}</b><span>闸证有无</span></div>
            <div className="格项"><b>{容.容量溢出数}</b><span>容量溢出拒审</span></div>
          </div>
          <div className="容chips">
            <span className={`容chip ${容.核对位 ? "通" : "断"}`}>核对位 {容.核对位 ? "真" : "假"}</span>
            <span className="容chip">计数器当前数 {容.计数器当前数}</span>
            <span className="容chip">实开会话 {容.实际开会话数}</span>
            {容.最近拒审?.错码 === "容量溢出" && (
              <span className="容chip 溢">容量溢出错码同屏：{容.最近拒审.拒审类型}</span>
            )}
          </div>
          {容.最近拒审 && (
            <pre className="码">
{`最近拒审：拒审类型=${容.最近拒审.拒审类型 || "—"} 错码=${容.最近拒审.错码 || "—"}
闸证=${容.最近拒审.证号} 水位=${容.最近拒审.水位前}→${容.最近拒审.水位后}`}
            </pre>
          )}
          {!!容.问题?.length && <pre className="码">{容.问题.join("\n")}</pre>}
          <p className="容说明">
            容量仪表与本核证共用后端同一计数器，页面不本地加减；滑杆改上限被整忽略，前端禁用按钮不算闸证。
            {" "}<Link to="/容量湾">前往容量湾操作台 →</Link>
          </p>
        </section>
      )}
    </div>
  );
}
