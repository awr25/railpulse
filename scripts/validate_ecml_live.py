"""Validate legacy ECML watcher logs against locally cached or retrieved HSP outcomes.

Inputs and outputs may contain licensed railway data. Keep them private.
Nearest-day delay arithmetic and last matching destination calls are
approximations; this utility does not establish point-in-time correctness.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
from contextlib import nullcontext
from pathlib import Path


def parse_hhmm(value):
    if value is None:
        return None
    value = str(value).strip().replace(':', '')
    if not re.fullmatch(r'\d{3,4}', value):
        return None
    value = value.zfill(4)
    hour, minute = int(value[:2]), int(value[2:])
    return hour * 60 + minute if hour < 24 and minute < 60 else None


def arrival_delay_minutes(booked, actual):
    scheduled, observed = parse_hhmm(booked), parse_hhmm(actual)
    if scheduled is None or observed is None:
        return None
    delay = observed - scheduled
    return delay + 1440 if delay < -720 else delay - 1440 if delay > 720 else delay


def load_configuration(path):
    services = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(services, list) or not services:
        raise ValueError('Expected a non-empty list of service configurations')
    seen = set()
    aliases_by_rid = {}
    for service in services:
        rid = service['rid']
        if not isinstance(rid, str) or not re.fullmatch(r'\d{15}', rid):
            raise ValueError('Expected a 15-digit RID')
        destination = service['destination'].strip().upper()
        aliases = service['destination_aliases']
        if not isinstance(aliases, list) or not all(isinstance(a, str) and a.strip() for a in aliases):
            raise ValueError('Expected a list of non-empty destination aliases')
        if not destination or not isinstance(service['name'], str):
            raise ValueError('Invalid destination or service name')
        codes = {destination, *(a.strip().upper() for a in aliases)}
        key = (rid, destination)
        if key in seen or codes & aliases_by_rid.get(rid, set()):
            raise ValueError('Duplicate or overlapping destination configuration')
        seen.add(key)
        aliases_by_rid.setdefault(rid, set()).update(codes)
        service['destination'] = destination
        service['destination_aliases'] = sorted(codes)
    return services


def extract_live_predictions(log_text):
    predictions = []
    for block in log_text.split('RAILPULSE LIVE ECML PREDICTION')[1:]:
        rid = re.search(r'^RID:\s*(\d+)\s*$', block, re.M)
        probability = re.search(r'^Probability of arriving >=10 min late at ([\w]+):\s*([\d.]+)%\s*$', block, re.M)
        if not rid or not probability:
            print('WARNING: Skipping incomplete prediction block')
            continue
        p = float(probability[2]) / 100
        if not 0 <= p <= 1:
            raise ValueError('Probability outside [0, 1]')
        # Restrict extraction to the portion before the probability line.
        body = block[:probability.start()]
        marked = re.findall(r'^\s*\d+\s+(\w+)\s+([^\n]*?)\s*<-- prediction\s*$', body, re.M)
        location, details = marked[0] if len(marked) == 1 else (None, '')
        if len(marked) != 1:
            print('WARNING: Missing or ambiguous observation marker')
        def departure(label):
            match = re.search(rf'\b{label}\s+(\d{{2}}:\d{{2}})\b', details)
            return match[1] if match else None
        delay = re.search(r'^\s*departure_delay_min:\s*([-\d.]+)', body, re.M)
        predictions.append(dict(rid=rid[1], prediction_destination=probability[1].upper(),
                                observation_location=location, scheduled_departure=departure('sched dep'),
                                actual_departure=departure('actual dep'), departure_delay_min=float(delay[1]) if delay else None,
                                predicted_probability=p))
    return predictions


def find_destination(payload, aliases):
    details = payload.get('serviceAttributesDetails', {})
    locations = details.get('locations', []) if isinstance(details, dict) else []
    matches = [loc for loc in locations if str(loc.get('location', '')).upper() in aliases]
    if len(matches) > 1:
        print('WARNING: Repeated destination; using last matching call')
    return matches[-1] if matches else None


def load_service(client, rid, cache_dir):
    path = cache_dir / f'{rid}.json'
    if path.exists():
        return json.loads(path.read_text(encoding='utf-8'))
    if client is None:
        raise FileNotFoundError(f'Offline cache missing: {path}')
    payload = client.service_details(rid)
    cache_dir.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as f:
        json.dump(payload, f, indent=2)
    return payload


OUTCOME_FIELDS = ['rid', 'service', 'destination', 'scheduled_arrival', 'actual_arrival',
                  'arrival_delay_min', 'late_10min', 'n_predictions']
PREDICTION_FIELDS = OUTCOME_FIELDS + ['prediction_destination', 'observation_location',
    'scheduled_departure', 'actual_departure', 'departure_delay_min', 'predicted_probability']


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('log', 'services', 'cache-dir', 'output-dir'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--overwrite', action='store_true')
    args = parser.parse_args(argv)
    paths = [args.output_dir / name for name in ('ecml_live_outcomes.csv', 'ecml_live_validation.csv')]
    if not args.overwrite and any(p.exists() for p in paths):
        raise FileExistsError('Output already exists; choose another directory or use --overwrite')
    services = load_configuration(args.services)
    predictions = extract_live_predictions(args.log.read_text(encoding='utf-8'))
    if not predictions:
        raise ValueError('No valid prediction blocks found; check watcher log format')
    missing = [s['rid'] for s in services if not (args.cache_dir / f"{s['rid']}.json").exists()]
    context = nullcontext(None)
    if missing:
        if args.offline:
            raise FileNotFoundError(f'Missing offline cache for {len(set(missing))} service(s)')
        from railpulse.data.hsp_client import HSPClient
        key = os.environ.get('RDM_HSP_API_KEY')
        if not key:
            raise RuntimeError('Set RDM_HSP_API_KEY to retrieve missing responses')
        context = HSPClient(key)
    outcomes, rows = [], []
    with context as client:
        for service in services:
            rid, aliases = service['rid'], service['destination_aliases']
            location = find_destination(load_service(client, rid, args.cache_dir), aliases) or {}
            booked, actual = location.get('gbtt_pta'), location.get('actual_ta')
            delay = arrival_delay_minutes(booked, actual)
            if delay is not None and abs(delay) > 360:
                print('WARNING: Unusual arrival delay; inspect cached response')
            matched = [p for p in predictions if p['rid'] == rid and p['prediction_destination'] in aliases]
            if not matched:
                print(f'WARNING: No matching predictions for {rid}/{service["destination"]}')
            outcome = dict(rid=rid, service=service['name'], destination=service['destination'],
                           scheduled_arrival=booked, actual_arrival=actual, arrival_delay_min=delay,
                           late_10min=int(delay >= 10) if delay is not None else None, n_predictions=len(matched))
            outcomes.append(outcome)
            rows.extend({**outcome, **p} for p in matched)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for path, fields, records in zip(paths, (OUTCOME_FIELDS, PREDICTION_FIELDS), (outcomes, rows)):
        with path.open('w' if args.overwrite else 'x', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(records)
        print(f'Saved {len(records)} rows: {path}')


if __name__ == '__main__':
    main()
