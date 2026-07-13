"""
app.py — Startup Blueprint Generator
IBM watsonx.ai (Granite) + LangChain RAG + Flask
Project  : deb3c1c3-89b2-4897-a53b-fde0e8ab8b18
API Key  : loaded from .env  SOO
"""   

import os, json, uuid, logging, textwrap, re
from datetime import datetime
from pathlib import Path

from flask import (Flask, render_template, request,
                   jsonify, session, send_file, redirect, url_for)
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv
from werkzeug.utils import secure_filename
from markupsafe import Markup

from ibm_watsonx_ai import APIClient, Credentials
from ibm_watsonx_ai.foundation_models import ModelInference

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib import colors

from agent_config import AGENT_INSTRUCTIONS
from rag_pipeline import rag
import cos_storage

# ---------------------------------------------------------------------------
load_dotenv()
# ---------------------------------------------------------------------------

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s")
logger = logging.getLogger(__name__)

# ===========================================================================
#  Flask app
# ===========================================================================
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "blueprint-ai-secret-2025")
CORS(app)

BASE_DIR = Path(__file__).parent
db_url = os.getenv("DATABASE_URL") or os.getenv("DATABASE_URI")
if db_url and db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)
if not db_url:
    db_url = f"sqlite:///{BASE_DIR / 'startup_blueprint.db'}"
app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("MAX_UPLOAD_MB", 50)) * 1024 * 1024

UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"
UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

db = SQLAlchemy(app)

# ── Jinja2 nl2br filter ──────────────────────────────────────────────────────
@app.template_filter("nl2br")
def nl2br(value: str) -> Markup:
    if not value:
        return Markup("")
    value = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', value)
    lines  = value.split("\n")
    out    = []
    for line in lines:
        s = line.strip()
        if not s:
            out.append("<br/>")
        elif s.startswith(("- ", "• ", "* ")):
            out.append(f'<p class="mb-1 ps-3">&#8226; {s[2:]}</p>')
        elif re.match(r'^\d+\.\s', s):
            out.append(f'<p class="mb-1 ps-3">{s}</p>')
        elif s.startswith("### "):
            out.append(f'<h6 class="fw-bold mt-3 mb-1">{s[4:]}</h6>')
        elif s.startswith("## "):
            out.append(f'<h5 class="fw-bold mt-3 mb-2 text-primary">{s[3:]}</h5>')
        elif s.startswith("# "):
            out.append(f'<h4 class="fw-bold mt-3 mb-2">{s[2:]}</h4>')
        else:
            out.append(f'<p class="mb-1">{s}</p>')
    return Markup("".join(out))

# ===========================================================================
#  Models
# ===========================================================================
class BlueprintProject(db.Model):
    __tablename__ = "blueprint_projects"
    id         = db.Column(db.String(36), primary_key=True,
                           default=lambda: str(uuid.uuid4()))
    title      = db.Column(db.String(255), nullable=False)
    idea       = db.Column(db.Text, nullable=False)
    blueprint  = db.Column(db.Text)
    roadmap    = db.Column(db.Text)
    score      = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow,
                           onupdate=datetime.utcnow)

class ChatMessage(db.Model):
    __tablename__ = "chat_messages"
    id         = db.Column(db.Integer, primary_key=True, autoincrement=True)
    project_id = db.Column(db.String(36), db.ForeignKey("blueprint_projects.id"))
    role       = db.Column(db.String(20))
    content    = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

with app.app_context():
    db.create_all()

# ===========================================================================
#  IBM watsonx.ai
# ===========================================================================
_PLACEHOLDERS = {"your_watsonx_project_id_here", "your_ibm_cloud_api_key_here", "", None}

class WatsonxConfigError(Exception):
    pass

def _check_env():
    api_key    = os.getenv("IBM_API_KEY", "").strip()
    project_id = os.getenv("WATSONX_PROJECT_ID", "").strip()
    url        = os.getenv("WATSONX_URL",
                           "https://eu-gb.ml.cloud.ibm.com").strip()
    if api_key in _PLACEHOLDERS:
        raise WatsonxConfigError(
            "IBM_API_KEY is missing. Add it to your .env file.")
    if project_id in _PLACEHOLDERS:
        raise WatsonxConfigError(
            "WATSONX_PROJECT_ID is missing. "
            "Go to dataplatform.cloud.ibm.com → your project → "
            "Manage tab → copy the Project ID UUID.")
    return api_key, project_id, url

_model_cache: ModelInference | None = None

def get_model() -> ModelInference:
    global _model_cache
    if _model_cache is not None:
        return _model_cache
    api_key, project_id, url = _check_env()
    creds  = Credentials(api_key=api_key, url=url)
    client = APIClient(creds)
    cfg    = AGENT_INSTRUCTIONS["watsonx"]
    params = {
        "decoding_method":    cfg["parameters"]["decoding_method"],
        "max_new_tokens":     cfg["parameters"]["max_new_tokens"],
        "min_new_tokens":     cfg["parameters"]["min_new_tokens"],
        "repetition_penalty": cfg["parameters"]["repetition_penalty"],
    }
    _model_cache = ModelInference(
        model_id=cfg["model_id"],
        api_client=client,
        project_id=project_id,
        params=params,
    )
    logger.info("watsonx model '%s' ready.", cfg["model_id"])
    return _model_cache

_AUTH_KEYS = ("401", "Unauthorized", "WSCPA0000E", "Cannot set Project",
              "Access denied", "Failed to verify")

def _generate(prompt: str) -> str:
    try:
        result = get_model().generate_text(prompt=prompt)
        return result.strip() if result else "No response. Please try again."
    except WatsonxConfigError as e:
        return f"CONFIG_ERROR:{e}"
    except Exception as e:
        s = str(e)
        if any(k in s for k in _AUTH_KEYS):
            return f"CONFIG_ERROR:{s}"
        logger.error("LLM error: %s", s)
        return f"Error: {s}"

# ===========================================================================
#  Prompt builders
# ===========================================================================
def _sys() -> str:
    ai = AGENT_INSTRUCTIONS
    return (
        f"{ai['personality']}\n"
        f"Specializations: {', '.join(ai['specializations'])}.\n"
        f"Country focus: {ai['country_preference']}.\n"
        f"{ai['safety']['legal_disclaimer']}"
    )

def blueprint_prompt(idea: str, ctx: str, sections: list) -> str:
    """Build a prompt for a subset of blueprint sections."""
    secs = "\n".join(f"  {i+1}. {s}" for i, s in enumerate(sections))
    return textwrap.dedent(f"""
        {_sys()}

        RETRIEVED CONTEXT:
        {ctx or 'No documents uploaded — use training knowledge.'}

        STARTUP IDEA:
        {idea}

        Generate the following Startup Blueprint sections.
        Use ## before EACH section heading exactly as written below.
        Be specific, data-driven, and India-focused.
        Include real numbers, percentages, and actionable recommendations.

        SECTIONS TO GENERATE:
        {secs}

        Start immediately with ## {sections[0]}
    """).strip()

def roadmap_prompt(idea: str, bp_summary: str, start_day: int, end_day: int) -> str:
    res = ", ".join(AGENT_INSTRUCTIONS["roadmap"]["resource_preferences"])
    include_milestones = (start_day == 1)
    milestone_schema = (
        ',\n          "weekly_milestones": {"week_1":"string","week_2":"string",'
        '"week_3":"string","week_4":"string"}'
        if include_milestones else ""
    )
    return textwrap.dedent(f"""
        {_sys()}

        STARTUP IDEA: {idea}
        BLUEPRINT SUMMARY: {bp_summary[:600]}

        Generate days {start_day} to {end_day} of a 30-DAY STARTUP LAUNCH ROADMAP as valid JSON only.
        Schema:
        {{
          "days": [
            {{
              "day": {start_day},
              "theme": "string",
              "daily_goal": "string",
              "tasks": ["task1","task2","task3"],
              "deliverables": ["del1","del2"],
              "free_resources": ["res1","res2"],
              "ai_tips": "string",
              "expected_outcome": "string"
            }}
          ]{milestone_schema}
        }}

        Preferred resources to reference: {res}
        Include ALL days from {start_day} to {end_day}. Return ONLY valid JSON — no extra text.
    """).strip()

def chat_prompt(history: list, msg: str, ctx: str) -> str:
    convo = "\n".join(
        f"{'User' if m['role']=='user' else 'BlueprintAI'}: {m['content']}"
        for m in history[-6:])
    return textwrap.dedent(f"""
        {_sys()}

        CONTEXT: {ctx or 'None available.'}

        CONVERSATION:
        {convo}

        User: {msg}
        BlueprintAI:
    """).strip()

# ===========================================================================
#  Helpers
# ===========================================================================
def parse_sections(raw: str) -> dict:
    """
    Parse LLM output into {section_name: body} dict.

    Handles all heading variants the LLM produces:
      ## Executive Summary
      ## 1. Executive Summary
      ## 1. Executive Summary:
      ##Executive Summary          (no space)
      ## **Executive Summary**     (bold markers)
    """
    sections = {}
    # Normalise: split on any ## heading regardless of leading newline
    parts = re.split(r"\n?##\s*", raw)
    for part in parts:
        if not part.strip():
            continue
        lines   = part.strip().split("\n", 1)
        raw_heading = lines[0].strip()
        # Strip leading "1. " / "1) " numbering
        raw_heading = re.sub(r"^\d+[.)]\s*", "", raw_heading)
        # Strip markdown bold markers and trailing colon/spaces
        raw_heading = raw_heading.replace("**", "").strip().rstrip(":")
        if not raw_heading:
            continue
        body = lines[1].strip() if len(lines) > 1 else ""
        sections[raw_heading] = body
    return sections

def readiness_score(bp: dict) -> int:
    filled = sum(1 for v in bp.values() if len(v) > 50)
    total  = max(len(AGENT_INSTRUCTIONS["blueprint_sections"]), 1)
    return min(100, int((filled / total) * 100))

# ===========================================================================
#  Routes — Pages
# ===========================================================================
@app.route("/setup")
def setup_guide():
    error = request.args.get("error", "WATSONX_PROJECT_ID is not set.")
    return render_template("setup_guide.html", error=error)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/dashboard")
def dashboard():
    projects = (BlueprintProject.query
                .order_by(BlueprintProject.created_at.desc())
                .limit(20).all())
    return render_template("dashboard.html", projects=projects)

@app.route("/project/<pid>")
def project_view(pid):
    p  = BlueprintProject.query.get_or_404(pid)
    bp = json.loads(p.blueprint) if p.blueprint else {}
    rm = json.loads(p.roadmap)   if p.roadmap   else {}
    return render_template("blueprint.html", project=p, blueprint=bp,
                           roadmap=rm,
                           sections=AGENT_INSTRUCTIONS["blueprint_sections"])

@app.route("/roadmap/<pid>")
def roadmap_view(pid):
    p  = BlueprintProject.query.get_or_404(pid)
    rm = json.loads(p.roadmap) if p.roadmap else {}
    return render_template("roadmap.html", project=p, roadmap=rm)

@app.route("/upload")
def upload_page():
    return render_template("upload.html")

@app.route("/chat")
def chat_page():
    return render_template("chat.html")

# ===========================================================================
#  Routes — API
# ===========================================================================
@app.route("/api/watsonx-status")
def watsonx_status():
    try:
        _check_env()
        return jsonify({"configured": True,  "message": "Credentials valid."})
    except WatsonxConfigError as e:
        return jsonify({"configured": False, "message": str(e)})

@app.route("/api/generate-blueprint", methods=["POST"])
def generate_blueprint():
    data = request.get_json(force=True)
    idea = (data.get("idea") or "").strip()
    if not idea or len(idea) < 20:
        return jsonify({"error": "Please describe your idea in at least 20 characters."}), 400

    ctx        = rag.retrieve(idea) if AGENT_INSTRUCTIONS["rag"]["enabled"] else ""
    all_secs   = AGENT_INSTRUCTIONS["blueprint_sections"]
    mid        = len(all_secs) // 2
    secs_p1    = all_secs[:mid]   # first 15 sections
    secs_p2    = all_secs[mid:]   # last 16 sections

    # ── Blueprint Part 1 ──────────────────────────────────────────────────────
    raw1 = _generate(blueprint_prompt(idea, ctx, secs_p1))
    if raw1.startswith("CONFIG_ERROR:"):
        return jsonify({"error": raw1[len("CONFIG_ERROR:"):],
                        "setup_required": True, "setup_url": "/setup"}), 503
    if raw1.startswith("Error:"):
        return jsonify({"error": f"Blueprint Part 1 failed: {raw1[6:]}"}), 500

    # ── Blueprint Part 2 ──────────────────────────────────────────────────────
    raw2 = _generate(blueprint_prompt(idea, ctx, secs_p2))
    if raw2.startswith("CONFIG_ERROR:"):
        return jsonify({"error": raw2[len("CONFIG_ERROR:"):],
                        "setup_required": True, "setup_url": "/setup"}), 503
    if raw2.startswith("Error:"):
        return jsonify({"error": f"Blueprint Part 2 failed: {raw2[6:]}"}), 500

    # Merge both halves — later keys overwrite duplicates
    secs  = {**parse_sections(raw1), **parse_sections(raw2)}
    score = readiness_score(secs)

    def _parse_roadmap_json(text: str) -> dict:
        try:
            start = text.find('{')
            if start == -1:
                return {}
            count = 0
            in_string = False
            escape = False
            for i in range(start, len(text)):
                char = text[i]
                if escape:
                    escape = False
                    continue
                if char == '\\':
                    escape = True
                    continue
                if char == '"':
                    in_string = not in_string
                    continue
                if not in_string:
                    if char == '{':
                        count += 1
                    elif char == '}':
                        count -= 1
                        if count == 0:
                            json_str = text[start:i+1]
                            return json.loads(json_str)
            return {}
        except Exception:
            return {}

    gen_rm1 = _generate(roadmap_prompt(idea, raw, 1, 15))
    if gen_rm1.startswith("CONFIG_ERROR:"):
        err = gen_rm1[len("CONFIG_ERROR:"):]
        return jsonify({"error": err, "setup_required": True, "setup_url": "/setup"}), 503
    if gen_rm1.startswith("Error:"):
        return jsonify({"error": f"Roadmap Generation Part 1 failed: {gen_rm1[6:]}"}), 500

    gen_rm2 = _generate(roadmap_prompt(idea, raw, 16, 30))
    if gen_rm2.startswith("CONFIG_ERROR:"):
        err = gen_rm2[len("CONFIG_ERROR:"):]
        return jsonify({"error": err, "setup_required": True, "setup_url": "/setup"}), 503
    if gen_rm2.startswith("Error:"):
        return jsonify({"error": f"Roadmap Generation Part 2 failed: {gen_rm2[6:]}"}), 500

    rm1 = _parse_roadmap_json(gen_rm1)
    rm2 = _parse_roadmap_json(gen_rm2)

    rm = {
        "days": (rm1.get("days") or []) + (rm2.get("days") or []),
        "weekly_milestones": rm1.get("weekly_milestones") or rm2.get("weekly_milestones") or {},
    }

    title = idea[:80] + ("…" if len(idea) > 80 else "")
    proj  = BlueprintProject(title=title, idea=idea,
                              blueprint=json.dumps(secs),
                              roadmap=json.dumps(rm), score=score)
    db.session.add(proj)
    db.session.commit()

    return jsonify({"project_id": proj.id, "title": title,
                    "blueprint": secs, "roadmap": rm, "score": score})

@app.route("/api/chat", methods=["POST"])
def chat():
    data       = request.get_json(force=True)
    message    = (data.get("message") or "").strip()
    project_id = data.get("project_id")
    if not message:
        return jsonify({"error": "Message cannot be empty."}), 400

    history = []
    if project_id:
        rows = (ChatMessage.query
                .filter_by(project_id=project_id)
                .order_by(ChatMessage.created_at)
                .limit(12).all())
        history = [{"role": r.role, "content": r.content} for r in rows]

    ctx   = rag.retrieve(message)
    reply = _generate(chat_prompt(history, message, ctx))

    if reply.startswith("CONFIG_ERROR:"):
        err = reply[len("CONFIG_ERROR:"):]
        return jsonify({"error": err, "setup_required": True, "setup_url": "/setup"}), 503

    if project_id:
        db.session.add(ChatMessage(project_id=project_id, role="user",
                                   content=message))
        db.session.add(ChatMessage(project_id=project_id, role="assistant",
                                   content=reply))
        db.session.commit()

    return jsonify({"reply": reply})

@app.route("/api/upload-document", methods=["POST"])
def upload_document():
    if "file" not in request.files:
        return jsonify({"error": "No file provided."}), 400
    f   = request.files["file"]
    ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
    if ext not in ("pdf", "txt"):
        return jsonify({"error": "Only PDF and TXT files accepted."}), 400
    name = secure_filename(f.filename)
    path = UPLOAD_FOLDER / name
    f.save(str(path))
    # Persist to IBM COS so the file survives Render redeploys
    cos_ok = cos_storage.upload_file(str(path), f"uploads/{name}")
    chunks = rag.ingest_file(str(path))
    return jsonify({"message": f"Ingested {chunks} chunks from {name}.",
                    "filename": name, "chunks": chunks,
                    "cos_stored": cos_ok})

@app.route("/api/projects")
def list_projects():
    ps = (BlueprintProject.query
          .order_by(BlueprintProject.created_at.desc())
          .limit(50).all())
    return jsonify([{"id": p.id, "title": p.title, "score": p.score,
                     "created_at": p.created_at.isoformat()} for p in ps])

@app.route("/api/projects/<pid>")
def get_project(pid):
    p = BlueprintProject.query.get_or_404(pid)
    return jsonify({"id": p.id, "title": p.title, "idea": p.idea,
                    "blueprint": json.loads(p.blueprint) if p.blueprint else {},
                    "roadmap":   json.loads(p.roadmap)   if p.roadmap   else {},
                    "score": p.score,
                    "created_at": p.created_at.isoformat()})

@app.route("/api/projects/<pid>", methods=["DELETE"])
def delete_project(pid):
    p = BlueprintProject.query.get_or_404(pid)
    ChatMessage.query.filter_by(project_id=pid).delete()
    db.session.delete(p)
    db.session.commit()
    return jsonify({"message": "Deleted."})

@app.route("/api/export-pdf/<pid>")
def export_pdf(pid):
    p  = BlueprintProject.query.get_or_404(pid)
    bp = json.loads(p.blueprint) if p.blueprint else {}
    out = BASE_DIR / "exports" / f"blueprint_{pid[:8]}.pdf"
    out.parent.mkdir(exist_ok=True)
    _build_pdf(p, bp, str(out))
    # Persist exported PDF to IBM COS
    cos_storage.upload_file(str(out), f"exports/blueprint_{pid[:8]}.pdf")
    return send_file(str(out), as_attachment=True,
                     download_name=f"blueprint_{p.title[:30]}.pdf")

# ===========================================================================
#  PDF builder
# ===========================================================================
def _build_pdf(p, bp, path):
    doc    = SimpleDocTemplate(path, pagesize=A4,
                               leftMargin=2*cm, rightMargin=2*cm,
                               topMargin=2*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()
    story  = []
    t1 = ParagraphStyle("T1", parent=styles["Title"],
                         fontSize=22, textColor=colors.HexColor("#1e3a5f"))
    h2 = ParagraphStyle("H2", parent=styles["Heading2"],
                         fontSize=13, textColor=colors.HexColor("#3b82d4"),
                         spaceBefore=14, spaceAfter=4)
    bd = ParagraphStyle("BD", parent=styles["Normal"],
                         fontSize=10, leading=15, spaceAfter=6)

    story += [Paragraph("Startup Blueprint", t1),
              Paragraph(p.title, styles["Heading1"]),
              Paragraph(f"Generated {p.created_at.strftime('%B %d, %Y')} "
                        f"| Readiness Score: {p.score}/100", styles["Normal"]),
              Spacer(1, 0.4*cm),
              HRFlowable(width="100%", thickness=1,
                         color=colors.HexColor("#3b82d4")),
              Spacer(1, 0.4*cm)]

    for sec in AGENT_INSTRUCTIONS["blueprint_sections"]:
        content = bp.get(sec, "")
        if not content:
            continue
        story.append(Paragraph(sec, h2))
        for line in content.split("\n"):
            line = line.strip()
            if not line:
                story.append(Spacer(1, 0.2*cm))
                continue
            safe = (line.replace("&","&amp;")
                       .replace("<","&lt;")
                       .replace(">","&gt;"))
            story.append(Paragraph(safe, bd))
        story.append(Spacer(1, 0.3*cm))

    story += [HRFlowable(width="100%", thickness=0.5, color=colors.grey),
              Spacer(1, 0.2*cm),
              Paragraph(AGENT_INSTRUCTIONS["safety"]["legal_disclaimer"],
                        ParagraphStyle("disc", parent=styles["Normal"],
                                       fontSize=8, textColor=colors.grey))]
    doc.build(story)

# ===========================================================================
#  Startup — lazy RAG init so gunicorn opens its port BEFORE the model loads
# ===========================================================================
_rag_initialised = False

@app.before_request
def _lazy_rag_init():
    global _rag_initialised
    if not _rag_initialised:
        _rag_initialised = True
        rag.initialize()

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_ENV", "development") == "development",
            host="0.0.0.0", port=int(os.getenv("PORT", 10000)))
