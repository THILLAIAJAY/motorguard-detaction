"""Initial PostgreSQL schema with 13 tables and telemetry/alert indexes.

Revision ID: 20261203_0001
Revises:
Create Date: 2026-12-03 00:01:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20261203_0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')

    op.create_table(
        "users",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            nullable=False,
        ),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=128), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=24), server_default="operator", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('admin', 'engineer', 'operator')",
            name=op.f("ck_users_valid_user_role"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "motors",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            nullable=False,
        ),
        sa.Column("motor_code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("location", sa.String(length=128), nullable=False),
        sa.Column("zone", sa.String(length=64), nullable=False),
        sa.Column("manufacturer", sa.String(length=100), nullable=True),
        sa.Column("model_number", sa.String(length=100), nullable=True),
        sa.Column("serial_number", sa.String(length=100), nullable=True),
        sa.Column("rated_power_kw", sa.Float(), nullable=False),
        sa.Column("rated_current_a", sa.Float(), nullable=False),
        sa.Column("rated_voltage_v", sa.Float(), nullable=False),
        sa.Column("rated_rpm", sa.Integer(), nullable=False),
        sa.Column("insulation_class", sa.String(length=8), server_default="F", nullable=False),
        sa.Column("criticality", sa.String(length=16), server_default="medium", nullable=False),
        sa.Column("status", sa.String(length=24), server_default="running", nullable=False),
        sa.Column("is_simulated", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("installed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "insulation_class IN ('A', 'B', 'F', 'H')",
            name=op.f("ck_motors_valid_insulation_class"),
        ),
        sa.CheckConstraint(
            "criticality IN ('low', 'medium', 'high', 'critical')",
            name=op.f("ck_motors_valid_motor_criticality"),
        ),
        sa.CheckConstraint(
            "status IN ('running', 'idle', 'warning', 'critical', 'tripped', 'maintenance')",
            name=op.f("ck_motors_valid_motor_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_motors")),
        sa.UniqueConstraint("serial_number", name=op.f("uq_motors_serial_number")),
    )
    op.create_index("ix_motors_motor_code", "motors", ["motor_code"], unique=True)
    op.create_index("ix_motors_status", "motors", ["status"], unique=False)

    op.create_table(
        "simulation_scenarios",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("fault_type", sa.String(length=64), nullable=False),
        sa.Column("parameters", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_simulation_scenarios_created_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_simulation_scenarios")),
        sa.UniqueConstraint("name", name=op.f("uq_simulation_scenarios_name")),
    )

    op.create_table(
        "model_versions",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            nullable=False,
        ),
        sa.Column("model_name", sa.String(length=100), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("algorithm", sa.String(length=64), nullable=False),
        sa.Column("artifact_path", sa.String(length=255), nullable=False),
        sa.Column("metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("feature_columns", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "trained_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model_versions")),
        sa.UniqueConstraint("model_name", "version", name="uq_model_versions_name_version"),
    )

    op.create_table(
        "virtual_motor_state",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            nullable=False,
        ),
        sa.Column("motor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("scenario_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("operating_mode", sa.String(length=24), server_default="running", nullable=False),
        sa.Column("is_running", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("sim_tick", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("load_pct", sa.Float(), nullable=False),
        sa.Column("target_load_pct", sa.Float(), nullable=False),
        sa.Column("speed_rpm", sa.Float(), nullable=False),
        sa.Column("stator_temp_c", sa.Float(), nullable=False),
        sa.Column("bearing_temp_c", sa.Float(), nullable=False),
        sa.Column("ambient_temp_c", sa.Float(), nullable=False),
        sa.Column("cooling_efficiency", sa.Float(), nullable=False),
        sa.Column("active_fault", sa.String(length=64), nullable=True),
        sa.Column("fault_severity", sa.Float(), nullable=False),
        sa.Column(
            "last_tick_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["motor_id"],
            ["motors.id"],
            name=op.f("fk_virtual_motor_state_motor_id_motors"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["scenario_id"],
            ["simulation_scenarios.id"],
            name=op.f("fk_virtual_motor_state_scenario_id_simulation_scenarios"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_virtual_motor_state")),
        sa.UniqueConstraint("motor_id", name=op.f("uq_virtual_motor_state_motor_id")),
    )
    op.create_index("ix_virtual_motor_state_motor_id", "virtual_motor_state", ["motor_id"], unique=False)

    op.create_table(
        "sensor_readings",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            nullable=False,
        ),
        sa.Column("motor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("temperature_c", sa.Float(), nullable=False),
        sa.Column("bearing_temperature_c", sa.Float(), nullable=False),
        sa.Column("vibration_mm_s", sa.Float(), nullable=False),
        sa.Column("phase_a_current_a", sa.Float(), nullable=False),
        sa.Column("phase_b_current_a", sa.Float(), nullable=False),
        sa.Column("phase_c_current_a", sa.Float(), nullable=False),
        sa.Column("voltage_v", sa.Float(), nullable=False),
        sa.Column("rpm", sa.Float(), nullable=False),
        sa.Column("load_pct", sa.Float(), nullable=False),
        sa.Column("ambient_temp_c", sa.Float(), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["motor_id"],
            ["motors.id"],
            name=op.f("fk_sensor_readings_motor_id_motors"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sensor_readings")),
    )
    op.create_index("ix_sensor_readings_motor_id", "sensor_readings", ["motor_id"], unique=False)
    op.create_index("ix_sensor_readings_timestamp", "sensor_readings", ["timestamp"], unique=False)
    op.create_index(
        "ix_sensor_readings_motor_id_timestamp",
        "sensor_readings",
        ["motor_id", "timestamp"],
        unique=False,
    )

    op.create_table(
        "thresholds",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            nullable=False,
        ),
        sa.Column("motor_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("metric_name", sa.String(length=64), nullable=False),
        sa.Column("warning_value", sa.Float(), nullable=False),
        sa.Column("critical_value", sa.Float(), nullable=False),
        sa.Column("trip_value", sa.Float(), nullable=True),
        sa.Column("hysteresis_value", sa.Float(), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.Column(
            "auto_interlock_enabled",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_thresholds_created_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["motor_id"],
            ["motors.id"],
            name=op.f("fk_thresholds_motor_id_motors"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_thresholds")),
    )
    op.create_index("ix_thresholds_metric_name", "thresholds", ["metric_name"], unique=False)
    op.create_index("ix_thresholds_motor_id", "thresholds", ["motor_id"], unique=False)

    op.create_table(
        "predictions",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            nullable=False,
        ),
        sa.Column("motor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("model_version_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("prob_15m", sa.Float(), nullable=False),
        sa.Column("prob_30m", sa.Float(), nullable=False),
        sa.Column("prob_60m", sa.Float(), nullable=False),
        sa.Column("predicted_peak_temp_c", sa.Float(), nullable=True),
        sa.Column("time_to_threshold_min", sa.Float(), nullable=True),
        sa.Column("risk_level", sa.String(length=16), nullable=False),
        sa.Column("feature_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "risk_level IN ('low', 'moderate', 'high', 'critical')",
            name=op.f("ck_predictions_valid_prediction_risk_level"),
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name=op.f("fk_predictions_model_version_id_model_versions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["motor_id"],
            ["motors.id"],
            name=op.f("fk_predictions_motor_id_motors"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_predictions")),
    )
    op.create_index("ix_predictions_motor_id", "predictions", ["motor_id"], unique=False)
    op.create_index("ix_predictions_timestamp", "predictions", ["timestamp"], unique=False)
    op.create_index(
        "ix_predictions_motor_id_timestamp",
        "predictions",
        ["motor_id", "timestamp"],
        unique=False,
    )

    op.create_table(
        "alerts",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            nullable=False,
        ),
        sa.Column("motor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("threshold_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("prediction_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("alert_type", sa.String(length=64), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="active", nullable=False),
        sa.Column("probability", sa.Float(), nullable=True),
        sa.Column("recommended_action", sa.Text(), nullable=False),
        sa.Column("metric_value", sa.Float(), nullable=True),
        sa.Column("threshold_value", sa.Float(), nullable=True),
        sa.Column("acknowledged_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "severity IN ('info', 'warning', 'critical', 'emergency')",
            name=op.f("ck_alerts_valid_alert_severity"),
        ),
        sa.CheckConstraint(
            "status IN ('active', 'acknowledged', 'resolved', 'suppressed')",
            name=op.f("ck_alerts_valid_alert_status"),
        ),
        sa.ForeignKeyConstraint(
            ["acknowledged_by"],
            ["users.id"],
            name=op.f("fk_alerts_acknowledged_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["motor_id"],
            ["motors.id"],
            name=op.f("fk_alerts_motor_id_motors"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["prediction_id"],
            ["predictions.id"],
            name=op.f("fk_alerts_prediction_id_predictions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by"],
            ["users.id"],
            name=op.f("fk_alerts_resolved_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["threshold_id"],
            ["thresholds.id"],
            name=op.f("fk_alerts_threshold_id_thresholds"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_alerts")),
    )
    op.create_index("ix_alerts_motor_id", "alerts", ["motor_id"], unique=False)
    op.create_index("ix_alerts_motor_status", "alerts", ["motor_id", "status"], unique=False)
    op.create_index("ix_alerts_severity", "alerts", ["severity"], unique=False)
    op.create_index("ix_alerts_status", "alerts", ["status"], unique=False)
    op.create_index("ix_alerts_timestamp", "alerts", ["timestamp"], unique=False)

    op.create_table(
        "work_orders",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            nullable=False,
        ),
        sa.Column("work_order_number", sa.String(length=32), nullable=False),
        sa.Column("motor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("alert_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="open", nullable=False),
        sa.Column("assignee_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("root_cause", sa.Text(), nullable=True),
        sa.Column("corrective_action", sa.Text(), nullable=True),
        sa.Column("downtime_minutes", sa.Float(), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'urgent')",
            name=op.f("ck_work_orders_valid_work_order_priority"),
        ),
        sa.CheckConstraint(
            "status IN ('open', 'assigned', 'in_progress', 'completed', 'cancelled')",
            name=op.f("ck_work_orders_valid_work_order_status"),
        ),
        sa.ForeignKeyConstraint(
            ["alert_id"],
            ["alerts.id"],
            name=op.f("fk_work_orders_alert_id_alerts"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["assignee_id"],
            ["users.id"],
            name=op.f("fk_work_orders_assignee_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_work_orders_created_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["motor_id"],
            ["motors.id"],
            name=op.f("fk_work_orders_motor_id_motors"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_work_orders")),
        sa.UniqueConstraint("work_order_number", name=op.f("uq_work_orders_work_order_number")),
    )
    op.create_index("ix_work_orders_motor_id", "work_orders", ["motor_id"], unique=False)
    op.create_index("ix_work_orders_status", "work_orders", ["status"], unique=False)

    op.create_table(
        "maintenance_logs",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            nullable=False,
        ),
        sa.Column("motor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("work_order_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("performed_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("maintenance_type", sa.String(length=32), nullable=False),
        sa.Column("summary", sa.String(length=255), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("parts_replaced", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("downtime_minutes", sa.Float(), nullable=False),
        sa.Column(
            "performed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("next_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["motor_id"],
            ["motors.id"],
            name=op.f("fk_maintenance_logs_motor_id_motors"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["performed_by"],
            ["users.id"],
            name=op.f("fk_maintenance_logs_performed_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["work_order_id"],
            ["work_orders.id"],
            name=op.f("fk_maintenance_logs_work_order_id_work_orders"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_maintenance_logs")),
    )
    op.create_index("ix_maintenance_logs_motor_id", "maintenance_logs", ["motor_id"], unique=False)
    op.create_index(
        "ix_maintenance_logs_performed_at",
        "maintenance_logs",
        ["performed_at"],
        unique=False,
    )

    op.create_table(
        "simulation_events",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            nullable=False,
        ),
        sa.Column("motor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("scenario_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("triggered_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["motor_id"],
            ["motors.id"],
            name=op.f("fk_simulation_events_motor_id_motors"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["scenario_id"],
            ["simulation_scenarios.id"],
            name=op.f("fk_simulation_events_scenario_id_simulation_scenarios"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["triggered_by"],
            ["users.id"],
            name=op.f("fk_simulation_events_triggered_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_simulation_events")),
    )
    op.create_index("ix_simulation_events_motor_id", "simulation_events", ["motor_id"], unique=False)
    op.create_index(
        "ix_simulation_events_timestamp", "simulation_events", ["timestamp"], unique=False
    )
    op.create_index(
        "ix_simulation_events_motor_id_timestamp",
        "simulation_events",
        ["motor_id", "timestamp"],
        unique=False,
    )

    op.create_table(
        "audit_logs",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_audit_logs_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_index("ix_audit_logs_timestamp", "audit_logs", ["timestamp"], unique=False)
    op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_audit_logs_user_id", table_name="audit_logs")
    op.drop_index("ix_audit_logs_timestamp", table_name="audit_logs")
    op.drop_table("audit_logs")

    op.drop_index("ix_simulation_events_motor_id_timestamp", table_name="simulation_events")
    op.drop_index("ix_simulation_events_timestamp", table_name="simulation_events")
    op.drop_index("ix_simulation_events_motor_id", table_name="simulation_events")
    op.drop_table("simulation_events")

    op.drop_index("ix_maintenance_logs_performed_at", table_name="maintenance_logs")
    op.drop_index("ix_maintenance_logs_motor_id", table_name="maintenance_logs")
    op.drop_table("maintenance_logs")

    op.drop_index("ix_work_orders_status", table_name="work_orders")
    op.drop_index("ix_work_orders_motor_id", table_name="work_orders")
    op.drop_table("work_orders")

    op.drop_index("ix_alerts_timestamp", table_name="alerts")
    op.drop_index("ix_alerts_status", table_name="alerts")
    op.drop_index("ix_alerts_severity", table_name="alerts")
    op.drop_index("ix_alerts_motor_status", table_name="alerts")
    op.drop_index("ix_alerts_motor_id", table_name="alerts")
    op.drop_table("alerts")

    op.drop_index("ix_predictions_motor_id_timestamp", table_name="predictions")
    op.drop_index("ix_predictions_timestamp", table_name="predictions")
    op.drop_index("ix_predictions_motor_id", table_name="predictions")
    op.drop_table("predictions")

    op.drop_index("ix_thresholds_motor_id", table_name="thresholds")
    op.drop_index("ix_thresholds_metric_name", table_name="thresholds")
    op.drop_table("thresholds")

    op.drop_index("ix_sensor_readings_motor_id_timestamp", table_name="sensor_readings")
    op.drop_index("ix_sensor_readings_timestamp", table_name="sensor_readings")
    op.drop_index("ix_sensor_readings_motor_id", table_name="sensor_readings")
    op.drop_table("sensor_readings")

    op.drop_index("ix_virtual_motor_state_motor_id", table_name="virtual_motor_state")
    op.drop_table("virtual_motor_state")

    op.drop_table("model_versions")
    op.drop_table("simulation_scenarios")

    op.drop_index("ix_motors_status", table_name="motors")
    op.drop_index("ix_motors_motor_code", table_name="motors")
    op.drop_table("motors")

    op.drop_index("ix_users_username", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
