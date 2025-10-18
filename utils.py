# utils.py
from datetime import date, datetime
from typing import Optional, Union
from sqlalchemy.orm import Query
from sqlalchemy import and_

DateLike = Union[date, datetime]

# utils.py

from datetime import date
from typing import Optional

def filter_by_date_or_timestamp(query, model, start: Optional[date], end: Optional[date]):
    """Apply date range filtering using 'date' or 'timestamp' column if available."""
    if hasattr(model, "timestamp"):
        if start and end:
            return query.filter(model.timestamp.between(start, end))
        elif start:
            return query.filter(model.timestamp >= start)
        elif end:
            return query.filter(model.timestamp <= end)
    elif hasattr(model, "date"):
        if start and end:
            return query.filter(model.date.between(start, end))
        elif start:
            return query.filter(model.date >= start)
        elif end:
            return query.filter(model.date <= end)
    return query



