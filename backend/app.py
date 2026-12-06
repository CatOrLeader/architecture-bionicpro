import os
from datetime import date
from typing import Annotated
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import jwt
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import PyJWKClientConnectionError

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.environ["FRONTEND_ORIGIN"]],
    allow_methods=["GET"],
    allow_headers=["Authorization"],
)
bearer = HTTPBearer(auto_error=False)
keys = jwt.PyJWKClient(os.environ["KEYCLOAK_JWKS_URL"], timeout=5)


def owner_subject(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    unauthorized = HTTPException(
        401, "Войдите в систему.", headers={"WWW-Authenticate": "Bearer"}
    )
    if credentials is None:
        raise unauthorized
    try:
        token = credentials.credentials
        key = keys.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            issuer=os.environ["KEYCLOAK_ISSUER"],
            audience=os.environ["KEYCLOAK_AUDIENCE"],
            options={"require": ["sub", "exp", "iss", "aud"]},
        )
    except PyJWKClientConnectionError as exc:
        raise HTTPException(503, "Сервис входа временно недоступен.") from exc
    except jwt.PyJWTError as exc:
        raise unauthorized from exc
    if claims.get("typ") != "Bearer" or not claims["sub"]:
        raise unauthorized
    return claims["sub"]


def query(sql: str, **params: str) -> bytes:
    options = {"wait_end_of_query": "1"}
    options.update({f"param_{name}": value for name, value in params.items()})
    request = Request(
        f"{os.environ['CLICKHOUSE_URL'].rstrip('/')}/?{urlencode(options)}",
        data=sql.encode(),
        headers={
            "X-ClickHouse-User": os.environ["CLICKHOUSE_USER"],
            "X-ClickHouse-Key": os.environ["CLICKHOUSE_PASSWORD"],
        },
    )
    try:
        with urlopen(request, timeout=30) as result:
            return result.read()
    except (URLError, TimeoutError) as exc:
        raise HTTPException(503, "Витрина отчётов временно недоступна.") from exc


@app.get("/reports")
def report(
    subject: Annotated[str, Depends(owner_subject)],
    start: date | None = None,
    end: date | None = None,
):
    if (start is None) != (end is None):
        raise HTTPException(400, "Укажите обе границы периода.")
    pending = HTTPException(409, "Данные за выбранный период ещё не готовы.")
    if start is None:
        latest = query(
            "SELECT maxOrNull(day) FROM reports.daily_usage WHERE owner_sub = ''"
        ).strip()
        if latest == b"\\N":
            raise pending
        start = end = date.fromisoformat(latest.decode())
    else:
        if start > end:
            raise HTTPException(400, "Начало периода позже его окончания.")
        # ClickHouse Date stores an unsigned 16-bit count of days since 1970.
        if start < date(1970, 1, 1) or end > date(2149, 6, 6):
            raise pending
        days = query(
            """
            SELECT count() FROM reports.daily_usage
            WHERE owner_sub = '' AND day BETWEEN {start:Date} AND {end:Date}
            """,
            start=start.isoformat(),
            end=end.isoformat(),
        )
        if int(days) != (end - start).days + 1:
            raise pending

    csv = query(
        """
        SELECT day, device_id, movements, avg_response_ms
        FROM reports.daily_usage
        WHERE owner_sub = {subject:String} AND day BETWEEN {start:Date} AND {end:Date}
        ORDER BY day, device_id FORMAT CSVWithNames
        """,
        subject=subject,
        start=start.isoformat(),
        end=end.isoformat(),
    )
    return Response(
        csv,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="report-{start}-{end}.csv"',
            "Cache-Control": "no-store",
        },
    )
