"""Exact D47 format through the real adapter; temporary ledgers and no network."""
from copy import deepcopy
from pathlib import Path
import json
import socket

import pytest

from src.actucheck.ai_contracts import digest,read_json
from src.actucheck.explanation_candidate import candidate_wire_request,PROMPT_VERSION,quality_check
from src.actucheck.provider_openai import OpenAIResponseProvider,ProviderFailure,packet_manifest,SharedBudget
from src.actucheck.provider_budget import ProjectBudget
from test_ai_provider import local_packet,ClientDouble,raw_response
from test_project_budget import install_controls,REVIEW
from test_explanation_candidate import request,candidate

AUTHORIZED='sha256:3eb82906526c9447d26faaee2e84231c9b52738a78b3b3d9e7e410d398d91bf8'

def setup_packet(tmp_path,*,amend=False):
    req=request();_,packet,directory,auth=local_packet(tmp_path,req)
    packet.update(prompt_version=PROMPT_VERSION,explanation_response_format='by_fact_v2_candidate',
        mapping_response_format='array_v1',execution_scope='corrected_E2E_pilot',
        execution_policy={'max_outputs':1,'max_attempts':1,'retries':0},
        entries=[{'case_id':'E2E','task':'explanation','repetition':1,'request_id':req['request_id'],'wire_sha256':AUTHORIZED}])
    if amend:
        from test_budget_amendment import amended
        folder=tmp_path/'amendment';folder.mkdir()
        _,ledger,_,_=amended(folder);packet['ledger_directory']=str(ledger)
    (directory/'packet_manifest.json').write_text(json.dumps(packet))
    authority=read_json(auth);authority['packet_sha256']=digest(packet);auth.write_text(json.dumps(authority))
    if amend:
        guard=ProjectBudget(ledger)
        (ledger/'project_api_resume.json').write_text(json.dumps({**REVIEW,'resume_api':True,
            'packet_sha256':digest(packet),'controls_sha256':digest(guard._read('budget_controls.json'))}))
    else:install_controls(packet)
    return req,packet,directory,auth

def test_pinned_sdk_real_adapter_preserves_exact_authorized_body_and_normalizes(tmp_path,monkeypatch):
    from openai import OpenAI
    import httpx2
    req,packet,directory,auth=setup_packet(tmp_path)
    calls=[]
    monkeypatch.setattr(socket,'create_connection',lambda *a,**k:pytest.fail('Network forbidden'))
    monkeypatch.setattr(socket,'getaddrinfo',lambda *a,**k:pytest.fail('DNS forbidden'))
    def handler(http_request):
        payload=json.loads(http_request.content);calls.append(payload)
        assert digest(payload)==AUTHORIZED and payload==candidate_wire_request(req)
        assert str(http_request.url)=='https://api.openai.com/v1/responses'
        raw=raw_response(candidate(req));raw.update(object='response',created_at=0)
        raw['output'][0].update(id='offline-message',role='assistant',status='completed')
        raw['output'][0]['content'][0]['annotations']=[]
        return httpx2.Response(200,json=raw)
    with httpx2.Client(transport=httpx2.MockTransport(handler)) as transport:
        with OpenAI(api_key='offline-test-no-network',http_client=transport,max_retries=0) as sdk:
            provider=OpenAIResponseProvider(directory,auth,tmp_path/'E2E-1/provider',test_client=sdk,test_counter=lambda _:7173)
            normalized,meta=provider.respond(req)
    assert len(calls)==1 and meta['generation_settings']['manual_retries']==0
    assert not quality_check(req,normalized,require_explicit_cents=True)['required_claim_issues']
    bound=read_json(tmp_path/'E2E-1/provider/attempt-001/normalization_binding.json')
    assert bound['wire_sha256']==AUTHORIZED
    assert meta['usage']=={'input_tokens':1000,'output_tokens':500}
    second=ClientDouble([raw_response(candidate(req))])
    with pytest.raises(ProviderFailure,match='already_attempted_or_completed'):
        OpenAIResponseProvider(directory,auth,tmp_path/'again/provider',test_client=second,test_counter=lambda _:7173).respond(req)
    assert second.calls==[]

def test_corrected_profile_never_retries_unknown_usage(tmp_path):
    req,packet,directory,auth=setup_packet(tmp_path)
    class APIConnectionError(Exception):pass
    client=ClientDouble([APIConnectionError(),raw_response(candidate(req))])
    with pytest.raises(ProviderFailure,match='provider_failure'):
        OpenAIResponseProvider(directory,auth,tmp_path/'E2E-1/provider',test_client=client,test_counter=lambda _:7173).respond(req)
    state=SharedBudget(packet).state()
    assert len(client.calls)==len(state['attempts'])==1
    assert state['attempts'][0]['charged_nano_usd']==313500000 and 'usage' not in state['attempts'][0]

@pytest.mark.parametrize('bad',['missing_basis','unit_error','null_substitution'])
def test_adapter_retains_failed_raw_output_and_usage_without_repair(tmp_path,bad):
    req,packet,directory,auth=setup_packet(tmp_path);raw=candidate(req)
    key=next(k for k,v in raw['facts'].items() if v['evidence_id']=='financial:earned_premium')
    if bad=='missing_basis':del raw['facts'][key]['values']['basis']
    elif bad=='unit_error':raw['draft_text']='Earned premium is CAD 45,000.'
    else:raw['facts'][key]['values']['verified_cents']=None
    client=ClientDouble([raw_response(raw)])
    with pytest.raises(ProviderFailure,match='invalid_explanation_response_format'):
        OpenAIResponseProvider(directory,auth,tmp_path/'E2E-1/provider',test_client=client,test_counter=lambda _:7173).respond(req)
    retained=tmp_path/'E2E-1/provider/attempt-001'
    assert read_json(retained/'raw_explanation_response.json')==raw
    assert not (retained/'normalized_explanation_response.json').exists()
    assert 'usage' in SharedBudget(packet).state()['attempts'][0] and len(client.calls)==1

def test_original_six_baseline_and_56_allowance_are_enforced_before_transport(tmp_path):
    req,packet,directory,auth=setup_packet(tmp_path,amend=True);budget=SharedBudget(packet)
    before=budget.state();guard=budget.guard
    assert guard.summary(before)['allowance_baseline_attempt_count']==6
    # Use one conservative unknown reserve in this temporary ledger.
    other_packet={**packet,'execution_scope':'other_temporary_fixture'}
    resume=guard.directory/'project_api_resume.json';old_resume=read_json(resume)
    resume.write_text(json.dumps({**old_resume,'packet_sha256':digest(other_packet)}))
    with SharedBudget(other_packet).locked() as other:other.reserve('other-authorized-unknown','wire')
    resume.write_text(json.dumps(old_resume))
    client=ClientDouble([raw_response(candidate(req))])
    with pytest.raises(ProviderFailure,match='project_budget_allowance_cap'):
        OpenAIResponseProvider(directory,auth,tmp_path/'E2E-1/provider',test_client=client,test_counter=lambda _:7173).respond(req)
    assert client.calls==[]
    after=budget.state();assert after['attempts'][:21]==before['attempts']
    assert guard.summary(after)['unknown_usage_reservations_nano_usd']==1254000000

@pytest.mark.parametrize('change',[{'execution_policy':{'max_outputs':1,'max_attempts':2,'retries':1}},
    {'execution_scope':'remaining_revised_evaluation'},{'prompt_version':'wrong'},{'explanation_response_format':'unknown'}])
def test_changed_profile_is_blocked(tmp_path,change):
    _,packet,directory,_=setup_packet(tmp_path);packet.update(change)
    (directory/'packet_manifest.json').write_text(json.dumps(packet))
    with pytest.raises(ProviderFailure):packet_manifest(directory)

def test_single_attempt_owner_policy_cannot_continue_or_expand(tmp_path):
    from src.actucheck.provider_execution import execution_policy,may_continue,ExecutionFailure
    req,packet,directory,auth=setup_packet(tmp_path)
    state=SharedBudget(packet).state()
    policy={**REVIEW,'version':1,'kind':'owner_single_attempt','packet_sha256':digest(packet),
        'baseline_shared_attempts':0,'baseline_attempts_sha256':digest(state['attempts']),
        'max_new_attempts':1,'allowed_entries':packet['entries'],'continue_output_validation':False,'stop_unknown_usage':True}
    path=directory/'owner_execution_policy.json';path.write_text(json.dumps(policy))
    checked=execution_policy(directory,packet)
    assert may_continue(checked,tmp_path,packet['entries'][0],packet,'invalid_structured_output') is False
    for change in ({'max_new_attempts':2},{'continue_output_validation':True}):
        path.write_text(json.dumps({**policy,**change}))
        with pytest.raises(ExecutionFailure):execution_policy(directory,packet)
