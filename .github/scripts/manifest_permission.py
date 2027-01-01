"""Add one normal Android networking permission to compiled manifest, preserving existing indices."""
import struct
PERMISSION="android.permission.ACCESS_NETWORK_STATE"

def chunks(data):
    kind,header,size=struct.unpack_from("<HHI",data)
    if kind!=3 or header!=8 or size!=len(data):raise ValueError("invalid binary XML")
    i=header
    while i<len(data):
        t,h,n=struct.unpack_from("<HHI",data,i)
        if n<h or h<8 or i+n>len(data):raise ValueError("invalid XML chunk")
        yield t,h,data[i:i+n]
        i+=n
    if i!=len(data):raise ValueError("invalid XML size")

def pool(chunk):
    t,h,n=struct.unpack_from("<HHI",chunk)
    count,styles,flags,start,st_start=struct.unpack_from("<IIIII",chunk,8)
    if t!=1 or h!=28 or styles or st_start or flags!=0 or start!=h+4*count:raise ValueError("unexpected string pool format")
    offsets=struct.unpack_from("<"+"I"*count,chunk,h)
    texts=[]
    for off in offsets:
        pos=start+off;length=struct.unpack_from("<H",chunk,pos)[0]
        if length>=0x8000:raise ValueError("long string")
        texts.append(chunk[pos+2:pos+2+length*2].decode("utf-16le"))
    return texts,offsets,start

def permissions(data):
    parts=list(chunks(data));strings,_,_=pool(parts[0][2]);result=[]
    for t,h,p in parts:
        if t==0x102:
            ns,name=struct.unpack_from("<II",p,16)
            if strings[name]!="uses-permission":continue
            attr_start,attr_size,count=struct.unpack_from("<HHH",p,24)
            for j in range(count):
                nsp,nm,raw,typ,val=struct.unpack_from("<IIIII",p,16+attr_start+j*attr_size)
                if strings[nm]=="name" and strings[nsp]=="http://schemas.android.com/apk/res/android" and typ==0x03000008:
                    result.append(strings[val])
    return result

def add_network_permission(data):
    if PERMISSION in permissions(data):return data
    sections=list(chunks(data));original=sections[0][2]
    strings,offsets,start=pool(original)
    assert PERMISSION not in strings
    idx=len(strings);raw=original[start:]
    new_value=struct.pack("<H",len(PERMISSION))+PERMISSION.encode("utf-16le")+b"\0\0"
    string_data=raw+new_value
    string_data+=b"\0"*((-len(string_data))%4)
    new_pool=struct.pack("<HHI",1,28,28+4*(idx+1)+len(string_data))+struct.pack("<IIIII",idx+1,0,0,28+4*(idx+1),0)+struct.pack("<"+"I"*(idx+1),*offsets,len(raw))+string_data
    out=[new_pool];added=False
    for i,(t,h,p) in enumerate(sections[1:],1):
        out.append(p)
        if t!=0x102 or added:continue
        ns,name=struct.unpack_from("<II",p,16)
        if strings[name]!="uses-permission":continue
        attr_start,attr_size,count=struct.unpack_from("<HHH",p,24)
        assert count==1 and attr_size==20
        at=16+attr_start
        nsp,nm,raw,typ,val=struct.unpack_from("<IIIII",p,at)
        assert strings[nm]=="name" and strings[val]=="android.permission.INTERNET"
        next_t,_,end=sections[i+1]
        assert next_t==0x103 and struct.unpack_from("<I",end,20)[0]==name
        node=bytearray(p);struct.pack_into("<I",node,at+8,idx);struct.pack_into("<I",node,at+16,idx)
        # Existing start/end pair is completed in the normal iteration. Insert new pair immediately after it.
        out.append(end);out.append(bytes(node));added=True
    # We inserted the existing end node before the clone; next original iteration end closes the clone.
    assert added
    body=b"".join(out);new=struct.pack("<HHI",3,8,len(body)+8)+body
    assert permissions(new)==permissions(data)[:1]+[PERMISSION]+permissions(data)[1:]
    return new
