# Cloud Nano Browser Automation System

## Project Overview

Cloud Nano Browser is a cloud-based browser automation platform that replicates the nano browser chrome extension architecture. It provides web automation capabilities through API calls and integrates AI (Gemini/OpenRouter) for intelligent task execution.

## Core Features

### 1. Browser Control
- Launch and manage headless browser instances (Playwright/Chromium)
- Support for multiple concurrent sessions
- Remote debugging port (9222) integration
- User data persistence

### 2. AI Agent System
- **Planner Agent**: Decomposes natural language instructions into executable steps
- **Navigator Agent**: Converts steps into specific browser operations
- **Validator Agent**: Verifies operation results and confirms task completion
- **System Agent**: Error handling and state management

### 3. API Endpoints
- `POST /api/sessions` - Create new session
- `GET /api/sessions/{session_id}` - Get session status
- `POST /api/sessions/{session_id}/navigate` - Navigate to URL
- `POST /api/sessions/{session_id}/execute` - Execute task
- `GET /api/sessions/{session_id}/screenshot` - Get screenshot
- `DELETE /api/sessions/{session_id}` - Close session

### 4. WebSocket Real-time Communication
- Real-time task log streaming
- Agent thought process real-time display
- Screenshot streaming
- Execution status real-time updates

## Technical Architecture

### Backend (Python/FastAPI)
```
backend/
├── main.py              # FastAPI main application entry
├── browser_manager.py   # Browser instance management
├── agents.py           # AI agent system
├── models.py           # Pydantic data models
├── services.py         # Business logic services
├── config.py           # Configuration file
└── requirements.txt    # Python dependencies
```

### Frontend (React + TypeScript)
```
frontend/
├── src/
│   ├── components/     # React components
│   ├── hooks/         # Custom hooks
│   ├── services/      # API services
│   ├── styles/        # Style files
│   └── App.jsx        # Main application
└── package.json       # Project configuration
```

## Quick Start

### 1. Install Dependencies

```bash
# Backend dependencies
pip install -r backend/requirements.txt

# Frontend dependencies
cd frontend
npm install
```

### 2. Configure Environment Variables

```bash
# Copy environment variable template
cp backend/.env.example backend/.env

# Edit configuration
# GEMINI_API_KEY=your_gemini_api_key
# OPENROUTER_API_KEY=your_openrouter_api_key
```

### 3. Start Services

```bash
# Start backend (default port 8000)
cd backend
python main.py

# Start frontend development server
cd frontend
npm run dev
```

### 4. Access Application

- Frontend Interface: http://localhost:5173
- API Documentation: http://localhost:8000/docs

## API Usage Examples

### Create Session and Execute Task

```bash
# 1. Create new session
curl -X POST "http://localhost:8000/api/sessions" \
  -H "Content-Type: application/json" \
  -d '{"browser_config": {"headless": true}}'

# 2. Execute automation task
curl -X POST "http://localhost:8000/api/sessions/{session_id}/execute" \
  -H "Content-Type: application/json" \
  -d '{
    "instruction": "Go to example.com and click the first link",
    "max_steps": 10
  }'

# 3. Get screenshot
curl "http://localhost:8000/api/sessions/{session_id}/screenshot" \
  --output screenshot.png
```

### WebSocket Real-time Connection

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/sessions/{session_id}');

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log('Agent thought:', data.thought);
  console.log('Current URL:', data.url);
  console.log('Screenshot:', data.screenshot);
};
```

## Agent System Details

### Task Execution Flow

```
User Instruction → Planner → Step List → Navigator → Browser Action → Validator → Result Verification
                                                      ↓
                                              Screenshot/Content Extraction
                                                      ↓
                                               System Agent → Response
```

### Available Browser Operations

1. **Navigation Operations**
   - `goto(url)`: Visit specified URL
   - `back()`: Go back to previous page
   - `forward()`: Go forward one page
   - `reload()`: Refresh page

2. **Interaction Operations**
   - `click(selector)`: Click element
   - `fill(selector, text)`: Fill input field
   - `type(selector, text)`: Keyboard input
   - `hover(selector)`: Hover over element
   - `scroll(direction)`: Scroll page

3. **Content Extraction**
   - `get_text(selector)`: Get element text
   - `get_html(selector)`: Get element HTML
   - `get_screenshot()`: Get page screenshot
   - `get_dom_tree()`: Get DOM tree structure

### AI Model Configuration

Supports multiple AI models:

1. **Google Gemini**
   ```python
   AGENT_MODEL = "gemini-2.0-flash-exp"
   ```

2. **OpenRouter (Multi-model Routing)**
   ```python
   AGENT_MODEL = "openrouter/google/gemini-2.0-flash-exp"
   AGENT_MODEL = "openrouter/anthropic/claude-sonnet-4-20250514"
   ```

## Advanced Features

### 1. Task History Management
- Automatically save execution history
- Support task replay
- Favorite commands storage

### 2. Multi-language Support
- English (default)
- Simplified Chinese
- Brazilian Portuguese

### 3. Error Handling
- Intelligent retry mechanism
- Graceful degradation
- Detailed error logs

### 4. Security
- Sandboxed browser environment
- Resource access restrictions
- Operation audit logs

## Development Guide

### Adding New Browser Operations

1. Add new method in `browser_manager.py`
2. Register in the operation mapping in `agents.py`
3. Update documentation and examples

### Custom Agent Prompts

Modify the prompt templates in `agents.py` to customize agent behavior:

```python
PLANNER_PROMPT = """You are a task planning expert...
"""
```

### Extending Frontend Components

1. Add new components in `src/components/`
2. Add API calls in `src/services/api.js`
3. Update main application state management

## Deployment Instructions

### Docker Deployment

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY backend/ .
RUN pip install -r requirements.txt

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Production Configuration

```bash
# Use gunicorn with multiple processes
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

## Contributing Guidelines

1. Fork the project
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

## License

MIT License - See LICENSE file for details

## Contact

- Project URL: https://github.com/your-repo/cloud-nano-browser
- Issue Reporting: https://github.com/your-repo/cloud-nano-browser/issues
