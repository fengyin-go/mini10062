import { NavLink, Route, Routes } from 'react-router-dom'

import Overview from './views/Overview'
import WorkbenchRoute from './views/WorkbenchRoute'

const navItems = [{ label: "运营概览", path: "/" }, { label: "展会登记", path: "/expo" }, { label: "展位分配", path: "/booth" }, { label: "搭建商", path: "/contractor" }, { label: "图纸版本", path: "/drawing" }, { label: "进场单", path: "/entry" }, { label: "电路布线", path: "/wiring" }, { label: "展品清单", path: "/exhibit" }, { label: "物流进场", path: "/logistics" }, { label: "施工节点", path: "/node" }, { label: "安全检查", path: "/safety" }, { label: "证件发放", path: "/badge" }, { label: "加班申请", path: "/overtime" }, { label: "变更单", path: "/change" }, { label: "图纸会审", path: "/review" }, { label: "验收单", path: "/accept" }, { label: "撤展单", path: "/dismantle" }, { label: "押金结算", path: "/deposit" }, { label: "搭建日志", path: "/buildlog" }, { label: "应急联络", path: "/contact" }, { label: "通知公告", path: "/notice" }]

export default function App() {

  return (
    <div className="app-shell">
      <aside className="app-side">
        <h1 className="app-title">展会搭建协同台</h1>
        <nav className="nav-list">
          {navItems.map((item) => (
            <NavLink end key={item.path} to={item.path} className="nav-item">
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main className="app-main">
        <header className="app-head">
          <span className="head-desc">主办方、搭建商与展馆围绕展位搭建推进图纸会审、进场施工与验收撤展，每一步都要留下可核对的记录。</span>
        </header>
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/:moduleKey" element={<WorkbenchRoute />} />
        </Routes>
      </main>
    </div>
  )
}
