"""Future-format regressions using deterministic facts and installed SDK HTTP mock."""
from copy import deepcopy
from pathlib import Path
import json
import socket

import pytest
import jsonschema

from src.actucheck.ai_contracts import read_json,digest
from src.actucheck.ai_explanations import check_response
from src.actucheck.provider_formats import wire_request,response_schema,MODEL,DEPENDENCIES
from src.actucheck.explanation_candidate import (required_facts,required_claims,candidate_schema,candidate_wire_request,
    normalize_candidate_response,quality_check,money_mentions,monetary_prose_issues)

ROOT=Path(__file__).resolve().parents[1]
IDS=['E01','E02','E03','E04','E05','E06','E07','E08']
def request(case='E2E'):
    return read_json(ROOT/('runs/phase5-narrative-D42/cases/E2E/request.json' if case=='E2E' else 'runs/phase5bc-remaining-D30/cases/'+case+'/request.json'))
def candidate(req):
    return {'version':2,'kind':'explanation_response_by_fact','request_id':req['request_id'],
        'evidence_sha256':req['evidence_sha256'],'draft_text':'Human inspection is pending.',
        'facts':{'fact_'+str(i).zfill(3):{'evidence_id':fact['evidence_id'],
            'values':{name:fact['values'][name] for name in names}} for i,(fact,names) in enumerate(required_facts(req),1)},
        'additional_claims':[]}

@pytest.mark.parametrize('case',IDS+['E2E'])
def test_complete_format_preserves_all_required_facts_types_nulls_and_frozen_claims(case):
    req=request(case);raw=candidate(req);before=deepcopy(raw)
    jsonschema.validate(raw,candidate_schema(req));flat=normalize_candidate_response(req,raw)
    assert raw==before
    assert not quality_check(req,flat)['required_claim_issues']
    expected=read_json(ROOT/('runs/phase5-narrative-D42/cases/E2E/expected.json' if case=='E2E' else 'runs/phase5bc-remaining-D30/cases/'+case+'/expected.json'))['claims']
    actual={(c['evidence_id'],c['field']):c['value'] for c in flat['claims']}
    assert all(type(actual[c['evidence_id'],c['field']]) is type(c['value']) and actual[c['evidence_id'],c['field']]==c['value'] for c in expected)
    assert quality_check(req,flat)['human_review_required'] is True

@pytest.mark.parametrize('entry',['E05-1','E06-1','E06-2','E06-3','E07-1','E08-1','E2E-1'])
def test_retained_omission_passes_legacy_schema_but_additive_guard_rejects_missing_basis(entry):
    d=read_json(ROOT/'runs/phase5-live-D44/outputs'/entry/'draft/draft.json');before=digest(d)
    jsonschema.validate(d['response'],response_schema(d['request']))
    assert not any(i['code']=='AI_MISSING_REQUIRED_CLAIM' for i in check_response(d['request'],d['response']))
    issues=quality_check(d['request'],d['response'])['required_claim_issues']
    assert [i['expected']['field'] for i in issues]==['basis']*4
    assert digest(d)==before

@pytest.mark.parametrize('tamper',['missing_fact','missing_basis','extra_field','bad_null','bad_currency','bad_basis','bad_status','wrong_identity','stale_id','duplicate_extra'])
def test_no_repair_of_incomplete_or_inconsistent_candidate(tamper):
    req=request('E06');raw=candidate(req)
    key=next(k for k,v in raw['facts'].items() if v['evidence_id']=='financial:paid_loss_to_date')
    if tamper=='missing_fact':del raw['facts'][key]
    elif tamper=='missing_basis':del raw['facts'][key]['values']['basis']
    elif tamper=='extra_field':raw['facts'][key]['values']['invented']=1
    elif tamper=='bad_null':raw['facts'][key]['values']['verified_cents']=0
    elif tamper=='bad_currency':raw['facts'][key]['values']['currency']='USD'
    elif tamper=='bad_basis':raw['facts'][key]['values']['basis']='period_total'
    elif tamper=='bad_status':raw['facts'][key]['values']['status']='matched'
    elif tamper=='wrong_identity':raw['facts'][key]['evidence_id']='financial:earned_premium'
    elif tamper=='stale_id':raw['request_id']='wrong'
    else:raw['additional_claims']=[{'evidence_id':'financial:paid_loss_to_date','field':'basis','value':'cumulative_at_valuation'}]
    before=deepcopy(raw)
    with pytest.raises((ValueError,KeyError)):normalize_candidate_response(req,raw)
    assert raw==before

@pytest.mark.parametrize('text,cents',[('45000 CAD cents',45000),('CAD 45,000 cents',45000),('CAD 450.00',45000),
    ('450.00 CAD dollars',45000),('-2500 CAD cents',-2500),('CAD -25.00',-2500),('0 CAD cents',0)])
def test_exact_decimal_unit_parsing(text,cents):
    assert money_mentions(text)[0]['cents']==cents

@pytest.mark.parametrize('text,okay',[('45000 CAD cents',True),('CAD 450.00',True),('CAD 45,000',False),
    ('CAD 45,000 cents',True),('45000 USD cents',False),('CAD 450.001',False),('CAD 45,00',False)])
def test_money_checks_against_cited_currency_and_deterministic_cents(text,okay):
    req=request();flat=normalize_candidate_response(req,candidate(req));flat['draft_text']=text
    assert bool(monetary_prose_issues(req,flat)) is (not okay)

def test_null_values_do_not_become_zero_and_future_unit_rule_does_not_allow_dollars():
    req=request('E06');flat=normalize_candidate_response(req,candidate(req))
    assert next(c for c in flat['claims'] if c['evidence_id']=='financial:paid_loss_to_date' and c['field']=='verified_cents')['value'] is None
    flat['draft_text']='CAD 450.00'
    assert monetary_prose_issues(req,flat,require_explicit_cents=True)[0]['code']=='AI_MONETARY_UNIT_FORMAT'

def test_legacy_wire_is_unchanged_and_candidate_does_not_add_independent_reference_answers():
    req=request();legacy=read_json(ROOT/'runs/phase5-narrative-D42/cases/E2E/outbound.json')
    assert wire_request(req)==legacy
    revised=candidate_wire_request(req)
    assert json.loads(revised['input'][0]['content'])==req
    assert revised['model']==legacy['model'] and revised['max_output_tokens']==legacy['max_output_tokens']
    def check(node):
        if isinstance(node,dict):
            if node.get('type')=='object':assert set(node['properties'])==set(node['required']) and node['additionalProperties'] is False
            for v in node.values():check(v)
        elif isinstance(node,list):
            for v in node:check(v)
    check(revised['text']['format']['schema'])

def test_installed_sdk_serializes_exact_proposal_using_in_process_http_mock(monkeypatch):
    from importlib.metadata import version
    assert version('openai')==DEPENDENCIES['openai']
    from openai import OpenAI
    import httpx2
    req=request();raw=candidate(req);wire=candidate_wire_request(req);calls=[]
    monkeypatch.setattr(socket,'create_connection',lambda *a,**k:pytest.fail('Network forbidden'))
    monkeypatch.setattr(socket,'getaddrinfo',lambda *a,**k:pytest.fail('DNS forbidden'))
    def handler(http_request):
        assert str(http_request.url)=='https://api.openai.com/v1/responses'
        payload=json.loads(http_request.content);calls.append(payload)
        assert payload==wire
        return httpx2.Response(200,json={'id':'offline-format-only','object':'response','created_at':0,'model':MODEL,'status':'completed',
            'output':[{'id':'offline-message','type':'message','role':'assistant','status':'completed',
                'content':[{'type':'output_text','text':json.dumps(raw),'annotations':[]}]}],
            'usage':{'input_tokens':100,'output_tokens':100,'total_tokens':200}})
    with httpx2.Client(transport=httpx2.MockTransport(handler)) as transport:
        with OpenAI(api_key='offline-test-no-network',http_client=transport,max_retries=0) as sdk:
            result=sdk.responses.create(**wire)
            normalized=normalize_candidate_response(req,json.loads(result.output_text))
    assert len(calls)==1 and not quality_check(req,normalized)['required_claim_issues']
