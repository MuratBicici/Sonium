"""A made-up Windows sound: the tests read and change nothing real."""


class FakeSound:
    def __init__(self):
        self.device_list = [("{h}", "Headphones (Galaxy Buds)"), ("{s}", "Speakers (Realtek(R) Audio)"), ("{m}", "LG ULTRAGEAR (NVIDIA High Definition Audio)")]
        self.default = "{h}"
        self.main = {"volume": 38, "muted": False}
        self.app_list = {r"c:\p\spotify.exe": [r"C:\p\Spotify.exe", 80, False], r"c:\p\chrome.exe": [r"C:\p\chrome.exe", 100, False],
                         "system": ["", 60, False]}
        self.done = []

    def devices(self):
        return list(self.device_list), self.default

    def choose(self, device_id):
        self.done.append(("choose", device_id))
        self.default = device_id

    def master(self):
        return dict(self.main)

    def apps(self):
        return [{"key": k, "exe": v[0], "volume": v[1], "muted": v[2]} for k, v in self.app_list.items()]

    def levels(self):
        return {"master": 0.6, r"c:\p\spotify.exe": 0.6, r"c:\p\chrome.exe": 0.1}

    def write(self, key, volume=None, muted=None):
        self.done.append(("write", key, volume, muted))
        if key == "master":
            self.main.update({k: v for k, v in (("volume", volume), ("muted", muted)) if v is not None})
        elif key in self.app_list:
            if volume is not None:
                self.app_list[key][1] = volume
            if muted is not None:
                self.app_list[key][2] = muted


class Words:
    def text(self, key, **values):
        return {"system_sounds": "System sounds"}.get(key, key)


def a_png() -> bytes:
    import base64

    return base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
