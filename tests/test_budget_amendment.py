"""Versioned allowance amendment regressions. All writes are temporary/offline."""
from copy import deepcopy
import json

import pytest

from src.actucheck.ai_contracts import digest, read_json, write_json
from src.actucheck.provider_budget import ProjectBudget, controls_document, maximum_reservation, atomic_json
from src.actucheck.provider_formats import LIMITS, PRICES
from src.actucheck.provider_openai import SharedBudget, ProviderFailure
from test_ai_provider import local_packet, ClientDouble
from test_project_budget import REVIEW


def amended(tmp_path):
    _, packet, _, _ = local_packet(tmp_path)
    directory = tmp_path / "ledger"
    packet["ledger_directory"] = str(directory)
    directory.mkdir(exist_ok=True)
    attempts=[]
    for n in range(1,22):
        item={"attempt":n,"request_id":"old","wire_sha256":"old","status":"response_received"}
        if n<=3:
            item.update(charged_nano_usd=maximum_reservation(),cost_kind="conservative_unknown_usage_reservation")
        else:
            usage={"input_tokens":1000 if n<=6 else 4000,"output_tokens":1000}
            item.update(usage=usage,charged_nano_usd=usage["input_tokens"]*750+usage["output_tokens"]*4500)
        attempts.append(item)
    state={"version":1,"budget_id":packet["budget_id"],"limits":deepcopy(LIMITS),"prices":deepcopy(PRICES),"attempts":attempts}
    old=controls_document({**state,"attempts":attempts[:10]},6,REVIEW)
    write_json(directory/"budget.json",state)
    write_json(directory/"budget_controls.json",old)
    guard=ProjectBudget(directory);guard.checkpoint(state)
    write_json(directory/"budget_halt.json",{"decision":"halt","code":"project_budget_allowance_cap"})
    assert guard.summary(state)["persistent_halt"] is True
    archive=directory/"amendments/D44";archive.mkdir(parents=True)
    cp=read_json(directory/"budget_checkpoint.json")
    write_json(archive/"previous_controls.json",old)
    write_json(archive/"previous_checkpoint.json",cp)
    write_json(archive/"previous_halt.json",read_json(directory/"budget_halt.json"))
    amend={**REVIEW,"kind":"project_allowance_amendment","new_total_allowance_nano_usd":560000000,
        "previous_controls":{"path":"amendments/D44/previous_controls.json","sha256":digest(old)},
        "previous_checkpoint":{"path":"amendments/D44/previous_checkpoint.json","sha256":digest(cp)},
        "ledger_sha256_at_amendment":digest(state),"baseline_attempts_sha256":digest(old["allowance_baseline_attempts"])}
    write_json(archive/"amendment.json",amend)
    controls={**old,"version":2,"caps":{**old["caps"],"allowance_nano_usd":560000000},
        "allowance_amendment":{"path":"amendments/D44/amendment.json","sha256":digest(amend)}}
    atomic_json(directory/"budget_controls.json",controls)
    guard.checkpoint(state)
    write_json(directory/"budget_halt_resume.json",{**REVIEW,"resume_api":True,
        "halt_sha256":digest(read_json(directory/"budget_halt.json")),"controls_sha256":digest(controls)})
    write_json(directory/"project_api_resume.json",{**REVIEW,"resume_api":True,"controls_sha256":digest(controls),"packet_sha256":digest(packet)})
    return packet,directory,state,controls


def test_seven_bounded_settlements_keep_six_baseline_all_entries_and_unknowns(tmp_path):
    packet,directory,before,controls=amended(tmp_path)
    assert ProjectBudget(directory).summary(before)["caps"]["allowance_nano_usd"]==560000000
    with SharedBudget(packet).locked() as budget:
        for n in range(7):
            index=budget.reserve("new"+str(n),"wire"+str(n))
            budget.finish(index,"response_received",{"input_tokens":10000,"output_tokens":3000},1)
    after=read_json(directory/"budget.json")
    summary=ProjectBudget(directory).summary(after)
    assert after["attempts"][:21]==before["attempts"] and len(after["attempts"])==28
    assert summary["allowance_baseline_attempt_count"]==6
    assert summary["unknown_usage_reservations_nano_usd"]==940500000
    assert summary["allowance_accounted_nano_usd"]==112500000+147000000
    assert summary["caps"]["shared_nano_usd"]==2000000000 and summary["caps"]["project_nano_usd"]==5000000000


def test_new_unknown_blocks_next_attempt_and_creates_new_nonresumed_halt(tmp_path):
    packet,directory,before,_=amended(tmp_path)
    old_halt=(directory/"budget_halt.json").read_bytes()
    with SharedBudget(packet).locked() as budget:
        n=budget.reserve("unknown","wire")
        budget.finish(n,"timeout",None,1)
        with pytest.raises(ProviderFailure,match="project_budget_allowance_cap"):
            budget.reserve("next","next-wire")
    assert len(read_json(directory/"budget.json")["attempts"])==22
    assert ProjectBudget(directory).summary(read_json(directory/"budget.json"))["persistent_halt"] is True
    assert (directory/"budget_halt.json").read_bytes()!=old_halt
    assert read_json(directory/"amendments/D44/previous_halt.json")["code"]=="project_budget_allowance_cap"


@pytest.mark.parametrize("defect",["cap","baseline","old_archive","checkpoint","resume"])
def test_amendment_tamper_or_interruption_fails_closed(tmp_path,defect):
    packet,directory,state,controls=amended(tmp_path)
    if defect=="cap": controls["caps"]["allowance_nano_usd"]=700000000;atomic_json(directory/"budget_controls.json",controls)
    elif defect=="baseline":controls["allowance_baseline_attempts"]=[];atomic_json(directory/"budget_controls.json",controls)
    elif defect=="old_archive":atomic_json(directory/"amendments/D44/previous_controls.json",{})
    elif defect=="checkpoint":atomic_json(directory/"budget_checkpoint.json",{"version":1,"controls_sha256":"stale","state":state})
    else:atomic_json(directory/"budget_halt_resume.json",{**REVIEW,"resume_api":True,"halt_sha256":"wrong","controls_sha256":digest(controls)})
    with SharedBudget(packet).locked() as budget:
        with pytest.raises(ProviderFailure,match="project_budget"):
            budget.reserve("new","wire")
    assert read_json(directory/"budget.json")==state
