"""
Cloud Nano Browser 主应用
FastAPI Web Application for Cloud-based Browser Automation
"""
import asyncio
import json
import base64
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Dict, Any, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import io
import numpy as np
from PIL import Image

from config import settings
from models import (
    BrowserConfig, SessionCreateRequest, NavigateRequest, ExecuteTaskRequest,
    SessionResponse, SessionDetailResponse, ActionResponse, TaskResponse,
    ScreenshotResponse, HealthResponse, TaskStatus, WSMessage,
    generate_session_id, generate_task_id
)
from browser_manager import BrowserManager
from agents import SystemAgent


# 全局状态
sessions: Dict[str, BrowserManager] = {}
task_history: Dict[str, TaskResponse] = {}
ws_connections: Dict[str, WebSocket] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Cloud Nano Browser 启动")
    print(f"版本: {settings.app_version}")
    print(f"调试模式: {settings.debug}")
    print(f"AI 模型: {settings.agent_model}")
    
    yield
    
    # 清理所有会话
    for session_id, browser in list(sessions.items()):
        await browser.cleanup()
    sessions.clear()
    print("所有浏览器会话已清理")


# 创建 FastAPI 应用
app = FastAPI(
    title="Cloud Nano Browser API",
    description="云端浏览器自动化平台 - 通过 API 控制浏览器执行自动化任务",
    version=settings.app_version,
    lifespan=lifespan
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============ 根路径和健康检查 ============

@app.get("/", tags=["根路径"])
async def root():
    """根路径"""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/health"
    }


@app.get("/api/health", response_model=HealthResponse, tags=["健康检查"])
async def health_check():
    """健康检查"""
    browser_available = True
    
    # 尝试检测浏览器可用性
    try:
        from browser_manager import BrowserManager
        manager = BrowserManager("health-check")
        # 不实际启动，只是检查依赖
    except Exception:
        browser_available = False
    
    return HealthResponse(
        status="healthy" if browser_available else "degraded",
        version=settings.app_version,
        browser_available=browser_available,
        timestamp=datetime.now()
    )


# ============ 会话管理 API ============

@app.post("/api/sessions", response_model=SessionResponse, tags=["会话管理"])
async def create_session(request: SessionCreateRequest = None):
    """
    创建新的浏览器会话
    
    Args:
        request: 会话创建请求，包含浏览器配置
        
    Returns:
        会话信息
    """
    session_id = generate_session_id()
    config = request.browser_config if request else BrowserConfig()
    
    browser = BrowserManager(session_id, config)
    
    try:
        result = await browser.start()
        
        # 如果有初始 URL，导航到该 URL
        if request and request.initial_url:
            await browser.navigate(request.initial_url)
        
        sessions[session_id] = browser
        
        return SessionResponse(
            session_id=session_id,
            status="started",
            created_at=datetime.now(),
            browser_config=config.model_dump() if config else None,
            current_url=result.get("url"),
            title=result.get("title")
        )
        
    except Exception as e:
        await browser.cleanup()
        raise HTTPException(status_code=500, detail=f"创建会话失败: {str(e)}")


@app.get("/api/sessions/{session_id}", response_model=SessionDetailResponse, tags=["会话管理"])
async def get_session(session_id: str):
    """
    获取会话详情
    
    Args:
        session_id: 会话 ID
        
    Returns:
        会话详细信息
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    browser = sessions[session_id]
    state = await browser.get_state()
    
    # 获取页面内容
    page_content = await browser._get_text()
    dom_tree = await browser._get_dom_tree()
    
    return SessionDetailResponse(
        session_id=session_id,
        status=state.get("status", "running"),
        created_at=datetime.now(),
        current_url=state.get("url"),
        title=state.get("title"),
        page_content=page_content.get("text", ""),
        dom_tree=dom_tree.get("dom_tree"),
        task_history=[]
    )


@app.get("/api/sessions/{session_id}/screenshot", tags=["会话管理"])
async def get_screenshot(session_id: str):
    """
    获取会话截图
    
    Args:
        session_id: 会话 ID
        
    Returns:
        PNG 图片
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    browser = sessions[session_id]
    result = await browser._screenshot()
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "截图失败"))
    
    # 解码 base64 图片
    image_data = base64.b64decode(result["screenshot"])
    
    return StreamingResponse(
        io.BytesIO(image_data),
        media_type="image/png"
    )


@app.delete("/api/sessions/{session_id}", tags=["会话管理"])
async def close_session(session_id: str):
    """
    关闭浏览器会话
    
    Args:
        session_id: 会话 ID
        
    Returns:
        关闭结果
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    browser = sessions[session_id]
    await browser.cleanup()
    del sessions[session_id]
    
    return {"status": "closed", "session_id": session_id}


@app.post("/api/sessions/{session_id}/navigate", response_model=ActionResponse, tags=["浏览器操作"])
async def navigate(session_id: str, request: NavigateRequest):
    """
    导航到指定 URL
    
    Args:
        session_id: 会话 ID
        request: 导航请求
        
    Returns:
        导航结果
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    browser = sessions[session_id]
    result = await browser.navigate(
        url=request.url,
        wait_until=request.wait_until,
        timeout=request.timeout
    )
    
    return ActionResponse(
        success=result.get("success", False),
        action_type="navigate",
        result=result.get("url"),
        current_url=result.get("url"),
        title=result.get("title"),
        error=result.get("error")
    )


@app.post("/api/sessions/{session_id}/execute", response_model=TaskResponse, tags=["任务执行"])
async def execute_task(
    session_id: str, 
    request: ExecuteTaskRequest,
    background_tasks: BackgroundTasks
):
    """
    执行自动化任务
    
    Args:
        session_id: 会话 ID
        request: 任务请求
        
    Returns:
        任务执行结果
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    browser = sessions[session_id]
    system_agent = SystemAgent()
    
    # 创建进度回调
    async def progress_callback(data: Dict):
        # 发送 WebSocket 消息
        if session_id in ws_connections:
            try:
                await ws_connections[session_id].send_json(data)
            except Exception:
                pass
    
    # 执行任务
    result = await system_agent.execute_task(
        instruction=request.instruction,
        browser=browser,
        max_steps=request.max_steps,
        progress_callback=progress_callback
    )
    
    # 保存任务历史
    task_history[result.task_id] = result
    
    return result


@app.post("/api/sessions/{session_id}/action", response_model=ActionResponse, tags=["浏览器操作"])
async def execute_action(session_id: str, action_data: Dict[str, Any]):
    """
    执行单个浏览器操作
    
    Args:
        session_id: 会话 ID
        action_data: 操作数据
        
    Returns:
        操作结果
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    from models import BrowserAction, BrowserActionType
    
    browser = sessions[session_id]
    
    try:
        action = BrowserAction(
            action_type=BrowserActionType(action_data.get("action_type", "click")),
            selector=action_data.get("selector"),
            value=action_data.get("value"),
            text=action_data.get("text"),
            timeout=action_data.get("timeout")
        )
        
        result = await browser.execute_action(action)
        
        return ActionResponse(
            success=result.get("success", False),
            action_type=action.action_type.value,
            result=result.get("result"),
            screenshot=result.get("screenshot"),
            current_url=result.get("url"),
            title=result.get("title"),
            error=result.get("error")
        )
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"操作失败: {str(e)}")


@app.get("/api/sessions/{session_id}/state", tags=["浏览器状态"])
async def get_browser_state(session_id: str):
    """
    获取浏览器当前状态
    
    Args:
        session_id: 会话 ID
        
    Returns:
        浏览器状态
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    browser = sessions[session_id]
    return await browser.get_state()


@app.get("/api/sessions/{session_id}/dom", tags=["DOM 操作"])
async def get_dom_tree(session_id: str):
    """
    获取页面 DOM 树
    
    Args:
        session_id: 会话 ID
        
    Returns:
        DOM 树结构
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    browser = sessions[session_id]
    return await browser._get_dom_tree()


@app.get("/api/sessions/{session_id}/text", tags=["内容提取"])
async def get_page_text(session_id: str, selector: Optional[str] = None):
    """
    获取页面文本内容
    
    Args:
        session_id: 会话 ID
        selector: 可选的元素选择器
        
    Returns:
        文本内容
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    browser = sessions[session_id]
    
    if selector:
        result = await browser._get_text(selector)
    else:
        result = await browser._get_text()
    
    return result


# ============ 任务历史 API ============

@app.get("/api/tasks", tags=["任务管理"])
async def list_tasks(limit: int = 20):
    """
    列出所有任务
    
    Args:
        limit: 返回数量限制
        
    Returns:
        任务列表
    """
    tasks = list(task_history.values())[-limit:]
    return {"tasks": [t.model_dump() for t in tasks]}


@app.get("/api/tasks/{task_id}", tags=["任务管理"])
async def get_task(task_id: str):
    """
    获取任务详情
    
    Args:
        task_id: 任务 ID
        
    Returns:
        任务详情
    """
    if task_id not in task_history:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    return task_history[task_id].model_dump()


# ============ WebSocket 实时通信 ============

@app.websocket("/ws/sessions/{session_id}")
async def websocket_session(websocket: WebSocket, session_id: str):
    """
    WebSocket 连接用于实时通信
    
    Args:
        websocket: WebSocket 连接
        session_id: 会话 ID
    """
    if session_id not in sessions:
        await websocket.close(code=4004, reason="Session not found")
        return
    
    await websocket.accept()
    ws_connections[session_id] = websocket
    
    try:
        # 发送初始状态
        browser = sessions[session_id]
        state = await browser.get_state()
        await websocket.send_json({
            "type": "connected",
            "session_id": session_id,
            "state": state
        })
        
        # 保持连接并处理消息
        while True:
            try:
                data = await websocket.receive_json()
                
                # 处理客户端消息
                if data.get("type") == "action":
                    # 执行浏览器操作
                    action_data = data.get("data", {})
                    from models import BrowserAction, BrowserActionType
                    
                    action = BrowserAction(
                        action_type=BrowserActionType(action_data.get("action_type", "click")),
                        selector=action_data.get("selector"),
                        value=action_data.get("value")
                    )
                    
                    result = await browser.execute_action(action)
                    await websocket.send_json({
                        "type": "action_result",
                        "data": result
                    })
                
                elif data.get("type") == "screenshot":
                    # 请求截图
                    screenshot_result = await browser._screenshot()
                    await websocket.send_json({
                        "type": "screenshot",
                        "data": screenshot_result
                    })
                
                elif data.get("type") == "navigate":
                    # 导航
                    url = data.get("url")
                    if url:
                        result = await browser.navigate(url)
                        await websocket.send_json({
                            "type": "navigated",
                            "data": result
                        })
                
                elif data.get("type") == "heartbeat":
                    # 心跳
                    await websocket.send_json({"type": "heartbeat_ack"})
                
            except WebSocketDisconnect:
                break
            except Exception as e:
                await websocket.send_json({
                    "type": "error",
                    "message": str(e)
                })
    
    except WebSocketDisconnect:
        pass
    finally:
        if session_id in ws_connections:
            del ws_connections[session_id]


# ============ 示例和测试端点 ============

@app.post("/api/demo/simple", tags=["演示"])
async def demo_simple_task(request: Dict[str, str]):
    """
    演示：执行简单任务
    
    Request Body:
    - instruction: 任务指令
    - url: 目标 URL (可选)
    """
    # 创建会话
    session_id = generate_session_id()
    browser = BrowserManager(session_id)
    
    try:
        await browser.start()
        sessions[session_id] = browser
        
        # 如果指定了 URL，先导航
        if "url" in request:
            await browser.navigate(request["url"])
        
        # 执行简单任务
        instruction = request.get("instruction", "获取页面截图")
        system_agent = SystemAgent()
        
        result = await system_agent.execute_task(
            instruction=instruction,
            browser=browser,
            max_steps=5
        )
        
        return {
            "success": result.status == TaskStatus.COMPLETED,
            "session_id": session_id,
            "task_id": result.task_id,
            "result": result.final_result,
            "screenshots_count": len(result.screenshots)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if session_id in sessions:
            await sessions[session_id].cleanup()
            del sessions[session_id]


@app.get("/api/info", tags=["信息"])
async def get_api_info():
    """
    获取 API 信息
    """
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "description": "云端浏览器自动化平台",
        "endpoints": {
            "sessions": {
                "create": "POST /api/sessions",
                "get": "GET /api/sessions/{session_id}",
                "delete": "DELETE /api/sessions/{session_id}"
            },
            "browser": {
                "navigate": "POST /api/sessions/{session_id}/navigate",
                "action": "POST /api/sessions/{session_id}/action",
                "state": "GET /api/sessions/{session_id}/state",
                "screenshot": "GET /api/sessions/{session_id}/screenshot",
                "dom": "GET /api/sessions/{session_id}/dom"
            },
            "tasks": {
                "execute": "POST /api/sessions/{session_id}/execute",
                "list": "GET /api/tasks",
                "get": "GET /api/tasks/{task_id}"
            },
            "websocket": {
                "connect": "ws://host/ws/sessions/{session_id}"
            }
        }
    }


# ============ 错误处理 ============

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc: HTTPException):
    """HTTP 错误处理"""
    return {
        "error": {
            "code": exc.status_code,
            "message": exc.detail,
            "timestamp": datetime.now().isoformat()
        }
    }


@app.exception_handler(Exception)
async def general_exception_handler(request, exc: Exception):
    """通用错误处理"""
    return {
        "error": {
            "code": 500,
            "message": str(exc),
            "timestamp": datetime.now().isoformat()
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug
    )
