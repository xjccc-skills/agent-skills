def feed(parked: int, service: int) -> dict:
    return {"ready": max(0, parked - service)}
