import asyncio
import random
import datetime
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sse_starlette.sse import EventSourceResponse
from pydantic import BaseModel
import math

app = FastAPI(title="Mock Factory API")

class AlertPayload(BaseModel):
    machine_id: str
    risk_score: float
    reason: str

class MaintenancePayload(BaseModel):
    machine_id: str

# In-memory alert store and maintenance state
alerts_db = []
maintenance_state = {"M-01": False, "M-02": False, "M-03": False, "M-04": False}

MACHINE_IDS = ["M-01", "M-02", "M-03", "M-04"]

def generate_base_reading(machine_id: str, t: float):
    """Generate a somewhat realistic base reading for a machine over time t."""
    if maintenance_state.get(machine_id, False):
        # Machine is offline
        return {
            "temperature_C": 25.0,
            "vibration_mm_s": 0.0,
            "rpm": 0.0,
            "current_A": 0.0,
            "status": "maintenance"
        }
    
    # Base characteristics slightly vary by machine
    offset = int(machine_id.split("-")[1])
    
    temp_base = 60.0 + offset * 2.0
    vib_base = 2.0 + offset * 0.2
    rpm_base = 1500 + offset * 50
    curr_base = 15.0 + offset * 1.0

    # Diurnal cycle
    diurnal = math.sin(t / (24 * 3600) * 2 * math.pi)
    
    # Add noise
    temp = temp_base + diurnal * 5.0 + random.normalvariate(0, 1.5)
    vib = vib_base + diurnal * 0.5 + random.normalvariate(0, 0.2)
    rpm = rpm_base + random.normalvariate(0, 15)
    curr = curr_base + diurnal * 2.0 + random.normalvariate(0, 0.5)

    status = "running"
    if vib > vib_base * 1.5 or temp > temp_base * 1.3:
        status = "warning"

    return {
        "temperature_C": max(0.0, round(temp, 2)),
        "vibration_mm_s": max(0.0, round(vib, 2)),
        "rpm": max(0.0, round(rpm, 2)),
        "current_A": max(0.0, round(curr, 2)),
        "status": status
    }

@app.get("/history/{machine_id}")
async def get_history(machine_id: str):
    if machine_id not in MACHINE_IDS:
        return JSONResponse({"error": "Unknown machine ID"}, status_code=404)
    
    # Generate last 7 days, 1 point every 15 minutes (672 points)
    history = []
    now = datetime.datetime.now(datetime.timezone.utc)
    for i in range(672, 0, -1):
        t = now - datetime.timedelta(minutes=15 * i)
        reading = generate_base_reading(machine_id, t.timestamp())
        reading["timestamp"] = t.isoformat()
        history.append(reading)
        
    return {"machine_id": machine_id, "data": history}

async def stream_generator(request: Request, machine_id: str):
    start_time = datetime.datetime.now(datetime.timezone.utc).timestamp()
    cycle = 0
    while True:
        if await request.is_disconnected():
            break
            
        current_time = datetime.datetime.now(datetime.timezone.utc)
        reading = generate_base_reading(machine_id, current_time.timestamp())
        
        # Determine if we should inject an anomaly
        cycle += 1
        # Random chance of an anomaly that lasts for small duration
        if not maintenance_state.get(machine_id, False):
            # Compound anomaly injection logic
            if machine_id == "M-02" and cycle % 120 > 110:
                # Sudden drift in M-02
                reading["temperature_C"] += 15 + cycle % 5
                reading["vibration_mm_s"] += 3.0
                reading["status"] = "warning"
            elif machine_id == "M-04" and random.random() < 0.05:
                # Sudden spike in M-04 vibration
                reading["vibration_mm_s"] += 10.0
                reading["status"] = "fault"
                
        reading["timestamp"] = current_time.isoformat()
        
        yield {
            "event": "message",
            "retry": 15000,
            "data": reading
        }
        await asyncio.sleep(1.0)

@app.get("/stream/{machine_id}")
async def get_stream(request: Request, machine_id: str):
    if machine_id not in MACHINE_IDS:
        return JSONResponse({"error": "Unknown machine ID"}, status_code=404)
    return EventSourceResponse(stream_generator(request, machine_id))

@app.post("/alert")
async def receive_alert(payload: AlertPayload):
    print(f"ALERT Received for {payload.machine_id}: Score {payload.risk_score:.1f} - {payload.reason}")
    alert = payload.model_dump()
    alert["timestamp"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    alerts_db.append(alert)
    return {"status": "Alert recorded"}

@app.post("/schedule-maintenance")
async def schedule_maintenance(payload: MaintenancePayload):
    if payload.machine_id not in MACHINE_IDS:
        return JSONResponse({"error": "Unknown machine ID"}, status_code=404)
    
    print(f"Maintenance scheduled for {payload.machine_id}")
    maintenance_state[payload.machine_id] = True
    return {"status": "Maintenance scheduled", "machine_id": payload.machine_id}

@app.get("/alerts")
async def get_alerts():
    return {"alerts": alerts_db[-50:]}

@app.post("/reset-maintenance")
async def reset_maintenance(payload: MaintenancePayload):
    if payload.machine_id in maintenance_state:
        maintenance_state[payload.machine_id] = False
    return {"status": "Maintenance reset", "machine_id": payload.machine_id}
