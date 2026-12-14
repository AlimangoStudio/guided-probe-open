import unittest
from instrument_services import AutomaticMonitor,DeviceProfile,source_setpoints,load_setpoint,generator_setpoints,decode_affine_waveform

class Fake:
    def __init__(self):self.closed=False
    def query(self,cmd):return 'FIXTURE,DMM,ABC,1' if cmd=='*IDN?' else '1.25'
    def close(self):self.closed=True

class ServicesTests(unittest.TestCase):
    def test_discovery_does_not_open_unknown_or_uncommissioned_devices(self):
        calls=[];m=AutomaticMonitor([DeviceProfile('A',1,2,'FIXTURE')],lambda p:calls.append(p))
        m.reconcile([{'port':'COM1','vid':1,'pid':2,'serial':'A'}]);self.assertEqual(calls,[])
    def test_exact_commissioned_device_auto_connects_and_disconnect_closes(self):
        transport=Fake();calls=[]
        m=AutomaticMonitor([DeviceProfile('A',1,2,'FIXTURE',True)],lambda p:(calls.append(p) or transport))
        inventory=[{'port':'COM1','vid':1,'pid':2,'serial':'A'}]
        m.reconcile(inventory);m.reconcile(inventory);self.assertEqual(calls,['COM1'])
        self.assertEqual(m.measure('COM1','voltage')['contact'],'UNKNOWN')
        m.reconcile([]);self.assertTrue(transport.closed)
    def test_source_load_caps_and_generator_open_spec_gate(self):
        self.assertEqual(source_setpoints(30,5),('VOLT 30','CURR 5'))
        for values in ((30.1,5),(30,5.1),(float('nan'),1)):
            with self.assertRaises(ValueError):source_setpoints(*values)
        self.assertEqual(load_setpoint(5,20,current_capacity_A=5),'CURR 5')
        self.assertEqual(load_setpoint(10,10,current_capacity_A=10),'CURR 10')
        with self.assertRaises(PermissionError):load_setpoint(1,1)
        with self.assertRaises(ValueError):load_setpoint(5,30,current_capacity_A=5)
        with self.assertRaises(PermissionError):generator_setpoints()
    def test_waveform_scaling_does_not_imply_bandwidth(self):
        r=decode_affine_waveform(bytes([0,128,255]),sample_interval=1e-8,x_origin=-1e-8,y_increment=.1,y_offset_codes=128,y_origin=1)
        self.assertAlmostEqual(r['voltage_V'][1],1);self.assertAlmostEqual(r['time_s'][2],1e-8)
        self.assertFalse(r['physical_bandwidth_qualified'])

if __name__=='__main__':unittest.main()
