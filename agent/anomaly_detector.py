import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
import collections

class MachineDetector:
    def __init__(self, machine_id, history_data=None):
        self.machine_id = machine_id
        
        # Models
        self.iso_forest = IsolationForest(contamination=0.05, random_state=42)
        self.is_fitted = False
        
        # Baselines
        self.baseline_mean = {}
        self.baseline_std = {}
        
        # Rolling windows for short term tracking (EMA and Z-score)
        self.window_size = 60 # e.g. 60 seconds
        self.history_buffer = collections.deque(maxlen=self.window_size)
        
        self.current_risk_score = 0.0
        
        if history_data:
            self.fit_baseline(history_data)
            
    def fit_baseline(self, history_data):
        if not history_data:
            return
            
        df = pd.DataFrame(history_data)
        features = ["temperature_C", "vibration_mm_s", "rpm", "current_A"]
        
        if len(df) > 10:
            X = df[features].values
            self.iso_forest.fit(X)
            self.is_fitted = True
            
            for f in features:
                self.baseline_mean[f] = df[f].mean()
                self.baseline_std[f] = df[f].std()
                
            # Pre-fill rolling window with the last points to avoid cold start
            for idx, row in df.tail(self.window_size).iterrows():
                self.history_buffer.append(row[features].to_dict())

    def update_and_evaluate(self, data_point):
        features = ["temperature_C", "vibration_mm_s", "rpm", "current_A"]
        
        # If it's a completely new machine, no baseline exists at all, just return 0 risk
        if not self.is_fitted:
            self.history_buffer.append({f: data_point.get(f, 0) for f in features})
            return 0.0, "No baseline fitted yet"
            
        # 1. Compound Anomaly (Isolation Forest)
        vec = np.array([[data_point[f] for f in features]])
        iso_pred = self.iso_forest.predict(vec)[0]  # -1 is anomaly, 1 is normal
        
        # 2. Spike Detection & Drift via short-term rolling vs Baseline
        spike_contributions = []
        drift_contributions = []
        
        reasons = []
        
        if len(self.history_buffer) > 10:
            buffer_df = pd.DataFrame(list(self.history_buffer))
            
            for f in features:
                val = data_point[f]
                
                # Drift: short term mean vs baseline mean
                st_mean = buffer_df[f].mean()
                base_mean = self.baseline_mean[f]
                base_std = self.baseline_std[f] + 1e-6 # prevent div by zero
                
                drift_z = abs(st_mean - base_mean) / base_std
                if drift_z > 3.0:
                    drift_contributions.append(drift_z)
                    reasons.append(f"Significant drift in {f}")

                # Spike: current val vs short term mean
                st_std = buffer_df[f].std() + 1e-6
                spike_z = abs(val - st_mean) / st_std
                if spike_z > 4.0:
                    spike_contributions.append(spike_z)
                    reasons.append(f"Sudden spike in {f} ({val:.1f})")
                    
        # Update buffer
        self.history_buffer.append({f: data_point.get(f, 0) for f in features})
        
        # Compute dynamic risk (0 to 100)
        risk_increment = 0.0
        
        if iso_pred == -1:
            risk_increment += 15.0
            reasons.append("Structural pattern anomaly detected")
            
        for z in spike_contributions:
            risk_increment += min(20.0, (z-4.0) * 5.0)
            
        for z in drift_contributions:
            risk_increment += min(10.0, (z-3.0) * 2.0)
            
        if risk_increment > 0:
            # Increase risk quickly
            self.current_risk_score = min(100.0, self.current_risk_score + risk_increment)
        else:
            # Decay risk slowly if everything is fine
            self.current_risk_score = max(0.0, self.current_risk_score - 2.0)
            reasons = []

        # Explainability
        explanation = "Normal"
        if self.current_risk_score > 50 and reasons:
            explanation = "Compound anomaly: " + " & ".join(list(set(reasons)))
            
        return self.current_risk_score, explanation
