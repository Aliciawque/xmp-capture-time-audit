import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
CLI=[sys.executable,"-B",str(ROOT/"xmp_capture_time_audit.py")]
EXPECTED="2026-07-05T04:30:00Z"

def run(xml,path="-",expected=EXPECTED):
    p=subprocess.run(CLI+[path,"--expected",expected],input=xml,capture_output=True,text=True)
    return p.returncode,json.loads(p.stdout) if p.stdout else None

def packet(attr="",element="",desc=""):
    return ('<r:RDF xmlns:r="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
            'xmlns:e="http://ns.adobe.com/exif/1.0/" xmlns:p="http://ns.adobe.com/photoshop/1.0/" '
            'xmlns:f="urn:wrong"> <r:Description r:about="" '+attr+'>'+element+
            '</r:Description>'+desc+'</r:RDF>')

class AuditTests(unittest.TestCase):
    def test_example_paths_and_rollover(self):
        path=ROOT/"examples/match.xmp"
        rc,r=run(None,str(path))
        self.assertEqual((rc,[x["form"] for x in r["values"]],r["conflicting_sidecar_instants"]),
                         (0,["attribute","element"],False))
        self.assertEqual([x["value_utc"] for x in r["values"]],[EXPECTED.replace("Z","+00:00")]*2)

    def test_disagreement_and_negative_delta(self):
        rc,r=run(None,str(ROOT/"examples/conflict.xmp"))
        self.assertEqual((rc,r["conflicting_sidecar_instants"],[x["delta_seconds"] for x in r["values"]]),
                         (1,True,[0,-25200]))

    def test_unknown_offsets_never_convert(self):
        for value in ("2026-07-05T04:30:00","2026-07-05T04:30:00-00:00"):
            rc,r=run(packet('e:DateTimeOriginal="%s"'%value))
            self.assertEqual((rc,r["values"][0]["status"],r["values"][0]["value_utc"]),(1,"offset_unknown",None))

    def test_wrong_namespace_and_absent(self):
        rc,r=run(packet('f:DateTimeOriginal="2026-07-05T04:30:00Z"'))
        self.assertEqual((rc,r["missing_capture_fields"],r["values"]),(1,True,[]))

    def test_invalid_dates_and_precision(self):
        for bad in ("2026-02-30T04:30:00Z","2026-07-05","2026-07-05T04:30:00+00:60"):
            rc,r=run(packet('e:DateTimeOriginal="%s"'%bad))
            self.assertEqual((rc,r["values"][0]["status"]),(1,"unsupported_value"))
        rc,r=run(packet('e:DateTimeOriginal="2026-07-05T04:30:00.000001Z"'))
        self.assertEqual((rc,r["values"][0]["delta_seconds"]),(1,.000001))

    def test_same_field_repeated_compared_not_overwritten(self):
        rc,r=run(packet('e:DateTimeOriginal="2026-07-05T04:30:00Z"',
                        '<e:DateTimeOriginal>2026-07-05T18:31:00+14:00</e:DateTimeOriginal>'))
        self.assertEqual((rc,r["conflicting_sidecar_instants"],len(r["values"])),(1,True,2))

    def test_bad_xml_and_approval(self):
        for xml in ("<oops", "<xml/>",packet(desc='<r:Description r:about="another"/>')):
            self.assertEqual(run(xml)[0],2)
        self.assertEqual(run(packet(),expected="2026-07-05T04:30:00")[0],2)
