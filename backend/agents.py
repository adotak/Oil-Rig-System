"""Rule-based agents that react to rig events, plus the ORION chat assistant."""
import re

import joblib

import models
import simulation
from database import SessionLocal
from train_model import MODEL_PATH, train

ANOMALY_COOLDOWN = 15  # ticks before the same equipment is reported again


def load_model():
    return joblib.load(MODEL_PATH) if MODEL_PATH.exists() else train()


class MaintenanceAgent:
    """Spots leaks early: an IsolationForest flags pressure unlike a healthy valve's."""

    name = "Maintenance Agent"

    def __init__(self):
        self.model = load_model()
        self.last_alert = {}

    def process_event(self, event):
        eq_id = event["equipment_id"]
        if event["metric"] == "repaired":
            self.last_alert.pop(eq_id, None)
            return log("info", f"[{self.name}] {eq_id} repaired and back online.")
        if event["metric"] != "pressure" or event["ratio"] > 0.98:
            return None
        if simulation.tick - self.last_alert.get(eq_id, -ANOMALY_COOLDOWN) < ANOMALY_COOLDOWN:
            return None
        if self.model.predict([[event["ratio"]]])[0] != -1:
            return None
        self.last_alert[eq_id] = simulation.tick
        return log("alert", f"[{self.name}] ML ANOMALY ALERT: {eq_id} is at {event['ratio']:.0%} of its normal "
                            "pressure. Possible leak.")


class EmergencyAgent:
    name = "Emergency Agent"

    def process_event(self, event):
        if event["metric"] != "status" or event["value"] != "Critical":
            return None
        simulation.request_shutdown(event["equipment_id"])
        return log("critical", f"[{self.name}] CRITICAL: {event['equipment_id']} failed at {event['ratio']:.0%} of "
                               "normal pressure. Emergency shutdown (ESD) started.")


class SafetyAgent:
    name = "Safety Agent"

    def process_event(self, event):
        if event["metric"] != "cv_safety_violation":
            return None
        return log("warning", f"[{self.name}] SAFETY VIOLATION: {event['value']} in Sector {event['sector']}.")


class RoboticsAgent:
    name = "Robotics Swarm Controller"
    equipment_sectors = {"V-101": "A", "P-201": "B", "K-102": "C", "S-441": "D"}

    def process_event(self, event):
        if event["metric"] == "cv_safety_violation":
            sector, why = event["sector"], "safety violation"
        elif event["metric"] == "status" and event["value"] == "Critical":
            sector, why = self.equipment_sectors[event["equipment_id"]], f"failure of {event['equipment_id']}"
        else:
            return None
        robot = simulation.dispatch_robot(sector)
        if robot is None:
            return log("warning", f"[{self.name}] No free robot for Sector {sector} ({why}).")
        return log("info", f"[{self.name}] {robot} sent to Sector {sector}: {why}.")


class RootCauseEngine:
    """Looks upstream of a failed machine for one that is also losing pressure."""

    upstream = {"V-101": ["K-102"], "P-201": ["V-101"], "K-102": ["S-441", "V-101"], "S-441": ["P-201"]}

    def analyze_failure(self, equipment_id):
        suspects = [(simulation.valves[u].pressure_ratio, u) for u in self.upstream[equipment_id]]
        ratio, cause = min(suspects)
        if ratio < simulation.WARNING_RATIO:
            reason = (f"{cause} feeds {equipment_id} and was itself down to {ratio:.0%} of normal pressure, so the "
                      "problem probably started there.")
        else:
            cause = equipment_id
            reason = (f"Everything upstream of {equipment_id} was at normal pressure, so the leak is in "
                      f"{equipment_id} itself.")
        return {"type": "rca_report", "target": equipment_id, "cause": cause, "reason": reason}


def log(level, message):
    return {"type": "log", "level": level, "message": message}


class SupervisorAgent:
    def __init__(self):
        self.sub_agents = [MaintenanceAgent(), EmergencyAgent(), SafetyAgent(), RoboticsAgent()]
        self.rca_engine = RootCauseEngine()

    def handle(self, event):
        """Returns what the agents did about one event: log lines and, after a failure, a report."""
        actions = [a for a in (agent.process_event(event) for agent in self.sub_agents) if a]
        if event["metric"] == "status" and event["value"] == "Critical":
            actions.append(self.rca_engine.analyze_failure(event["equipment_id"]))
        return actions


class OrionAssistant:
    """Answers questions by looking up live data. It matches keywords; there is no language model."""

    def chat(self, message: str) -> str:
        words = set(re.findall(r"[a-z]+", message.lower()))
        mentioned = [eq for eq in simulation.valves if eq.lower() in message.lower()]
        if mentioned:
            return "\n\n".join(self.report(eq) for eq in mentioned)
        if words & {"robot", "robots", "swarm", "drone", "drones", "agv"}:
            return "\n".join(f"**{r.arm_id}:** {r.status_text}, battery {r.battery_level}%" for r in simulation.robots)
        if words & {"status", "all", "equipment", "rig", "summary", "problem", "problems", "wrong"}:
            with SessionLocal() as db:
                rows = db.query(models.Equipment).order_by(models.Equipment.id).all()
                return "\n".join(f"**{eq.id}** ({eq.name}): {eq.status}, health {eq.health_score:.0f}%" for eq in rows)
        if words & {"hello", "hi", "hey", "salam"}:
            return "Hello, I'm ORION. Ask me about a machine (like V-101), the robots, or the rig's status."
        return "I can report on a machine (V-101, P-201, K-102, S-441), the robots, or the rig's overall status."

    def report(self, eq_id):
        with SessionLocal() as db:
            eq = db.get(models.Equipment, eq_id)
            readings = db.query(models.SensorReading).filter(
                models.SensorReading.equipment_id == eq_id, models.SensorReading.metric == "pressure",
            ).order_by(models.SensorReading.id.desc()).limit(3).all()
            lines = [f"**{eq.name} ({eq.id})**", f"**Status:** {eq.status}", f"**Health:** {eq.health_score:.0f}%"]
            if readings:
                average = sum(r.value for r in readings) / len(readings)
                share = average / simulation.valves[eq_id].config.nominal_pressure
                lines.append(f"**Pressure:** {average:.0f}, {share:.0%} of normal")
            advice = {
                "Critical": "It has failed. Shutdown is starting.",
                "Offline": "It is shut down for repair and will restart on its own.",
                "Warning": "It is losing pressure. An admin can shut it down before it fails.",
            }.get(eq.status, "It is running normally.")
        return "\n".join([*lines, advice])


supervisor = SupervisorAgent()
orion = OrionAssistant()
