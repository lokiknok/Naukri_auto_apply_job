import os
import webbrowser
import threading
from flask import Flask, render_template, jsonify, request, send_file
from automation_engine import AutomationEngine

app = Flask(__name__)
engine = AutomationEngine("config.json")

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/status")
def get_status():
    return jsonify({
        "state": engine.state,
        "is_paused": engine.is_paused,
        "stats": engine.stats,
        "current_job": engine.current_job,
        "activity_feed": engine.activity_feed
    })

@app.route("/api/config", methods=["GET", "POST"])
def handle_config():
    if request.method == "POST":
        data = request.json or {}
        engine.save_config(data)
        return jsonify({"success": True, "config": engine.config})
    return jsonify(engine.config)

@app.route("/api/start", methods=["POST"])
def start_automation():
    data = request.json or {}
    engine.save_config(data)
    started = engine.start()
    return jsonify({"success": started, "state": engine.state})

@app.route("/api/pause", methods=["POST"])
def toggle_pause():
    paused = engine.toggle_pause()
    return jsonify({"success": True, "is_paused": paused})

@app.route("/api/stop", methods=["POST"])
def stop_automation():
    engine.stop()
    return jsonify({"success": True, "state": engine.state})

@app.route("/api/test-telegram", methods=["POST"])
def test_telegram():
    token = engine.config.get("telegram_bot_token")
    chat_id = engine.config.get("telegram_chat_id")
    if not token or not chat_id:
        return jsonify({"success": False, "error": "Missing Token or Chat ID"}), 400

    test_url = "https://www.naukri.com"
    try:
        engine.send_telegram_alert(
            job_title="Test Python Developer",
            company="Naukri Automation Control Center",
            posted_date="Just Now",
            url=test_url,
            status="AUTO-APPLIED ON NAUKRI"
        )
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/download/<report_type>")
def download_report(report_type):
    file_map = {
        "auto": "naukri_auto_applied_report.csv",
        "external": "naukri_external_apply_report.csv",
        "manual": "naukri_manual_action_report.csv"
    }
    filename = file_map.get(report_type)
    if filename and os.path.exists(filename):
        return send_file(filename, as_attachment=True)
    return jsonify({"error": "Report file not found yet. Run automation first."}), 404

def open_browser():
    import time
    time.sleep(1.2)
    webbrowser.open_new_tab("http://127.0.0.1:5000")

if __name__ == "__main__":
    print("\n" + "="*60)
    print(" 🤖 NAUKRI AUTOMATION CONTROL CENTER")
    print("="*60)
    print(" Access the dark dashboard at: http://127.0.0.1:5000")
    print(" Opening dashboard in your browser automatically...")
    print("="*60 + "\n")
    
    threading.Thread(target=open_browser, daemon=True).start()
    app.run(host="127.0.0.1", port=5000, debug=False)

