"""Independent synthetic tests for the legacy log validation utility."""
import csv
import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('validate_ecml_live', Path(__file__).resolve().parents[1] / 'scripts/validate_ecml_live.py')
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)

RID = '203002190000001'


def block(destination, probability):
    return f'''RAILPULSE LIVE ECML PREDICTION
RID: {RID}
Passenger corridor:
  2 YORK sched arr 10:15   sched dep 10:18   actual arr 10:21   actual dep 10:24 <-- prediction
V1 features:
  departure_delay_min: 6.0
Probability of arriving >=10 min late at {destination}: {probability}%
'''


@pytest.mark.parametrize('value,expected', [('0930',570),('9:30',570),('23:59',1439),('2460',None),(None,None),('invalid',None)])
def test_time_parsing(value, expected):
    assert validator.parse_hhmm(value) == expected


@pytest.mark.parametrize('booked,actual,expected', [('2355','0010',15),('0005','2355',-10),('1000',None,None)])
def test_delay(booked, actual, expected):
    assert validator.arrival_delay_minutes(booked, actual) == expected


def test_extract_prediction():
    p, = validator.extract_live_predictions(block('YORK',75))
    assert p == dict(rid=RID,prediction_destination='YORK',observation_location='YORK',scheduled_departure='10:18',actual_departure='10:24',departure_delay_min=6.0,predicted_probability=.75)


def test_missing_offline_cache(tmp_path):
    with pytest.raises(FileNotFoundError):
        validator.load_service(None,RID,tmp_path)


def test_offline_validation(tmp_path, monkeypatch):
    monkeypatch.delenv('RDM_HSP_API_KEY',raising=False)
    log = tmp_path / 'log.txt'
    log.write_text(block('YORK',75)+block('PBRO',25))
    config = tmp_path / 'services.json'
    config.write_text(json.dumps([dict(rid=RID,name='Synthetic journey',destination='YRK',destination_aliases=['YORK']),dict(rid=RID,name='Synthetic onward journey',destination='PBO',destination_aliases=['PBRO'])]))
    cache = tmp_path / 'cache'
    cache.mkdir()
    (cache / f'{RID}.json').write_text(json.dumps({'serviceAttributesDetails':{'locations':[{'location':'YRK','gbtt_pta':'1100','actual_ta':'1112'},{'location':'PBO','gbtt_pta':'1200','actual_ta':None}]}}))
    output = tmp_path / 'output'
    args = ['--log',str(log),'--services',str(config),'--cache-dir',str(cache),'--output-dir',str(output),'--offline']
    validator.main(args)
    with (output/'ecml_live_outcomes.csv').open() as f:
        outcomes = list(csv.DictReader(f))
    with (output/'ecml_live_validation.csv').open() as f:
        rows = list(csv.DictReader(f))
    assert len(outcomes)==len(rows)==2
    assert [r['late_10min'] for r in outcomes]==['1','']
    assert [r['n_predictions'] for r in outcomes]==['1','1']
    assert [(r['destination'],r['prediction_destination'],r['predicted_probability']) for r in rows]==[('YRK','YORK','0.75'),('PBO','PBRO','0.25')]
    with pytest.raises(FileExistsError):
        validator.main(args)
