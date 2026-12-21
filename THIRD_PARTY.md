# Third-party software in the released files

| Software | Licence | Source |
|---|---|---|
| Qt 6 and PySide6 / Shiboken6 | LGPL-3.0-only | https://code.qt.io |
| Python | PSF-2.0 | https://www.python.org |
| comtypes | MIT | https://github.com/enthought/comtypes |
| PyInstaller bootloader | GPL-2.0-or-later with an exception that allows any licence for the packed program | https://github.com/pyinstaller/pyinstaller |

Qt and PySide6 are unmodified and are stored as separate files in the program folder, where they can be replaced with other compatible versions.

## Methods adapted from YASB

How Windows is asked follows YASB (Yet Another Status Bar), https://github.com/amnweb/yasb, as the author's own gallery for
YASB adapted it: the output devices and the main volume from the device enumerator and the endpoint volume, every app's own
volume and level from the audio sessions, the default device chosen through IPolicyConfig (an interface Windows does not
document; its own sound settings use it), and the program names from their version information.
The code in `src/sonium/windows.py` and `src/sonium/mixer.py` is our own; no YASB file was copied. The audio interfaces are
declared from Microsoft's headers; pycaw is not used.
The window, the slider and the bar button grew from the author's own gallery for YASB and are part of this project under its MIT licence.
YASB's licence:

```
MIT License

Copyright (c) 2024 amnweb

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

----

Original project:

Copyright (c) 2021 denBot

(The same MIT licence text as above.)
```
