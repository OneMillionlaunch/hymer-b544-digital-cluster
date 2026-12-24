import pcbnew, sys, re
from collections import Counter
b=pcbnew.LoadBoard(sys.argv[1]); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)
pcbnew.WriteDRCReport(b, sys.argv[1]+'.drc.txt', pcbnew.EDA_UNITS_MILLIMETRES, True)
t=open(sys.argv[1]+'.drc.txt').read()
print(re.findall(r'\*\* Found .*',t)); print(Counter(re.findall(r'^\[(\w+)\]', t, re.M)).most_common())
