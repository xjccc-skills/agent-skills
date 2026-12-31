from service import summarize
from client import render


def report(entries, account=None):
    return render(summarize(entries, account))
