"""One definition of EV coverage; numerical availability and status are distinct."""
KNOWN = ("actual", "adjusted", "river", "partial", "unresolved")


def missing_status(status):
    return status not in KNOWN


def uncovered(value, status):
    return value is None or missing_status(status) or status in ("partial", "unresolved")


def sql(prefix=""):
    ev, status = prefix+"ev", prefix+"ev_status"
    unknown = f"({status} IS NULL OR {status} NOT IN ('actual','adjusted','river','partial','unresolved'))"
    return f"({ev} IS NULL OR {unknown} OR {status} IN ('partial','unresolved'))", f"{ev} IS NULL", unknown
