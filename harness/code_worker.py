"""Isolated interpreter worker. Resource limits are containment, not a sandbox."""
import contextlib
import copy
import io
import json
import resource
import sys


def main() -> None:
    payload = json.loads(sys.stdin.read())
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    results = []
    for test in payload['tests']:
        try:
            # Fresh namespace and inputs for each case: no state leakage across tests.
            namespace = {'__name__': '__candidate__'}
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                exec(compile(payload['code'], '<candidate>', 'exec'), namespace)
                original_args = copy.deepcopy(test['args'])
                actual = namespace[payload['function']](*test['args'])
                ok = actual == test['expected']
                if payload.get('preserve_inputs'):
                    ok = ok and test['args'] == original_args
            results.append(bool(ok))
        except BaseException:
            results.append(False)
    sys.stdout.write(json.dumps(results))


if __name__ == '__main__':
    main()
