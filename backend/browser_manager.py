"""
浏览器管理器
Browser Manager for Cloud Nano Browser - 使用 Playwright 控制 Chromium 浏览器
"""
import asyncio
import base64
import glob
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime
import aiohttp
from playwright.async_api import Page, Browser, BrowserContext, async_playwright
from PIL import Image
import io

from config import settings, Constants
from models import (
    BrowserConfig, BrowserAction, BrowserActionType, 
    generate_session_id, TaskStatus
)


class BrowserManager:
    """
    浏览器管理器
    负责浏览器实例的创建、销毁和所有浏览器操作
    """
    
    def __init__(self, session_id: str, config: Optional[BrowserConfig] = None):
        self.session_id = session_id
        self.config = config or BrowserConfig()
        self.playwright: Optional[async_playwright] = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self._is_running = False
        self._current_url: Optional[str] = None
        self._current_title: Optional[str] = None
        self._screenshot_count = 0
        
        # 确保浏览器数据目录存在
        self.user_data_dir = Path(settings.browser_data_dir) / session_id
        self.user_data_dir.mkdir(parents=True, exist_ok=True)
    
    async def start(self) -> Dict[str, Any]:
        """
        启动浏览器实例
        
        Returns:
            浏览器启动信息
        """
        if self._is_running:
            return {"status": "already_running", "session_id": self.session_id}
        
        try:
            # 清理可能存在的浏览器锁文件
            self._cleanup_singleton_locks()
            
            # 启动 Playwright
            self.playwright = await async_playwright().start()
            
            # 检查是否已有 Chrome 实例在调试端口运行
            existing_browser = await self._connect_existing_chrome()
            
            if existing_browser:
                self.browser = existing_browser
                self._print(f"已连接到现有的 Chrome 实例")
            else:
                # 启动新的 Chrome 实例
                self.browser = await self._launch_chrome()
                self._print(f"已启动新的 Chrome 实例")
            
            # 创建浏览器上下文
            viewport = {
                "width": self.config.viewport_width,
                "height": self.config.viewport_height
            }
            
            self.context = await self.browser.new_context(
                viewport=viewport,
                user_agent=self.config.user_agent or Constants.DEFAULT_USER_AGENT,
                java_script_enabled=self.config.java_script_enabled,
                ignore_https_errors=True,
                bypass_csp=True,
            )
            
            # 应用 cookies 和存储状态
            if self.config.cookies:
                await self.context.add_cookies(self.config.cookies)
            
            if self.config.storage_state:
                await self.context.add_cookies(
                    self.config.storage_state.get("cookies", [])
                )
            
            # 创建新页面
            self.page = await self.context.new_page()
            
            # 设置页面事件监听
            self.page.on("console", self._handle_console)
            self.page.on("pageerror", self._handle_page_error)
            self.page.on("framenavigated", self._handle_navigation)
            
            self._is_running = True
            self._print(f"浏览器会话已启动: {self.session_id}")
            
            return {
                "status": "started",
                "session_id": self.session_id,
                "headless": self.config.headless,
                "viewport": viewport
            }
            
        except Exception as e:
            self._print(f"启动浏览器失败: {str(e)}", "ERROR")
            await self.cleanup()
            raise Exception(f"Failed to start browser: {str(e)}")
    
    async def _connect_existing_chrome(self) -> Optional[Browser]:
        """尝试连接已运行的 Chrome 实例"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"http://localhost:{settings.chrome_debugging_port}/json/version",
                    timeout=aiohttp.ClientTimeout(total=2)
                ) as response:
                    if response.status == 200:
                        self._print("发现现有的 Chrome 实例，正在连接...")
                        browser = await self.playwright.chromium.connect_over_cdp(
                            f"http://localhost:{settings.chrome_debugging_port}"
                        )
                        return browser
        except Exception:
            pass
        return None
    
    async def _launch_chrome(self) -> Browser:
        """启动新的 Chrome 实例"""
        chromium_path = self._find_chromium_path()
        
        # Chrome 启动参数
        args = [
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--disable-gpu",
            "--disable-blink-features=AutomationControlled",
            "--disable-infobars",
            "--disable-background-timer-throttling",
            "--disable-popup-blocking",
            "--disable-backgrounding-occluded-windows",
            "--disable-renderer-backgrounding",
            "--disable-window-activation",
            "--disable-focus-on-load",
            "--no-first-run",
            "--no-default-browser-check",
            "--window-position=0,0",
            "--disable-web-security",
            "--disable-site-isolation-trials",
            f"--remote-debugging-port={settings.chrome_debugging_port}",
            f"--remote-debugging-address={settings.chrome_debugging_host}",
        ]
        
        # 如果不是 headless 模式，添加窗口参数
        if not self.config.headless:
            args.extend([
                "--start-maximized",
                "--auto-open-devtools-for-tabs"
            ])
        
        self._print(f"启动 Chrome: {chromium_path}")
        
        # 使用 subprocess 启动 Chrome
        subprocess.Popen(
            [chromium_path] + args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=str(Path.cwd()),
        )
        
        # 等待 Chrome 启动
        await self._wait_for_chrome()
        
        # 连接到 Chrome
        browser = await self.playwright.chromium.connect_over_cdp(
            f"http://localhost:{settings.chrome_debugging_port}",
            timeout=30000
        )
        
        return browser
    
    async def _wait_for_chrome(self, timeout: int = 30):
        """等待 Chrome 启动并暴露调试端口"""
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(
                        f"http://localhost:{settings.chrome_debugging_port}/json/version",
                        timeout=aiohttp.ClientTimeout(total=1)
                    ) as response:
                        if response.status == 200:
                            return
            except Exception:
                pass
            await asyncio.sleep(0.5)
        raise Exception("Chrome 启动超时")
    
    def _find_chromium_path(self) -> str:
        """查找 Chromium 可执行文件路径"""
        # 1. 检查环境变量
        if settings.chromium_path and os.path.isfile(settings.chromium_path):
            return settings.chromium_path
        
        # 2. 搜索 Playwright 安装
        playwright_paths = [
            os.path.expanduser("~/.cache/ms-playwright"),
            "/root/.cache/ms-playwright",
            settings.playwright_browsers_path or "",
        ]
        
        for base_path in playwright_paths:
            if not base_path or not os.path.isdir(base_path):
                continue
            pattern = os.path.join(base_path, "chromium-*", "chrome-linux", "chrome")
            matches = glob.glob(pattern)
            if matches:
                return sorted(matches)[-1]
        
        # 3. 系统默认路径
        system_browsers = [
            "/usr/bin/chromium",
            "/usr/bin/chromium-browser",
            "/usr/bin/google-chrome",
            "/usr/bin/google-chrome-stable",
        ]
        
        for browser_path in system_browsers:
            if os.path.isfile(browser_path):
                return browser_path
        
        raise FileNotFoundError("未找到 Chromium 浏览器")
    
    def _cleanup_singleton_locks(self):
        """清理浏览器单例锁文件"""
        singleton_files = ["SingletonLock", "SingletonSocket", "SingletonCookie"]
        for filename in singleton_files:
            file_path = os.path.join(self.user_data_dir, filename)
            try:
                if os.path.lexists(file_path):
                    os.remove(file_path)
            except Exception:
                pass
    
    def _handle_console(self, msg):
        """处理控制台消息"""
        self._print(f"[Console {msg.type}] {msg.text}")
    
    def _handle_page_error(self, error):
        """处理页面错误"""
        self._print(f"[Page Error] {error}", "ERROR")
    
    def _handle_navigation(self, frame):
        """处理页面导航"""
        if frame.url:
            self._current_url = frame.url
            self._print(f"导航到: {frame.url}")
    
    async def navigate(self, url: str, wait_until: str = "load", timeout: int = 30000) -> Dict[str, Any]:
        """
        导航到指定 URL
        
        Args:
            url: 目标 URL
            wait_until: 等待策略 (load, domcontentloaded, networkidle, commit)
            timeout: 超时时间(毫秒)
            
        Returns:
            导航结果
        """
        if not self.page:
            raise Exception("Browser not started")
        
        try:
            wait_strategy = Constants.WAIT_STRATEGIES.get(wait_until, "load")
            
            response = await self.page.goto(
                url,
                wait_until=wait_strategy,
                timeout=timeout
            )
            
            self._current_url = self.page.url
            self._current_title = await self.page.title()
            
            return {
                "success": True,
                "url": self._current_url,
                "title": self._current_title,
                "status": response.status if response else None,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            self._print(f"导航失败: {str(e)}", "ERROR")
            return {
                "success": False,
                "error": str(e),
                "url": url,
                "timestamp": datetime.now().isoformat()
            }
    
    async def execute_action(self, action: BrowserAction) -> Dict[str, Any]:
        """
        执行浏览器操作
        
        Args:
            action: 浏览器操作配置
            
        Returns:
            操作结果
        """
        if not self.page:
            raise Exception("Browser not started")
        
        result = {
            "action_type": action.action_type.value,
            "success": False,
            "timestamp": datetime.now().isoformat()
        }
        
        try:
            action_timeout = action.timeout or Constants.ACTION_TIMEOUT
            
            # 根据操作类型执行相应操作
            if action.action_type == BrowserActionType.CLICK:
                result.update(await self._click(action.selector, action_timeout))
                
            elif action.action_type == BrowserActionType.FILL:
                result.update(await self._fill(action.selector, action.value or "", action_timeout))
                
            elif action.action_type == BrowserActionType.TYPE:
                result.update(await self._type(action.selector, action.text or "", action_timeout))
                
            elif action.action_type == BrowserActionType.HOVER:
                result.update(await self._hover(action.selector, action_timeout))
                
            elif action.action_type == BrowserActionType.SCROLL:
                result.update(await self._scroll(action.value or "down"))
                
            elif action.action_type == BrowserActionType.WAIT:
                result.update(await self._wait(action_timeout))
                
            elif action.action_type == BrowserActionType.GET_TEXT:
                result.update(await self._get_text(action.selector))
                
            elif action.action_type == BrowserActionType.GET_HTML:
                result.update(await self._get_html(action.selector))
                
            elif action.action_type == BrowserActionType.GET_SCREENSHOT:
                result.update(await self._screenshot())
                
            elif action.action_type == BrowserActionType.GET_DOM_TREE:
                result.update(await self._get_dom_tree())
                
            elif action.action_type == BrowserActionType.EXECUTE_JS:
                result.update(await self._execute_js(action.value or ""))
                
            elif action.action_type == BrowserActionType.CLOSE_POPUP:
                result.update(await self._close_popup())
                
            elif action.action_type == BrowserActionType.ACCEPT_ALERT:
                result.update(await self._handle_alert(True))
                
            elif action.action_type == BrowserActionType.DISMISS_ALERT:
                result.update(await self._handle_alert(False))
                
            else:
                result["error"] = f"Unknown action type: {action.action_type}"
                
            # 如果需要，等待操作后延迟
            if action.wait_after:
                await asyncio.sleep(action.wait_after / 1000)
                
            # 更新当前状态
            if self.page:
                self._current_url = self.page.url
                self._current_title = await self.page.title()
                result["url"] = self._current_url
                result["title"] = self._current_title
                
        except Exception as e:
            result["success"] = False
            result["error"] = str(e)
            self._print(f"操作失败: {str(e)}", "ERROR")
        
        return result
    
    async def _click(self, selector: str, timeout: int) -> Dict[str, Any]:
        """点击元素"""
        if not selector:
            return {"success": False, "error": "Selector is required for click action"}
        
        try:
            # 尝试多种选择器
            element = await self._find_element(selector, timeout)
            if element:
                await element.click(timeout=timeout)
                return {"success": True, "action": "click", "selector": selector}
            return {"success": False, "error": f"Element not found: {selector}"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _fill(self, selector: str, text: str, timeout: int) -> Dict[str, Any]:
        """填写输入框"""
        if not selector:
            return {"success": False, "error": "Selector is required for fill action"}
        
        try:
            element = await self._find_element(selector, timeout)
            if element:
                await element.fill(text, timeout=timeout)
                return {"success": True, "action": "fill", "selector": selector, "text": text}
            return {"success": False, "error": f"Element not found: {selector}"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _type(self, selector: str, text: str, timeout: int) -> Dict[str, Any]:
        """键盘输入"""
        if not selector:
            return {"success": False, "error": "Selector is required for type action"}
        
        try:
            element = await self._find_element(selector, timeout)
            if element:
                await element.type(text, timeout=timeout)
                return {"success": True, "action": "type", "selector": selector, "text": text}
            return {"success": False, "error": f"Element not found: {selector}"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _hover(self, selector: str, timeout: int) -> Dict[str, Any]:
        """悬停元素"""
        if not selector:
            return {"success": False, "error": "Selector is required for hover action"}
        
        try:
            element = await self._find_element(selector, timeout)
            if element:
                await element.hover(timeout=timeout)
                return {"success": True, "action": "hover", "selector": selector}
            return {"success": False, "error": f"Element not found: {selector}"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _scroll(self, direction: str) -> Dict[str, Any]:
        """滚动页面"""
        try:
            if direction in ["down", "bottom"]:
                await self.page.mouse.wheel(0, 1000)
            elif direction in ["up", "top"]:
                await self.page.mouse.wheel(0, -1000)
            elif direction == "left":
                await self.page.mouse.wheel(-1000, 0)
            elif direction == "right":
                await self.page.mouse.wheel(1000, 0)
            else:
                await self.page.evaluate(f"window.scrollBy(0, {direction})")
            
            return {"success": True, "action": "scroll", "direction": direction}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _wait(self, timeout: int) -> Dict[str, Any]:
        """等待"""
        await asyncio.sleep(timeout / 1000)
        return {"success": True, "action": "wait", "duration": timeout}
    
    async def _find_element(self, selector: str, timeout: int):
        """查找元素，支持多种选择器"""
        if not self.page:
            return None
        
        # 尝试直接选择器
        try:
            return await self.page.wait_for_selector(selector, timeout=timeout, state="attached")
        except Exception:
            pass
        
        # 尝试通过文本内容查找
        try:
            # 尝试 aria-label
            element = await self.page.query_selector(f'[aria-label="{selector}"]')
            if element:
                return element
        except Exception:
            pass
        
        # 尝试通过文本查找按钮或链接
        try:
            elements = await self.page.query_selector_all("button, a, input, [role='button'], [role='link']")
            for elem in elements:
                text = await elem.inner_text()
                if text and selector.lower() in text.lower():
                    return elem
        except Exception:
            pass
        
        return None
    
    async def _get_text(self, selector: Optional[str] = None) -> Dict[str, Any]:
        """获取文本内容"""
        try:
            if selector:
                element = await self._find_element(selector, Constants.ACTION_TIMEOUT)
                if element:
                    text = await element.inner_text()
                    return {"success": True, "text": text, "selector": selector}
                return {"success": False, "error": f"Element not found: {selector}"}
            else:
                # 获取整个页面的可见文本
                text = await self.page.evaluate("""
                    () => {
                        const walker = document.createTreeWalker(
                            document.body,
                            NodeFilter.SHOW_TEXT,
                            null,
                            false
                        );
                        let node;
                        let textContent = [];
                        while (node = walker.nextNode()) {
                            const parent = node.parentElement;
                            if (parent && window.getComputedStyle(parent).display !== 'none') {
                                const text = node.textContent.trim();
                                if (text.length > 0) {
                                    textContent.push(text);
                                }
                            }
                        }
                        return textContent.slice(0, 100).join('\\n');
                    }
                """)
                return {"success": True, "text": text}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _get_html(self, selector: Optional[str] = None) -> Dict[str, Any]:
        """获取 HTML 内容"""
        try:
            if selector:
                element = await self._find_element(selector, Constants.ACTION_TIMEOUT)
                if element:
                    html = await element.inner_html()
                    return {"success": True, "html": html, "selector": selector}
                return {"success": False, "error": f"Element not found: {selector}"}
            else:
                html = await self.page.content()
                return {"success": True, "html": html}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _screenshot(self) -> Dict[str, Any]:
        """截图"""
        try:
            screenshot_bytes = await self.page.screenshot(
                type="png",
                full_page=False
            )
            
            # 压缩截图以减少传输大小
            image = Image.open(io.BytesIO(screenshot_bytes))
            
            # 调整大小（如果太大）
            max_width = 800
            if image.width > max_width:
                ratio = max_width / image.width
                new_height = int(image.height * ratio)
                image = image.resize((max_width, new_height), Image.Resampling.LANCZOS)
            
            # 转为 base64
            buffer = io.BytesIO()
            image.save(buffer, format="PNG", quality=Constants.SCREENSHOT_QUALITY)
            screenshot_base64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
            
            self._screenshot_count += 1
            
            return {
                "success": True,
                "screenshot": screenshot_base64,
                "format": "png",
                "width": image.width,
                "height": image.height
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _get_dom_tree(self) -> Dict[str, Any]:
        """获取简化的 DOM 树"""
        try:
            dom_tree = await self.page.evaluate("""
                () => {
                    function extractElement(el) {
                        if (!el || el.nodeType !== Node.ELEMENT_NODE) return null;
                        
                        const tag = el.tagName.toLowerCase();
                        const id = el.id || '';
                        const classes = el.className ? el.className.split(' ').filter(c => c) : [];
                        const text = el.innerText ? el.innerText.trim().substring(0, 100) : '';
                        const ariaLabel = el.getAttribute('aria-label') || '';
                        const role = el.getAttribute('role') || '';
                        
                        // 检测是否为可交互元素
                        const interactiveTags = ['a', 'button', 'input', 'select', 'textarea'];
                        const isInteractive = interactiveTags.includes(tag) || role === 'button' || role === 'link';
                        
                        // 获取表单相关属性
                        let value = '';
                        let placeholder = '';
                        if (tag === 'input' || tag === 'textarea') {
                            value = el.value || '';
                            placeholder = el.getAttribute('placeholder') || '';
                        }
                        if (tag === 'select') {
                            const options = Array.from(el.options).map(o => o.text);
                            value = options.join(', ');
                        }
                        
                        return {
                            tag,
                            id,
                            classes: classes.slice(0, 3), // 最多3个类名
                            text,
                            ariaLabel,
                            role,
                            isInteractive,
                            value,
                            placeholder,
                            children: Array.from(el.children)
                                .slice(0, 5) // 最多5个子元素
                                .map(child => extractElement(child))
                                .filter(c => c !== null)
                        };
                    }
                    
                    return extractElement(document.body);
                }
            """)
            
            return {"success": True, "dom_tree": dom_tree}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _execute_js(self, script: str) -> Dict[str, Any]:
        """执行 JavaScript"""
        try:
            result = await self.page.evaluate(script)
            return {"success": True, "result": str(result)}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _close_popup(self) -> Dict[str, Any]:
        """关闭弹窗"""
        try:
            await self.page.evaluate("""
                () => {
                    // 关闭常见的弹窗
                    const popups = document.querySelectorAll(
                        '[class*="modal"], [class*="popup"], [class*="dialog"], ' +
                        '[role="dialog"], .modal, .popup, .dialog'
                    );
                    popups.forEach(popup => popup.remove());
                    
                    // 点击关闭按钮
                    const closeButtons = document.querySelectorAll(
                        'button[aria-label="Close"], button[class*="close"], ' +
                        '.close-button, [class*="close"]'
                    );
                    closeButtons.forEach(btn => {
                        try { btn.click(); } catch(e) {}
                    });
                }
            """)
            return {"success": True, "action": "close_popup"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _handle_alert(self, accept: bool) -> Dict[str, Any]:
        """处理弹窗"""
        try:
            self.page.on("dialog", lambda dialog: dialog.accept() if accept else dialog.dismiss())
            return {"success": True, "action": "accept_alert" if accept else "dismiss_alert"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def get_state(self) -> Dict[str, Any]:
        """获取当前浏览器状态"""
        if not self.page:
            return {"status": "not_started"}
        
        return {
            "session_id": self.session_id,
            "url": self._current_url or self.page.url,
            "title": self._current_title or await self.page.title(),
            "is_running": self._is_running,
            "screenshot_count": self._screenshot_count,
            "timestamp": datetime.now().isoformat()
        }
    
    async def cleanup(self):
        """清理浏览器资源"""
        if self._is_running:
            self._print(f"正在清理浏览器会话: {self.session_id}")
            
            try:
                if self.context:
                    await self.context.close()
                if self.browser:
                    await self.browser.close()
                if self.playwright:
                    await self.playwright.stop()
            except Exception as e:
                self._print(f"清理时出错: {str(e)}", "WARNING")
            
            self._is_running = False
            self._print(f"浏览器会话已清理: {self.session_id}")
    
    def _print(self, message: str, level: str = "INFO"):
        """打印日志"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"[{timestamp}] [{level}] [Browser-{self.session_id[:8]}] {message}")
