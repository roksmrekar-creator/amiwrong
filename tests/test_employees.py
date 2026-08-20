import json

import pytest

from relocation_scheduler.employees import EmployeeDataError, load_employees
from relocation_scheduler.models import EmployeeRole, EmploymentType


def write_roster(tmp_path, records):
    path = tmp_path / "employees.json"
    path.write_text(json.dumps(records))
    return str(path)


def test_loads_regular_and_student_employees(tmp_path):
    path = write_roster(
        tmp_path,
        [
            {
                "id": "e1",
                "name": "Regular Employee",
                "employment_type": "in_house",
                "role": "regular",
                "years_experience": 5,
                "packaging_skill": 4,
                "physical_strength": 3,
                "logistics_experience": 3,
                "driving_skill": 4,
                "leadership_skill": 2,
            },
            {
                "id": "s1",
                "name": "Student Employee",
                "employment_type": "outsourced",
                "role": "student",
                "years_experience": 0.5,
                "physical_strength": 4,
                "logistics_experience": 2,
                "packaging_skill": 5,
                "driving_skill": 5,
                "leadership_skill": 5,
            },
        ],
    )
    employees = load_employees(path)
    regular = next(e for e in employees if e.id == "e1")
    student = next(e for e in employees if e.id == "s1")

    assert regular.role == EmployeeRole.REGULAR
    assert regular.employment_type == EmploymentType.IN_HOUSE

    # Even though the student record supplied packaging/driving/leadership
    # skill values, those must be scrubbed since students are never rated
    # or eligible for those roles.
    assert student.packaging_skill is None
    assert student.driving_skill is None
    assert student.leadership_skill is None
    assert student.can_drive is False
    assert student.can_lead is False


def test_duplicate_id_rejected(tmp_path):
    record = {
        "id": "e1",
        "name": "A",
        "employment_type": "in_house",
        "role": "regular",
        "years_experience": 1,
        "packaging_skill": 3,
        "physical_strength": 3,
        "logistics_experience": 3,
    }
    path = write_roster(tmp_path, [record, dict(record, name="B")])
    with pytest.raises(EmployeeDataError):
        load_employees(path)


def test_regular_missing_required_skill_rejected(tmp_path):
    path = write_roster(
        tmp_path,
        [
            {
                "id": "e1",
                "name": "A",
                "employment_type": "in_house",
                "role": "regular",
                "years_experience": 1,
                "physical_strength": 3,
                "logistics_experience": 3,
                # packaging_skill missing
            }
        ],
    )
    with pytest.raises(EmployeeDataError):
        load_employees(path)


def test_skill_out_of_range_rejected(tmp_path):
    path = write_roster(
        tmp_path,
        [
            {
                "id": "e1",
                "name": "A",
                "employment_type": "in_house",
                "role": "regular",
                "years_experience": 1,
                "packaging_skill": 9,
                "physical_strength": 3,
                "logistics_experience": 3,
            }
        ],
    )
    with pytest.raises(EmployeeDataError):
        load_employees(path)
