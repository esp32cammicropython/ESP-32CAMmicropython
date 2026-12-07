"""
Lightweight HTTP server for ESP32-CAM.

Provides MJPEG streaming, snapshot capture, REST API, SD gallery, 
OTA file uploading, Web-Based Settings Page, Battery Monitoring,
and System Diagnostics Dashboard.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import socket
import os
import gc
import json
import time
import machine
from .log import get_logger

log = get_logger("httpd")


class HTTPError(Exception):
    """HTTP server error."""
    pass


class HTTPServer:
    """
    Lightweight HTTP server for ESP32-CAM.
    """

    def __init__(self, camera=None, led=None, config=None, battery=None, diagnostics=None):
        self.camera = camera
        self.led = led
        self.config = config
        self.battery = battery
        self.diagnostics = diagnostics
        self._server_socket = None
        self._running = False
        self._port = 80

    def start(self, port=80):
        if self._running:
            log.warning("Server already running")
            return

        self._port = port
        self._server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server_socket.bind(('0.0.0.0', port))
        self._server_socket.listen(5)

        try:
            self._server_socket.settimeout(1.0)
        except Exception:
            pass

        self._running = True
        log.info("HTTP server started on port %d", port)

    def serve_forever(self):
        log.info("Serving requests...")

        while self._running:
            try:
                client_socket, addr = self._server_socket.accept()
                log.debug("Connection from %s", addr)
                self._handle_client(client_socket)

            except OSError as e:
                if e.args and len(e.args) > 0 and e.args[0] in (116, 11, 110):
                    continue
                else:
                    log.error("Server OSError: %s", e)
                    time.sleep(0.1)
            except Exception as e:
                log.error("Server error: %s", e)
                time.sleep(0.1)

    def stop(self):
        self._running = False
        if self._server_socket:
            try:
                self._server_socket.close()
            except Exception as e:
                log.error("Failed to close server socket: %s", e)
            self._server_socket = None
        log.info("HTTP server stopped")

    def _handle_client(self, client_socket):
        try:
            try:
                client_socket.settimeout(5.0)
            except Exception:
                pass

            raw_data = client_socket.recv(4096)
            try:
                request = raw_data.decode('utf-8')
            except Exception:
                request = raw_data.decode('latin-1')
                
            if not request:
                return

            lines = request.split('\n')
            if not lines:
                return

            request_line = lines[0]
            parts = request_line.split(' ')
            if len(parts) < 2:
                return

            method = parts[0]
            path = parts[1]

            log.debug("%s %s", method, path)

            if method == 'GET':
                self._handle_get(client_socket, path)
            elif method == 'POST':
                self._handle_post(client_socket, path, request)
            else:
                self._send_response(client_socket, 405, "Method Not Allowed")

        except OSError as e:
            log.debug("Client handler OSError (likely disconnect): %s", e)
        except Exception as e:
            log.error("Client handler error: %s", e)
        finally:
            try:
                client_socket.close()
            except Exception:
                pass

    def _handle_get(self, client_socket, path):
        if path == '/':
            self._serve_status_page(client_socket)
        elif path == '/settings':
            self._serve_settings_page(client_socket)
        elif path == '/stream':
            self._serve_stream_page(client_socket)
        elif path == '/mjpeg':
            self._serve_mjpeg_stream(client_socket)
        elif path == '/capture':
            self._serve_snapshot(client_socket)
        elif path == '/api/snap':
            self._handle_api_snap(client_socket)
        elif path == '/api/status':
            self._serve_api_status(client_socket)
        elif path == '/api/config':
            self._serve_api_config(client_socket)
        elif path == '/api/battery':
            self._serve_api_battery(client_socket)
        elif path == '/api/diagnostics':
            self._serve_api_diagnostics(client_socket)
        elif path == '/gallery':
            self._serve_gallery_index(client_socket)
        elif path.startswith('/gallery/'):
            filename = path.split('/gallery/', 1)[1]
            self._serve_gallery_image(client_socket, filename)
        elif path.startswith('/api/delete'):
            self._handle_api_delete(client_socket, path)
        else:
            self._send_response(client_socket, 404, "Not Found")

    def _handle_post(self, client_socket, path, request):
        if path == '/api/led':
            self._handle_api_led(client_socket, request)
        elif path == '/api/config':
            self._handle_api_config_update(client_socket, request)
        elif path == '/api/settings':
            self._handle_api_settings_save(client_socket, request)
        elif path == '/api/reboot':
            self._handle_api_reboot(client_socket)
        elif path == '/api/upload':
            self._handle_api_upload(client_socket, request)
        else:
            self._send_response(client_socket, 404, "Not Found")

    def _serve_status_page(self, client_socket):
        html = """<!DOCTYPE html>
<html>
<head>
    <title>ESP32-CAM Control Panel</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background: #f4f4f9; }
        h1, h2 { color: #333; }
        .card { background: #fff; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); margin-bottom: 20px; }
        button { padding: 10px 20px; margin: 5px; cursor: pointer; background: #007bff; color: white; border: none; border-radius: 4px; font-size: 14px; }
        button:hover { background: #0056b3; }
        button.danger { background: #dc3545; }
        button.danger:hover { background: #c82333; }
        input[type="file"] { margin: 10px 0; }
        #upload-status { margin-top: 10px; font-weight: bold; }
        
        /* Top-right indicators */
        .top-indicators {
            position: fixed;
            top: 10px;
            right: 10px;
            display: flex;
            flex-direction: column;
            gap: 8px;
            z-index: 1000;
        }
        .indicator {
            background: white;
            padding: 8px 15px;
            border-radius: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            font-size: 14px;
            font-weight: bold;
        }
        .battery-status.low { color: #dc3545; }
        .battery-status.ok { color: #28a745; }
        .battery-status.na { color: #6c757d; }
        
        /* System diagnostics card */
        .diag-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-top: 15px;
        }
        .diag-item {
            background: #f8f9fa;
            padding: 15px;
            border-radius: 6px;
            border-left: 4px solid #007bff;
        }
        .diag-item.warning { border-left-color: #ffc107; }
        .diag-item.danger { border-left-color: #dc3545; }
        .diag-label {
            font-size: 12px;
            color: #666;
            text-transform: uppercase;
            margin-bottom: 5px;
        }
        .diag-value {
            font-size: 18px;
            font-weight: bold;
            color: #333;
        }
        .diag-sub {
            font-size: 11px;
            color: #888;
            margin-top: 3px;
        }
    </style>
</head>
<body>
    <div class="top-indicators">
        <div id="battery-indicator" class="indicator battery-status na">Battery: N/A</div>
    </div>
    
    <h1>ESP32-CAM Control Panel</h1>
    
    <div class="card">
        <h2>System Status</h2>
        <div class="diag-grid">
            <div class="diag-item" id="diag-wifi">
                <div class="diag-label">WiFi</div>
                <div class="diag-value">Loading...</div>
                <div class="diag-sub">Signal: N/A</div>
            </div>
            <div class="diag-item" id="diag-ram">
                <div class="diag-label">Free RAM</div>
                <div class="diag-value">Loading...</div>
                <div class="diag-sub">Usage: N/A</div>
            </div>
            <div class="diag-item" id="diag-sd">
                <div class="diag-label">SD Card</div>
                <div class="diag-value">Loading...</div>
                <div class="diag-sub">Used: N/A</div>
            </div>
            <div class="diag-item" id="diag-uptime">
                <div class="diag-label">Uptime</div>
                <div class="diag-value">Loading...</div>
                <div class="diag-sub">IP: N/A</div>
            </div>
        </div>
    </div>

    <div class="card">
        <h2>Actions</h2>
        <p><a href="/stream" target="_blank"><button>Live Stream</button></a>
        <a href="/capture" target="_blank"><button>Take Snapshot</button></a>
        <a href="/gallery"><button>Photo Gallery (SD)</button></a>
        <a href="/settings"><button>⚙️ Settings</button></a></p>
    </div>

    <div class="card">
        <h2>Controls</h2>
        <p>
            <button onclick="controlLED('on')">LED On</button>
            <button onclick="controlLED('off')">LED Off</button>
            <button onclick="controlLED('flash')">Flash</button>
        </p>
    </div>

    <div class="card">
        <h2>OTA Update & Management</h2>
        <p><em>Upload new Python scripts (e.g., main.py) or config.json. Files save to root (/).</em></p>
        <form id="upload-form">
            <input type="file" id="file-input" required>
            <button type="submit">Upload File</button>
        </form>
        <div id="upload-status"></div>
        <hr>
        <p><button class="danger" onclick="rebootDevice()">Reboot Device</button></p>
    </div>

    <script>
        // Update system diagnostics every 5 seconds
        function updateDiagnostics() {
            fetch('/api/diagnostics')
                .then(r => r.json())
                .then(d => {
                    // WiFi
                    var wifiEl = document.getElementById('diag-wifi');
                    var wifiValue = wifiEl.querySelector('.diag-value');
                    var wifiSub = wifiEl.querySelector('.diag-sub');
                    if (d.wifi.connected) {
                        wifiValue.innerText = 'Connected (' + d.wifi.mode + ')';
                        wifiSub.innerText = 'Signal: ' + d.wifi.rssi_str + ' | IP: ' + d.wifi.ip;
                        wifiEl.className = 'diag-item';
                    } else {
                        wifiValue.innerText = 'Disconnected';
                        wifiSub.innerText = 'Mode: ' + d.wifi.mode;
                        wifiEl.className = 'diag-item danger';
                    }
                    
                    // RAM
                    var ramEl = document.getElementById('diag-ram');
                    var ramValue = ramEl.querySelector('.diag-value');
                    var ramSub = ramEl.querySelector('.diag-sub');
                    ramValue.innerText = d.ram.free_kb + ' KB';
                    ramSub.innerText = 'Usage: ' + d.ram.percent_used + '%';
                    if (d.ram.percent_used > 90) {
                        ramEl.className = 'diag-item danger';
                    } else if (d.ram.percent_used > 75) {
                        ramEl.className = 'diag-item warning';
                    } else {
                        ramEl.className = 'diag-item';
                    }
                    
                    // SD Card
                    var sdEl = document.getElementById('diag-sd');
                    var sdValue = sdEl.querySelector('.diag-value');
                    var sdSub = sdEl.querySelector('.diag-sub');
                    if (d.sd.mounted) {
                        sdValue.innerText = d.sd.free_str + ' free';
                        sdSub.innerText = 'Used: ' + d.sd.percent_used + '% of ' + d.sd.total_str;
                        if (d.sd.percent_used > 90) {
                            sdEl.className = 'diag-item danger';
                        } else if (d.sd.percent_used > 75) {
                            sdEl.className = 'diag-item warning';
                        } else {
                            sdEl.className = 'diag-item';
                        }
                    } else {
                        sdValue.innerText = 'Not mounted';
                        sdSub.innerText = 'Insert SD card';
                        sdEl.className = 'diag-item danger';
                    }
                    
                    // Uptime
                    var uptimeEl = document.getElementById('diag-uptime');
                    var uptimeValue = uptimeEl.querySelector('.diag-value');
                    var uptimeSub = uptimeEl.querySelector('.diag-sub');
                    uptimeValue.innerText = d.uptime_str;
                    uptimeSub.innerText = 'IP: ' + d.wifi.ip;
                })
                .catch(e => console.log('Diagnostics update failed:', e));
        }
        
        // Update battery every 10 seconds
        function updateBattery() {
            fetch('/api/battery')
                .then(r => r.json())
                .then(d => {
                    var indicator = document.getElementById('battery-indicator');
                    if (d.enabled && d.voltage !== null) {
                        indicator.innerText = '🔋 ' + d.voltage + 'V (' + d.percentage + '%)';
                        indicator.className = 'indicator battery-status ' + (d.low ? 'low' : 'ok');
                    } else {
                        indicator.innerText = 'Battery: N/A';
                        indicator.className = 'indicator battery-status na';
                    }
                })
                .catch(e => console.log('Battery update failed:', e));
        }
        
        updateDiagnostics();
        updateBattery();
        setInterval(updateDiagnostics, 5000);
        setInterval(updateBattery, 10000);

        function controlLED(action) {
            fetch('/api/led', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({action: action})
            }).then(r => r.json()).then(d => console.log(d));
        }

        document.getElementById('upload-form').addEventListener('submit', function(e) {
            e.preventDefault();
            var fileInput = document.getElementById('file-input');
            var statusDiv = document.getElementById('upload-status');
            var file = fileInput.files[0];
            
            if (!file) return;

            statusDiv.innerText = 'Uploading ' + file.name + '...';
            statusDiv.style.color = 'blue';

            var formData = new FormData();
            formData.append('file', file);

            fetch('/api/upload', { method: 'POST', body: formData })
            .then(function(response) { return response.json(); })
            .then(function(data) {
                if (data.status === 'ok') {
                    statusDiv.innerText = 'Success! Saved ' + data.filename + '. Reboot to apply.';
                    statusDiv.style.color = 'green';
                } else {
                    statusDiv.innerText = 'Error: ' + data.message;
                    statusDiv.style.color = 'red';
                }
            })
            .catch(function(err) {
                statusDiv.innerText = 'Upload failed: ' + err;
                statusDiv.style.color = 'red';
            });
        });

        function rebootDevice() {
            if (confirm('Are you sure you want to reboot the device?')) {
                fetch('/api/reboot', { method: 'POST' })
                .then(function() { alert('Rebooting...'); })
                .catch(function(err) { alert('Reboot command sent.'); });
            }
        }
    </script>
</body>
</html>"""
        self._send_html(client_socket, html)

    def _serve_api_diagnostics(self, client_socket):
        """Return system diagnostics as JSON."""
        if self.diagnostics:
            self._send_json(client_socket, self.diagnostics.get_all())
        else:
            self._send_json(client_socket, {
                "uptime_seconds": 0,
                "uptime_str": "N/A",
                "ram": {"free_kb": 0, "percent_used": 0},
                "sd": {"mounted": False, "free_str": "N/A"},
                "wifi": {"connected": False, "rssi_str": "N/A", "ip": "N/A"}
            })

    def _serve_api_battery(self, client_socket):
        """Return battery status as JSON."""
        if self.battery:
            self._send_json(client_socket, self.battery.get_status())
        else:
            self._send_json(client_socket, {"enabled": False, "voltage": None, "percentage": None, "low": False})

    def _serve_settings_page(self, client_socket):
        html = """<!DOCTYPE html>
<html>
<head>
    <title>ESP32-CAM Settings</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background: #f4f4f9; }
        h1 { color: #333; }
        .card { background: #fff; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); margin-bottom: 20px; }
        h2 { color: #555; border-bottom: 2px solid #eee; padding-bottom: 10px; margin-top: 0; }
        label { display: block; margin-top: 15px; font-weight: bold; color: #333; }
        input, select { width: 100%; padding: 10px; margin-top: 5px; box-sizing: border-box; border: 1px solid #ccc; border-radius: 4px; font-size: 14px; }
        .row { display: flex; gap: 10px; }
        .col { flex: 1; }
        button { padding: 12px 20px; margin-top: 20px; cursor: pointer; border: none; border-radius: 4px; font-size: 16px; font-weight: bold; }
        .btn-save { background: #28a745; color: white; width: 100%; }
        .btn-save:hover { background: #218838; }
        .btn-cancel { background: #6c757d; color: white; }
        #status { margin-top: 15px; font-weight: bold; text-align: center; }
    </style>
</head>
<body>
    <h1>⚙️ Device Settings</h1>
    
    <div class="card">
        <h2>System & App Mode</h2>
        <label>Application Mode:</label>
        <select id="app_mode">
            <option value="streamer">Live Streamer</option>
            <option value="doorbell">Smart Doorbell</option>
            <option value="motion">Motion Detection</option>
            <option value="tank_monitor">Tank Monitor</option>
            <option value="timelapse">Timelapse (Intervalometer)</option>
        </select>
    </div>

    <div class="card">
        <h2>WiFi Network</h2>
        <label>SSID:</label>
        <input type="text" id="wifi_ssid">
        <label>Password:</label>
        <input type="password" id="wifi_password">
    </div>

    <div class="card">
        <h2>Camera</h2>
        <div class="row">
            <div class="col">
                <label>Resolution:</label>
                <select id="cam_size">
                    <option value="VGA">VGA (640x480)</option>
                    <option value="SVGA">SVGA (800x600)</option>
                    <option value="XGA">XGA (1024x768)</option>
                    <option value="HD">HD (1280x720)</option>
                </select>
            </div>
            <div class="col">
                <label>Quality (1-63):</label>
                <input type="number" id="cam_quality" min="1" max="63">
            </div>
        </div>
    </div>

    <div class="card">
        <h2>Time (NTP)</h2>
        <label>Timezone Offset (Hours from UTC):</label>
        <input type="number" id="ntp_offset" step="1">
        <p style="font-size:0.8em; color:#666;">e.g., -6 for Central Time, +1 for CET.</p>
    </div>

    <div class="card">
        <h2>Motion Detection</h2>
        <div class="row">
            <div class="col">
                <label>Sensitivity Threshold:</label>
                <input type="number" id="motion_thresh">
            </div>
            <div class="col">
                <label>Cooldown (seconds):</label>
                <input type="number" id="motion_cd">
            </div>
        </div>
    </div>

    <div class="card">
        <h2>Timelapse (Intervalometer)</h2>
        <label>Interval between shots (seconds):</label>
        <input type="number" id="tl_interval">
    </div>

    <div class="card">
        <h2>Battery Monitor</h2>
        <label>Enable Battery Monitoring:</label>
        <select id="batt_enabled">
            <option value="false">Disabled</option>
            <option value="true">Enabled</option>
        </select>
        <div class="row">
            <div class="col">
                <label>ADC Pin (GPIO):</label>
                <input type="number" id="batt_pin" min="32" max="39">
            </div>
            <div class="col">
                <label>Voltage Divider Ratio:</label>
                <input type="number" id="batt_ratio" step="0.1">
            </div>
        </div>
        <p style="font-size:0.8em; color:#666;">For a 2:1 divider (two equal resistors), use 2.0</p>
    </div>

    <div class="card">
        <h2>Notifications</h2>
        <label>Webhook URL:</label>
        <input type="text" id="wh_url">
        
        <label>MQTT Broker:</label>
        <input type="text" id="mqtt_broker">
        
        <div class="row">
            <div class="col">
                <label>MQTT Port:</label>
                <input type="number" id="mqtt_port">
            </div>
            <div class="col">
                <label>MQTT Prefix:</label>
                <input type="text" id="mqtt_prefix">
            </div>
        </div>
    </div>

    <button class="btn-save" onclick="saveSettings()">💾 Save & Reboot</button>
    <button class="btn-cancel" onclick="location.href='/'">Cancel</button>
    <div id="status"></div>

    <script>
        fetch('/api/config')
            .then(r => r.json())
            .then(d => {
                document.getElementById('app_mode').value = d.app ? d.app.mode : 'streamer';
                document.getElementById('wifi_ssid').value = (d.wifi && d.wifi.sta) ? d.wifi.sta.ssid : '';
                document.getElementById('wifi_password').value = (d.wifi && d.wifi.sta) ? d.wifi.sta.password : '';
                document.getElementById('cam_size').value = d.camera ? d.camera.frame_size : 'SVGA';
                document.getElementById('cam_quality').value = d.camera ? d.camera.quality : 12;
                document.getElementById('ntp_offset').value = d.ntp ? d.ntp.timezone_offset : 0;
                document.getElementById('motion_thresh').value = d.motion ? d.motion.threshold : 1500;
                document.getElementById('motion_cd').value = d.motion ? d.motion.cooldown_seconds : 60;
                document.getElementById('tl_interval').value = d.timelapse ? d.timelapse.interval_seconds : 300;
                document.getElementById('batt_enabled').value = d.battery ? String(d.battery.enabled).toLowerCase() : 'false';
                document.getElementById('batt_pin').value = d.battery ? d.battery.adc_pin : 35;
                document.getElementById('batt_ratio').value = d.battery ? d.battery.divider_ratio : 2.0;
                document.getElementById('wh_url').value = d.webhook ? d.webhook.url : '';
                document.getElementById('mqtt_broker').value = d.mqtt ? d.mqtt.broker : '';
                document.getElementById('mqtt_port').value = d.mqtt ? d.mqtt.port : 1883;
                document.getElementById('mqtt_prefix').value = d.mqtt ? d.mqtt.topic_prefix : 'home/esp32cam';
            })
            .catch(e => document.getElementById('status').innerText = 'Error loading config: ' + e);

        function saveSettings() {
            var status = document.getElementById('status');
            status.innerText = 'Saving...';
            status.style.color = 'blue';

            var payload = {
                app: { mode: document.getElementById('app_mode').value },
                wifi: { 
                    mode: 'sta', 
                    sta: { 
                        ssid: document.getElementById('wifi_ssid').value, 
                        password: document.getElementById('wifi_password').value,
                        hostname: 'esp32cam',
                        reconnect: true
                    },
                    ap: { ssid: 'ESP32CAM-Stream', password: '', channel: 1 }
                },
                camera: { 
                    frame_size: document.getElementById('cam_size').value, 
                    quality: parseInt(document.getElementById('cam_quality').value) 
                },
                ntp: { 
                    enabled: true, 
                    timezone_offset: parseInt(document.getElementById('ntp_offset').value) 
                },
                motion: { 
                    threshold: parseInt(document.getElementById('motion_thresh').value), 
                    cooldown_seconds: parseInt(document.getElementById('motion_cd').value),
                    check_interval_ms: 500
                },
                timelapse: {
                    interval_seconds: parseInt(document.getElementById('tl_interval').value)
                },
                battery: {
                    enabled: document.getElementById('batt_enabled').value === 'true',
                    adc_pin: parseInt(document.getElementById('batt_pin').value),
                    divider_ratio: parseFloat(document.getElementById('batt_ratio').value),
                    min_voltage: 3.0,
                    max_voltage: 4.2,
                    low_threshold: 20
                },
                webhook: { 
                    enabled: true, 
                    url: document.getElementById('wh_url').value, 
                    timeout: 10 
                },
                mqtt: { 
                    enabled: true, 
                    broker: document.getElementById('mqtt_broker').value, 
                    port: parseInt(document.getElementById('mqtt_port').value), 
                    topic_prefix: document.getElementById('mqtt_prefix').value,
                    client_id: 'esp32cam_' + Math.floor(Math.random()*1000)
                },
                sd: { enabled: true, mount_point: '/sd', gallery_dir: '/sd/captures' },
                led: { enabled: true, gpio: 4, flash_on_capture: false },
                httpd: { enabled: true, port: 80, stream_enabled: true, api_enabled: true },
                board: { variant: 'ai_thinker', psram: true },
                doorbell: { wake_gpio: null },
                tank_monitor: { use_ultrasonic: false, sleep_seconds: 21600, sleep_mode: 'light' }
            };

            fetch('/api/settings', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(payload)
            })
            .then(r => r.json())
            .then(d => {
                if (d.status === 'ok') {
                    status.innerText = 'Saved! Rebooting device...';
                    status.style.color = 'green';
                    setTimeout(() => location.href='/', 3000);
                } else {
                    status.innerText = 'Error: ' + d.message;
                    status.style.color = 'red';
                }
            })
            .catch(e => {
                status.innerText = 'Error saving: ' + e;
                status.style.color = 'red';
            });
        }
    </script>
</body>
</html>"""
        self._send_html(client_socket, html)

    def _handle_api_settings_save(self, client_socket, request):
        try:
            body = request.split('\r\n\r\n', 1)[1] if '\r\n\r\n' in request else ""
            data = json.loads(body)
            
            with open('/config.json', 'w') as f:
                json.dump(data, f)
            
            log.info("Settings saved via Web UI. Rebooting to apply...")
            self._send_json(client_socket, {"status": "ok", "message": "Rebooting"})
            time.sleep(1)
            machine.reset()
            
        except Exception as e:
            log.error("Settings save error: %s", e)
            self._send_json(client_socket, {"status": "error", "message": str(e)})

    def _serve_stream_page(self, client_socket):
        html = """<!DOCTYPE html>
<html>
<head>
    <title>ESP32-CAM Live Stream</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: sans-serif; background: #222; color: #fff; text-align: center; margin: 0; padding: 10px; }
        img { max-width: 100%; border: 2px solid #555; border-radius: 4px; }
        button { padding: 12px 24px; font-size: 16px; margin: 15px 5px; cursor: pointer; background: #007bff; color: white; border: none; border-radius: 4px; }
        button:hover { background: #0056b3; }
        button:disabled { background: #555; cursor: not-allowed; }
        #snap-status { min-height: 24px; font-size: 14px; color: #28a745; }
    </style>
</head>
<body>
    <h1>Live Stream</h1>
    <img src="/mjpeg" id="stream">
    <br>
    <button onclick="takeSnapshot()" id="snap-btn">Take Snapshot</button>
    <button onclick="location.href='/'">Back to Control Panel</button>
    <div id="snap-status"></div>

    <script>
        function takeSnapshot() {
            var btn = document.getElementById('snap-btn');
            var stream = document.getElementById('stream');
            var status = document.getElementById('snap-status');

            btn.disabled = true;
            status.innerText = 'Saving...';
            status.style.color = '#28a745';

            var savedSrc = stream.src;
            stream.src = '';

            fetch('/api/snap')
                .then(function(r) { return r.json(); })
                .then(function(d) {
                    if (d.status === 'saved') {
                        status.innerText = 'Saved to gallery';
                    } else {
                        status.innerText = 'Failed: ' + (d.message || 'error');
                        status.style.color = '#dc3545';
                    }
                })
                .catch(function(e) {
                    status.innerText = 'Error: ' + e;
                    status.style.color = '#dc3545';
                })
                .then(function() {
                    stream.src = savedSrc;
                    setTimeout(function() {
                        status.innerText = '';
                        btn.disabled = false;
                    }, 1500);
                });
        }
    </script>
</body>
</html>"""
        self._send_html(client_socket, html)

    def _serve_mjpeg_stream(self, client_socket):
        if not self.camera or not self.camera.is_initialized():
            self._send_response(client_socket, 503, "Camera not available")
            return

        if self.led and self.led.should_flash_on_capture():
            self.led.flash(100)

        boundary = "frame"
        response = "HTTP/1.0 200 OK\r\n"
        response += "Content-Type: multipart/x-mixed-replace; boundary=%s\r\n" % boundary
        response += "Cache-Control: no-cache\r\n"
        response += "Pragma: no-cache\r\n"
        response += "\r\n"

        try:
            client_socket.send(response.encode('utf-8'))
        except Exception as e:
            log.error("Failed to send MJPEG header: %s", e)
            return

        while self._running:
            try:
                gc.collect()
                jpeg = self.camera.capture()
                if jpeg is None:
                    time.sleep(0.1)
                    continue

                frame_header = "--%s\r\n" % boundary
                frame_header += "Content-Type: image/jpeg\r\n"
                frame_header += "Content-Length: %d\r\n" % len(jpeg)
                frame_header += "\r\n"

                client_socket.send(frame_header.encode('utf-8'))
                client_socket.send(jpeg)
                client_socket.send(b"\r\n")

                del jpeg
                gc.collect()
                time.sleep(0.05)

            except OSError as e:
                log.debug("Stream client disconnected: %s", e)
                break
            except Exception as e:
                log.error("Stream error: %s", e)
                break

    def _serve_snapshot(self, client_socket):
        if not self.camera or not self.camera.is_initialized():
            self._send_response(client_socket, 503, "Camera not available")
            return

        if self.led and self.led.should_flash_on_capture():
            self.led.flash(100)

        gc.collect()
        jpeg = self.camera.capture()

        if jpeg is None:
            self._send_response(client_socket, 500, "Capture failed")
            return

        try:
            response = "HTTP/1.0 200 OK\r\n"
            response += "Content-Type: image/jpeg\r\n"
            response += "Content-Length: %d\r\n" % len(jpeg)
            response += "Cache-Control: no-cache\r\n"
            response += "\r\n"

            client_socket.send(response.encode('utf-8'))
            client_socket.send(jpeg)
        except Exception as e:
            if "104" not in str(e) and "ECONNRESET" not in str(e):
                log.error("Failed to send snapshot: %s", e)
        finally:
            time.sleep_ms(50)
            gc.collect()

        if self.config and self.config.get("sd.enabled", True):
            try:
                sd = self._get_sd_manager()
                if sd.mount():
                    sd.save_image(jpeg, prefix="snapshot")
            except Exception as e:
                log.error("Failed to save snapshot to SD: %s", e)

        del jpeg
        gc.collect()

    def _handle_api_snap(self, client_socket):
        if not self.camera or not self.camera.is_initialized():
            self._send_json(client_socket, {"status": "error", "message": "camera not available"})
            return

        gc.collect()
        jpeg = self.camera.capture()

        if jpeg is None:
            self._send_json(client_socket, {"status": "error", "message": "capture failed"})
            return

        saved_path = None
        if self.config and self.config.get("sd.enabled", True):
            try:
                sd = self._get_sd_manager()
                if sd.mount():
                    saved_path = sd.save_image(jpeg, prefix="snapshot")
            except Exception as e:
                log.error("Snap save failed: %s", e)

        del jpeg
        gc.collect()

        if saved_path:
            self._send_json(client_socket, {"status": "saved", "file": saved_path})
        else:
            self._send_json(client_socket, {"status": "error", "message": "SD save failed"})

    def _handle_api_upload(self, client_socket, request):
        gc.collect()
        
        boundary = None
        for line in request.split('\r\n'):
            if line.startswith('Content-Type: multipart/form-data;'):
                if 'boundary=' in line:
                    boundary = line.split('boundary=', 1)[1].strip()
                    break
        
        if not boundary:
            self._send_json(client_socket, {"status": "error", "message": "Invalid upload format"})
            return

        body_start = request.find('\r\n\r\n')
        if body_start == -1:
            self._send_json(client_socket, {"status": "error", "message": "No body"})
            return
            
        body_str = request[body_start + 4:]
        sep = "--" + boundary
        
        filename = None
        start_idx = body_str.find('filename="')
        if start_idx != -1:
            end_idx = body_str.find('"', start_idx + 10)
            filename = body_str[start_idx + 10 : end_idx]
            
        data_start = body_str.find('\r\n\r\n', end_idx) + 4
        data_end = body_str.find(sep, data_start) - 2
        
        if filename and data_start > 3 and data_end > data_start:
            file_content = body_str[data_start:data_end]
            filepath = "/" + filename
            
            try:
                with open(filepath, "w") as f:
                    f.write(file_content)
                log.info("OTA Upload: Saved %s (%d bytes)", filepath, len(file_content))
                self._send_json(client_socket, {"status": "ok", "filename": filename})
                return
            except Exception as e:
                self._send_json(client_socket, {"status": "error", "message": str(e)})
                return
                
        self._send_json(client_socket, {"status": "error", "message": "Failed to parse file"})

    def _handle_api_reboot(self, client_socket):
        self._send_json(client_socket, {"status": "ok", "message": "Rebooting"})
        time.sleep(1)
        log.info("Rebooting via API...")
        machine.reset()

    def _serve_api_status(self, client_socket):
        status = {
            "camera_initialized": self.camera.is_initialized() if self.camera else False,
            "led_available": self.led.is_available() if self.led else False,
            "led_on": self.led.is_on() if self.led else False,
        }
        self._send_json(client_socket, status)

    def _serve_api_config(self, client_socket):
        if not self.config:
            self._send_response(client_socket, 503, "Config not available")
            return
        self._send_json(client_socket, self.config.as_dict())

    def _get_sd_manager(self):
        from .sd import SDManager
        mount_point = "/sd"
        gallery_dir = "/sd/captures"
        if self.config:
            mount_point = self.config.get("sd.mount_point", "/sd")
            gallery_dir = self.config.get("sd.gallery_dir", "/sd/captures")
        return SDManager(mount_point=mount_point, gallery_dir=gallery_dir)

    def _serve_gallery_index(self, client_socket):
        sd = self._get_sd_manager()
        if not sd.mount():
            self._send_response(client_socket, 503, "SD card not available")
            return

        images = sd.list_images(limit=50)

        html = """<!DOCTYPE html>
<html>
<head>
    <title>ESP32-CAM Gallery</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: sans-serif; margin: 10px; background: #f4f4f9; }
        h1 { color: #333; }
        .gallery { display: flex; flex-wrap: wrap; gap: 10px; }
        .thumb { border: 1px solid #ddd; border-radius: 4px; padding: 5px; background: white; text-align: center; }
        .thumb img { max-width: 200px; height: auto; display: block; margin: 0 auto; }
        .thumb p { margin: 5px 0 0 0; font-size: 12px; color: #666; word-break: break-all; }
        a { text-decoration: none; color: #0066cc; }
        .delete-btn { color: red; font-weight: bold; margin-left: 5px; }
        .delete-all { display: inline-block; margin: 10px 0; padding: 10px 15px; background: #dc3545; color: white; border-radius: 4px; }
    </style>
</head>
<body>
    <h1>ESP32-CAM Gallery</h1>
    <p><a href="/">&larr; Back to Control Panel</a></p>
    <p><a href="/api/delete?all=1" class="delete-all" onclick="return confirm('Are you sure you want to delete ALL images?');">Delete All Images</a></p>
    <div class="gallery">
"""
        if not images:
            html += "<p>No images saved yet.</p>"
        else:
            for img in images:
                html += ('<div class="thumb"><a href="/gallery/%s">'
                         '<img src="/gallery/%s" loading="lazy"></a>'
                         '<p>%s <a href="/api/delete?file=%s" class="delete-btn" onclick="return confirm(\'Delete this image?\');">[Delete]</a></p></div>\n' % (img, img, img, img))

        html += """    </div>
</body>
</html>"""

        self._send_html(client_socket, html)

    def _serve_gallery_image(self, client_socket, filename):
        if not filename or "/" in filename or ".." in filename:
            self._send_response(client_socket, 400, "Bad filename")
            return

        sd = self._get_sd_manager()
        if not sd.mount():
            self._send_response(client_socket, 503, "SD card not available")
            return

        filepath = sd.get_image_path(filename)

        try:
            size = os.stat(filepath)[6]
        except OSError:
            self._send_response(client_socket, 404, "Image not found")
            return

        try:
            response = "HTTP/1.0 200 OK\r\n"
            response += "Content-Type: image/jpeg\r\n"
            response += "Content-Length: %d\r\n" % size
            response += "Cache-Control: max-age=3600\r\n"
            response += "\r\n"
            client_socket.send(response.encode('utf-8'))

            with open(filepath, "rb") as f:
                while True:
                    chunk = f.read(1024)
                    if not chunk:
                        break
                    client_socket.send(chunk)
        except Exception as e:
            log.error("Failed to serve gallery image: %s", e)

    def _handle_api_delete(self, client_socket, path):
        filename = None
        delete_all = False

        if '?' in path:
            query = path.split('?', 1)[1]
            params = query.split('&')
            for p in params:
                if p.startswith('file='):
                    filename = p[5:]
                elif p == 'all=1':
                    delete_all = True

        sd = self._get_sd_manager()
        if not sd.mount():
            self._send_response(client_socket, 503, "SD card not available")
            return

        if delete_all:
            try:
                files = os.listdir(sd.gallery_dir)
                count = 0
                for f in files:
                    if f.endswith(".jpg"):
                        try:
                            os.remove(sd.gallery_dir + "/" + f)
                            count += 1
                        except Exception:
                            pass
                html = "<html><body><h1>Success</h1><p>Deleted %d images.</p><p><a href='/gallery'>Back to Gallery</a></p></body></html>" % count
                self._send_html(client_socket, html)
            except Exception as e:
                self._send_response(client_socket, 500, "Error deleting files: %s" % e)
        elif filename:
            if "/" in filename or ".." in filename:
                self._send_response(client_socket, 400, "Bad filename")
                return

            filepath = sd.get_image_path(filename)
            try:
                os.remove(filepath)
                html = "<html><body><h1>Success</h1><p>Deleted %s</p><p><a href='/gallery'>Back to Gallery</a></p></body></html>" % filename
                self._send_html(client_socket, html)
            except OSError:
                self._send_response(client_socket, 404, "File not found")
            except Exception as e:
                self._send_response(client_socket, 500, "Error: %s" % e)
        else:
            self._send_response(client_socket, 400, "No file specified")

    def _handle_api_led(self, client_socket, request):
        if not self.led:
            self._send_response(client_socket, 503, "LED not available")
            return

        try:
            body = request.split('\r\n\r\n', 1)[1] if '\r\n\r\n' in request else ""
            data = json.loads(body)
            action = data.get('action', '')

            if action == 'on':
                self.led.on()
            elif action == 'off':
                self.led.off()
            elif action == 'flash':
                self.led.flash(100)
            elif action == 'blink':
                self.led.blink(3)
            else:
                self._send_response(client_socket, 400, "Invalid action")
                return

            self._send_json(client_socket, {"status": "ok", "action": action})
        except Exception as e:
            log.error("LED API error: %s", e)
            self._send_response(client_socket, 400, "Invalid request")

    def _handle_api_config_update(self, client_socket, request):
        if not self.config:
            self._send_response(client_socket, 503, "Config not available")
            return

        try:
            body = request.split('\r\n\r\n', 1)[1] if '\r\n\r\n' in request else ""
            data = json.loads(body)

            for key, value in data.items():
                self.config.set(key, value)
            self.config.save()

            self._send_json(client_socket, {"status": "ok"})
        except Exception as e:
            log.error("Config update error: %s", e)
            self._send_response(client_socket, 400, "Invalid request")

    def _send_response(self, client_socket, status_code, message):
        status_messages = {
            200: "OK", 400: "Bad Request", 404: "Not Found",
            405: "Method Not Allowed", 500: "Internal Server Error",
            503: "Service Unavailable",
        }
        status_text = status_messages.get(status_code, "Error")

        response = "HTTP/1.0 %d %s\r\n" % (status_code, status_text)
        response += "Content-Type: text/plain\r\n"
        response += "Content-Length: %d\r\n" % len(message)
        response += "\r\n"
        response += message

        try:
            client_socket.send(response.encode('utf-8'))
        except Exception:
            pass

    def _send_html(self, client_socket, html):
        response = "HTTP/1.0 200 OK\r\n"
        response += "Content-Type: text/html; charset=utf-8\r\n"
        response += "Content-Length: %d\r\n" % len(html)
        response += "\r\n"
        response += html
        try:
            client_socket.send(response.encode('utf-8'))
        except Exception:
            pass

    def _send_json(self, client_socket, data):
        json_str = json.dumps(data)
        response = "HTTP/1.0 200 OK\r\n"
        response += "Content-Type: application/json\r\n"
        response += "Content-Length: %d\r\n" % len(json_str)
        response += "\r\n"
        response += json_str
        try:
            client_socket.send(response.encode('utf-8'))
        except Exception:
            pass