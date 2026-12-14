"""Reference component groups and six-route sourcing assessment data.

All PHP bands are unverified planning estimates, not offers or market quotations.
"""
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
ROUTES=("OPEN_SOURCE","COMMERCIAL","LOWER_COST_EQUIVALENT","SECOND_HAND","RECOVERED_REPURPOSED","CUSTOM_PCBA")
REFERENCE_COSTS=[(250,800),(1200,6000),(400,2000),(800,2500),(5000,20000),(3000,8000),
 (1500,6000),(1000,5000),(1000,4500),(600,3500),(1000,5000),(600,3000),
 (2000,10000),(1500,10000),(1000,5000),(2000,15000),(2000,7000),(1000,4000),
 (700,4000),(1500,10000),(1000,6000),(3000,12000),(1500,6000),(2000,12000)]
S={
 "meter":"https://github.com/MartinD-CZ/STM32F1-open-source-multimeter",
 "hydra":"https://github.com/jduffy105/HydraMeter_0.4",
 "eez":"https://github.com/eez-open/psu-hw",
 "reload":"https://github.com/arachnidlabs/reload-pro",
 "esr":"https://github.com/latchdevel/C_ESR_METER",
 "lowr":"https://github.com/dfreitas-git/Milliohmmeter",
 "esp":"https://www.espressif.com/en/products/socs/esp32",
 "pcb":"https://www.pcb-fab-service.com/pcb-assembly.html",
 "scope":"https://www.rigol.com/dam/global/downloads/brochures/en/data-sheet/oscilloscopes/DS1000Z_DataSheet_EN.pdf",
 "dmm":"https://www.keysight.com/us/en/assets/9018-05613/service-manuals/9018-05613.pdf",
 "dpm":"https://joy-it.net/en/products/JT-DPM8605",
 "adum":"https://www.analog.com/media/en/technical-documentation/data-sheets/adum3160.pdf",
 "impedance":"https://www.analog.com/en/products/AD5940.html",
 "supply":"https://www.int.siglent.com/products-overview/spd1000x/",
 "load":"https://siglentna.com/wp-content/uploads/dlm_uploads/2024/05/SDL1000X_DataSheet_DS0801X-E01F.pdf",
 "gen":"https://siglentna.com/waveform-generators/sdg1000x-series-functionarbitrary-waveform-generators/",
}
# ID, modules, group, reference candidate, lower-cost candidate, recoverable candidate,
# critical characteristics, validation, primary reference, safety-reuse restriction
COMPONENTS=[
("C01","M09","ESP32 controller","ESP32 DevKitC documented exact revision","ESP32-WROOM DevKit clone with schematic","Known ESP32 development board from retired project","3.3V IO; available buses; deterministic safety request; one ESP32; bridge USB bypass inaccessible","Flash integrity; GPIO boot states; brownout; watchdog; UART levels",S["esp"],False),
("C02","M01 M03","Precision ADC assembly","AD7124-8 or ADS1262 documented module/PCBA","ADS1256 module only if complete error budget passes","Documented precision ADC board from retired instrument","Noise; INL; input common mode; settling; drift; reference loading; SPI isolation","Range sweep with traceable standards; noise spectrum; drift and source impedance", "https://www.ti.com/product/ADS1262",False),
("C03","M08 M06","Independent voltage supervisor","Separate protected divider comparator and qualified ADC","ADS1115 auxiliary monitor plus independent comparators","Do not recover safety-supervisor components of unknown history","Independent of precision ADC; fault polarity; healthy-under-power-loss indication","Stuck ADC/reference; loss of rail; 450V guard path; latency", "https://www.ti.com/product/ADS1115",True),
("C04","M04 M05","Independent current/voltage monitors","INA226 plus externally qualified Kelvin shunt","Qualified INA226 module with inspected shunt layout","Retired documented monitor board for bench characterization","0-30V normal common mode; independent readback; isolation; offset; shunt dissipation","Zero/full-scale/reverse readback; common-mode effects; overload behind guard", "https://www.ti.com/product/INA226",False),
("C05","M04","Programmable CV CC power stage","Qualified headless 150W stage or custom EEZ-derived PCBA","DPM8605 or communication DPS5005 after headless and dynamic tests","Complete retired programmable supply as reference bench equipment","0-30V 5A 150W; true CV/CC; independent cutoff; output default OFF; serial semantics","Overshoot; full-power soak; CC loop; minimum-voltage behavior; link/reset faults",S["eez"],False),
("C06","M04 M08","External isolated DC adapter","Traceable boxed isolated DC source with adequate headroom","Lower-cost certified adapter with same proven insulation and power margins","Complete documented retired adapter only after insulation/thermal recertification","150W delivered output plus losses; isolated secondary; correct connector and thermal limits","Ripple; full-load regulation; insulation/leakage; earth-path audit",S["pcb"],True),
("C07","M08 M09","Fixed USB isolation assembly","Documented USB isolator AND isolated downstream power","ADuM3160 full-speed assembly if complete barrier qualifies","No unknown-history USB dongle in reference isolation chain","Host-to-control barrier; power path; shield; creepage; correct speed and UART bridge","Whole-system dielectric/leakage and fault testing; enumeration under load",S["adum"],True),
("C08","M08 M09","Internal data isolation","Documented SPI and I2C isolator assemblies matched to buses","ADuM1401/ISO1540-based qualified modules","No untraceable salvaged isolation components","Barrier ratings; direction; default state; propagation; bus capacitance and pullups","Fault-state and timing validation across power sequencing",S["adum"],True),
("C09","M08 M01","Isolated analog power rails","Qualified isolated DC DC with low-noise postregulation","Documented lower-cost converter only after same barrier/noise tests","No unidentified recovered transformer or DC DC brick","Working voltage; insulation; ripple; negative/bias rails; startup current and thermals","Isolation; RF noise; ADC error with supply transients and radios",S["pcb"],True),
("C10","M01 M12","Precision reference and buffers","ADR4525 or REF5025 with suitable low-offset buffers","REF5025 or MCP1501 only if full drift/noise budget passes","Known reference board from retired calibration fixture with recharacterization","Initial error after calibration; tempco; long-term drift; noise; drive and thermal hysteresis","Independent source comparison; warm-up; temp sweep; load regulation", "https://www.analog.com/en/products/adr4525.html",False),
("C11","M01 M03","Excitation and precision sense amplifiers","Qualified low-offset AFE such as OPA189/INA826 as topology permits","OPA197/MCP6072 where common-mode and error margins pass","Documented metrology AFE retained as assembly for characterization","Input bias; offset; noise; compliance; gain bandwidth; phase margin; input recovery","Low-ohm zero reversal; common mode; stability; injected-fault recovery", "https://www.ti.com/product/OPA197",False),
("C12","M01 M04 M05","DAC and controlled stimulus","Specified precision DAC plus stable reference and protected driver","MCP4728 candidate if resolution/noise/settling adequate","Known DAC board for benign prototype only","Settling; glitch; startup state; monotonicity; analog filter; fixed caps outside DAC","Setpoint sweep; disconnect at reset; saturation and DAC-stuck fault",S["eez"],False),
("C13","M02","ESR excitation and acquisition stage","Synchronous impedance AFE or qualified pulse capture board","Adapt C_ESR_METER pulse stage after method validation","Retired LCR instrument used whole after calibration","100kHz draft reference; <=100mV peak; low-ohm fixture; phase/current calibration","Known RC networks; fixture compensation; junction conduction; ADC timing",S["impedance"],False),
("C14","M08 M04 M01","Relays cutoff switches and feedback","New traceable DC-rated switches/relays selected by fault analysis","Less costly exact rated family only after DC and single-fault equivalence","Do not salvage safety relay contacts or unknown-stress cutoff FETs","Break-before-make; bipolar isolation; DC interruption; 450V fault withstand; feedback","Welded-contact; arc/interruption; bounce; unpowered fault; single-short analysis",S["eez"],True),
("C15","M08 M09","STOP watchdog comparator latch","Independent safety chain with documented fail-safe defaults","Discrete comparator latch watchdog with same verified response","Do not repurpose unknown controller as the independent safety chain","NC STOP; independent clock/fault latch; immutable thresholds; loss-of-power safe state","Stuck heartbeat; stopped clock; broken STOP wire; power and comparator faults",S["eez"],True),
("C16","M08","Fault-energy fuse clamp resistor network","New traceable protective parts with coordinated DC ratings","Alternate rated manufacturer series after energy/interruption analysis","Reject untraceable used fuses/clamps/HV resistor protection strings","450V/470uF event all paths; fuse DC interrupt and I2t; clamp pulse energy; resistor voltage","Analysis then contained fault qualification in all modes; no propagation",S["meter"],True),
("C17","M05","Load pass devices amplifier shunt","New linear-SOA-qualified MOSFET bank with Kelvin shunt","Alternate linear MOSFET family after SOA/thermal verification","Unknown-stress switchmode MOSFETs not accepted as reference linear pass devices","100W continuous system SOA; current sharing; stable CC loop; guarded terminals","Worst-case V/I SOA; thermal soak; backfeed; fan-loss and op-amp failure",S["reload"],True),
("C18","M05","Cooling and thermal shutdown","Sized heatsink fan and independent thermal cutoff","Commodity extrusion/fan meeting measured thermal resistance and lifetime","Recover heatsink after flatness/thread/corrosion inspection; prefer new fan and cutoff","100W continuous at 30C draft ambient; junction margin; fan feedback; independent OTP","Thermal resistance test; restricted air; fan stall; sensor detach; hot restart",S["reload"],False),
("C19","M06","Discharge assembly","Pulse-rated resistor bank guarded switch and independent residual sensing","Wirewound/aluminum resistor type with proven pulse curve","Heatsink may be recovered; unknown-stress discharge resistor/switch rejected","<30V admission; C/energy/duty envelope OPEN; contact/residual/rebound checks","Pulse energy; repeated cycles; failed bleeder; thermal trip; reverse connection",S["esr"],True),
("C20","M07","Clamp sensor and conditioner","Documented insulated voltage-output current probe","SCT voltage-output AC-only variant only for an approved AC configuration","Whole retired rated current probe after insulation/calibration tests","AC/DC class and range OPEN; connector ID; burden; saturation; insulation","Current reference test; ratio/offset; frequency/crest factor; safe disconnection", "https://webstore.iec.ch/en/publication/88713",True),
("C21","M01 M03 M08","Probes Kelvin clips and terminals","New traceable touch-safe probes plus Kelvin fixture","Lower-cost rated probe family with equivalent contact and insulation proof","Recovered precision low-voltage Kelvin fixture only; no damaged unknown HV probes","Correct pinout; low thermal EMF; strain relief; insulation and finger protection","Contact repeatability; lead compensation; wrong-connection and fault-path evaluation", "https://webstore.iec.ch/en/publication/70272",True),
("C22","M01 M08 M09","Carrier PCB and assembly","PCB fabrication service controlled-stackup carrier with keyed interfaces","Simplify noncritical routing/connectors without changing barriers or specifications","Repurposed enclosure/backplane only; no damaged PCB as protection carrier","Creepage slots; leakage guards; thermal separation; test points; assembly traceability","ERC/DRC; assembly inspection; powered checks; fixture qualification",S["pcb"],True),
("C23","M08 M09","Enclosure harness UI","Touch-safe enclosure keyed harness NC STOP LED beeper","Commodity enclosure/harness meeting same isolation and strain-relief requirements","Recover sound enclosure/chassis; inspect grounding and barriers; new STOP where necessary","No exposed live path; harness ratings; human factors; access/bypass prevention","Mechanical assembly inspection; strain relief; fault containment; STOP access", "https://webstore.iec.ch/en/publication/59769",False),
("C24","M12","Calibration standards and fixtures","Known standards and calibrated independent reference instruments","Shared/rented reference instrument or traceable resistor kit","Known retired standards with as-found recalibration; unknown parts are not standards","Uncertainty budget; traceability; serial IDs; intervals; method matching","As-found/as-left results; stability and uncertainty; fixture cross-check",S["dmm"],False),
]
# module id, title, six route candidates, cost bands per alternative
MODULES=[
("M01","Precision multimeter",["MartinD MIT AFE adaptation; HydraMeter reciprocal reference only","RIGOL DM3058E or calibrated precision DMM as external benchmark","ADS1256-based custom AFE if complete error budget passes","HP Agilent Keysight 34401A with working documented interface","Retired precision instrument retained whole and recalibrated","PCB fabrication service assembled precision AFE and protected range board"],[(3000,12000),(20000,65000),(2000,8000),(7000,25000),(0,15000),(4000,18000)],S["meter"],"DC accuracy; automatic ranges; isolated interface; 30V application guard; no new-box local UI"),
("M02","ESR",["C_ESR_METER adaptation with licence obligations and method correlation","Documented LCR meter/impedance AFE assembly","Pulse stage after comparison to 100kHz reference","Used calibrated LCR bridge with verified data/control interface","Retired LCR board retained with documented fixture calibration","PCB fabrication service synchronous detector/impedance AFE with Kelvin routing"],[(1500,5000),(3000,30000),(700,3500),(3000,18000),(0,6000),(2000,10000)],S["esr"],"Stimulus <=100mV peak draft; uncertainty and method-specific ESR; no guaranteed individual in-circuit capacitor verdict"),
("M03","Kelvin short finder",["dfreitas MIT four-wire topology adapted","Documented four-wire low-ohm instrument","Precision ADC current source with lower-cost amplifier after noise tests","Used low-ohm DMM/micro-ohmmeter plus safe limited stimulus","Known Kelvin fixture and documented amplifier module","PCB fabrication service guarded Kelvin source and sense AFE"],[(800,4000),(5000,40000),(600,3000),(4000,20000),(0,2000),(1500,7000)],S["lowr"],"Kelvin; current reversal; measured actual current; limited compliance; branch-path ambiguity"),
("M04","Programmable supply",["EEZ H24005 power-stage concepts; TAPR hardware obligations","Siglent SPD1305X 30V/5A/150W external benchmark","DPM8605/communication DPS5005 with qualified guard and headless adaptation","Used documented 30V 5A programmable supply; no locked manual-only unit","Documented whole retired programmable supply after service checks","PCB fabrication service CV/CC board with independent OVP/OCP and cutoff"],[(5000,20000),(18000,35000),(2000,7000),(5000,18000),(0,12000),(6000,25000)],S["supply"],"30V 5A 150W; sense independent; module UI is not approved for final headless box"),
("M05","Electronic load",["Re:load Pro Apache reference; redesign for 100W qualification","Siglent SDL1020X-E benchmark limited to our application envelope","Lower-cost programmable DC load with proven CC/SOA/cooling","Used documented programmable load at >=100W","Recovered heatsink only preferred; whole retired load needs full proof","PCB fabrication service linear-SOA MOSFET load with guard and thermal control"],[(2000,7000),(30000,50000),(1800,6000),(5000,20000),(0,7000),(3000,12000)],S["load"],"100W continuous; CC loop; minimum-voltage curve; independent OTP"),
("M06","Capacitor discharge",["Adapt guarded switching concepts; no selected complete open design","Documented low-voltage discharge fixture with residual sensing","Pulse-rated resistor bank matched to same energy/duty envelope","Used whole documented discharge fixture only after pulse/insulation checks","Only noncritical cooling/enclosure parts; no unknown-stress switches","PCB fabrication service dedicated guarded discharge and independent supervisor"],[(500,3000),(1000,6000),(400,2000),(500,3000),(0,1000),(1000,5000)],S["esr"],"Low-voltage C/energy/duty OPEN; residual/contact/rebound proof; no intentional 450V discharge"),
("M07","Clamp input",["Conditioning concepts only; no open design proves sensor insulation","Documented insulated voltage-output current probe","AC CT only for explicitly approved AC application; not Hall substitute","Whole rated used current probe with insulation and ratio tests","Retired whole clamp after documented proof; no DIY exposed core","PCB fabrication service keyed sensor conditioner; purchased qualified clamp"],[(500,2500),(1500,15000),(350,1800),(500,6000),(0,2500),(1000,5000)],"https://webstore.iec.ch/en/publication/88713","AC/DC class and current range OPEN; no mains-contact fixture designed"),
("M08","Protection and isolation",["Review EEZ and meter protection; no inherited fault rating","Rated isolator/relay/protection assemblies integrated and qualified","Alternate rated parts only; retain all fault and insulation criteria","Complete used instrument benchmark only; unknown-history guard rejected","No untraceable safety-chain salvage","PCB fabrication service guard subassembly with documented ratings and controlled barriers"],[(2500,12000),(4000,20000),(2000,10000),(5000,30000),(0,0),(5000,25000)],S["adum"],"30V operating and 450V/470uF accident separate; independent hardware fail-safe chain"),
("M09","Communication and control",["OpenOSC/scpi-multimeter interfaces; retain respective GPL obligations","ESP32 DevKitC plus fixed qualified isolated USB interface","Documented clone DevKit plus same qualified isolator","Known working DevKit or whole documented interface board","Retired ESP32 board after flash/IO checks; never reuse an unknown barrier","PCB fabrication service one-ESP32 carrier and deterministic safety interfaces"],[(500,3000),(800,3500),(500,2000),(200,1500),(0,1000),(1500,7000)],S["esp"],"Capability schema; fresh data; authenticated single owner; USB isolation; no arbitrary relay/register access"),
("M10","Oscilloscope",["OpenOSC firmware on ZT703S candidate; Labrador rejected for 50MHz","Documented >=2ch 50MHz instrument with waveform API","Lower-cost scope must meet same two-active-channel rate and bandwidth","Used RIGOL DS1054Z 50MHz with >=2 channels tested","Retired complete scope after calibration; raw unknown ADC board rejected","Custom high-speed front end ADC trigger memory; FPGA possible OPEN architecture"],[(4000,12000),(15000,50000),(5000,18000),(7000,20000),(0,12000),(15000,70000)],S["scope"],"50MHz target; draft >=250MS/s per active channel; interchannel earth/reference constraints; one-ESP32 remains custom-control rule"),
("M11","Signal generator",["OpenOSC generator or Labrador permitted firmware with hardware licence review","Siglent SDG1000X documented generator family","AD9833 DDS candidate only after required waveform envelope is set","Used documented remotely programmable generator","Known complete generator board; characterize clock/output stages","PCB fabrication service DDS/DAC output and protection board"],[(1000,6000),(15000,40000),(500,4000),(4000,15000),(0,5000),(3000,15000)],S["gen"],"Frequency amplitude offset load waveform and distortion requirements OPEN; no implied specification reduction"),
("M12","Calibration and self-test",["Reuse permissible calibration flows; no cloned traceability claims","Traceable standards and independent calibrated instruments","Rent/share standards; no lower uncertainty standard assumed equivalent","Used standard/instrument only after as-found calibration","Recover known standards and requalify drift; unknown resistor is not a standard","PCB fabrication service fixtures and switching; external references still required"],[(1000,5000),(10000,60000),(1000,10000),(3000,25000),(0,8000),(2000,10000)],S["dmm"],"Traceable uncertainty; as-found/as-left; calibration and hardware self-test separate"),
]


def write():
    old=list(csv.DictReader((ROOT/"BOM.csv").open(encoding="utf-8")))
    refs=[]; alternatives=[]
    for i,row in enumerate(COMPONENTS):
        ident,modules,group,reference,cheap,recovered,spec,tests,source,safety=row
        legacy=old[i]
        low,high=int(legacy["Rough_PHP_line_low"]),int(legacy["Rough_PHP_line_high"])
        refs.append(dict(ID=ident,Module_IDs=modules,Component_group=group,Reference_candidate=reference,
                         Required_characteristics=spec,Validation=tests,Source_URL=source,
                         Selection_status="UNVERIFIED_ENGINEERING_CANDIDATE_NOT_FROZEN_MPN",
                         Legacy_allocation_PHP_low=low,Legacy_allocation_PHP_high=high,
                         Reference_estimate_PHP_low=REFERENCE_COSTS[i][0],Reference_estimate_PHP_high=REFERENCE_COSTS[i][1],
                         Cost_status="UNVERIFIED reference-grade planning allocation; no confirmed quote; overlapping assembly groups are not additive",
                         Safety_reuse_restricted=safety))
        open_candidate=(f"Review documented circuit/BOM at {source}; copied design has its upstream licence obligations"
                        if "github.com" in source else f"No qualified complete open assembly identified; {source} is manufacturer/standards documentation only, not an open-hardware licence")
        options=[open_candidate,
                 reference,cheap,
                 "Reject used individual safety parts; use qualified complete instrument as benchmark" if safety else "Retired documented assembly; no assumption of remaining calibration or useful life",
                 recovered,
                 f"PCB fabrication service assembled {group.lower()}; exact MPN and board revision under design review"]
        for route,candidate in zip(ROUTES,options):
            rejected=safety and route in ("SECOND_HAND","RECOVERED_REPURPOSED")
            if route=="RECOVERED_REPURPOSED": lo,hi=0,high
            elif route=="LOWER_COST_EQUIVALENT": lo,hi=max(1,low//2),high
            elif route=="CUSTOM_PCBA": lo,hi=low,high*3
            else: lo,hi=low,high*2 if route=="OPEN_SOURCE" else high
            if route in ("COMMERCIAL","CUSTOM_PCBA"): lo,hi=REFERENCE_COSTS[i]
            alternatives.append(dict(Level="COMPONENT_GROUP",ID=ident,Module_IDs=modules,Item=group,Route=route,
                Candidate=candidate,Specifications=spec,Compatibility="Not a drop-in: review pinout rails grounding timing mechanical envelope firmware and calibration",
                Estimate_PHP_low="" if rejected else lo,Estimate_PHP_high="" if rejected else hi,
                Cost_basis="UNVERIFIED part-group screening allocation; excludes labour qualification freight tax; not a quote",
                Trade_off="Untraceable safety-chain reuse rejected" if rejected else "Re-engineering qualification and lifetime costs can exceed part savings",
                Validation_required=tests,Source_URL=source,
                Decision="REJECT_UNTRACEABLE_SAFETY_CHAIN" if rejected else "UNVERIFIED_CANDIDATE",
                Procurement_status="NOT_AUTHORIZED"))
    for ident,title,options,bands,source,spec in MODULES:
        for route,candidate,band in zip(ROUTES,options,bands):
            reject=ident=="M08" and route=="RECOVERED_REPURPOSED"
            alternatives.append(dict(Level="MODULE",ID=ident,Module_IDs=ident,Item=title,Route=route,Candidate=candidate,
                Specifications=spec,Compatibility="Reference/adapter candidate; requires capability driver safety admission and grounding review; front-panel instruments are benchmark-only for custom-box UI",
                Estimate_PHP_low="" if reject else band[0],Estimate_PHP_high="" if reject else band[1],
                Cost_basis="UNVERIFIED complete alternative screening estimate; not live local/used availability; excludes labour qualification freight tax",
                Trade_off="No acceptable untraceable guard salvage identified" if reject else "Different form factor maintenance interface licence and calibration; no specifications relaxed",
                Validation_required=f"All {ident} requirements in REFERENCE-STANDARD.md; actual condition and exact-model protocol/accuracy/safety",
                Source_URL=source,Decision="REJECT_UNTRACEABLE_SAFETY_CHAIN" if reject else "UNVERIFIED_CANDIDATE",
                Procurement_status="NOT_AUTHORIZED"))
    for name,rows in (("REFERENCE-BOM.csv",refs),("ALTERNATIVE-SOURCING.csv",alternatives)):
        with (ROOT/name).open("w",encoding="utf-8-sig",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    summary={"revision":"B","cost_is_hard_constraint":False,"optimization_target_PHP":[10000,15000],
             "production_cost_aspiration_PHP":5000,"components":len(refs),"modules":len(MODULES),
             "routes":list(ROUTES),"alternative_rows":len(alternatives),"approved_deviations":0,
             "price_status":"UNVERIFIED planning bands; not quotes or confirmed used/recovered inventory"}
    (ROOT/"sourcing-summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))

if __name__=="__main__": write()
