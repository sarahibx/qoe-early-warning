"""Read members of a remote zip archive with HTTP range requests (no full download). Used by R2 when the MMSys 2024
emulated dataset (8 GB) cannot be downloaded in full; standard library only."""
import io
import time
import urllib.request


class HttpRangeFile(io.RawIOBase):
    def __init__(self, url, retries=5):
        self.url, self.pos, self.retries = url, 0, retries
        req = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(req, timeout=60) as r:
            self.size = int(r.headers["Content-Length"])

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        if n == 0 or self.pos >= self.size:
            return b""
        end = min(self.size, self.pos + n) - 1
        for k in range(self.retries):
            try:
                req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
                with urllib.request.urlopen(req, timeout=300) as r:
                    data = r.read()
                break
            except Exception:
                if k == self.retries - 1:
                    raise
                time.sleep(2 * (k + 1))
        self.pos += len(data)
        return data

    def readinto(self, b):
        data = self.read(len(b))
        b[:len(data)] = data
        return len(data)


def list_members(url):
    """ZipInfo list of a remote archive (reads only the central directory)."""
    import zipfile
    return zipfile.ZipFile(io.BufferedReader(HttpRangeFile(url), buffer_size=1 << 16)).infolist()


def read_member(url, info, retries=5):
    """Bytes of one member with a single range request (thread-safe): local header + compressed data."""
    import struct
    import zlib
    start = info.header_offset
    end = start + 30 + len(info.filename.encode()) + 1024 + info.compress_size
    for k in range(retries):
        try:
            req = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(req, timeout=600) as r:
                raw = r.read()
            break
        except Exception:
            if k == retries - 1:
                raise
            time.sleep(2 * (k + 1))
    assert raw[:4] == b"PK\x03\x04", "not a local file header"
    n, m = struct.unpack("<HH", raw[26:30])
    data = raw[30 + n + m:30 + n + m + info.compress_size]
    if info.compress_type == 0:
        return data
    if info.compress_type == 8:
        return zlib.decompress(data, -15)
    raise ValueError(f"compression {info.compress_type} not supported")


class CurlRangeFile(HttpRangeFile):
    """Same as HttpRangeFile, but each range is fetched by the system curl (operating-system certificate store), for
    servers whose certificate chain Python's own store does not verify (W6)."""

    def __init__(self, url, retries=5):
        import re
        import subprocess
        self.url, self.pos, self.retries, self._sp = url, 0, retries, subprocess
        head = subprocess.run(["curl", "-sIL", url], capture_output=True, text=True, check=True).stdout
        self.size = int(re.findall(r"(?i)content-length:\s*(\d+)", head)[-1])

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        if n == 0 or self.pos >= self.size:
            return b""
        end = min(self.size, self.pos + n) - 1
        for k in range(self.retries):
            data = self._sp.run(["curl", "-sfL", "-r", f"{self.pos}-{end}", self.url], capture_output=True).stdout
            if len(data) == end - self.pos + 1:
                break
            if k == self.retries - 1:
                raise IOError(f"range {self.pos}-{end}: got {len(data)} bytes")
            time.sleep(2 * (k + 1))
        self.pos += len(data)
        return data
