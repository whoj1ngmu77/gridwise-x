# GridWise-X

Uncertainty-aware multi-agent EV charging and grid management simulator.

> Simulation only: no real hardware or grid control.

## Backend (dev)
    conda activate gridwise
    cd backend
    python -m pip install -r requirements-dev.txt
    pytest
    uvicorn app.main:app --reload
