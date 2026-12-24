#!/usr/bin/env python3
"""從 out/<id>/stills 挑幾個時間點拼成小圖來看：python3 view.py sq16 /tmp/a.jpg 4 450 0 2.99 5.89 ..."""
import sys,json,os,shutil,subprocess
id,outf,cols,w=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]); want=[float(x) for x in sys.argv[5:]]
ts=json.load(open(f'out/{id}/stills.json')); d='/tmp/_pk'; shutil.rmtree(d,ignore_errors=True); os.makedirs(d)
for i,t in enumerate(want):
    k=min(range(len(ts)),key=lambda j:abs(ts[j]-t)); shutil.copy(f'out/{id}/stills/{k:05d}.jpg',f'{d}/{i:03d}.jpg')
rows=(len(want)+cols-1)//cols
subprocess.run(['ffmpeg','-v','error','-y','-framerate','1','-i',d+'/%03d.jpg','-vf',f'scale={w}:{w*16//9},tile={cols}x{rows}','-frames:v','1','-q:v','3',outf],check=True)
