import subprocess
import time
import os
import sys

def main():
    print("Starting Predictive Maintenance System...")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    
    # Start FastAPI Backend
    print("-> Starting Mock API (Port 8000)")
    api_process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.mock_factory_api:app", "--host", "0.0.0.0", "--port", "8000"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    
    # Wait for API to boot up
    time.sleep(2)
    
    # Start Agent
    print("-> Starting Predictive Agent Loop")
    agent_process = subprocess.Popen(
        [sys.executable, "-m", "agent.agent_loop"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    
    # Start Streamlit Dashboard
    print("-> Starting Streamlit Dashboard (Port 8501)")
    streamlit_process = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "frontend/dashboard.py", "--server.port", "8501", "--server.headless", "true"],
        stdout=sys.stdout,
        stderr=sys.stderr
    )

    print("\nSystem is running!")
    print("- API is available at: http://localhost:8000")
    print("- Dashboard is available at: http://localhost:8501")
    print("\nPress Ctrl+C to stop all services.")

    try:
        # Keep main thread alive
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping all services...")
        api_process.terminate()
        agent_process.terminate()
        streamlit_process.terminate()
        print("Shutdown complete.")

if __name__ == "__main__":
    main()
