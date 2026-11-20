from datetime import timedelta

from sqlalchemy import Engine, delete, func, select
from sqlalchemy.dialects.postgresql import insert

from app.polls.schema import polls
from app.polls.schema import rate_buckets as _buckets
from app.problems import Problem


def charge(engine: Engine, scope: str, subject: str, quota: int) -> None:
    with engine.begin() as conn:
        now = conn.execute(select(func.clock_timestamp())).scalar_one()
        window = now.replace(second=0, microsecond=0)
        hits = conn.execute(
            insert(_buckets)
            .values(scope=scope, subject=subject, window_at=window, hits=1)
            .on_conflict_do_update(
                index_elements=[
                    _buckets.c.scope,
                    _buckets.c.subject,
                    _buckets.c.window_at,
                ],
                set_={"hits": _buckets.c.hits + 1},
                where=_buckets.c.hits < quota,
            )
            .returning(_buckets.c.hits)
        ).scalar_one_or_none()
    if hits is None:
        raise Problem(429, "rate_limited", retry_after=60 - now.second)


def cleanup_expired(engine: Engine, batch: int = 100) -> tuple[int, int]:
    with engine.begin() as conn:
        now = conn.execute(select(func.clock_timestamp())).scalar_one()
        candidates = (
            select(polls.c.id)
            .where(polls.c.expires_at <= now)
            .order_by(polls.c.expires_at, polls.c.id)
            .limit(batch)
            .with_for_update(skip_locked=True)
        )
        deleted = conn.execute(
            delete(polls).where(polls.c.id.in_(candidates)).returning(polls.c.id)
        ).all()
        bucket_candidates = (
            select(_buckets.c.scope, _buckets.c.subject, _buckets.c.window_at)
            .where(_buckets.c.window_at < now - timedelta(days=1))
            .order_by(_buckets.c.window_at)
            .limit(batch)
            .with_for_update(skip_locked=True)
            .cte()
        )
        cleaned = conn.execute(
            delete(_buckets)
            .where(
                _buckets.c.scope == bucket_candidates.c.scope,
                _buckets.c.subject == bucket_candidates.c.subject,
                _buckets.c.window_at == bucket_candidates.c.window_at,
            )
            .returning(_buckets.c.scope)
        ).all()
    return len(deleted), len(cleaned)
