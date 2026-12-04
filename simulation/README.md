# Virtual Motor Simulator

Software-only **Virtual Motor Simulator** driving all telemetry for the Industrial Motor Overheating Detection and Prevention System prototype.

## Modules

- `scenarios.py`: Canonical definitions and aliases for all 9 operating/fault scenarios (`normal_operation`, `gradual_overload`, `sudden_overload`, `cooling_fan_failure`, `blocked_ventilation`, `bearing_degradation`, `phase_imbalance`, `high_ambient`, `repair_recovery`).
- `physics.py`: First-order thermal & electromechanical dynamics (`new_temperature = old_temperature + heating_effect - cooling_effect`) with small bounded measurement noise.
