from flask import Flask, request, jsonify, make_response
import sys
import os

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

from main import analyze_and_fix

app = Flask(__name__)


@app.route("/")
def index():
    # Read file directly - bypasses Flask template caching completely
    html_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        'templates', 'index.html'
    )
    with open(html_path, encoding='utf-8') as f:
        content = f.read()
    resp = make_response(content)
    resp.headers['Content-Type'] = 'text/html'
    resp.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    return resp


@app.route("/analyze", methods=["GET", "POST"])
def analyze():
    try:
        if request.method == "GET":
            return jsonify({"status": "ok"})
        data = request.get_json(force=True, silent=True)
        if not data:
            data = {}
        code = data.get("code", "")
        if not code.strip():
            return jsonify({"error": "No code provided"}), 400
        results = analyze_and_fix(code)
        return jsonify(results)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=False, port=5000, host="127.0.0.1")