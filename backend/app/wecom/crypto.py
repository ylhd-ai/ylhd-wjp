"""Enterprise WeChat callback signature and AES-CBC helpers."""
from __future__ import annotations

import base64
import hashlib
import os
import struct

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


def _aes_key(encoding_aes_key: str) -> bytes:
    raw = base64.b64decode((encoding_aes_key or "").strip() + "=")
    if len(raw) != 32:
        raise ValueError("企微 EncodingAESKey 无效")
    return raw


def signature(token: str, timestamp: str, nonce: str, encrypt: str) -> str:
    return hashlib.sha1("".join(sorted([token, timestamp, nonce, encrypt])).encode()).hexdigest()


def verify_signature(token: str, timestamp: str, nonce: str, encrypt: str, provided: str) -> bool:
    return bool(token) and signature(token, timestamp, nonce, encrypt) == provided


def _unpad(value: bytes) -> bytes:
    if not value:
        raise ValueError("企微回调密文为空")
    pad = value[-1]
    if pad < 1 or pad > 32 or value[-pad:] != bytes([pad]) * pad:
        raise ValueError("企微回调密文填充无效")
    return value[:-pad]


def _pad(value: bytes) -> bytes:
    pad = 32 - (len(value) % 32)
    return value + bytes([pad]) * pad


def decrypt(encrypt: str, encoding_aes_key: str, corpid: str) -> str:
    key = _aes_key(encoding_aes_key)
    cipher = Cipher(algorithms.AES(key), modes.CBC(key[:16])).decryptor()
    plain = _unpad(cipher.update(base64.b64decode(encrypt)) + cipher.finalize())
    if len(plain) < 20:
        raise ValueError("企微回调明文格式无效")
    message_length = struct.unpack("!I", plain[16:20])[0]
    message = plain[20:20 + message_length]
    received_corpid = plain[20 + message_length:].decode("utf-8")
    if corpid and received_corpid != corpid:
        raise ValueError("企微回调 CorpID 不匹配")
    return message.decode("utf-8")


def encrypt(message: str, encoding_aes_key: str, corpid: str) -> str:
    key = _aes_key(encoding_aes_key)
    random_prefix = os.urandom(16)
    raw = random_prefix + struct.pack("!I", len(message.encode("utf-8"))) + message.encode("utf-8") + corpid.encode("utf-8")
    cipher = Cipher(algorithms.AES(key), modes.CBC(key[:16])).encryptor()
    return base64.b64encode(cipher.update(_pad(raw)) + cipher.finalize()).decode()
