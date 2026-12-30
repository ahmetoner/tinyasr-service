import logging
import time
from typing import BinaryIO

import numpy as np
import tinyasr_kit

logger = logging.getLogger(__name__)


def load_audio(file: BinaryIO, encode: bool = True) -> np.ndarray:
    """
    Reads an audio or video file object as a mono 16 kHz float32 waveform.
    With encode=False the input must already be 16-bit little-endian mono PCM at that rate.
    Raises ValueError if the input cannot be decoded as audio.
    """
    if encode:
        start = time.time()
        audio = tinyasr_kit.load_audio(file)
        logger.debug("Decoded %d samples in %.2fs", len(audio), time.time() - start)
        return audio
    data = file.read()
    if len(data) % 2:
        raise ValueError("Raw audio must be 16-bit little-endian mono PCM (an even number of bytes)")
    if not data:
        raise ValueError("The file contains no audio")
    return tinyasr_kit.load_audio(np.frombuffer(data, "<i2"))
