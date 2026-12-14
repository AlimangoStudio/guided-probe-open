"""Component/net source for two real development PCBs, not architecture boxes.

Converter board: downstream of an independently qualified guard/isolation and
power system. This file does not implement the complete workstation or HV guard.
"""
from dataclasses import dataclass


@dataclass
class Part:
    ref:str
    value:str
    package:str
    pins:dict
    x:float
    y:float
    mpn:str=""


def controller():
    p=[]
    left=["CTRL_3V3","EN","NC_VP","NC_VN","ADC_DRDY","NC_35","HEARTBEAT","SOURCE_REQ","ADC_START","ADC_RESET","ADC_CS","EXCITE_REQ","NC_12","CTRL_0","LOAD_REQ","NC_D2","NC_D3","NC_CMD","USB_5V_BUS"]
    right=["CTRL_0","SPI_MOSI","I2C_SCL","NC_TX0","NC_RX0","I2C_SDA","CTRL_0","SPI_MISO","SPI_SCLK","NC_5","PWR_TX","PWR_RX","LED_DRIVE","NC_0","BEEP_DRIVE","NC_15","NC_D1","NC_D0","NC_CLK"]
    p += [Part("J1","DEVKITC_J2","HDR19",dict(enumerate(left,1)),35,24,"ESP32-DevKitC-32E socket"),
          Part("J2","DEVKITC_J3","HDR19",dict(enumerate(right,1)),60.4,24,"ESP32-DevKitC-32E socket")]
    # GPIO36/39 are used for safety feedback; not precision ADC channels.
    p[0].pins[3]="STOP_OK"; p[0].pins[4]="GUARD_OK"
    connectors=[("J3","TO_METER_ISOLATOR_CTRL_SIDE",["CTRL_3V3","CTRL_0","SPI_SCLK","SPI_MOSI","SPI_MISO","ADC_CS","ADC_DRDY","ADC_RESET","ADC_START","I2C_SDA","I2C_SCL","CTRL_0"],90,25),
       ("J4","TO_POWER_ISOLATOR_CTRL_SIDE",["CTRL_3V3","CTRL_0","PWR_TX","PWR_RX"],115,25),
       ("J5","INDEPENDENT_GUARD_CTRL_SIDE",["CTRL_0","STOP_OK","GUARD_OK","HEARTBEAT","SOURCE_REQ","LOAD_REQ","EXCITE_REQ","CTRL_3V3"],115,48),
       ("J6","STATUS_LED",["LED_A","CTRL_0"],85,75),
       ("J7","5V_ACTIVE_BEEPER",["USB_5V_BUS","BEEP_LOW"],110,78)]
    for ref,value,nets,x,y in connectors: p.append(Part(ref,value,"HDR"+str(len(nets)),dict(enumerate(nets,1)),x,y,"2.54mm keyed connector TBD"))
    p += [Part("R1","1k","R0805",{1:"LED_DRIVE",2:"LED_A"},78,68),
          Part("R2","1k","R0805",{1:"BEEP_DRIVE",2:"BEEP_BASE"},78,83),
          Part("Q1","MMBT3904","SOT23",{1:"BEEP_BASE",2:"CTRL_0",3:"BEEP_LOW"},96,82,"MMBT3904LT1G candidate"),
          Part("R3","10k","R0805",{1:"BEEP_BASE",2:"CTRL_0"},89,88),
          Part("D1","1N4148WS","SOD323",{1:"USB_5V_BUS",2:"BEEP_LOW"},110,88,"1N4148WS candidate; pad 1=K 2=A; verify actual package/cathode marking")]
    for i,net in enumerate(("HEARTBEAT","SOURCE_REQ","LOAD_REQ","EXCITE_REQ","STOP_OK","GUARD_OK"),4):
        p.append(Part(f"R{i}","10k pulldown","R0805",{1:net,2:"CTRL_0"},79+(i-4)%3*16,48+(i-4)//3*10))
    p += [Part("C1","10u 10V","C0805",{1:"USB_5V_BUS",2:"CTRL_0"},24,85),
          Part("C2","100n 16V","C0805",{1:"CTRL_3V3",2:"CTRL_0"},41,85)]
    return p


def meter():
    a={1:"NC_AIN8",2:"NC_AIN9",3:"METER_0",4:"CAPP",5:"CAPN",6:"METER_P2V5",7:"METER_N2V5",8:"INTERNAL_REF",
       9:"ADC_START",10:"ADC_CS",11:"SPI_SCLK",12:"SPI_MOSI",13:"SPI_MISO",14:"ADC_DRDY",15:"METER_0",16:"NC_XTAL2",
       17:"BYPASS",18:"METER_0",19:"METER_3V3",20:"ADC_RESET",21:"REF_2V5",22:"METER_0",23:"ADC_VP",24:"ADC_VN",25:"KELVIN_P",26:"KELVIN_N",27:"NC_AIN6",28:"NC_AIN7"}
    p=[Part("U1","ADS1262IPW","TSSOP28",a,64,38,"ADS1262IPW"),
       Part("U2","ADR4525BRZ","SOIC8",{1:"NC_REF1",2:"METER_P5",3:"NC_REF3",4:"METER_0",5:"NC_REF5",6:"REF_2V5",7:"NC_REF7",8:"NC_REF8"},42,57,"ADR4525BRZ"),
       Part("U3","OPA197IDBVR","SOT235",{1:"BUFFER_OUT",2:"METER_N2V5",3:"DIV_NODE",4:"BUFFER_OUT",5:"METER_P2V5"},40,31,"OPA197IDBVR")]
    # 10 x 1Mohm plus 100kohm: 10.1Mohm input and a calibrated ratio of 101.
    for i in range(10):
        prev="POST_GUARD_HI" if i==0 else f"DIV_{i}"
        nxt="DIV_NODE" if i==9 else f"DIV_{i+1}"
        p.append(Part(f"R{i+1}","1M 0.1% 10ppm","R0805",{1:prev,2:nxt},12+i%5*9,12+i//5*7,"TNPW08051M00BYEA candidate"))
    p += [Part("R11","100k 0.1% 10ppm","R0805",{1:"DIV_NODE",2:"METER_0"},30,27,"TNPW0805 100k grade/suffix to verify"),
          Part("R12","100R","R0805",{1:"BUFFER_OUT",2:"ADC_VP"},49,29),
          Part("R13","100R","R0805",{1:"METER_0",2:"ADC_VN"},49,36),
          Part("R14","10k","R0805",{1:"ADC_RESET",2:"METER_3V3"},78,58),
          Part("R15","10k","R0805",{1:"ADC_CS",2:"METER_3V3"},78,65),
          Part("R16","10k","R0805",{1:"ADC_START",2:"METER_0"},78,72)]
    caps=[("C1","4n7 C0G 50V","CAPP","CAPN",55,45),
          ("C2","1u 16V","INTERNAL_REF","METER_N2V5",54,51),
          ("C3","1u 16V","BYPASS","METER_0",72,47),
          ("C4","100n 16V","METER_P2V5","METER_N2V5",59,26),
          ("C5","1u 16V","METER_P2V5","METER_N2V5",68,26),
          ("C6","100n 16V","METER_3V3","METER_0",74,36),
          ("C7","1u 16V","METER_3V3","METER_0",80,36),
          ("C8","100n 16V","METER_P5","METER_0",34,64),
          ("C9","1u 16V","METER_P5","METER_0",43,65),
          ("C10","1u 16V","REF_2V5","METER_0",50,58),
          ("C11","100n 16V","REF_2V5","METER_0",50,65),
          ("C12","100n 16V","METER_P2V5","METER_N2V5",36,38),
          ("C13","10n C0G 50V","ADC_VP","ADC_VN",51,42),
          ("C14","1n C0G 50V","ADC_VP","METER_0",43,43),
          ("C15","1n C0G 50V","ADC_VN","METER_0",43,49)]
    p += [Part(ref,value,"C0805",{1:a,2:b},x,y) for ref,value,a,b,x,y in caps]
    for ref,value,nets,x,y in [
      ("J1","POST_GUARD_ONLY",["POST_GUARD_HI","METER_0","KELVIN_P","KELVIN_N"],8,35),
      ("J2","QUALIFIED_ISOLATED_RAILS",["METER_P5","METER_0","METER_P2V5","METER_0","METER_N2V5","METER_3V3"],8,54),
      ("J3","ISOLATOR_METER_SIDE",["METER_3V3","METER_0","SPI_SCLK","SPI_MOSI","SPI_MISO","ADC_CS","ADC_DRDY","ADC_RESET","ADC_START","NC_EXP"],91,18)]:
        p.append(Part(ref,value,"HDR"+str(len(nets)),dict(enumerate(nets,1)),x,y,"Keyed 2.54mm connector final footprint qualification pending"))
    return p


def load():
    p=[Part("J1","POST_GUARD_LOAD_INPUT","HDR2",{1:"LOAD_DRAIN",2:"POWER_0"},8,28,"High-current terminal footprint NOT qualified"),
       Part("J2","ISOLATED_POWER_CONTROL", "HDR6",{1:"POWER_P12",2:"POWER_0",3:"POWER_3V3",4:"LOAD_ALLOW",5:"SET_DAC",6:"POWER_REF2V5"},125,48,"Keyed connector final selection pending"),
       Part("U3","TLV1702AIDGKR comparator", "VSSOP8",{1:"RELEASE_BASE",2:"SHUNT_A",3:"OC_THRESHOLD",4:"POWER_0",5:"OC_THRESHOLD",6:"SHUNT_B",7:"RELEASE_BASE",8:"POWER_3V3"},85,57,"TLV1702AIDGKR; DGK VSSOP-8 pinout checked; exact land pattern review pending"),
       Part("Q3","MMBT3904 release", "SOT23",{1:"RELEASE_BASE",2:"POWER_0",3:"KILL_GATE"},105,65,"MMBT3904LT1G candidate"),
       Part("Q4","2N7002 SET clamp", "SOT23",{1:"KILL_GATE",2:"POWER_0",3:"SET_ACTIVE"},70,70,"2N7002 candidate"),
       Part("R1","1k command", "R0805",{1:"SET_DAC",2:"SET_ACTIVE"},100,75),
       Part("R2","100k SET default", "R0805",{1:"SET_ACTIVE",2:"POWER_0"},85,76),
       Part("R3","10k allow", "R0805",{1:"LOAD_ALLOW",2:"RELEASE_BASE"},112,74),
       Part("R4","100k release default", "R0805",{1:"RELEASE_BASE",2:"POWER_0"},102,83),
       Part("R5","10k kill pullup", "R0805",{1:"POWER_P12",2:"KILL_GATE"},114,83),
       Part("R6","84k5 0.1%", "R0805",{1:"POWER_REF2V5",2:"OC_THRESHOLD"},82,45),
       Part("R7","10k 0.1%", "R0805",{1:"OC_THRESHOLD",2:"POWER_0"},94,45)]
    for idx,(tag,x) in enumerate((("A",30),("B",65)),1):
        shunt="SHUNT_"+tag; gate="GATE_"+tag; amp="AMP_"+tag; minus="INV_"+tag
        p += [Part(f"Q{idx}","IXTH30N60L2", "TO247",{1:gate,2:"LOAD_DRAIN",3:shunt},x,15,"IXTH30N60L2 linear MOSFET; SOA validation pending"),
          Part(f"U{idx}","OPA197IDBVR", "SOT235",{1:amp,2:"POWER_0",3:"SET_ACTIVE",4:minus,5:"POWER_P12"},x,45,"OPA197IDBVR"),
          Part(f"R{10+idx}","0R1 5W Kelvin", "SHUNT4",{1:shunt,2:"POWER_0",3:shunt,4:"POWER_0"},x,31,"4-terminal shunt exact MPN/package pending"),
          Part(f"R{20+idx}","100R gate", "R0805",{1:amp,2:gate},x+10,40),
          Part(f"R{30+idx}","100k gate source", "R0805",{1:gate,2:shunt},x+10,22),
          Part(f"R{40+idx}","1k feedback", "R0805",{1:shunt,2:minus},x-10,45),
          Part(f"C{idx}","1n compensation TBD", "C0805",{1:amp,2:minus},x,55),
          Part(f"C{idx+2}","100n 25V", "C0805",{1:"POWER_P12",2:"POWER_0"},x,63),
          Part(f"Q{idx+4}","2N7002 gate clamp", "SOT23",{1:"KILL_GATE",2:shunt,3:gate},x+12,30,"2N7002 candidate"),
          Part(f"D{idx}","1N4148WS disable bias", "SOD323",{1:"BIAS_"+tag,2:"KILL_GATE"},x-12,61,"1N4148WS candidate; pin1=K pin2=A"),
          Part(f"R{50+idx}","100k disable bias", "R0805",{1:"BIAS_"+tag,2:minus},x-12,53)]
    p += [Part("C5","100n 16V", "C0805",{1:"POWER_3V3",2:"POWER_0"},95,57),
          Part("C6","10u 25V", "C0805",{1:"POWER_P12",2:"POWER_0"},115,40)]
    return p


BOARDS={"controller":controller,"meter_adc":meter,"load_cc":load}
