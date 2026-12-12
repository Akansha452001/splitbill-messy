from app.currency_utils import as_money, round_rupees


def _whole_rupee_shares(amount, participants):
    total = int(round(round_rupees(amount)))
    count = len(participants)
    base = total // count
    leftover = total % count
    shares = []
    for index in range(count):
        extra = 1 if index < leftover else 0
        shares.append(float(base + extra))
    return shares


def balances_for(expenses, members):
    balances = {member: 0.0 for member in members}
    for expense in expenses:
        amount = round_rupees(expense["amount"])
        participants = expense["participants"] or list(members)
        shares = _whole_rupee_shares(amount, participants)
        payer = expense["payer"]
        balances[payer] = round(balances[payer] + amount, 2)
        for person, share in zip(participants, shares, strict=True):
            balances[person] = round(balances[person] - share, 2)
    return balances


def settle(expenses, members):
    balances = balances_for(expenses, members)
    debtors = [
        (round(-balances[name], 2), name)
        for name in members
        if balances[name] < -0.001
    ]
    creditors = [
        (round(balances[name], 2), name)
        for name in members
        if balances[name] > 0.001
    ]
    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        owed, debtor = debtors[i]
        due, creditor = creditors[j]
        paid = round(min(owed, due), 2)
        transfers.append(
            {"from": debtor, "to": creditor, "amount": as_money(paid)}
        )
        owed = round(owed - paid, 2)
        due = round(due - paid, 2)
        debtors[i] = (owed, debtor)
        creditors[j] = (due, creditor)
        if owed <= 0:
            i += 1
        if due <= 0:
            j += 1
    return transfers
