"""All values and manuals are fictional and for software demonstrations only."""
from datetime import UTC, datetime

from sqlalchemy import select

from app.ai.retrieval import ingest
from app.database.models import Incident, Machine

ASSETS = [
    ("M-101", "Hydraulic Press", "Body shop · Cell A", "NORMAL", 48, 65, 155, "HP-12",
     "Hydraulic pressure loss", "A seal leak or restricted hydraulic filter can cause pressure loss.",
     "Request inspection of the hydraulic circuit by qualified maintenance; compare pressure trends.",
     "Seal wear", "Maintenance logged a seal replacement after isolation."),
    ("M-102", "CNC Milling Machine", "Machining · Cell B", "ALERT", 86, 70, 4.2, "CL-07",
     "Overheating and coolant circulation", "Reduced coolant circulation, a blocked coolant filter, or cooling pump degradation can cause high temperature.",
     "Request a qualified technician to review coolant flow readings, filter condition and pump status using the approved site procedure.",
     "Blocked coolant filter", "Qualified maintenance replaced the filter and verified temperature recovery."),
    ("M-103", "Industrial Compressor", "Utilities · Bay 3", "WARNING", 68, 80, 6.1, "AC-04",
     "Low air pressure and compressor noise", "Low receiver pressure may be associated with air leakage or a restricted intake filter.",
     "Review pressure trend and request inspection of air leaks and intake condition by qualified maintenance.",
     "Intake restriction", "Maintenance documented intake filter replacement."),
    ("M-104", "Conveyor Drive", "Assembly · Line 2", "NORMAL", 43, 60, 1.1, "CV-09",
     "Conveyor vibration and bearing noise", "Unusual vibration may indicate belt misalignment or bearing wear.",
     "Review vibration logs and request a qualified conveyor inspection under an approved isolation procedure.",
     "Bearing wear", "Engineering logged bearing inspection and corrective maintenance."),
    ("M-105", "Cooling Pump", "Paint shop · Loop 1", "NORMAL", 38, 55, 3.8, "CP-03",
     "Cooling pump flow and pressure", "Reduced pump flow may arise from a restricted strainer or insufficient supply.",
     "Compare flow and pressure trends and request a qualified pump inspection.",
     "Restricted strainer", "Maintenance documented strainer service and flow recovery."),
]


def seed(db, settings):
    if db.scalar(select(Machine.code).limit(1)):
        return
    if settings.embedding_provider != "local":
        # For Gemini embeddings, seed uses the configured real provider and needs the key.
        pass
    for code, name, loc, status, temp, limit, pressure, error, topic, cause, action, root, fix in ASSETS:
        db.add(Machine(code=code, name=name, location=loc, status=status, temperature=temp,
                       temperature_limit=limit, pressure=pressure))
        db.flush()
        db.add(Incident(machine_id=code, error_code=error, summary=topic, root_cause=root,
                        resolution=fix, occurred_at=datetime(2026, 11, 12, 9, 30, tzinfo=UTC)))
        manual = f"""# {topic}
Synthetic training evidence for {code} {name}. Possible causes: {cause} Recommended action: {action}
# Temperature and monitoring
The simulated alert threshold for {code} is {limit} degrees Celsius. Compare readings with recent telemetry and report unusual changes.
"""
        ingest(db, settings, f"{code}-manual.md", manual.encode(), f"{code} Maintenance Manual", "Manual", "1.0", code, "engineer")
        sop = f"""# {name} maintenance escalation
Synthetic SOP for {code}. If an alert persists, notify the shift supervisor and request a maintenance ticket. Do not control equipment through the copilot. Any physical inspection must follow qualified site personnel's approved safety procedures.
"""
        ingest(db, settings, f"{code}-sop.md", sop.encode(), f"{code} Escalation SOP", "SOP", "1.0", code, "engineer")
    ingest(db, settings, "safety.md", b"# Safety and approvals\nSynthetic site policy: only authorized personnel may operate or service equipment. Escalate abnormal readings to the supervisor. Digital maintenance tickets require human approval.",
           "Site Safety Policy", "SOP", "1.0", "", "engineer")
    ingest(db, settings, "supervisor.md", b"# Restricted shift review\nSupervisor-only archive: synthetic quality review record Q-847. Do not share beyond authorized supervisors.",
           "Supervisor Quality Archive", "Report", "1.0", "", "supervisor")
    db.commit()
