"""
JT BCA College, Gadag, Karnataka
Inter-College Fest 2026 - Flask Web Frontend for the AI-Powered Registration Chatbot

Run:
    pip install flask pytesseract Pillow requests
    (Tesseract-OCR engine must be installed on the system)
    (Ollama must be running locally with: ollama pull llama3.2)
    python app.py
Then open http://127.0.0.1:5000
"""

import os
import re
import sqlite3
import uuid
from datetime import datetime
from difflib import SequenceMatcher

from flask import Flask, render_template, request, jsonify, session
from werkzeug.utils import secure_filename

try:
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False


BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.secret_key = "jt-bca-fest-2026-secret-key"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024  # 8 MB


# ---------------------------------------------------------------------------
# COLLEGE / FEST STATIC INFORMATION
# ---------------------------------------------------------------------------
class CollegeInfo:
    NAME = "JT BCA College"
    LOCATION = "Gadag, Karnataka, India"
    FEST_NAME = "JT BCA Inter-College Fest 2026"
    FEST_YEAR = 2026
    ORGANIZER_EMAIL = "fest2026@jtbcacollege.edu.in"
    ORGANIZER_PHONE = "+91-9000000000"
    VENUE = "JT BCA College Campus, Gadag, Karnataka"


# ---------------------------------------------------------------------------
# EVENT CATALOG
# ---------------------------------------------------------------------------
class EventCatalog:
    EVENTS = {
        "Cultural Events": [
            "Solo Singing", "Group Dance", "Fashion Show", "Drama / Skit",
            "Battle of Bands", "Rangoli Competition", "Mehendi Competition",
            "Photography Contest",
        ],
        "Technical Events": [
            "Hackathon", "Coding Challenge", "AI Innovation Challenge",
            "Web Development Contest", "UI/UX Design Competition",
            "Robotics Competition", "Paper Presentation", "Technical Quiz",
        ],
        "Sports & Games": [
            "Cricket", "Football", "Volleyball", "Badminton", "Chess",
            "Table Tennis", "Carrom", "Tug of War",
        ],
        "Creative Events": [
            "Poster Making", "Painting Competition", "Short Film Contest",
            "Reel Making", "Meme Competition", "Logo Design Contest",
        ],
    }

    CATEGORY_ICONS = {
        "Cultural Events": "🎭",
        "Technical Events": "💻",
        "Sports & Games": "⚽",
        "Creative Events": "🎨",
    }

    @classmethod
    def find_event(cls, name):
        name_lower = name.strip().lower()
        for category, events in cls.EVENTS.items():
            for event in events:
                if event.lower() == name_lower:
                    return category, event
        return None

    @classmethod
    def as_json(cls):
        return [
            {"category": category, "icon": cls.CATEGORY_ICONS.get(category, ""), "events": events}
            for category, events in cls.EVENTS.items()
        ]


# ---------------------------------------------------------------------------
# AI ASSISTANT (LOCAL LLAMA 3.2 VIA OLLAMA)
# ---------------------------------------------------------------------------
class OllamaLLM:
    def __init__(self, model="llama3.2:latest", host="http://localhost:11434", timeout=30):
        self.model = model
        self.host = host.rstrip("/")
        self.chat_endpoint = f"{self.host}/api/chat"
        self.tags_endpoint = f"{self.host}/api/tags"
        self.timeout = timeout

    def _build_system_prompt(self):
        events_text = "\n".join(
            f"- {category}: {', '.join(events)}"
            for category, events in EventCatalog.EVENTS.items()
        )
        return (
            f"You are the official AI assistant chatbot for {CollegeInfo.NAME}, "
            f"located in {CollegeInfo.LOCATION}, helping students with questions "
            f"about the {CollegeInfo.FEST_NAME}.\n\n"
            f"Known facts about the fest (use ONLY this information, do not "
            f"invent details):\n"
            f"- College: {CollegeInfo.NAME}\n"
            f"- Location: {CollegeInfo.LOCATION}\n"
            f"- Venue: {CollegeInfo.VENUE}\n"
            f"- Organizer Email: {CollegeInfo.ORGANIZER_EMAIL}\n"
            f"- Organizer Phone: {CollegeInfo.ORGANIZER_PHONE}\n"
            f"- Event Categories:\n{events_text}\n\n"
            f"Rules:\n"
            f"1. Only answer questions related to this fest, its events, "
            f"registration, or JT BCA College.\n"
            f"2. If asked something unrelated, politely redirect the student "
            f"back to fest-related topics.\n"
            f"3. If you don't know an answer (e.g. exact fees, timings), tell "
            f"the student to contact the organizers rather than guessing.\n"
            f"4. Keep answers concise and friendly: 2-4 sentences."
        )

    def is_available(self):
        if not REQUESTS_AVAILABLE:
            return False
        try:
            r = requests.get(self.tags_endpoint, timeout=5)
            return r.status_code == 200
        except Exception:
            return False

    def ask(self, user_question, conversation_history=None):
        if not REQUESTS_AVAILABLE:
            raise RuntimeError("The 'requests' library is not installed on the server.")

        messages = [{"role": "system", "content": self._build_system_prompt()}]
        if conversation_history:
            messages.extend(conversation_history)
        messages.append({"role": "user", "content": user_question})

        payload = {"model": self.model, "messages": messages, "stream": False}

        try:
            r = requests.post(self.chat_endpoint, json=payload, timeout=self.timeout)
            r.raise_for_status()
            data = r.json()
            reply = data.get("message", {}).get("content", "").strip()
            if not reply:
                raise RuntimeError("Received an empty response from the AI model.")
            return reply
        except requests.exceptions.ConnectionError:
            raise RuntimeError(
                "Could not connect to Ollama. Make sure Ollama is running and "
                "'ollama pull llama3.2' has been run."
            )
        except requests.exceptions.Timeout:
            raise RuntimeError("The AI assistant took too long to respond.")
        except requests.exceptions.HTTPError as e:
            raise RuntimeError(f"AI assistant returned an error: {e}")
        except (ValueError, KeyError) as e:
            raise RuntimeError(f"Unexpected response from the AI model: {e}")


# ---------------------------------------------------------------------------
# FAQ MODULE
# ---------------------------------------------------------------------------
class FAQModule:
    def __init__(self, info):
        self.info = info
        self.faqs = {
            "who can participate": (
                "Students from any recognized college or university across "
                "Karnataka and India can participate in the fest."
            ),
            "is there a registration fee": (
                "Registration fee details vary by event. Please contact the "
                "organizers for the latest fee structure."
            ),
            "what events are available": (
                "We have Cultural, Technical, Sports & Games, and Creative "
                "events. Check the Events tab to see the full list."
            ),
            "what is the venue": f"The venue is: {self.info.VENUE}.",
            "what are the event timings": (
                "Event timings will be shared with registered participants "
                "closer to the fest date via email/SMS."
            ),
            "what documents are required": (
                "You must carry a valid College ID Card. During online "
                "registration, you will need to upload a clear image of "
                "your College ID Card for verification."
            ),
            "can students participate in multiple events": (
                "Yes! Students can register for one or more events during "
                "the registration process."
            ),
            "what prizes are available": (
                "Exciting prizes, trophies, and certificates await winners "
                "and runners-up in every event category."
            ),
            "how can i contact the organizers": (
                f"You can reach the organizers at {self.info.ORGANIZER_EMAIL} "
                f"or call {self.info.ORGANIZER_PHONE}."
            ),
            "where is jt bca college located": (
                f"{self.info.NAME} is located in {self.info.LOCATION}."
            ),
        }

    def answer(self, question, llm=None):
        q_clean = question.strip().lower().rstrip("?")

        if q_clean in self.faqs:
            return self.faqs[q_clean], "faq"

        best_key, best_score = None, 0.0
        for key in self.faqs:
            score = SequenceMatcher(None, q_clean, key).ratio()
            if score > best_score:
                best_key, best_score = key, score
        if best_score >= 0.45:
            return self.faqs[best_key], "faq"

        if llm is not None:
            try:
                if llm.is_available():
                    return llm.ask(question), "llama3.2"
            except RuntimeError as e:
                return (
                    f"Sorry, I couldn't find an answer and the AI Assistant is "
                    f"unavailable ({e}). Please contact {self.info.ORGANIZER_EMAIL}."
                ), "error"

        return (
            "Sorry, I couldn't find an answer to that. Please contact the "
            f"organizers at {self.info.ORGANIZER_EMAIL} for further assistance."
        ), "fallback"


# ---------------------------------------------------------------------------
# DATABASE LAYER
# ---------------------------------------------------------------------------
class Database:
    def __init__(self, db_path=os.path.join(BASE_DIR, "jt_bca_fest_2026.db")):
        self.db_path = db_path
        self._initialize_db()

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def _initialize_db(self):
        try:
            with self._get_connection() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS registrations (
                        registration_id TEXT PRIMARY KEY,
                        full_name TEXT NOT NULL,
                        college_name TEXT NOT NULL,
                        student_id TEXT,
                        department TEXT NOT NULL,
                        year_of_study TEXT NOT NULL,
                        mobile_number TEXT NOT NULL,
                        email TEXT NOT NULL,
                        selected_events TEXT NOT NULL,
                        verification_status TEXT NOT NULL,
                        registration_date TEXT NOT NULL
                    )
                    """
                )
                conn.commit()
        except sqlite3.Error as e:
            print(f"[Database Error] {e}")

    def get_next_sequence_number(self):
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("SELECT COUNT(*) FROM registrations")
                return 1001 + cursor.fetchone()[0]
        except sqlite3.Error:
            return 1001

    def save_registration(self, record):
        try:
            with self._get_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO registrations (
                        registration_id, full_name, college_name, student_id,
                        department, year_of_study, mobile_number, email,
                        selected_events, verification_status, registration_date
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    tuple(record[k] for k in [
                        "registration_id", "full_name", "college_name", "student_id",
                        "department", "year_of_study", "mobile_number", "email",
                        "selected_events", "verification_status", "registration_date",
                    ]),
                )
                conn.commit()
            return True
        except sqlite3.Error as e:
            print(f"[Database Error] {e}")
            return False


# ---------------------------------------------------------------------------
# OCR-BASED ID CARD VERIFICATION
# ---------------------------------------------------------------------------
class IDCardVerifier:
    def __init__(self, similarity_threshold=0.6):
        self.similarity_threshold = similarity_threshold

    @staticmethod
    def _normalize(text):
        text = text.lower()
        text = re.sub(r"[^a-z0-9\s]", "", text)
        return re.sub(r"\s+", " ", text).strip()

    def _similar(self, a, b):
        return SequenceMatcher(None, self._normalize(a), self._normalize(b)).ratio()

    def extract_text_from_image(self, image_path):
        if not OCR_AVAILABLE:
            raise RuntimeError("OCR dependencies (pytesseract / Pillow) are not installed.")
        if not os.path.isfile(image_path):
            raise FileNotFoundError(f"Image file not found: {image_path}")
        try:
            image = Image.open(image_path)
            return pytesseract.image_to_string(image)
        except Exception as e:
            raise RuntimeError(f"Failed to process image with OCR: {e}")

    def parse_id_card_fields(self, raw_text):
        lines = [l.strip() for l in raw_text.splitlines() if l.strip()]
        extracted = {"name": "", "college": "", "student_id": ""}
        for line in lines:
            lower_line = line.lower()
            if "name" in lower_line and not extracted["name"]:
                parts = re.split(r"name\s*[:\-]?", line, flags=re.IGNORECASE)
                if len(parts) > 1 and parts[1].strip():
                    extracted["name"] = parts[1].strip()
            if any(k in lower_line for k in ["college", "institute", "university"]) and not extracted["college"]:
                extracted["college"] = line.strip()
            id_match = re.search(
                r"(usn|id\s*no|student\s*id|reg\s*no)\s*[:\-]?\s*([A-Za-z0-9\/\-]+)",
                line, flags=re.IGNORECASE,
            )
            if id_match and not extracted["student_id"]:
                extracted["student_id"] = id_match.group(2).strip()
        if not extracted["name"] or not extracted["college"]:
            extracted["_full_text"] = raw_text
        return extracted

    def verify(self, entered_name, entered_college, image_path):
        try:
            raw_text = self.extract_text_from_image(image_path)
        except (FileNotFoundError, RuntimeError) as e:
            return {"verified": False, "extracted": {}, "reason": str(e)}

        extracted = self.parse_id_card_fields(raw_text)
        full_text = raw_text or ""

        name_score = self._similar(entered_name, extracted.get("name", "")) \
            if extracted.get("name") else self._similar(entered_name, full_text)
        college_score = self._similar(entered_college, extracted.get("college", "")) \
            if extracted.get("college") else self._similar(entered_college, full_text)

        name_ok = name_score >= self.similarity_threshold
        college_ok = college_score >= self.similarity_threshold

        if name_ok and college_ok:
            return {"verified": True, "extracted": extracted, "reason": "Match found."}

        reasons = []
        if not name_ok:
            reasons.append("student name does not match the ID card")
        if not college_ok:
            reasons.append("college name does not match the ID card")
        return {
            "verified": False, "extracted": extracted,
            "reason": "Verification failed: " + ", ".join(reasons) + ".",
        }


# ---------------------------------------------------------------------------
# VALIDATION
# ---------------------------------------------------------------------------
class Validator:
    @staticmethod
    def non_empty(value):
        return bool(value and value.strip())

    @staticmethod
    def valid_mobile(value):
        return bool(re.fullmatch(r"[6-9]\d{9}", (value or "").strip()))

    @staticmethod
    def valid_email(value):
        return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", (value or "").strip()))

    @staticmethod
    def valid_year(value):
        return (value or "").strip() in {"1", "2", "3", "1st", "2nd", "3rd"}


# ---------------------------------------------------------------------------
# GLOBAL INSTANCES
# ---------------------------------------------------------------------------
db = Database()
verifier = IDCardVerifier()
faq_module = FAQModule(CollegeInfo)
llm = OllamaLLM(model="llama3.2:latest")


# ---------------------------------------------------------------------------
# ROUTES
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template(
        "index.html",
        college=CollegeInfo,
        events=EventCatalog.as_json(),
    )


@app.route("/api/event-details")
def api_event_details():
    name = request.args.get("name", "")
    match = EventCatalog.find_event(name)
    if not match:
        return jsonify({"found": False}), 404
    category, event = match
    return jsonify({
        "found": True, "event": event, "category": category,
        "venue": CollegeInfo.VENUE,
    })


@app.route("/api/register", methods=["POST"])
def api_register():
    full_name = request.form.get("full_name", "")
    college_name = request.form.get("college_name", "")
    student_id = request.form.get("student_id", "")
    department = request.form.get("department", "")
    year_of_study = request.form.get("year_of_study", "")
    mobile_number = request.form.get("mobile_number", "")
    email = request.form.get("email", "")
    selected_events_raw = request.form.get("selected_events", "")
    selected_events = [e for e in selected_events_raw.split("||") if e]

    errors = {}
    if not Validator.non_empty(full_name):
        errors["full_name"] = "Full name is required."
    if not Validator.non_empty(college_name):
        errors["college_name"] = "College name is required."
    if not Validator.non_empty(department):
        errors["department"] = "Department is required."
    if not Validator.valid_year(year_of_study):
        errors["year_of_study"] = "Select a valid year of study."
    if not Validator.valid_mobile(mobile_number):
        errors["mobile_number"] = "Enter a valid 10-digit Indian mobile number."
    if not Validator.valid_email(email):
        errors["email"] = "Enter a valid email address."
    if not selected_events:
        errors["selected_events"] = "Select at least one event."

    id_card = request.files.get("id_card")
    if not id_card or id_card.filename == "":
        errors["id_card"] = "College ID card image is required."

    if errors:
        return jsonify({"success": False, "errors": errors}), 400

    if not OCR_AVAILABLE:
        return jsonify({
            "success": False,
            "errors": {"id_card": "OCR is not installed on the server (pytesseract/Pillow)."},
        }), 500

    filename = secure_filename(f"{uuid.uuid4().hex}_{id_card.filename}")
    saved_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    id_card.save(saved_path)

    result = verifier.verify(full_name, college_name, saved_path)
    if not result["verified"]:
        return jsonify({
            "success": False,
            "errors": {"id_card": result["reason"]},
        }), 400

    sequence_number = db.get_next_sequence_number()
    registration_id = f"JTBCA{CollegeInfo.FEST_YEAR}-{sequence_number}"

    record = {
        "registration_id": registration_id,
        "full_name": full_name,
        "college_name": college_name,
        "student_id": student_id,
        "department": department,
        "year_of_study": year_of_study,
        "mobile_number": mobile_number,
        "email": email,
        "selected_events": ", ".join(selected_events),
        "verification_status": "VERIFIED",
        "registration_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    saved = db.save_registration(record)
    if not saved:
        return jsonify({"success": False, "errors": {"general": "Could not save registration."}}), 500

    return jsonify({
        "success": True,
        "registration_id": registration_id,
        "full_name": full_name,
        "college_name": college_name,
        "selected_events": selected_events,
        "status": "VERIFIED",
    })


@app.route("/api/faq", methods=["POST"])
def api_faq():
    data = request.get_json(silent=True) or {}
    question = data.get("question", "").strip()
    if not question:
        return jsonify({"answer": "Please enter a question.", "source": "error"}), 400
    answer, source = faq_module.answer(question, llm=llm)
    return jsonify({"answer": answer, "source": source})


@app.route("/api/faq-list")
def api_faq_list():
    return jsonify({"questions": [q.title() + "?" for q in faq_module.faqs.keys()]})


@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json(silent=True) or {}
    message = data.get("message", "").strip()
    if not message:
        return jsonify({"reply": "Please type a message."}), 400

    if not llm.is_available():
        return jsonify({
            "reply": (
                "The AI Assistant is currently unavailable. Make sure Ollama "
                "is running locally and 'ollama pull llama3.2' has been run."
            ),
        }), 503

    history = session.get("chat_history", [])
    try:
        reply = llm.ask(message, conversation_history=history)
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant", "content": reply})
        session["chat_history"] = history[-20:]
        return jsonify({"reply": reply})
    except RuntimeError as e:
        return jsonify({"reply": f"Sorry, I ran into an issue - {e}"}), 502


@app.route("/api/chat/reset", methods=["POST"])
def api_chat_reset():
    session.pop("chat_history", None)
    return jsonify({"success": True})


@app.route("/api/status")
def api_status():
    return jsonify({
        "ocr_available": OCR_AVAILABLE,
        "llm_available": llm.is_available(),
    })


if __name__ == "__main__":
    if not OCR_AVAILABLE:
        print("WARNING: pytesseract / Pillow not installed. ID verification disabled.")
    if not REQUESTS_AVAILABLE:
        print("WARNING: 'requests' not installed. AI Assistant disabled.")
    app.run(debug=True, host="0.0.0.0", port=5000)