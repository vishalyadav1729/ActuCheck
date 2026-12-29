"""No-retry authorization and exact outbound integrity, entirely offline."""
from copy import deepcopy
from hashlib import sha256
import json

import pytest

from evaluation.ai_sequence import verify_sequence, verify_payload
from src.actucheck.ai_contracts import write_json, digest
from src.actucheck.provider_formats import wire_request
from src.actucheck.provider_openai import ProviderFailure
from test_ai_provider import local_packet
from test_project_budget import REVIEW


IDS=["E05-1","E06-1","E06-2","E06-3","E07-1","E08-1","E2E-1"]


@pytest.mark.parametrize("tamper",[None,"retry","entry","bound"])
def test_only_exact_seven_entry_no_retry_authority_is_accepted(tamper):
    proposal={"sequence":[{"entry_id":x} for x in IDS]}
    auth={**REVIEW,"proposal_sha256":digest(proposal),"allowed_entries":IDS.copy(),"max_new_attempts":7,"retries":0}
    if tamper=="retry":auth["retries"]=1
    elif tamper=="entry":auth["allowed_entries"][0]="M04-1"
    elif tamper=="bound":auth["max_new_attempts"]=8
    if tamper:
        with pytest.raises(ValueError):verify_sequence(proposal,auth)
    else:verify_sequence(proposal,auth)


def test_wire_is_checked_against_frozen_file_digest_and_builder(tmp_path):
    req,packet,directory,_=local_packet(tmp_path)
    write_json(directory/"request.json",req)
    write_json(directory/"outbound.json",wire_request(req))
    def identity(p):return {"path":str(p),"file_sha256":"sha256:"+sha256(p.read_bytes()).hexdigest()}
    row={"source_packet":identity(directory/"packet_manifest.json"),"request":identity(directory/"request.json"),
        "outbound":identity(directory/"outbound.json"),"packet_sha256":digest(packet),"request_id":req["request_id"],"wire_sha256":digest(wire_request(req))}
    verify_payload(row)
    payload=wire_request(req);payload["max_output_tokens"]=1
    (directory/"outbound.json").write_text(json.dumps(payload))
    with pytest.raises(ProviderFailure,match="unexpected_outbound_scope"):verify_payload(row)
