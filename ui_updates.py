"""Public GitHub feeds, scoped to separate Qt/Windows release channels."""
from dataclasses import dataclass
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import shutil
import socket
import ssl
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

REPO = "Saliall/mbr-tracker"
EXE = "MBRTrackerUI.exe"
PREFIX = "mbr-ui-v"
FEED = f"https://api.github.com/repos/{REPO}/releases?per_page=30"
TEST_FEED = f"https://api.github.com/repos/{REPO}/releases?per_page=100"
TEST_MANIFEST = f"https://raw.githubusercontent.com/{REPO}/development/test-channel/docs/test-channel/update-feed.json"
MAX_ASSET = 600 * 1024**2
HOSTS = {"api.github.com", "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}
CHANNELS = {"alpha": re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)-alpha\.([1-9][0-9]*)(?:\.([1-9][0-9]*))?"),
            "test": re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)-beta\.([1-9][0-9]*)-test\.([1-9][0-9]*)")}
RELEASE_NAMES = {"alpha": (PREFIX, EXE), "test": ("mbr-ui-test-v", "MBRTrackerTest.exe")}


class UpdateError(RuntimeError):
    """Stable error code, rendered in the caller's language."""
    def __init__(self,code,detail=None):
        super().__init__(code)
        self.detail=detail


@dataclass(frozen=True)
class Release:
    version: str
    notes: str
    size: int
    digest: str
    url: str


def key(version, channel="alpha"):
    pat = CHANNELS.get(channel)
    m = pat.fullmatch(version) if pat and isinstance(version,str) and len(version)<=64 else None
    return tuple(int(x or 0) for x in m.groups()) if m else None


def channel_for(version):
    return next((channel for channel in CHANNELS if key(version, channel) is not None), None)


def compatible_versions(old, new):
    channel = channel_for(old)
    return channel is not None and channel == channel_for(new)


def asset_url(version, channel):
    prefix, name = RELEASE_NAMES[channel]
    return f"https://github.com/{REPO}/releases/download/{prefix}{version}/{name}"


def select_release(data, current, channel="alpha"):
    cv = key(current,channel)
    if cv is None or not isinstance(data,list):
        raise UpdateError("metadata")
    choices = []
    prefix, exe = RELEASE_NAMES[channel]
    for row in data:
        if not isinstance(row,dict) or row.get("draft") is not False or row.get("prerelease") is not True:
            continue
        tag = row.get("tag_name")
        if not isinstance(tag,str) or not tag.startswith(prefix):
            continue
        version = tag[len(prefix):]
        v = key(version,channel)
        if not v or v<=cv:
            continue
        assets = row.get("assets")
        if not isinstance(assets,list):
            continue
        matching = [a for a in assets if isinstance(a,dict) and a.get("name")==exe]
        if len(matching)!=1:
            continue
        asset=matching[0]
        size=asset.get("size")
        digest=asset.get("digest")
        expected=asset_url(version,channel)
        if (asset.get("browser_download_url")!=expected or type(size) is not int or
            not 2 <= size <= MAX_ASSET or asset.get("state")!="uploaded" or
            not isinstance(digest,str) or not re.fullmatch(r"sha256:[0-9a-f]{64}",digest)):
            continue
        body=row.get("body")
        choices.append((v,Release(version,body[:3000] if isinstance(body,str) else "",size,digest[7:],expected)))
    return max(choices,key=lambda pair:pair[0])[1] if choices else None


def trusted_url(url, hosts):
    try:
        p=urlsplit(url)
        return p.scheme=="https" and p.hostname in hosts and p.username is None and p.password is None and p.port in (None,443)
    except ValueError:
        return False


class StrictRedirect(HTTPRedirectHandler):
    def __init__(self,hosts):
        self.hosts=hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not trusted_url(newurl,self.hosts):
            raise UpdateError("source")
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def open_https(url):
    # Metadata cannot be redirected from the GitHub API to a different source.
    metadata=url in (FEED,TEST_FEED,TEST_MANIFEST)
    hosts={"raw.githubusercontent.com"} if url==TEST_MANIFEST else {"api.github.com"} if metadata else HOSTS-{"api.github.com"}
    if not trusted_url(url,hosts):
        raise UpdateError("source")
    headers={"User-Agent":"MBRTrackerUI-Alpha-Updater",
             "Accept":"application/vnd.github+json" if metadata else "application/octet-stream"}
    if url==TEST_MANIFEST:
        headers["Accept"]="application/json"
        headers["Cache-Control"]="no-cache"
    return build_opener(StrictRedirect(hosts)).open(Request(url,headers=headers),timeout=20 if url in (TEST_FEED,TEST_MANIFEST) else 10)


def network_detail(error, phase):
    """Only allowlisted status/errno fields; never log auth, proxy URLs or bodies."""
    result={"phase":phase,"kind":"network"}
    if isinstance(error,HTTPError):
        result["http_status"]=error.code
        headers=error.headers or {}
        for name,keyname in (("X-RateLimit-Limit","limit"),("X-RateLimit-Remaining","remaining"),("X-RateLimit-Reset","reset_utc"),("Retry-After","retry_after_seconds")):
            value=headers.get(name)
            if isinstance(value,str) and value.isascii() and value.isdigit() and len(value)<=12:
                result[keyname]=int(value)
        result["kind"]="rate_limit" if error.code==429 or (error.code==403 and result.get("remaining")==0) else "http"
        return result
    reason=error.reason if isinstance(error,URLError) else error
    if isinstance(reason,ssl.SSLCertVerificationError):
        result["kind"]="tls_certificate"
    elif isinstance(reason,ssl.SSLError):
        result["kind"]="tls"
    elif isinstance(reason,socket.gaierror):
        result["kind"]="dns"
    elif isinstance(reason,(TimeoutError,socket.timeout)):
        result["kind"]="timeout"
    elif isinstance(reason,ConnectionError):
        result["kind"]="connection"
    elif isinstance(reason,HTTPException):
        result["kind"]="http_transport"
    else:
        result["kind"]="network"
    for name in ("errno","winerror","verify_code"):
        value=getattr(reason,name,None)
        if type(value) is int:result[name]=value
    return result


def check(current, *, opener=open_https, channel="alpha"):
    try:
        limit=4*1024**2 if channel=="test" else 1024**2
        with opener(TEST_FEED if channel=="test" else FEED) as response:
            data=response.read(limit+1)
        if len(data)>limit:
            raise UpdateError("metadata")
        return select_release(json.loads(data),current,channel)
    except (OSError,HTTPException) as exc:
        # Even a public API can be offline, rate-limited, or become private.
        raise UpdateError("network",network_detail(exc,"github_api") if channel=="test" else None) from exc
    except (ValueError, RecursionError) as exc:
        raise UpdateError("metadata") from exc


def check_test_channel(current, *, opener=open_https):
    """Canonical small Test feed. Never turn two failures into 'current'."""
    try:
        with opener(TEST_MANIFEST) as response:
            data=response.read(32769)
        if len(data)>32768:raise ValueError("manifest too large")
        row=json.loads(data)
        version=row.get("version")
        digest=row.get("sha256")
        size=row.get("size")
        v,cv=key(version,"test"),key(current,"test")
        if (row.get("schema")!=1 or row.get("channel")!="test" or not v or not cv
            or not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{64}",digest)
            or type(size) is not int or not 2<=size<=MAX_ASSET or v<cv):
            raise ValueError("invalid or stale manifest")
        if v==cv:return None
        return Release(version,"Test channel / GitHub",size,digest,asset_url(version,"test"))
    except (OSError,HTTPException) as exc:
        failed=network_detail(exc,"test_manifest")
    except (ValueError,TypeError,AttributeError,RecursionError,UpdateError):
        failed={"phase":"test_manifest","kind":"invalid_manifest"}
    # Public API is still independently usable if the manifest host fails.
    # No authentication, TLS bypass or rate-limit retry loop.
    try:
        return check(current,opener=opener,channel="test")
    except UpdateError as exc:
        detail=dict(exc.detail or {"phase":"github_api","kind":"invalid_metadata"})
        detail["manifest_failure"]=failed
        raise UpdateError(str(exc),detail) from exc


def file_digest(path):
    with open(path,"rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def download(release, directory, emit=lambda event:None, *, opener=open_https, cancelled=lambda:False, channel="alpha"):
    if (not key(release.version,channel) or not re.fullmatch(r"[a-f0-9]{64}",release.digest) or
        not 2<=release.size<=MAX_ASSET or
        release.url!=asset_url(release.version,channel)):
        raise UpdateError("metadata")
    directory=Path(directory)
    temporary=None
    try:
        directory.mkdir(parents=True,exist_ok=True)
        if shutil.disk_usage(directory).free < release.size+32*1024**2:
            raise UpdateError("space")
        final=directory/f"{release.version}-{release.digest}.exe"
        if final.is_file() and final.stat().st_size==release.size and file_digest(final)==release.digest:
            emit({"received":release.size,"total":release.size})
            return final
        with tempfile.NamedTemporaryFile(dir=directory,suffix=".part",delete=False) as output:
            temporary=Path(output.name)
            count=0
            digest=hashlib.sha256()
            with opener(release.url) as response:
                while True:
                    if cancelled():
                        raise UpdateError("cancelled")
                    b=response.read(1024**2)
                    if not b:
                        break
                    if count==0 and not b.startswith(b"MZ"):
                        raise UpdateError("integrity")
                    count+=len(b)
                    if count>release.size:
                        raise UpdateError("integrity")
                    output.write(b)
                    digest.update(b)
                    emit({"received":count,"total":release.size})
            if count!=release.size or digest.hexdigest()!=release.digest:
                raise UpdateError("integrity")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary,final)
        return final
    except (OSError,HTTPException) as exc:
        import errno
        raise UpdateError("space" if getattr(exc,"errno",None)==errno.ENOSPC else "download",network_detail(exc,"download") if channel=="test" else None) from exc
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
