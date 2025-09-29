def compare(local_result: str, external_result: str) -> dict:
    return {"delta": 0 if local_result == external_result else 1}]
