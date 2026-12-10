#!/usr/bin/env python3
"""Convert the supplied yellow-background portrait into real ASCII characters.
Requires Pillow and numpy. The daily SVG renderer does not require either.
Usage: python scripts/make_portrait.py path/to/photo.webp
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
img=Image.open(sys.argv[1]).convert('RGB')
a=np.array(img,dtype=float)
r,g,b=a.transpose(2,0,1)
# Remove saturated golden studio backdrop, retain the warmer skin highlights.
mask=~((r>175)&(g>115)&(b<0.58*g)&(g>0.67*r))
# Retain a small floor of light in the darkest hair and sweater so silhouette is visible.
lum=(.299*r+.587*g+.114*b)/255
val=np.where(mask, .07+.88*np.clip(lum*1.35,0,1)**.78, 0)
# Tight crop around subject, retaining the original side profile.
val=val[80:1254,265:1160]
cols=136; rows=102
sample=np.array(Image.fromarray(np.uint8(val*255)).resize((cols,rows),Image.Resampling.LANCZOS),dtype=float)/255
# Ordered character ramp: spaces are actual background, light glyphs form dark hair.
ramp=' .,:;irsXA253hMHGS#9B&@'
lines=[''.join(ramp[min(len(ramp)-1,int(v*(len(ramp)-1)+.5))] for v in row).rstrip() for row in sample]
(ROOT/'assets/portrait.txt').write_text('\n'.join(lines)+'\n')
