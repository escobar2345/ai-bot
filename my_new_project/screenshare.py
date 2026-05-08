#!/usr/bin/env python3
"""
Real-Time Screen Sharing Module
Captures screen and streams it via HTTP server
Can be imported and used as a module or run standalone
"""

import io
import time
import threading
import logging
from typing import Optional
from flask import Flask, Response, render_template_string
from PIL import ImageGrab, Image

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Flask app will be created lazily when ScreenShareServer is instantiated
app = None

# HTML template for viewing the screen stream
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Screen Share - AI Trading Assistant</title>
    <style>
        body {
            margin: 0;
            padding: 20px;
            background: #1a1a1a;
            display: flex;
            flex-direction: column;
            align-items: center;
            font-family: Arial, sans-serif;
        }
        h1 {
            color: #fff;
            margin-bottom: 20px;
        }
        .status {
            color: #4CAF50;
            font-weight: bold;
            margin-bottom: 10px;
        }
        img {
            max-width: 95vw;
            max-height: 85vh;
            border: 2px solid #444;
            border-radius: 8px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.3);
        }
        .info {
            color: #888;
            margin-top: 10px;
            font-size: 14px;
        }
        .controls {
            margin-top: 20px;
            text-align: center;
        }
        .controls button {
            background: #4CAF50;
            color: white;
            border: none;
            padding: 10px 20px;
            text-align: center;
            text-decoration: none;
            display: inline-block;
            font-size: 16px;
            margin: 4px 2px;
            cursor: pointer;
            border-radius: 4px;
        }
        .controls button:hover {
            background: #45a049;
        }
    </style>
</head>
<body>
    <h1>🖥️ AI Trading Assistant - Screen Share</h1>
    <div class="status">🟢 Live Screen Capture Active</div>
    <img src="{{ url_for('video_feed') }}" alt="Screen Stream">
    <div class="info">Real-time screen capture for AI analysis • Frame rate: 10 FPS</div>
    <div class="controls">
        <button onclick="location.reload()">Refresh View</button>
        <button onclick="window.open('/capture', '_blank')">Single Capture</button>
    </div>
</body>
</html>
"""

class ScreenShareServer:
    """Screen sharing server that can be controlled programmatically"""
    
    def __init__(self, host='0.0.0.0', port=5000, frame_rate=10, quality=75):
        global app
        
        self.host = host
        self.port = port
        self.frame_rate = frame_rate
        self.quality = quality
        self.capture_thread = None
        self.is_running = False
        self.server_thread = None
        
        # Create Flask app only when ScreenShareServer is initialized
        if app is None:
            app = Flask(__name__)
        
        # Register routes
        self._register_routes()
        
    def _register_routes(self):
        """Register Flask routes"""
        @app.route('/')
        def index():
            """Render the viewer page"""
            return render_template_string(HTML_TEMPLATE)

        @app.route('/video_feed')
        def video_feed():
            """Video streaming route"""
            return Response(self.generate_frames(),
                          mimetype='multipart/x-mixed-replace; boundary=frame')

        @app.route('/capture')
        def single_capture():
            """Single screenshot endpoint for AI analysis"""
            try:
                screenshot = ImageGrab.grab()
                img_io = io.BytesIO()
                screenshot.save(img_io, 'JPEG', quality=self.quality, optimize=True)
                img_io.seek(0)
                
                return Response(img_io.read(),
                              mimetype='image/jpeg')
            except Exception as e:
                logger.error(f"Error capturing single frame: {e}")
                return "Capture failed", 500

        @app.route('/status')
        def status():
            """Server status endpoint"""
            return {
                'status': 'running' if self.is_running else 'stopped',
                'host': self.host,
                'port': self.port,
                'frame_rate': self.frame_rate,
                'quality': self.quality
            }

    def generate_frames(self):
        """Generate screen capture frames"""
        while self.is_running:
            try:
                # Capture the screen
                screenshot = ImageGrab.grab()
                
                # Convert to JPEG
                img_io = io.BytesIO()
                screenshot.save(img_io, 'JPEG', quality=self.quality, optimize=True)
                img_io.seek(0)
                
                # Yield frame in multipart format
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + img_io.read() + b'\r\n')
                
                # Control frame rate
                time.sleep(1.0 / self.frame_rate)
                
            except Exception as e:
                logger.error(f"Error capturing screen: {e}")
                time.sleep(1)

    def start(self, debug=False):
        """Start the screen sharing server"""
        if self.is_running:
            logger.warning("Screen share server is already running")
            return
            
        self.is_running = True
        logger.info(f"Starting screen share server on {self.host}:{self.port}")
        
        # Start Flask server in a separate thread
        self.server_thread = threading.Thread(
            target=lambda: app.run(
                host=self.host, 
                port=self.port, 
                debug=debug, 
                threaded=True,
                use_reloader=False  # Prevent double startup in debug mode
            ),
            daemon=True
        )
        self.server_thread.start()
        
        logger.info(f"🌐 Screen share available at:")
        logger.info(f"   • Local:    http://{self.host}:{self.port}")
        logger.info(f"   • Network:  http://<your-ip>:{self.port}")
        logger.info(f"   • Single capture: http://{self.host}:{self.port}/capture")

    def stop(self):
        """Stop the screen sharing server"""
        if not self.is_running:
            return
            
        self.is_running = False
        logger.info("Stopping screen share server...")
        
        # Note: Flask server shutdown is handled by the main thread
        # In a real implementation, you might need to use a more sophisticated shutdown mechanism

    def get_screenshot(self) -> Optional[Image.Image]:
        """Get a single screenshot for AI analysis"""
        try:
            return ImageGrab.grab()
        except Exception as e:
            logger.error(f"Error capturing screenshot: {e}")
            return None
    
    def get_screenshot_bytes(self) -> Optional[bytes]:
        """Get a single screenshot as bytes for AI analysis"""
        try:
            screenshot = ImageGrab.grab()
            img_io = io.BytesIO()
            screenshot.save(img_io, 'JPEG', quality=self.quality, optimize=True)
            img_io.seek(0)
            return img_io.read()
        except Exception as e:
            logger.error(f"Error capturing screenshot bytes: {e}")
            return None

    def get_server_url(self) -> str:
        """Get the server URL"""
        return f"http://{self.host}:{self.port}"

def main():
    """Main function to start the server standalone"""
    print("=" * 60)
    print("🖥️  SCREEN SHARING SERVER")
    print("=" * 60)
    
    # Create and start server
    server = ScreenShareServer()
    server.start()
    
    print("\n📡 Server started successfully!")
    print(f"\n🌐 Access the screen share at:")
    print(f"   • Local:    http://localhost:{server.port}")
    print(f"   • Network:  http://<your-ip>:{server.port}")
    print(f"   • Single capture: http://<your-ip>:{server.port}/capture")
    print(f"   • Status:   http://<your-ip>:{server.port}/status")
    
    print("\n💡 Tips:")
    print("   • Share the network URL with others on your network")
    print("   • Use /capture endpoint for single screenshots")
    print("   • Use /status endpoint to check server status")
    print("   • Press Ctrl+C to stop the server")
    print("   • Frame rate: 10 FPS, Quality: 75%")
    
    print("\n" + "=" * 60 + "\n")
    
    try:
        # Keep the main thread alive
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n🛑 Stopping server...")
        server.stop()
        print("👋 Server stopped")

if __name__ == '__main__':
    main()
