"""Hand/deck fixtures with independent parameter-Pointer verification."""
from .movement_fixtures import MovementFixture, call, const, name
from .export_fixtures import resolve_pointer


def literal(value):
    return {"node": "Lit", "value": value}


def select(location):
    return call("SelectMatchingCard", name("tp"), name("filter"), name("tp"),
                const(location), literal(0), literal(1))


def bind(variable, value):
    return {"node": "LocalAssign", "targets": [name(variable)], "values": [value]}


class TransferFixture(MovementFixture):
    def transfers(self):
        return [a for a in self.atoms if a["atom_type"] in ("SEND_TO_HAND", "SEND_TO_DECK")]

    def assert_transfer(self, script, atom):
        source = resolve_pointer(script, atom["site"])
        fields = {"target_expr": 0, "recipient_expr": 1, "reason_expr": 2}
        if atom["atom_type"] == "SEND_TO_DECK":
            fields.update(sequence_expr=2, reason_expr=3)
        for field, index in fields.items():
            self.assertIn(field, atom)
            if index < len(source["args"]):
                self.assertEqual(resolve_pointer(script, atom[field]), source["args"][index])
            else:
                self.assertIsNone(atom[field])
        self.assertIsNone(atom["quantity"])
        self.assertEqual(atom["sub_type"], "")
        for field in ("base_value", "target_owner", "source_locations", "is_self"):
            self.assertNotIn(field, atom)
