from abc import ABC, abstractmethod
from ..schemas.plan import CheckResult, Plan
from . import values


class Rule(ABC):
    id: str
    key: str | None = None     # entry in the values file

    @abstractmethod
    def check(self, plan: Plan) -> CheckResult: ...

    def result(self, status: str, actual=None, required=None, unit="", targets=(), hint=None) -> CheckResult:
        v = values.load()[self.key] if self.key else {}
        return CheckResult(rule_id=self.id, status=status, unit=unit, targets=list(targets), hint=hint,
                           actual=None if actual is None else round(actual, 3),
                           required=None if required is None else round(required, 3),
                           source=v.get("source", "BuildRight planning check, not a legal rule"), basis=v.get("basis", ""))

    def compare(self, actual, limit, unit, at_least=False, targets=()) -> CheckResult:
        if limit is None:
            return self.result("UNKNOWN", actual, None, unit)
        if actual is None:
            return self.result("UNKNOWN", None, limit, unit, hint="empty")
        ok = actual >= limit - 1e-6 if at_least else actual <= limit + 1e-6
        return self.result("PASS" if ok else "FAIL", actual, limit, unit, () if ok else targets)
