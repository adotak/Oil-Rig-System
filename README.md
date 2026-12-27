# OilRigX (ORION)

A simulated offshore oil rig with a live dashboard. Machines leak, fail and get repaired while a team of software
agents watches the data, warns early, shuts down what breaks and sends robots to look.

![Dashboard: V-101 losing pressure after a repair](docs/dashboard.png)

## What it does

- **Live rig:** four machines and three robots, updated every two seconds over a WebSocket.
- **Early warning:** an Isolation Forest (scikit-learn) flags pressure that doesn't look like a healthy valve's, before
  the valve fails.
- **Emergency shutdown:** a failed machine is shut down automatically, repaired and restarted. Admins can also shut one
  down by hand.
- **Root cause:** after a failure, it checks whether a machine upstream was losing pressure too.
- **Robots:** the nearest free robot goes to each failure or safety alert. Robots use battery, break down and recover.
- **ORION chat:** ask "How is V-101 doing?" or "Where are the robots?".
- **Accounts:** admins and viewers, with bcrypt passwords and JWT logins.

## What is simulated

No real rig is connected. The sensor values and camera alerts are generated, and no camera model is running. ORION looks
up live data by keyword; it is not a language model. The Isolation Forest is a real trained model, but it learned from
simulated valves.

## Run it

With Docker:

```bash
docker compose up --build     # http://localhost
```

Without Docker (Python 3.10+ and Node 22):

```bash
cd backend
pip install -r requirements-dev.txt
uvicorn main:app --reload     # http://localhost:8000/docs

cd frontend                   # in a second terminal
npm install
npm run dev                   # http://localhost:5173
```

Demo logins: `admin` / `password123` and `viewer` / `password123`.

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | SQLite file | Postgres or SQLite connection |
| `OILRIG_SECRET_KEY` | random at each start | Signs logins. Set it so logins survive a restart |
| `OILRIG_DEMO_PASSWORD` | `password123` | Password for both demo accounts, used when the database is first created |
| `OILRIG_CORS_ORIGINS` | localhost | Sites allowed to call the API, separated by commas |
| `VITE_API_URL` | port 8000 on the same host | API address used by the dashboard, set when it is built |

## How it works

```mermaid
flowchart LR
    sim["Simulation<br/>valves + robots"] -->|events| sup["Supervisor"]
    sup --> agents["Maintenance (ML) · Emergency<br/>Safety · Robotics"]
    agents -->|shutdowns, dispatches| sim
    sim --> db[("Postgres / SQLite")]
    sup -->|WebSocket| ui["React dashboard"]
    db -->|REST| ui
```

| Path | Contents |
|---|---|
| `backend/simulation.py`, `backend/domain/` | The rig: valves, robots, one step at a time |
| `backend/agents.py` | The agents, root-cause check and ORION chat |
| `backend/train_model.py` | Trains the anomaly model |
| `backend/main.py`, `backend/auth.py` | API, live feed and logins |
| `frontend/src/` | React + TypeScript dashboard |

## Tests

```bash
cd backend && pytest          # includes 2,000 simulated steps to prove the rig keeps running
cd frontend && npm run lint && npm run build
```

## Next steps

- Replace the simulated camera alerts with a real object-detection model
- Answer ORION questions with a language model grounded in safety manuals
