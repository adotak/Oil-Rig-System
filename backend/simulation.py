"""Simulated rig: four valves that can leak, fail, shut down and be repaired, and three robots."""
import math
import random
from datetime import timedelta

import models
from database import SessionLocal, utcnow
from domain.core import Position3D, ValveState
from domain.robotics import MovementArm, TaskArm
from domain.valves import ButterflyValve, CheckValve, GateValve, PressureReliefValve

REPAIR_TICKS = 10  # a tick is two seconds
ROBOT_REPAIR_TICKS = 10
WARNING_RATIO = 0.93
MIN_DISPATCH_BATTERY = 60  # enough to cross the whole map
HISTORY = timedelta(hours=6)

EQUIPMENT = [
    ("V-101", "Main Inlet Valve", "Valve"),
    ("P-201", "Water Injection Pump", "Pump"),
    ("K-102", "High-Pressure Compressor", "Compressor"),
    ("S-441", "H2S Sensor Array", "Sensor"),
]
valves = {
    "V-101": ButterflyValve("V-101", "Sector A"),
    "P-201": GateValve("P-201", "Sector B"),
    "K-102": CheckValve("K-102", "Sector C"),
    "S-441": PressureReliefValve("S-441", "Sector D"),
}

agv = MovementArm("AGV-1")
drone = MovementArm("Drone-A")
drone.type_str = "Air"
inspector = TaskArm("Insp-Bot")
robots = [agv, drone, inspector]

SECTORS = {"A": (20, 20), "B": (80, 20), "C": (20, 80), "D": (80, 80)}
VIOLATIONS = ["Missing Helmet", "Unauthorized Zone Access", "Oil Leak (Minor)", "Corrosion Detected"]

pending_shutdowns: list[str] = []
offline_ticks: dict[str, int] = {}
robot_down_ticks: dict[str, int] = {}
tick = 0


def request_shutdown(equipment_id: str) -> bool:
    """Queue an emergency shutdown for the next tick. False if there is no such equipment."""
    if equipment_id not in valves:
        return False
    if equipment_id not in pending_shutdowns:
        pending_shutdowns.append(equipment_id)
    return True


def seed_equipment():
    """Start from a healthy, running rig."""
    pending_shutdowns.clear()
    offline_ticks.clear()
    robot_down_ticks.clear()
    for valve in valves.values():
        valve.perform_maintenance()
        valve.open()
    for robot, (x, y), state in ((agv, (10, 40), "Idle"), (drone, (80, 20), "Patrol"), (inspector, (50, 90), "Idle")):
        robot.recover()
        robot.battery_level = 100
        robot.position = Position3D(x, y, 0)
        robot.status_text = state
    with SessionLocal() as db:
        for eq_id, name, kind in EQUIPMENT:
            eq = db.get(models.Equipment, eq_id)
            if eq is None:
                db.add(models.Equipment(id=eq_id, name=name, type=kind, status="Operational",
                                        health_score=100.0, failure_probability=0.0))
            else:
                eq.status, eq.health_score, eq.failure_probability = "Operational", 100.0, 0.0
        db.commit()


def dispatch_robot(sector):
    """Send the nearest free robot to a sector. Returns its id, or None if none is free."""
    if sector not in SECTORS:
        return None
    x, y = SECTORS[sector]
    free = [r for r in robots if r.status_text in ("Idle", "Patrol") and r.battery_level >= MIN_DISPATCH_BATTERY]
    if not free:
        return None
    robot = min(free, key=lambda r: math.hypot(r.position.x - x, r.position.y - y))
    robot.target_pos = Position3D(x, y, 0)
    robot.status_text = "Dispatched"
    return robot.arm_id


def _step_robot(robot):
    if robot.status_text == "Dispatched":
        robot.move_to(robot.target_pos)
        if robot.is_operational and math.hypot(robot.target_pos.x - robot.position.x,
                                               robot.target_pos.y - robot.position.y) < 2:
            robot.status_text = "Inspecting"
    elif robot.status_text == "Inspecting":
        if random.random() < 0.2:
            robot.status_text = "Patrol" if robot is drone else "Idle"
    elif robot.status_text == "FAULT":
        robot_down_ticks[robot.arm_id] = robot_down_ticks.get(robot.arm_id, 0) + 1
        if robot_down_ticks[robot.arm_id] >= ROBOT_REPAIR_TICKS:
            robot_down_ticks[robot.arm_id] = 0
            robot.recover()
    else:
        robot.charge()
        if robot.status_text == "Patrol":
            robot.position.x = max(0, min(100, robot.position.x + random.uniform(-1, 1)))
            robot.position.y = max(0, min(100, robot.position.y + random.uniform(-1, 1)))


def _robot_state(robot):
    target = getattr(robot, "target_pos", robot.position)
    return {"id": robot.arm_id, "type": robot.type_str, "status": robot.status_text, "x": robot.position.x,
            "y": robot.position.y, "target_x": target.x, "target_y": target.y, "battery": robot.battery_level}


def _step_equipment(db, eq, events):
    valve = valves[eq.id]
    if eq.status == "Offline":
        offline_ticks[eq.id] = offline_ticks.get(eq.id, 0) + 1
        if offline_ticks[eq.id] >= REPAIR_TICKS:
            valve.perform_maintenance()
            valve.open()
            eq.status, eq.health_score, eq.failure_probability = "Operational", 100.0, 0.0
            events.append({"equipment_id": eq.id, "metric": "repaired"})
        return

    valve.monitor()
    ratio = valve.pressure_ratio
    db.add(models.SensorReading(equipment_id=eq.id, metric="pressure", value=round(valve.current_pressure, 1)))
    # Health falls from 100% at normal pressure to 0% at the pressure where the valve fails.
    eq.health_score = round(max(0.0, min(100.0, 100 * (ratio - 0.75) / (0.98 - 0.75))), 1)
    eq.failure_probability = round(1 - eq.health_score / 100, 3)
    eq.last_updated = utcnow()
    events.append({"equipment_id": eq.id, "metric": "pressure", "value": valve.current_pressure, "ratio": ratio})
    if valve.state == ValveState.FAULT:
        eq.status = "Critical"
        events.append({"equipment_id": eq.id, "metric": "status", "value": "Critical", "ratio": ratio})
    else:
        eq.status = "Warning" if ratio < WARNING_RATIO else "Operational"


def step_simulation():
    """Advance the rig by one tick. Returns (events for the agents, robot positions, equipment)."""
    global tick
    tick += 1
    events = []
    with SessionLocal() as db:
        equipment = {eq.id: eq for eq in db.query(models.Equipment).order_by(models.Equipment.id)}
        while pending_shutdowns:
            eq = equipment[pending_shutdowns.pop()]
            valves[eq.id].close()
            eq.status = "Offline"
            offline_ticks[eq.id] = 0
        for eq in equipment.values():
            _step_equipment(db, eq, events)
        for robot in robots:
            _step_robot(robot)
        if random.random() < 0.05:  # STUB: stands in for a camera model
            events.append({"equipment_id": "CV_CAM_01", "metric": "cv_safety_violation",
                           "value": random.choice(VIOLATIONS), "sector": random.choice(list(SECTORS))})
        if tick % 300 == 0:
            db.query(models.SensorReading).filter(models.SensorReading.timestamp < utcnow() - HISTORY).delete()
        db.commit()
        state = [{"id": eq.id, "name": eq.name, "status": eq.status, "health": eq.health_score}
                 for eq in equipment.values()]
    return events, [_robot_state(r) for r in robots], state
