# Render Deployment Guide for Cloud Nano Browser

## Overview

This guide provides step-by-step instructions to deploy Cloud Nano Browser on Render.com for free.

## Prerequisites

1. **GitHub Account** - Your code must be in a GitHub repository
2. **Render Account** - Sign up at [render.com](https://render.com)
3. **API Keys** - Get API keys from:
   - [Google Gemini API](https://aistudio.google.com/app/apikey)
   - [OpenRouter](https://openrouter.ai/keys)

## Step 1: Push Code to GitHub

```bash
# Navigate to your project directory
cd cloud_nano_browser

# Initialize git (if not already done)
git init
git add .
git commit -m "Prepare for Render deployment"

# Create repository on GitHub and push
git remote add origin https://github.com/YOUR_USERNAME/cloud-nano-browser.git
git branch -M main
git push -u origin main
```

## Step 2: Configure Environment Variables

Create a `.env` file in the `backend` directory:

```bash
cd backend
cp .env.example .env
```

Edit `.env` and add your API keys:

```env
# Required for AI features
GEMINI_API_KEY=your_gemini_api_key_here
OPENROUTER_API_KEY=your_openrouter_api_key_here

# Optional configuration
DEBUG=false
LOG_LEVEL=INFO
```

## Step 3: Create Render Web Service

### Option A: Using Render Dashboard

1. **Log in to Render** - Go to [dashboard.render.com](https://dashboard.render.com)

2. **Create New Web Service**
   - Click "New +" button
   - Select "Web Service"

3. **Connect GitHub Repository**
   - Click "Connect GitHub"
   - Select your `cloud-nano-browser` repository
   - Click "Connect"

4. **Configure the Service**
   
   **Basic Settings:**
   - Name: `cloud-nano-browser` (or any name you prefer)
   - Environment: `Python`
   - Region: Choose closest to your users
   - Branch: `main`

   **Build & Deploy Settings:**
   - Build Command: 
     ```
     pip install -r backend/requirements.txt
     ```
   - Start Command:
     ```
     cd backend && python start.py
     ```

   **Plan Selection:**
   - Select "Free" tier

5. **Add Environment Variables**
   
   Scroll down to "Environment Variables" section and add:
   
   | Key | Value |
   |-----|-------|
   | `GEMINI_API_KEY` | `your_gemini_api_key` |
   | `OPENROUTER_API_KEY` | `your_openrouter_api_key` |
   | `PYTHON_VERSION` | `3.11` |
   | `PORT` | `8000` |

6. **Create Web Service**
   - Click "Create Web Service"
   - Wait for deployment to complete

### Option B: Using render.yaml (Automatic Deployment)

1. Push the `render.yaml` file to your repository
2. In Render dashboard, click "New +"
3. Select "Blueprint" or "From yaml file"
4. Connect your repository
5. Render will automatically create the service

## Step 4: Verify Deployment

Once deployment completes:

1. **Check Build Logs**
   - Click on your service in Render dashboard
   - Go to "Logs" tab
   - Look for successful startup messages

2. **Test the API**
   - Visit: `https://your-service-name.onrender.com/api/health`
   - You should see a JSON response with status

3. **Check API Documentation**
   - Visit: `https://your-service-name.onrender.com/docs`
   - You should see FastAPI interactive documentation

## Step 5: Deploy Frontend (Optional)

### Deploy Frontend on Vercel

1. Go to [Vercel](https://vercel.com)
2. Click "Add New Project"
3. Import your GitHub repository
4. Configure:
   - Framework Preset: `Vite`
   - Build Command: `npm run build`
   - Output Directory: `dist`
5. Add environment variable:
   - `VITE_API_URL`: `https://your-render-service.onrender.com`
6. Deploy

### Configure CORS for Frontend

In Render dashboard, add to Environment Variables:

```
CORS_ORIGINS=https://your-vercel-frontend.vercel.app
```

Then redeploy the backend service.

## Troubleshooting Common Issues

### Issue: "gunicorn: command not found"

**Solution:**
- Use the updated start command: `cd backend && python start.py`
- Or use: `uvicorn main:app --host 0.0.0.0 --port $PORT`

### Issue: Playwright Browser Not Found

**Solution:**
- The free tier may not support Playwright browser installation
- Consider using a paid tier or a different hosting platform
- Alternatively, use a mock mode without actual browser automation

### Issue: Application Crashes on Startup

**Check:**
1. Environment variables are set correctly
2. API keys are valid
3. No syntax errors in logs

**View Logs:**
- Go to Render dashboard
- Select your service
- Check "Logs" tab

### Issue: Memory Limit Exceeded

**Solution:**
- Free tier has 512MB memory limit
- Consider upgrading to a paid tier
- Optimize memory usage in the application

## Managing Your Deployment

### View Logs
```bash
# In Render dashboard
Service → Logs tab
```

### Restart Service
```bash
# In Render dashboard
Service → Settings → Restart
```

### Update Environment Variables
```bash
# In Render dashboard
Service → Environment Variables → Add/Edit
```

### Redeploy After Code Changes
```bash
# Git push will automatically trigger redeploy
git add .
git commit -m "Your update message"
git push origin main
```

## Estimated Cost

| Service | Free Tier |
|---------|-----------|
| Render Web Service | Free (750 hours/month) |
| Vercel Frontend | Free (unlimited) |
| **Total** | **$0/month** |

## Limitations of Free Tier

- **Render**: Service sleeps after 15 minutes of inactivity (takes ~30 seconds to wake)
- **Browser Automation**: May not work reliably due to resource constraints
- **Cold Starts**: Initial requests may be slow

## Alternative: Railway Deployment

If Render doesn't work well for browser automation, try [Railway](https://railway.app):

1. Connect GitHub repository
2. Add environment variables
3. Deploy with: `python backend/start.py`

Railway provides $5/month credit which is usually sufficient for this application.

## Security Notes

1. **Never commit API keys** to GitHub
2. **Use environment variables** for all secrets
3. **Rotate API keys** if compromised
4. **Monitor usage** to avoid unexpected charges

## Support

If you encounter issues:
1. Check Render's [troubleshooting guide](https://render.com/docs/troubleshooting-deploys)
2. Review application logs in Render dashboard
3. Search for solutions in the application's issues
