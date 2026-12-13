from datetime import date


def parse_date(value, field_name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("%s is required" % field_name)
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        raise ValueError("%s must be a valid YYYY-MM-DD date" % field_name)


def validate_leave(data, require_all=True):
    if not isinstance(data, dict):
        raise ValueError("JSON object required")

    fields = ("leave_type", "start_date", "end_date", "reason")
    if require_all:
        missing = [
            field
            for field in fields
            if not isinstance(data.get(field), str) or not data.get(field).strip()
        ]
        if missing:
            raise ValueError("Missing required fields: " + ", ".join(missing))

    if "leave_type" in data and (
        not isinstance(data["leave_type"], str) or not data["leave_type"].strip()
    ):
        raise ValueError("leave_type is required")
    if "reason" in data and (
        not isinstance(data["reason"], str) or not data["reason"].strip()
    ):
        raise ValueError("reason is required")

    start_date = (
        parse_date(data["start_date"], "start_date")
        if "start_date" in data
        else None
    )
    end_date = (
        parse_date(data["end_date"], "end_date")
        if "end_date" in data
        else None
    )
    if start_date and end_date and end_date < start_date:
        raise ValueError("end_date cannot precede start_date")
    return start_date, end_date
