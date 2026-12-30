"""Offline proposed explanation-v2 format and additive quality gates.

Not registered in the live adapter. Legacy requests, validators and scores stay intact.
"""
from decimal import Decimal
import json
import re

from .ai_contracts import fields, scalar_equal
from .ai_explanations import validate_request, check_response
from .provider_formats import COMMON, MODEL, LIMITS, obj

PROMPT_VERSION = 'actucheck-explanation-by-fact-v2-candidate-D47'
REQUIRED_FIELDS = {
    'financial': ('metric','basis','currency','verified_cents','control_cents','variance_cents','status','review_state'),
    'populations': ('status','control_count','verified_count'),
    'finding': ('rule_id','severity'),
}
INSTRUCTIONS = (
    'Draft a short evidence-bound reconciliation explanation. Return every required fact and field in the schema, '
    'including the exact financial measurement basis. Copy factual values with their exact '
    'types: integer cents stay integer cents, unknown verified values and variances stay null, and currencies, '
    'statuses, identifier_status and review_state stay unchanged. Never replace unknown amounts with zero or '
    'diagnostic subtotals. Every financial fact requires metric, basis, currency, verified_cents, control_cents, '
    'variance_cents, status and review_state. Every population requires status, control_count and '
    'verified_count. Preserve population basis and identifier_status if discussed, citing them through additional_claims. '
    'Every finding requires rule_id and severity. Cite other factual '
    'statements through additional_claims; these cannot replace required fields. '
    'In draft_text write money only as an ungrouped signed integer followed by its currency and the word cents, '
    'for example 45000 CAD cents. Do not convert to dollars or call 45000 cents CAD 45000. Preserve signs. '
    'Explain period_total as the reporting-period total, cumulative_at_valuation as cumulative through valuation, '
    'and balance_at_valuation as the closing balance. Never infer approval, release, causes or complete membership '
    'from matching totals. Dataset remains provisional where supplied. End with Human inspection is pending. '
    'Free prose still requires human factual inspection; the schema does not certify it.'
)


def required_facts(request):
    validate_request(request)
    result=[]
    for fact in request['facts']:
        names=REQUIRED_FIELDS.get(fact['kind'])
        if names:
            if any(name not in fact['values'] for name in names):
                raise ValueError('Deterministic source lacks a required claim field')
            result.append((fact,names))
    return result


def required_claims(request):
    return [{'evidence_id':fact['evidence_id'],'field':name,'value':fact['values'][name]}
            for fact,names in required_facts(request) for name in names]


def missing_or_inconsistent_claims(request,response):
    actual={(c['evidence_id'],c['field']):c for c in response['claims']}
    issues=[]
    for expected in required_claims(request):
        found=actual.get((expected['evidence_id'],expected['field']))
        if found is None:
            issues.append({'code':'AI_MISSING_REQUIRED_CLAIM','expected':expected})
        elif not scalar_equal(found['value'],expected['value']):
            issues.append({'code':'AI_REQUIRED_CLAIM_MISMATCH','expected':expected,'actual':found})
    return issues


_NUMBER=r'[+\-\u2212]?\d(?:[\d,]*\d)?(?:\.\d+)?'
_CURRENCY=r'CAD|USD|EUR|GBP'
_PATTERNS=[re.compile(r'\b(?P<currency>'+_CURRENCY+r')\s+(?P<amount>'+_NUMBER+r')(?:\s+(?P<unit>cents?|dollars?))?\b'),
           re.compile(r'(?<![\w.,])(?P<amount>'+_NUMBER+r')\s+(?P<currency>'+_CURRENCY+r')(?:\s+(?P<unit>cents?|dollars?))?\b')]


def money_mentions(text):
    result=[];seen=set()
    for pattern in _PATTERNS:
        for match in pattern.finditer(text):
            if any(a<=match.start()<b or match.start()<=a<match.end() for a,b in seen):continue
            seen.add(match.span());raw=match['amount'].replace('\u2212','-');unit=match['unit']
            entry={'text':match[0],'start':match.start(),'end':match.end(),'currency':match['currency'],
                   'unit':'cents' if unit and unit.startswith('cent') else 'dollars'}
            if not re.fullmatch(r'[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?',raw):
                entry['error']='invalid_number_grouping'
            else:
                value=Decimal(raw.replace(',',''))
                cents=value if entry['unit']=='cents' else value*100
                if cents!=cents.to_integral_value() or (entry['unit']=='dollars' and value.as_tuple().exponent < -2):
                    entry['error']='fractional_cent_or_excess_precision'
                else:entry['cents']=int(cents)
            result.append(entry)
    return sorted(result,key=lambda r:r['start'])


def monetary_prose_issues(request,response,*,require_explicit_cents=False):
    facts={f['evidence_id']:f['values'] for f in request['facts']}
    supported=set()
    for claim in response['claims']:
        values=facts.get(claim['evidence_id'],{})
        if (claim['evidence_id'] in response['evidence_refs'] and claim['field'].endswith('_cents') and
                type(claim['value']) is int and scalar_equal(claim['value'],values.get(claim['field']))):
            supported.add((values.get('currency'),claim['value']))
    issues=[]
    for mention in money_mentions(response['draft_text']):
        if 'error' in mention or (mention['currency'],mention.get('cents')) not in supported:
            issues.append({'code':'AI_MONETARY_TEXT_MISMATCH','mention':mention})
        if require_explicit_cents and mention['unit']!='cents':
            issues.append({'code':'AI_MONETARY_UNIT_FORMAT','mention':mention})
    return issues


def quality_check(request,response,*,require_explicit_cents=False):
    legacy=check_response(request,response)
    return {'required_claim_issues':missing_or_inconsistent_claims(request,response),
            'money_issues':monetary_prose_issues(request,response,require_explicit_cents=require_explicit_cents),
            'legacy_issues':legacy,'human_review_required':True,
            'limitation':'Recognized money is checked against cited currency/cents pairs; this does not prove metric attribution, causality, negation or arbitrary prose completeness.'}


def _value_schema(name,value):
    if name.endswith('_cents') or name in ('control_count','verified_count'):
        return {'type':['integer','null']}
    return {'type':['string','null']} if value is None else {'type':'boolean' if type(value) is bool else 'integer' if type(value) is int else 'string'}


def candidate_schema(request):
    facts={}
    for index,(fact,names) in enumerate(required_facts(request),1):
        facts['fact_'+str(index).zfill(3)]=obj({'evidence_id':{'type':'string','enum':[fact['evidence_id']]},
            'values':obj({name:_value_schema(name,fact['values'][name]) for name in names})})
    return obj({'version':{'type':'integer','enum':[2]},'kind':{'type':'string','enum':['explanation_response_by_fact']},
        'request_id':{'type':'string','enum':[request['request_id']]},
        'evidence_sha256':{'type':'string','enum':[request['evidence_sha256']]},'draft_text':{'type':'string'},
        'facts':obj(facts),'additional_claims':{'type':'array','items':obj({'evidence_id':{'type':'string'},
            'field':{'type':'string'},'value':{'type':['string','integer','boolean','null']}})}})


def candidate_wire_request(request):
    return {'model':MODEL,'instructions':COMMON+' '+INSTRUCTIONS,
        'input':[{'role':'user','content':json.dumps(request,ensure_ascii=True,sort_keys=True)}],
        'text':{'format':{'type':'json_schema','name':'explanation_by_fact_v2','strict':True,'schema':candidate_schema(request)}},
        'max_output_tokens':LIMITS['output_tokens'],'reasoning':{'effort':'none'},'store':False,'background':False,'tools':[]}


def normalize_candidate_response(request,response):
    fields(response,'version kind request_id evidence_sha256 draft_text facts additional_claims')
    if type(response['version']) is not int or response['version']!=2 or response['kind']!='explanation_response_by_fact':
        raise ValueError('Unsupported candidate format')
    for key in ('request_id','evidence_sha256'):
        if response[key]!=request[key]:raise ValueError('Stale candidate binding')
    required=required_facts(request);keys=['fact_'+str(i).zfill(3) for i in range(1,len(required)+1)]
    if not isinstance(response['facts'],dict) or set(response['facts'])!=set(keys):raise ValueError('Every required fact must be present')
    claims=[]
    for key,(fact,names) in zip(keys,required):
        found=response['facts'][key];fields(found,'evidence_id values')
        if found['evidence_id']!=fact['evidence_id']:raise ValueError('Wrong fact identity')
        if not isinstance(found['values'],dict) or set(found['values'])!=set(names):raise ValueError('Every required field must be explicit')
        claims.extend({'evidence_id':found['evidence_id'],'field':name,'value':found['values'][name]} for name in names)
    if not isinstance(response['additional_claims'],list):raise ValueError('Additional claims must be a list')
    claims+=response['additional_claims']
    normalized={'version':1,'kind':'explanation_response','request_id':request['request_id'],
        'evidence_sha256':request['evidence_sha256'],'draft_text':response['draft_text'],
        'evidence_refs':sorted({c['evidence_id'] for c in claims}),'claims':claims}
    checked=quality_check(request,normalized,require_explicit_cents=True)
    if checked['required_claim_issues'] or checked['money_issues'] or any(i['code'] in ('AI_INCONSISTENT_CLAIM','AI_UNSUPPORTED_CLAIM','AI_UNKNOWN_EVIDENCE') for i in checked['legacy_issues']):
        raise ValueError('Candidate failed required coverage, value or monetary-unit checks')
    return normalized
