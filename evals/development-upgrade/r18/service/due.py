def due(cents: int, saved: int, prepaid: int, void: bool) -> int:
    return cents - saved - prepaid
