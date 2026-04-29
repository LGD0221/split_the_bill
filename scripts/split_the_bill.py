import argparse

from core import ALGORITHM_NAMES, build_algorithm, calculate_split
from models import (
    Person,
    SplitResult,
    format_cents,
    normalize_person,
    parse_money_to_cents,
    parse_weight,
)


class Spliter:
    def __init__(self, data=None, algo=None, show_welcome=True):
        self.people: dict[str, Person] = {}
        if data:
            self.people = {
                name: normalize_person(name, person)
                for name, person in data.items()
            }
        self.total_cents = 0
        self.average_cost_cents = 0
        self.total = 0.0
        self.average_cost = 0.0
        self.algo = algo or build_algorithm(None)
        self.payments = []
        if show_welcome:
            set_output("欢迎使用自助分账系统。")

    def add_person(self):
        name = self._read_name()
        accounts = self._read_accounts()
        weight = self._read_weight()
        self.people[name] = Person(name=name, accounts=accounts, weight=weight)

    def calculate(self) -> SplitResult:
        result = calculate_split(self.people, self.algo)
        self.total_cents = result.total_cents
        self.average_cost_cents = self.total_cents // len(self.people)
        self.total = self.total_cents / 100
        self.average_cost = self.average_cost_cents / 100
        self.payments = result.payments
        return result

    def show_detail(self):
        set_output(f"\n总金额{format_cents(self.total_cents)}元")
        for name, person in self.people.items():
            set_output(f"{name}需支付{format_cents(person.payable_amount)}元")
        set_output("\n转账方案：")
        if not self.payments:
            set_output("无需转账")
            return
        for payment in self.payments:
            set_output(payment)

    def _read_name(self) -> str:
        while True:
            name = get_input("请输入姓名：").strip()
            if not name:
                set_output("姓名不能为空，请重新输入。")
                continue
            if name in self.people:
                set_output("姓名已存在，请重新输入。")
                continue
            return name

    def _read_accounts(self) -> list[int]:
        while True:
            input_accounts = get_input("请输入金额，多项用空格分隔：").strip()
            if not input_accounts:
                return []
            try:
                return [
                    parse_money_to_cents(amount)
                    for amount in input_accounts.split()
                ]
            except ValueError as exc:
                set_output(f"{exc}，请重新输入。")

    def _read_weight(self):
        while True:
            input_weight = get_input("请输入权重，留空为1：")
            try:
                return parse_weight(input_weight)
            except ValueError as exc:
                set_output(f"{exc}，请重新输入。")


def get_input(prompt):
    return input(prompt)


def set_output(message):
    print(message)


def read_person_count() -> int:
    while True:
        raw_count = get_input("请输入总人数：")
        try:
            count = int(raw_count)
        except ValueError:
            set_output("总人数必须是正整数，请重新输入。")
            continue
        if count <= 0:
            set_output("总人数必须大于0，请重新输入。")
            continue
        return count


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="自助分账系统")
    parser.add_argument(
        "--algorithm",
        choices=ALGORITHM_NAMES,
        default="debt-matcher",
        help="选择结算算法，默认使用 debt-matcher。",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    spliter = Spliter(algo=build_algorithm(args.algorithm))
    person_count = read_person_count()
    for index in range(person_count):
        set_output(f"\n第{index + 1}人")
        spliter.add_person()
    spliter.calculate()
    spliter.show_detail()
    input("按回车键退出")


if __name__ == "__main__":
    main()
