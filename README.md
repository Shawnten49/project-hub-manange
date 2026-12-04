# Project Hub Manage

Project Hub Manage 是一个面向本地开发者的 Web 项目统一管理控制台。它把分散在多个目录中的 FastAPI、Flask、Streamlit 等本地服务集中到一个页面中，提供启动、停止、状态检测、日志查看和快捷访问。

项目默认只监听 `127.0.0.1`，配置、运行数据和日志均保存在本机。

## 主要技术栈

- Python 3.9+
- FastAPI + Uvicorn
- 原生 `sqlite3`
- `psutil`
- Tailwind CSS CDN + Lucide CDN
- 原生 JavaScript ES Modules

前端不需要 Node.js 构建工具。

## 核心功能

- 在网页中添加、编辑和删除本地项目配置。
- 在指定工作目录中执行项目启动命令。
- 保存项目 PID，并通过 PID 与端口监听状态双重判断运行状态。
- 使用 `psutil` 终止完整进程树，降低 Uvicorn、Flask reload 等子进程残留风险。
- 自动识别外部关闭、失效 PID 和端口被其他程序占用的情况。
- 在卡片中打开运行中的项目页面。
- 在右侧终端风格抽屉中查看最新日志，支持刷新和清空。
- 一键停止所有由 Hub 记录的受控项目。
- 支持项目随控制台启动自动拉起。
- 对端口冲突提供受限的强制关闭流程：执行前检查监听 PID、进程工作目录和一次性确认令牌。
- 前端通过局部 DOM 更新同步运行状态，避免定时轮询导致卡片闪烁和布局跳动。

## 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/Shawnten49/project-hub-manange.git
cd project-hub-manange
```

### 2. 使用启动脚本

macOS 或 Linux：

```bash
./start.sh
```

首次运行会自动创建项目内的 `.venv` 并安装 `requirements.txt` 中的依赖。

控制台默认地址：

```text
http://127.0.0.1:9000
```

停止 Hub：

```bash
./stop.sh
```

`stop.sh` 只关闭 Hub 本身。由 Hub 启动的项目进程会继续运行；如需关闭所有受控项目，请使用页面中的“一键全部停止”或调用对应 API。

### 3. 手动安装

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python hub_manager.py
```

Windows PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python hub_manager.py
```

`start.sh` 和 `stop.sh` 使用 Bash，核心 Python 服务本身兼容 Windows、macOS 和 Linux。

## 添加项目

打开控制台后点击“添加项目”，填写以下信息：

- 项目名称和中文名称
- 项目绝对工作目录
- 启动命令
- 运行端口
- 访问地址
- GitHub 地址（可选）
- 是否随 Hub 自动启动

启动命令会以项目工作目录作为 `cwd` 执行。

示例：

Uvicorn：

```text
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Flask：

```text
.venv/bin/flask --app app run --host 127.0.0.1 --port 8000
```

Streamlit：

```text
.venv/bin/streamlit run app.py --server.port 8501
```

### 启动命令注意事项

Hub 需要直接管理项目的主进程，因此启动命令应尽量保持前台运行。

如果项目的 `start.sh` 使用 `nohup ... &`、双 fork 或系统守护进程方式启动后立即退出，Hub 可能拿到已经退出的启动脚本 PID。此时建议为项目增加前台模式，例如：

```bash
MY_PROJECT_FOREGROUND=1 ./start.sh
```

并让脚本最终通过 `exec` 在前台运行真正的服务进程。

## 运行数据

默认运行目录：

```text
runtime/
├── hub.db
├── logs/
│   ├── hub_manager.out
│   └── project_<id>.log
└── run/
    └── hub_manager.pid
```

- `runtime/hub.db`：项目配置与运行 PID。
- `runtime/logs/hub_manager.out`：Hub 后台启动日志。
- `runtime/logs/project_<id>.log`：各项目 stdout/stderr。
- `runtime/run/hub_manager.pid`：`start.sh` 启动的 Hub PID。

旧版根目录 `hub_data.db` 会在首次启动时迁移到 `runtime/hub.db`。旧日志目录中的 `project_*.log` 也会兼容迁移。

运行目录、数据库和日志默认已加入 `.gitignore`。

## 命令行参数

直接运行 `hub_manager.py` 时支持：

```bash
python hub_manager.py --host 127.0.0.1 --port 9000
```

| 参数 | 说明 |
| --- | --- |
| `--host` | Hub 监听地址，默认 `127.0.0.1` |
| `--port` | Hub 端口，默认 `9000` |
| `--db` | SQLite 数据库路径 |
| `--logs-dir` | 项目日志目录 |
| `--no-browser` | 启动后不自动打开浏览器 |

## 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `HUB_HOST` | `127.0.0.1` | Hub 监听地址 |
| `HUB_PORT` | `9000` | Hub 端口 |
| `PROJECT_HUB_DB` | `runtime/hub.db` | SQLite 数据库位置 |
| `PROJECT_HUB_LOGS` | `runtime/logs` | 项目日志目录 |
| `HUB_NO_BROWSER` | `0` | 设为 `1` 时不自动打开浏览器 |
| `HUB_START_TIMEOUT` | `30` | `start.sh` 等待健康检查的秒数 |
| `HUB_PYTHON` | 未设置 | 指定运行 Hub 的 Python 解释器 |

示例：

```bash
HUB_PORT=9100 HUB_NO_BROWSER=1 ./start.sh
```

## API

默认 API 文档：

```text
http://127.0.0.1:9000/api/docs
```

健康检查：

```bash
curl http://127.0.0.1:9000/api/health
```

查看项目：

```bash
curl http://127.0.0.1:9000/api/projects
```

创建项目：

```bash
curl -X POST http://127.0.0.1:9000/api/projects \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Demo",
    "name_zh": "演示项目",
    "description": "本地 FastAPI 项目",
    "work_dir": "/absolute/path/to/demo",
    "start_cmd": ".venv/bin/python -m uvicorn main:app --port 8000",
    "port": 8000,
    "url": "http://127.0.0.1:8000",
    "github_url": "",
    "auto_start": false
  }'
```

常用接口：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/projects` | 获取项目及实时状态 |
| `POST` | `/api/projects` | 创建项目 |
| `PUT` | `/api/projects/{id}` | 更新项目 |
| `DELETE` | `/api/projects/{id}` | 删除项目 |
| `POST` | `/api/projects/{id}/start` | 启动项目 |
| `POST` | `/api/projects/{id}/stop` | 停止项目进程树 |
| `POST` | `/api/projects/stop-all` | 停止全部受控项目 |
| `GET` | `/api/projects/{id}/logs` | 获取最新日志 |
| `DELETE` | `/api/projects/{id}/logs` | 清空项目日志 |
| `POST` | `/api/projects/{id}/force-stop/preview` | 预览端口监听进程 |
| `POST` | `/api/projects/{id}/force-stop` | 执行已验证的强制关闭 |

日志接口默认返回最新 100 行，可通过 `lines` 参数调整，最大 5000：

```bash
curl "http://127.0.0.1:9000/api/projects/1/logs?lines=200"
```

## 强制关闭

端口显示“端口冲突”时，页面会提供“强制关闭”入口。该操作不是直接执行 `kill -9`：

1. 查找当前监听的 PID。
2. 检查进程工作目录是否属于项目目录。
3. 展示进程命令、PID 和工作目录供确认。
4. 生成 60 秒有效、只能使用一次的操作令牌。
5. 执行前再次校验 PID 和进程创建时间，防止 PID 复用。
6. 终止已验证进程及其子进程。
7. 检查端口是否真正释放。

如果端口属于其他项目或无法确认进程归属，Hub 会拒绝执行强制关闭。

## 项目结构

```text
.
├── hub_manager.py
├── hub/
│   ├── api/              # FastAPI 路由
│   ├── core/             # 配置与错误
│   ├── data/             # SQLite 与仓储
│   ├── services/         # 项目、进程与日志服务
│   ├── domain.py
│   ├── launcher.py
│   ├── main.py
│   └── schemas.py
├── static/
│   ├── css/
│   ├── js/
│   └── index.html
├── tests/
├── start.sh
├── stop.sh
├── requirements.txt
└── requirements-dev.txt
```

## 开发与测试

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest
```

测试覆盖项目 API、自动启动、旧数据迁移、进程树停止、强制关闭和错误归属拒绝。

## 安全说明

- 默认仅监听 `127.0.0.1`，不需要额外登录认证。
- 如果改为 `0.0.0.0` 暴露到局域网或公网，应在反向代理或网络层增加访问控制。
- 启动命令由本机 shell 执行，只应添加可信项目和命令。
- 强制关闭只对能确认属于当前项目的监听进程开放。
- 不要把 `.env`、密钥、数据库、日志或虚拟环境提交到版本库。
- 页面样式和图标通过 Tailwind CSS 与 Lucide CDN 加载，首次打开页面需要网络连接。

## 贡献

欢迎提交 Issue 和 Pull Request。

提交前建议：

1. 保持现有模块分层，不在 API 路由中直接写 SQL 或进程控制逻辑。
2. 为行为变更补充或更新测试。
3. 运行 `python -m pytest`，确保全部测试通过。
4. 不提交运行数据、日志、密钥或本地环境配置。

## 开源协议

本项目采用 [MIT License](https://opensource.org/license/mit) 开源协议。
