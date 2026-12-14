"""Reference candidates, not approved procurement substitutions."""
from pathlib import Path
import csv

ROWS = [
('ADC','ADS1262IPW','ADS1263IPW','Candidate family alternative; additional converter not used','Review complete pin table/register defaults, reference/PGA limits, calibration and noise; no drop-in approval','https://www.ti.com/lit/ds/symlink/ads1262.pdf'),
('ADC','ADS1262IPW','ADS1256 module','Not a drop-in; different interface, input limits and error budget','Redesign carrier/driver/AFE and demonstrate all accuracy targets; low price does not qualify','https://www.ti.com/product/ADS1256'),
('Reference','ADR4525BRZ','ADR4525 alternate order/package grade','Same family only; temperature grade and package suffix matter','Verify grade, maximum drift, solder footprint, decoupling, noise and traceability','https://www.analog.com/en/products/adr4525.html'),
('Reference','ADR4525BRZ','REF5025','Architecture alternative, not approved interchangeable','Compare input headroom, pinout, capacitor stability, drift and thermal hysteresis; recalibrate','https://www.ti.com/product/REF5025'),
('Buffer / load amplifier','OPA197IDBVR','OPA197 alternate package','Same amplifier family; PCB footprint changes','Check package numbering, bias/offset over temperature and load-loop stability','https://www.ti.com/product/OPA197'),
('Buffer / load amplifier','OPA197IDBVR','OPA192','Different amplifier; not approved drop-in','Compare common-mode/output swing, supplies, bias/drift, capacitive stability and package','https://www.ti.com/product/OPA192'),
('Divider','TNPW0805 0.1% 10ppm grade','Equivalent precision thin-film network','Redesign/layout may change; ratio tracking can matter more than nominal accuracy','Exact MPN, voltage rating, voltage coefficient, ratio drift, humidity/leakage and calibration uncertainty','https://www.vishay.com/docs/31006/tnpw.pdf'),
('Controller','ESP32-DevKitC-32E','Another ESP32-WROOM development carrier','Conditional; 38-pin headers alone do not establish compatibility','Measure row spacing, power paths, antenna envelope, bootstrap and pinout; no WROVER reserved-pin assumption','https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html'),
('Load MOSFET','IXTH30N60L2','Another linear-rated MOSFET','Not approved; switching MOSFET headline watts are insufficient','DC SOA at actual VDS and case temperature, gate drive, pinout, thermal coupling and failure modes','https://www.littelfuse.com/products/power-semiconductors-control-ics/mosfets-si-sic/n-channel-linear/l2/ixth30n60l2'),
('Load comparator','TLV1702AIDGKR','TLV1702 older revision / other order code','Conditional; no assumed SOIC-8 variant','Check datasheet revision, package land pattern, supply range, offset, propagation and output behavior during rail loss','https://www.ti.com/lit/ds/symlink/tlv1702.pdf'),
('Load shunt','0.1 ohm four-terminal 5W minimum; MPN OPEN','Qualified Kelvin shunt or calibrated external shunt','BLOCKED selection; generated footprint is placeholder','Terminal layout, TCR, pulse capability, self-heating, current sharing and uncertainty',''),
('Isolation','Qualified isolated USB plus isolated meter/power data and rails; MPN OPEN','Commercial isolated interface / custom barrier','BLOCKED rating; headline hipot is not working-voltage approval','Applicable safety basis, working/fault voltage, creepage, clearance, USB power budget and all shield/debug paths',''),
('Source','0-30V 5A 150W qualified programmable source; model OPEN','Commercial SCPI supply / serial buck plus independent cutoff','Not interchangeable without model qualification','Output at 0V, overshoot, CC behavior, reverse feed, independent measurement, link loss and hardware limits',''),
('Heatsink','<=0.25 C/W shared under stated load assumptions; model OPEN','Recovered / commercial fin stack and fan','Conditional on measured assembly; no generic equivalence','100W soak, fan stall, fouling, contact resistance, insulator integrity and enclosure temperature',''),
]

def write():
    path=Path(__file__).with_name('reference-alternatives.csv')
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f)
        w.writerow(['Role','Reference_candidate','Alternative','Compatibility','Validation_required','Manufacturer_reference','Status','Price_and_stock'])
        for row in ROWS:
            w.writerow([*row,'UNVERIFIED_SUBSTITUTION_NOT_QUALIFIED','UNVERIFIED; cost is not a gate'])

if __name__=='__main__': write()
