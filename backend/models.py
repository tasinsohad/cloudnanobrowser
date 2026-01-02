"""
数据模型定义
Pydantic models for Cloud Nano Browser API
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Union
from datetime import datetime
from enum import Enum
import uuid


class TaskStatus(str, Enum):
    """任务执行状态"""
    PENDING = "pending"
    PLANNING = "planning"
    EXECUTING = "executing"
    VALIDATING = "validating"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PAUSED = "paused"


class AgentRole(str, Enum):
    """代理角色"""
    SYSTEM = "system"
    PLANNER = "planner"
    NAVIGATOR = "navigator"
    VALIDATOR = "validator"
    USER = "user"


class BrowserActionType(str, Enum):
    """浏览器操作类型"""
    NAVIGATE = "navigate"
    CLICK = "click"
    FILL = "fill"
    TYPE = "type"
    HOVER = "hover"
    SCROLL = "scroll"
    DRAG = "drag"
    KEYBOARD = "keyboard"
    WAIT = "wait"
    GET_TEXT = "get_text"
    GET_HTML = "get_html"
    GET_SCREENSHOT = "get_screenshot"
    GET_DOM_TREE = "get_dom_tree"
    EXECUTE_JS = "execute_js"
    CLOSE_POPUP = "close_popup"
    ACCEPT_ALERT = "accept_alert"
    DISMISS_ALERT = "dismiss_alert"
    SWITCH_FRAME = "switch_frame"
    SWITCH_TAB = "switch_tab"


# ============ 请求模型 ============

class BrowserConfig(BaseModel):
    """浏览器配置"""
    headless: bool = True
    viewport_width: int = 1280
    viewport_height: int = 720
    user_agent: Optional[str] = None
    java_script_enabled: bool = True
    cookies: Optional[List[Dict[str, str]]] = None
    storage_state: Optional[Dict[str, Any]] = None


class SessionCreateRequest(BaseModel):
    """创建会话请求"""
    browser_config: Optional[BrowserConfig] = None
    initial_url: Optional[str] = None


class NavigateRequest(BaseModel):
    """导航请求"""
    url: str = Field(..., description="目标URL")
    wait_until: str = "load"
    timeout: int = 30000


class ExecuteTaskRequest(BaseModel):
    """执行任务请求"""
    instruction: str = Field(..., description="自然语言指令")
    max_steps: int = Field(default=20, ge=1, le=100, description="最大执行步骤数")
    timeout: Optional[int] = None
    save_screenshots: bool = True
    extract_content: bool = True


class BrowserAction(BaseModel):
    """浏览器操作"""
    action_type: BrowserActionType
    selector: Optional[str] = None
    value: Optional[str] = None
    text: Optional[str] = None
    timeout: Optional[int] = None
    wait_after: Optional[int] = None
    optional: bool = False


class TaskStep(BaseModel):
    """任务步骤"""
    step_id: str
    description: str
    action: BrowserAction
    expected_result: Optional[str] = None
    status: TaskStatus = TaskStatus.PENDING
    thought: Optional[str] = None
    result: Optional[str] = None
    screenshot: Optional[str] = None
    timestamp: Optional[datetime] = None


# ============ 响应模型 ============

class SessionResponse(BaseModel):
    """会话响应"""
    session_id: str
    status: str
    created_at: datetime
    browser_config: Optional[Dict[str, Any]] = None
    current_url: Optional[str] = None
    title: Optional[str] = None


class SessionDetailResponse(SessionResponse):
    """会话详情响应"""
    page_content: Optional[str] = None
    dom_tree: Optional[Dict[str, Any]] = None
    task_history: List[Dict[str, Any]] = []


class ActionResponse(BaseModel):
    """操作响应"""
    success: bool
    action_type: str
    result: Optional[str] = None
    screenshot: Optional[str] = None
    current_url: Optional[str] = None
    title: Optional[str] = None
    error: Optional[str] = None


class TaskResponse(BaseModel):
    """任务执行响应"""
    task_id: str
    session_id: str
    instruction: str
    status: TaskStatus
    steps: List[TaskStep]
    current_step: int
    final_result: Optional[str] = None
    screenshots: List[str] = []
    total_steps: int
    started_at: datetime
    completed_at: Optional[datetime] = None
    error: Optional[str] = None


class ScreenshotResponse(BaseModel):
    """截图响应"""
    session_id: str
    screenshot: str  # Base64 编码
    format: str = "png"
    timestamp: datetime


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    version: str
    browser_available: bool
    timestamp: datetime


# ============ 消息模型 ============

class AgentMessage(BaseModel):
    """代理消息"""
    role: AgentRole
    content: str
    timestamp: datetime = Field(default_factory=datetime.now)
    metadata: Optional[Dict[str, Any]] = None


class ThoughtLog(BaseModel):
    """思考日志"""
    step: int
    agent: AgentRole
    thought: str
    action: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)


# ============ WebSocket 消息 ============

class WSMessage(BaseModel):
    """WebSocket 消息"""
    type: str
    data: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.now)


class WSTaskUpdate(WSMessage):
    """任务更新消息"""
    type: str = "task_update"
    session_id: str
    task_status: TaskStatus
    current_step: int
    total_steps: int
    message: str
    thought: Optional[str] = None


class WSBrowserState(WSMessage):
    """浏览器状态消息"""
    type: str = "browser_state"
    session_id: str
    url: Optional[str]
    title: Optional[str]
    screenshot: Optional[str]


class WSLogMessage(WSMessage):
    """日志消息"""
    type: str = "log"
    level: str  # info, warning, error, debug
    message: str
    agent: Optional[str] = None


# ============ 错误模型 ============

class ErrorDetail(BaseModel):
    """错误详情"""
    code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=datetime.now)


class APIError(BaseModel):
    """API 错误"""
    error: ErrorDetail
    request_id: Optional[str] = None


# ============ 工具函数 ============

def generate_session_id() -> str:
    """生成会话 ID"""
    return f"session_{uuid.uuid4().hex[:16]}"


def generate_task_id() -> str:
    """生成任务 ID"""
    return f"task_{uuid.uuid4().hex[:12]}"
