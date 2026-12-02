import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";
import "../容量湾.css";

export default function 会话廊() {
  const [rows, setRows] = useState([]);
  const [容, set容] = useState(null);
  const [外设号, set外设号] = useState("外设闪存");
  const [err, setErr] = useState("");
  const reload = () => 取("/会话廊").then(setRows);
  useEffect(() => {
    reload();
    取("/容量湾").then(set容).catch(() => set容(null));
  }, []);
  const 开 = () => {
    setErr("");
    递("/会话廊/开", { 外设号 })
      .then(reload)
      .catch((e) => { setErr(String(e.message || e)); reload(); });
  };
  const 关 = (会话号) => {
    setErr("");
    递("/会话廊/关", { 会话号 }).then(reload).catch((e) => setErr(String(e.message || e)));
  };
  return (
    <div>
      <h1 className="题">会话廊</h1>
      <p className="述">开会话占租约；同总线第二开应失败并记冲突。关闭须同票释租。容量湾是独立并发上限域：二人满额第三人整拒，关释腾位后再开成功。</p>
      {容 && (
        <div className="容廊条">
          <span className="容chip 溢">容量湾</span>
          <b>{容.当前开会话数}/{容.容量上限}</b>
          <span>容量开会话水位 · 核证当前数同源 · 闸证{容.闸证有无 ? "有" : "无"} · 容量溢出拒审 {容.容量溢出数}</span>
          <Link to="/容量湾">容量湾会话廊/腾位再开 →</Link>
        </div>
      )}
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <input value={外设号} onChange={(e) => set外设号(e.target.value)} style={{ background: "#0d1b26", color: "#d8e8ef", border: "1px solid #1c3342", padding: "0.45rem 0.6rem" }} />
        <button className="主钮" onClick={开}>开会话</button>
        <button className="次" onClick={reload}>刷新</button>
      </div>
      <Table rows={rows} />
      <div className="行" style={{ marginTop: "0.8rem" }}>
        {rows.filter((r) => r.态 === "开").map((r) => (
          <button key={r.会话号} className="次" onClick={() => 关(r.会话号)}>关闭 {r.会话号}</button>
        ))}
      </div>
    </div>
  );
}
