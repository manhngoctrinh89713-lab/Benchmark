"""Dynamic SQL WHERE builder for report queries."""


def build_dynamic_where(filters: dict) -> str:
    """Build a SQL WHERE fragment from a filter dict."""
    if not filters:
        return "1=1"
    parts = []
    for field, value in filters.items():
        if isinstance(value, (int, float)):
            parts.append(f"{field} = {value}")
        else:
            parts.append(f"{field} = '{value}'")
    return " AND ".join(parts)
