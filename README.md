# Local Project Hub

本地 Web 项目的统一启动、停止、状态检查与日志查看控制台。

## 运行

首次运行 `start.sh` 会创建 `.venv` 并安装依赖：

```bash
./start.sh
```

控制台默认地址：

```text
http://127.0.0.1:9000
```

停止 Hub：

```bash
./stop.sh
```

`stop.sh` 只关闭 Hub 本身，由 Hub 管理的项目进程会保持运行。可在页面使用“一键全部停止”关闭受控项目。

## 配置

环境变量：

```bash
HUB_HOST=127.0.0.1
HUB_PORT=9000
PROJECT_HUB_DB=/absolute/path/to/hub.db
PROJECT_HUB_LOGS=/absolute/path/to/logs
HUB_NO_BROWSER=1
```

运行数据默认保存在 `runtime/`：

```text
runtime/
├── hub.db
├── logs/
│   ├── hub_manager.out
│   └── project_<id>.log
└── run/
    └── hub_manager.pid
```

旧版根目录 `hub_data.db` 会在首次启动时复制到 `runtime/hub.db`。

## 结构

- `hub_manager.py`：命令行入口和 Uvicorn 启动。
- `hub/api/`：FastAPI 路由。
- `hub/data/`：SQLite 连接和项目数据访问。
- `hub/services/`：项目业务、进程树和日志管理。
- `hub/main.py`：应用组装与生命周期。
- `static/`：原生 HTML、CSS 和 ES Modules。
- `tests/`：API、服务与真实进程启停测试。

前端继续使用 Tailwind CSS CDN 和 Lucide CDN，不需要 Node.js 构建。

## 测试

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements-dev.txt
./.venv/bin/python -m pytest
```
