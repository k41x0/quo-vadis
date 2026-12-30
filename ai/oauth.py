"""OpenAI's official local open-source Sign in with ChatGPT OAuth flow."""
import base64
import hashlib
import hmac
import re
import secrets
from time import time
from urllib.parse import urlencode, parse_qs, urlsplit
from uuid import uuid4

from . import (AIError, LOCK, NATIVE, account, discover, fields, read_store,
               request, require, secret, string, write_store)

AUTH = "https://auth.openai.com"
RESOURCE = "https://api.openai.com/v1"
SCOPES = "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct"
PLAN = {"resource.invoke","chatgpt.tokens.use.direct","offline_access"}
PENDING = {}
CLIENT = re.compile(r"[A-Za-z0-9_-]{1,200}")


def available():
    try:
        import jwt
        import cryptography
        return bool(jwt and cryptography)
    except ImportError:
        return False


def expiry():
    for k,v in list(PENDING.items()):
        if v["expires"] < time():
            del PENDING[k]


def cancel_account(ident):
    for k,v in list(PENDING.items()):
        if v["account"]==ident:
            del PENDING[k]


def start(data, payload, port):
    fields(payload, (), ("id",))
    require(available(),"Instal dependensi login resmi (requirements-ai-login.txt).",503)
    expiry()
    ident=payload.get("id")
    if ident:
        a=account(data,ident)
        require(a["connector"]=="chatgpt","Login ini hanya untuk akun ChatGPT.")
        cancel_account(ident)
        client=a["client_id"]
        revision=a["revision"]
    else:
        require(len(data["accounts"])<50,"Batas profil AI tercapai.")
        client="dynamic_agent_client";revision=None
    require(len(PENDING)<8,"Terlalu banyak percobaan login. Tunggu atau selesaikan login sebelumnya.",429)
    write_store(data) # Persist the stable host identifier before opening auth.
    state=secrets.token_urlsafe(32);nonce=secrets.token_urlsafe(32);verifier=secrets.token_urlsafe(48)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    redirect=f"http://127.0.0.1:{port}/auth/callback"
    params={"client_id":client,"ext_agent_host_id":data["host_id"],"response_type":"code",
            "redirect_uri":redirect,"scope":SCOPES,"resource":RESOURCE,"state":state,
            "nonce":nonce,"code_challenge_method":"S256","code_challenge":challenge}
    if not ident:
        params["agent_name_hint"]="Quo Vadis"
    PENDING[state]={"account":ident,"revision":revision,"client":client,"nonce":nonce,"verifier":verifier,
                    "redirect":redirect,"expires":time()+600}
    return {"authorize_url":AUTH+"/api/accounts/authorize?"+urlencode(params)}


def metadata(port):
    doc=request(AUTH,"/.well-known/openid-configuration", port,official=True)
    require(doc.get("issuer")==AUTH,"Metadata login tidak valid.",502)
    return doc


def auth_path(uri):
    u=urlsplit(uri)
    require(u.scheme=="https" and u.netloc=="auth.openai.com" and not u.query and not u.fragment
            and re.fullmatch(r"/[A-Za-z0-9_./-]+",u.path)
            and not any(i in ("",".","..") for i in u.path[1:].split("/")),
            "Endpoint OAuth tidak terverifikasi.",502)
    return u.path


def validate_id(raw, client, nonce, port):
    import jwt
    try:
        jwks=request(AUTH,auth_path(metadata(port)["jwks_uri"]),port,official=True)["keys"]
        head=jwt.get_unverified_header(raw)
        require(head.get("alg")=="RS256" and isinstance(head.get("kid"),str),"ID token tidak valid.",401)
        matches=[k for k in jwks if k.get("kid")==head["kid"] and k.get("kty")=="RSA"
                 and k.get("use","sig")=="sig" and k.get("alg","RS256")=="RS256"]
        require(len(matches)==1,"Kunci identitas tidak valid.",401)
        key=jwt.PyJWK.from_dict(matches[0],algorithm="RS256").key
        claims=jwt.decode(raw,key,algorithms=["RS256"],issuer=AUTH,audience=client,
                          options={"require":["iss","sub","aud","exp","nonce"]})
        require(isinstance(claims.get("nonce"),str) and hmac.compare_digest(claims["nonce"],nonce),
                "Nonce login tidak cocok.",401)
        if isinstance(claims["aud"],list) and len(claims["aud"])>1:
            require(claims.get("azp")==client,"Audience login tidak cocok.",401)
        return {"subject":string(claims["sub"],240),"email":string(claims.get("email",claims["sub"]),240)}
    except AIError:
        raise
    except (jwt.PyJWTError, KeyError, TypeError, ValueError, AttributeError):
        raise AIError("ID token tidak dapat diverifikasi.",401) from None


def tokens(response, previous=None):
    require(isinstance(response.get("token_type","Bearer"),str)
            and response.get("token_type","Bearer").lower()=="bearer","Token login tidak valid.",401)
    scope=response.get("scope",previous.get("scope") if previous else "")
    require(isinstance(scope,str) and PLAN <= set(scope.split()),"Izin penggunaan paket ChatGPT tidak diberikan.",403)
    access=secret(response["access_token"])
    refresh=secret(response.get("refresh_token", previous.get("refresh_token") if previous else None))
    duration=response.get("expires_in")
    require(type(duration) is int and 0<duration<=86400, "Masa berlaku token tidak valid.",401)
    return {"access_token":access,"refresh_token":refresh,"scope":scope,"expires_at":time()+duration,
            "id_token":secret(response["id_token"]) if previous is None else previous["id_token"]}


def exchange(payload, port):
    return request(AUTH,"/api/accounts/oauth/token",port,"POST",payload,official=True,form=True)


def callback(query, port):
    with LOCK:
        expiry()
        try:
            params=parse_qs(query,strict_parsing=True,keep_blank_values=True,max_num_fields=12)
            require(all(len(v)==1 for v in params.values()),"Callback login tidak valid.",400)
            state=params["state"][0]
            pending=PENDING.pop(state,None)
            require(pending is not None,"Login kedaluwarsa atau state tidak cocok.",400)
            require("error" not in params,"Login tidak disetujui.",403)
            client=params.get("client_id",[pending["client"]])[0]
            require(CLIENT.fullmatch(client) and client!="dynamic_agent_client","Registrasi login tidak lengkap.",401)
            if pending["account"]:
                require(client==pending["client"],"Client login tidak cocok.",401)
            code=secret(params["code"][0])
            data=read_store()
            if pending["account"]:
                a=account(data,pending["account"])
                require(a["revision"]==pending["revision"],"Profil berubah selama login.",409)
            else:
                require(len(data["accounts"])<50,"Batas profil AI tercapai.")
                require(not any(a.get("client_id")==client for a in data["accounts"]),
                        "Registrasi sudah ada; gunakan login ulang.",409)
            r=exchange({"grant_type":"authorization_code","client_id":client,"code":code,
                        "code_verifier":pending["verifier"],"redirect_uri":pending["redirect"],
                        "resource":RESOURCE},port)
            t=tokens(r)
            identity=validate_id(t["id_token"],client,pending["nonce"],port)
            if pending["account"]:
                require(a["subject"]==identity["subject"],"Identitas akun berbeda; tambah profil baru.",401)
                new=dict(a, tokens=t, connected=True, revision=a["revision"]+1, **identity)
            else:
                ident=uuid4().hex
                new={"id":ident,"name":("ChatGPT · "+identity["email"])[:68]+" · "+ident[:6],"connector":"chatgpt",
                     "base":NATIVE["chatgpt"],"auth":"oauth","connected":True,"revision":1,
                     "client_id":client,"tokens":t,"models":[],"mapping":None,**identity}
            new["models"]=discover(new,port)
            if pending["account"]:
                data["accounts"][data["accounts"].index(a)]=new
            else:
                data["accounts"].append(new)
            write_store(data)
            return new["id"]
        except AIError:
            raise
        except (ValueError,KeyError,TypeError,AttributeError,OverflowError):
            raise AIError("Callback login tidak valid atau layanan tidak dapat diakses.",400) from None


def ensure_token(data,a,port):
    if a["connector"]!="chatgpt":return
    require(a["connected"] and a.get("tokens"),"Login ulang akun ChatGPT.",401)
    previous=a["tokens"]
    if previous["expires_at"]>time()+60:return
    r=exchange({"grant_type":"refresh_token","client_id":a["client_id"],
                "refresh_token":previous["refresh_token"],"resource":RESOURCE},port)
    a["tokens"]=tokens(r,previous)
    write_store(data) # Serialize refresh with the registry lock, preserve rotating token.


def disconnect(a,port):
    confirmed=None
    if a.get("tokens"):
        try:
            path=auth_path(metadata(port)["revocation_endpoint"])
            request(AUTH,path,port,"POST",{"token":a["tokens"]["refresh_token"],
                        "token_type_hint":"refresh_token","client_id":a["client_id"]},
                    official=True,form=True,empty=True)
            confirmed=True
        except (AIError,KeyError,TypeError,ValueError,OSError):
            confirmed=False
    a.pop("tokens",None);a["models"]=[];a["connected"]=False
    return confirmed
