#!/usr/bin/env python3
"""
Cloud Nano Browser - Startup Script
This script handles deployment and startup for various platforms (Render, Railway, etc.)
"""

import subprocess
import sys
import os


def install_playwright_browsers():
    """Install Playwright browsers for the deployment platform"""
    print("Installing Playwright browsers...")
    try:
        # Try to install chromium browser
        result = subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            capture_output=True,
            text=True,
            timeout=120
        )
        if result.returncode == 0:
            print("Playwright Chromium installed successfully!")
        else:
            print(f"Warning: Could not install Chromium: {result.stderr}")
    except subprocess.TimeoutExpired:
        print("Warning: Playwright browser installation timed out")
    except Exception as e:
        print(f"Warning: Failed to install Playwright browsers: {e}")


def check_environment():
    """Check if required environment is configured"""
    print("Checking environment...")
    
    # Check for API keys
    gemini_key = os.environ.get('GEMINI_API_KEY', '')
    openrouter_key = os.environ.get('OPENROUTER_API_KEY', '')
    
    if not gemini_key and not openrouter_key:
        print("⚠️  WARNING: No API keys found!")
        print("   Please set GEMINI_API_KEY or OPENROUTER_API_KEY")
        print("   The app will run in mock mode without AI capabilities")
    else:
        print("✓ API keys configured")
    
    # Check for port
    port = os.environ.get('PORT', '8000')
    print(f"✓ Port configured: {port}")


def run_server():
    """Run the FastAPI server with uvicorn"""
    import uvicorn
    
    # Get configuration
    host = os.environ.get('HOST', '0.0.0.0')
    port = int(os.environ.get('PORT', '8000'))
    debug = os.environ.get('DEBUG', 'false').lower() == 'true'
    
    # Configure uvicorn
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=debug,
        log_level="info"
    )


def main():
    """Main entry point"""
    print("=" * 60)
    print("Cloud Nano Browser - Starting Up")
    print("=" * 60)
    
    # Check environment
    check_environment()
    
    # Install Playwright browsers (for new deployments)
    # Uncomment the line below if browsers are not pre-installed
    # install_playwright_browsers()
    
    print("\nStarting server...")
    run_server()


if __name__ == "__main__":
    main()
