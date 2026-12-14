from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from power_telemetry import PowerContext, SupplyTelemetry, MeterTelemetry, correlate, current_view
from visual_app import demo_session
import json
from session_engine import Session
from workstation import Capabilities


class FakeOfflineMeter:
    """Admission fixture only; never opens a port or controls physical hardware."""
    capabilities=Capabilities('FAKE-OFFLINE-METER',frozenset({'VOLT:DC'}),True)
    def abort(self):pass
    def configure_range(self,*args):pass
    def read(self,*args):raise AssertionError('These integration tests do not acquire hardware readings')


class PowerTelemetryTests(unittest.TestCase):
    def setUp(self):
        # Synthetic numeric fixture: qualification flags exercise admission logic,
        # not a claim that any physical workstation has been commissioned.
        self.context=PowerContext('secondary-voltage',2,4,'source-transition-7',10,12,.1)
        self.supply=SupplyTelemetry('source','boot-S',1,'source-transition-7',10.1,10.15,
                                    11.8,.04,12,.1,'ON','CV',True)
        self.meter=MeterTelemetry('meter','boot-M',1,'source-transition-7',10.12,10.18,
                                  'regulator-input','VOLT:DC','V',11.7,'OK',True)
    def pair(self,**kw):
        return correlate(kw.pop('context',self.context),kw.pop('supply',self.supply),kw.pop('meter',self.meter),now=kw.pop('now',10.2),**kw)
    def test_requested_applied_source_and_probe_values_remain_distinct(self):
        r=self.pair()
        self.assertEqual(r['context']['requested_voltage_V'],12)
        self.assertEqual(r['supply']['voltage_V'],11.8)
        self.assertEqual(r['meter']['value'],11.7)
        self.assertTrue(r['usable_for_diagnostic_context'])
        self.assertFalse(r['simultaneous_sampling_proven'])
        self.assertFalse(r['output_enable_authorized']);self.assertIsNone(r['diagnosis'])
    def test_stale_slow_and_future_acquisition(self):
        self.assertIn('STALE_ACQUISITION',self.pair(now=12)['issues'])
        slow=replace(self.supply,acquisition_start=10,acquisition_end=10.18)
        self.assertIn('ACQUISITION_SPAN_TOO_WIDE',self.pair(supply=slow,max_window_s=.1)['issues'])
        with self.assertRaises(ValueError):self.pair(now=10.1)
    def test_previous_source_transition_and_precommand_samples_are_rejected(self):
        with self.assertRaises(ValueError):self.pair(supply=replace(self.supply,power_epoch='old'))
        with self.assertRaises(ValueError):self.pair(context=replace(self.context,commanded_at=10.14))
    def test_simulated_unqualified_and_missing_readbacks_cannot_be_actual_power_evidence(self):
        r=self.pair(supply=replace(self.supply,simulated=True,independent_sensing_qualified=False,
                                  applied_voltage_V=None,regulation='UNKNOWN'))
        for flag in ('SIMULATION_ONLY','MIXED_SIMULATION_AND_PHYSICAL','SOURCE_SENSING_UNQUALIFIED',
                     'APPLIED_SETPOINT_UNKNOWN','REGULATION_STATE_UNKNOWN'):
            self.assertIn(flag,r['issues'])
        self.assertFalse(r['usable_for_diagnostic_context'])
    def test_out_of_limit_measurement_is_preserved_as_fault_evidence(self):
        r=self.pair(supply=replace(self.supply,voltage_V=32,current_A=6,regulation='CC'))
        self.assertEqual(r['supply']['voltage_V'],32)
        self.assertEqual(r['supply']['regulation'],'CC')
        self.assertIn('SOURCE_MEASUREMENT_OUTSIDE_OPERATING_ENVELOPE',r['issues'])
        self.assertFalse(r['usable_for_diagnostic_context'])
    def test_continuity_cannot_be_correlated_as_powered_voltage(self):
        with self.assertRaises(ValueError):self.pair(meter=replace(self.meter,function='CONT',unit='ohm'))
    def test_output_off_and_changed_applied_setpoint_do_not_describe_commanded_on_test(self):
        r=self.pair(supply=replace(self.supply,output_state='OFF',applied_voltage_V=5))
        self.assertIn('OUTPUT_NOT_REPORTED_ON',r['issues'])
        self.assertIn('APPLIED_SETPOINT_MISMATCH',r['issues'])
    def test_current_view_expires_after_skip_revision_stop_and_time(self):
        r=self.pair();kw=dict(now=10.2,test_id=self.context.test_id,plan_revision=2,control_revision=4,active=True)
        self.assertTrue(current_view(r,**kw)['current_evidence'])
        for changes in ({'plan_revision':3},{'control_revision':5},{'active':False},{'now':12},{'test_id':'another'}):
            v=current_view(r,**(kw|changes))
            self.assertFalse(v['current_evidence']);self.assertFalse(v['usable_for_diagnostic_context'])
    def test_no_numeric_boolean_or_nan_acceptance(self):
        for value in (True,float('nan'),float('inf')):
            with self.assertRaises(ValueError):self.pair(supply=replace(self.supply,current_A=value))
    def test_unpowered_demo_cannot_ingest_power_or_create_fake_journal(self):
        with tempfile.TemporaryDirectory() as folder:
            session=demo_session(Path(folder))
            with self.assertRaises(ValueError):session.record_power_pair(self.context,self.supply,self.meter)
            self.assertIsNone(session.state()['power_telemetry'])
            self.assertFalse(list(Path(folder).glob('*.power.jsonl')))

    def admitted_offline_session(self,folder):
        fixture=demo_session(Path(folder))
        step=fixture.steps[fixture.first]
        step=replace(step,plan=replace(step.plan,simulated=False),power_state='LOW_VOLTAGE_POWERED')
        session=Session([replace(step,within=None,outside=None)],fixture.photo,fixture.width,fixture.height,
                        FakeOfflineMeter(),fixture.records,clock=lambda:10.2)
        # A fake guard exercises software admission only. No qualified adapter is installed.
        session.control.independent_guard=lambda *_:True
        session.start()
        self.assertEqual(session.status,'MEASURING')
        context=replace(self.context,test_id=step.id,plan_revision=session.sequence.revision,
                        control_revision=session.control.revision)
        return session,context,replace(self.meter,target=step.plan.target)

    def test_adapter_ingestion_journals_distinct_values_without_advancing_sequence(self):
        with tempfile.TemporaryDirectory() as folder:
            session,context,meter=self.admitted_offline_session(folder)
            entry=session.record_power_pair(context,self.supply,meter)
            journal=session.records.with_name(session.records.stem+'.power.jsonl')
            self.assertEqual(json.loads(journal.read_text()),entry)
            self.assertEqual(entry['supply']['voltage_V'],11.8)
            self.assertEqual(entry['meter']['value'],11.7)
            self.assertTrue(session.state()['power_telemetry']['current_evidence'])
            self.assertEqual(session.sequence.results,{})
            self.assertEqual(session.status,'MEASURING')
            self.assertFalse(session.records.exists())
            session.stop()
            self.assertFalse(session.state()['power_telemetry']['usable_for_diagnostic_context'])

    def test_replayed_samples_and_wrong_target_do_not_append_or_replace_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            session,context,meter=self.admitted_offline_session(folder)
            entry=session.record_power_pair(context,self.supply,meter)
            for supply,next_meter in ((self.supply,meter),
                    (replace(self.supply,seq=2),meter),
                    (replace(self.supply,seq=2),replace(meter,seq=2,target='wrong-point'))):
                with self.assertRaises(ValueError):session.record_power_pair(context,supply,next_meter)
            self.assertEqual(session.power_telemetry,entry)
            journal=session.records.with_name(session.records.stem+'.power.jsonl')
            self.assertEqual(len(journal.read_text().splitlines()),1)
            session.record_power_pair(context,replace(self.supply,seq=2),replace(meter,seq=2))
            self.assertEqual(len(journal.read_text().splitlines()),2)

    def test_source_transition_identity_cannot_be_reused_for_changed_commands(self):
        with tempfile.TemporaryDirectory() as folder:
            session,context,meter=self.admitted_offline_session(folder)
            session.record_power_pair(context,self.supply,meter)
            for changed in (replace(context,requested_voltage_V=5),replace(context,commanded_at=10.01)):
                with self.assertRaises(ValueError):
                    session.record_power_pair(changed,replace(self.supply,seq=2),replace(meter,seq=2))


if __name__=='__main__':unittest.main()
