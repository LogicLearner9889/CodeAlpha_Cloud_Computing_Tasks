import json
import logging
import os
import re
import time
from collections import defaultdict, deque

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from bot import Chatbot


def record(event, **data):
    """Keep data for improving answers. A logging failure must not stop the chat."""
    try:
        with open(os.getenv("LOG_FILE", "chat_log.jsonl"), "a", encoding="utf-8") as handle:
            handle.write(json.dumps({"at": int(time.time()), "event": event, **data}) + "\n")
    except OSError:
        logging.exception("Could not write the chat log")


def redact(text):
    return re.sub(r"\S+@\S+|\+?\d[\d\s-]{5,}\d", "[removed]", text)


def create_app():
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 4 * 1024
    bot = Chatbot(os.path.join(app.root_path, "intents.json"))
    origins = {o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()}
    hits = defaultdict(deque)

    def body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise ValueError("Send a JSON object.")
        return data

    @app.before_request
    def limit():
        if request.method != "POST":
            return None
        now = time.time()
        if len(hits) > 10000:
            hits.clear()
        queue = hits[request.remote_addr]
        while queue and queue[0] < now - 60:
            queue.popleft()
        if len(queue) >= 30:
            return jsonify(error="Too many messages. Wait a minute and try again."), 429
        queue.append(now)

    @app.after_request
    def cors(response):
        origin = request.headers.get("Origin")
        if origin in origins and request.path.startswith("/api/"):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Headers"] = "Content-Type"
            response.headers["Vary"] = "Origin"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/")
    def demo():
        return app.send_static_file("demo.html")

    @app.post("/api/chat")
    def chat():
        message = body().get("message")
        if not isinstance(message, str) or not message.strip() or len(message) > 500:
            raise ValueError("Type a message of 1 to 500 characters.")
        result = bot.reply(message)
        if result["intent"] is None:
            record("unanswered", message=redact(message))
        return jsonify(result)

    @app.post("/api/feedback")
    def feedback():
        data = body()
        intent, helpful = data.get("intent"), data.get("helpful")
        if not isinstance(intent, str) or intent not in bot.answers or not isinstance(helpful, bool):
            raise ValueError("Feedback is not valid.")
        record("feedback", intent=intent, helpful=helpful)
        return jsonify(ok=True)

    @app.errorhandler(ValueError)
    def invalid(exc):
        return jsonify(error=str(exc)), 400

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return jsonify(error=exc.description), exc.code

    @app.errorhandler(Exception)
    def unexpected(exc):
        logging.exception("Unexpected error")
        return jsonify(error="The assistant had a problem. Please try again."), 500

    return app


if __name__ == "__main__":
    create_app().run(port=int(os.getenv("PORT", "5000")))
