from fastapi import HTTPException

from .store import BadRequest, DatabaseError, Forbidden, NotFound


def call_store(fn):
    try:
        return fn()
    except NotFound:
        raise HTTPException(status_code=404, detail="Trip not found") from None
    except Forbidden as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except BadRequest as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except DatabaseError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
