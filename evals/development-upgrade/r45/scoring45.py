"""R45 scoring with the original gates and separately reported post-run probes."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'r37'))
import campaign37
from cases37 import Example, PAPERS
import evidence33
import evidence35
import grading28
from paper import decode
import records23
import repairs37


EXTRA = {
    'resume': Example('earlier_batch', (2, ((1, 7, True, False),), ((7, True),), 1), (7,)),
    'stale': Example('newer_ticket', (1, 1, 0, 0, ((1, 2, True, True, 1, 2),)), ((1, 0, 0),)),
    'zero': Example('repeat_zero', (3, 0, ((True, 0, 5, None),)), ((0, 0),)),
}


def score(task, raw):
    extra = None
    if task in PAPERS:
        result = repairs37.grade(task, raw)
        public = any(c['kind'] == 'public' and c['passed'] for c in result['checks'])
        if result['status'] == 'ok':
            case = PAPERS[task]
            edits = repairs37._compile(case, decode(raw)['answer'])
            extra = repairs37._run(case, edits, EXTRA[task])
    elif task in evidence33.TASKS or task == 'escaped3':
        module = evidence35 if task == 'escaped3' else evidence33
        result = module.grade(task, raw)
        if task == 'escaped3' and result['status'] == 'ok' and not result['diagnostics']['correct']:
            result['failures'].append('trace')
        public = result['status'] == 'ok' and 'public.diagnosis' not in result['failures']
    else:
        grade, issue = grading28.assess(task, records23.unknown('ok', raw), None, [])
        failures = grade.failed('') or ([] if grade.complete else [issue or grade.status])
        result = dict(status=grade.status, ready=grade.ready, failures=failures)
        public = grade.status == 'ok' and not grade.failed('public.')
    return dict(status=result['status'], ready=int(result['ready'] is True), public=int(public),
                passed=int(result['status'] == 'ok' and not result['failures']),
                failures='|'.join(result['failures']), extra='' if extra is None else str(int(extra)))
