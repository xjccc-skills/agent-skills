"""Reuse the restricted SQLite query engine copied by parcel11.install."""
import engine

engine.OUTPUTS = {"lane": ("manual",), "invoice": ("amount", "waive"), "restore": ("bin",),
                  "send": ("code",), "read": ("zone", "slot"), "boxes": ("billable",)}
engine.HALLS = ("iris", "oak", "reed", "ash", "lime", "elm")
dispatch = engine.dispatch
