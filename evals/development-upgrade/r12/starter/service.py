"""Project-specific schema for the restricted R10 engine."""
import engine

engine.OUTPUTS = {"seat": ("center",), "stock": ("capacity", "available"), "restore": ("position",),
                  "send": ("frame",), "read": ("seconds",), "locker": ("blocks",)}
engine.HALLS = ("pit", "deck", "wing", "balcony", "box", "foyer")
dispatch = engine.dispatch
