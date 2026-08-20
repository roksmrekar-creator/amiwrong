from datetime import datetime, timedelta

from relocation_scheduler.assignment import (
    assign_all,
    assign_crew,
    fitness_score,
    min_packaging_skill,
    required_crew_size,
)
from relocation_scheduler.models import (
    CustomerInfo,
    Employee,
    EmployeeRole,
    EmploymentType,
    RelocationJob,
    RelocationType,
)


def make_job(volume=20, difficulty=3, job_id="j1", start=None, hours=4):
    start = start or datetime(2026, 8, 21, 8, 0)
    return RelocationJob(
        event_id=job_id,
        start=start,
        end=start + timedelta(hours=hours),
        relocation_type=RelocationType.RESIDENTIAL,
        volume_m3=volume,
        packing_difficulty=difficulty,
        customer=CustomerInfo(name="Test Customer"),
    )


def regular(id_, **kwargs):
    defaults = dict(
        name=id_,
        employment_type=EmploymentType.IN_HOUSE,
        role=EmployeeRole.REGULAR,
        years_experience=5,
        packaging_skill=3,
        physical_strength=3,
        logistics_experience=3,
        driving_skill=3,
        leadership_skill=3,
    )
    defaults.update(kwargs)
    return Employee(id=id_, **defaults)


def student(id_, **kwargs):
    defaults = dict(
        name=id_,
        employment_type=EmploymentType.IN_HOUSE,
        role=EmployeeRole.STUDENT,
        years_experience=1,
        physical_strength=5,
        logistics_experience=3,
    )
    defaults.update(kwargs)
    return Employee(id=id_, **defaults)


def test_required_crew_size_scales_with_volume_and_difficulty():
    small = make_job(volume=10, difficulty=1)
    large = make_job(volume=60, difficulty=5)
    assert required_crew_size(small) == 2
    assert required_crew_size(large) > required_crew_size(small)


def test_min_packaging_skill_scales_with_difficulty():
    assert min_packaging_skill(make_job(difficulty=1)) == 1
    assert min_packaging_skill(make_job(difficulty=5)) == 4


def test_student_fitness_score_ignores_packaging_driving_leadership():
    s = student("s1")
    # Even if somehow set (defensively scrubbed in __post_init__ already),
    # the scoring function itself must not consult those fields for students.
    assert s.packaging_skill is None
    assert s.driving_skill is None
    assert s.leadership_skill is None
    score = fitness_score(s)
    assert score > 0  # derived purely from experience/strength/logistics


def test_students_never_selected_as_driver_or_leader():
    employees = [
        student("s1", physical_strength=5, logistics_experience=5, years_experience=3),
        regular("e1", driving_skill=1, leadership_skill=1, packaging_skill=1),
    ]
    result = assign_crew(make_job(), employees)
    assert result.driver is not None and result.driver.id == "e1"
    assert result.leader is not None and result.leader.id == "e1"
    assert all(not member.is_student or member.id != result.driver.id for member in result.crew)


def test_no_qualified_driver_produces_warning():
    employees = [student("s1")]
    result = assign_crew(make_job(), employees)
    assert result.driver is None
    assert any("driver" in w.lower() for w in result.warnings)


def test_best_scoring_regular_employee_picked_as_driver():
    employees = [
        regular("e1", driving_skill=5, leadership_skill=1),
        regular("e2", driving_skill=2, leadership_skill=1),
    ]
    result = assign_crew(make_job(), employees)
    assert result.driver.id == "e1"


def test_outsourced_can_be_driver_and_leader():
    employees = [
        regular("e1", employment_type=EmploymentType.OUTSOURCED, driving_skill=5, leadership_skill=5),
    ]
    result = assign_crew(make_job(), employees)
    assert result.driver.id == "e1"
    assert result.leader.id == "e1"


def test_in_house_preferred_on_tie():
    employees = [
        regular("e1", employment_type=EmploymentType.OUTSOURCED, driving_skill=4, leadership_skill=4),
        regular("e2", employment_type=EmploymentType.IN_HOUSE, driving_skill=4, leadership_skill=4),
    ]
    result = assign_crew(make_job(), employees)
    assert result.driver.id == "e2"


def test_assign_all_avoids_double_booking_overlapping_jobs():
    employees = [regular("e1"), regular("e2")]
    start = datetime(2026, 8, 21, 8, 0)
    job_a = make_job(job_id="a", start=start, hours=4, volume=10, difficulty=1)
    job_b = make_job(job_id="b", start=start + timedelta(hours=1), hours=4, volume=10, difficulty=1)

    results = assign_all([job_a, job_b], employees)
    result_a = next(r for r in results if r.job.event_id == "a")
    result_b = next(r for r in results if r.job.event_id == "b")

    ids_a = {m.id for m in result_a.crew}
    ids_b = {m.id for m in result_b.crew}
    assert ids_a.isdisjoint(ids_b)


def test_assign_all_allows_reuse_for_non_overlapping_jobs():
    employees = [regular("e1"), regular("e2")]
    start = datetime(2026, 8, 21, 8, 0)
    job_a = make_job(job_id="a", start=start, hours=2, volume=10, difficulty=1)
    job_b = make_job(job_id="b", start=start + timedelta(hours=3), hours=2, volume=10, difficulty=1)

    results = assign_all([job_a, job_b], employees)
    result_a = next(r for r in results if r.job.event_id == "a")
    result_b = next(r for r in results if r.job.event_id == "b")

    ids_a = {m.id for m in result_a.crew}
    ids_b = {m.id for m in result_b.crew}
    assert ids_a == ids_b  # same two employees free to work both jobs
