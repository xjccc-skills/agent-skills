from service import summarize
from client import render


def report(entries, account=None, include_zero=True):
    return render(summarize(entries, account, include_zero), include_zero)
