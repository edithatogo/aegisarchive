"""Optional explicit schema qualification; no downloads and no certification claim."""
import argparse
import copy
import hashlib
import importlib.metadata
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import motion


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ocel-schema", type=Path, required=True)
    parser.add_argument("--xes-schema", type=Path, required=True)
    args = parser.parse_args()
    from jsonschema import Draft7Validator, FormatChecker
    from lxml import etree
    source = json.loads((ROOT / "fixtures/synthetic.json").read_text())
    events, _ = motion.prepare(source)
    ocel, xes = motion.exports(events)
    json_schema = json.loads(args.ocel_schema.read_bytes())
    Draft7Validator.check_schema(json_schema)
    validator = Draft7Validator(json_schema, format_checker=FormatChecker())
    validator.validate(ocel)
    broken = copy.deepcopy(ocel)
    del broken["events"]
    assert not validator.is_valid(broken), "negative OCEL control was accepted"
    xml_parser = etree.XMLParser(resolve_entities=False, no_network=True)
    schema = etree.XMLSchema(etree.parse(str(args.xes_schema), xml_parser))
    log = etree.fromstring(xes, xml_parser)
    schema.assertValid(log)
    del log.attrib["xes.version"]
    assert not schema.validate(log), "negative XES control was accepted"
    print(json.dumps({"status": "passed", "scope": "one synthetic fixture, positive and negative schema controls; not certification", "ocel_schema_sha256": hashlib.sha256(args.ocel_schema.read_bytes()).hexdigest(), "xes_schema_sha256": hashlib.sha256(args.xes_schema.read_bytes()).hexdigest(), "jsonschema_version": importlib.metadata.version("jsonschema"), "lxml_version": importlib.metadata.version("lxml")}, sort_keys=True))


if __name__ == "__main__":
    main()
