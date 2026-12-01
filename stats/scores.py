"""The per-game score definitions, shared by composite.py and models.py."""

# metric, direction (+1 higher is better, -1 lower is better), weight
DESIGN = {
    "gridshot":    [("kills_per_second", +1, .50), ("accuracy_pct", +1, .35), ("normalized_error", -1, .15)],
    "flicks":      [("time_to_first_hit_s", -1, .40), ("accuracy_pct", +1, .40), ("normalized_error", -1, .20)],
    "microadjust": [("accuracy_pct", +1, .40), ("normalized_error", -1, .30), ("kills_per_second", +1, .30)],
    "tracking":    [("accuracy_pct", +1, .50), ("angular_error_deg", -1, .30), ("aim_jitter_dps2", -1, .20)],
}
