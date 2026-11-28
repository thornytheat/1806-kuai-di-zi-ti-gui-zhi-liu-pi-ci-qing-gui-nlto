from dataclasses import dataclass, replace

@dataclass(frozen=True, slots=True)
class locker_Candidate:
    reference: str
    area: str
    prediction: float
    band: tuple[float,float]
    request: int
    priority: float
    reasons: tuple[str,...]
    cutoff: float
    signals: tuple[dict,...]
    deadline: int
    source_revision: int

    def public(self):
        return {'reference': self.reference, 'area': self.area, 'prediction': self.prediction,
                'band': self.band, 'request': self.request, 'priority': self.priority, 'reasons': self.reasons,
                'cutoff': self.cutoff, 'signals': self.signals, 'deadline': self.deadline,
                'source_revision': self.source_revision}

@dataclass(frozen=True, slots=True)
class locker_Placement:
    candidate: locker_Candidate
    state: str
    units: int
    position: int | None
    resolution: tuple[str,...]

    def public(self):
        return {**self.candidate.public(), 'state': self.state, 'units': self.units,
                'position': self.position, 'resolution': self.resolution}

@dataclass(frozen=True, slots=True)
class locker_Plan:
    budget: int
    remaining: int
    queue: tuple[locker_Placement,...]
    area_usage: tuple[tuple[str,int],...]

    def summary(self):
        locker_totals = {}
        for locker_item in self.queue:
            locker_totals[locker_item.state] = locker_totals.get(locker_item.state, 0) + 1
        return {'capacity': self.budget, 'used': self.budget-self.remaining, 'remaining': self.remaining,
                'states': locker_totals, 'by_area': dict(self.area_usage), 'total': len(self.queue)}
