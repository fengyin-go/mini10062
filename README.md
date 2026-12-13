# 展会搭建协同台

主办方、搭建商与展馆围绕展位搭建推进图纸会审、进场施工与验收撤展，每一步都要留下可核对的记录。

界面使用 React + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 React + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8010/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5183/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8010`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 展会登记 | `expo` | 展会 | 展会编号、展会名称、展馆名称 |
| 展位分配 | `booth` | 展位 | 展位编号、展会编号、展商名称 |
| 搭建商 | `contractor` | 搭建商 | 搭建商编号、单位名称、资质等级 |
| 图纸版本 | `drawing` | 图纸 | 图纸编号、展位编号、版本号 |
| 进场单 | `entry` | 进场单 | 进场单号、展位编号、施工人员 |
| 电路布线 | `wiring` | 布线单 | 布线单号、展位编号、回路编号 |
| 展品清单 | `exhibit` | 展品 | 展品编号、展位编号、展品名称 |
| 物流进场 | `logistics` | 物流单 | 物流单号、展位编号、承运单位 |
| 施工节点 | `node` | 施工节点 | 节点编号、展位编号、节点名称 |
| 安全检查 | `safety` | 安全检查 | 检查单号、展位编号、检查项 |
| 证件发放 | `badge` | 证件 | 证件编号、展会编号、持证人 |
| 加班申请 | `overtime` | 加班单 | 加班单号、展位编号、加班时段 |
| 变更单 | `change` | 变更单 | 变更单号、展位编号、变更内容 |
| 图纸会审 | `review` | 会审单 | 会审单号、图纸编号、会审人 |
| 验收单 | `accept` | 验收单 | 验收单号、展位编号、验收项目 |
| 撤展单 | `dismantle` | 撤展单 | 撤展单号、展位编号、撤展时间 |
| 押金结算 | `deposit` | 押金单 | 押金单号、展位编号、押金金额 |
| 搭建日志 | `buildlog` | 搭建日志 | 日志编号、展位编号、记录人 |
| 应急联络 | `contact` | 联络人 | 联络编号、展会编号、联络人 |
| 通知公告 | `notice` | 通知 | 通知编号、展会编号、通知标题 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
