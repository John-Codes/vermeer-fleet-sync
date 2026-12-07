"""Map Vermeer extended-JSON equipment into normalized asset documents."""

from typing import Any

from vermeer_sync.sync.values import parse_datetime, strip_owner_pii, to_float

SCHEMA_VERSION = 1


def normalize_asset(
    item: dict[str, Any],
    *,
    store_owner_pii: bool = False,
    store_raw_payload: bool = True,
) -> dict[str, Any] | None:
    """Build one normalized asset document; return None without an identity."""
    vin = (item.get("vin") or "").strip()
    serial_no = (item.get("serialNo") or "").strip()
    asset_id = vin or (f"serial:{serial_no}" if serial_no else "")
    if not asset_id:
        return None

    description = item.get("description") or {}
    measurements = item.get("equipmentMeasurements") or {}
    location = measurements.get("location") or {}
    hours = measurements.get("operatingHours") or {}
    idle = measurements.get("idleHours") or {}
    fuel = measurements.get("fuelUsed") or {}
    remaining = measurements.get("fuelRemaining") or {}
    engine = measurements.get("engineStatus") or {}
    dealer = item.get("serviceDealer") or {}
    urgency = item.get("urgencyScore") or {}
    faults = item.get("fcSummaries") or []
    idle_seconds = to_float(idle.get("idleSeconds"))

    document: dict[str, Any] = {
        "asset_id": asset_id,
        "vin": vin or None,
        "serial_no": serial_no or None,
        "name": item.get("name"),
        "equipment_alias": item.get("equipmentAlias"),
        "make": description.get("make"),
        "model": description.get("model"),
        "product_family": description.get("productFamily"),
        "year": description.get("year"),
        "build_date": description.get("buildDate"),
        "has_telemetry": bool(item.get("hasTelemetry")),
        "telemetry_provider": item.get("telemetryProvider"),
        "deactivated": bool(item.get("deactivated")),
        "deactivated_at": parse_datetime(item.get("deactivatedDate")),
        "not_reporting": bool(item.get("notReporting")),
        "is_visible_on_map": bool(item.get("isVisibleOnMap")),
        "vermeer_registered": bool(item.get("vermeerRegistered")),
        "tcu_id": item.get("tcuId"),
        "tcu_name": item.get("tcuName"),
        "last_report_at": parse_datetime(item.get("lastReportTime")),
        "engine_hours": to_float(hours.get("totalEngineHours", hours.get("Hour"))),
        "idle_seconds": idle_seconds,
        "idle_hours": round(idle_seconds / 3600, 2) if idle_seconds is not None else None,
        "working_hours": to_float(measurements.get("workingHours")),
        "fuel_used": to_float(fuel.get("fuelConsumed", fuel.get("FuelConsumed"))),
        "fuel_remaining_pct": to_float(remaining.get("percent", remaining.get("Percent"))),
        "engine_running": engine.get("running", engine.get("Running")),
        "location": (
            {
                "latitude": to_float(location.get("latitude")),
                "longitude": to_float(location.get("longitude")),
                "altitude": to_float(location.get("altitude")),
                "at": parse_datetime(location.get("reportDatetime")),
                "report_name": location.get("reportName"),
            }
            if location.get("latitude") is not None
            else None
        ),
        "dealer_id": dealer.get("dealerId"),
        "dealer_name": dealer.get("dealershipName"),
        "urgency_score": urgency.get("urgencyScore"),
        "fault_score": urgency.get("faultScore"),
        "pm_score": urgency.get("pmScore"),
        "fault_count": len(faults),
        "schema_version": SCHEMA_VERSION,
        "source": "vermeer:v1/Fleet",
    }
    if store_raw_payload:
        document["raw"] = item if store_owner_pii else strip_owner_pii(item)
    return document
