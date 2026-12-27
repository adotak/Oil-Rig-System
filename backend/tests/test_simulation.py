"""The rig must keep running: fail sometimes, get repaired, and never die for good."""
import random

import agents
import main
import simulation
from domain.core import ValveState


def by_id(payload):
    return {e["id"]: e for e in payload["equipment"]}


def test_rig_starts_running_and_stays_alive(client):
    random.seed(1)
    assert {e["status"] for e in main.run_tick()["equipment"]} == {"Operational"}
    offline = total = failures = repairs = robot_down = 0
    for _ in range(2000):
        payload = main.run_tick()
        offline += sum(e["status"] == "Offline" for e in payload["equipment"])
        robot_down += sum(r["status"] == "FAULT" for r in payload["robot_fleet"])
        total += 4
        failures += len(payload["rca_reports"])
        repairs += sum("back online" in m for m in payload["agent_logs"])
    assert failures > 5 and repairs > 5
    assert offline / total < 0.25
    assert robot_down / (2000 * 3) < 0.25


def test_leak_is_flagged_before_the_failure_then_repaired(client, monkeypatch):
    monkeypatch.setattr("domain.valves.LEAK_CHANCE", 0)
    agents.supervisor.sub_agents[0].last_alert.clear()
    quiet = [m for _ in range(200) for m in main.run_tick()["agent_logs"] if "ANOMALY" in m]
    assert len(quiet) <= 2  # healthy valves rarely raise a false alarm

    simulation.valves["P-201"].leaking = True
    flagged = failed = repaired = None
    for i in range(60):
        payload = main.run_tick()
        if flagged is None and any("ANOMALY" in m and "P-201" in m for m in payload["agent_logs"]):
            flagged = i
        if payload["rca_reports"]:
            failed = i
            assert payload["rca_reports"][0]["cause"] == "P-201"
        if any("P-201 repaired" in m for m in payload["agent_logs"]):
            repaired = i
            break
    assert flagged < failed < repaired
    assert by_id(main.run_tick())["P-201"]["status"] == "Operational"


def test_admin_shutdown_takes_equipment_offline(client, login):
    client.post("/api/esd", json={"equipment_id": "S-441"}, headers=login("admin"))
    assert by_id(main.run_tick())["S-441"]["status"] == "Offline"
    assert simulation.valves["S-441"].state == ValveState.CLOSED
