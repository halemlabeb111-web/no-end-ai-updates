import base64,hashlib,json,re
N=4535802132816743274171192108397959976316937880291655533111659598388344938599936014009778115380147541703952489081984939628758946257746554906123362616565606725474467129755497761069406803994122465712975681930349995472236633535444200157579938488032084475876011449074435427759272268766741822850409497268824449496662829864688261044333851064237293068668368609330792316567580045706079661279621663855872960426897144127243406059340599375011737181185235499763672767246082456258287859796026686097317099513579893856204865586743984059413171204173461497483621035667648910082871355852116769412776084651987524998250768118284921731928525061029123220099541637483790538054069415011748121209954983374881694030309760730448068379672884323193722023391674796447466510431734054662922736587060764007454773119247097974437829549062538053323604202902183492400592980372645750149923748961978057587513676264021805925008598603136622501852299022273793518063117
E=65537
SHA_PREFIX=bytes.fromhex("3031300d060960864801650304020105000420")
def version(s):
    if not isinstance(s,str) or not re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}",s):raise ValueError("Invalid version")
    return tuple(map(int,s.split(".")))
def rsa_verify(payload,sig,n=N,e=E):
    k=(n.bit_length()+7)//8
    if len(sig)!=k:return False
    value=int.from_bytes(sig,"big")
    if value>=n:return False
    decoded=pow(value,e,n).to_bytes(k,"big")
    tail=SHA_PREFIX+hashlib.sha256(payload).digest()
    expected=b"\0\1"+b"\xff"*(k-len(tail)-3)+b"\0"+tail
    return decoded==expected
def verify_manifest(raw,verifier=rsa_verify):
    if len(raw)>65536:raise ValueError("Manifest too large")
    out=json.loads(raw);payload=base64.b64decode(out["payload"],validate=True);sig=base64.b64decode(out["signature"],validate=True)
    if not verifier(payload,sig):raise ValueError("Invalid release signature")
    m=json.loads(payload);version(m["version"])
    if m.get("schema")!=1:raise ValueError("Unsupported manifest")
    for platform,ext in (("windows","zip"),("android","apk")):
        a=m[platform];expected=f"No-End-AI-{platform.capitalize()}-{m['version']}-Local.{ext}"
        if a["name"]!=expected or type(a["size"]) is not int or not 0<a["size"]<=100_000_000 or not re.fullmatch("[a-f0-9]{64}",a["sha256"]):raise ValueError("Invalid release asset")
    if type(m["android"]["versionCode"]) is not int or m["android"]["versionCode"]<=0:raise ValueError("Invalid Android version code")
    return m
