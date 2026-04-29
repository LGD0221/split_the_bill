import json
from pathlib import Path

from core import DEFAULT_ALGORITHM_NAME, canonical_algorithm_name
from models import Person, format_cents, parse_money_to_cents, parse_weight


CURRENT_VERSION = 1


def person_to_payload(person: Person) -> dict:
    return {
        "name": person.name,
        "accounts": [format_cents(amount) for amount in person.accounts],
        "weight": str(person.weight),
    }


def people_to_payload(people: dict[str, Person]) -> list[dict]:
    return [person_to_payload(person) for person in people.values()]


def payload_to_person(payload: dict) -> Person:
    name = str(payload.get("name", "")).strip()
    if not name:
        raise ValueError("账单中存在空姓名")

    accounts = payload.get("accounts", [])
    if not isinstance(accounts, list):
        raise ValueError(f"{name}的金额列表格式不正确")

    return Person(
        name=name,
        accounts=[parse_money_to_cents(str(amount)) for amount in accounts],
        weight=parse_weight(str(payload.get("weight", "1"))),
    )


def payload_to_people(payload) -> dict[str, Person]:
    if isinstance(payload, dict):
        items = [
            {"name": name, **person_payload}
            for name, person_payload in payload.items()
        ]
    elif isinstance(payload, list):
        items = payload
    else:
        raise ValueError("people 必须是列表或对象")

    people = {}
    for item in items:
        person = payload_to_person(item)
        if person.name in people:
            raise ValueError(f"姓名重复：{person.name}")
        people[person.name] = person
    return people


def bill_to_payload(people: dict[str, Person], algorithm_name: str | None) -> dict:
    return {
        "version": CURRENT_VERSION,
        "algorithm": canonical_algorithm_name(algorithm_name),
        "people": people_to_payload(people),
    }


def dumps_bill(people: dict[str, Person], algorithm_name: str | None) -> str:
    return json.dumps(
        bill_to_payload(people, algorithm_name),
        ensure_ascii=False,
        indent=2,
    )


def loads_bill(content: str) -> tuple[str, dict[str, Person]]:
    try:
        payload = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError("JSON 文件格式不正确") from exc

    if not isinstance(payload, dict):
        raise ValueError("账单文件顶层必须是 JSON 对象")

    algorithm_name = canonical_algorithm_name(
        payload.get("algorithm", DEFAULT_ALGORITHM_NAME)
    )
    people = payload_to_people(payload.get("people", []))
    return algorithm_name, people


def save_bill(path, people: dict[str, Person], algorithm_name: str | None) -> Path:
    target = Path(path)
    target.write_text(dumps_bill(people, algorithm_name), encoding="utf-8")
    return target


def load_bill(path) -> tuple[str, dict[str, Person]]:
    source = Path(path)
    return loads_bill(source.read_text(encoding="utf-8"))
