"""Opt-in lossless HTTP compression of completed WAV responses, never AI streams."""
import gzip


def encode_wav(audio, accept_encoding):
    """Return transport bytes/headers; decoded WAV bytes are unchanged.

    Identity is retained for clients without explicit gzip support, q=0, small
    responses and incompressible audio. This does not segment or resynthesize.
    """
    quality = 0.0
    for entry in accept_encoding.lower().split(','):
        parts = [part.strip() for part in entry.split(';')]
        if parts[0] != 'gzip':
            continue
        quality = 1.0
        for part in parts[1:]:
            if part.startswith('q='):
                try:
                    quality = float(part[2:])
                except ValueError:
                    quality = 0.0
        break
    if not 0 < quality <= 1 or len(audio) < 4096:
        return audio, {'Vary': 'Accept-Encoding'}
    compressed = gzip.compress(audio, compresslevel=1, mtime=0)
    if len(compressed) >= len(audio):
        return audio, {'Vary': 'Accept-Encoding'}
    return compressed, {'Content-Encoding': 'gzip', 'Vary': 'Accept-Encoding'}
