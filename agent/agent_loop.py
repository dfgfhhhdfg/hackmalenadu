import asyncio
import json
import httpx
from datetime import datetime

from .database import SessionLocal, SensorReading, MachineState, Alert
from .anomaly_detector import MachineDetector

API_BASE = "http://localhost:8000"
MACHINE_IDS = ["M-01", "M-02", "M-03", "M-04"]

class PreventiveAgent:
    def __init__(self):
        self.detectors = {}
        
    async def initialize(self):
        # Fetch history and init detectors
        async with httpx.AsyncClient() as client:
            for m_id in MACHINE_IDS:
                print(f"Fetching history for {m_id} to build baseline...")
                try:
                    resp = await client.get(f"{API_BASE}/history/{m_id}")
                    if resp.status_code == 200:
                        data = resp.json()
                        history = data.get("data", [])
                        self.detectors[m_id] = MachineDetector(m_id, history)
                        print(f"[{m_id}] Baseline built from {len(history)} historical points.")
                    else:
                        print(f"Failed to fetch history for {m_id}")
                        self.detectors[m_id] = MachineDetector(m_id)
                except Exception as e:
                    print(f"Error initializing {m_id}: {e}")
                    self.detectors[m_id] = MachineDetector(m_id)

    async def monitor_machine(self, machine_id: str):
        detector = self.detectors[machine_id]
        
        async with httpx.AsyncClient() as client:
            while True:
                try:
                    print(f"[{machine_id}] Connecting to stream...")
                    async with client.stream("GET", f"{API_BASE}/stream/{machine_id}") as response:
                        async for line in response.aiter_lines():
                            if line.startswith("data: "):
                                payload_str = line[6:]
                                try:
                                    data_point = json.loads(payload_str)
                                    await self.process_data_point(machine_id, detector, data_point, client)
                                except json.JSONDecodeError:
                                    pass
                except Exception as e:
                    print(f"[{machine_id}] Stream disconnected: {e}. Reconnecting in 3s...")
                    await asyncio.sleep(3)
                    
    async def process_data_point(self, machine_id, detector, data_point, client):
        # Update Detector
        risk_score, explanation = detector.update_and_evaluate(data_point)
        
        # Calculate TTF
        ttf = None
        if risk_score > 20: # Simple mock TTF logic based on risk score trajectory
            ttf = max(0.0, 100.0 - risk_score) * 0.5 # hours

        # Save state to DB
        with SessionLocal() as db:
            # Insert reading
            reading = SensorReading(
                machine_id=machine_id,
                temperature_C=data_point.get("temperature_C"),
                vibration_mm_s=data_point.get("vibration_mm_s"),
                rpm=data_point.get("rpm"),
                current_A=data_point.get("current_A")
            )
            db.add(reading)
            
            # Update state
            state = db.query(MachineState).filter(MachineState.machine_id == machine_id).first()
            if not state:
                state = MachineState(machine_id=machine_id)
                db.add(state)
            
            state.risk_score = risk_score
            state.status = data_point.get("status", "running")
            state.predicted_ttf_hours = ttf
            state.last_updated = datetime.utcnow()
            
            db.commit()

        # Handle Alerting
        if risk_score > 75.0:
            # Send Alert
            print(f"[{machine_id}] HIGH RISK ({risk_score:.1f}): {explanation}")
            await client.post(f"{API_BASE}/alert", json={
                "machine_id": machine_id,
                "risk_score": float(risk_score),
                "reason": explanation
            })
            
            with SessionLocal() as db:
                alert = Alert(machine_id=machine_id, risk_score=risk_score, reason=explanation)
                db.add(alert)
                db.commit()

            # Bonus: Auto-Schedule Maintenance if critically high
            if risk_score > 90.0:
                print(f"[{machine_id}] CRITICAL RISK. Auto-scheduling maintenance...")
                await client.post(f"{API_BASE}/schedule-maintenance", json={
                    "machine_id": machine_id
                })

    async def run(self):
        await self.initialize()
        tasks = [self.monitor_machine(m) for m in MACHINE_IDS]
        await asyncio.gather(*tasks)

if __name__ == "__main__":
    agent = PreventiveAgent()
    asyncio.run(agent.run())
