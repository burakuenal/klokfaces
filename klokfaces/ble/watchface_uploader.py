#!/usr/bin/env python3
"""
Direct macOS/cross-platform BLE uploader for Redmi Watch 2 Lite (and compatible
Xiaomi BLE V1 encrypted protobuf wearables).

Implements the Xiaomi BLE V1 transport, miwear-auth AES-CCM encrypted handshake,
Watchface service (list/set/delete/install), and Mass DataUpload service based on
Gadgetbridge's open-source Xiaomi protocol documentation.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import hmac
import logging
import math
import os
import re
import struct
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from bleak import BleakClient, BleakScanner
from cryptography.hazmat.primitives.ciphers.aead import AESCCM

# Add generated protobuf modules to import path
ROOT_DIR = Path(__file__).resolve().parent
PROTO_DIR = ROOT_DIR / "proto_gen"
if str(PROTO_DIR) not in sys.path:
    sys.path.insert(0, str(PROTO_DIR))

import xiaomi_pb2  # type: ignore
from xiaomi import wear_account_pb2, wear_mass_pb2, wear_watch_face_pb2  # type: ignore

LOG = logging.getLogger("redmi_ble")

# Xiaomi BLE V1 Encrypted Service & Characteristics (Redmi Watch 2 Lite)
UUID_SERVICE_FE95 = "0000fe95-0000-1000-8000-00805f9b34fb"
UUID_CHAR_CMD_READ = "00000051-0000-1000-8000-00805f9b34fb"
UUID_CHAR_CMD_WRITE = "00000052-0000-1000-8000-00805f9b34fb"
UUID_CHAR_ACTIVITY = "00000053-0000-1000-8000-00805f9b34fb"
UUID_CHAR_DATA_UPLOAD = "00000055-0000-1000-8000-00805f9b34fb"

PAYLOAD_ACK = bytes([0x00, 0x00, 0x03, 0x00])
CHUNK_START_ACK = bytes([0x00, 0x00, 0x01, 0x01])
CHUNK_END_ACK = bytes([0x00, 0x00, 0x01, 0x00])

# Command types / subtypes
CMD_TYPE_AUTH = 1
CMD_AUTH_NONCE = 26
CMD_AUTH_CONFIRM = 27

CMD_TYPE_SYSTEM = 2
CMD_SYSTEM_DEVICE_INFO = 2

CMD_TYPE_WATCHFACE = 4
CMD_WF_LIST = 0
CMD_WF_SET = 1
CMD_WF_DELETE = 2
CMD_WF_INSTALL = 4

CMD_TYPE_DATA_UPLOAD = 22
CMD_UPLOAD_START = 0
UPLOAD_TYPE_WATCHFACE = 16


# ---------------------------------------------------------------------------
# Watchface Binary Parser (matches Gadgetbridge XiaomiFWHelper)
# ---------------------------------------------------------------------------

@dataclass
class WatchfaceFile:
    path: Path
    raw: bytes
    wf_id: str
    name: str
    preview_size: Optional[tuple[int, int]] = None

    @classmethod
    def load(cls, path: Path) -> "WatchfaceFile":
        raw = path.read_bytes()
        if len(raw) < 0x80 or raw[0] != 0x5A or raw[1] != 0xA5:
            raise ValueError(
                f"{path} does not have valid Redmi Watch 2 Lite v2 header (expected 0x5A 0xA5, got {raw[:4].hex()})"
            )

        wf_id = raw[0x28:0x68].split(b"\x00", 1)[0].decode("ascii", errors="strict").strip()
        if not re.fullmatch(r"\d+", wf_id):
            raise ValueError(f"Watchface ID at 0x28 must be numeric ASCII, got {wf_id!r}")

        if raw[0x68:0x6C] == b"\xff\xff\xff\xff":
            name = "(localized)"
        else:
            name = raw[0x68:0xA8].split(b"\x00", 1)[0].decode("utf-8", errors="replace").strip()

        preview_size = None
        preview_offset = struct.unpack_from("<I", raw, 0x20)[0]
        if 0 < preview_offset and preview_offset + 12 <= len(raw):
            pw, ph = struct.unpack_from("<HH", raw, preview_offset + 4)
            preview_size = (pw, ph)

        return cls(path=path, raw=raw, wf_id=wf_id, name=name, preview_size=preview_size)


# ---------------------------------------------------------------------------
# Xiaomi Auth / AES-CCM Crypto (matches Gadgetbridge XiaomiAuthService)
# ---------------------------------------------------------------------------

def parse_auth_key(auth_key_hex: str) -> bytes:
    cleaned = auth_key_hex.strip()
    if cleaned.lower().startswith("0x"):
        cleaned = cleaned[2:]
    cleaned = cleaned.replace(":", "").replace("-", "").replace(" ", "")
    raw = bytes.fromhex(cleaned)
    if len(raw) != 16:
        raise ValueError(f"Auth key must be 16 bytes (32 hex chars), got {len(raw)} bytes")
    return raw


def compute_miwear_auth_kdf(secret_key: bytes, phone_nonce: bytes, watch_nonce: bytes) -> bytes:
    """HKDF-like key derivation used by XiaomiAuthService.computeAuthStep3Hmac."""
    prk = hmac.new(phone_nonce + watch_nonce, secret_key, hashlib.sha256).digest()
    info = b"miwear-auth"
    out = bytearray()
    tmp = b""
    counter = 1
    while len(out) < 64:
        tmp = hmac.new(prk, tmp + info + bytes([counter]), hashlib.sha256).digest()
        out.extend(tmp)
        counter += 1
    return bytes(out[:64])


class XiaomiCrypto:
    def __init__(self, secret_key: bytes):
        if len(secret_key) != 16:
            raise ValueError("secret_key must be 16 bytes")
        self.secret_key = secret_key
        self.phone_nonce = os.urandom(16)
        self.encryption_initialized = False
        self.decryption_key = b""
        self.encryption_key = b""
        self.decryption_nonce = b""
        self.encryption_nonce = b""

    def build_step1_nonce_cmd(self, device_id: str = "") -> xiaomi_pb2.Command:
        cmd = xiaomi_pb2.Command(type=CMD_TYPE_AUTH, subtype=CMD_AUTH_NONCE)
        cmd.auth.appVerify.nonce = self.phone_nonce
        if device_id:
            cmd.auth.appVerify.deviceId = device_id
        return cmd

    def handle_watch_nonce_and_build_step2(
        self, device_verify: wear_account_pb2.Auth.DeviceVerify
    ) -> xiaomi_pb2.Command:
        watch_nonce = bytes(device_verify.nonce)
        watch_hmac = bytes(device_verify.hmac)

        derived = compute_miwear_auth_kdf(self.secret_key, self.phone_nonce, watch_nonce)
        self.decryption_key = derived[0:16]
        self.encryption_key = derived[16:32]
        self.decryption_nonce = derived[32:36]
        self.encryption_nonce = derived[36:40]

        expected_hmac = hmac.new(
            self.decryption_key, watch_nonce + self.phone_nonce, hashlib.sha256
        ).digest()
        if not hmac.compare_digest(expected_hmac, watch_hmac):
            raise PermissionError(
                "Watch HMAC mismatch! The Auth Key does not match this watch."
            )

        companion = wear_account_pb2.CompanionDevice(
            unknown1=0,
            phoneApiLevel=33.0,
            phoneName="MacBookAir",
            unknown3=224,
            region="TR",
        )
        encrypted_nonces = hmac.new(
            self.encryption_key, self.phone_nonce + watch_nonce, hashlib.sha256
        ).digest()
        encrypted_device_info = self.encrypt(companion.SerializeToString(), 0)

        cmd = xiaomi_pb2.Command(type=CMD_TYPE_AUTH, subtype=CMD_AUTH_CONFIRM)
        cmd.auth.appConfirm.encryptedNonces = encrypted_nonces
        cmd.auth.appConfirm.encryptedDeviceInfo = encrypted_device_info
        return cmd

    def encrypt(self, plaintext: bytes, counter: int) -> bytes:
        packet_nonce = self.encryption_nonce + struct.pack("<II", 0, counter)
        return AESCCM(self.encryption_key, tag_length=4).encrypt(packet_nonce, plaintext, None)

    def decrypt(self, ciphertext: bytes, counter: int = 0) -> bytes:
        packet_nonce = self.decryption_nonce + struct.pack("<II", 0, counter)
        return AESCCM(self.decryption_key, tag_length=4).decrypt(packet_nonce, ciphertext, None)


# ---------------------------------------------------------------------------
# Xiaomi BLE V1 Characteristic Channel (matches Gadgetbridge XiaomiCharacteristicV1)
# ---------------------------------------------------------------------------

class XiaomiCharacteristicChannel:
    def __init__(
        self,
        client: BleakClient,
        char_uuid: str,
        crypto: XiaomiCrypto,
        gatt_lock: asyncio.Lock,
        *,
        is_encrypted: bool = True,
        increment_nonce: bool = True,
        max_write_size: int = 244,
        on_message: Optional[Callable[[bytes], None]] = None,
        always_chunk: bool = False,
    ):
        self.client = client
        self.char_uuid = char_uuid
        self.crypto = crypto
        self._gatt_lock = gatt_lock
        self.is_encrypted = is_encrypted
        self.increment_nonce = increment_nonce
        self.max_write_size = max_write_size
        self.on_message = on_message
        self.always_chunk = always_chunk

        self.encrypted_index = 1
        self._write_lock = asyncio.Lock()

        # Inbound chunk reassembly
        self._rx_num_chunks = 0
        self._rx_encrypted = False
        self._rx_chunks: dict[int, bytes] = {}

        # Outbound sync events
        self._ack_future: Optional[asyncio.Future[bool]] = None
        self._chunk_start_event: Optional[asyncio.Event] = None
        self._chunk_end_future: Optional[asyncio.Future[bool]] = None
        self._current_tx_bytes: bytes = b""
        self._current_tx_chunk_payload_size: int = 0

        # Determine GATT write mode from characteristic properties
        char = client.services.get_characteristic(char_uuid)
        if char is None:
            raise RuntimeError(f"Characteristic {char_uuid} not found on device")
        props = set(char.properties)
        self._use_response = "write-without-response" not in props
        LOG.debug("Char %s properties=%s use_response=%s", char_uuid, props, self._use_response)

    def reset(self) -> None:
        self.encrypted_index = 1
        self._rx_num_chunks = 0
        self._rx_chunks.clear()

    async def _raw_write(self, data: bytes) -> None:
        async with self._gatt_lock:
            LOG.debug("TX %s (%dB): %s", self.char_uuid[4:8], len(data), data[:24].hex())
            await self.client.write_gatt_char(self.char_uuid, data, response=self._use_response)

    async def _ack_then_deliver(self, ack_bytes: bytes, payload: bytes, encrypted: bool) -> None:
        await self._raw_write(ack_bytes)
        self._deliver(payload, encrypted)

    def handle_notification(self, _sender: object, data: bytearray) -> None:
        raw = bytes(data)
        LOG.debug("RX %s (%dB): %s", self.char_uuid[4:8], len(raw), raw[:24].hex())
        if len(raw) < 2:
            return
        chunk_id = struct.unpack_from("<H", raw, 0)[0]

        if chunk_id != 0:
            # Inbound chunk
            if self._rx_num_chunks <= 0 or chunk_id > self._rx_num_chunks:
                LOG.warning("Unexpected chunk %d (expecting 1..%d)", chunk_id, self._rx_num_chunks)
                return
            self._rx_chunks[chunk_id] = raw[2:]
            if len(self._rx_chunks) == self._rx_num_chunks:
                payload = b"".join(self._rx_chunks[i] for i in range(1, self._rx_num_chunks + 1))
                encrypted = self._rx_encrypted
                self._rx_num_chunks = 0
                self._rx_chunks.clear()
                asyncio.create_task(self._ack_then_deliver(CHUNK_END_ACK, payload, encrypted))
            return

        if len(raw) < 4:
            return
        pkt_type = raw[2]
        pkt_sub = raw[3]

        if pkt_type == 0:
            # Chunked start request from watch
            if len(raw) < 6:
                return
            self._rx_encrypted = pkt_sub == 1
            self._rx_num_chunks = struct.unpack_from("<H", raw, 4)[0]
            self._rx_chunks.clear()
            LOG.debug("Watch chunked start: %d chunks (encrypted=%s)", self._rx_num_chunks, self._rx_encrypted)
            asyncio.create_task(self._raw_write(CHUNK_START_ACK))

        elif pkt_type == 1:
            # Chunked ACK/NACK from watch for our outbound transfer
            if pkt_sub == 1:
                if self._chunk_start_event is not None:
                    self._chunk_start_event.set()
            elif pkt_sub == 0:
                if self._chunk_end_future is not None and not self._chunk_end_future.done():
                    self._chunk_end_future.set_result(True)
            elif pkt_sub == 2:
                LOG.warning("Watch sent CHUNKED NACK on %s", self.char_uuid)
                if self._chunk_end_future is not None and not self._chunk_end_future.done():
                    self._chunk_end_future.set_result(False)
            elif pkt_sub == 5:
                # Retransmit requested missing chunk indices (1-based uint16 LE)
                rem = raw[4:]
                missing = [
                    struct.unpack_from("<H", rem, off)[0] for off in range(0, len(rem) - 1, 2)
                ]
                LOG.info("Watch requested retransmission of chunks: %s", missing)
                asyncio.create_task(self._resend_chunks(missing))
            else:
                LOG.warning("Unknown chunked ack subtype %d on %s", pkt_sub, self.char_uuid)

        elif pkt_type == 2:
            # Single command from watch
            encrypted = pkt_sub == 1
            asyncio.create_task(self._ack_then_deliver(PAYLOAD_ACK, raw[4:], encrypted))

        elif pkt_type == 3:
            # Single command ACK from watch
            ok = pkt_sub == 0
            if not ok:
                LOG.warning("Watch sent single command NACK (%d) on %s", pkt_sub, self.char_uuid)
            if self._ack_future is not None and not self._ack_future.done():
                self._ack_future.set_result(ok)

    def _deliver(self, payload: bytes, encrypted: bool) -> None:
        if encrypted:
            try:
                plain = self.crypto.decrypt(payload, counter=0)
            except Exception as exc:
                # Fallback check if a firmware ever prefixes a 2-byte counter
                if len(payload) > 6:
                    try:
                        ctr = struct.unpack_from("<H", payload, 0)[0]
                        plain = self.crypto.decrypt(payload[2:], counter=ctr)
                        LOG.debug("Decrypted with fallback 2-byte counter=%d", ctr)
                    except Exception:
                        LOG.error("Failed to decrypt payload (%dB, hex=%s): %s", len(payload), payload[:32].hex(), exc)
                        return
                else:
                    LOG.error("Failed to decrypt payload (%dB, hex=%s): %s", len(payload), payload[:32].hex(), exc)
                    return
        else:
            plain = payload
        if self.on_message is not None:
            self.on_message(plain)

    async def _send_chunk(self, zero_based_idx: int) -> None:
        cps = self._current_tx_chunk_payload_size
        start = zero_based_idx * cps
        end = min(start + cps, len(self._current_tx_bytes))
        frame = struct.pack("<H", zero_based_idx + 1) + self._current_tx_bytes[start:end]
        await self._raw_write(frame)

    async def _resend_chunks(self, one_based_indices: list[int]) -> None:
        for idx in one_based_indices:
            if idx >= 1:
                await self._send_chunk(idx - 1)

    async def send(self, payload: bytes, timeout: float = 15.0) -> bool:
        async with self._write_lock:
            encrypt = self.is_encrypted and self.crypto.encryption_initialized
            if encrypt:
                nonce_idx = self.encrypted_index if self.increment_nonce else 0
                to_send = self.crypto.encrypt(payload, nonce_idx)
            else:
                to_send = payload

            should_chunk = self.always_chunk or (not self.is_encrypted) or (len(to_send) + 6 > self.max_write_size)
            loop = asyncio.get_running_loop()

            if should_chunk:
                if encrypt and self.increment_nonce:
                    to_send = struct.pack("<H", self.encrypted_index) + to_send
                    self.encrypted_index += 1

                chunk_payload_size = self.max_write_size - 2
                num_chunks = math.ceil(len(to_send) / chunk_payload_size)
                # Redmi Watch 2 Lite's 0055 upload reassembler crashes/rejects num_chunks == 1;
                # split tiny final parts across 2 chunks so num_chunks is always >= 2.
                if self.always_chunk and num_chunks == 1 and len(to_send) >= 2:
                    chunk_payload_size = (len(to_send) + 1) // 2
                    num_chunks = 2
                self._current_tx_bytes = to_send
                self._current_tx_chunk_payload_size = chunk_payload_size
                self._chunk_start_event = asyncio.Event()
                self._chunk_end_future = loop.create_future()

                start_pkt = struct.pack("<HBBH", 0, 0, 1 if encrypt else 0, num_chunks)
                await self._raw_write(start_pkt)
                await asyncio.wait_for(self._chunk_start_event.wait(), timeout=timeout)

                for i in range(num_chunks):
                    await self._send_chunk(i)
                    # Gentle pacing on macOS CoreBluetooth to avoid dropping packets
                    if i % 8 == 7:
                        await asyncio.sleep(0.01)

                ok = await asyncio.wait_for(self._chunk_end_future, timeout=timeout)
                self._chunk_start_event = None
                self._chunk_end_future = None
                return ok

            # Single-packet write
            if encrypt:
                idx = self.encrypted_index if self.increment_nonce else 0
                if self.increment_nonce:
                    self.encrypted_index += 1
                pkt = struct.pack("<HBBH", 0, 2, 1, idx) + to_send
            else:
                pkt = struct.pack("<HBB", 0, 2, 2) + to_send

            self._ack_future = loop.create_future()
            await self._raw_write(pkt)
            ok = await asyncio.wait_for(self._ack_future, timeout=timeout)
            self._ack_future = None
            return ok


# ---------------------------------------------------------------------------
# High-Level Redmi Watch 2 Lite BLE Session
# ---------------------------------------------------------------------------

async def _find_macos_connected_watch(address: str):
    if sys.platform != "darwin":
        return None
    try:
        from CoreBluetooth import CBUUID
        from Foundation import NSUUID
        from bleak.backends.corebluetooth.CentralManagerDelegate import CentralManagerDelegate
        from bleak.backends.device import BLEDevice

        mgr = CentralManagerDelegate()
        await mgr.wait_until_ready()
        candidates = list(
            mgr.central_manager.retrieveConnectedPeripheralsWithServices_(
                [CBUUID.UUIDWithString_("FE95"), CBUUID.UUIDWithString_("180A")]
            )
        )
        # Only inspect peripherals that macOS currently holds an active BLE connection to;
        # disconnected advertising watches should be discovered cleanly via BleakScanner!
        if address.lower() != "auto":
            for p in candidates:
                pid = str(p.identifier())
                pname = str(p.name() or "")
                if pid.lower() == address.lower() or address.lower() in pname.lower():
                    LOG.info("Retrieved macOS CoreBluetooth connected peripheral: %s (%s)", pname, pid)
                    return BLEDevice(pid, pname, (p, mgr))
            return None

        for p in candidates:
            pid = str(p.identifier())
            pname = str(p.name() or "")
            if "redmi watch 2 lite" in pname.lower():
                LOG.info("Retrieved macOS CoreBluetooth peripheral: %s (%s)", pname, pid)
                return BLEDevice(pid, pname, (p, mgr))
    except Exception as exc:
        LOG.debug("CoreBluetooth connected peripheral lookup skipped: %s", exc)
    return None


async def resolve_ble_device(address: str, timeout: float = 20.0):
    dev = await _find_macos_connected_watch(address)
    if dev is not None:
        return dev

    if address.lower() != "auto":
        LOG.info("Scanning for target watch %s (up to %.0fs)...", address, timeout)
        dev = await BleakScanner.find_device_by_address(address, timeout=timeout)
        if dev is not None:
            LOG.info("Found target watch: %s (%s)", dev.name, dev.address)
            return dev
        dev = await BleakScanner.find_device_by_filter(
            lambda d, adv: address.lower() in ((d.name or adv.local_name or "").lower()),
            timeout=timeout,
        )
        if dev is not None:
            LOG.info("Found target watch by name: %s (%s)", dev.name, dev.address)
            return dev
        raise RuntimeError(
            f"Watch {address!r} not found in BLE scan. Make sure it is awake and disconnected from your phone."
        )
    LOG.info("Scanning for Redmi Watch 2 Lite (up to %.0fs)...", timeout)
    dev = await BleakScanner.find_device_by_filter(
        lambda d, adv: "redmi watch 2 lite" in ((d.name or adv.local_name or "").lower()),
        timeout=timeout,
    )
    if dev is None:
        raise RuntimeError(
            "Redmi Watch 2 Lite not found in BLE scan. Make sure the watch is awake and disconnected from your phone's Bluetooth."
        )
    LOG.info("Found watch: %s (%s)", dev.name, dev.address)
    return dev


class RedmiWatch2LiteClient:
    def __init__(self, address: str, auth_key: bytes, device_id: str = "", scan_timeout: float = 20.0):
        self.address = address
        self.crypto = XiaomiCrypto(auth_key)
        self.device_id = device_id
        self.scan_timeout = scan_timeout
        self.client: Optional[BleakClient] = None

        self.ch_read: Optional[XiaomiCharacteristicChannel] = None
        self.ch_write: Optional[XiaomiCharacteristicChannel] = None
        self.ch_activity: Optional[XiaomiCharacteristicChannel] = None
        self.ch_upload: Optional[XiaomiCharacteristicChannel] = None

        self._pending_cmd_waiters: dict[tuple[int, int], asyncio.Future[xiaomi_pb2.Command]] = {}

    async def __aenter__(self) -> "RedmiWatch2LiteClient":
        await self.connect_and_auth()
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self.disconnect()

    def _expect_cmd(self, cmd_type: int, subtype: int) -> asyncio.Future[xiaomi_pb2.Command]:
        fut = asyncio.get_running_loop().create_future()
        self._pending_cmd_waiters[(cmd_type, subtype)] = fut
        return fut

    def _on_command_bytes(self, plain: bytes) -> None:
        cmd = xiaomi_pb2.Command()
        try:
            cmd.ParseFromString(plain)
        except Exception as exc:
            LOG.error("Failed to parse protobuf command: %s (hex=%s)", exc, plain.hex())
            return

        LOG.debug("CMD RX type=%d subtype=%d status=%d", cmd.type, cmd.subtype, cmd.status)
        key = (cmd.type, cmd.subtype)
        fut = self._pending_cmd_waiters.pop(key, None)
        if fut is not None and not fut.done():
            fut.set_result(cmd)
        else:
            LOG.info(
                "UNSOLICITED CMD type=%d subtype=%d status=%d body=%s",
                cmd.type,
                cmd.subtype,
                cmd.status,
                str(cmd).replace("\n", " "),
            )

    async def connect_and_auth(self) -> None:
        dev = await resolve_ble_device(self.address, timeout=self.scan_timeout)
        LOG.info("Connecting to %s (%s) ...", dev.name, dev.address)
        self.client = BleakClient(dev, timeout=20.0)
        await self.client.connect()
        LOG.info("Connected! Negotiated MTU=%s", self.client.mtu_size)

        # Compute conservative max write size from macOS CoreBluetooth negotiated MTU
        char_write = self.client.services.get_characteristic(UUID_CHAR_CMD_WRITE)
        if char_write is None:
            services = [s.uuid for s in self.client.services]
            raise RuntimeError(
                f"Xiaomi BLE V1 characteristic 0052 not found! Discovered services: {services}"
            )

        max_write = getattr(char_write, "max_write_without_response_size", None) or (self.client.mtu_size - 3)
        max_write = max(20, min(max_write, 244))
        LOG.info("Using max BLE write chunk size = %d bytes", max_write)

        gatt_lock = asyncio.Lock()
        self.ch_read = XiaomiCharacteristicChannel(
            self.client, UUID_CHAR_CMD_READ, self.crypto, gatt_lock,
            is_encrypted=True, increment_nonce=True, max_write_size=max_write,
            on_message=self._on_command_bytes,
        )
        self.ch_write = XiaomiCharacteristicChannel(
            self.client, UUID_CHAR_CMD_WRITE, self.crypto, gatt_lock,
            is_encrypted=True, increment_nonce=True, max_write_size=max_write,
        )
        self.ch_activity = XiaomiCharacteristicChannel(
            self.client, UUID_CHAR_ACTIVITY, self.crypto, gatt_lock,
            is_encrypted=True, increment_nonce=True, max_write_size=max_write,
        )
        if self.client.services.get_characteristic(UUID_CHAR_DATA_UPLOAD) is not None:
            self.ch_upload = XiaomiCharacteristicChannel(
                self.client, UUID_CHAR_DATA_UPLOAD, self.crypto, gatt_lock,
                is_encrypted=True, increment_nonce=False, max_write_size=max_write,
                always_chunk=True,
            )

        # Enable notifications on all 4 Xiaomi V1 characteristics
        await self.client.start_notify(UUID_CHAR_CMD_WRITE, self.ch_write.handle_notification)
        await self.client.start_notify(UUID_CHAR_CMD_READ, self.ch_read.handle_notification)
        await self.client.start_notify(UUID_CHAR_ACTIVITY, self.ch_activity.handle_notification)
        if self.ch_upload is not None:
            await self.client.start_notify(UUID_CHAR_DATA_UPLOAD, self.ch_upload.handle_notification)

        # Auth Step 1: send phone nonce
        LOG.info("Starting encrypted miwear-auth handshake (step 1)...")
        nonce_fut = self._expect_cmd(CMD_TYPE_AUTH, CMD_AUTH_NONCE)
        step1_cmd = self.crypto.build_step1_nonce_cmd(self.device_id)
        ok = await self.ch_write.send(step1_cmd.SerializeToString())
        if not ok:
            raise RuntimeError("Watch NACKed auth step 1")

        resp1 = await asyncio.wait_for(nonce_fut, timeout=10.0)
        if not resp1.auth.HasField("deviceVerify"):
            raise PermissionError(f"Watch did not return deviceVerify (status={resp1.status}): {resp1}")

        # Auth Step 2: verify watch HMAC and send encrypted companion info
        LOG.info("Watch nonce verified! Completing handshake (step 2)...")
        confirm_fut = self._expect_cmd(CMD_TYPE_AUTH, CMD_AUTH_CONFIRM)
        step2_cmd = self.crypto.handle_watch_nonce_and_build_step2(resp1.auth.deviceVerify)
        ok = await self.ch_write.send(step2_cmd.SerializeToString())
        if not ok:
            raise RuntimeError("Watch NACKed auth step 2")

        resp2 = await asyncio.wait_for(confirm_fut, timeout=10.0)
        LOG.info("Authenticated! Watch confirm: %s", str(resp2).replace("\n", " "))

        # Switch to encrypted mode & reset nonce indices to 1 (per XiaomiBleProtocolV1.onAuthSuccess)
        self.crypto.encryption_initialized = True
        self.ch_read.reset()
        self.ch_write.reset()
        self.ch_activity.reset()
        if self.ch_upload is not None:
            self.ch_upload.reset()

    async def disconnect(self) -> None:
        if self.client is not None and self.client.is_connected:
            await self.client.disconnect()

    async def send_command(
        self, cmd: xiaomi_pb2.Command, wait_response: bool = True, timeout: float = 15.0
    ) -> Optional[xiaomi_pb2.Command]:
        assert self.ch_write is not None
        fut = self._expect_cmd(cmd.type, cmd.subtype) if wait_response else None
        ok = await self.ch_write.send(cmd.SerializeToString(), timeout=timeout)
        if not ok:
            raise RuntimeError(f"Command ({cmd.type}, {cmd.subtype}) received NACK")
        if fut is not None:
            return await asyncio.wait_for(fut, timeout=timeout)
        return None

    async def list_watchfaces(self) -> list[wear_watch_face_pb2.WatchfaceInfo]:
        cmd = xiaomi_pb2.Command(type=CMD_TYPE_WATCHFACE, subtype=CMD_WF_LIST)
        resp = await self.send_command(cmd)
        assert resp is not None
        return list(resp.watchface.watchfaceList.watchface)

    async def set_watchface(self, wf_id: str) -> int:
        cmd = xiaomi_pb2.Command(type=CMD_TYPE_WATCHFACE, subtype=CMD_WF_SET)
        cmd.watchface.watchfaceId = wf_id
        resp = await self.send_command(cmd)
        assert resp is not None
        return resp.watchface.ack

    async def delete_watchface(self, wf_id: str) -> int:
        cmd = xiaomi_pb2.Command(type=CMD_TYPE_WATCHFACE, subtype=CMD_WF_DELETE)
        cmd.watchface.watchfaceId = wf_id
        resp = await self.send_command(cmd)
        assert resp is not None
        return resp.watchface.ack

    async def install_watchface(self, wf: WatchfaceFile) -> None:
        if self.ch_upload is None:
            raise RuntimeError("Device does not expose data upload characteristic 0055")

        LOG.info(
            "Requesting watchface install: id=%s name=%r size=%d bytes",
            wf.wf_id, wf.name, len(wf.raw),
        )
        install_cmd = xiaomi_pb2.Command(type=CMD_TYPE_WATCHFACE, subtype=CMD_WF_INSTALL)
        install_cmd.watchface.watchfaceInstallStart.id = wf.wf_id
        install_cmd.watchface.watchfaceInstallStart.size = len(wf.raw)

        install_resp = await self.send_command(install_cmd)
        assert install_resp is not None
        status = install_resp.watchface.installStatus
        if status == 2:
            LOG.info("Watch reports watchface %s is already installed; activating it.", wf.wf_id)
            await self.set_watchface(wf.wf_id)
            return
        if status != 0:
            raise RuntimeError(
                f"Watch rejected watchface install (installStatus={status}). "
                "If watchface storage is full, delete an unused user watchface first."
            )

        # Request DataUpload (type=22, subtype=0, upload_type=16)
        md5_digest = hashlib.md5(wf.raw).digest()
        upload_req = xiaomi_pb2.Command(type=CMD_TYPE_DATA_UPLOAD, subtype=CMD_UPLOAD_START)
        upload_req.dataUpload.dataUploadRequest.type = UPLOAD_TYPE_WATCHFACE
        upload_req.dataUpload.dataUploadRequest.md5sum = md5_digest
        upload_req.dataUpload.dataUploadRequest.size = len(wf.raw)

        upload_resp = await self.send_command(upload_req)
        assert upload_resp is not None
        ack = upload_resp.dataUpload.dataUploadAck
        if ack.errno != 0:
            raise RuntimeError(f"DataUploadAck failed with errno={ack.errno}: {ack}")

        resume_pos = ack.resumePosition if ack.HasField("resumePosition") else 0
        chunk_size = ack.chunkSize if ack.HasField("chunkSize") and ack.chunkSize > 0 else 2048
        LOG.info(
            "Watch ready for upload! chunkSize=%d resumePosition=%d", chunk_size, resume_pos
        )

        # Build Mass Upload payload: [0x00, type(16), md5(16B), full_size(u32 LE), data[resume:]] + crc32(u32 LE)
        buf1 = (
            bytes([0, UPLOAD_TYPE_WATCHFACE])
            + md5_digest
            + struct.pack("<I", len(wf.raw))
            + wf.raw[resume_pos:]
        )
        crc = zlib.crc32(buf1) & 0xFFFFFFFF
        payload = buf1 + struct.pack("<I", crc)

        part_size = chunk_size - 4
        total_parts = math.ceil(len(payload) / part_size)
        LOG.info("Uploading %d bytes in %d parts (~%dB/part)...", len(payload), total_parts, part_size)

        finish_fut = self._expect_cmd(CMD_TYPE_WATCHFACE, 5)
        for i in range(total_parts):
            current_part = i + 1
            start = i * part_size
            end = min(current_part * part_size, len(payload))
            part_frame = struct.pack("<HH", total_parts, current_part) + payload[start:end]

            ok = await self.ch_upload.send(part_frame, timeout=30.0)
            if not ok:
                raise RuntimeError(f"Upload part {current_part}/{total_parts} received NACK")

            pct = round(100.0 * current_part / total_parts)
            if current_part == 1 or current_part == total_parts or current_part % 10 == 0:
                print(f"  Upload progress: {current_part}/{total_parts} ({pct}%)", flush=True)

        LOG.info("All parts uploaded! Waiting for watch flash confirmation...")
        try:
            fin = await asyncio.wait_for(finish_fut, timeout=15.0)
            LOG.info("Watch install finish notification: %s", str(fin).replace("\n", " "))
        except asyncio.TimeoutError:
            self._pending_cmd_waiters.pop((CMD_TYPE_WATCHFACE, 5), None)
            LOG.info("No explicit watchfaceInstallFinish received within 15s; proceeding to activate.")

        await asyncio.sleep(1.0)
        LOG.info("Activating watchface %s ...", wf.wf_id)
        ack_val = await self.set_watchface(wf.wf_id)
        LOG.info("Watchface %s set response (ack=%d)!", wf.wf_id, ack_val)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

async def cmd_scan(timeout: float) -> None:
    print(f"Scanning for BLE devices for {timeout:.0f}s (make sure Mac Bluetooth is ON)...")
    devices = await BleakScanner.discover(timeout=timeout, return_adv=True)
    matches = []
    others = []
    for addr, (dev, adv) in devices.items():
        name = dev.name or adv.local_name or "(unnamed)"
        uuids = [u.lower() for u in (adv.service_uuids or [])]
        is_xiaomi = (
            "redmi" in name.lower()
            or "xiaomi" in name.lower()
            or "mi watch" in name.lower()
            or "fe95" in " ".join(uuids)
            or 0x038F in (adv.manufacturer_data or {})
        )
        entry = (adv.rssi, addr, name, uuids)
        if is_xiaomi:
            matches.append(entry)
        else:
            others.append(entry)

    if matches:
        print("\nXiaomi / Redmi candidates:")
        for rssi, addr, name, uuids in sorted(matches, reverse=True):
            print(f"  [RSSI {rssi:>4}] {addr}  name={name!r}  services={uuids}")
    else:
        print("\nNo Xiaomi/Redmi watch found in scan.")
        print("Tip: Disconnect the watch from your phone's Bluetooth/Mi Fitness so it advertises.")

    if others:
        print(f"\nOther BLE devices ({len(others)} total, top 10 by RSSI):")
        for rssi, addr, name, uuids in sorted(others, reverse=True)[:10]:
            print(f"  [RSSI {rssi:>4}] {addr}  name={name!r}")


async def cmd_inspect(address: str) -> None:
    print(f"Inspecting GATT services on {address}...")
    async with BleakClient(address, timeout=20.0) as client:
        print(f"Connected! MTU={client.mtu_size}")
        for svc in client.services:
            print(f"Service {svc.uuid} ({svc.description})")
            for ch in svc.characteristics:
                print(f"  Char {ch.uuid} props={ch.properties}")


async def cmd_list(address: str, auth_key: bytes, device_id: str) -> None:
    async with RedmiWatch2LiteClient(address, auth_key, device_id) as watch:
        faces = await watch.list_watchfaces()
        print(f"\nInstalled watchfaces ({len(faces)}):")
        for wf in faces:
            flags = []
            if wf.active:
                flags.append("ACTIVE")
            if wf.canDelete:
                flags.append("USER/DELETABLE")
            else:
                flags.append("SYSTEM")
            print(f"  id={wf.id:<12} name={wf.name!r:<24} [{', '.join(flags)}]")


async def cmd_delete(address: str, auth_key: bytes, device_id: str, wf_id: str) -> None:
    async with RedmiWatch2LiteClient(address, auth_key, device_id) as watch:
        ack = await watch.delete_watchface(wf_id)
        print(f"Delete watchface {wf_id}: ack={ack}")


async def cmd_upload(address: str, auth_key: bytes, device_id: str, wf_path: Path, auto_free_slot: bool = False) -> None:
    wf = WatchfaceFile.load(wf_path)
    print(f"Loaded watchface: {wf.path.name} (id={wf.wf_id}, name={wf.name!r}, size={len(wf.raw)}B, preview={wf.preview_size})")
    async with RedmiWatch2LiteClient(address, auth_key, device_id) as watch:
        faces = await watch.list_watchfaces()
        print(f"Current watchfaces on watch ({len(faces)}):")
        for f in faces:
            flags = []
            if f.active:
                flags.append("ACTIVE")
            flags.append("USER" if f.canDelete else "SYSTEM")
            print(f"  id={f.id:<12} name={f.name!r:<24} [{', '.join(flags)}]")

        try:
            await watch.install_watchface(wf)
        except RuntimeError as exc:
            if auto_free_slot and "installStatus" in str(exc):
                deletable = [f for f in faces if f.canDelete and not f.active]
                if deletable:
                    victim = deletable[-1]
                    print(f"Storage full — deleting inactive user watchface {victim.id} ({victim.name!r}) and retrying...")
                    await watch.delete_watchface(victim.id)
                    await asyncio.sleep(0.5)
                    await watch.install_watchface(wf)
                else:
                    raise
            else:
                raise

        print("Done! Listing watchfaces on watch...")
        faces = await watch.list_watchfaces()
        for f in faces:
            mark = " <-- ACTIVE" if f.active else ""
            print(f"  id={f.id:<12} name={f.name!r}{mark}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Redmi Watch 2 Lite BLE Watchface Uploader")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_scan = sub.add_parser("scan", help="Scan for Redmi Watch 2 Lite over BLE")
    p_scan.add_argument("--timeout", type=float, default=8.0)

    p_insp = sub.add_parser("inspect", help="Inspect GATT services of a BLE address/UUID")
    p_insp.add_argument("--address", required=True)

    def add_auth_args(p: argparse.ArgumentParser) -> None:
        p.add_argument("--address", default=os.environ.get("REDMI_WATCH_ADDRESS", "auto"), help="BLE UUID (macOS), MAC address, or 'auto' (or set REDMI_WATCH_ADDRESS)")
        p.add_argument("--auth-key", default=os.environ.get("REDMI_WATCH_AUTH_KEY", ""), help="32-char hex Xiaomi Auth Key (or set REDMI_WATCH_AUTH_KEY)")
        p.add_argument("--device-id", default="", help="Optional Xiaomi Device ID")

    p_list = sub.add_parser("list", help="Authenticate and list watchfaces on the watch")
    add_auth_args(p_list)

    p_del = sub.add_parser("delete", help="Delete a user watchface by ID")
    add_auth_args(p_del)
    p_del.add_argument("--id", required=True, help="Watchface numeric ID to delete")

    p_up = sub.add_parser("upload", help="Upload and activate a custom .bin watchface")
    add_auth_args(p_up)
    p_up.add_argument("--file", required=True, type=Path, help="Path to compiled watchface .bin file")
    p_up.add_argument("--auto-free-slot", action="store_true", help="Delete an inactive user watchface if storage is full")

    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    if args.verbose:
        LOG.setLevel(logging.DEBUG)
        logging.getLogger("bleak").setLevel(logging.WARNING)

    if args.cmd in ("list", "delete", "upload") and not args.auth_key:
        parser.error("Provide --auth-key or set REDMI_WATCH_AUTH_KEY")

    if args.cmd == "scan":
        asyncio.run(cmd_scan(args.timeout))
    elif args.cmd == "inspect":
        asyncio.run(cmd_inspect(args.address))
    elif args.cmd == "list":
        asyncio.run(cmd_list(args.address, parse_auth_key(args.auth_key), args.device_id))
    elif args.cmd == "delete":
        asyncio.run(cmd_delete(args.address, parse_auth_key(args.auth_key), args.device_id, args.id))
    elif args.cmd == "upload":
        asyncio.run(cmd_upload(args.address, parse_auth_key(args.auth_key), args.device_id, args.file, auto_free_slot=args.auto_free_slot))


if __name__ == "__main__":
    main()
