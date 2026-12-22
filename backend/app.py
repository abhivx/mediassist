from flask import Flask, jsonify
from flask_cors import CORS

from config import Config

app = Flask(__name__)
app.config.from_object(Config)
CORS(app)


@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "MediAssist API"})


if __name__ == "__main__":
    app.run(debug=True, port=5000)