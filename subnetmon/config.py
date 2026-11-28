"""Static configuration: known subnets and public data sources.

No API keys. No paid endpoints. Everything here is either public or synthetic.
"""
from __future__ import annotations

# Public, unauthenticated endpoints we *may* use in --source rpc mode.
# Kept as constants so a reviewer can see exactly what is contacted.
PUBLIC_RPC = {
    # Subtensor (Bittensor) public entrypoints. WebSocket, no auth.
    "finney_ws": "wss://entrypoint-finney.opentensor.ai:443",
    "finney_ws_alt": "wss://lite.chain.opentensor.ai:443",
}

# A small, curated catalogue used for labels + mock generation.
# netuid -> (name, category)
SUBNET_CATALOGUE = {
    1: ("Apex", "text"),
    3: ("Templar", "inference"),
    4: ("Targon", "inference"),
    8: ("Taoshi", "trading"),
    9: ("Pretraining", "training"),
    11: ("Dippy", "roleplay"),
    13: ("Dataverse", "data"),
    18: ("Zeus", "forecasting"),
    19: ("Nineteen", "inference"),
    21: ("FileTAO", "storage"),
    27: ("NI", "inference"),
    29: ("Coldint", "inference"),
    42: ("Unknown42", "other"),
    51: ("Celium", "compute"),
    64: ("Chutes", "compute"),
}

# Thresholds used by metrics.py (documented, not magic numbers).
THRESHOLDS = {
    "emission_z": 3.0,        # |z| above this on emission delta -> anomaly
    "stake_concentration": 0.5,  # top-1 validator share above this -> concentrated
    "min_validators": 3,      # below this -> thin validator set
    "min_miners": 5,          # below this -> thin miner set
    "health_weights": {       # weights sum to 1.0
        "validators": 0.25,
        "miners": 0.25,
        "stake_spread": 0.25,
        "emission_stability": 0.25,
    },
}
