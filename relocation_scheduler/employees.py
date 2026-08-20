"""Loading and validating the employee roster."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

from .models import Employee, EmployeeRole, EmploymentType

_SKILL_FIELDS_REGULAR = (
    "packaging_skill",
    "physical_strength",
    "logistics_experience",
    "driving_skill",
    "leadership_skill",
)


class EmployeeDataError(ValueError):
    """Raised when the roster file contains invalid employee records."""


def _validate_skill(name: str, value, employee_id: str) -> None:
    if value is None:
        return
    if not isinstance(value, (int, float)) or not (1 <= value <= 5):
        raise EmployeeDataError(
            f"Employee {employee_id!r}: {name} must be a number between 1 and 5, got {value!r}"
        )


def load_employees(path: str) -> List[Employee]:
    """Load the employee roster from a JSON file.

    Expected shape: a JSON array of objects with the fields of
    :class:`relocation_scheduler.models.Employee`. Students automatically
    have packaging_skill/driving_skill/leadership_skill cleared, so those
    keys may simply be omitted for them.
    """
    raw = json.loads(Path(path).read_text())
    if not isinstance(raw, list):
        raise EmployeeDataError("Employee roster file must contain a JSON array")

    employees: List[Employee] = []
    seen_ids = set()
    for record in raw:
        employee_id = record.get("id")
        if not employee_id:
            raise EmployeeDataError(f"Employee record missing 'id': {record!r}")
        if employee_id in seen_ids:
            raise EmployeeDataError(f"Duplicate employee id: {employee_id!r}")
        seen_ids.add(employee_id)

        role = record.get("role", EmployeeRole.REGULAR.value)
        if role == EmployeeRole.REGULAR.value:
            for field_name in ("packaging_skill", "physical_strength", "logistics_experience"):
                if record.get(field_name) is None:
                    raise EmployeeDataError(
                        f"Employee {employee_id!r} is regular staff and must have {field_name} set"
                    )
        else:
            for field_name in ("physical_strength", "logistics_experience"):
                if record.get(field_name) is None:
                    raise EmployeeDataError(
                        f"Employee {employee_id!r} is a student and must have {field_name} set"
                    )

        for field_name in _SKILL_FIELDS_REGULAR:
            _validate_skill(field_name, record.get(field_name), employee_id)

        if record.get("years_experience", 0) < 0:
            raise EmployeeDataError(f"Employee {employee_id!r} has negative years_experience")

        employees.append(
            Employee(
                id=employee_id,
                name=record.get("name", employee_id),
                employment_type=record.get("employment_type", EmploymentType.IN_HOUSE.value),
                role=role,
                years_experience=record.get("years_experience", 0),
                physical_strength=record["physical_strength"],
                logistics_experience=record["logistics_experience"],
                packaging_skill=record.get("packaging_skill"),
                driving_skill=record.get("driving_skill"),
                leadership_skill=record.get("leadership_skill"),
                active=record.get("active", True),
            )
        )

    return employees
