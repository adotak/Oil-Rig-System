"""Train the anomaly detector on simulated healthy valves.

The feature is pressure as a share of the valve's normal pressure, so one model fits all four valves.
Run `python train_model.py` to rebuild anomaly_model.joblib; the Docker image does this when it is built.
"""
from pathlib import Path

import joblib
from sklearn.ensemble import IsolationForest

from domain import valves as valve_domain

MODEL_PATH = Path(__file__).with_name("anomaly_model.joblib")


def healthy_readings(count=4000):
    kinds = (valve_domain.ButterflyValve, valve_domain.GateValve, valve_domain.CheckValve,
             valve_domain.PressureReliefValve)
    group = [kind("train", "lab") for kind in kinds]
    rows = []
    for valve in group:
        valve.open()
        for _ in range(count // len(group)):
            valve.monitor()
            if valve.leaking:  # keep only healthy readings
                valve.perform_maintenance()
                valve.open()
                continue
            rows.append([valve.pressure_ratio])
    return rows


def train(path=MODEL_PATH):
    model = IsolationForest(n_estimators=100, contamination=0.001, random_state=42)
    model.fit(healthy_readings())
    joblib.dump(model, path)
    return model


if __name__ == "__main__":
    train()
    print(f"Saved {MODEL_PATH.name}")
