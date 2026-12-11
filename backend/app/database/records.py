from sqlalchemy import select, func
from app.database.cloudant import CloudantSession


def list_records(db, model, filters=None, *, case_insensitive=(), sort=None, descending=False, skip=0, limit=None):
    if isinstance(db, CloudantSession):
        return db.list(model, filters, case_insensitive, sort, descending, skip, limit)
    stmt = select(model)
    for field, value in (filters or {}).items():
        column = getattr(model, field)
        stmt = stmt.where(func.lower(column) == str(value).lower() if field in case_insensitive else column == value)
    if sort:
        column = getattr(model, sort)
        stmt = stmt.order_by(column.desc() if descending else column)
    else:
        stmt = stmt.order_by(next(iter(model.__table__.primary_key.columns)))
    if skip:
        stmt = stmt.offset(skip)
    if limit is not None:
        stmt = stmt.limit(limit)
    return list(db.scalars(stmt).all())


def first_record(db, model, filters=None, **kwargs):
    result = list_records(db, model, filters, limit=1, **kwargs)
    return result[0] if result else None
