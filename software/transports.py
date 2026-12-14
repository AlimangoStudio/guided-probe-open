"""Bounded SCPI transports and read-only Modbus RTU framing.

No network scan or physical connection occurs at import. No source/load enable
command is implemented by the read-only monitor. Commissioned links still need
independent physical isolation and hardware protection.
"""
import math
import socket
import threading
import time


class TransportFault(IOError):
    pass


def validate_command(command):
    if not isinstance(command,str) or not command or len(command)>192:
        raise ValueError("Invalid command length")
    if any(ord(c)<32 or ord(c)>126 for c in command) or ";" in command:
        raise ValueError("Command chaining/control characters forbidden")
    return command.encode("ascii")+b"\n"


class ScpiStreamTransport:
    def __init__(self,stream,*,max_line=4096,max_block=16_000_000):
        self.stream=stream; self.max_line=max_line; self.max_block=max_block
        self.buffer=bytearray(); self.lock=threading.Lock(); self.closed=False

    def close(self):
        if not self.closed:
            self.closed=True
            self.stream.close()
        self.buffer.clear()

    def _read(self,count):
        while len(self.buffer)<count:
            chunk=self.stream.recv(max(1,min(4096,count-len(self.buffer))))
            if not chunk: raise TransportFault("Disconnected before complete frame")
            self.buffer.extend(chunk)
        result=bytes(self.buffer[:count]); del self.buffer[:count]
        return result

    def _send(self,command):
        if self.closed: raise TransportFault("Transport closed; reconnect requires explicit admission")
        self.stream.sendall(validate_command(command))

    def _line(self):
        result=bytearray()
        for _ in range(self.max_line+1):
            char=self._read(1)
            if char==b"\n":
                raw=bytes(result).removesuffix(b"\r")
                if not raw or any(x<32 or x>126 for x in raw): raise TransportFault("Invalid ASCII line")
                return raw.decode("ascii")
            result.extend(char)
        raise TransportFault("Line exceeds configured limit")

    def write(self,command):
        # Validation errors do not touch the stream. Communication failures close it.
        validate_command(command)
        with self.lock:
            try: self._send(command)
            except (OSError,ValueError): self.close(); raise

    def query(self,command):
        validate_command(command)
        if not command.rstrip().endswith("?"): raise ValueError("Query must end with ?")
        with self.lock:
            try:
                self._send(command)
                return self._line()
            except (OSError,ValueError) as exc:
                self.close(); raise TransportFault(str(exc)) from exc

    def query_binary(self,command):
        validate_command(command)
        if not command.rstrip().endswith("?"): raise ValueError("Query must end with ?")
        with self.lock:
            try:
                self._send(command)
                if self._read(1)!=b"#": raise TransportFault("Expected definite binary block")
                n=self._read(1)
                if n not in [bytes([x]) for x in range(ord("1"),ord("9")+1)]:
                    raise TransportFault("Indefinite or malformed block unsupported")
                digits=self._read(int(n))
                if not digits.isdigit(): raise TransportFault("Invalid block length")
                size=int(digits)
                if size>self.max_block: raise TransportFault("Binary block exceeds configured limit")
                payload=self._read(size)
                terminator=self._read(1)
                if terminator==b"\r": terminator=self._read(1)
                if terminator!=b"\n": raise TransportFault("Missing block terminator")
                return payload
            except (OSError,ValueError) as exc:
                self.close(); raise TransportFault(str(exc)) from exc


class DeadlineSocket:
    """One absolute deadline per SCPI transaction, not a fresh timeout per byte."""
    def __init__(self,sock,timeout): self.sock=sock; self.timeout=timeout; self.deadline=None
    def _remaining(self):
        remaining=self.deadline-time.monotonic()
        if remaining<=0: raise TimeoutError("SCPI transaction deadline expired")
        self.sock.settimeout(remaining)
    def sendall(self,data):
        self.deadline=time.monotonic()+self.timeout
        self._remaining(); self.sock.sendall(data)
    def recv(self,count): self._remaining(); return self.sock.recv(count)
    def close(self): self.sock.close()


def open_tcp(host,port=5025,*,commissioned_link=False,timeout=2):
    if not commissioned_link: raise PermissionError("Physical link/grounding not commissioned")
    if not math.isfinite(timeout) or timeout<=0 or not isinstance(port,int) or not 1<=port<=65535:
        raise ValueError("Invalid endpoint/timeout")
    sock=socket.create_connection((host,port),timeout=timeout)
    return ScpiStreamTransport(DeadlineSocket(sock,timeout))


class SerialStream:
    def __init__(self,serial_port,timeout=2): self.port=serial_port; self.timeout=timeout; self.deadline=None
    def sendall(self,data):
        self.deadline=time.monotonic()+self.timeout
        if self.port.write(data)!=len(data): raise TransportFault("Partial serial write")
        self.port.flush()
    def recv(self,count):
        remaining=self.deadline-time.monotonic()
        if remaining<=0: raise TimeoutError("SCPI serial transaction deadline expired")
        self.port.timeout=remaining
        return self.port.read(count)
    def close(self): self.port.close()


def open_serial(port,*,commissioned_link=False,baudrate=115200,timeout=2):
    if not commissioned_link: raise PermissionError("Fixed USB isolation not commissioned")
    if not math.isfinite(timeout) or timeout<=0: raise ValueError("Invalid timeout")
    try: import serial
    except ImportError as exc: raise RuntimeError("Optional pyserial dependency is required for physical serial links") from exc
    return ScpiStreamTransport(SerialStream(serial.Serial(port,baudrate=baudrate,timeout=timeout,write_timeout=timeout),timeout))


def crc16_modbus(data):
    crc=0xffff
    for byte in data:
        crc^=byte
        for _ in range(8): crc=(crc>>1)^0xa001 if crc&1 else crc>>1
    return crc.to_bytes(2,"little")


def read_holding_request(address,start,count):
    if any(isinstance(x,bool) or not isinstance(x,int) for x in (address,start,count)):
        raise ValueError("Integer Modbus parameters required")
    if not 1<=address<=247 or not 0<=start<=65535 or not 1<=count<=125 or start+count>65536:
        raise ValueError("Invalid Modbus read range")
    frame=bytes((address,3))+start.to_bytes(2,"big")+count.to_bytes(2,"big")
    return frame+crc16_modbus(frame)


def parse_holding_response(frame,address,count):
    if len(frame)<5 or crc16_modbus(frame[:-2])!=frame[-2:]: raise TransportFault("Bad Modbus frame CRC/length")
    if frame[0]!=address: raise TransportFault("Wrong Modbus instrument address")
    if frame[1]==0x83:
        if len(frame)!=5: raise TransportFault("Malformed Modbus exception")
        raise TransportFault("Instrument Modbus exception "+str(frame[2]))
    if frame[1]!=3 or frame[2]!=count*2 or len(frame)!=5+count*2:
        raise TransportFault("Unexpected Modbus function or register count")
    return tuple(int.from_bytes(frame[i:i+2],"big") for i in range(3,len(frame)-2,2))


class ReadOnlyScpiMonitor:
    """Typed read-only measurements. Exact model/profile must be commissioned.

    Standard SCPI spelling is not proof a particular model implements it.
    No generator/source/load output setter is exposed here.
    """
    ALLOWED={"voltage":"MEAS:VOLT?","current":"MEAS:CURR?"}
    def __init__(self,transport,expected_identity):
        self.transport=transport
        identity=transport.query("*IDN?")
        if not expected_identity or expected_identity not in identity:
            transport.close(); raise TransportFault("Unexpected instrument identity")
        self.identity=identity
    def measure(self,quantity):
        if quantity not in self.ALLOWED: raise ValueError("Unsupported read-only measurement")
        raw=self.transport.query(self.ALLOWED[quantity])
        try: value=float(raw)
        except ValueError as exc: raise TransportFault("Non-numeric/overload readback") from exc
        if not math.isfinite(value): raise TransportFault("Nonfinite measurement")
        return {"value":value,"unit":"V" if quantity=="voltage" else "A",
                "identity":self.identity,"timestamp":time.monotonic(),"contact":"UNKNOWN",
                "physical_qualification":False}
