"""audiocomp : réduction de taille quasi transparente de fichiers audio."""
from .core import (PROFILES, FORMATS, AUDIO_EXTENSIONS, AudioError, compress,
                   decode, encode, lowpass, measure, nmr, format_report)

__version__ = "3.1.0"
__all__ = ["PROFILES", "FORMATS", "AUDIO_EXTENSIONS", "AudioError", "compress",
           "decode", "encode", "lowpass", "measure", "nmr", "format_report"]
