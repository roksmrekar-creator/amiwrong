"""Scores employees against a relocation job and builds a crew assignment.

Rules encoded here (per business requirements):

* Crew size and minimum packaging skill scale with job volume/difficulty.
* Students can never be the driver or team leader.
* Students are ranked only on years of experience, physical strength and
  logistics experience -- packaging skill, driving skill and leadership
  skill never factor into a student's score (they also aren't collected).
* Regular employees are scored on packaging skill, years of experience,
  physical strength and logistics experience, plus bonuses if they end up
  filling the driver/leader role.
* Outsourced staff are eligible for every role including driver/leader; when
  two candidates are otherwise tied, in-house staff is preferred.
* An employee already booked on an overlapping job in this run is excluded.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional

from .models import CrewAssignment, Employee, RelocationJob

MAX_CREW_SIZE = 8
MIN_CREW_SIZE = 2
VOLUME_PER_CREW_MEMBER = 15.0  # m3 handled per crew member, roughly
EXPERIENCE_CAP_YEARS = 10.0  # extra years beyond this stop adding to the score


@dataclass
class AssignmentWeights:
    packaging: float = 1.0
    experience: float = 0.6
    strength: float = 0.8
    logistics: float = 0.7
    driving_bonus: float = 0.3
    leadership_bonus: float = 0.3


DEFAULT_WEIGHTS = AssignmentWeights()


def required_crew_size(job: RelocationJob) -> int:
    size = max(MIN_CREW_SIZE, math.ceil(job.volume_m3 / VOLUME_PER_CREW_MEMBER))
    if job.packing_difficulty >= 4:
        size += 1
    return min(size, MAX_CREW_SIZE)


def min_packaging_skill(job: RelocationJob) -> int:
    """Difficulty 1-2 -> skill 1, 3 -> 2, 4 -> 3, 5 -> 4."""
    return max(1, job.packing_difficulty - 1)


def _experience_score(years: float) -> float:
    return min(years, EXPERIENCE_CAP_YEARS) / 2.0


def fitness_score(employee: Employee, weights: AssignmentWeights = DEFAULT_WEIGHTS) -> float:
    if employee.is_student:
        return (
            weights.experience * _experience_score(employee.years_experience)
            + weights.strength * employee.physical_strength
            + weights.logistics * employee.logistics_experience
        )

    score = (
        weights.packaging * (employee.packaging_skill or 0)
        + weights.experience * _experience_score(employee.years_experience)
        + weights.strength * employee.physical_strength
        + weights.logistics * employee.logistics_experience
    )
    if employee.can_drive:
        score += weights.driving_bonus * employee.driving_skill
    if employee.can_lead:
        score += weights.leadership_bonus * employee.leadership_skill
    return score


def _sort_key(employee: Employee, primary_score: float):
    # Higher score first; among ties, prefer in-house over outsourced.
    return (-primary_score, employee.is_outsourced, employee.id)


def _select_driver(pool: List[Employee]) -> Optional[Employee]:
    candidates = [e for e in pool if e.can_drive]
    if not candidates:
        return None
    candidates.sort(key=lambda e: _sort_key(e, e.driving_skill))
    return candidates[0]


def _select_leader(pool: List[Employee]) -> Optional[Employee]:
    candidates = [e for e in pool if e.can_lead]
    if not candidates:
        return None
    candidates.sort(key=lambda e: _sort_key(e, e.leadership_skill))
    return candidates[0]


def assign_crew(
    job: RelocationJob,
    employees: Iterable[Employee],
    unavailable_ids: Optional[Iterable[str]] = None,
    weights: AssignmentWeights = DEFAULT_WEIGHTS,
) -> CrewAssignment:
    unavailable = set(unavailable_ids or ())
    pool = [e for e in employees if e.active and e.id not in unavailable]

    warnings: List[str] = []
    target_size = required_crew_size(job)
    min_skill = min_packaging_skill(job)

    driver = _select_driver(pool)
    if driver is None:
        warnings.append("No qualified (non-student) driver was available for this job.")

    leader = _select_leader(pool)
    if leader is None:
        warnings.append("No qualified (non-student) team leader was available for this job.")

    crew: List[Employee] = []
    crew_ids = set()
    for locked in (driver, leader):
        if locked is not None and locked.id not in crew_ids:
            crew.append(locked)
            crew_ids.add(locked.id)

    remaining_pool = [e for e in pool if e.id not in crew_ids]
    scored = sorted(
        remaining_pool,
        key=lambda e: _sort_key(e, fitness_score(e, weights)),
    )

    qualified = [
        e for e in scored if e.is_student or (e.packaging_skill or 0) >= min_skill
    ]
    qualified_ids = {e.id for e in qualified}
    underqualified = [e for e in scored if e.id not in qualified_ids]
    underqualified_ids = {e.id for e in underqualified}
    ordered_fill = qualified + underqualified

    for candidate in ordered_fill:
        if len(crew) >= target_size:
            break
        crew.append(candidate)
        crew_ids.add(candidate.id)
        if candidate.id in underqualified_ids:
            warnings.append(
                f"{candidate.name} was added below the recommended packaging skill "
                f"threshold ({min_skill}) for this job's difficulty."
            )

    if len(crew) < target_size:
        warnings.append(
            f"Only {len(crew)} of the recommended {target_size} crew members could be staffed."
        )

    return CrewAssignment(job=job, driver=driver, leader=leader, crew=crew, warnings=warnings)


def assign_all(
    jobs: List[RelocationJob],
    employees: List[Employee],
    weights: AssignmentWeights = DEFAULT_WEIGHTS,
) -> List[CrewAssignment]:
    """Assign crews to multiple jobs, avoiding double-booking on overlapping jobs."""
    ordered_jobs = sorted(jobs, key=lambda j: j.start)
    booked_intervals: Dict[str, List[RelocationJob]] = {e.id: [] for e in employees}

    results: List[CrewAssignment] = []
    for job in ordered_jobs:
        unavailable = {
            emp_id
            for emp_id, intervals in booked_intervals.items()
            if any(job.overlaps(other) for other in intervals)
        }
        assignment = assign_crew(job, employees, unavailable_ids=unavailable, weights=weights)
        for member in assignment.crew:
            booked_intervals[member.id].append(job)
        results.append(assignment)

    return results
