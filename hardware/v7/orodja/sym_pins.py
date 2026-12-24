"""Izpiše nožice simbolov (številka -> ime) iz datoteke KiCad (.kicad_sym ali lib_symbols v .kicad_sch)."""
import re, sys, json
def pins(path, name_re):
    t = open(path, encoding='utf-8').read()
    out = {}
    # razdeli po simbolih najvišje ravni: poišči '(symbol "IME"' in vzemi do naslednjega simbola iste ravni (preprosto: do naslednjega '(symbol "' brez '_' podsimbola)
    for m in re.finditer(r'\(symbol "([^"]+)"', t):
        nm = m.group(1)
        if not re.search(name_re, nm): continue
        start = m.end()
        nxt = re.search(r'\n\s*\(symbol "(?![^"]*_\d+_\d+")', t[start:])
        blk = t[start: start + (nxt.start() if nxt else len(t))]
        for pm in re.finditer(r'\(pin \S+ \S+.*?\(name "([^"]*)".*?\(number "([^"]*)"', blk, re.S):
            out[pm.group(2)] = pm.group(1)
    return out
if __name__ == '__main__':
    p = pins(sys.argv[1], sys.argv[2]); print(len(p)); json.dump(p, open(sys.argv[3], 'w'), indent=0)
