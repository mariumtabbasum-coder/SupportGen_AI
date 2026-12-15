import os, json
from pathlib import Path
from datetime import datetime, timedelta, timezone
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
from services.database import init_db, save_message, get_history, create_ticket, list_tickets
from services.ai_agent import SupportAgent
from services.knowledge import KnowledgeBase

load_dotenv()
app = Flask(__name__)
APP_DIR = Path(__file__).resolve().parent
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "change-this-secret-key")
init_db()
knowledge = KnowledgeBase()
agent = SupportAgent(knowledge)

@app.route("/")
def index():
    # Pakistan uses UTC+05:00 year-round; a fixed offset also works on Windows
    # installs that do not include the IANA timezone database.
    now = datetime.now(timezone(timedelta(hours=5)))
    hour = now.hour
    greeting = "Good morning" if 5 <= hour < 12 else "Good afternoon" if 12 <= hour < 17 else "Good evening"
    date_label = f"{now.strftime('%A, %B')} {now.day}, {now.year}"
    return render_template("index.html", greeting=greeting, date_label=date_label)

@app.get("/api/health")
def health():
    return jsonify({
        "status": "ok",
        "app": "SupportGen AI",
        "services": {
            "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
            "pinecone": bool(knowledge.index),
            "database": True,
        },
    })

@app.get("/api/history")
def history():
    session_id = request.args.get("session_id", "default")
    return jsonify({"messages": get_history(session_id)})

@app.post("/api/chat")
def chat():
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    session_id = (data.get("session_id") or "default").strip()
    if not message:
        return jsonify({"error": "Please enter a message."}), 400
    save_message(session_id, "user", message)
    try:
        result = agent.reply(message, session_id)
        answer = result["answer"]
        save_message(session_id, "assistant", answer, result.get("sources", []))
        return jsonify(result)
    except Exception as exc:
        app.logger.exception("Chat request failed")
        return jsonify({"error": "The AI service is temporarily unavailable. Check your API configuration and try again."}), 500

@app.post("/api/escalate")
def escalate():
    data = request.get_json(silent=True) or {}
    ticket = create_ticket(
        customer=(data.get("customer") or "Website visitor").strip(),
        email=(data.get("email") or "").strip(),
        subject=(data.get("subject") or "Support request").strip(),
        message=(data.get("message") or "").strip(),
        priority=(data.get("priority") or "Normal").strip()
    )
    return jsonify({"success": True, "ticket": ticket})

@app.get("/api/tickets")
def tickets():
    return jsonify({"tickets": list_tickets()})

@app.post("/api/knowledge/seed")
def seed_knowledge():
    try:
        count = knowledge.seed_from_json(APP_DIR / "data" / "faq_knowledge_base.json")
        return jsonify({"success": True, "indexed": count})
    except Exception as exc:
        app.logger.exception("Knowledge seeding failed")
        return jsonify({"error": str(exc)}), 500

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
