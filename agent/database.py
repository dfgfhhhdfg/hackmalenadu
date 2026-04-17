import os
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker
import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "agent.db")
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class SensorReading(Base):
    __tablename__ = "sensor_readings"
    
    id = Column(Integer, primary_key=True, index=True)
    machine_id = Column(String, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    temperature_C = Column(Float)
    vibration_mm_s = Column(Float)
    rpm = Column(Float)
    current_A = Column(Float)

class MachineState(Base):
    __tablename__ = "machine_state"
    
    machine_id = Column(String, primary_key=True, index=True)
    last_updated = Column(DateTime, default=datetime.datetime.utcnow)
    risk_score = Column(Float, default=0.0)
    status = Column(String, default="running")
    predicted_ttf_hours = Column(Float, nullable=True)

class Alert(Base):
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, index=True)
    machine_id = Column(String, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    risk_score = Column(Float)
    reason = Column(String)

# Create tables
Base.metadata.create_all(bind=engine)
