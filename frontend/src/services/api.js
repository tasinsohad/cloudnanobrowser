/**
 * Cloud Nano Browser API 服务
 * API Service for Cloud-based Browser Automation
 */

import axios from 'axios';

const API_BASE_URL = '/api';

// 创建 axios 实例
const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 请求拦截器
api.interceptors.request.use(
  (config) => {
    console.log(`[API] ${config.method?.toUpperCase()} ${config.url}`);
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// 响应拦截器
api.interceptors.response.use(
  (response) => {
    return response.data;
  },
  (error) => {
    const message = error.response?.data?.error?.message || error.message || '请求失败';
    console.error(`[API Error] ${message}`);
    return Promise.reject(error);
  }
);

/**
 * 健康检查
 */
export const healthCheck = async () => {
  return api.get('/health');
};

/**
 * 获取 API 信息
 */
export const getApiInfo = async () => {
  return api.get('/info');
};

/**
 * 创建新会话
 * @param {Object} options - 创建选项
 * @param {string} options.initialUrl - 初始 URL
 * @param {Object} options.browserConfig - 浏览器配置
 */
export const createSession = async (options = {}) => {
  return api.post('/sessions', {
    initial_url: options.initialUrl,
    browser_config: options.browserConfig
  });
};

/**
 * 获取会话详情
 * @param {string} sessionId - 会话 ID
 */
export const getSession = async (sessionId) => {
  return api.get(`/sessions/${sessionId}`);
};

/**
 * 获取会话截图
 * @param {string} sessionId - 会话 ID
 */
export const getScreenshot = async (sessionId) => {
  const response = await api.get(`/sessions/${sessionId}/screenshot`, {
    responseType: 'blob'
  });
  return URL.createObjectURL(response);
};

/**
 * 关闭会话
 * @param {string} sessionId - 会话 ID
 */
export const closeSession = async (sessionId) => {
  return api.delete(`/sessions/${sessionId}`);
};

/**
 * 导航到 URL
 * @param {string} sessionId - 会话 ID
 * @param {string} url - 目标 URL
 * @param {Object} options - 选项
 */
export const navigate = async (sessionId, url, options = {}) => {
  return api.post(`/sessions/${sessionId}/navigate`, {
    url,
    wait_until: options.waitUntil || 'load',
    timeout: options.timeout || 30000
  });
};

/**
 * 执行浏览器操作
 * @param {string} sessionId - 会话 ID
 * @param {Object} action - 操作数据
 */
export const executeAction = async (sessionId, action) => {
  return api.post(`/sessions/${sessionId}/action`, action);
};

/**
 * 获取浏览器状态
 * @param {string} sessionId - 会话 ID
 */
export const getBrowserState = async (sessionId) => {
  return api.get(`/sessions/${sessionId}/state`);
};

/**
 * 获取 DOM 树
 * @param {string} sessionId - 会话 ID
 */
export const getDomTree = async (sessionId) => {
  return api.get(`/sessions/${sessionId}/dom`);
};

/**
 * 获取页面文本
 * @param {string} sessionId - 会话 ID
 * @param {string} selector - 元素选择器 (可选)
 */
export const getPageText = async (sessionId, selector = null) => {
  const url = selector 
    ? `/sessions/${sessionId}/text?selector=${encodeURIComponent(selector)}`
    : `/sessions/${sessionId}/text`;
  return api.get(url);
};

/**
 * 执行任务
 * @param {string} sessionId - 会话 ID
 * @param {string} instruction - 任务指令
 * @param {Object} options - 选项
 */
export const executeTask = async (sessionId, instruction, options = {}) => {
  return api.post(`/sessions/${sessionId}/execute`, {
    instruction,
    max_steps: options.maxSteps || 20,
    timeout: options.timeout,
    save_screenshots: options.saveScreenshots !== false,
    extract_content: options.extractContent !== false
  });
};

/**
 * 获取任务详情
 * @param {string} taskId - 任务 ID
 */
export const getTask = async (taskId) => {
  return api.get(`/tasks/${taskId}`);
};

/**
 * 列出任务
 * @param {number} limit - 数量限制
 */
export const listTasks = async (limit = 20) => {
  return api.get(`/tasks?limit=${limit}`);
};

/**
 * 执行简单演示任务
 * @param {string} instruction - 任务指令
 * @param {string} url - 目标 URL (可选)
 */
export const demoSimpleTask = async (instruction, url = null) => {
  return api.post('/demo/simple', {
    instruction,
    url
  });
};

// WebSocket 连接管理
class WebSocketManager {
  constructor() {
    this.ws = null;
    this.sessionId = null;
    this.onMessage = null;
    this.onConnect = null;
    this.onDisconnect = null;
    this.onError = null;
  }

  /**
   * 连接到 WebSocket
   * @param {string} sessionId - 会话 ID
   */
  connect(sessionId) {
    if (this.ws) {
      this.ws.close();
    }

    this.sessionId = sessionId;
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/sessions/${sessionId}`;
    
    this.ws = new WebSocket(wsUrl);

    this.ws.onopen = () => {
      console.log('[WebSocket] Connected');
      if (this.onConnect) this.onConnect();
    };

    this.ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (this.onMessage) this.onMessage(data);
      } catch (e) {
        console.error('[WebSocket] Parse error:', e);
      }
    };

    this.ws.onclose = (event) => {
      console.log('[WebSocket] Disconnected:', event.code, event.reason);
      if (this.onDisconnect) this.onDisconnect(event);
    };

    this.ws.onerror = (error) => {
      console.error('[WebSocket] Error:', error);
      if (this.onError) this.onError(error);
    };
  }

  /**
   * 发送消息
   * @param {Object} data - 消息数据
   */
  send(data) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data));
    }
  }

  /**
   * 执行浏览器操作
   * @param {string} actionType - 操作类型
   * @param {Object} params - 操作参数
   */
  executeAction(actionType, params = {}) {
    this.send({
      type: 'action',
      data: { action_type: actionType, ...params }
    });
  }

  /**
   * 请求截图
   */
  requestScreenshot() {
    this.send({ type: 'screenshot' });
  }

  /**
   * 导航
   * @param {string} url - 目标 URL
   */
  navigate(url) {
    this.send({ type: 'navigate', url });
  }

  /**
   * 发送心跳
   */
  heartbeat() {
    this.send({ type: 'heartbeat' });
  }

  /**
   * 断开连接
   */
  disconnect() {
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }
}

// 导出 WebSocket 管理器实例
export const wsManager = new WebSocketManager();

export default api;
