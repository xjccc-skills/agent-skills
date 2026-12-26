"""One cold assignment on a public runner. Emit a replayable receipt."""
import argparse
import base64
import zlib

from engine19 import MODELS, OWNERS, PINS, VERSION, check_model, host, sequence, trial


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=OWNERS)
    parser.add_argument("tier", choices=MODELS)
    parser.add_argument("repeat", type=int, choices=(1, 2))
    parser.add_argument("position", type=int, choices=(1, 2, 3))
    args = parser.parse_args()
    order = sequence(args.task, list(MODELS).index(args.tier), args.repeat)
    model = MODELS[args.tier]
    if host.api("version")["version"] != VERSION or host.api("ps")["models"]:
        raise ValueError("expected pinned runtime with no loaded models")
    if check_model(model) != PINS[args.tier]:
        raise ValueError("unexpected digest")
    row = trial(args.task, order[args.position-1], model, PINS[args.tier], VERSION)
    row.update(tier=args.tier, repeat=args.repeat, position=args.position)
    print("R19DATA " + base64.b64encode(zlib.compress(host.encode(row).encode())).decode())


if __name__ == "__main__":
    main()
