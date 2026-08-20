"""Core data structures shared across the scheduler."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional


class EmploymentType(str, Enum):
    IN_HOUSE = "in_house"
    OUTSOURCED = "outsourced"


class EmployeeRole(str, Enum):
    REGULAR = "regular"
    STUDENT = "student"


class RelocationType(str, Enum):
    RESIDENTIAL = "residential"
    OFFICE = "office"
    INTERNATIONAL = "international"
    SPECIALTY = "specialty"
    STORAGE = "storage"
    OTHER = "other"

    @classmethod
    def from_text(cls, text: str) -> "RelocationType":
        normalized = (text or "").strip().lower()
        for member in cls:
            if member.value == normalized:
                return member
        return cls.OTHER


@dataclass
class Employee:
    """A crew member and their rated skills.

    Skill fields are on a 1-5 scale. Students are never rated on
    packaging_skill, driving_skill or leadership_skill -- those are forced
    to None regardless of what is passed in, since students cannot be
    considered drivers or leaders and are only ranked on years of
    experience, physical strength and logistics experience.
    """

    id: str
    name: str
    employment_type: EmploymentType
    role: EmployeeRole
    years_experience: float
    physical_strength: int
    logistics_experience: int
    packaging_skill: Optional[int] = None
    driving_skill: Optional[int] = None
    leadership_skill: Optional[int] = None
    active: bool = True

    def __post_init__(self):
        if isinstance(self.employment_type, str):
            self.employment_type = EmploymentType(self.employment_type)
        if isinstance(self.role, str):
            self.role = EmployeeRole(self.role)
        if self.role == EmployeeRole.STUDENT:
            self.packaging_skill = None
            self.driving_skill = None
            self.leadership_skill = None

    @property
    def is_student(self) -> bool:
        return self.role == EmployeeRole.STUDENT

    @property
    def is_outsourced(self) -> bool:
        return self.employment_type == EmploymentType.OUTSOURCED

    @property
    def can_drive(self) -> bool:
        return not self.is_student and self.driving_skill is not None

    @property
    def can_lead(self) -> bool:
        return not self.is_student and self.leadership_skill is not None


@dataclass
class CustomerInfo:
    name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None


@dataclass
class RelocationJob:
    event_id: str
    start: datetime
    end: datetime
    relocation_type: RelocationType
    volume_m3: float
    packing_difficulty: int  # 1-5, 5 = hardest
    customer: CustomerInfo
    raw_subject: str = ""
    extra_notes: str = ""

    def overlaps(self, other: "RelocationJob") -> bool:
        return self.start < other.end and other.start < self.end


@dataclass
class CrewAssignment:
    job: RelocationJob
    driver: Optional[Employee]
    leader: Optional[Employee]
    crew: List[Employee] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def to_summary(self) -> dict:
        return {
            "event_id": self.job.event_id,
            "customer": self.job.customer.name,
            "relocation_type": self.job.relocation_type.value,
            "volume_m3": self.job.volume_m3,
            "packing_difficulty": self.job.packing_difficulty,
            "start": self.job.start.isoformat(),
            "end": self.job.end.isoformat(),
            "driver": self.driver.name if self.driver else None,
            "leader": self.leader.name if self.leader else None,
            "crew": [
                {
                    "id": e.id,
                    "name": e.name,
                    "role": e.role.value,
                    "employment_type": e.employment_type.value,
                    "is_driver": self.driver is not None and e.id == self.driver.id,
                    "is_leader": self.leader is not None and e.id == self.leader.id,
                }
                for e in self.crew
            ],
            "warnings": self.warnings,
        }
