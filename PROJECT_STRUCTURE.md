# Cloud Nano Browser 项目结构

```
cloud_nano_browser/
├── README.md                          # 项目说明文档
│
├── backend/                           # 后端服务
│   ├── main.py                        # FastAPI 主应用入口
│   ├── config.py                      # 配置管理
│   ├── models.py                      # Pydantic 数据模型
│   ├── browser_manager.py             # 浏览器管理器 (Playwright)
│   ├── agents.py                      # AI 代理系统
│   ├── services.py                    # AI 服务 (Gemini/OpenRouter)
│   ├── requirements.txt               # Python 依赖
│   └── .env.example                   # 环境变量模板
│
├── frontend/                          # 前端应用
│   ├── package.json                   # npm 项目配置
│   ├── vite.config.js                 # Vite 构建配置
│   ├── index.html                     # HTML 入口
│   └── public/
│       └── browser-icon.svg           # 浏览器图标
│   └── src/
│       ├── main.jsx                   # React 入口
│       ├── App.jsx                    # 主应用组件
│       ├── services/
│       │   └── api.js                 # API 服务
│       └── styles/
│           └── App.css                # 样式文件
│
└── browser_data/                      # 浏览器数据目录 (运行时生成)
```

## 快速启动指南

### 1. 环境准备

确保已安装以下软件:
- Python 3.9+
- Node.js 18+
- Git

### 2. 安装后端依赖

```bash
cd cloud_nano_browser/backend

# 创建虚拟环境 (推荐)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或: venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 安装 Playwright 浏览器
npx playwright install chromium
```

### 3. 配置环境变量

```bash
cd cloud_nano_browser/backend

# 复制环境变量模板
cp .env.example .env

# 编辑配置
nano .env

# 至少需要设置以下一个 API Key:
# GEMINI_API_KEY=your_gemini_api_key
# 或
# OPENROUTER_API_KEY=your_openrouter_api_key
```

### 4. 安装前端依赖

```bash
cd cloud_nano_browser/frontend
npm install
```

### 5. 启动服务

终端 1 - 启动后端:
```bash
cd cloud_nano_browser/backend
source venv/bin/activate  # 激活虚拟环境
python main.py
```

终端 2 - 启动前端:
```bash
cd cloud_nano_browser/frontend
npm run dev
```

### 6. 访问应用

- 前端界面: http://localhost:5173
- API 文档: http://localhost:8000/docs

## 功能演示

### 基本操作

1. 点击 "🚀 创建新会话" 按钮
2. 在 URL 输入框中输入目标网站 (如: github.com)
3. 点击 "前往" 按钮导航
4. 使用快捷操作按钮进行截图、刷新等操作

### AI 任务执行

在 "AI 任务执行" 区域输入自然语言指令:

示例指令:
- "搜索 GitHub 上的热门 Python 项目"
- "找到页面上的登录按钮并点击"
- "获取页面上所有文章的标题"
- "滚动页面到底部"

### API 调用示例

```bash
# 创建会话
curl -X POST http://localhost:8000/api/sessions \
  -H "Content-Type: application/json" \
  -d '{"initial_url": "https://example.com"}'

# 执行任务
curl -X POST http://localhost:8000/api/sessions/{session_id}/execute \
  -H "Content-Type: application/json" \
  -d '{"instruction": "获取页面标题", "max_steps": 5}'

# 获取截图
curl http://localhost:8000/api/sessions/{session_id}/screenshot \
  --output screenshot.png
```

## 技术特点

### 后端架构

- **FastAPI**: 高性能异步 Web 框架
- **Playwright**: 浏览器自动化控制
- **WebSocket**: 实时通信支持
- **AI 集成**: Gemini 和 OpenRouter API 支持

### 前端特点

- **React 18**: 现代 UI 框架
- **Vite**: 快速构建工具
- **Axios**: HTTP 客户端
- **响应式设计**: 适配不同屏幕尺寸

### AI 代理系统

- **Planner**: 任务规划代理，将自然语言分解为步骤
- **Navigator**: 导航执行代理，生成具体浏览器操作
- **Validator**: 结果验证代理，确认操作成功

## 常见问题

### Q: 浏览器无法启动?
A: 确保已安装 Playwright 和 Chromium:
```bash
npx playwright install chromium
```

### Q: AI 任务执行失败?
A: 检查 API Key 配置是否正确:
```bash
# 在 backend/.env 中设置
GEMINI_API_KEY=your_key
```

### Q: 如何查看详细日志?
A: 修改日志级别:
```bash
# 在 backend/.env 中设置
LOG_LEVEL=DEBUG
```

### Q: 支持多标签页吗?
A: 当前版本支持单标签页操作，后续版本会增加多标签支持。

## 扩展开发

### 添加新的浏览器操作

1. 在 `backend/models.py` 中添加 `BrowserActionType`
2. 在 `backend/browser_manager.py` 中实现操作方法
3. 在 `backend/agents.py` 中注册到代理系统

### 自定义 AI 提示词

修改 `backend/agents.py` 中的提示词模板:
```python
PLANNER_PROMPT = """你是一个任务规划专家..."""
```

### 添加新的前端组件

1. 在 `frontend/src/components/` 创建组件
2. 在 `frontend/src/services/api.js` 添加 API 调用
3. 在 `frontend/src/App.jsx` 中使用组件

## 许可证

MIT License
