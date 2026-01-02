"""
配置文件
Configuration file for Cloud Nano Browser
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """应用配置类"""
    
    # 应用基本信息
    app_name: str = "Cloud Nano Browser"
    app_version: str = "1.0.0"
    debug: bool = False
    
    # 服务器配置
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: list = ["http://localhost:5173", "http://localhost:3000"]
    
    # 浏览器配置
    chromium_path: Optional[str] = None
    playwright_browsers_path: Optional[str] = None
    browser_headless: bool = True
    browser_viewport_width: int = 1280
    browser_viewport_height: int = 720
    browser_user_data_dir: str = "./browser_data"
    
    # Chrome 远程调试配置
    chrome_debugging_port: int = 9222
    chrome_debugging_host: str = "127.0.0.1"
    
    # AI 模型配置
    # 可用模型: gemini-2.0-flash-exp, gemini-1.5-pro
    # OpenRouter 格式: openrouter/google/gemini-2.0-flash-exp
    agent_model: str = "gemini-2.0-flash-exp"
    gemini_api_key: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    
    # AI 响应配置
    max_tokens: int = 8192
    temperature: float = 0.1
    max_execution_steps: int = 20
    timeout_per_step: int = 30
    
    # 任务配置
    default_task_timeout: int = 300  # 5分钟
    max_concurrent_sessions: int = 5
    
    # 日志配置
    log_level: str = "INFO"
    log_file: Optional[str] = None
    
    # 安全配置
    allowed_hosts: list = ["*"]
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# 全局配置实例
settings = Settings()


# 常量定义
class Constants:
    """应用常量"""
    
    # 浏览器用户代理
    DEFAULT_USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
    
    # 页面加载超时
    PAGE_LOAD_TIMEOUT = 30000  # 30秒
    
    # 操作超时
    ACTION_TIMEOUT = 10000  # 10秒
    
    # 重试配置
    MAX_RETRIES = 3
    RETRY_DELAY = 1  # 秒
    
    # WebSocket 心跳间隔
    WS_HEARTBEAT_INTERVAL = 30  # 秒
    
    # 截图质量
    SCREENSHOT_QUALITY = 80
    
    # DOM 树最大深度
    DOM_TREE_MAX_DEPTH = 5
    
    # 交互元素选择器优先级
    SELECTOR_PRIORITY = [
        "data-testid",
        "data-test-id",
        "id",
        "name",
        "aria-label",
        "placeholder",
        "type",
        "class",
    ]
    
    # 常见可交互元素类型
    INTERACTIVE_ELEMENTS = [
        "a", "button", "input", "select", "textarea",
        "checkbox", "radio", "file", "submit", "reset"
    ]
    
    # 等待策略
    WAIT_STRATEGIES = {
        "none": 0,
        "load": "load",
        "domcontentloaded": "domcontentloaded",
        "networkidle": "networkidle",
        "commit": "commit"
    }
    
    # 滚动方向
    SCROLL_DIRECTIONS = ["up", "down", "left", "right", "top", "bottom"]


# 路径配置
PROJECT_ROOT = Path(__file__).parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
BROWSER_DATA_DIR = PROJECT_ROOT / "browser_data"
LOGS_DIR = PROJECT_ROOT / "logs"

# 确保必要目录存在
BROWSER_DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)
