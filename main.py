import hmac
import hashlib
import time
import json
from urllib.parse import parse_qs

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

BOT_TOKEN = "1809920452:AAF0_yaFCFvoIkbXBwQQTph-X5DqG7oN4N4"

app = FastAPI()


class InitDataRequest(BaseModel):
    initData: str


def validate_init_data(init_data: str, bot_token: str, max_age=86400):
    data = parse_qs(init_data)

    if "hash" not in data:
        raise ValueError("Missing hash")

    received_hash = data.pop("hash")[0]

    data_check_string = "\n".join(
        f"{k}={v[0]}"
        for k, v in sorted(data.items())
    )

    secret_key = hmac.new(
        b"WebAppData",
        bot_token.encode(),
        hashlib.sha256
    ).digest()

    calculated_hash = hmac.new(
        secret_key,
        data_check_string.encode(),
        hashlib.sha256
    ).hexdigest()

    if calculated_hash != received_hash:
        raise ValueError("Invalid hash")

    auth_date = int(data.get("auth_date", [0])[0])
    if time.time() - auth_date > max_age:
        raise ValueError("Data expired")

    # parse JSON fields
    parsed = {}
    for k, v in data.items():
        try:
            parsed[k] = json.loads(v[0])
        except Exception:
            parsed[k] = v[0]

    return parsed


@app.post("/validate")
def validate(data: InitDataRequest):
    try:
        
        parsed_data = validate_init_data(data.initData, BOT_TOKEN)
        print(f"ALOO : {parsed_data}")
        return {
            "ok": True,
            "data": parsed_data
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
