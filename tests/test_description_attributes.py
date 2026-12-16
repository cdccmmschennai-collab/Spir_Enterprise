"""
SIZE / WEIGHT / TYPE read from DESCRIPTION OF PARTS.

Descriptions are taken from real SPIR files wherever one exists.
"""
import time

import pytest

from spir_dynamic.app.pipeline import _apply_description_attributes
from spir_dynamic.extraction.description_attributes import extract_description_attributes
from spir_dynamic.extraction.output_schema import CI, OUTPUT_COLS, row_from_dict
from spir_dynamic.services.spir_metadata import COLUMN_METADATA

BUTTERFLY = (
    "BUTTERFLY VALVE 6''in; FF END;150LB;API 609 LUG FLAT FACE ASME 16.5;"
    "A536 Gr 65-45-12 + EPDM Lined BODY;A536 Gr 65-45-12 + Hard Rubber Lined DISC;"
    "EPDM(HA72) SEAT;LEVER OPERATION;"
)
NOZZLE = (
    "FIRE HOSE NOZZLE\nStyle: 4826\nWeight: 7 5/8 lbs (3.5 kg)\nType: Fixed Orifice\n"
    "Material: Pyrolite\nSwivel Inlet: 2 1/2'' (65 mm)\nLength: 12 1/8'' (206 mm)"
)


@pytest.mark.parametrize("desc, size", [
    # every way of writing inches
    (BUTTERFLY, "6IN"),
    ('Gate, 6", 150#', "6IN"),
    ("GATE VALVE 6''", "6IN"),
    ("4” CHECK VALVE, NPTF", "4IN"),
    ("VALVE 6 inch", "6IN"),
    ("VALVE 6 INCHES", "6IN"),
    ("VALVE 6inches CLASS 150", "6IN"),
    ("VALVE 6-INCH", "6IN"),
    ("VALVE 6 in", "6IN"),
    ("VALVE 6 in, CLASS 150", "6IN"),
    ("VALVE 6in CLASS 150", "6IN"),
    ("VALVE 6IN", "6IN"),
    ("“3inch” Strip Weight Loss Coupon", "3IN"),
    ('1/2"" NPTF CHECK VALVE', "1/2IN"),
    ('21.5" HMI For Zone 1', "21.5IN"),
    # fractions
    ('VALVE 1 1/2" CLASS-300', "1-1/2IN"),
    ('VALVE 1-1/2" CLASS-300', "1-1/2IN"),
    ('FIRE HOSE\nInner Dia: 2.1/2"\nThickness: 2.4mm\nLength: 30 M', "2-1/2IN"),
    ('PLUG SCREW; 3/4"NPT', "3/4IN"),
    ('Injection Tube x Quill ½" Sch. 80 (3" length)', "1/2IN"),
    ('VALVE 1½"', "1-1/2IN"),
    ('VALVE CLASS 800 1/2"', "1/2IN"),
    # two sizes
    ('FLOATING BALL VALVE 4" x 3" CLASS-150', "4IN X 3IN"),
    ('FLOATING BALL VALVE 2" x 1-1/2"CLASS-1500', "2IN X 1-1/2IN"),
    ('FLOATING BALL VALVE 4 x 3"', "4IN X 3IN"),
    ('Valve; 1"- 1500; RF X 1/2\'\' BSPP', "1IN"),
    # NPS
    ("STRAINER NPS 12 CLASS 300 RF", "12IN"),
    ("GASKET NPS 4-150# Thk 4.5", "4IN"),
    ('GATE VALVE NPS 6" CLASS 900', "6IN"),
    ("BALL VALVE CLASS 150 NPS 2X1.5", "2IN X 1.5IN"),
    ("BALL VALVE CLASS 150 NPS1X3/4", "1IN X 3/4IN"),
    # the length next to a size is not the size
    ('STUD BOLT Ø 5/8" L=100', "5/8IN"),
    ("Stud Bolt Ø7/8'' Lgh. 120mm", "7/8IN"),
    ('2" System Retriever with 457mm (18") stroke (250barg)', "2IN"),
    ('Fire Hydrant with 5" Storz Pumper Connection\nInlet: 6" Flanged', "6IN"),
    # millimetres, only without an inch size
    ("DISCONNECTING LINK TINNED\nSIZE: 125 x 100 x 90 MM", "125X100X90MM"),
    ("EARTH BARS\nSIZE: 800 x 100 x 90 mm\nBAR SIZE: 31 X 6mm", "800X100X90MM"),
    ("CABINET\nSize: 816H x 548W x 344Db MM", "816X548X344MM"),
    ("BOX\nDimensions (WxHxD): 480x480x220mm", "480X480X220MM"),
    ("Pit with Lifting Eye, 315 x 315 x 165 (mm) (W x D x H)", "315X315X165MM"),
    ("INDICATING LAMPS-LED - 110V AC, AMBER, 16 MM DIA.", "16MM"),
    ("SIGNAL LAMP BODY-RED 16mm 48-120VAC", "16MM"),
])
def test_size(desc, size):
    assert extract_description_attributes(desc).size == size


@pytest.mark.parametrize("desc", [
    "MAIN SHELL FLANGE- Weldneck thickness-100 mm",
    "BOTTOM DISHED END [2:1 ELLIP.] 8 mm Thk ( Nom.) and 6 mm Thk (Min.)",
    'ROD 18" stroke',
    'COUPON 3" length',
    'Length: 12 1/8"',
    "AC AMMETER 40/1A C:1 48X48 6*In 0-40-240A",
    "DC Bus Bar used in MPS III and MPS IV systems",
    "PACK OF 5 IN SET",
    "O-RING 408,00X 5,00-N-B",
    "GASKET 381/403.5X4.5",
    "Stud Bolt 1/2 L=110",
    "EMERGENCY STOP Ø 22 - MUSHROOM HEAD Ø 40 MM",
    "Groove ball bearing 6305",
    "FLANGE SS316 M10 x 35mm",
    'MODULE "12" SPARE',
    'GASKET 0"',
    "CLASS 150 RF",
    "150LB",
])
def test_size_left_blank(desc):
    assert extract_description_attributes(desc).size is None


@pytest.mark.parametrize("desc, weight", [
    ("9KG ABC Type DCP Extinguishers", "9KG"),
    ("EXTINGUISHER 4.5 kgs", "4.5KG"),
    (NOZZLE, "3.5KG"),
    ('BOX\nGross weight" ca. 20 kg', "20KG"),
    ("ANCHOR\nWeight: 12 lbs", "12LB"),
    ("ANCHOR Weight (kg): 20", "20KG"),
    ("SEAL Weight: 500 g", "500G"),
    ('VALVE 6" 150LB Weight: 45 KG', "45KG"),
])
def test_weight(desc, weight):
    assert extract_description_attributes(desc).weight == weight


@pytest.mark.parametrize("desc", [
    BUTTERFLY,
    'gate valve, (for Gate Valve, 6"-900LB,)',
    'Gate, 2", 150#, ASTM A105N',
    "FLOATING BALL VALVE CLASS-300 RB RF",
    "GLOBE VALVE CLASS 150 NPS 2",
    'DBB valve; 1"- 150; RF',
    "HOSE Working Pressure: 150 PSI",
    "Service Valve seal kit 250barg",
    "TRIM :A216 WCB + STL6#",
    "RELAY DC110V",
    "GAUGE 10 KG/CM2",
    "SLING CAPACITY: 500 KG",
    "“3inch” Strip Weight Loss Coupon",
    "EEBA, ultra-light weight\n200 Bar cylinder",
    "KIT 5 KG AND 9 KG",
])
def test_weight_left_blank(desc):
    assert extract_description_attributes(desc).weight is None


@pytest.mark.parametrize("desc, type_", [
    (NOZZLE, "FIXED ORIFICE"),
    ("NOZZLE Type: Fixed; Material: Pyrolite", "FIXED"),
    ("NOZZLE Type: Fixed Orifice Material: Pyrolite", "FIXED ORIFICE"),
    ("JUNCTION BOX\nType: F.FB0.CSX.A08.1.6.B280-Y182427\nVoltage: 32", "F.FB0.CSX.A08.1.6.B280-Y182427"),
    ("CABINET,\nType: Self-Standing, Single door type\nAmbient: 84", "SELF-STANDING, SINGLE DOOR TYPE"),
    ("SCBA\nTYPE : compressed air.\nCapacity: 6", "COMPRESSED AIR"),
])
def test_type(desc, type_):
    assert extract_description_attributes(desc).type == type_


@pytest.mark.parametrize("desc", [
    BUTTERFLY,
    '4" CHECK VALVE, SWING TYPE, FLGD',
    "Spare GASKET for Y-TYPE STRAINER NPS 12",
    "DIAPHRAGM SEAL (CAPILLARY TYPE)",
    "TRIM: SS 316 TYPE 3.1",
    "EC-Type-Examination Certificate: PTB 07",
    "Gate Valve, OS & Y Type Flanged End",
    "VALVE Connection type: Flanged",
    "NOZZLE\nType:\nMaterial: Steel",
])
def test_type_left_blank(desc):
    assert extract_description_attributes(desc).type is None


@pytest.mark.parametrize("desc", [None, "", "   ", 6305, 12.5, "18421", "\n"])
def test_empty_or_numeric_description(desc):
    assert extract_description_attributes(desc) == (None, None, None)


def test_very_long_description_is_fast():
    start = time.perf_counter()
    for chunk in ("1 X ", "1", " ", "TYPE ", "WEIGHT ", "1 1/", "A X 1,"):
        extract_description_attributes(chunk * (20000 // len(chunk)))
    assert time.perf_counter() - start < 5


def test_columns_follow_description_and_have_metadata():
    i = OUTPUT_COLS.index("DESCRIPTION OF PARTS")
    assert OUTPUT_COLS[i + 1:i + 5] == ["SIZE", "WEIGHT", "TYPE", "NEW DESCRIPTION OF PARTS"]
    assert all(c in COLUMN_METADATA for c in ("SIZE", "WEIGHT", "TYPE"))


def test_pipeline_step_changes_only_the_three_cells():
    rows = [
        row_from_dict({"tag_no": "T-1", "item_num": 1, "desc": NOZZLE, "new_desc": "X"}),
        row_from_dict({"tag_no": "T-1", "item_num": 2, "desc": None}),
    ]
    before = [list(r) for r in rows]
    _apply_description_attributes(rows)
    cols = [CI["SIZE"], CI["WEIGHT"], CI["TYPE"]]
    assert [rows[0][c] for c in cols] == ["2-1/2IN", "3.5KG", "FIXED ORIFICE"]
    assert [rows[1][c] for c in cols] == [None, None, None]
    for old, new in zip(before, rows):
        assert all(old[i] == new[i] for i in range(len(old)) if i not in cols)
