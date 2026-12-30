"""Flask API for the job recommender.

Author: Srishti Sharma

Run from the project root:  python -m api.app
The endpoints are documented in docs/API.md.
"""

import json
import os

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from src import categories, config, recommender


def create_app(index=None):
    """Build the app. The job index is loaded once, not on every request."""
    app = Flask(__name__)
    app.json.sort_keys = False
    app.config["MAX_CONTENT_LENGTH"] = config.API_MAX_BODY_BYTES
    index = index if index is not None else recommender.load_index()

    @app.get("/health")
    def health():
        return jsonify(
            status="ok",
            jobs=len(index.jobs),
            latest_posting=index.jobs["published_date"].max().isoformat(),
        )

    @app.get("/categories")
    def options():
        return jsonify(
            categories=list(categories.CATEGORY_NAMES),
            job_types=list(recommender.JOB_TYPES),
            countries=[str(name) for name in recommender.available_countries(index)],
        )

    @app.post("/recommend")
    def recommend():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify(errors={"body": "send a JSON object with Content-Type application/json"}), 400
        try:
            prefs = recommender.build_preferences(index, payload)
        except recommender.PreferenceError as error:
            return jsonify(errors=error.errors), 400
        table = recommender.recommend(index, prefs)
        rows = json.loads(table.to_json(orient="records", date_format="iso"))
        return jsonify(count=len(rows), results=rows)

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(errors={"request": error.description}), error.code

    @app.errorhandler(Exception)
    def server_error(error):
        app.logger.exception("Unhandled error")
        return jsonify(errors={"server": "something went wrong"}), 500

    return app


if __name__ == "__main__":
    create_app().run(
        host=os.environ.get("API_HOST", config.API_HOST),
        port=int(os.environ.get("API_PORT", config.API_PORT)),
    )
