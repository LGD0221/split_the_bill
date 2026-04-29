from models import Payment, get_balance_cents


class DebtMatcher:
    def run(self, people: dict) -> list[Payment]:
        debtors = []
        creditors = []

        for name, person in people.items():
            balance = get_balance_cents(person)
            if balance > 0:
                debtors.append([name, balance])
            elif balance < 0:
                creditors.append([name, -balance])

        payments = []
        debtor_index = 0
        creditor_index = 0

        while debtor_index < len(debtors) and creditor_index < len(creditors):
            debtor_name, debt = debtors[debtor_index]
            creditor_name, credit = creditors[creditor_index]
            amount = min(debt, credit)

            if amount:
                payments.append(Payment(debtor_name, creditor_name, amount))

            debtors[debtor_index][1] -= amount
            creditors[creditor_index][1] -= amount

            if debtors[debtor_index][1] == 0:
                debtor_index += 1
            if creditors[creditor_index][1] == 0:
                creditor_index += 1

        return payments
