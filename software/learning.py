"""Mandatory, concise diagnostic purpose; never invent a missing explanation."""
import re
from workstation import Rejected

def validate_why(value):
    if not isinstance(value,str) or not value.strip() or '\n' in value or '\r' in value or len(value)>260:
        raise Rejected('why_this_test must be one nonempty sentence')
    text=value.strip()
    # Decimal points do not end sentences. Authors should spell out abbreviations.
    ends=list(re.finditer(r'[.!?](?=\s|$)',text))
    if len(ends)!=1 or ends[0].end()!=len(text):
        raise Rejected('why_this_test must contain exactly one sentence with terminal punctuation')
    generic=r'helps (?:us )?(?:diagnose|understand)|everything is working|checks? for (?:any )?(?:problems|issues)|finds? the fault'
    asserted=r'confirms? .*(?:is faulty|has failed|is defective|is damaged)'
    if re.search(generic,text,re.I) or re.search(asserted,text,re.I):
        raise Rejected('Explain the specific measurement purpose without generic wording or confirmed-fault assumptions')
    return {'word_count':len(text.split()),'preferred_length':10<=len(text.split())<=20}

def validate_step(step):
    validate_why(step.why_this_test)
    if not isinstance(step.test_name,str) or not step.test_name.strip():raise Rejected('Test name required')
    if step.power_state not in ('UNPOWERED','LOW_VOLTAGE_POWERED','SIMULATED'):
        raise Rejected('Explicit supported power state required')
    if step.plan.simulated != (step.power_state=='SIMULATED'):
        raise Rejected('Power-state provenance differs from the plan')
    if step.plan.mode in ('RES','CONT','DIOD','CAP','ESR','LOWR') and step.power_state=='LOW_VOLTAGE_POWERED':
        raise Rejected('Excitation is forbidden in a powered diagnostic step')
    if not isinstance(step.details,str) or len(step.details)>4000:raise Rejected('Invalid optional details')
    if not isinstance(step.instrument_id,str) or not step.instrument_id:raise Rejected('Instrument identity required')
    from control_model import RANGES
    value=step.requested_range
    if value!='AUTO' and (isinstance(value,bool) or not isinstance(value,(int,float)) or value not in RANGES.get(step.plan.mode,())):
        raise Rejected('Unsupported diagnostic range')
    step.plan.validate()

def metadata(step):
    validate_step(step)
    return {'test_name':step.test_name,'power_state':step.power_state,
            'why_this_test':step.why_this_test,'details':step.details,
            'instrument_setup':{'instrument':step.instrument_id,'function':step.plan.mode,'range':step.requested_range}}
