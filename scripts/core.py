from algorithms import DebtMatcher, MaxCentered
from models import Person, SplitResult, allocate_by_weight


DEFAULT_ALGORITHM_NAME = "debt-matcher"
ALGORITHM_NAMES = ("debt-matcher", "max-centered")


def canonical_algorithm_name(name: str | None) -> str:
    key = (name or DEFAULT_ALGORITHM_NAME).strip()
    return key if key in ALGORITHM_NAMES else DEFAULT_ALGORITHM_NAME


def build_algorithm(name: str | None):
    key = canonical_algorithm_name(name)
    if key == "max-centered":
        return MaxCentered()
    return DebtMatcher()


def calculate_split(people: dict[str, Person], algo=None) -> SplitResult:
    if not people:
        raise ValueError("至少需要一名参与者")

    total_cents = sum(person.paid_amount for person in people.values())
    payable_amounts = allocate_by_weight(total_cents, people)

    for name, person in people.items():
        person.payable_amount = payable_amounts[name]
        person.balance = person.payable_amount - person.paid_amount

    payments = (algo or DebtMatcher()).run(people)
    return SplitResult(total_cents, people, payments)
