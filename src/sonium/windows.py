"""The Windows side of the sound: the output devices, the main volume, every app's own volume, and how loud each is.

The audio objects belong to the thread that made them: everything here runs on Sonium's own sound thread (mixer.py),
never on Qt's. The interfaces are declared from Windows' own headers (mmdeviceapi.h, endpointvolume.h, audiopolicy.h,
propsys.h). Choosing the default device uses IPolicyConfig, which Windows does not document but its own sound settings
use; YASB and others use it the same way (see THIRD_PARTY.md). The code is ours.
"""

import ctypes
import ctypes.wintypes
import logging
import os
import re
import struct
import sys
import threading
import zlib
from typing import ClassVar

log = logging.getLogger("sonium")
WINDOWS = sys.platform == "win32"
SKIP = {"taskhostw.exe", "audiodg.exe", "svchost.exe", "shellhost.exe", "shellexperiencehost.exe", "yasb.exe"}  # not apps one would turn down
_com_lock = threading.Lock()
_NAMES: dict[str, str] = {}


def com(sta: bool = False) -> None:
    """Opens COM on the calling thread. comtypes sets up only the thread that imports it first, with the flags it finds then."""
    with _com_lock:
        first = "comtypes" not in sys.modules
        if first:
            sys.coinit_flags = 2 if sta else 0
        import comtypes

        if not first:
            try:
                comtypes.CoInitializeEx(2 if sta else 0)
            except OSError:  # already open on this thread in the other mode: the objects work there too
                pass


def device_kind(name: str) -> dict:
    """Windows names a device 'kind (device)'. For sound cards the kind comes first, for the rest the device's own name:
    'Headphones (Galaxy Buds)' -> Galaxy Buds, 'LG ULTRAGEAR (NVIDIA High Definition Audio)' -> LG ULTRAGEAR."""
    low = name.lower()
    if re.search(r"kulakl|headphone|headset|airpod|buds|earphone|hands-free|kopfh", low):
        kind = "headphones"
    elif re.search(r"hdmi|displayport|monitor|monitör|nvidia|display audio|\btv\b", low):
        kind = "display"
    else:
        kind = "speakers"
    m = re.fullmatch(r"(.*?)\s*\((.+)\)", name)
    if not m:
        return {"kind": kind, "name": name, "detail": ""}
    outer, inner = m.groups()
    card = re.search(r"realtek|high definition|nvidia|\bamd\b|intel|conexant|display audio|usb audio|sound blaster", inner, re.IGNORECASE)
    return {"kind": kind, "name": outer if card else inner, "detail": inner if card else outer}


def program_name(path: str) -> str:
    """The program's description ("Spotify"), or its file name."""
    if path not in _NAMES:
        name = ""
        if WINDOWS and path:
            try:
                v = ctypes.WinDLL("version")
                size = v.GetFileVersionInfoSizeW(path, None)
                data = ctypes.create_string_buffer(size or 1)
                pointer, length = ctypes.c_void_p(), ctypes.c_uint()
                if size and v.GetFileVersionInfoW(path, 0, size, data) and v.VerQueryValueW(data, "\\VarFileInfo\\Translation", ctypes.byref(pointer), ctypes.byref(length)) and length.value >= 4:
                    language, page = ctypes.cast(pointer, ctypes.POINTER(ctypes.c_uint16))[0:2]
                    if v.VerQueryValueW(data, f"\\StringFileInfo\\{language:04x}{page:04x}\\FileDescription", ctypes.byref(pointer), ctypes.byref(length)) and length.value:
                        name = ctypes.wstring_at(pointer, length.value).split("\0")[0].strip()
            except OSError:
                pass
        if not name:
            base = path.replace("\\", "/").rsplit("/", 1)[-1]
            name = base[:-4] if base.lower().endswith(".exe") else base
            name = name[:1].upper() + name[1:] if name else "?"
        _NAMES[path] = name
    return _NAMES[path]


def _interfaces():
    from ctypes import POINTER, c_float, c_int, c_uint32, c_ushort, c_void_p, c_wchar_p
    from ctypes.wintypes import BOOL, DWORD

    import comtypes
    from comtypes import GUID, HRESULT, STDMETHOD, IUnknown

    class PROPERTYKEY(ctypes.Structure):
        _fields_ = (("fmtid", GUID), ("pid", DWORD))

    class PROPVARIANT(ctypes.Structure):
        _fields_ = (("vt", c_ushort), ("r1", c_ushort), ("r2", c_ushort), ("r3", c_ushort), ("value", c_void_p), ("more", c_void_p))

    class IPropertyStore(IUnknown):
        _iid_ = GUID("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")
        _methods_: ClassVar[list] = [
            STDMETHOD(HRESULT, "GetCount", [POINTER(DWORD)]),
            STDMETHOD(HRESULT, "GetAt", [DWORD, POINTER(PROPERTYKEY)]),
            STDMETHOD(HRESULT, "GetValue", [POINTER(PROPERTYKEY), POINTER(PROPVARIANT)]),
        ]

    class IMMDevice(IUnknown):
        _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
        _methods_: ClassVar[list] = [
            STDMETHOD(HRESULT, "Activate", [POINTER(GUID), DWORD, c_void_p, POINTER(POINTER(IUnknown))]),
            STDMETHOD(HRESULT, "OpenPropertyStore", [DWORD, POINTER(POINTER(IPropertyStore))]),
            STDMETHOD(HRESULT, "GetId", [POINTER(c_wchar_p)]),
            STDMETHOD(HRESULT, "GetState", [POINTER(DWORD)]),
        ]

    class IMMDeviceCollection(IUnknown):
        _iid_ = GUID("{0BD7A1BE-7A1A-44DB-8397-CC5392387B5E}")
        _methods_: ClassVar[list] = [
            STDMETHOD(HRESULT, "GetCount", [POINTER(c_uint32)]),
            STDMETHOD(HRESULT, "Item", [c_uint32, POINTER(POINTER(IMMDevice))]),
        ]

    class IMMDeviceEnumerator(IUnknown):
        _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
        _methods_: ClassVar[list] = [
            STDMETHOD(HRESULT, "EnumAudioEndpoints", [c_int, DWORD, POINTER(POINTER(IMMDeviceCollection))]),
            STDMETHOD(HRESULT, "GetDefaultAudioEndpoint", [c_int, c_int, POINTER(POINTER(IMMDevice))]),
            STDMETHOD(HRESULT, "GetDevice", [c_wchar_p, POINTER(POINTER(IMMDevice))]),
        ]

    class IAudioEndpointVolume(IUnknown):
        _iid_ = GUID("{5CDF2C82-841E-4546-9722-0CF74078229A}")
        _methods_: ClassVar[list] = [
            STDMETHOD(HRESULT, "RegisterControlChangeNotify", [c_void_p]),
            STDMETHOD(HRESULT, "UnregisterControlChangeNotify", [c_void_p]),
            STDMETHOD(HRESULT, "GetChannelCount", [POINTER(c_uint32)]),
            STDMETHOD(HRESULT, "SetMasterVolumeLevel", [c_float, POINTER(GUID)]),
            STDMETHOD(HRESULT, "SetMasterVolumeLevelScalar", [c_float, POINTER(GUID)]),
            STDMETHOD(HRESULT, "GetMasterVolumeLevel", [POINTER(c_float)]),
            STDMETHOD(HRESULT, "GetMasterVolumeLevelScalar", [POINTER(c_float)]),
            STDMETHOD(HRESULT, "SetChannelVolumeLevel", [c_uint32, c_float, POINTER(GUID)]),
            STDMETHOD(HRESULT, "SetChannelVolumeLevelScalar", [c_uint32, c_float, POINTER(GUID)]),
            STDMETHOD(HRESULT, "GetChannelVolumeLevel", [c_uint32, POINTER(c_float)]),
            STDMETHOD(HRESULT, "GetChannelVolumeLevelScalar", [c_uint32, POINTER(c_float)]),
            STDMETHOD(HRESULT, "SetMute", [BOOL, POINTER(GUID)]),
            STDMETHOD(HRESULT, "GetMute", [POINTER(BOOL)]),
        ]

    class IAudioMeterInformation(IUnknown):
        _iid_ = GUID("{C02216F6-8C67-4B5B-9D00-D008E73E0064}")
        _methods_: ClassVar[list] = [STDMETHOD(HRESULT, "GetPeakValue", [POINTER(c_float)])]

    class ISimpleAudioVolume(IUnknown):
        _iid_ = GUID("{87CE5498-68D6-44E5-9215-6DA47EF883D8}")
        _methods_: ClassVar[list] = [
            STDMETHOD(HRESULT, "SetMasterVolume", [c_float, POINTER(GUID)]),
            STDMETHOD(HRESULT, "GetMasterVolume", [POINTER(c_float)]),
            STDMETHOD(HRESULT, "SetMute", [BOOL, POINTER(GUID)]),
            STDMETHOD(HRESULT, "GetMute", [POINTER(BOOL)]),
        ]

    class IAudioSessionControl2(IUnknown):  # IAudioSessionControl's methods first, then its own
        _iid_ = GUID("{BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D}")
        _methods_: ClassVar[list] = [
            STDMETHOD(HRESULT, "GetState", [POINTER(c_int)]),
            STDMETHOD(HRESULT, "GetDisplayName", [POINTER(c_wchar_p)]),
            STDMETHOD(HRESULT, "SetDisplayName", [c_wchar_p, POINTER(GUID)]),
            STDMETHOD(HRESULT, "GetIconPath", [POINTER(c_wchar_p)]),
            STDMETHOD(HRESULT, "SetIconPath", [c_wchar_p, POINTER(GUID)]),
            STDMETHOD(HRESULT, "GetGroupingParam", [POINTER(GUID)]),
            STDMETHOD(HRESULT, "SetGroupingParam", [POINTER(GUID), POINTER(GUID)]),
            STDMETHOD(HRESULT, "RegisterAudioSessionNotification", [c_void_p]),
            STDMETHOD(HRESULT, "UnregisterAudioSessionNotification", [c_void_p]),
            STDMETHOD(HRESULT, "GetSessionIdentifier", [POINTER(c_wchar_p)]),
            STDMETHOD(HRESULT, "GetSessionInstanceIdentifier", [POINTER(c_wchar_p)]),
            STDMETHOD(HRESULT, "GetProcessId", [POINTER(DWORD)]),
            STDMETHOD(HRESULT, "IsSystemSoundsSession", []),
        ]

    class IAudioSessionEnumerator(IUnknown):
        _iid_ = GUID("{E2F5BB11-0570-40CA-ACDD-3AA01277DEE8}")
        _methods_: ClassVar[list] = [
            STDMETHOD(HRESULT, "GetCount", [POINTER(c_int)]),
            STDMETHOD(HRESULT, "GetSession", [c_int, POINTER(POINTER(IUnknown))]),
        ]

    class IAudioSessionManager2(IUnknown):  # IAudioSessionManager's two methods first
        _iid_ = GUID("{77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F}")
        _methods_: ClassVar[list] = [
            STDMETHOD(HRESULT, "GetAudioSessionControl", [POINTER(GUID), DWORD, POINTER(c_void_p)]),
            STDMETHOD(HRESULT, "GetSimpleAudioVolume", [POINTER(GUID), DWORD, POINTER(c_void_p)]),
            STDMETHOD(HRESULT, "GetSessionEnumerator", [POINTER(POINTER(IAudioSessionEnumerator))]),
        ]

    class IPolicyConfig(IUnknown):  # undocumented; only the slot order up to SetDefaultEndpoint matters here
        _iid_ = GUID("{F8679F50-850A-41CF-9C72-430F290290C8}")
        _methods_: ClassVar[list] = [
            *(STDMETHOD(HRESULT, name, [c_void_p, c_void_p, c_void_p]) for name in (
                "GetMixFormat", "GetDeviceFormat", "ResetDeviceFormat", "SetDeviceFormat", "GetProcessingPeriod", "SetProcessingPeriod",
                "GetShareMode", "SetShareMode", "GetPropertyValue", "SetPropertyValue")),
            STDMETHOD(HRESULT, "SetDefaultEndpoint", [c_wchar_p, c_int]),
        ]

    return {"comtypes": comtypes, "GUID": GUID, "IUnknown": IUnknown, "PROPERTYKEY": PROPERTYKEY, "PROPVARIANT": PROPVARIANT, "IMMDevice": IMMDevice,
            "IMMDeviceCollection": IMMDeviceCollection, "IMMDeviceEnumerator": IMMDeviceEnumerator, "IAudioEndpointVolume": IAudioEndpointVolume,
            "IAudioMeterInformation": IAudioMeterInformation, "ISimpleAudioVolume": ISimpleAudioVolume, "IAudioSessionControl2": IAudioSessionControl2,
            "IAudioSessionManager2": IAudioSessionManager2, "IAudioSessionEnumerator": IAudioSessionEnumerator, "IPropertyStore": IPropertyStore,
            "IPolicyConfig": IPolicyConfig,
            "CLSID_ENUMERATOR": GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}"), "CLSID_POLICY": GUID("{870AF99C-171D-4F9E-AF0D-E63DF40C2BC9}"),
            "FRIENDLY_NAME": (GUID("{A45C254E-DF1C-4EFD-8020-67D146A850E0}"), 14)}


class Sound:
    """Windows' sound, on the thread that made it. Keys of apps: the program's path in lower case, or "system"."""

    CLSCTX_ALL, RENDER, ACTIVE = 23, 0, 1

    def __init__(self) -> None:
        w = ctypes.wintypes
        self.i = i = _interfaces()
        self.enumerator = i["comtypes"].CoCreateInstance(i["CLSID_ENUMERATOR"], interface=i["IMMDeviceEnumerator"], clsctx=1)
        self.kernel = ctypes.WinDLL("kernel32")
        self.kernel.OpenProcess.argtypes, self.kernel.OpenProcess.restype = [w.DWORD, w.BOOL, w.DWORD], w.HANDLE
        self.kernel.CloseHandle.argtypes = [w.HANDLE]
        self.kernel.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
        self._names: dict[str, str] = {}
        self._exes: dict[int, str] = {}
        self.default_id = ""
        self.volume = self.meter = None
        self.groups: dict[str, dict] = {}
        self.own_pid = os.getpid()

    # --- small helpers ---
    def _text(self, call) -> str:
        text = ctypes.c_wchar_p()
        call(ctypes.byref(text))
        value = text.value or ""
        ctypes.windll.ole32.CoTaskMemFree(ctypes.cast(text, ctypes.c_void_p))
        return value

    def _activate(self, device, interface):
        unknown = ctypes.POINTER(self.i["IUnknown"])()
        device.Activate(ctypes.byref(interface._iid_), self.CLSCTX_ALL, None, ctypes.byref(unknown))
        return unknown.QueryInterface(interface)

    def _name(self, device, key: str) -> str:
        if key not in self._names:  # reading the properties is slow; a device's name does not change
            i, name = self.i, ""
            try:
                store = ctypes.POINTER(i["IPropertyStore"])()
                device.OpenPropertyStore(0, ctypes.byref(store))  # STGM_READ
                fmtid, pid = i["FRIENDLY_NAME"]
                value, wanted = i["PROPVARIANT"](), i["PROPERTYKEY"](fmtid, pid)
                store.GetValue(ctypes.byref(wanted), ctypes.byref(value))
                if value.vt == 31 and value.value:  # VT_LPWSTR
                    name = ctypes.wstring_at(value.value)
                ctypes.windll.ole32.PropVariantClear(ctypes.byref(value))
            except OSError as error:
                log.debug("A device's name could not be read: %s", error)
            self._names[key] = name or "Audio device"
        return self._names[key]

    def _exe(self, pid: int) -> str:
        if pid not in self._exes:
            handle = self.kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            path = ""
            if handle:
                try:
                    text, size = ctypes.create_unicode_buffer(1024), ctypes.wintypes.DWORD(1024)
                    if self.kernel.QueryFullProcessImageNameW(handle, 0, text, ctypes.byref(size)):
                        path = text.value
                finally:
                    self.kernel.CloseHandle(handle)
            if len(self._exes) > 500:
                self._exes.clear()
            self._exes[pid] = path
        return self._exes[pid]

    def _owner(self, pid: int, exe: str) -> str:
        """A browser view inside an app (WebView2) plays for the app that holds it: its sound is that app's."""
        if not exe.lower().endswith("\\msedgewebview2.exe"):
            return exe
        parents = self._parents()
        seen, at = set(), pid
        while at in parents and at not in seen:
            seen.add(at)
            at = parents[at]
            path = self._exe(at)
            if path and not path.lower().endswith("\\msedgewebview2.exe"):
                return path
        return exe

    def _parents(self) -> dict[int, int]:
        """{process: its parent}, from one snapshot of the running processes."""
        class ENTRY(ctypes.Structure):
            _fields_ = [("size", ctypes.wintypes.DWORD), ("usage", ctypes.wintypes.DWORD), ("pid", ctypes.wintypes.DWORD), ("heap", ctypes.c_void_p),
                        ("module", ctypes.wintypes.DWORD), ("threads", ctypes.wintypes.DWORD), ("parent", ctypes.wintypes.DWORD),
                        ("priority", ctypes.c_long), ("flags", ctypes.wintypes.DWORD), ("name", ctypes.c_wchar * 260)]

        k = self.kernel
        k.CreateToolhelp32Snapshot.restype = ctypes.wintypes.HANDLE
        snapshot = k.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
        found: dict[int, int] = {}
        if not snapshot or snapshot == ctypes.wintypes.HANDLE(-1).value:
            return found
        try:
            entry = ENTRY(size=ctypes.sizeof(ENTRY))
            ok = k.Process32FirstW(snapshot, ctypes.byref(entry))
            while ok:
                found[entry.pid] = entry.parent
                ok = k.Process32NextW(snapshot, ctypes.byref(entry))
        finally:
            k.CloseHandle(snapshot)
        return found

    def _devices(self):
        collection = ctypes.POINTER(self.i["IMMDeviceCollection"])()
        self.enumerator.EnumAudioEndpoints(self.RENDER, self.ACTIVE, ctypes.byref(collection))
        count = ctypes.c_uint32()
        collection.GetCount(ctypes.byref(count))
        for n in range(count.value):
            device = ctypes.POINTER(self.i["IMMDevice"])()
            collection.Item(n, ctypes.byref(device))
            yield device

    def _default(self):
        device = ctypes.POINTER(self.i["IMMDevice"])()
        self.enumerator.GetDefaultAudioEndpoint(self.RENDER, 1, ctypes.byref(device))  # eMultimedia
        return device

    # --- what the mixer asks ---
    def devices(self) -> tuple[list[tuple[str, str]], str]:
        """([(id, name)], the default one's id). Opens the main volume and meter again when the default changed."""
        try:
            default = self._default()
        except OSError:  # no output device at all
            self.default_id, self.volume, self.meter = "", None, None
            return [], ""
        key = self._text(default.GetId)
        if key != self.default_id or self.volume is None:
            self.default_id = key
            self.volume = self._activate(default, self.i["IAudioEndpointVolume"])
            self.meter = self._activate(default, self.i["IAudioMeterInformation"])
        found = []
        for device in self._devices():
            device_id = self._text(device.GetId)
            found.append((device_id, self._name(device, device_id)))
        return found, key

    def choose(self, device_id: str) -> None:
        policy = self.i["comtypes"].CoCreateInstance(self.i["CLSID_POLICY"], interface=self.i["IPolicyConfig"], clsctx=1)
        for role in (0, 1):  # eConsole, eMultimedia: what Windows' own sound settings set
            policy.SetDefaultEndpoint(device_id, role)
        self.volume = None  # opened again on the new device

    def master(self) -> dict:
        if self.volume is None:
            return {"volume": -1, "muted": False}
        level, mute = ctypes.c_float(), ctypes.c_int()
        self.volume.GetMasterVolumeLevelScalar(ctypes.byref(level))
        self.volume.GetMute(ctypes.byref(mute))
        return {"volume": round(level.value * 100), "muted": bool(mute.value)}

    def apps(self) -> list[dict]:
        """Every app making sound, its sessions on every device together: the default device's volume is shown."""
        i = self.i
        devices = list(self._devices())
        devices.sort(key=lambda d: self._text(d.GetId) != self.default_id)
        groups: dict[str, dict] = {}
        for order, device in enumerate(devices):
            try:
                manager = self._activate(device, i["IAudioSessionManager2"])
                sessions = ctypes.POINTER(i["IAudioSessionEnumerator"])()
                manager.GetSessionEnumerator(ctypes.byref(sessions))
                count = ctypes.c_int()
                sessions.GetCount(ctypes.byref(count))
            except OSError:  # the device went away just then
                continue
            for n in range(count.value):
                try:
                    unknown = ctypes.POINTER(i["IUnknown"])()
                    sessions.GetSession(n, ctypes.byref(unknown))
                    control = unknown.QueryInterface(i["IAudioSessionControl2"])
                    state = ctypes.c_int()
                    control.GetState(ctypes.byref(state))
                    if state.value == 2:  # expired
                        continue
                    pid = ctypes.wintypes.DWORD()
                    control.GetProcessId(ctypes.byref(pid))
                    system = pid.value == 0 or control.IsSystemSoundsSession() == 0  # S_OK: it is the system sounds
                    if pid.value == self.own_pid:  # the process this runs in (Corium, or Sonium alone): not an app to turn down here
                        continue
                    exe = "" if system else self._owner(pid.value, self._exe(pid.value))
                    if not system and (not exe or exe.rsplit("\\", 1)[-1].lower() in SKIP):
                        continue
                    volume, meter = control.QueryInterface(i["ISimpleAudioVolume"]), control.QueryInterface(i["IAudioMeterInformation"])
                    level, mute = ctypes.c_float(), ctypes.c_int()
                    volume.GetMasterVolume(ctypes.byref(level))
                    volume.GetMute(ctypes.byref(mute))
                except OSError:  # the session closed just then
                    continue
                group = groups.setdefault("system" if system else exe.lower(), {"exe": exe, "volumes": [], "meters": [], "values": []})
                group["volumes"].append(volume)
                group["meters"].append(meter)
                group["values"].append((order, level.value, bool(mute.value)))
        self.groups = groups
        found = []
        for key, group in groups.items():
            first = [v for v in group["values"] if v[0] == group["values"][0][0]]  # the first device it plays on
            found.append({"key": key, "exe": group["exe"], "volume": round(max(v[1] for v in first) * 100), "muted": all(v[2] for v in first)})
        return found

    def levels(self) -> dict[str, float]:
        def peak(meter) -> float:
            value = ctypes.c_float()
            try:
                meter.GetPeakValue(ctypes.byref(value))
            except OSError:
                return 0.0
            return value.value

        found = {"master": peak(self.meter) if self.meter else 0.0}
        for key, group in self.groups.items():
            found[key] = max((peak(m) for m in group["meters"]), default=0.0)
        return found

    def write(self, key: str, volume: int | None = None, muted: bool | None = None) -> None:
        if key == "master":
            if self.volume is None:
                return
            if volume is not None:
                self.volume.SetMasterVolumeLevelScalar(max(0.0, min(1.0, volume / 100)), None)
            if muted is not None:
                self.volume.SetMute(int(muted), None)
            return
        for v in self.groups.get(key, {}).get("volumes", []):
            try:
                if volume is not None:
                    v.SetMasterVolume(max(0.0, min(1.0, volume / 100)), None)
                if muted is not None:
                    v.SetMute(int(muted), None)
            except OSError:  # that session closed
                continue


# --- app icons, on a single-threaded worker of their own ---
def png(bgra: bytes, width: int, height: int) -> bytes:
    """Premultiplied BGRA rows, top first, to a PNG (straight alpha). No alpha at all means opaque. Qt is not used on this thread."""
    rgba = bytearray(len(bgra))
    opaque = not any(bgra[3::4])
    for n in range(0, len(bgra), 4):
        b, g, r, a = bgra[n:n + 4]
        if opaque:
            a = 255
        elif 0 < a < 255:
            r, g, b = (min(255, c * 255 // a) for c in (r, g, b))
        rgba[n:n + 4] = (r, g, b, a)
    rows = b"".join(b"\0" + bytes(rgba[y * width * 4:(y + 1) * width * 4]) for y in range(height))

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b"")


def program_icon(path: str, size: int = 64) -> bytes | None:
    """A program's icon as a PNG (IShellItemImageFactory), or None."""
    from ctypes import wintypes as w

    import comtypes
    from comtypes import COMMETHOD, GUID, HRESULT

    class SIZE(ctypes.Structure):
        _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]

    class IShellItemImageFactory(comtypes.IUnknown):
        _iid_ = GUID("{BCC18B79-BA16-442F-80C4-8A59C30C463B}")
        _methods_: ClassVar[list] = [COMMETHOD([], HRESULT, "GetImage", (["in"], SIZE, "size"), (["in"], ctypes.c_int, "flags"), (["out"], ctypes.POINTER(w.HBITMAP), "bitmap"))]

    class BITMAP(ctypes.Structure):
        _fields_ = [("type", ctypes.c_long), ("width", ctypes.c_long), ("height", ctypes.c_long), ("stride", ctypes.c_long),
                    ("planes", w.WORD), ("bits_per_pixel", w.WORD), ("bits", ctypes.c_void_p)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("width", ctypes.c_long), ("height", ctypes.c_long), ("planes", w.WORD), ("bit_count", w.WORD),
                    ("compression", w.DWORD), ("image_size", w.DWORD), ("x", ctypes.c_long), ("y", ctypes.c_long), ("used", w.DWORD), ("important", w.DWORD),
                    ("colors", w.DWORD * 3)]

    shell, gdi, user = ctypes.WinDLL("shell32"), ctypes.WinDLL("gdi32"), ctypes.WinDLL("user32")
    shell.SHCreateItemFromParsingName.argtypes = [w.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.POINTER(IShellItemImageFactory))]
    shell.SHCreateItemFromParsingName.restype = ctypes.c_long
    gdi.GetObjectW.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p]
    gdi.GetDIBits.argtypes = [w.HDC, w.HBITMAP, w.UINT, w.UINT, ctypes.c_void_p, ctypes.c_void_p, w.UINT]
    gdi.DeleteObject.argtypes = [w.HANDLE]
    user.GetDC.argtypes, user.GetDC.restype = [w.HWND], w.HDC
    user.ReleaseDC.argtypes = [w.HWND, w.HDC]
    factory = ctypes.POINTER(IShellItemImageFactory)()
    if shell.SHCreateItemFromParsingName(path, None, ctypes.byref(IShellItemImageFactory._iid_), ctypes.byref(factory)) or not factory:
        return None
    bitmap = factory.GetImage(SIZE(size, size), 4)  # SIIGBF_ICONONLY
    if not bitmap:
        return None
    dc = user.GetDC(None)
    try:
        b = BITMAP()
        if not gdi.GetObjectW(bitmap, ctypes.sizeof(b), ctypes.byref(b)) or not 0 < b.width <= 512 or not 0 < abs(b.height) <= 512:
            return None
        width, height = b.width, abs(b.height)
        header = BITMAPINFOHEADER(size=40, width=width, height=-height, planes=1, bit_count=32)
        pixels = ctypes.create_string_buffer(width * height * 4)
        if not gdi.GetDIBits(dc, bitmap, 0, height, pixels, ctypes.byref(header), 0):
            return None
        return png(pixels.raw, width, height)
    finally:
        user.ReleaseDC(None, dc)
        gdi.DeleteObject(bitmap)
