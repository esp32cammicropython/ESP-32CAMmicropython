"""
Setup Wizard App: Captive portal for initial configuration.

Now includes configuration for Webhooks and MQTT so the device is 
fully ready to use immediately after the wizard.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import machine
import json
import time
from esp32cam import get_logger
from esp32cam.wifi import WiFiManager
from esp32cam.httpd import HTTPServer
from esp32cam.dns import CaptiveDNS

log = get_logger("setup")

HTML_SETUP = """<!DOCTYPE html>
<html>
<head>
    <title>ESP32-CAM Setup</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: sans-serif; max-width: 500px; margin: 20px auto; padding: 15px; background: #f4f4f9; }
        .card { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        h1 { color: #333; margin-top: 0; text-align: center; }
        h3 { color: #555; border-bottom: 1px solid #eee; padding-bottom: 5px; margin-top: 20px; }
        label { display: block; margin-top: 15px; font-weight: bold; color: #555; font-size: 0.9em; }
        input, select { width: 100%; padding: 10px; margin-top: 5px; box-sizing: border-box; border: 1px solid #ccc; border-radius: 4px; font-size: 14px; }
        button { width: 100%; padding: 15px; background: #28a745; color: white; border: none; border-radius: 5px; font-size: 16px; margin-top: 25px; cursor: pointer; font-weight: bold; }
        button:hover { background: #218838; }
        .note { font-size: 0.8em; color: #888; margin-top: 5px; }
    </style>
</head>
<body>
    <div class="card">
        <h1>ESP32-CAM Setup</h1>
        <p style="text-align:center; color:#666;">Configure your device to connect to your network.</p>
        
        <form action="/api/setup" method="POST">
            <h3>1. WiFi Connection</h3>
            <label>WiFi Network Name (SSID):</label>
            <input type="text" name="ssid" required placeholder="MyHomeWiFi">
            
            <label>WiFi Password:</label>
            <input type="password" name="password" required>
            
            <h3>2. Application Mode</h3>
            <label>What will this camera do?</label>
            <select name="mode">
                <option value="streamer">Live Streamer (Always on)</option>
                <option value="doorbell">Smart Doorbell (Wake on button)</option>
                <option value="motion">Motion Detection (Security)</option>
                <option value="tank_monitor">Tank Monitor (Periodic)</option>
            </select>
            
            <h3>3. Notifications (Optional)</h3>
            <label>Webhook URL (for alerts):</label>
            <input type="text" name="webhook_url" placeholder="http://192.168.1.50:8000/">
            <div class="note">Note: Use http://, https:// is not supported yet.</div>
            
            <label>MQTT Broker IP/URL:</label>
            <input type="text" name="mqtt_broker" placeholder="192.168.1.100 or test.mosquitto.org">
            
            <div style="display:flex; gap:10px;">
                <div style="flex:1;">
                    <label>Port:</label>
                    <input type="number" name="mqtt_port" value="1883">
                </div>
                <div style="flex:2;">
                    <label>Topic Prefix:</label>
                    <input type="text" name="mqtt_prefix" value="home/esp32cam">
                </div>
            </div>
            
            <button type="submit">Save & Connect</button>
        </form>
    </div>
</body>
</html>"""

HTML_SUCCESS = """<!DOCTYPE html>
<html>
<head>
    <title>Setup Complete</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: sans-serif; max-width: 500px; margin: 40px auto; padding: 15px; text-align: center; background: #f4f4f9; }
        .card { background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        h1 { color: #28a745; }
    </style>
</head>
<body>
    <div class="card">
        <h1>Setup Complete!</h1>
        <p>Configuration saved. The device is now rebooting and connecting to your WiFi.</p>
        <p>You can close this window and connect to your normal network to access the device.</p>
    </div>
</body>
</html>"""


def _url_decode(s):
    """Basic URL decode for MicroPython."""
    res = s.replace('+', ' ')
    i = 0
    while i < len(res):
        if res[i] == '%' and i + 2 < len(res):
            try:
                hex_val = int(res[i+1:i+3], 16)
                res = res[:i] + chr(hex_val) + res[i+3:]
            except ValueError:
                pass
        i += 1
    return res


class SetupHTTPServer(HTTPServer):
    def _handle_get(self, client_socket, path):
        if path == '/' or path.startswith('/generate_204') or path.startswith('/hotspot-detect') or path.startswith('/connectivitycheck'):
            self._send_html(client_socket, HTML_SETUP)
        else:
            self._send_response(client_socket, 404, "Not Found")

    def _handle_post(self, client_socket, path, request):
        if path == '/api/setup':
            self._handle_setup_save(client_socket, request)
        else:
            self._send_response(client_socket, 404, "Not Found")

    def _handle_setup_save(self, client_socket, request):
        try:
            body = request.split('\r\n\r\n', 1)[1] if '\r\n\r\n' in request else ""
            data = {}
            for pair in body.split('&'):
                if '=' in pair:
                    k, v = pair.split('=', 1)
                    data[k] = _url_decode(v)
            
            ssid = data.get('ssid', '')
            password = data.get('password', '')
            mode = data.get('mode', 'streamer')
            
            log.info("Saving config: SSID=%s, Mode=%s", ssid, mode)
            
            # Load existing config or create new
            try:
                with open('/config.json', 'r') as f:
                    cfg = json.load(f)
            except Exception:
                cfg = {}
            
            # 1. Update WiFi
            if 'wifi' not in cfg: cfg['wifi'] = {}
            if 'sta' not in cfg['wifi']: cfg['wifi']['sta'] = {}
            cfg['wifi']['mode'] = 'sta'
            cfg['wifi']['sta']['ssid'] = ssid
            cfg['wifi']['sta']['password'] = password
            
            # 2. Update App Mode
            if 'app' not in cfg: cfg['app'] = {}
            cfg['app']['mode'] = mode
            
            # 3. Update Webhook (if provided)
            webhook_url = data.get('webhook_url', '')
            if webhook_url:
                if 'webhook' not in cfg: cfg['webhook'] = {}
                cfg['webhook']['enabled'] = True
                cfg['webhook']['url'] = webhook_url
            
            # 4. Update MQTT (if provided)
            mqtt_broker = data.get('mqtt_broker', '')
            if mqtt_broker:
                if 'mqtt' not in cfg: cfg['mqtt'] = {}
                cfg['mqtt']['enabled'] = True
                cfg['mqtt']['broker'] = mqtt_broker
                cfg['mqtt']['port'] = int(data.get('mqtt_port', 1883))
                cfg['mqtt']['topic_prefix'] = data.get('mqtt_prefix', 'home/esp32cam')
            
            # Save config
            with open('/config.json', 'w') as f:
                json.dump(cfg, f)
                
            self._send_html(client_socket, HTML_SUCCESS)
            
            time.sleep(2)
            machine.reset()
            
        except Exception as e:
            log.error("Setup save failed: %s", e)
            self._send_response(client_socket, 500, "Failed to save configuration")


def run(cfg):
    log.info("=== Setup Wizard Starting ===")
    
    wifi = WiFiManager()
    wifi.start_ap("ESP32CAM-SETUP", password="")
    
    ip = wifi.get_ip()
    log.info("AP started. IP: %s", ip)
    
    dns = CaptiveDNS(ip)
    dns.start()
    log.info("Captive DNS started")
    
    server = SetupHTTPServer(config=cfg)
    server.start(80)
    
    log.info("========================================")
    log.info(" Connect a device to WiFi: ESP32CAM-SETUP")
    log.info(" The setup page should pop up automatically.")
    log.info(" If not, open: http://%s/", ip)
    log.info("========================================")
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Shutting down...")
    finally:
        server.stop()
        dns.stop()
        wifi.stop()