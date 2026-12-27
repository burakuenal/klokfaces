#!/usr/bin/env python3
"""Unit tests for the Xiaomi BLE V1 crypto, framing, and watchface parsing."""

import asyncio
import hashlib
import hmac
import struct
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from cryptography.hazmat.primitives.ciphers.aead import AESCCM

REPO_ROOT = Path(__file__).resolve().parent.parent
BLE_DIR = REPO_ROOT / "klokfaces" / "ble"
if str(BLE_DIR) not in sys.path:
    sys.path.insert(0, str(BLE_DIR))

import watchface_uploader as wu
from xiaomi import wear_account_pb2


class MockBleakClient:
    def __init__(self):
        self.writes: list[tuple[str, bytes, bool]] = []
        self.on_write = None
        char = MagicMock()
        char.properties = ["write-without-response", "notify"]
        self.services = MagicMock()
        self.services.get_characteristic.return_value = char

    async def write_gatt_char(self, uuid: str, data: bytes, response: bool = False):
        self.writes.append((uuid, bytes(data), response))
        if self.on_write:
            self.on_write(uuid, bytes(data))


class TestXiaomiProtocol(unittest.TestCase):
    def test_auth_handshake_and_aesccm(self):
        secret = bytes.fromhex("0123456789abcdef0123456789abcdef")
        crypto = wu.XiaomiCrypto(secret)

        step1 = crypto.build_step1_nonce_cmd()
        self.assertEqual(step1.type, wu.CMD_TYPE_AUTH)
        self.assertEqual(step1.subtype, wu.CMD_AUTH_NONCE)
        self.assertEqual(len(step1.auth.appVerify.nonce), 16)

        # Simulate watch side computing derived keys & watch HMAC
        watch_nonce = bytes(range(16, 32))
        derived = wu.compute_miwear_auth_kdf(secret, crypto.phone_nonce, watch_nonce)
        watch_tx_key = derived[0:16]  # phone's decryptionKey
        watch_rx_key = derived[16:32]  # phone's encryptionKey
        watch_tx_nonce = derived[32:36]
        watch_rx_nonce = derived[36:40]
        watch_hmac = hmac.new(watch_tx_key, watch_nonce + crypto.phone_nonce, hashlib.sha256).digest()

        dev_verify = wear_account_pb2.Auth.DeviceVerify(nonce=watch_nonce, hmac=watch_hmac)
        step2 = crypto.handle_watch_nonce_and_build_step2(dev_verify)

        # Verify phone's HMAC & encrypted companion info from watch's perspective
        expected_phone_hmac = hmac.new(
            watch_rx_key, crypto.phone_nonce + watch_nonce, hashlib.sha256
        ).digest()
        self.assertEqual(step2.auth.appConfirm.encryptedNonces, expected_phone_hmac)

        nonce_0 = watch_rx_nonce + struct.pack("<II", 0, 0)
        dec_info = AESCCM(watch_rx_key, tag_length=4).decrypt(
            nonce_0, step2.auth.appConfirm.encryptedDeviceInfo, None
        )
        companion = wear_account_pb2.CompanionDevice()
        companion.ParseFromString(dec_info)
        self.assertEqual(companion.phoneName, "MacBookAir")
        self.assertEqual(companion.unknown3, 224)

        # Verify watch -> phone encrypted message decrypts cleanly
        watch_msg = b"watch-reply-payload"
        watch_ct = AESCCM(watch_tx_key, tag_length=4).encrypt(
            watch_tx_nonce + struct.pack("<II", 0, 0), watch_msg, None
        )
        self.assertEqual(crypto.decrypt(watch_ct), watch_msg)

    def test_channel_chunked_upload_and_retransmit(self):
        async def run():
            secret = bytes.fromhex("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
            crypto = wu.XiaomiCrypto(secret)
            crypto.encryption_key = bytes(range(16))
            crypto.decryption_key = bytes(range(16, 32))
            crypto.encryption_nonce = b"\x01\x02\x03\x04"
            crypto.decryption_nonce = b"\x05\x06\x07\x08"
            crypto.encryption_initialized = True

            mock_client = MockBleakClient()
            lock = asyncio.Lock()
            ch = wu.XiaomiCharacteristicChannel(
                mock_client, wu.UUID_CHAR_DATA_UPLOAD, crypto, lock,
                is_encrypted=True, increment_nonce=False, max_write_size=24,
            )

            received_chunks: dict[int, bytes] = {}
            expected_chunks = 0
            requested_retransmit = False

            def fake_watch(_uuid: str, data: bytes):
                nonlocal expected_chunks, requested_retransmit
                cid = struct.unpack_from("<H", data, 0)[0]
                if cid == 0 and data[2] == 0:
                    expected_chunks = struct.unpack_from("<H", data, 4)[0]
                    ch.handle_notification(None, bytearray(wu.CHUNK_START_ACK))
                elif cid > 0:
                    received_chunks[cid] = data[2:]
                    if len(received_chunks) == expected_chunks:
                        if not requested_retransmit:
                            requested_retransmit = True
                            # Ask to retransmit chunk 2
                            ch.handle_notification(
                                None, bytearray(struct.pack("<HBBH", 0, 1, 5, 2))
                            )
                        else:
                            ch.handle_notification(None, bytearray(wu.CHUNK_END_ACK))

            mock_client.on_write = fake_watch
            payload = bytes(range(100))
            ok = await ch.send(payload, timeout=5.0)
            self.assertTrue(ok)
            self.assertTrue(requested_retransmit)

            # Reconstruct and decrypt using counter=0 (increment_nonce=False!)
            ct = b"".join(received_chunks[i] for i in range(1, expected_chunks + 1))
            pt = AESCCM(crypto.encryption_key, tag_length=4).decrypt(
                crypto.encryption_nonce + struct.pack("<II", 0, 0), ct, None
            )
            self.assertEqual(pt, payload)

        asyncio.run(run())

    def test_upload_channel_always_chunks_small_final_part(self):
        async def run():
            secret = bytes.fromhex("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
            crypto = wu.XiaomiCrypto(secret)
            crypto.encryption_key = bytes(range(16))
            crypto.decryption_key = bytes(range(16, 32))
            crypto.encryption_nonce = b"\x01\x02\x03\x04"
            crypto.decryption_nonce = b"\x05\x06\x07\x08"
            crypto.encryption_initialized = True

            mock_client = MockBleakClient()
            ch = wu.XiaomiCharacteristicChannel(
                mock_client, wu.UUID_CHAR_DATA_UPLOAD, crypto, asyncio.Lock(),
                is_encrypted=True, increment_nonce=False, max_write_size=244, always_chunk=True,
            )
            received: dict[int, bytes] = {}
            expected = 0

            def fake_watch(_uuid: str, data: bytes):
                nonlocal expected
                cid = struct.unpack_from("<H", data, 0)[0]
                if cid == 0 and data[2] == 0:
                    expected = struct.unpack_from("<H", data, 4)[0]
                    ch.handle_notification(None, bytearray(wu.CHUNK_START_ACK))
                elif cid > 0:
                    received[cid] = data[2:]
                    if len(received) == expected:
                        ch.handle_notification(None, bytearray(wu.CHUNK_END_ACK))

            mock_client.on_write = fake_watch
            # 118-byte small final part (fits in 244B MTU, must STILL split into >= 2 chunks on 0055!)
            ok = await ch.send(b"\xAB" * 118, timeout=5.0)
            self.assertTrue(ok)
            self.assertGreaterEqual(expected, 2)
            ct = b"".join(received[i] for i in range(1, expected + 1))
            pt = AESCCM(crypto.encryption_key, tag_length=4).decrypt(
                crypto.encryption_nonce + struct.pack("<II", 0, 0), ct, None
            )
            self.assertEqual(pt, b"\xAB" * 118)

        asyncio.run(run())

    def test_parse_all_repository_watchfaces(self):
        wf_root = REPO_ROOT / "faces"
        dirs = sorted(p for p in wf_root.iterdir() if p.is_dir())
        self.assertEqual(len(dirs), 95, "Expected 95 curated watchfaces in faces/")
        bins = sorted(wf_root.glob("*/*.bin"))
        self.assertGreaterEqual(len(bins), 151, "Expected EN/universal + TR binaries in faces/")
        for bin_path in bins:
            wf = wu.WatchfaceFile.load(bin_path)
            self.assertTrue(wf.wf_id.isdigit(), f"Non-numeric ID in {bin_path}: {wf.wf_id!r}")
            self.assertTrue(len(wf.name) > 0, f"Empty watchface name in {bin_path}")
            self.assertEqual(wf.preview_size, (178, 200), f"Unexpected preview size in {bin_path}")
            self.assertGreater(len(wf.raw), 10_000, f"Suspiciously small binary: {bin_path}")


if __name__ == "__main__":
    unittest.main()
