"""Runtime initialization identities supplement source evidence, not execution facts."""
import collections
from ..destroy.targets import literal


def runtime_name(symbol, cid):
    return f'c{cid}.' + symbol[2:] if symbol.startswith('s.') else symbol


def effects(row):
    result = {}
    for event in row['events']:
        args = event['args']
        if event['name'] == 'assembled.effect':
            ref = args[0]['ref']
            result[ref] = {'runtime_ref': ref, 'owner': args[1], 'handler': args[2], 'code': args[3],
                           'type': args[4], 'property': args[5], 'range': args[6],
                           'callbacks': {}, 'registered_to': [], 'setter_events': []}
    for event in row['events']:
        args = event['args']
        if event['name'] == 'assembled.callback' and args[0]['ref'] in result:
            result[args[0]['ref']]['callbacks'][args[1].lower()] = args[2]
        elif event['name'] == 'Card.RegisterEffect' and args[1]['ref'] in result:
            result[args[1]['ref']]['registered_to'].append({'kind': 'card', 'target': args[0]})
        elif event['name'] == 'Duel.RegisterEffect' and args[0]['ref'] in result:
            result[args[0]['ref']]['registered_to'].append({'kind': 'duel', 'player': args[1]})
        elif event['name'].startswith('Effect.Set') and isinstance(args[0], dict) and args[0]['ref'] in result:
            result[args[0]['ref']]['setter_events'].append(event)
    return list(result.values())


def callback_matches(fact, native_effects, cid):
    # A referenced callback is scheduled by another effect; root identity alone cannot bind it.
    if any(h.get('edge_mode') == 'reference' for h in fact.get('call_chain', [])):
        return []
    symbol = runtime_name(fact['root'], cid)
    return [e for e in native_effects if symbol in e['callbacks'].get(fact['slot'], [])]


def schedule(fact):
    if fact['mode'] != 'call':
        return 'function_reference_not_execution'
    if any(h.get('edge_mode') == 'reference' for h in fact.get('call_chain', [])):
        return 'deferred_callback_reference'
    if fact['slot'] == 'unowned':
        return 'unowned'
    if fact['slot'] != 'operation':
        return fact['slot']
    from ..destroy.targets import symbols
    if fact['api'] == 'Duel.Destroy' and len(fact.get('args', [])) > 1 and 'REASON_COST' in symbols(fact['args'][1]):
        return 'operation_cost_reason'
    return 'operation_call_path'
