"""IoT MCP server — sensor telemetry and asset metadata for Smart Grid transformers.

Tools exposed to the LLM agent:
  list_assets        — list all transformer assets (optionally filter by status)
  get_asset_metadata — static nameplate info for one transformer
  list_sensors       — which sensor IDs exist for a transformer
  get_sensor_readings — time-series readings for one sensor

Data source: ``$SG_DATA_DIR/asset_metadata.csv``, ``sensor_readings.csv``.
"""

from __future__ import annotations

import pandas as pd
from mcp.server.fastmcp import FastMCP

from servers.smart_grid.base import (
    json_safe_record,
    load_asset_metadata,
    load_sensor_readings,
    sensor_window,
)

mcp = FastMCP("smart-grid-iot")

# Module-level data cache. Loaded once at first tool-call, then reused.
_metadata: pd.DataFrame | None = None
_readings: pd.DataFrame | None = None


def _get_metadata() -> pd.DataFrame:
    global _metadata
    if _metadata is None:
        _metadata = load_asset_metadata()
    return _metadata


def _get_readings() -> pd.DataFrame:
    global _readings
    if _readings is None:
        _readings = load_sensor_readings()
    return _readings


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------


@mcp.tool()
def list_assets(health_status: int | None = None) -> list[dict]:
    """List all Smart Grid transformer assets.

    Args:
        health_status: Optional filter. 0 = healthy, 1 = degraded, 2 = critical.
                       Omit to return all assets.

    Returns:
        List of dicts, each with keys:
          transformer_id, name, location, health_status, rul_days, in_service
    """
    if health_status is not None and type(health_status) is not int:
        return [{"error": "health_status must be an integer."}]
    df = _get_metadata()
    if health_status is not None:
        df = df[df["health_status"] == health_status]

    records = df[
        [
            "transformer_id",
            "name",
            "location",
            "health_status",
            "rul_days",
            "in_service",
        ]
    ].to_dict(orient="records")
    return [json_safe_record(row) for row in records]


@mcp.tool()
def get_asset_metadata(transformer_id: str) -> dict:
    """Return full nameplate and status metadata for a single transformer.

    Args:
        transformer_id: Asset identifier, e.g. "T-001".

    Returns:
        Dict with keys: transformer_id, name, manufacturer, location,
        voltage_class, rating_kva, install_date, age_years, health_status,
        fdd_category, rul_days, in_service.
        Returns an error dict if the ID is not found.
    """
    df = _get_metadata()
    row = df[df["transformer_id"] == transformer_id]
    if row.empty:
        return {"error": f"Transformer '{transformer_id}' not found."}
    return json_safe_record(row.iloc[0].to_dict())


@mcp.tool()
def list_sensors(transformer_id: str) -> list[dict]:
    """List all sensor IDs available for a given transformer.

    Args:
        transformer_id: Asset identifier, e.g. "T-001".

    Returns:
        List of dicts with keys: sensor_id, unit, num_readings.
        Returns a list with one error object if the transformer ID is not found.
    """
    df = _get_readings()
    subset = df[df["transformer_id"] == transformer_id]
    if subset.empty:
        return [{"error": f"No sensor data found for '{transformer_id}'."}]

    summary = (
        subset.groupby(["sensor_id", "unit"], dropna=False)
        .size()
        .reset_index(name="num_readings")
    )
    summary["unit"] = summary["unit"].fillna("")
    return summary.to_dict(orient="records")


@mcp.tool()
def get_sensor_readings(
    transformer_id: str,
    sensor_id: str,
    start_time: str | None = None,
    end_time: str | None = None,
    limit: int = 100,
) -> list[dict]:
    """Return time-series readings for one sensor on one transformer.

    Args:
        transformer_id: Asset identifier, e.g. "T-001".
        sensor_id:      Sensor name, e.g. "oil_temp_c" or "winding_temp_top_c".
                        Use list_sensors() to discover valid sensor IDs.
        start_time:     ISO-8601 datetime string (inclusive). Optional.
        end_time:       ISO-8601 datetime string (inclusive). Optional.
        limit:          Maximum number of rows to return (default 100, max 1000).

    Returns:
        List of dicts with keys: timestamp, value, unit.
        Sorted oldest first. Request 1000 rows for the full 720-hour fixture.
        Returns an error list if the transformer or sensor is not found.
    """
    if type(limit) is not int or limit < 0:
        return [{"error": "limit must be a non-negative integer."}]
    df = _get_readings()
    subset = df[
        (df["transformer_id"] == transformer_id) & (df["sensor_id"] == sensor_id)
    ].copy()

    if subset.empty:
        return [
            {
                "error": f"No readings found for transformer='{transformer_id}' "
                f"sensor='{sensor_id}'."
            }
        ]

    subset = sensor_window(subset, start_time, end_time)
    if isinstance(subset, dict):
        return [subset]
    subset = subset.head(min(limit, 1000))

    timestamps = subset["timestamp"].map(
        lambda ts: None if pd.isna(ts) else ts.isoformat()
    )
    records = (
        subset[["timestamp", "value", "unit"]]
        .assign(timestamp=timestamps, unit=subset["unit"].fillna(""))
        .to_dict(orient="records")
    )
    return [json_safe_record(row) for row in records]


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """CLI entry point — runs the FastMCP stdio JSON-RPC loop."""
    mcp.run()


if __name__ == "__main__":
    main()
