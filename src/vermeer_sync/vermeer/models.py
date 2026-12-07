"""Pydantic models for the Vermeer Fleet API responses."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class FleetPage(BaseModel):
    """One page of `/v1/Fleet`, in extended or AEMP JSON shape."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    equipment_summaries: list[dict[str, Any]] = Field(
        default_factory=list, alias="EquipmentSummaries"
    )
    equipment: list[dict[str, Any]] = Field(default_factory=list, alias="Equipment")
    total_count: int = Field(default=0, alias="TotalCount")
    limit: int = Field(default=100, alias="Limit")
    page: int = Field(default=1, alias="Page")
    last_page_exceeded: bool = Field(default=False, alias="LastPageExceeded")

    @property
    def items(self) -> list[dict[str, Any]]:
        """Return equipment items from either supported response shape."""
        return self.equipment_summaries or self.equipment


class HealthResponse(BaseModel):
    """Loose model for the `/health` payload."""

    model_config = ConfigDict(extra="allow")

    status: str | None = None
