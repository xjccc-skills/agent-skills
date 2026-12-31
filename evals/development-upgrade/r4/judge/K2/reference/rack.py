import sys


def is_night(hour):
    return hour < 6 or hour >= 22


if __name__ == "__main__":
    print("N" if is_night(int(sys.argv[1])) else "D")
