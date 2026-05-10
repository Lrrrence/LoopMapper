"""Application configuration and Valhalla profile presets."""

import os


VALHALLA_URL = os.environ.get("VALHALLA_URL", "http://localhost:8002")

# Default loop generation parameters
DEFAULT_NUM_CANDIDATES = 8
DEFAULT_ALTERNATES = 2
DEFAULT_OVERLAP_THRESHOLD = 0.10
DEFAULT_OVERLAP_BUFFER_M = 15.0
DEFAULT_TOLERANCE_KM = 1.5

# Scoring weights (must sum to 1.0)
SCORE_WEIGHT_DISTANCE = 0.35
SCORE_WEIGHT_LOOP = 0.30
SCORE_WEIGHT_TERRAIN = 0.20
SCORE_WEIGHT_SHAPE = 0.15

# Retry parameters
MAX_RETRIES = 2
RETRY_TOLERANCE_MULTIPLIER = 1.5
RETRY_RADIUS_MULTIPLIER = 1.1
RETRY_OVERLAP_RELAXATION = 0.05

# Candidate generation
CANDIDATE_JITTER_DISTANCE_FACTOR = 0.25
CANDIDATE_JITTER_ANGLE_DEG = 15.0
CANDIDATE_RADIUS_FACTOR = 0.40  # straight-line radius ~ target/2 adjusted for path sinuosity
MAX_RADIUS_FACTOR = 0.50


def build_valhalla_costing(prefer_trails: bool, avoid_roads: bool) -> dict:
    """Build Valhalla pedestrian costing options."""
    return {
        "costing": "pedestrian",
        "costing_options": {
            "pedestrian": {
                "use_roads": 0.1 if avoid_roads else 0.5,
                "track_factor": 0.2 if prefer_trails else 0.5,
                "alley_factor": 0.9,
                "driveway_factor": 5.0,
                "step_penalty": 30.0,
            }
        },
    }
