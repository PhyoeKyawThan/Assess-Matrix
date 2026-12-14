from decimal import Decimal, localcontext


def contribution(raw_mark: Decimal | None, maximum: Decimal, allocation: Decimal) -> str | None:
    if raw_mark is None:
        return None
    with localcontext() as context:
        context.prec = 38
        value = raw_mark * allocation / maximum
    return format(value, "f")
