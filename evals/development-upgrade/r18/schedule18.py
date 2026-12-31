"""All six orderings twice. Rotate the first position across models for each task."""
import sys


def sequence(task, tier):
    arms = ["blank", "r17", "r18"]
    i = "ABRT".index(task)
    start = (i + ("strong", "large", "other").index(tier)) % 3
    step = 1 if i % 2 == 0 else -1
    return [arms[(start + j * step) % 3] for j in range(3)]


if __name__ == "__main__":
    print(*sequence(*sys.argv[1:]))
