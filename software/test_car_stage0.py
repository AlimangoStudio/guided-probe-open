"""Only synthetic ECU fixtures. No port, Bluetooth or vehicle is opened."""
import json,math,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from car_offline import FakeCarModule,FakeECU,CarOfflineTransport,READ_SERVICES,request_payload,parse_json
from car_isotp import CaptureAssembler,fixture_frames
from car_decode import decode_response,dtc_words,negative_response,supported_pids
from car_session import CarAdapter,CarSession,CarStep,replay_car_journal
from transports import TransportFault
from workstation import Rejected

WHY='Reading the synthetic engine speed compares reported rotation with the fixture operating state.'
EXPECTED_READ=frozenset((0x01,0x02,0x03,0x06,0x07,0x09,0x0A))


def setup(responses=None):
    now=[10.0]
    default={bytes([1,0]):bytes.fromhex('410008180000'),bytes([1,12]):bytes.fromhex('410C1AF8'),
             bytes([1,13]):bytes.fromhex('410D32'),bytes([9,0]):bytes.fromhex('490040000000'),bytes([9,2]):b'\x49\x02\x01TEST0000000000001'}
    module=FakeCarModule({'SIM_ENGINE':FakeECU(default if responses is None else responses)},clock=lambda:now[0])
    link=CarOfflineTransport(module);module.switch(True);module.observe_bus(500000,3,classical=True)
    lease=link.call('LEASE')['nonce'];link.call('TIER',tier=1)
    return now,module,link,lease


class CarPolicyTests(unittest.TestCase):
    def test_all_256_service_numbers_against_exact_read_allowlist(self):
        self.assertEqual(READ_SERVICES,EXPECTED_READ)
        for service in range(256):
            with self.subTest(service=service):
                args=(service,0 if service in (1,2,6,9) else None,0 if service==2 else None)
                if service in EXPECTED_READ:self.assertEqual(request_payload(*args)[0],service)
                else:
                    with self.assertRaises(PermissionError):request_payload(*args)

    def test_boolean_overlong_and_injected_request_fields_are_rejected(self):
        for args in ((True,None,None),(1,True,None),(1,256,None),(3,0,None),(1,0,0),(2,0,None)):
            with self.assertRaises((PermissionError,ValueError)):request_payload(*args)
        _,m,t,_=setup()
        with self.assertRaises(PermissionError):t.call('OBD',service=1,pid=12,freeze_frame=None,raw='04')
        self.assertEqual(m.tx_requests,0)

    def test_every_refused_service_is_stopped_before_fake_ecu_dispatch(self):
        _,m,t,_=setup()
        for service in set(range(256))-EXPECTED_READ:
            with self.assertRaises(PermissionError):t.call('OBD',service=service,pid=None,freeze_frame=None)
        self.assertEqual(m.tx_requests,0);self.assertEqual(len(m.events),249)

    def test_each_read_profile_service_dispatches_only_the_validated_fake_payload(self):
        for service in EXPECTED_READ:
            pid=0 if service in (1,2,6,9) else None;freeze=0 if service==2 else None
            payload=bytes([service]+([pid] if pid is not None else [])+([freeze] if freeze is not None else []))
            response=bytes([service+0x40]+([pid] if pid is not None else [])+([freeze] if freeze is not None else []))
            _,m,t,_=setup({payload:response})
            result=t.call('OBD',service=service,pid=pid,freeze_frame=freeze)
            self.assertEqual(result['responses'][0]['raw_hex'],response.hex());self.assertEqual(m.tx_requests,1)

    def test_boot_silent_bus_and_write_tier_stay_passive(self):
        m=FakeCarModule({'SIM_ENGINE':FakeECU({})});t=CarOfflineTransport(m)
        self.assertEqual(t.call('STAT')['tier'],0)
        m.switch(True);t.call('LEASE')
        with self.assertRaises(PermissionError):t.call('TIER',tier=1)
        with self.assertRaises(PermissionError):t.call('TIER',tier=2)
        self.assertEqual(m.tx_requests,0)

    def test_physical_switch_and_lost_link_revoke_read_tier(self):
        _,m,t,_=setup();m.switch(False)
        with self.assertRaises(PermissionError):t.call('OBD',service=1,pid=12,freeze_frame=None)
        self.assertEqual(m.tier,0);t.close();self.assertEqual(m.tier,0)
        with self.assertRaises(TransportFault):t.call('STAT')

    def test_expiry_and_replayed_heartbeats_never_restore_admission(self):
        now,m,t,nonce=setup();t.call('HEARTBEAT',nonce=nonce,sequence=1);deadline=m.deadline
        now[0]+=.2
        with self.assertRaises(PermissionError):t.call('HEARTBEAT',nonce=nonce,sequence=1)
        self.assertEqual(m.deadline,deadline);now[0]=deadline
        self.assertEqual(t.call('STAT')['tier'],0)
        with self.assertRaises(PermissionError):t.call('HEARTBEAT',nonce=nonce,sequence=2)

    def test_fd_errors_and_busoff_latch_and_never_auto_recover(self):
        for changes in ({'fd':True},{'errors':1},{'bus_off':True}):
            _,m,t,_=setup();m.observe_bus(500000,3,classical=True,**changes)
            self.assertEqual(t.call('STAT')['tier'],0)
            m.observe_bus(500000,3,classical=True);t.call('LEASE')
            with self.assertRaises(PermissionError):t.call('TIER',tier=1)
            m.switch(False);m.reset_fault_fixture();self.assertEqual(m.tier,0)

    def test_clock_rollback_nan_and_negative_values_revoke(self):
        for bad in (9,math.nan,math.inf,-1,True):
            now,m,t,_=setup();now[0]=bad
            with self.assertRaises(TransportFault):t.call('STAT')
            self.assertEqual(m.tier,0)

    def test_rate_and_one_pending_request_guards(self):
        now,m,t,_=setup();t.call('OBD',service=1,pid=12,freeze_frame=None)
        with self.assertRaises(PermissionError):t.call('OBD',service=1,pid=12,freeze_frame=None)
        now[0]+=.11;m.busy=True
        with self.assertRaises(PermissionError):t.call('OBD',service=1,pid=12,freeze_frame=None)
        self.assertEqual(m.tx_requests,1)

    def test_passive_capture_sends_no_request(self):
        _,m,t,_=setup();t.call('TIER',tier=0);self.assertTrue(t.call('LIST',enabled=True)['capture'])
        self.assertEqual(m.tx_requests,0)


class CarFramingTests(unittest.TestCase):
    def test_json_rejects_oversize_duplicate_fields_nonfinite_and_truncation(self):
        for data in (b'x'*4097,b'{"x":1,"x":2}',b'{"x":NaN}',b'{',b'[]',b'\xff'):
            with self.assertRaises(ValueError):parse_json(data)

    def test_epoch_and_sequence_replays_do_not_reach_dispatch(self):
        _,m,t,_=setup()
        raw=json.dumps(dict(epoch=t.epoch,seq=t.sequence,command='STAT',args={})).encode()
        with self.assertRaises(ValueError):m.handle(raw)
        m.disconnect();m.connect()
        with self.assertRaises(PermissionError):m.handle(raw)
        self.assertEqual(m.tx_requests,0)

    def test_response_wrong_epoch_or_sequence_closes_transport(self):
        for result in ({'epoch':'wrong','seq':3,'result':{}},{'epoch':None,'seq':True,'result':{}}):
            _,m,t,_=setup()
            with patch.object(m,'handle',return_value=json.dumps(result).encode()):
                with self.assertRaises(TransportFault):t.call('STAT')
            self.assertTrue(t.closed);self.assertEqual(m.tier,0)

    def test_physical_backends_are_unavailable(self):
        with self.assertRaises(PermissionError):CarOfflineTransport(object())
        with self.assertRaises(PermissionError):CarAdapter(object())

    def test_old_link_close_cannot_disconnect_a_new_connection_epoch(self):
        _,m,old,_=setup();new=CarOfflineTransport(m);old.close()
        self.assertTrue(m.link);self.assertEqual(new.call('STAT')['tier'],0)

    def test_single_and_multiframe_roundtrip_including_sequence_wrap(self):
        for size in (1,7,8,20,140,512):
            payload=bytes(i%256 for i in range(size));a=CaptureAssembler();result=None
            for i,frame in enumerate(fixture_frames(payload)):result=a.feed('SIM_ENGINE',frame,i*.001)
            self.assertEqual(result,payload);self.assertFalse(a.pending)

    def test_two_ecu_responses_do_not_mix(self):
        a=CaptureAssembler();x=fixture_frames(b'a'*20);y=fixture_frames(b'b'*20)
        a.feed('SIM_A',x[0],0);a.feed('SIM_B',y[0],0)
        self.assertIsNone(a.feed('SIM_A',x[1],.001));self.assertIsNone(a.feed('SIM_B',y[1],.001))
        self.assertEqual(a.feed('SIM_A',x[2],.002),b'a'*20)
        self.assertEqual(a.feed('SIM_B',y[2],.002),b'b'*20)

    def test_corruption_timeout_and_out_of_order_clear_partial_data(self):
        for frame,when in ((b'\x22'+b'a'*7,.01),(b'\x21a',.01),(b'\x21'+b'a'*7,.1),(b'\x30\x00',.01)):
            a=CaptureAssembler();a.feed('SIM_A',fixture_frames(b'a'*20)[0],0)
            with self.assertRaises(ValueError):a.feed('SIM_A',frame,when)
            self.assertFalse(a.pending)

    def test_oversize_frames_sources_and_fd_are_bounded(self):
        a=CaptureAssembler(max_sources=1)
        for data in (b'\x00\x00',b'\x08'+bytes(7),b'\x12\x01'+bytes(6),bytes(64)):
            with self.assertRaises(ValueError):a.feed('SIM_A',data,0)
        a.feed('SIM_A',fixture_frames(b'a'*20)[0],0)
        with self.assertRaises(ValueError):a.feed('SIM_B',fixture_frames(b'b'*20)[0],0)
        self.assertEqual(len(a.pending),1)

    def test_no_or_wrong_service_reply_disarms_without_an_observation(self):
        for response in ({},{b'\x01\x0c':b'\x41\x0d\x01'}):
            _,m,t,_=setup(response)
            with self.assertRaises(TransportFault):t.call('OBD',service=1,pid=12,freeze_frame=None)
            self.assertEqual(m.tier,0)


class CarObservationTests(unittest.TestCase):
    def test_supported_pids_are_discovered_before_data_and_keep_raw_provenance(self):
        now,m,t,_=setup();a=CarAdapter(t)
        with self.assertRaises(PermissionError):a.query(1,12)
        a.query(1,0);now[0]+=.11;row=a.query(1,12)[0]
        self.assertEqual(row['value'],1726);self.assertEqual(row['raw_hex'],'410c1af8')
        self.assertEqual(row['verification'],'SIMULATED');self.assertIsNone(row['diagnosis'])
        with self.assertRaises(PermissionError):a.query(1,255)
        self.assertEqual(a.battery_voltage()['source'],'SIMULATED_PLUG_ADC')

    def test_numeric_lengths_mismatched_pid_and_unknown_pid_are_not_invented(self):
        for args in ((1,12,b'\x41\x0c\x01'),(1,12,b'\x41\x0d\x01'),(1,12,b'\x7f\x01\x11')):
            with self.assertRaises(ValueError):decode_response(*args)
        self.assertIsNone(decode_response(1,255,b'\x41\xff\x01')['value'])
        self.assertEqual(decode_response(1,5,b'\x41\x05\x64')['value'],60)
        self.assertEqual(decode_response(1,13,b'\x41\x0d\x32')['value'],50)
        self.assertEqual(supported_pids(0,bytes.fromhex('08180000')),[5,12,13])

    def test_dtc_words_are_observations_not_part_diagnoses(self):
        self.assertEqual(dtc_words(bytes.fromhex('0133c1230000')),['P0133','U0123'])
        self.assertEqual(decode_response(3,None,bytes.fromhex('43013300000000'))['kind'],'RAW_UNDECODED')
        with self.assertRaises(ValueError):dtc_words(b'\x01')

    def test_refreshing_supported_pids_removes_stale_capabilities(self):
        now,m,t,_=setup();a=CarAdapter(t);a.query(1,0)
        m.ecus['SIM_ENGINE'].responses[b'\x01\x00']=bytes.fromhex('410000000000')
        now[0]+=.11;a.query(1,0);now[0]+=.11
        with self.assertRaises(PermissionError):a.query(1,12)

    def test_invalid_identifier_consent_is_rejected_before_any_request(self):
        _,m,t,_=setup();session=CarSession([CarStep('vin','Vehicle information',WHY,9,2)],CarAdapter(t))
        with self.assertRaises(Rejected):session.proceed(save_vehicle_identifiers='false')
        self.assertEqual(m.tx_requests,0)

    def test_shared_sequence_skip_retest_and_previous_do_not_make_passes(self):
        now,m,t,_=setup();a=CarAdapter(t)
        steps=[CarStep('support','Supported PIDs',WHY,1,0,within='rpm',outside='rpm'),
               CarStep('rpm','Engine speed',WHY,1,12,requires=('support',))]
        session=CarSession(steps,a);entry=session.proceed()
        self.assertEqual(entry['interpretation'],'OBSERVED');self.assertIsNone(entry['diagnosis'])
        session.action('SKIP','rpm');self.assertNotIn('rpm',session.sequence.results)
        with self.assertRaises(Rejected):session.proceed('rpm')
        session.action('RETEST','rpm');now[0]+=.11;session.proceed('rpm')
        session.action('PREVIOUS','support')
        self.assertFalse(session.sequence.results);self.assertTrue(all(not r['current_evidence'] for r in session.history))

    def test_missing_why_and_manual_override_require_explicit_purpose(self):
        now,m,t,_=setup();a=CarAdapter(t)
        with self.assertRaises(Rejected):CarSession([CarStep('x','Test','',1,0)],a)
        session=CarSession([CarStep('support','Support',WHY,1,0)],a)
        with self.assertRaises(Rejected):session.manual_read(1,0,WHY)
        session.action('MANUAL_OVERRIDE','support');entry=session.manual_read(1,0,WHY)
        self.assertEqual(entry['operating_mode'],'MANUAL');self.assertEqual(entry['interpretation'],'OBSERVED')

    def test_vehicle_identifiers_are_not_persisted_without_explicit_consent(self):
        for consent in (False,True):
            with tempfile.TemporaryDirectory() as folder:
                now,m,t,_=setup();a=CarAdapter(t);a.query(9,0);now[0]+=.11
                session=CarSession([CarStep('vin','Vehicle information',WHY,9,2)],a,Path(folder)/'car.jsonl')
                entry=session.proceed(save_vehicle_identifiers=consent);text=session.journal.read_text()
                self.assertEqual('TEST0000000000001' in text,consent)
                self.assertEqual(b'TEST0000000000001'.hex() in text,consent)
                self.assertEqual(entry['responses'][0]['value'] is not None,consent)
                self.assertNotIn('TEST0000000000001',str(m.events))

    def test_journal_replay_retains_skip_and_retest_invalidation(self):
        with tempfile.TemporaryDirectory() as folder:
            _,m,t,_=setup();path=Path(folder)/'car.jsonl'
            s=CarSession([CarStep('support','Support',WHY,1,0)],CarAdapter(t),path)
            s.proceed();s.action('RETEST','support')
            replay=replay_car_journal(path)
            self.assertEqual(len(replay),1);self.assertFalse(replay[0]['current_evidence'])
            self.assertFalse(s.sequence.results)
            path.write_text('{"step":"bad"}')
            with self.assertRaises(ValueError):replay_car_journal(path)


SUPPORT=bytes.fromhex('410008180000')
VIN_REPLY=b'\x49\x02\x01TEST0000000000001'


def two_ecus(first,second,**options):
    now=[10.0]
    module=FakeCarModule({'SIM_ENGINE':FakeECU(first),'SIM_TRANS':FakeECU(second)},clock=lambda:now[0],**options)
    link=CarOfflineTransport(module);module.switch(True);module.observe_bus(500000,3,classical=True)
    link.call('LEASE');link.call('TIER',tier=1)
    return now,module,link


class CarNegativeReplyTests(unittest.TestCase):
    """GP-CAR-006: a refusal from the ECU is an answer, not a link fault."""
    def test_correlated_negative_reply_is_an_observation_and_keeps_the_read_tier(self):
        now,m,t,_=setup({b'\x01\x00':SUPPORT,b'\x01\x0c':b'\x7f\x01\x12'});a=CarAdapter(t)
        a.query(1,0);now[0]+=.11;row=a.query(1,12)[0]
        self.assertEqual(row['kind'],'NEGATIVE_RESPONSE');self.assertEqual(row['nrc'],0x12)
        self.assertEqual(row['raw_hex'],'7f0112');self.assertIsNone(row['value']);self.assertIsNone(row['diagnosis'])
        self.assertEqual(row['source'],'SIM_ENGINE');self.assertEqual(m.tier,1);self.assertFalse(t.closed)
        now[0]+=.11;self.assertEqual(a.query(1,0)[0]['kind'],'SUPPORTED_PIDS')

    def test_uncorrelated_or_malformed_negative_reply_still_disarms(self):
        for reply in (b'\x7f\x03\x12',b'\x7f\x01',b'\x7f\x01\x12\x00',b'\x7f'):
            with self.subTest(reply=reply.hex()):
                _,m,t,_=setup({b'\x01\x0c':reply})
                with self.assertRaises(TransportFault):t.call('OBD',service=1,pid=12,freeze_frame=None)
                self.assertEqual(m.tier,0)

    def test_response_pending_then_final_reply_yields_only_the_final_observation(self):
        now,m,t,_=setup({b'\x01\x00':SUPPORT,b'\x01\x0c':(b'\x7f\x01\x78',b'\x7f\x01\x78',bytes.fromhex('410C1AF8'))})
        a=CarAdapter(t);a.query(1,0);now[0]+=.11;rows=a.query(1,12)
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['value'],1726)
        self.assertEqual(rows[0]['response_pending_seen'],2);self.assertEqual(m.tier,1)

    def test_response_pending_without_a_final_reply_is_incomplete_and_disarms(self):
        for replies in ((b'\x7f\x01\x78',),(b'\x7f\x01\x78',)*4+(bytes.fromhex('410C1AF8'),)):
            with self.subTest(count=len(replies)):
                _,m,t,_=setup({b'\x01\x0c':replies})
                with self.assertRaises(TransportFault):t.call('OBD',service=1,pid=12,freeze_frame=None)
                self.assertEqual(m.tier,0)

    def test_reply_after_a_final_answer_from_the_same_source_disarms(self):
        _,m,t,_=setup({b'\x01\x0c':(bytes.fromhex('410C1AF8'),bytes.fromhex('410C1AF8'))})
        with self.assertRaises(TransportFault):t.call('OBD',service=1,pid=12,freeze_frame=None)
        self.assertEqual(m.tier,0)

    def test_invalid_reply_sequence_fixtures_are_rejected(self):
        for bad in ((),[bytes.fromhex('410C1AF8')],(b'\x7f\x01\x78','410C'),(b'\x41',)*6):
            _,m,t,_=setup({b'\x01\x0c':bad})
            with self.assertRaises(TransportFault):t.call('OBD',service=1,pid=12,freeze_frame=None)
            self.assertEqual(m.tier,0)

    def test_one_ecu_answers_and_another_refuses_both_rows_are_kept(self):
        now,m,t=two_ecus({b'\x01\x00':SUPPORT,b'\x01\x0c':bytes.fromhex('410C1AF8')},
                         {b'\x01\x00':SUPPORT,b'\x01\x0c':b'\x7f\x01\x22'})
        a=CarAdapter(t);a.query(1,0);now[0]+=.11;rows=a.query(1,12)
        self.assertEqual([(r['source'],r['kind']) for r in rows],
            [('SIM_ENGINE','NUMERIC_OBSERVATION'),('SIM_TRANS','NEGATIVE_RESPONSE')])
        self.assertEqual(rows[1]['nrc'],0x22);self.assertEqual(m.tier,1);self.assertFalse(t.closed)

    def test_refusal_from_an_ecu_that_never_advertised_the_pid_does_not_close_the_link(self):
        now,m,t=two_ecus({b'\x01\x00':SUPPORT,b'\x01\x0c':bytes.fromhex('410C1AF8')},
                         {b'\x01\x00':bytes.fromhex('410000000000'),b'\x01\x0c':b'\x7f\x01\x12'})
        a=CarAdapter(t);a.query(1,0);now[0]+=.11;rows=a.query(1,12)
        self.assertEqual(rows[1]['kind'],'NEGATIVE_RESPONSE');self.assertFalse(t.closed);self.assertEqual(m.tier,1)

    def test_refused_support_refresh_revokes_that_ecus_cached_support(self):
        now,m,t,_=setup();a=CarAdapter(t);a.query(1,0)
        m.ecus['SIM_ENGINE'].responses[b'\x01\x00']=b'\x7f\x01\x11'
        now[0]+=.11;self.assertEqual(a.query(1,0)[0]['kind'],'NEGATIVE_RESPONSE');now[0]+=.11
        with self.assertRaises(PermissionError):a.query(1,12)
        self.assertEqual(m.tx_requests,2)

    def test_session_records_a_refusal_as_observed_never_as_a_result_or_diagnosis(self):
        with tempfile.TemporaryDirectory() as folder:
            now,m,t,_=setup({b'\x01\x00':SUPPORT,b'\x01\x0c':b'\x7f\x01\x12'});path=Path(folder)/'car.jsonl'
            steps=[CarStep('support','Supported PIDs',WHY,1,0,within='rpm',outside='rpm'),
                   CarStep('rpm','Engine speed',WHY,1,12,requires=('support',))]
            s=CarSession(steps,CarAdapter(t),path);s.proceed();now[0]+=.11;entry=s.proceed()
            self.assertEqual(entry['interpretation'],'OBSERVED');self.assertIsNone(entry['diagnosis'])
            self.assertEqual(entry['responses'][0]['kind'],'NEGATIVE_RESPONSE')
            replay=replay_car_journal(path);self.assertEqual(replay[1]['responses'][0]['nrc'],0x12)

    def test_negative_decoder_accepts_only_the_exact_three_byte_form(self):
        self.assertEqual(negative_response(1,b'\x7f\x01\x31')['nrc'],0x31)
        for payload in (b'\x41\x0c\x00',b'\x7f\x02\x31',b'\x7f\x01',b'\x7f\x01\x31\x00',b''):
            self.assertIsNone(negative_response(1,payload))


class CarSupportGateTests(unittest.TestCase):
    """GP-CAR-007: every PID-carrying request needs support the car itself reported."""
    def test_later_support_block_is_refused_until_the_previous_block_advertises_it(self):
        now,m,t,_=setup();a=CarAdapter(t)
        with self.assertRaises(PermissionError):a.query(1,0x20)
        a.query(1,0);now[0]+=.11
        for pid in (0x20,0x40,0xE0):
            with self.assertRaises(PermissionError):a.query(1,pid)
        self.assertEqual(m.tx_requests,1)

    def test_advertised_later_block_is_read_and_extends_support(self):
        now,m,t,_=setup({b'\x01\x00':bytes.fromhex('410008180001'),b'\x01\x20':bytes.fromhex('412080000000'),
                         b'\x01\x21':bytes.fromhex('41210000')});a=CarAdapter(t)
        a.query(1,0);now[0]+=.11;self.assertEqual(a.query(1,0x20)[0]['value'],[0x21])
        now[0]+=.11;self.assertEqual(a.query(1,0x21)[0]['raw_hex'],'41210000')
        now[0]+=.11
        with self.assertRaises(PermissionError):a.query(1,0x40)

    def test_vehicle_information_and_monitor_requests_need_their_own_support_reply(self):
        for service,pid,support,data in ((9,2,'490040000000',VIN_REPLY),
                                         (6,1,'460080000000',bytes.fromhex('4601010a0e0000ffff0000'))):
            with self.subTest(service=service):
                now,m,t,_=setup({b'\x01\x00':SUPPORT,bytes([service,0]):bytes.fromhex(support),bytes([service,pid]):data})
                a=CarAdapter(t);a.query(1,0);now[0]+=.11
                with self.assertRaises(PermissionError):a.query(service,pid)
                self.assertEqual(m.tx_requests,1)
                self.assertEqual(a.query(service,0)[0]['kind'],'SUPPORTED_PIDS');now[0]+=.11
                self.assertEqual(a.query(service,pid)[0]['raw_hex'],data.hex());now[0]+=.11
                with self.assertRaises(PermissionError):a.query(service,5)

    def test_freeze_frame_support_is_per_frame_and_the_frame_number_is_correlated(self):
        now,m,t,_=setup({b'\x02\x00\x00':bytes.fromhex('42000000100000'),b'\x02\x0c\x00':bytes.fromhex('420C001AF8'),
                         b'\x02\x00\x01':bytes.fromhex('42000100100000'),b'\x02\x0c\x01':bytes.fromhex('420C001AF8')})
        a=CarAdapter(t)
        with self.assertRaises(PermissionError):a.query(2,12,0)
        self.assertEqual(a.query(2,0,0)[0]['value'],[12]);now[0]+=.11
        self.assertEqual(a.query(2,12,0)[0]['raw_hex'],'420c001af8');now[0]+=.11
        with self.assertRaises(PermissionError):a.query(2,12,1)
        a.query(2,0,1);now[0]+=.11
        with self.assertRaises(TransportFault):a.query(2,12,1)
        self.assertEqual(m.tier,0)

    def test_positive_reply_from_an_ecu_that_did_not_advertise_closes_the_link(self):
        now,m,t=two_ecus({b'\x09\x00':bytes.fromhex('490040000000'),b'\x09\x02':VIN_REPLY},
                         {b'\x09\x00':bytes.fromhex('490000000000'),b'\x09\x02':b'\x49\x02\x01TEST0000000000002'})
        a=CarAdapter(t);a.query(9,0);now[0]+=.11
        with self.assertRaises(Rejected):a.query(9,2)
        self.assertTrue(t.closed)

    def test_malformed_support_reply_grants_nothing(self):
        now,m,t,_=setup({b'\x09\x00':bytes.fromhex('4900400000'),b'\x09\x02':VIN_REPLY});a=CarAdapter(t)
        with self.assertRaises(ValueError):a.query(9,0)
        now[0]+=.11
        with self.assertRaises(PermissionError):a.query(9,2)

    def test_malformed_support_refresh_revokes_the_earlier_support(self):
        now,m,t,_=setup();a=CarAdapter(t);a.query(1,0)
        m.ecus['SIM_ENGINE'].responses[b'\x01\x00']=bytes.fromhex('4100081800')
        now[0]+=.11
        with self.assertRaises(ValueError):a.query(1,0)
        now[0]+=.11
        with self.assertRaises(PermissionError):a.query(1,12)


class CarFlowControlTests(unittest.TestCase):
    """GP-CAR-008: a long reply continues only after one flow control to its responder."""
    def test_long_reply_completes_with_exactly_one_flow_control_to_its_responder(self):
        _,m,t,_=setup();result=t.call('OBD',service=9,pid=2,freeze_frame=None)
        self.assertEqual(result['responses'][0]['raw_hex'],VIN_REPLY.hex())
        self.assertEqual(m.tx_flow_controls,1);self.assertEqual(m.tx_requests,1)
        sent=[e for e in m.events if e['status']=='SIMULATED_FLOW_CONTROL_SENT']
        self.assertEqual([e['source'] for e in sent],['SIM_ENGINE']);self.assertEqual(t.call('STAT')['tx_flow_controls'],1)

    def test_without_flow_control_a_long_reply_never_completes(self):
        now=[10.0];m=FakeCarModule({'SIM_ENGINE':FakeECU({b'\x09\x02':VIN_REPLY,b'\x01\x0c':bytes.fromhex('410C1AF8')})},
                                   clock=lambda:now[0],flow_control=False)
        t=CarOfflineTransport(m);m.switch(True);m.observe_bus(500000,3,classical=True);t.call('LEASE');t.call('TIER',tier=1)
        self.assertEqual(t.call('OBD',service=1,pid=12,freeze_frame=None)['responses'][0]['raw_hex'],'410c1af8');now[0]+=.11
        with self.assertRaises(TransportFault):t.call('OBD',service=9,pid=2,freeze_frame=None)
        self.assertEqual(m.tx_flow_controls,0);self.assertEqual(m.tier,0);self.assertFalse(m.assembler.pending)

    def test_short_replies_refusals_and_refused_requests_send_no_flow_control(self):
        now,m,t,_=setup({b'\x01\x0c':bytes.fromhex('410C1AF8'),b'\x01\x0d':b'\x7f\x01\x12',b'\x09\x02':VIN_REPLY})
        t.call('OBD',service=1,pid=12,freeze_frame=None);now[0]+=.11;t.call('OBD',service=1,pid=13,freeze_frame=None)
        t.call('TIER',tier=0);now[0]+=.11
        with self.assertRaises(PermissionError):t.call('OBD',service=9,pid=2,freeze_frame=None)
        self.assertEqual(m.tx_flow_controls,0)

    def test_each_long_responder_gets_its_own_single_flow_control(self):
        now,m,t=two_ecus({b'\x09\x02':VIN_REPLY},{b'\x09\x02':b'\x49\x02\x01TEST0000000000002'})
        self.assertEqual(len(t.call('OBD',service=9,pid=2,freeze_frame=None)['responses']),2)
        sent=[e['source'] for e in m.events if e['status']=='SIMULATED_FLOW_CONTROL_SENT']
        self.assertEqual(sent,['SIM_ENGINE','SIM_TRANS']);self.assertEqual(m.tx_flow_controls,2)

    def test_flow_control_setting_must_be_an_explicit_boolean(self):
        with self.assertRaises(ValueError):FakeCarModule({'SIM_ENGINE':FakeECU({})},flow_control=1)


class CarReviewRegressions(unittest.TestCase):
    def test_disabled_flow_control_cannot_be_masked_by_another_ecu_after_timeout(self):
        now,m,t=two_ecus({b'\x09\x02':VIN_REPLY},{b'\x09\x02':b'\x7f\x09\x12'})
        m.flow_control=False
        def advancing_clock():
            now[0]+=.11
            return now[0]
        m.clock=advancing_clock
        with self.assertRaises(TransportFault):t.call('OBD',service=9,pid=2,freeze_frame=None)
        self.assertEqual(m.tier,0);self.assertEqual(m.tx_flow_controls,0)
        self.assertFalse(m.busy);self.assertFalse(m.assembler.pending)

    def test_later_support_refresh_revokes_descendant_blocks(self):
        now,m,t,_=setup({b'\x01\x00':bytes.fromhex('410000000001'),
            b'\x01\x20':bytes.fromhex('412000000001'),b'\x01\x40':bytes.fromhex('414080000000'),
            b'\x01\x41':bytes.fromhex('414100')})
        a=CarAdapter(t)
        for pid in (0,0x20,0x40):a.query(1,pid);now[0]+=.11
        t.call('HEARTBEAT',nonce=m.nonce,sequence=1)
        m.ecus['SIM_ENGINE'].responses[b'\x01\x20']=bytes.fromhex('412000000000')
        a.query(1,0x20);now[0]+=.11
        count=m.tx_requests
        with self.assertRaises(PermissionError):a.query(1,0x41)
        self.assertEqual(m.tx_requests,count)

    def test_silent_responder_cannot_retain_support_after_a_refresh(self):
        now,m,t=two_ecus({b'\x01\x00':bytes.fromhex('410000100000')},
                         {b'\x01\x00':bytes.fromhex('410000100000')})
        a=CarAdapter(t);a.query(1,0);now[0]+=.11
        m.ecus['SIM_ENGINE'].responses.clear()
        m.ecus['SIM_TRANS'].responses[b'\x01\x00']=bytes.fromhex('410000000000')
        a.query(1,0);now[0]+=.11
        count=m.tx_requests
        with self.assertRaises(PermissionError):a.query(1,12)
        self.assertEqual(m.tx_requests,count)

    def test_pending_reply_cannot_extend_the_lease(self):
        now,m,t,_=setup({b'\x01\x0c':(b'\x7f\x01\x78',bytes.fromhex('410C1AF8'))})
        deadline=m.deadline
        times=iter((10.1,10.2,deadline))
        m.clock=lambda:next(times)
        with self.assertRaises(PermissionError):t.call('OBD',service=1,pid=12,freeze_frame=None)
        self.assertEqual(m.tier,0);self.assertIsNone(m.deadline);self.assertFalse(m.busy)

    def test_pending_final_reply_before_lease_expiry_is_observed_without_renewal(self):
        now,m,t,_=setup({b'\x01\x0c':(b'\x7f\x01\x78',bytes.fromhex('410C1AF8'))})
        deadline=m.deadline;times=iter((10.1,10.2,10.4));m.clock=lambda:next(times)
        reply=t.call('OBD',service=1,pid=12,freeze_frame=None)
        self.assertEqual(reply['responses'][0]['response_pending_seen'],1)
        self.assertEqual(m.deadline,deadline);self.assertEqual(m.tier,1)


if __name__=='__main__':unittest.main()
