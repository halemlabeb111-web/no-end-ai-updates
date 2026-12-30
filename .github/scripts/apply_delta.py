"""Apply a BSDIFF40 patch with only standard-library dependencies."""
import bz2
def off(x):
    if len(x)!=8:raise ValueError("Truncated offset")
    n=int.from_bytes(x,"little")
    return -(n&((1<<63)-1)) if n>>63 else n
def apply(old,patch):
    if patch[:8]!=b"BSDIFF40":raise ValueError("Invalid patch")
    a,b,n=(off(patch[i:i+8]) for i in (8,16,24))
    assert a>=0 and b>=0 and 0<n<100_000_000 and 32+a+b<=len(patch)
    ctrl=bz2.decompress(patch[32:32+a]);diff=bz2.decompress(patch[32+a:32+a+b]);extra=bz2.decompress(patch[32+a+b:])
    out=bytearray(); c=d=e=o=0
    while len(out)<n:
        x,y,z=(off(ctrl[c+i:c+i+8]) for i in (0,8,16));c+=24
        assert x>=0 and y>=0 and len(out)+x+y<=n and d+x<=len(diff) and e+y<=len(extra)
        out.extend((diff[d+i]+(old[o+i] if 0<=o+i<len(old) else 0))&255 for i in range(x))
        d+=x;o+=x
        out.extend(extra[e:e+y]);e+=y;o+=z
    assert len(out)==n
    return bytes(out)
