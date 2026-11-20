"""Original initial_effect registration observations, never operation execution."""
import concurrent.futures
import json
import pathlib
import sys
from ..common import dumps, gz_out, read_lines
from script_model.engine.ffi import Core
from script_model.engine.frames import decode
from .native import FrozenCorpus


def worker(args):
    base, out, ids = args
    corpus = FrozenCorpus(pathlib.Path(base), pathlib.Path(out))
    observer = pathlib.Path('script_model/engine/observer.lua').read_bytes()
    observer += pathlib.Path(__file__).with_suffix('.lua').read_bytes()
    result = []
    try:
        for cid in ids:
            loaded = []
            def loader(path):
                path = path.replace('\\', '/').removeprefix('./')
                if path == 'ac_observer.lua':
                    return observer
                if path == 'ac_initialize.lua':
                    return f'AC_run({cid})'.encode()
                loaded.append(path)
                return corpus.load(path)
            core = Core(corpus.dll, corpus.cdb, loader)
            error = ''
            try:
                core.create()
                core.load('ac_observer.lua')
                core.load('ac_initialize.lua')
            except Exception as exc:
                error = str(exc)
            try:
                messages = decode(core.logs)
                events = [json.loads(s[9:]) for s in messages if s.startswith('SM_EVENT ')]
                logs = [v for v in core.logs if v['type'] == 1]
                done = any(e['name'] == 'assembly.done' and e['args'] == [cid] for e in events)
                result.append({'card_id': cid, 'events': events, 'loaded': loaded,
                               'errors': core.errors + logs, 'exception': error,
                               'status': 'observed' if done and not error and not logs and not core.errors else 'unresolved',
                               'operations_executed': False})
            finally:
                core.close()
    finally:
        corpus.close()
    return result


def execute(base, prior, out, workers=4):
    ids = [r['card_id'] for r in read_lines(prior / 'cards.jsonl.gz') if r['script']]
    tasks = [(str(base), str(out), ids[i:i+50]) for i in range(0, len(ids), 50)]
    done = 0
    with gz_out(out / 'assembly.jsonl.gz') as output:
        with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
            for batch in pool.map(worker, tasks):
                for row in batch:
                    output.write(dumps(row) + '\n')
                done += len(batch)
                print(f'original Lua initialization {done}/{len(ids)}', flush=True)


if __name__ == '__main__':
    base, prior, out = map(pathlib.Path, sys.argv[1:4])
    execute(base, prior, out)
