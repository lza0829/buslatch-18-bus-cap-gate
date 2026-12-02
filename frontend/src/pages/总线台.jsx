import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { 取 } from "../api.js";
import Table from "../Table.jsx";
import "../容量湾.css";

export default function 总线台() {
  const [rows, setRows] = useState([]);
  const [容, set容] = useState(null);
  const reload = () => {
    取("/总线台").then(setRows);
    取("/容量湾").then(set容).catch(() => set容(null));
  };
  useEffect(() => { reload(); }, []);
  return (
    <div>
      <h1 className="题">总线台</h1>
      <p className="述">每条总线的协议、占用态与持有租约。占用绿必须能对上有效租约。容量湾另盯并发开会话计数（非冻结徽章），与本表联动。</p>
      <div className="行"><button className="次" onClick={reload}>刷新</button></div>
      {容 && (
        <div className="容台卡">
          <span className="容chip 溢">容量湾闸</span>
          <b>{容.当前开会话数}/{容.容量上限}</b>
          <span>开会话水位（与核证同一计数器源，禁页面加减）</span>
          <span className={容.核对位 ? "通" : "断"}>{容.核对位 ? "容量核对位通过" : "容量核对位失败"}</span>
          {容.容量溢出数 > 0 && <span className="容chip 溢">容量溢出 {容.容量溢出数}</span>}
          <Link to="/容量湾">容量湾开写/腾位 →</Link>
        </div>
      )}
      <Table rows={rows} />
    </div>
  );
}
