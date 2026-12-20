"""Compare supported capture dates in an XMP sidecar with an approved instant."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

LIMIT = 1_000_000
RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
FIELDS = {
    "{http://ns.adobe.com/exif/1.0/}DateTimeOriginal": "exif:DateTimeOriginal",
    "{http://ns.adobe.com/photoshop/1.0/}DateCreated": "photoshop:DateCreated",
}
STAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?P<zone>Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])?"
)

def read(path):
    if path == "-":
        raw = sys.stdin.buffer.read(LIMIT + 1)
    else:
        p = Path(path)
        if not p.is_file():
            raise ValueError("expected a regular .xmp input")
        with p.open("rb") as f:
            raw = f.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("XML input exceeds 1 MB")
    text = raw.decode("utf-8-sig")
    if re.search(r"<!\s*(DOCTYPE|ENTITY)\b", text, re.I):
        raise ValueError("DTD declarations are unsupported")
    return text

def stamp(text):
    match = STAMP.fullmatch(text)
    if not match:
        return "unsupported_value", None
    zone = match["zone"]
    try:
        value = datetime.fromisoformat(text[:-1] + "+00:00" if zone == "Z" else text)
        if zone is None or zone == "-00:00":
            return "offset_unknown", None
        return "qualified", value.astimezone(timezone.utc)
    except (ValueError,OverflowError):
        return "unsupported_value", None

def values(xml):
    root = ET.fromstring(xml)
    rdfs = list(root.iter(RDF + "RDF"))
    if len(rdfs) != 1:
        raise ValueError("expected one rdf:RDF packet")
    descriptions = rdfs[0].findall(RDF + "Description")
    if descriptions:
        if any((RDF+"ID") in d.attrib or (RDF+"nodeID") in d.attrib for d in descriptions):
            raise ValueError("named or blank RDF nodes beyond rdf:about are outside scope")
        subjects = {d.get(RDF+"about","") for d in descriptions}
        if len(subjects) != 1:
            raise ValueError("multiple RDF subjects are outside scope")
    for i, desc in enumerate(descriptions,1):
        for tag, canonical in FIELDS.items():
            if tag in desc.attrib:
                yield canonical, i, "attribute", desc.attrib[tag].strip()
            for node in desc.findall(tag):
                if len(node) or node.attrib:
                    raise ValueError(f"expected a simple literal for {canonical}")
                yield canonical, i, "element", (node.text or "").strip()

def audit(xml, expected):
    rows = []
    distinct_instants = set()
    for key,description,form,raw in values(xml):
        status, value = stamp(raw)
        if value is not None:
            distinct_instants.add(value)
            status = "match" if value == expected else "mismatch"
        rows.append({"field":key,"description":description,"form":form,
                     "status":status,"value_utc":value.isoformat() if value else None,
                     "delta_seconds":(value-expected).total_seconds() if value else None})
    return {"pass":bool(rows) and all(row["status"]=="match" for row in rows),
            "expected_utc":expected.isoformat(),
            "missing_capture_fields":not rows,
            "conflicting_sidecar_instants":len(distinct_instants)>1,
            "values":rows}

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sidecar",help=".xmp path or - for standard input")
    p.add_argument("--expected",required=True,help="independently approved offset-qualified ISO date-time")
    args = p.parse_args(argv)
    try:
        status, approved = stamp(args.expected)
        if status != "qualified":
            raise ValueError("--expected needs a valid time and a known numeric offset or Z")
        result = audit(read(args.sidecar),approved)
    except (ValueError,OSError,ET.ParseError) as exc:
        print(f"Invalid input: {exc}",file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2))
    return int(not result["pass"])

if __name__ == "__main__":
    raise SystemExit(main())
