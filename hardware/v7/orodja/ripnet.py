import pcbnew, sys
b=pcbnew.LoadBoard(sys.argv[1]); nets=set(sys.argv[3].split(','))
rm=[t for t in b.GetTracks() if t.GetNetname() in nets and not t.IsLocked()]
for t in rm: b.Remove(t)
pcbnew.SaveBoard(sys.argv[2],b); print('odstranjeno',len(rm))
