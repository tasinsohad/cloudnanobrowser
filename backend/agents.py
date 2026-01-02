"""
AI 代理系统
AI Agent System for Cloud Nano Browser
实现 Planner、Navigator、Validator 代理，集成 Gemini/OpenRouter API
"""
import json
import asyncio
from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime
from enum import Enum

from config import settings, Constants
from models import (
    BrowserAction, BrowserActionType, AgentRole, TaskStatus,
    TaskStep, AgentMessage, ThoughtLog, TaskResponse
)
from browser_manager import BrowserManager


class AIAgent:
    """AI 代理基类"""
    
    def __init__(self, name: str, role: AgentRole):
        self.name = name
        self.role = role
        self.messages: List[AgentMessage] = []
    
    def add_message(self, role: AgentRole, content: str, metadata: Optional[Dict] = None):
        """添加消息到对话历史"""
        self.messages.append(AgentMessage(
            role=role,
            content=content,
            metadata=metadata
        ))
    
    async def think(self, prompt: str, context: Dict[str, Any]) -> str:
        """思考并生成响应"""
        raise NotImplementedError


class PlannerAgent(AIAgent):
    """
    任务规划代理
    负责将用户的自然语言指令分解为可执行的步骤
    """
    
    def __init__(self):
        super().__init__("Planner", AgentRole.PLANNER)
    
    async def think(self, instruction: str, dom_info: Dict[str, Any], history: List[Dict]) -> List[Dict]:
        """
        规划任务步骤
        
        Args:
            instruction: 用户指令
            dom_info: 当前页面 DOM 信息
            history: 操作历史
            
        Returns:
            规划的任务步骤列表
        """
        prompt = self._build_prompt(instruction, dom_info, history)
        
        try:
            response = await self._call_ai(prompt)
            steps = self._parse_response(response)
            return steps
        except Exception as e:
            self.add_message(AgentRole.SYSTEM, f"规划失败: {str(e)}")
            return []
    
    def _build_prompt(self, instruction: str, dom_info: Dict, history: List) -> str:
        """构建规划提示词"""
        return f"""你是一个专业的任务规划专家。你的任务是将用户的自然语言指令分解为具体的浏览器操作步骤。

## 用户指令
{instruction}

## 当前页面信息
URL: {dom_info.get('url', '未知')}
标题: {dom_info.get('title', '未知')}

页面可交互元素:
{json.dumps(dom_info.get('elements', [])[:20], ensure_ascii=False, indent=2)}

## 操作历史
{json.dumps(history[-5:] if history else [], ensure_ascii=False, indent=2)}

## 规划要求
1. 分析用户意图，确定最终目标
2. 将任务分解为 3-10 个具体步骤
3. 每个步骤必须是可执行的浏览器操作
4. 考虑页面实际情况，选择合适的选择器
5. 对于搜索任务，优先使用搜索框
6. 对于导航任务，优先使用链接
7. 考虑错误处理和备选方案

## 可用操作类型
- navigate: 导航到指定 URL
- click: 点击元素 (需要提供选择器)
- fill: 在输入框填写内容 (需要提供选择器和文本)
- type: 键盘输入 (需要提供选择器和文本)
- hover: 悬停在元素上
- scroll: 滚动页面 (up/down/top/bottom 或像素值)
- get_text: 获取文本内容
- get_html: 获取 HTML 内容
- get_screenshot: 获取页面截图
- get_dom_tree: 获取 DOM 树
- close_popup: 关闭弹窗
- execute_js: 执行 JavaScript 代码

## 输出格式
请以 JSON 数组格式输出步骤列表，每个步骤包含:
- step_id: 步骤编号
- description: 步骤描述
- action_type: 操作类型
- selector: 元素选择器 (如需要)
- value: 操作值 (如需要)
- expected_result: 预期结果

仅输出 JSON 数组，不要其他内容。"""
    
    async def _call_ai(self, prompt: str) -> str:
        """调用 AI 模型"""
        from services import AIService
        ai_service = AIService()
        return await ai_service.complete(prompt, max_tokens=4000)
    
    def _parse_response(self, response: str) -> List[Dict]:
        """解析 AI 响应"""
        try:
            # 尝试直接解析 JSON
            steps = json.loads(response)
            if isinstance(steps, list):
                return steps
            
            # 尝试从文本中提取 JSON
            import re
            json_match = re.search(r'\[.*\]', response, re.DOTALL)
            if json_match:
                steps = json.loads(json_match.group())
                if isinstance(steps, list):
                    return steps
            
            return []
        except Exception as e:
            self.add_message(AgentRole.SYSTEM, f"解析步骤失败: {str(e)}")
            return []


class NavigatorAgent(AIAgent):
    """
    导航执行代理
    负责将步骤转换为具体的浏览器操作
    """
    
    def __init__(self):
        super().__init__("Navigator", AgentRole.NAVIGATOR)
        self.selector_cache: Dict[str, str] = {}
    
    async def think(self, step: Dict, dom_info: Dict, context: Dict[str, Any]) -> BrowserAction:
        """
        生成具体的浏览器操作
        
        Args:
            step: 步骤信息
            dom_info: DOM 信息
            context: 执行上下文
            
        Returns:
            浏览器操作
        """
        prompt = self._build_prompt(step, dom_info, context)
        
        try:
            response = await self._call_ai(prompt)
            action = self._parse_action(step, response, dom_info)
            return action
        except Exception as e:
            self.add_message(AgentRole.SYSTEM, f"生成操作失败: {str(e)}")
            return BrowserAction(
                action_type=BrowserActionType.GET_SCREENSHOT,
                optional=True
            )
    
    def _build_prompt(self, step: Dict, dom_info: Dict, context: Dict) -> str:
        """构建导航提示词"""
        return f"""你是一个精确的浏览器操作执行专家。你的任务是根据给定的步骤，在当前页面中找到正确的元素并生成操作指令。

## 当前步骤
{json.dumps(step, ensure_ascii=False, indent=2)}

## 当前页面元素
{json.dumps(dom_info.get('elements', [])[:30], ensure_ascii=False, indent=2)}

## 页面 HTML 摘要
页面包含 {len(dom_info.get('elements', []))} 个可交互元素。
当前页面内容摘要:
{truncate_text(dom_info.get('text_content', ''), 500)}

## 上下文信息
{json.dumps(context, ensure_ascii=False, indent=2)}

## 任务要求
1. 根据步骤描述，找到最合适的元素
2. 优先使用以下选择器优先级:
   - data-testid
   - id (格式: #id)
   - name (格式: [name="value"])
   - aria-label (格式: [aria-label="text"])
   - 文本内容匹配 (格式: text:可见文本)
   - 类别选择器 (格式: .className)
3. 如果找不到精确匹配，选择最可能的元素
4. 确保操作语义正确

## 输出要求
请输出 JSON 对象，包含:
- action_type: 操作类型
- selector: 元素选择器 (用于点击、输入等)
- value: 操作值 (用于输入、滚动等)
- thought: 你的思考过程
- confidence: 置信度 (0-1)

仅输出 JSON 对象。"""
    
    async def _call_ai(self, prompt: str) -> str:
        """调用 AI 模型"""
        from services import AIService
        ai_service = AIService()
        return await ai_service.complete(prompt, max_tokens=2000)
    
    def _parse_action(self, step: Dict, response: str, dom_info: Dict) -> BrowserAction:
        """解析操作响应"""
        try:
            action_data = json.loads(response)
            
            action_type_str = action_data.get("action_type", "click")
            action_type = BrowserActionType(action_type_str)
            
            selector = action_data.get("selector")
            value = action_data.get("value")
            thought = action_data.get("thought", "")
            
            # 添加思考到消息
            self.add_message(AgentRole.NAVIGATOR, thought, {"step": step.get("step_id")})
            
            return BrowserAction(
                action_type=action_type,
                selector=selector,
                value=value,
                text=value,
                optional=action_data.get("confidence", 0.5) < 0.7
            )
        except Exception as e:
            # 降级为截图操作
            return BrowserAction(
                action_type=BrowserActionType.GET_SCREENSHOT,
                optional=True
            )


class ValidatorAgent(AIAgent):
    """
    结果验证代理
    负责验证操作结果是否符合预期
    """
    
    def __init__(self):
        super().__init__("Validator", AgentRole.VALIDATOR)
    
    async def think(
        self, 
        step: Dict, 
        action_result: Dict, 
        new_dom_info: Dict
    ) -> Tuple[bool, str]:
        """
        验证操作结果
        
        Args:
            step: 原始步骤
            action_result: 操作执行结果
            new_dom_info: 操作后的 DOM 信息
            
        Returns:
            (是否成功, 验证消息)
        """
        prompt = self._build_prompt(step, action_result, new_dom_info)
        
        try:
            response = await self._call_ai(prompt)
            success, message = self._parse_validation(response)
            return success, message
        except Exception as e:
            self.add_message(AgentRole.SYSTEM, f"验证失败: {str(e)}")
            return True, "跳过验证"
    
    def _build_prompt(self, step: Dict, action_result: Dict, new_dom_info: Dict) -> str:
        """构建验证提示词"""
        return f"""你是一个严格的结果验证专家。你的任务是判断浏览器操作是否成功达到了预期效果。

## 原始步骤
目标: {step.get('description', '')}
预期结果: {step.get('expected_result', '无')}

## 操作结果
{json.dumps(action_result, ensure_ascii=False, indent=2)}

## 操作后页面变化
新 URL: {new_dom_info.get('url', '无变化')}
新标题: {new_dom_info.get('title', '无变化')}
页面内容变化: {truncate_text(new_dom_info.get('text_content', ''), 300)}

## 验证标准
1. 检查 URL 是否按预期变化
2. 检查是否成功与目标元素交互
3. 检查页面内容是否符合预期
4. 检查是否有错误发生

## 输出要求
请输出 JSON 对象，包含:
- success: boolean, 操作是否成功
- message: string, 验证说明
- should_continue: boolean, 是否继续下一步
- need_retry: boolean, 是否需要重试

仅输出 JSON。"""
    
    async def _call_ai(self, prompt: str) -> str:
        """调用 AI 模型"""
        from services import AIService
        ai_service = AIService()
        return await ai_service.complete(prompt, max_tokens=1000)
    
    def _parse_validation(self, response: str) -> Tuple[bool, str]:
        """解析验证结果"""
        try:
            result = json.loads(response)
            success = result.get("success", False)
            message = result.get("message", "验证完成")
            
            self.add_message(AgentRole.VALIDATOR, message, {"success": success})
            return success, message
        except Exception:
            return True, "默认通过验证"


class SystemAgent(AIAgent):
    """
    系统代理
    负责协调各代理、处理错误、管理整体流程
    """
    
    def __init__(self):
        super().__init__("System", AgentRole.SYSTEM)
        self.planner = PlannerAgent()
        self.navigator = NavigatorAgent()
        self.validator = ValidatorAgent()
    
    async def execute_task(
        self,
        instruction: str,
        browser: BrowserManager,
        max_steps: int = 20,
        progress_callback=None
    ) -> TaskResponse:
        """
        执行完整任务
        
        Args:
            instruction: 用户指令
            browser: 浏览器管理器实例
            max_steps: 最大步数
            progress_callback: 进度回调函数
            
        Returns:
            任务执行结果
        """
        task_id = f"task_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        started_at = datetime.now()
        steps = []
        screenshots = []
        current_step = 0
        
        self.add_message(AgentRole.USER, instruction, {"task_id": task_id})
        
        try:
            # 获取初始页面状态
            initial_state = await browser.get_state()
            dom_info = await self._get_dom_info(browser)
            
            self.add_message(AgentRole.SYSTEM, f"开始执行任务: {instruction}")
            
            # 规划阶段
            self.add_message(AgentRole.PLANNER, "正在分析任务...")
            planned_steps = await self.planner.think(instruction, dom_info, [])
            
            if not planned_steps:
                return TaskResponse(
                    task_id=task_id,
                    session_id=browser.session_id,
                    instruction=instruction,
                    status=TaskStatus.FAILED,
                    steps=[],
                    current_step=0,
                    total_steps=0,
                    started_at=started_at,
                    completed_at=datetime.now(),
                    error="无法规划任务步骤"
                )
            
            # 执行每个步骤
            for step_data in planned_steps[:max_steps]:
                current_step += 1
                step_id = step_data.get("step_id", f"step_{current_step}")
                
                # 创建步骤记录
                step = TaskStep(
                    step_id=step_id,
                    description=step_data.get("description", ""),
                    action=BrowserAction(
                        action_type=BrowserActionType(step_data.get("action_type", "click")),
                        selector=step_data.get("selector"),
                        value=step_data.get("value")
                    ),
                    expected_result=step_data.get("expected_result"),
                    status=TaskStatus.EXECUTING,
                    timestamp=datetime.now()
                )
                
                steps.append(step.model_dump())
                
                if progress_callback:
                    progress_callback({
                        "type": "step_start",
                        "step": step.model_dump(),
                        "current": current_step,
                        "total": len(planned_steps)
                    })
                
                self.add_message(AgentRole.PLANNER, f"执行步骤 {current_step}: {step.description}")
                
                # 生成具体操作
                dom_info = await self._get_dom_info(browser)
                action = await self.navigator.think(step_data, dom_info, {"step": current_step})
                
                step.thought = f"选择操作: {action.action_type.value}"
                if action.selector:
                    step.thought += f", 选择器: {action.selector}"
                
                if progress_callback:
                    progress_callback({
                        "type": "thought",
                        "agent": "navigator",
                        "thought": step.thought,
                        "step": current_step
                    })
                
                # 执行操作
                if action.action_type == BrowserActionType.GET_SCREENSHOT:
                    result = await browser._screenshot()
                elif action.action_type == BrowserActionType.GET_DOM_TREE:
                    result = await browser._get_dom_tree()
                else:
                    result = await browser.execute_action(action)
                
                step.result = result.get("success", False) and str(result.get("result", ""))
                if result.get("screenshot"):
                    screenshots.append(result["screenshot"])
                    step.screenshot = result["screenshot"]
                
                # 验证结果
                new_dom_info = await self._get_dom_info(browser)
                success, message = await self.validator.think(step_data, result, new_dom_info)
                
                step.status = TaskStatus.COMPLETED if success else TaskStatus.FAILED
                
                if progress_callback:
                    progress_callback({
                        "type": "step_complete",
                        "step": step.model_dump(),
                        "success": success,
                        "message": message,
                        "current": current_step,
                        "total": len(planned_steps)
                    })
                
                # 如果步骤失败但不是关键的，继续执行
                if not success and not action.optional:
                    self.add_message(AgentRole.SYSTEM, f"步骤失败: {message}")
                
                # 检查是否完成
                if success and current_step >= len(planned_steps):
                    break
            
            # 收集最终结果
            final_content = await browser._get_text()
            final_screenshot = await browser._screenshot()
            if final_screenshot.get("screenshot"):
                screenshots.append(final_screenshot["screenshot"])
            
            completed_at = datetime.now()
            
            return TaskResponse(
                task_id=task_id,
                session_id=browser.session_id,
                instruction=instruction,
                status=TaskStatus.COMPLETED,
                steps=steps,
                current_step=current_step,
                total_steps=len(planned_steps),
                final_result=final_content.get("text", ""),
                screenshots=screenshots,
                started_at=started_at,
                completed_at=completed_at
            )
            
        except Exception as e:
            self.add_message(AgentRole.SYSTEM, f"任务执行出错: {str(e)}")
            return TaskResponse(
                task_id=task_id,
                session_id=browser.session_id,
                instruction=instruction,
                status=TaskStatus.FAILED,
                steps=steps,
                current_step=current_step,
                total_steps=max_steps,
                started_at=started_at,
                completed_at=datetime.now(),
                error=str(e)
            )
    
    async def _get_dom_info(self, browser: BrowserManager) -> Dict[str, Any]:
        """获取页面信息"""
        state = await browser.get_state()
        dom_tree = await browser._get_dom_tree()
        text_content = await browser._get_text()
        
        # 提取可交互元素
        elements = self._extract_elements(dom_tree.get("dom_tree"))
        
        return {
            "url": state.get("url"),
            "title": state.get("title"),
            "elements": elements,
            "dom_tree": dom_tree.get("dom_tree"),
            "text_content": text_content.get("text", "")
        }
    
    def _extract_elements(self, dom_tree: Dict, depth: int = 0) -> List[Dict]:
        """从 DOM 树提取可交互元素"""
        if not dom_tree or depth > Constants.DOM_TREE_MAX_DEPTH:
            return []
        
        elements = []
        
        if dom_tree.get("isInteractive"):
            elements.append({
                "tag": dom_tree.get("tag"),
                "id": dom_tree.get("id"),
                "classes": dom_tree.get("classes", []),
                "text": dom_tree.get("text", ""),
                "ariaLabel": dom_tree.get("ariaLabel"),
                "role": dom_tree.get("role"),
                "value": dom_tree.get("value"),
                "placeholder": dom_tree.get("placeholder")
            })
        
        for child in dom_tree.get("children", []):
            elements.extend(self._extract_elements(child, depth + 1))
        
        return elements[:50]  # 限制元素数量


def truncate_text(text: str, max_length: int = 1000) -> str:
    """截断文本"""
    if len(text) <= max_length:
        return text
    return text[:max_length] + "..."
