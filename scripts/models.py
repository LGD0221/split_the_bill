from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, ROUND_FLOOR


CENTS_PER_YUAN = Decimal("100")


@dataclass
class Person:
    name: str
    accounts: list[int] = field(default_factory=list)
    weight: Decimal = Decimal("1")
    payable_amount: int = 0
    balance: int = 0

    @property
    def paid_amount(self) -> int:
        return sum(self.accounts)


@dataclass
class Payment:
    from_who: str
    to_who: str
    amount_cents: int

    def __post_init__(self):
        if self.amount_cents < 0:
            self.from_who, self.to_who = self.to_who, self.from_who
            self.amount_cents = abs(self.amount_cents)

    @property
    def amount(self) -> Decimal:
        return cents_to_decimal(self.amount_cents)

    def __str__(self):
        return f"{self.from_who}向{self.to_who}转账{format_cents(self.amount_cents)}元"


@dataclass
class SplitResult:
    total_cents: int
    people: dict[str, Person]
    payments: list[Payment]


def parse_money_to_cents(value: str) -> int:
    text = str(value).strip()
    if not text:
        raise ValueError("金额不能为空")
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"无效金额：{value}") from exc
    if amount < 0:
        raise ValueError("金额不能为负数")
    cents = amount * CENTS_PER_YUAN
    if cents != cents.to_integral_value():
        raise ValueError("金额最多保留两位小数")
    return int(cents)


def parse_weight(value: str, default: Decimal = Decimal("1")) -> Decimal:
    text = str(value).strip()
    if not text:
        return default
    try:
        weight = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"无效权重：{value}") from exc
    if weight <= 0:
        raise ValueError("权重必须大于0")
    return weight


def cents_to_decimal(cents: int) -> Decimal:
    return Decimal(cents) / CENTS_PER_YUAN


def format_cents(cents: int) -> str:
    return f"{cents_to_decimal(cents):.2f}"


def normalize_person(name: str, payload) -> Person:
    if isinstance(payload, Person):
        return payload

    accounts = [parse_money_to_cents(str(amount)) for amount in payload.get("accounts", [])]
    weight = payload.get("weight", Decimal("1"))
    weight = weight if isinstance(weight, Decimal) else Decimal(str(weight))
    if weight <= 0:
        raise ValueError(f"{name}的权重必须大于0")
    return Person(name=name, accounts=accounts, weight=weight)


def get_paid_cents(person) -> int:
    if isinstance(person, Person):
        return person.paid_amount
    return sum(parse_money_to_cents(str(amount)) for amount in person.get("accounts", []))


def get_balance_cents(person) -> int:
    if isinstance(person, Person):
        return person.balance
    return int(person.get("balance", 0))


def allocate_by_weight(total_cents: int, people: dict[str, Person]) -> dict[str, int]:
    total_weight = sum(person.weight for person in people.values())
    if total_weight <= 0:
        raise ValueError("权重总和必须大于0")

    shares = []
    allocated = 0
    for index, (name, person) in enumerate(people.items()):
        raw_share = Decimal(total_cents) * person.weight / total_weight
        floor_share = int(raw_share.to_integral_value(rounding=ROUND_FLOOR))
        shares.append((raw_share - floor_share, index, name, floor_share))
        allocated += floor_share

    result = {name: floor_share for _, _, name, floor_share in shares}
    remaining_cents = total_cents - allocated
    for _, _, name, _ in sorted(shares, key=lambda item: (-item[0], item[1]))[:remaining_cents]:
        result[name] += 1
    return result
