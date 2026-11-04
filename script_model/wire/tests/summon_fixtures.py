"""Summon fixtures and independent argument-Pointer checks."""
from .movement_fixtures import MovementFixture, call, const, name
from .transfer_fixtures import literal
from .export_fixtures import resolve_pointer

FIELDS = ("target", "summon_type", "summoning_player", "recipient",
          "nocheck", "nolimit", "position", "zone")


def summon(method="SpecialSummonStep", target=None, zone=None):
    if method == "SpecialSummonComplete":
        return call(method)
    args = [target if target is not None else name("tc"), const("SUMMON_TYPE_SPECIAL"),
            name("tp"), {"node": "BinOp", "op": "-", "lhs": literal(1), "rhs": name("tp")},
            literal(False), literal(False), const("POS_FACEUP")]
    if zone is not None:
        args.append(zone)
    return call(method, *args)


class SummonFixture(MovementFixture):
    def protocol(self):
        return self.coverage["special_summon_protocol"]

    def assert_summon(self, script, record):
        source = resolve_pointer(script, record["site"])
        self.assertIsNone(record["quantity"])
        self.assertIsNone(record["successful_summons"])
        self.assertEqual(record["sub_type"], "")
        if record["summon_phase"] == "complete":
            self.assertEqual(record["record_role"], "protocol_event")
        else:
            self.assertEqual(record["record_role"], "action_candidate")
            for i, field in enumerate(FIELDS):
                if i < len(source["args"]):
                    self.assertEqual(resolve_pointer(script, record[field + "_expr"]),
                                     source["args"][i])
                else:
                    self.assertIsNone(record[field + "_expr"])
                    self.assertIsNone(record[field])
        self.assertNotIn("base_value", record)
        self.assertNotIn("source_locations", record)
        self.assertIsNone(self.protocol()["actual_summon_count"])
