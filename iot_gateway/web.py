"""Small Flask dashboard and JSON API."""
from __future__ import annotations

from flask import Flask, jsonify, render_template, request

from .storage import Storage


def create_app(storage: Storage, stats: dict | None = None) -> Flask:
    app = Flask(__name__)
    stats = stats if stats is not None else {}

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/readings")
    def readings():
        limit = min(int(request.args.get("limit", 100)), 1000)
        node = request.args.get("node", type=int)
        return jsonify(storage.latest(limit=limit, node_id=node))

    @app.get("/api/nodes")
    def nodes():
        return jsonify(storage.nodes())

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", **stats})

    return app
