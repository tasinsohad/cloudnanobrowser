/**
 * Cloud Nano Browser - Main Application Component
 * Cloud-based Browser Automation Interface
 */
import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  createSession, getScreenshot, closeSession, navigate,
  executeAction, getBrowserState, executeTask,
  wsManager, healthCheck
} from './services/api';

function App() {
  // State management
  const [sessionId, setSessionId] = useState(null);
  const [screenshot, setScreenshot] = useState(null);
  const [browserUrl, setBrowserUrl] = useState('');
  const [browserTitle, setBrowserTitle] = useState('');
  const [instruction, setInstruction] = useState('');
  const [logs, setLogs] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isConnected, setIsConnected] = useState(false);
  const [taskResult, setTaskResult] = useState(null);
  const [quickActions, setQuickActions] = useState([]);
  
  const logsEndRef = useRef(null);
  const screenshotRef = useRef(null);
  const refreshIntervalRef = useRef(null);

  // Initialize
  useEffect(() => {
    checkHealth();
    setupQuickActions();
    
    return () => {
      cleanup();
    };
  }, []);

  // Auto-scroll logs
  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs]);

  // Cleanup function
  const cleanup = useCallback(() => {
    if (refreshIntervalRef.current) {
      clearInterval(refreshIntervalRef.current);
    }
    wsManager.disconnect();
  }, []);

  // Check health status
  const checkHealth = async () => {
    try {
      const response = await healthCheck();
      console.log('Health check:', response);
    } catch (error) {
      addLog('error', 'Backend service unavailable. Please ensure the server is running.');
    }
  };

  // Setup quick actions
  const setupQuickActions = () => {
    setQuickActions([
      { name: 'Screenshot', action: 'get_screenshot', icon: '📸' },
      { name: 'Refresh', action: 'reload', icon: '🔄' },
      { name: 'Back', action: 'go_back', icon: '⬅️' },
      { name: 'Forward', action: 'go_forward', icon: '➡️' },
      { name: 'Close Popups', action: 'close_popup', icon: '❌' },
    ]);
  };

  // Add log entry
  const addLog = (level, message, agent = null) => {
    const timestamp = new Date().toLocaleTimeString();
    setLogs(prev => [...prev, { timestamp, level, message, agent }]);
  };

  // Create session
  const handleCreateSession = async (initialUrl = null) => {
    setIsLoading(true);
    addLog('info', 'Creating browser session...');
    
    try {
      const response = await createSession({
        initialUrl: initialUrl || browserUrl || 'https://www.example.com'
      });
      
      setSessionId(response.session_id);
      setBrowserUrl(response.current_url || '');
      setBrowserTitle(response.title || '');
      setIsConnected(true);
      
      addLog('success', `Session created: ${response.session_id}`);
      
      // Connect WebSocket
      connectWebSocket(response.session_id);
      
      // Get initial screenshot
      await refreshScreenshot(response.session_id);
      
    } catch (error) {
      addLog('error', `Failed to create session: ${error.message}`);
    } finally {
      setIsLoading(false);
    }
  };

  // Connect WebSocket
  const connectWebSocket = (sid) => {
    wsManager.connect(sid);
    
    wsManager.onConnect = () => {
      addLog('success', 'WebSocket connection established');
    };
    
    wsManager.onMessage = (data) => {
      handleWebSocketMessage(data);
    };
    
    wsManager.onDisconnect = () => {
      addLog('warning', 'WebSocket connection disconnected');
      setIsConnected(false);
    };
    
    wsManager.onError = (error) => {
      addLog('error', 'WebSocket error');
    };
  };

  // Handle WebSocket messages
  const handleWebSocketMessage = (data) => {
    switch (data.type) {
      case 'connected':
        addLog('info', 'Connected to browser session');
        break;
      case 'action_result':
        addLog('info', `Action completed: ${data.data.action_type}`);
        break;
      case 'screenshot':
        if (data.data.screenshot) {
          const imageUrl = `data:image/png;base64,${data.data.screenshot}`;
          setScreenshot(imageUrl);
        }
        break;
      case 'navigated':
        setBrowserUrl(data.data.url || '');
        addLog('info', `Navigated to: ${data.data.url}`);
        break;
      case 'task_update':
        addLog('info', `Task update: ${data.message}`, data.agent);
        break;
      case 'heartbeat_ack':
        // Heartbeat response
        break;
      default:
        console.log('WebSocket message:', data);
    }
  };

  // Refresh screenshot
  const refreshScreenshot = async (sid) => {
    try {
      const imageUrl = await getScreenshot(sid);
      setScreenshot(imageUrl);
      if (screenshotRef.current) {
        screenshotRef.current.src = imageUrl;
      }
    } catch (error) {
      console.error('Screenshot error:', error);
    }
  };

  // Handle navigation
  const handleNavigate = async () => {
    if (!sessionId) {
      addLog('error', 'Please create a session first');
      return;
    }
    
    if (!browserUrl) {
      addLog('error', 'Please enter a URL');
      return;
    }
    
    let url = browserUrl;
    if (!url.startsWith('http://') && !url.startsWith('https://')) {
      url = 'https://' + url;
    }
    
    setIsLoading(true);
    addLog('info', `Navigating to: ${url}`);
    
    try {
      const response = await navigate(sessionId, url);
      if (response.success) {
        setBrowserUrl(response.url);
        setBrowserTitle(response.title || '');
        addLog('success', 'Navigation successful');
        await refreshScreenshot(sessionId);
      } else {
        addLog('error', `Navigation failed: ${response.error}`);
      }
    } catch (error) {
      addLog('error', `Navigation error: ${error.message}`);
    } finally {
      setIsLoading(false);
    }
  };

  // Execute quick action
  const handleQuickAction = async (actionType) => {
    if (!sessionId) {
      addLog('error', 'Please create a session first');
      return;
    }
    
    addLog('info', `Executing action: ${actionType}`);
    
    try {
      await executeAction(sessionId, { action_type: actionType });
      await refreshScreenshot(sessionId);
    } catch (error) {
      addLog('error', `Action failed: ${error.message}`);
    }
  };

  // Execute AI task
  const handleExecuteTask = async () => {
    if (!sessionId) {
      addLog('error', 'Please create a session first');
      return;
    }
    
    if (!instruction.trim()) {
      addLog('error', 'Please enter a task instruction');
      return;
    }
    
    setIsLoading(true);
    addLog('info', `Executing task: ${instruction}`);
    setTaskResult(null);
    
    try {
      const response = await executeTask(sessionId, instruction, {
        maxSteps: 20,
        saveScreenshots: true,
        extractContent: true
      });
      
      setTaskResult(response);
      
      if (response.status === 'completed') {
        addLog('success', 'Task completed');
        if (response.final_result) {
          addLog('info', `Result: ${response.final_result.substring(0, 200)}...`);
        }
      } else {
        addLog('error', `Task failed: ${response.error || 'Unknown error'}`);
      }
      
      await refreshScreenshot(sessionId);
      
    } catch (error) {
      addLog('error', `Task execution failed: ${error.message}`);
    } finally {
      setIsLoading(false);
    }
  };

  // Close session
  const handleCloseSession = async () => {
    if (!sessionId) return;
    
    addLog('info', 'Closing session...');
    
    try {
      await closeSession(sessionId);
      cleanup();
      setSessionId(null);
      setScreenshot(null);
      setBrowserUrl('');
      setBrowserTitle('');
      setIsConnected(false);
      setTaskResult(null);
      addLog('success', 'Session closed');
    } catch (error) {
      addLog('error', `Failed to close session: ${error.message}`);
    }
  };

  // Format log level
  const getLogLevelIcon = (level) => {
    switch (level) {
      case 'success': return '✅';
      case 'error': return '❌';
      case 'warning': return '⚠️';
      default: return 'ℹ️';
    }
  };

  return (
    <div className="app">
      {/* Header */}
      <header className="app-header">
        <div className="header-left">
          <h1>🌐 Cloud Nano Browser</h1>
          <span className={`status-badge ${isConnected ? 'connected' : 'disconnected'}`}>
            {isConnected ? 'Connected' : 'Disconnected'}
          </span>
        </div>
        <div className="header-right">
          {sessionId && (
            <span className="session-id">Session: {sessionId}</span>
          )}
        </div>
      </header>

      <main className="app-main">
        {/* Left Control Panel */}
        <aside className="control-panel">
          {/* URL Navigation */}
          <section className="panel-section">
            <h3>🔗 Navigation</h3>
            <div className="input-group">
              <input
                type="text"
                value={browserUrl}
                onChange={(e) => setBrowserUrl(e.target.value)}
                placeholder="Enter URL (e.g., example.com)"
                disabled={!sessionId || isLoading}
              />
              <button 
                onClick={handleNavigate}
                disabled={!sessionId || isLoading}
                className="btn-primary"
              >
                Go
              </button>
            </div>
          </section>

          {/* Session Management */}
          <section className="panel-section">
            <h3>📂 Session</h3>
            {!sessionId ? (
              <button 
                onClick={() => handleCreateSession()}
                disabled={isLoading}
                className="btn-primary btn-large"
              >
                {isLoading ? 'Creating...' : '🚀 New Session'}
              </button>
            ) : (
              <button 
                onClick={handleCloseSession}
                className="btn-danger"
              >
                🛑 Close Session
              </button>
            )}
          </section>

          {/* Quick Actions */}
          <section className="panel-section">
            <h3>⚡ Quick Actions</h3>
            <div className="quick-actions">
              {quickActions.map((action) => (
                <button
                  key={action.action}
                  onClick={() => handleQuickAction(action.action)}
                  disabled={!sessionId || isLoading}
                  className="quick-action-btn"
                  title={action.name}
                >
                  <span className="action-icon">{action.icon}</span>
                  <span className="action-name">{action.name}</span>
                </button>
              ))}
            </div>
          </section>

          {/* AI Task Execution */}
          <section className="panel-section">
            <h3>🤖 AI Task Execution</h3>
            <textarea
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
              placeholder="Enter natural language instruction, e.g., 'Search for trending GitHub projects'"
              disabled={!sessionId || isLoading}
              rows={4}
            />
            <button 
              onClick={handleExecuteTask}
              disabled={!sessionId || !instruction.trim() || isLoading}
              className="btn-primary"
            >
              {isLoading ? 'Executing...' : '▶️ Execute Task'}
            </button>
          </section>

          {/* Task Result */}
          {taskResult && (
            <section className="panel-section task-result">
              <h3>📊 Task Result</h3>
              <div className="result-info">
                <p><strong>Status:</strong> {taskResult.status}</p>
                <p><strong>Steps:</strong> {taskResult.current_step}/{taskResult.total_steps}</p>
                {taskResult.final_result && (
                  <div className="result-content">
                    <strong>Content:</strong>
                    <p>{taskResult.final_result.substring(0, 300)}...</p>
                  </div>
                )}
                {taskResult.error && (
                  <p className="error"><strong>Error:</strong> {taskResult.error}</p>
                )}
              </div>
            </section>
          )}
        </aside>

        {/* Main Content Area */}
        <div className="main-content">
          {/* Browser View */}
          <section className="browser-view">
            <div className="browser-toolbar">
              <div className="url-display">
                <span className="url-label">URL:</span>
                <span className="url-value" title={browserUrl}>
                  {browserUrl || 'Not loaded'}
                </span>
              </div>
              <div className="title-display">
                <span className="title-label">Title:</span>
                <span className="title-value">{browserTitle || '-'}</span>
              </div>
            </div>
            
            <div className="screenshot-container">
              {screenshot ? (
                <img 
                  ref={screenshotRef}
                  src={screenshot} 
                  alt="Browser screenshot" 
                  className="browser-screenshot"
                />
              ) : (
                <div className="screenshot-placeholder">
                  {sessionId ? (
                    <p>Waiting for browser to load...</p>
                  ) : (
                    <div className="placeholder-content">
                      <p className="placeholder-icon">🌐</p>
                      <p>Create a session to start browsing</p>
                    </div>
                  )}
                </div>
              )}
            </div>
          </section>

          {/* Logs Panel */}
          <section className="logs-panel">
            <div className="logs-header">
              <h3>📋 Execution Logs</h3>
              <button 
                onClick={() => setLogs([])}
                className="btn-small"
              >
                Clear
              </button>
            </div>
            <div className="logs-container">
              {logs.length === 0 ? (
                <p className="logs-empty">No logs yet</p>
              ) : (
                logs.map((log, index) => (
                  <div key={index} className={`log-entry log-${log.level}`}>
                    <span className="log-time">{log.timestamp}</span>
                    <span className="log-icon">{getLogLevelIcon(log.level)}</span>
                    {log.agent && <span className="log-agent">[{log.agent}]</span>}
                    <span className="log-message">{log.message}</span>
                  </div>
                ))
              )}
              <div ref={logsEndRef} />
            </div>
          </section>
        </div>
      </main>

      {/* Footer */}
      <footer className="app-footer">
        <p>Cloud Nano Browser v1.0.0 - Cloud-based Browser Automation Platform powered by Playwright + AI</p>
      </footer>
    </div>
  );
}

export default App;
