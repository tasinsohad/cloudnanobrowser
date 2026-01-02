"""
AI 服务模块
AI Service for Cloud Nano Browser - 集成 Gemini 和 OpenRouter API
"""
import json
import asyncio
import aiohttp
from typing import Optional, Dict, Any
from datetime import datetime
from abc import ABC, abstractmethod

from config import settings


class BaseAIService(ABC):
    """AI 服务基类"""
    
    @abstractmethod
    async def complete(self, prompt: str, max_tokens: int = 4000) -> str:
        """生成文本响应"""
        pass
    
    @abstractmethod
    async def complete_with_images(
        self, 
        prompt: str, 
        images: List[str],
        max_tokens: int = 4000
    ) -> str:
        """生成带图像的响应"""
        pass


class GeminiService(BaseAIService):
    """
    Google Gemini API 服务
    """
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.gemini_api_key
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"
        self.model = "gemini-2.0-flash-exp"
    
    async def complete(self, prompt: str, max_tokens: int = 4000) -> str:
        """调用 Gemini 生成文本"""
        if not self.api_key:
            return self._get_fallback_response(prompt)
        
        url = f"{self.base_url}/models/{self.model}:generateContent?key={self.api_key}"
        
        payload = {
            "contents": [{
                "parts": [{"text": prompt}]
            }],
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "temperature": settings.temperature,
            }
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload) as response:
                    if response.status == 200:
                        data = await response.json()
                        return self._parse_response(data)
                    else:
                        error_data = await response.json()
                        raise Exception(error_data.get("error", {}).get("message", "API error"))
        except Exception as e:
            print(f"[Gemini API Error] {str(e)}")
            return self._get_fallback_response(prompt)
    
    async def complete_with_images(
        self, 
        prompt: str, 
        images: List[str],
        max_tokens: int = 4000
    ) -> str:
        """调用 Gemini 处理图像"""
        if not self.api_key:
            return self._get_fallback_response(prompt)
        
        url = f"{self.base_url}/models/{self.model}:generateContent?key={self.api_key}"
        
        # 构建图像部分
        image_parts = []
        for image_data in images:
            if image_data.startswith("data:image"):
                # 处理 base64 数据 URL
                mime_type, base64_data = image_data.split(",", 1)
                image_parts.append({
                    "inlineData": {
                        "mimeType": mime_type.replace("data:", ""),
                        "data": base64_data
                    }
                })
            else:
                # 处理 URL
                image_parts.append({
                    "fileData": {
                        "mimeType": "image/png",
                        "fileUri": image_data
                    }
                })
        
        payload = {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    *image_parts
                ]
            }],
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "temperature": settings.temperature,
            }
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload) as response:
                    if response.status == 200:
                        data = await response.json()
                        return self._parse_response(data)
                    else:
                        error_data = await response.json()
                        raise Exception(error_data.get("error", {}).get("message", "API error"))
        except Exception as e:
            print(f"[Gemini Vision API Error] {str(e)}")
            return self._get_fallback_response(prompt)
    
    def _parse_response(self, data: Dict) -> str:
        """解析 Gemini 响应"""
        try:
            candidates = data.get("candidates", [])
            if candidates:
                content = candidates[0].get("content", {})
                parts = content.get("parts", [])
                if parts:
                    return parts[0].get("text", "")
            return ""
        except Exception:
            return ""
    
    def _get_fallback_response(self, prompt: str) -> str:
        """获取降级响应"""
        # 简单的规则-based 响应，用于 API 不可用时
        if "navigate" in prompt.lower() or "导航" in prompt:
            return json.dumps([{
                "step_id": "1",
                "description": "导航到目标页面",
                "action_type": "navigate",
                "value": "https://example.com"
            }])
        elif "click" in prompt.lower() or "点击" in prompt:
            return json.dumps([{
                "step_id": "1",
                "description": "点击目标元素",
                "action_type": "click",
                "selector": "button"
            }])
        elif "fill" in prompt.lower() or "输入" in prompt:
            return json.dumps([{
                "step_id": "1",
                "description": "填写输入框",
                "action_type": "fill",
                "selector": "input",
                "value": "test"
            }])
        else:
            return json.dumps([{
                "step_id": "1",
                "description": "获取页面截图",
                "action_type": "get_screenshot"
            }])


class OpenRouterService(BaseAIService):
    """
    OpenRouter API 服务
    支持多种 AI 模型路由
    """
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.openrouter_api_key
        self.base_url = "https://openrouter.ai/api/v1"
        self.model = settings.agent_model
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "Cloud Nano Browser"
        }
    
    async def complete(self, prompt: str, max_tokens: int = 4000) -> str:
        """调用 OpenRouter 生成文本"""
        if not self.api_key:
            return self._get_fallback_response(prompt)
        
        url = f"{self.base_url}/chat/completions"
        
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "max_tokens": max_tokens,
            "temperature": settings.temperature,
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, headers=self.headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        return self._parse_response(data)
                    else:
                        error_data = await response.json()
                        raise Exception(error_data.get("error", {}).get("message", "API error"))
        except Exception as e:
            print(f"[OpenRouter API Error] {str(e)}")
            return self._get_fallback_response(prompt)
    
    async def complete_with_images(
        self, 
        prompt: str, 
        images: List[str],
        max_tokens: int = 4000
    ) -> str:
        """调用 OpenRouter 处理图像 (通过 URL)"""
        if not self.api_key:
            return self._get_fallback_response(prompt)
        
        url = f"{self.base_url}/chat/completions"
        
        # 构建消息内容 (支持图像 URL)
        content = [
            {"type": "text", "text": prompt}
        ]
        
        for image_url in images:
            content.append({
                "type": "image_url",
                "image_url": {"url": image_url}
            })
        
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": content
                }
            ],
            "max_tokens": max_tokens,
            "temperature": settings.temperature,
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, headers=self.headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        return self._parse_response(data)
                    else:
                        error_data = await response.json()
                        raise Exception(error_data.get("error", {}).get("message", "API error"))
        except Exception as e:
            print(f"[OpenRouter Vision API Error] {str(e)}")
            return self._get_fallback_response(prompt)
    
    def _parse_response(self, data: Dict) -> str:
        """解析 OpenRouter 响应"""
        try:
            choices = data.get("choices", [])
            if choices:
                message = choices[0].get("message", {})
                return message.get("content", "")
            return ""
        except Exception:
            return ""
    
    def _get_fallback_response(self, prompt: str) -> str:
        """获取降级响应"""
        return GeminiService()._get_fallback_response(prompt)


class AIService:
    """
    AI 服务工厂
    根据配置选择合适的 AI 服务
    """
    
    _instance: Optional['AIService'] = None
    _gemini_service: Optional[GeminiService] = None
    _openrouter_service: Optional[OpenRouterService] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._gemini_service is None:
            self._gemini_service = GeminiService()
        if self._openrouter_service is None:
            self._openrouter_service = OpenRouterService()
    
    def get_service(self) -> BaseAIService:
        """获取合适的 AI 服务"""
        # 优先使用配置的模型
        model = settings.agent_model
        
        if model.startswith("openrouter/"):
            return self._openrouter_service
        elif model.startswith("gemini") or "gemini" in model.lower():
            return self._gemini_service
        else:
            # 默认使用 OpenRouter (支持更多模型)
            return self._openrouter_service
    
    async def complete(self, prompt: str, max_tokens: int = 4000) -> str:
        """生成文本响应"""
        service = self.get_service()
        return await service.complete(prompt, max_tokens)
    
    async def complete_with_images(
        self, 
        prompt: str, 
        images: List[str],
        max_tokens: int = 4000
    ) -> str:
        """生成带图像的响应"""
        service = self.get_service()
        if hasattr(service, 'complete_with_images'):
            return await service.complete_with_images(prompt, images, max_tokens)
        return await service.complete(prompt, max_tokens)
    
    async def analyze_screenshot(
        self, 
        screenshot: str, 
        question: str
    ) -> str:
        """分析截图回答问题"""
        prompt = f"""请分析这张截图并回答问题。

问题: {question}

请提供详细的分析结果，包括:
1. 页面内容描述
2. 是否找到目标元素
3. 建议的下一步操作"""

        return await self.complete_with_images(prompt, [screenshot], max_tokens=2000)


class MockAIService(BaseAIService):
    """
    模拟 AI 服务 (用于测试和演示)
    """
    
    async def complete(self, prompt: str, max_tokens: int = 4000) -> str:
        """返回模拟响应"""
        # 模拟简单的规则-based 响应
        if "navigate" in prompt.lower():
            return json.dumps([{
                "step_id": "1",
                "description": "导航到指定页面",
                "action_type": "navigate",
                "value": "https://example.com"
            }])
        elif "click" in prompt.lower():
            return json.dumps([{
                "step_id": "1", 
                "description": "点击目标元素",
                "action_type": "click",
                "selector": "button"
            }])
        elif "fill" in prompt.lower() or "type" in prompt.lower():
            return json.dumps([{
                "step_id": "1",
                "description": "填写输入内容",
                "action_type": "fill",
                "selector": "input[type='text']",
                "value": "测试内容"
            }])
        else:
            return json.dumps([{
                "step_id": "1",
                "description": "获取当前页面状态",
                "action_type": "get_screenshot"
            }])
    
    async def complete_with_images(
        self, 
        prompt: str, 
        images: List[str],
        max_tokens: int = 4000
    ) -> str:
        """返回模拟的图像分析响应"""
        return "截图分析结果: 页面加载正常，可以继续执行下一步操作。"
