"""Reads the KiCad netlist. No dependencies, so KiCad's own Python can use it too."""

import re


def parse_sexpr(text):
    tokens = re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+', text)
    stack, current = [], []
    for tok in tokens:
        if tok == "(":
            stack.append(current)
            current = []
        elif tok == ")":
            done = current
            current = stack.pop()
            current.append(done)
        else:
            current.append(tok[1:-1] if tok[0] == '"' else tok)
    return current[0]


def find(node, key):
    return [n for n in node if isinstance(n, list) and n and n[0] == key]


def load_components(path):
    """-> {ref: {"name", "value", "footprint", "fields": {...}, "pins": {pin: net}}}"""
    with open(path, encoding="utf-8") as f:
        root = parse_sexpr(f.read())
    parts = {}
    for comp in find(find(root, "components")[0], "comp"):
        ref, value = find(comp, "ref")[0][1], find(comp, "value")[0][1]
        lib, foot = find(comp, "libsource"), find(comp, "footprint")
        fields = {}
        for group in find(comp, "fields"):
            for field in find(group, "field"):
                fields[find(field, "name")[0][1]] = field[2] if len(field) > 2 else ""
        parts[ref] = {"name": find(lib[0], "part")[0][1] if lib else value, "value": value,
                      "footprint": foot[0][1] if foot else "", "fields": fields, "pins": {}}
    for n in find(find(root, "nets")[0], "net"):
        net_name = find(n, "name")[0][1]
        for node in find(n, "node"):
            parts[find(node, "ref")[0][1]]["pins"][find(node, "pin")[0][1]] = net_name
    return parts


def load_netlist(path):
    """-> {ref: (part name, value, {pin: net})}"""
    return {ref: (p["name"], p["value"], p["pins"]) for ref, p in load_components(path).items()}
