import unittest
from transports import (ScpiStreamTransport,TransportFault,read_holding_request,
                        parse_holding_response,crc16_modbus,ReadOnlyScpiMonitor,open_tcp,open_serial)


class FragmentedStream:
    def __init__(self,data=b"",fragment=1): self.data=bytearray(data); self.sent=[]; self.closed=False; self.fragment=fragment
    def recv(self,n):
        n=min(n,self.fragment); result=bytes(self.data[:n]); del self.data[:n]; return result
    def sendall(self,data): self.sent.append(data)
    def close(self): self.closed=True


class TransportTests(unittest.TestCase):
    def test_fragmented_ascii_and_binary_preserve_next_response(self):
        stream=FragmentedStream(b"MODEL,1\r\n#14\x00\x0a\xff\x23\nREADY\n")
        t=ScpiStreamTransport(stream)
        self.assertEqual(t.query("*IDN?"),"MODEL,1")
        self.assertEqual(t.query_binary("WAV:DATA?"),b"\x00\x0a\xff\x23")
        self.assertEqual(t.query("STAT?"),"READY")

    def test_injection_never_sent(self):
        s=FragmentedStream(); t=ScpiStreamTransport(s)
        for c in ("*IDN?\nOUTP ON","*IDN?;OUTP ON","X\x00",""):
            with self.assertRaises(ValueError): t.query(c)
        self.assertEqual(s.sent,[])

    def test_disconnect_and_malformed_frame_close_transport(self):
        for data in (b"#0",b"#2xx",b"#15abc",b"#11x!",b"NOBLOCK"):
            s=FragmentedStream(data); t=ScpiStreamTransport(s)
            with self.assertRaises(TransportFault): t.query_binary("WAV:DATA?")
            self.assertTrue(s.closed)
            with self.assertRaises(TransportFault): t.query("*IDN?")

    def test_frame_size_limits(self):
        s=FragmentedStream(b"#510000"); t=ScpiStreamTransport(s,max_block=100)
        with self.assertRaises(TransportFault): t.query_binary("WAV:DATA?")
        s=FragmentedStream(b"123456789\n"); t=ScpiStreamTransport(s,max_line=4)
        with self.assertRaises(TransportFault): t.query("*IDN?")

    def test_modbus_known_request_vector_and_corruption(self):
        self.assertEqual(read_holding_request(1,0,10).hex(),"01030000000ac5cd")
        raw=bytes.fromhex("010304000a0014"); frame=raw+crc16_modbus(raw)
        self.assertEqual(parse_holding_response(frame,1,2),(10,20))
        for altered in (frame[:-1]+b"\x00",frame[:-1],bytes([2])+frame[1:]):
            with self.assertRaises(TransportFault): parse_holding_response(altered,1,2)

    def test_modbus_wrong_count_exception_and_limits(self):
        raw=bytes.fromhex("018302")
        with self.assertRaises(TransportFault): parse_holding_response(raw+crc16_modbus(raw),1,2)
        for args in ((0,0,1),(1,0,126),(1,65535,2),(True,0,1)):
            with self.assertRaises(ValueError): read_holding_request(*args)

    def test_monitor_cannot_enable_output_and_rejects_nonfinite(self):
        s=FragmentedStream(b"SIGLENT,DEMO\n21\nnan\n")
        m=ReadOnlyScpiMonitor(ScpiStreamTransport(s),"SIGLENT")
        self.assertEqual(m.measure("voltage")["value"],21)
        with self.assertRaises(TransportFault): m.measure("current")
        with self.assertRaises(ValueError): m.measure("OUTP ON")
        self.assertFalse(any(b"OUTP" in c for c in s.sent))

    def test_unknown_identity_is_quarantined(self):
        s=FragmentedStream(b"UNKNOWN\n")
        with self.assertRaises(TransportFault): ReadOnlyScpiMonitor(ScpiStreamTransport(s),"SIGLENT")
        self.assertTrue(s.closed)

    def test_no_physical_link_without_commissioning(self):
        with self.assertRaises(PermissionError): open_tcp("127.0.0.1")
        with self.assertRaises(PermissionError): open_serial("COM1")


if __name__=="__main__": unittest.main(verbosity=2)
