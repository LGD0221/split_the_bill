from models import Payment, get_balance_cents, get_paid_cents

class MaxCentered():
    def __init__(self):
        pass

    def run(self,people:dict) -> list[Payment]:
        names = []
        totals = []
        for name,person in people.items():
            names.append(name)
            total = get_paid_cents(person)
            totals.append(total)
        if not totals:
            return []
        max_index = totals.index(max(totals))
        max_name = names[max_index]
        payments = []
        for name,person in people.items():
            balance = get_balance_cents(person)
            if name != max_name and balance:
                payment = Payment(name,max_name,balance)
                payments.append(payment)
        return payments
