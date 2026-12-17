import argparse
import asyncio
import datetime
import queue
import struct
import sys
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Set, Tuple

from bleak import BleakClient
from PyQt5 import QtCore, QtGui, QtWidgets

OTA_DATA_RAW_BYTES = bytes.fromhex("12 2b 0d 0c 0b 0a 09 08 07 06 05 04 03 02 01 00")
CMD_OTA_START = 0xFF01
CMD_OTA_END = 0xFF02
OTA_CHUNK_SIZE = 16
OTA_BATCH_SIZE = 16
OTA_BATCH_PAUSE_S = 0.002
OTA_READ_TIMEOUT_S = 30
OTA_SDK_ROOT = (
    Path(r"\\wsl.localhost\Ubuntu-22.04\home\xh\code\project\telink_b80_sdk")
    if sys.platform == "win32" else Path(__file__).resolve().parents[3]
)
OTA_FIRMWARE_PATH = (
    OTA_SDK_ROOT / "cmake_builds" / "tc_ble_simple_b80_sdk" / "TC32-GCC_Toolchain" / "b80_ble_egg_anfu.bin"
)

CTRL_PROTO_VERSION = 0x01
CTRL_MSG_TYPE_CMD = 0x01
CTRL_MSG_TYPE_RSP = 0x02
CTRL_MSG_TYPE_EVENT = 0x03

CTRL_CMD_UNPAIR_REQ = 0x02
CTRL_CMD_POWER_CTRL = 0x12
CTRL_CMD_STATUS_GET = 0x13
CTRL_CMD_VOLUME_SET = 0x14
CTRL_CMD_VOLUME_GET = 0x15
CTRL_CMD_OWNER_REC_START = 0x20
CTRL_CMD_OWNER_REC_STOP = 0x21
CTRL_CMD_OWNER_REC_PLAY = 0x22
CTRL_CMD_OWNER_REC_DELETE = 0x23
CTRL_CMD_OWNER_REC_INFO_GET = 0x24
CTRL_CMD_OWNER_REC_PLAY_STOP = 0x25
CTRL_CMD_OWNER_REC_SAVE = 0x26
CTRL_CMD_CALM_MUSIC_PLAY = 0x27
CTRL_CMD_CALM_MUSIC_PLAY_STOP = 0x28
CTRL_CMD_CALM_MUSIC_SELECT = 0x29
CTRL_CMD_CALM_MODE_SET = 0x30
CTRL_CMD_CALM_MODE_GET = 0x31
CTRL_CMD_TIME_SET = 0x32
CTRL_CMD_CALM_RECORD_GET = 0x33
CTRL_CMD_CALM_RECORD_DELETE = 0x3A
CTRL_CMD_UID_GET = 0x34
CTRL_CMD_REWARD_FLAG_SET = 0x35
CTRL_CMD_REWARD_FLAG_GET = 0x36
CTRL_CMD_CALM_STRATEGY_SET = 0x37
CTRL_CMD_CALM_STRATEGY_GET = 0x38
CTRL_CMD_WORK_STATE_CHANGED = 0x80
CTRL_CMD_SOC_SESSION_START = 0x81
CTRL_CMD_SOC_MEASURE_EXEC = 0x82
CTRL_CMD_SOC_SESSION_RESULT = 0x83
CTRL_CMD_CALM_RECORD_NOTIFY = 0x84  # 安抚记录可用通知 event（设备→APP）
CTRL_CMD_CALM_MUSIC_DONE = 0x87  # 安抚音频播放完成 event（设备→APP）
CTRL_CMD_SOC_ERROR = 0x86
CTRL_CMD_ULTRA_SET_25K = 0x60
CTRL_CMD_ULTRA_SET_30K = 0x61
CTRL_CMD_ULTRA_SET_DUAL = 0x62
CTRL_CMD_ULTRA_TRANS_ON = 0x63
CTRL_CMD_ULTRA_TRANS_OFF = 0x64
CTRL_CMD_ULTRA_EMIT_ON = 0x65
CTRL_CMD_ULTRA_EMIT_OFF = 0x66
CTRL_CMD_ULTRA_POWER = 0x67
CTRL_CMD_ULTRA_RGB1 = 0x68
CTRL_CMD_ULTRA_RGB2 = 0x69
CTRL_CMD_MOTOR_SET = 0x6A
CTRL_CMD_FACTORY_RESET = 0x50
CTRL_CMD_TEXT_CHUNK = 0x40

CMD_NAME = {
    CTRL_CMD_POWER_CTRL: "POWER_CTRL",
    CTRL_CMD_STATUS_GET: "STATUS_GET",
    CTRL_CMD_VOLUME_SET: "VOLUME_SET",
    CTRL_CMD_VOLUME_GET: "VOLUME_GET",
    CTRL_CMD_OWNER_REC_START: "OWNER_REC_START",
    CTRL_CMD_OWNER_REC_STOP: "OWNER_REC_STOP",
    CTRL_CMD_OWNER_REC_PLAY: "OWNER_REC_PLAY",
    CTRL_CMD_OWNER_REC_DELETE: "OWNER_REC_DELETE",
    CTRL_CMD_OWNER_REC_INFO_GET: "OWNER_REC_INFO_GET",
    CTRL_CMD_OWNER_REC_PLAY_STOP: "OWNER_REC_PLAY_STOP",
    CTRL_CMD_OWNER_REC_SAVE: "OWNER_REC_SAVE",
    CTRL_CMD_CALM_MODE_SET: "CALM_MODE_SET",
    CTRL_CMD_CALM_MODE_GET: "CALM_MODE_GET",
    CTRL_CMD_CALM_MUSIC_PLAY: "CALM_MUSIC_PLAY",
    CTRL_CMD_CALM_MUSIC_PLAY_STOP: "CALM_MUSIC_PLAY_STOP",
    CTRL_CMD_CALM_MUSIC_SELECT: "CALM_MUSIC_SELECT",
    CTRL_CMD_CALM_RECORD_GET: "CALM_RECORD_GET",
    CTRL_CMD_CALM_RECORD_DELETE: "CALM_RECORD_DELETE",
    CTRL_CMD_TIME_SET: "TIME_SET",
    CTRL_CMD_CALM_STRATEGY_SET: "CALM_STRATEGY_SET",
    CTRL_CMD_REWARD_FLAG_SET: "REWARD_FLAG_SET",
    CTRL_CMD_REWARD_FLAG_GET: "REWARD_FLAG_GET",
    CTRL_CMD_UID_GET: "UID_GET",
    CTRL_CMD_CALM_STRATEGY_GET: "CALM_STRATEGY_GET",
    CTRL_CMD_WORK_STATE_CHANGED: "WORK_STATE_CHANGED",
    CTRL_CMD_SOC_SESSION_START: "SOC_SESSION_START",
    CTRL_CMD_SOC_MEASURE_EXEC: "SOC_MEASURE_EXEC",
    CTRL_CMD_SOC_SESSION_RESULT: "SOC_SESSION_RESULT",
    CTRL_CMD_CALM_RECORD_NOTIFY: "CALM_RECORD_NOTIFY",
    CTRL_CMD_CALM_MUSIC_DONE: "CALM_MUSIC_DONE",
    CTRL_CMD_SOC_ERROR: "SOC_ERROR",
    CTRL_CMD_ULTRA_SET_25K: "ULTRA_SET_25K",
    CTRL_CMD_ULTRA_SET_30K: "ULTRA_SET_30K",
    CTRL_CMD_ULTRA_SET_DUAL: "ULTRA_SET_DUAL",
    CTRL_CMD_ULTRA_TRANS_ON: "ULTRA_TRANS_ON",
    CTRL_CMD_ULTRA_TRANS_OFF: "ULTRA_TRANS_OFF",
    CTRL_CMD_ULTRA_EMIT_ON: "ULTRA_EMIT_ON",
    CTRL_CMD_ULTRA_EMIT_OFF: "ULTRA_EMIT_OFF",
    CTRL_CMD_ULTRA_POWER: "ULTRA_POWER",
    CTRL_CMD_ULTRA_RGB1: "ULTRA_RGB1",
    CTRL_CMD_ULTRA_RGB2: "ULTRA_RGB2",
    CTRL_CMD_MOTOR_SET: "MOTOR_SET",
    CTRL_CMD_FACTORY_RESET: "FACTORY_RESET",
    CTRL_CMD_TEXT_CHUNK: "TEXT_CHUNK",
}

STATUS_NAME = {
    0x00: "OK",
    0x01: "LEN_ERROR",
    0x02: "UNSUPPORTED_CMD",
    0x03: "PARAM_ERROR",
    0x04: "INTERNAL_ERROR",
    0x05: "BUSY",
    0x06: "SOC_TIMEOUT",
    0x07: "SOC_ERROR"
}

CTRL_RX_RAW_BYTES = bytes(
    [
        0x01,
        0xA0,
        0x0D,
        0x0C,
        0x0B,
        0x0A,
        0x09,
        0x08,
        0x07,
        0x06,
        0x05,
        0x04,
        0x03,
        0x02,
        0x01,
        0x00,
    ]
)
CTRL_TX_RAW_BYTES = bytes(
    [
        0x02,
        0xA0,
        0x0D,
        0x0C,
        0x0B,
        0x0A,
        0x09,
        0x08,
        0x07,
        0x06,
        0x05,
        0x04,
        0x03,
        0x02,
        0x01,
        0x00,
    ]
)
CTRL_LOG_RAW_BYTES = bytes(
    [
        0x03,
        0xA0,
        0x0D,
        0x0C,
        0x0B,
        0x0A,
        0x09,
        0x08,
        0x07,
        0x06,
        0x05,
        0x04,
        0x03,
        0x02,
        0x01,
        0x00,
    ]
)

# 标准 Battery Level 特征 UUID
BATTERY_LEVEL_UUID = "00002a19-0000-1000-8000-00805f9b34fb"


@dataclass
class CtrlFrame:
    version: int
    msg_type: int
    cmd_id: int
    seq: int
    payload_len: int
    payload: bytes


def parse_ctrl_frame(data: bytes) -> Optional[CtrlFrame]:
    if len(data) < 6:
        return None
    plen = data[4] | (data[5] << 8)
    if len(data) < 6 + plen:
        return None
    return CtrlFrame(data[0], data[1], data[2], data[3], plen, data[6 : 6 + plen])


def build_ctrl_cmd_frame(cmd_id: int, seq: int, payload: bytes) -> bytes:
    plen = len(payload)
    return (
        bytes(
            [
                CTRL_PROTO_VERSION,
                CTRL_MSG_TYPE_CMD,
                cmd_id & 0xFF,
                seq & 0xFF,
                plen & 0xFF,
                (plen >> 8) & 0xFF,
            ]
        )
        + payload
    )


def _uuid_candidates(raw: bytes) -> Set[int]:
    return {uuid.UUID(bytes=raw).int, uuid.UUID(bytes=raw[::-1]).int}


def _characteristic_uuid_int(char) -> Optional[int]:
    try:
        return uuid.UUID(str(char.uuid)).int
    except Exception:
        return None


def _find_char(client, candidates: Set[int]):
    for svc in client.services:
        for char in svc.characteristics:
            cid = _characteristic_uuid_int(char)
            if cid in candidates:
                return char
    return None


def load_ota_firmware(path: str) -> bytes:
    firmware = Path(path).read_bytes()
    if (
        len(firmware) < 0x24
        or firmware[8:12] != b"KNLT"
        or struct.unpack_from("<I", firmware, 0x18)[0] != len(firmware)
        or (len(firmware) - 4) % OTA_CHUNK_SIZE
    ):
        raise ValueError("固件格式无效，请选择带 CRC32 尾部的 Telink BIN")
    if (len(firmware) + OTA_CHUNK_SIZE - 1) // OTA_CHUNK_SIZE > 0xFF00:
        raise ValueError("固件包数超出 OTA 索引范围")
    return firmware


def build_ota_data_packet(index: int, chunk: bytes) -> bytes:
    data = struct.pack("<H", index) + chunk.ljust(OTA_CHUNK_SIZE, b"\xff")
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xA001 if crc & 1 else 0)
    return data + struct.pack("<H", crc)


async def _bleak_ensure_gatt_ready(client) -> None:
    gs = getattr(client, "get_services", None)
    if gs and callable(gs):
        out = gs()
        if asyncio.iscoroutine(out):
            await out
    else:
        _ = client.services


class BleController:
    def __init__(self):
        self.lines = queue.Queue()
        self.rsp_frames: "queue.Queue[CtrlFrame]" = queue.Queue()
        self.cmd_q: "queue.Queue[Tuple[int, bytes, str, Optional[int]]]" = queue.Queue()
        self._conn_epoch = 0
        self.stop_event = threading.Event()
        self.thread: Optional[threading.Thread] = None
        self.address = ""
        self.connect_req = threading.Event()
        self.disconnect_req = threading.Event()
        self.connected = False
        self.seq = 0
        self._ota_lock = threading.Lock()
        self._ota_request: Optional[Tuple[str, int]] = None
        self._ota_state = (False, 0, "等待选择固件")
        self._chunk_sessions: Dict[int, Dict[str, object]] = {}
        self._bat_percent = 0
        self._charging = 0

    def _log(self, line: str) -> None:
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.lines.put(f"[{ts}] {line}")

    def start(self) -> None:
        if self.thread and self.thread.is_alive():
            return
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        self.connect_req.set()
        self.disconnect_req.set()

    def request_connect(self, address: str) -> None:
        self.address = address.strip()
        self.connect_req.set()

    def request_disconnect(self) -> None:
        self.disconnect_req.set()

    def send_cmd(self, cmd_id: int, payload: bytes, desc: str) -> None:
        epoch = None
        if CTRL_CMD_ULTRA_SET_25K <= cmd_id <= CTRL_CMD_MOTOR_SET:
            epoch = self._conn_epoch
            if not self.connected:
                self._log("[ULTRA] 请先连接设备")
                return
        self.cmd_q.put((cmd_id, payload, desc, epoch))

    def ota_state(self) -> Tuple[bool, int, str]:
        with self._ota_lock:
            return self._ota_state

    def start_ota(self, path: str) -> bool:
        with self._ota_lock:
            if not self.connected or self._ota_state[0]:
                return False
            self._ota_request = (path, self._conn_epoch)
            self._ota_state = (True, 0, "正在准备升级")
            return True

    def _set_ota_state(self, active: bool, percent: int, message: str) -> None:
        with self._ota_lock:
            self._ota_state = (active, percent, message)
        if not active:
            self._log(f"[OTA] {message}")

    async def _send_ota(self, client, ota_char, path: str, write_lock: asyncio.Lock) -> None:
        percent = 0
        try:
            if ota_char is None:
                raise RuntimeError("设备没有 OTA 特征值")
            firmware = await asyncio.get_running_loop().run_in_executor(None, load_ota_firmware, path)
            total = (len(firmware) + OTA_CHUNK_SIZE - 1) // OTA_CHUNK_SIZE
            crc32 = struct.unpack_from("<I", firmware, len(firmware) - 4)[0]
            self._log(f"[OTA] 固件 {Path(path).name}，{len(firmware)} 字节，{total} 包，CRC32=0x{crc32:08X}")

            async def write(pdu: bytes) -> None:
                async with write_lock:
                    await client.write_gatt_char(ota_char, pdu, response=False)

            self._log("[OTA] 发送 OTA_START (0xFF01)")
            await write(struct.pack("<H", CMD_OTA_START))
            await asyncio.sleep(1.0)

            loop = asyncio.get_running_loop()
            data_start = loop.time()
            for index in range(total):
                offset = index * OTA_CHUNK_SIZE
                await write(build_ota_data_packet(index, firmware[offset : offset + OTA_CHUNK_SIZE]))
                sent = index + 1
                next_percent = min(99, sent * 100 // total)
                if next_percent != percent:
                    percent = next_percent
                    self._set_ota_state(True, percent, f"已提交 {sent}/{total} 个数据包")
                if sent < total and sent % OTA_BATCH_SIZE == 0:
                    await asyncio.sleep(OTA_BATCH_PAUSE_S)

            data_done = loop.time()
            self._set_ota_state(True, 99, "等待 OTA 特征值读取返回")
            self._log(f"[OTA] 数据提交完成，耗时 {data_done - data_start:.3f}s，发起 OTA 特征值读取")
            await asyncio.wait_for(
                client.read_gatt_char(ota_char, use_cached=False), timeout=OTA_READ_TIMEOUT_S
            )
            self._log(f"[OTA] 特征值读取完成，耗时 {loop.time() - data_done:.3f}s")

            last_index = total - 1
            self._log(f"[OTA] 发送 OTA_END (0xFF02)，末包索引 0x{last_index:04X}")
            end_pdu = struct.pack("<HHH", CMD_OTA_END, last_index, last_index ^ 0xFFFF)
            try:
                await write(end_pdu)
            except Exception:
                if not client.is_connected:
                    raise
                self._log("[OTA] OTA_END 写入失败，重试一次")
                await asyncio.sleep(0.5)
                await write(end_pdu)
            self._set_ota_state(False, 100, "OTA_END 已提交，请重连设备确认固件版本")
        except asyncio.TimeoutError:
            self._set_ota_state(False, percent, "OTA 操作超时")
        except asyncio.CancelledError:
            self._set_ota_state(False, percent, "BLE 已断开，OTA 流程结束")
            raise
        except Exception as ex:
            self._set_ota_state(False, percent, f"OTA 中断：{ex}")

    def _run_loop(self) -> None:
        asyncio.run(self._worker())

    SOC_EVENT_CMDS = {
        CTRL_CMD_WORK_STATE_CHANGED,
        CTRL_CMD_SOC_SESSION_START,
        CTRL_CMD_SOC_MEASURE_EXEC,
        CTRL_CMD_SOC_SESSION_RESULT,
        CTRL_CMD_CALM_RECORD_NOTIFY,
        CTRL_CMD_CALM_MUSIC_DONE,
        CTRL_CMD_SOC_ERROR,
    }

    def _decode_rsp(self, frame: CtrlFrame) -> str:
        prefix = "[EVENT]" if frame.cmd_id in self.SOC_EVENT_CMDS else "[RSP]"
        name = CMD_NAME.get(frame.cmd_id, hex(frame.cmd_id))
        base = f"{prefix} {name}"

        # SOC events: payload 首字节不是 status，不显示 status 字段
        if frame.cmd_id in self.SOC_EVENT_CMDS and frame.payload:
            return self._decode_soc_event(frame, base)

        status = frame.payload[0] if frame.payload else 0xFF
        status_name = STATUS_NAME.get(status, "UNKNOWN")
        base = f"{base} status=0x{status:02X}({status_name})"
        if CTRL_CMD_ULTRA_SET_25K <= frame.cmd_id <= CTRL_CMD_ULTRA_RGB2 and len(frame.payload) >= 2:
            detail = frame.payload[1]
            meanings = {
                0x01: "板端执行失败", 0x02: "板端不支持该命令",
                0x81: "板端应答超时", 0x82: "板端应答格式或校验错误",
                0x85: "参数无效", 0x86: "模组未就绪，请检查供电",
            }
            if detail:
                return f"{base} detail=0x{detail:02X}({meanings.get(detail, '未知')})"
        if frame.cmd_id == CTRL_CMD_STATUS_GET and len(frame.payload) >= 9:
            _, pwr, ws, bt, vol, mode, em, um, chg = frame.payload[:9]
            chg_str = "充电中" if chg else ""
            return f"{base} pwr={pwr} work={ws} bt={bt} vol={vol} mode={mode} enabled=0x{em:02X} us=0x{um:02X} {chg_str}"
        if frame.cmd_id == CTRL_CMD_STATUS_GET and len(frame.payload) >= 8:
            _, pwr, ws, bt, vol, mode, em, um = frame.payload[:8]
            return f"{base} pwr={pwr} work={ws} bt={bt} vol={vol} mode={mode} enabled=0x{em:02X} us=0x{um:02X}"
        if frame.cmd_id == CTRL_CMD_VOLUME_GET and len(frame.payload) >= 2:
            return f"{base} volume={frame.payload[1]}"
        if frame.cmd_id == CTRL_CMD_CALM_MUSIC_SELECT and len(frame.payload) >= 2:
            file_name = ("calm1.wav", "calm2.wav")
            index = frame.payload[1]
            return f"{base} index={index} file={file_name[index] if index < len(file_name) else '?'}"
        if frame.cmd_id == CTRL_CMD_OWNER_REC_PLAY and len(frame.payload) >= 1:
            src_name = ["saved", "tmp"]
            src = frame.payload[1] if len(frame.payload) >= 2 else 0
            return f"{base} src={src}({src_name[src] if src < len(src_name) else '?'})"
        if frame.cmd_id == CTRL_CMD_OWNER_REC_SAVE and len(frame.payload) >= 2:
            return f"{base} duration={frame.payload[1]}s"
        if frame.cmd_id == CTRL_CMD_OWNER_REC_INFO_GET and len(frame.payload) >= 3:
            return f"{base} exist={frame.payload[1]} duration={frame.payload[2]}s"
        if frame.cmd_id == CTRL_CMD_CALM_MODE_GET and len(frame.payload) >= 5:
            return f"{base} mode={frame.payload[1]} us_order={list(frame.payload[2:5])}"
        if frame.cmd_id == CTRL_CMD_CALM_STRATEGY_GET:
            p = frame.payload
            if len(p) >= 4 and p[0] == 0x00:
                idx = 1
                mode = p[idx]
                idx += 1
                enabled = p[idx]
                idx += 1
                measure_cnt = p[idx]
                idx += 1

                if measure_cnt > 4 or idx + measure_cnt + 1 > len(p):
                    return f"{base} [ERR] invalid measure section payload={p.hex()}"

                measure_order = list(p[idx : idx + measure_cnt])
                idx += measure_cnt

                us_cnt = p[idx]
                idx += 1
                if us_cnt > 3 or idx + us_cnt > len(p):
                    return f"{base} [ERR] invalid ultrasonic section payload={p.hex()}"

                us_order = list(p[idx : idx + us_cnt])

                def _measure_name(v: int) -> str:
                    return {1: "music", 2: "owner_voice", 3: "ultrasonic", 4: "snack_feed"}.get(v, f"unknown({v})")

                def _us_name(v: int) -> str:
                    return {1: "25k", 2: "30k", 3: "25k+30k"}.get(v, f"unknown({v})")

                measure_names = [_measure_name(v) for v in measure_order]
                us_names = [_us_name(v) for v in us_order]
                mode_name = "auto" if mode == 0 else ("manual" if mode == 1 else f"unknown({mode})")
                return (
                    f"{base} mode={mode}({mode_name}) enabledMask=0x{enabled:02X} "
                    f"measureOrder={measure_order}({measure_names}) "
                    f"usOrder={us_order}({us_names})"
                )
            return f"{base} payload={p.hex()}"
        if frame.cmd_id == CTRL_CMD_CALM_RECORD_GET:
            p = frame.payload
            # 新格式 12 字节: [status, entryIdx, totalEntries, session_id(4LE), type, ts(4)]
            if len(p) >= 12 and p[0] == 0x00:
                entry_idx = p[1]
                total_entries = p[2]
                session_id = int.from_bytes(p[3:7], "little", signed=False)
                entry_type = p[7]
                ts = int.from_bytes(p[8:12], "little", signed=False)

                type_names = {
                    0x01: "BARK",
                    0x02: "MUSIC",
                    0x03: "OWNER",
                    0x04: "US_25K",
                    0x05: "US_30K",
                    0x06: "US_DUAL",
                    0x07: "SNACK",
                    0x10: "SUCCESS",
                    0x11: "FAIL",
                }
                tname = type_names.get(entry_type, f"UNKNOWN(0x{entry_type:02X})")
                return (
                    f"{base} entry {entry_idx}/{total_entries} "
                    f"type=0x{entry_type:02X}({tname}) ts={ts} "
                    f"session_id={session_id}"
                )
            if len(p) == 1 and p[0] == 0x00:
                return f"{base} no records"
            return f"{base} payload={p.hex()}"
        if frame.cmd_id == CTRL_CMD_CALM_RECORD_DELETE:
            p = frame.payload
            if len(p) >= 1 and p[0] == 0x00:
                return f"{base} OK"
            return f"{base} status=0x{p[0]:02X}" if p else f"{base} payload empty"
        if frame.cmd_id == CTRL_CMD_UID_GET and len(frame.payload) >= 2:
            return f"{base} payload={frame.payload.hex()}"

        if frame.cmd_id == CTRL_CMD_SOC_ERROR and len(frame.payload) >= 1:
            return f"{base} errCode=0x{frame.payload[0]:02x}"

        return f"{base} payload={frame.payload.hex()}"

    def _decode_soc_event(self, frame: CtrlFrame, base: str) -> str:
        p = frame.payload
        if frame.cmd_id == CTRL_CMD_WORK_STATE_CHANGED and len(p) >= 2:
            ws = p[0]
            reason = p[1]
            ws_name = MainWindow.WORK_STATE_NAMES.get(ws, f"未知({ws})")
            reason_name = MainWindow.WORK_REASON_NAMES.get(reason, f"未知({reason})")
            return f"{base} workState={ws}({ws_name}) reason={reason}({reason_name})"

        if frame.cmd_id == CTRL_CMD_SOC_SESSION_START and len(p) >= 8:
            sid = int.from_bytes(p[0:4], "little", signed=False)
            ts_val = int.from_bytes(p[4:8], "little", signed=False)
            return f"{base} session_id={sid} bark_ts={ts_val}"

        if frame.cmd_id == CTRL_CMD_SOC_MEASURE_EXEC and len(p) >= 11:
            sid = int.from_bytes(p[0:4], "little", signed=False)
            step = p[4]
            measure = p[5]
            sub = p[6]
            ts_val = int.from_bytes(p[7:11], "little", signed=False)
            m_name = MainWindow.MEASURE_NAMES.get(measure, f"未知({measure})")
            if measure == 3:
                sub_name = MainWindow.US_SUB_NAMES.get(sub, f"未知({sub})")
                m_name += f"({sub_name})"
            return f"{base} session_id={sid} step={step} measure={measure}({m_name}) ts={ts_val}"

        if frame.cmd_id == CTRL_CMD_SOC_SESSION_RESULT and len(p) >= 11:
            sid = int.from_bytes(p[0:4], "little", signed=False)
            result = p[4]
            ts_val = int.from_bytes(p[5:9], "little", signed=False)
            ok_measure = p[9]
            ok_sub = p[10]
            reward = p[11] if len(p) >= 12 else 0
            result_str = "成功" if result == 1 else "失败"
            if result == 1 and reward:
                result_str += "+零食奖励"
            m_name = MainWindow.MEASURE_NAMES.get(ok_measure, f"未知({ok_measure})")
            return f"{base} session_id={sid} result={result}({result_str}) ok_measure={ok_measure}({m_name}) reward={reward} ts={ts_val}"

        if frame.cmd_id == CTRL_CMD_CALM_RECORD_NOTIFY and len(p) >= 1:
            return f"{base} recordCount={p[0]}"
        if frame.cmd_id == CTRL_CMD_CALM_MUSIC_DONE and len(p) >= 1:
            files = ("calm1.wav", "calm2.wav")
            index = p[0]
            return f"{base} index={index} file={files[index] if index < len(files) else '?'}"

        return f"{base} payload={p.hex()}"

    def _handle_bat_notify(self, raw: bytes) -> None:
        """接收 Battery Level 特征通知"""
        if len(raw) >= 1:
            self._bat_percent = raw[0]

    def _handle_log_notify(self, raw: bytes) -> None:
        """接收 Log TX 特征通知，按行缓冲输出"""
        if not hasattr(self, '_log_buf'):
            self._log_buf = b''
        self._log_buf += raw
        while b'\n' in self._log_buf:
            line, self._log_buf = self._log_buf.split(b'\n', 1)
            line = line.rstrip(b'\r')
            if line:
                try:
                    text = line.decode("utf-8", errors="replace")
                    self._log(f"[LOG] {text}")
                except Exception:
                    self._log(f"[LOG][RAW] {line.hex()}")

    def _handle_notify(self, raw: bytes) -> None:
        frame = parse_ctrl_frame(raw)
        if not frame:
            self._log(f"[BLE][RAW] {raw.hex()}")
            return
        if (
            frame.msg_type == CTRL_MSG_TYPE_EVENT
            and frame.cmd_id == CTRL_CMD_TEXT_CHUNK
        ):
            payload = frame.payload
            if len(payload) < 4:
                self._log(f"[EVENT][TEXT_CHUNK][SHORT] {payload.hex()}")
                return
            transfer_id, chunk_index, chunk_total, data_len = payload[:4]
            if chunk_total == 0 or data_len > len(payload) - 4:
                self._log(f"[EVENT][TEXT_CHUNK][ERR] payload={payload.hex()}")
                return
            session = self._chunk_sessions.get(transfer_id)
            if session is None or session.get("total") != chunk_total:
                session = {"total": chunk_total, "parts": {}}
                self._chunk_sessions[transfer_id] = session
            parts = session["parts"]
            if isinstance(parts, dict):
                parts[chunk_index] = bytes(payload[4 : 4 + data_len])
                if len(parts) >= chunk_total:
                    merged = b"".join(parts.get(i, b"") for i in range(chunk_total))
                    text = merged.decode("utf-8", errors="ignore").strip()
                    if text:
                        self._log(f"[EVENT][TEXT] {text}")
                    self._chunk_sessions.pop(transfer_id, None)
            return
        # RSP 和 EVENT（除 TEXT_CHUNK 外）都放入 rsp_frames 队列供 UI 更新
        if frame.msg_type == CTRL_MSG_TYPE_RSP or frame.msg_type == CTRL_MSG_TYPE_EVENT:
            self.rsp_frames.put(frame)
            self._log(self._decode_rsp(frame))
            return
        self._log(
            f"[EVENT] cmd={CMD_NAME.get(frame.cmd_id, hex(frame.cmd_id))} payload={frame.payload.hex()}"
        )

    async def _worker(self) -> None:
        while not self.stop_event.is_set():
            self.connect_req.wait(0.2)
            if not self.connect_req.is_set():
                continue
            self.connect_req.clear()
            if not self.address:
                self._log("[BLE] 地址为空")
                continue
            try:
                self._log(f"[BLE] connecting {self.address}")
                async with BleakClient(self.address, timeout=15.0) as client:
                    await _bleak_ensure_gatt_ready(client)
                    tx_char = _find_char(client, _uuid_candidates(CTRL_TX_RAW_BYTES))
                    rx_char = _find_char(client, _uuid_candidates(CTRL_RX_RAW_BYTES))
                    log_char = _find_char(client, _uuid_candidates(CTRL_LOG_RAW_BYTES))
                    bat_char = None
                    for svc in client.services:
                        for ch in svc.characteristics:
                            if str(ch.uuid).lower() == BATTERY_LEVEL_UUID.lower():
                                bat_char = ch
                                break
                    if not tx_char or not rx_char:
                        self._log("[BLE] Ctrl RX/TX 特征未找到")
                        continue

                    def _on_notify(_h, data: bytearray):
                        self._handle_notify(bytes(data))

                    await client.start_notify(tx_char, _on_notify)

                    if log_char:
                        def _on_log_notify(_h, data: bytearray):
                            self._handle_log_notify(bytes(data))
                        await client.start_notify(log_char, _on_log_notify)
                        self._log("[BLE] Log TX 特征已订阅")
                    else:
                        self._log("[BLE] Log TX 特征未找到")

                    if bat_char:
                        def _on_bat_notify(_h, data: bytearray):
                            self._handle_bat_notify(bytes(data))
                        await client.start_notify(bat_char, _on_bat_notify)
                        self._log("[BLE] Battery 特征已订阅")
                    else:
                        self._log("[BLE] Battery 特征未找到")

                    ota_char = _find_char(client, _uuid_candidates(OTA_DATA_RAW_BYTES))
                    write_lock = asyncio.Lock()
                    ota_task = None
                    self._conn_epoch += 1
                    self.connected = True
                    self._log("[BLE] connected")
                    try:
                        while client.is_connected and not self.stop_event.is_set():
                            if self.disconnect_req.is_set():
                                self.disconnect_req.clear()
                                self._log("[BLE] disconnect requested")
                                break
                            with self._ota_lock:
                                request, self._ota_request = self._ota_request, None
                            if request is not None:
                                path, epoch = request
                                if epoch == self._conn_epoch:
                                    ota_task = asyncio.create_task(self._send_ota(client, ota_char, path, write_lock))
                                else:
                                    self._set_ota_state(False, 0, "OTA 请求所属连接已断开")
                            try:
                                cmd_id, payload, desc, epoch = self.cmd_q.get_nowait()
                                if epoch is not None and epoch != self._conn_epoch:
                                    continue  # Do not replay a hardware test after reconnecting.
                                seq = self.seq & 0xFF
                                self.seq = (self.seq + 1) & 0xFF
                                frame = build_ctrl_cmd_frame(cmd_id, seq, payload)
                                async with write_lock:
                                    await client.write_gatt_char(rx_char, frame, response=False)
                                self._log(
                                    f"[SEND] {desc} cmd={CMD_NAME.get(cmd_id, hex(cmd_id))} seq={seq} len={len(payload)} payload={payload.hex()}"
                                )
                            except queue.Empty:
                                pass
                            await asyncio.sleep(0.05)
                    finally:
                        with self._ota_lock:
                            self.connected = False
                            pending_ota = self._ota_request is not None
                            self._ota_request = None
                        if pending_ota:
                            self._set_ota_state(False, 0, "BLE 已断开，未开始升级")
                        if ota_task is not None and not ota_task.done():
                            ota_task.cancel()
                            await asyncio.gather(ota_task, return_exceptions=True)
                    try:
                        await client.stop_notify(tx_char)
                        if log_char:
                            await client.stop_notify(log_char)
                    except Exception:
                        pass
                    self._log("[BLE] disconnected")
            except Exception as ex:
                self.connected = False
                self._log(f"[BLE] error: {ex}")


class MainWindow(QtWidgets.QWidget):
    def __init__(self, controller: BleController, default_addr: str):
        super().__init__()
        self.ctrl = controller
        self.setWindowTitle("BLE 控制台（蛋安抚器）")
        self.resize(1200, 760)
        self._setup_ui(default_addr)
        self._setup_timer()
        self._init_soothe_display()

    def _setup_ui(self, default_addr: str) -> None:
        root = QtWidgets.QVBoxLayout(self)
        conn = QtWidgets.QHBoxLayout()
        self.addr = QtWidgets.QLineEdit(default_addr)
        self.addr.setPlaceholderText("BLE 地址，例如 AA:BB:CC:DD:EE:FF")
        self.status = QtWidgets.QLabel("未连接")
        btn_conn = QtWidgets.QPushButton("连接")
        btn_disconn = QtWidgets.QPushButton("断开")
        btn_conn.clicked.connect(lambda: self.ctrl.request_connect(self.addr.text()))
        btn_disconn.clicked.connect(self.ctrl.request_disconnect)
        conn.addWidget(QtWidgets.QLabel("设备地址:"))
        conn.addWidget(self.addr, 1)
        conn.addWidget(btn_conn)
        conn.addWidget(btn_disconn)
        conn.addWidget(self.status)
        self.lbl_charging = QtWidgets.QLabel("")
        conn.addWidget(self.lbl_charging)
        root.addLayout(conn)

        ota_box = QtWidgets.QGroupBox("固件 OTA")
        ota_row = QtWidgets.QHBoxLayout(ota_box)
        self.ota_path = QtWidgets.QLineEdit(str(OTA_FIRMWARE_PATH))
        self.ota_path.setPlaceholderText("选择安抚蛋固件 BIN")
        self.ota_path.setReadOnly(True)
        btn_ota_file = QtWidgets.QPushButton("选择固件")
        btn_ota_file.clicked.connect(self._select_ota_firmware)
        self.btn_ota_start = QtWidgets.QPushButton("开始升级")
        self.btn_ota_start.setEnabled(False)
        self.btn_ota_start.clicked.connect(self._start_ota)
        self.ota_progress = QtWidgets.QProgressBar()
        self.ota_status = QtWidgets.QLabel("等待选择固件")
        ota_row.addWidget(self.ota_path, 2)
        ota_row.addWidget(btn_ota_file)
        ota_row.addWidget(self.btn_ota_start)
        ota_row.addWidget(self.ota_progress, 1)
        ota_row.addWidget(self.ota_status)
        root.addWidget(ota_box)

        grid = QtWidgets.QGridLayout()
        root.addLayout(grid)

        # 基础控制
        box_basic = QtWidgets.QGroupBox("基础接口")
        b1 = QtWidgets.QGridLayout(box_basic)
        self.sp_volume = QtWidgets.QSpinBox()
        self.sp_volume.setRange(0, 100)
        btns = [
            ("状态查询", lambda: self._send(CTRL_CMD_STATUS_GET, b"", "STATUS_GET")),
            ("开机", lambda: self._send(CTRL_CMD_POWER_CTRL, bytes([1]), "POWER ON")),
            ("关机", lambda: self._send(CTRL_CMD_POWER_CTRL, bytes([0]), "POWER OFF")),
            (
                "音量设置",
                lambda: self._send(
                    CTRL_CMD_VOLUME_SET, bytes([self.sp_volume.value()]), "VOLUME_SET"
                ),
            ),
            ("音量查询", lambda: self._send(CTRL_CMD_VOLUME_GET, b"", "VOLUME_GET")),
            ("恢复出厂(仅清数据)", lambda: self._send(CTRL_CMD_FACTORY_RESET, bytes([1]), "FACTORY_RESET reason=1")),
            ("时间同步(当前)", self._send_time_now),
            ("UID 查询", lambda: self._send(CTRL_CMD_UID_GET, b"", "UID_GET")),
        ]
        for i, (txt, fn) in enumerate(btns):
            btn = QtWidgets.QPushButton(txt)
            btn.clicked.connect(fn)
            b1.addWidget(btn, i // 2, (i % 2) * 2, 1, 2)
        # b1.addWidget(QtWidgets.QLabel("音量"), 1, 1)
        b1.addWidget(self.sp_volume, 1, 3)
        # self.lbl_status_query = QtWidgets.QLabel("状态查询结果：-")
        # b1.addWidget(self.lbl_status_query, 4, 0, 1, 4)
        grid.addWidget(box_basic, 0, 0)

        # 录音控制
        box_rec = QtWidgets.QGroupBox("主人录音接口")
        b2 = QtWidgets.QGridLayout(box_rec)
        rec_btns = [
            ("开始录制", CTRL_CMD_OWNER_REC_START),
            ("结束录制", CTRL_CMD_OWNER_REC_STOP),
            ("停止播放", CTRL_CMD_OWNER_REC_PLAY_STOP),
            ("删除录音", CTRL_CMD_OWNER_REC_DELETE),
            ("录音信息", CTRL_CMD_OWNER_REC_INFO_GET),
            ("保存音频", CTRL_CMD_OWNER_REC_SAVE),
        ]
        for i, (txt, cmd) in enumerate(rec_btns):
            btn = QtWidgets.QPushButton(txt)
            btn.clicked.connect(lambda _=False, c=cmd, t=txt: self._send(c, b"", t))
            b2.addWidget(btn, i // 2, i % 2)
        # 播放区域（带源选择）
        play_row = len(rec_btns) // 2 + (1 if len(rec_btns) % 2 else 0)
        b2.addWidget(QtWidgets.QLabel("播放源:"), play_row, 0)
        self.cmb_play_src = QtWidgets.QComboBox()
        self.cmb_play_src.addItem("已保存音频", 0)
        self.cmb_play_src.addItem("tmp 未保存", 1)
        b2.addWidget(self.cmb_play_src, play_row, 1)
        btn_play = QtWidgets.QPushButton("试听播放")
        btn_play.clicked.connect(self._send_owner_rec_play)
        b2.addWidget(btn_play, play_row, 2)
        grid.addWidget(box_rec, 0, 1)

        # 安抚音乐播放
        box_music = QtWidgets.QGroupBox("安抚音乐")
        bm = QtWidgets.QGridLayout(box_music)
        bm.addWidget(QtWidgets.QLabel("音频文件:"), 0, 0)
        self.cmb_calm_music = QtWidgets.QComboBox()
        self.cmb_calm_music.addItem("安抚音频 1 (calm1.wav)", 0)
        self.cmb_calm_music.addItem("安抚音频 2 (calm2.wav)", 1)
        bm.addWidget(self.cmb_calm_music, 0, 1, 1, 2)
        btn_music_select = QtWidgets.QPushButton("设置所选音频")
        btn_music_query = QtWidgets.QPushButton("查询当前音频")
        btn_music_play = QtWidgets.QPushButton("开始播放安抚音乐")
        btn_music_stop = QtWidgets.QPushButton("停止播放安抚音乐")
        btn_music_select.clicked.connect(self._send_calm_music_select)
        btn_music_query.clicked.connect(self._query_calm_music_select)
        btn_music_play.clicked.connect(
            lambda: self._send(CTRL_CMD_CALM_MUSIC_PLAY, b"", "CALM_MUSIC_PLAY")
        )
        btn_music_stop.clicked.connect(
            lambda: self._send(CTRL_CMD_CALM_MUSIC_PLAY_STOP, b"", "CALM_MUSIC_PLAY_STOP")
        )
        bm.addWidget(btn_music_select, 1, 0, 1, 3)
        bm.addWidget(btn_music_play, 2, 0, 1, 2)
        bm.addWidget(btn_music_stop, 2, 2)
        bm.addWidget(btn_music_query, 3, 0, 1, 3)
        grid.addWidget(box_music, 0, 2)

        # 超声波模块控制
        box_ultra = QtWidgets.QGroupBox("超声波板 BLE 调试")
        bu = QtWidgets.QGridLayout(box_ultra)
        ultra_btns = [
            ("25KHz",     CTRL_CMD_ULTRA_SET_25K),
            ("30KHz",     CTRL_CMD_ULTRA_SET_30K),
            ("双频",      CTRL_CMD_ULTRA_SET_DUAL),
            ("供电开",    CTRL_CMD_ULTRA_POWER, b"\x01"),
            ("供电关",    CTRL_CMD_ULTRA_POWER, b"\x00"),
            ("变压器开",  CTRL_CMD_ULTRA_TRANS_ON),
            ("变压器关",  CTRL_CMD_ULTRA_TRANS_OFF),
            ("发射",      CTRL_CMD_ULTRA_EMIT_ON),
            ("停止",      CTRL_CMD_ULTRA_EMIT_OFF),
        ]
        for i, item in enumerate(ultra_btns):
            txt, cmd = item[0], item[1]
            pl = item[2] if len(item) > 2 else b""
            btn = QtWidgets.QPushButton(txt)
            btn.clicked.connect(lambda _=False, c=cmd, p=pl, t=txt: self._send(c, p, t))
            bu.addWidget(btn, i // 3, i % 3)
        self.ultra_light = QtWidgets.QComboBox()
        self.ultra_light.addItem("RGB 灯 1", CTRL_CMD_ULTRA_RGB1)
        self.ultra_light.addItem("RGB 灯 2", CTRL_CMD_ULTRA_RGB2)
        self.ultra_light_mode = QtWidgets.QComboBox()
        for label in ("关闭", "常亮", "闪烁"):
            self.ultra_light_mode.addItem(label)
        bu.addWidget(self.ultra_light, 3, 0)
        bu.addWidget(self.ultra_light_mode, 3, 1, 1, 2)
        self.ultra_colors = [QtWidgets.QCheckBox(label) for label in ("红", "绿", "蓝")]
        self.ultra_colors[0].setChecked(True)
        for column, check in enumerate(self.ultra_colors):
            bu.addWidget(check, 4, column)
        self.ultra_light_mode.currentIndexChanged.connect(self._update_ultra_light)
        self.ultra_light_hz = QtWidgets.QSpinBox()
        self.ultra_light_hz.setRange(1, 50)
        self.ultra_light_hz.setValue(2)
        self.ultra_light_hz.setSuffix(" Hz")
        bu.addWidget(self.ultra_light_hz, 5, 0)
        btn_light = QtWidgets.QPushButton("发送灯光命令")
        btn_light.clicked.connect(self._send_ultra_light)
        bu.addWidget(btn_light, 5, 1, 1, 2)
        self._update_ultra_light()
        hint = QtWidgets.QLabel("先选频率，再开变压器和发射。\nUART 应答见下方日志。")
        hint.setWordWrap(True)
        bu.addWidget(hint, 6, 0, 1, 3)
        grid.addWidget(box_ultra, 0, 3)

        box_motor = QtWidgets.QGroupBox("电机 BLE 调试")
        motor = QtWidgets.QGridLayout(box_motor)
        for column, (label, direction) in enumerate((("正转", 1), ("反转", 2), ("停止", 0))):
            button = QtWidgets.QPushButton(label)
            button.clicked.connect(lambda _=False, d=direction, t=label: self._send_motor(d, t))
            motor.addWidget(button, 0, column)
        grid.addWidget(box_motor, 1, 3)

        # 安抚模式
        box_mode = QtWidgets.QGroupBox("安抚模式接口")
        b3 = QtWidgets.QGridLayout(box_mode)
        self.cmb_mode = QtWidgets.QComboBox()
        self.cmb_mode.addItem("自动调整(0)", 0)
        self.cmb_mode.addItem("人工干预(1)", 1)
        btn_mode_set = QtWidgets.QPushButton("模式设置")
        btn_mode_get = QtWidgets.QPushButton("模式查询")
        btn_mode_set.clicked.connect(self._send_mode_set)
        btn_mode_get.clicked.connect(
            lambda: self._send(CTRL_CMD_CALM_MODE_GET, b"", "CALM_MODE_GET")
        )
        b3.addWidget(QtWidgets.QLabel("模式:"), 0, 0)
        b3.addWidget(self.cmb_mode, 0, 1)
        b3.addWidget(btn_mode_set, 1, 0)
        b3.addWidget(btn_mode_get, 1, 1)
        self.lbl_mode_query = QtWidgets.QLabel("模式查询结果：-")
        b3.addWidget(self.lbl_mode_query, 2, 0, 1, 2)
        grid.addWidget(box_mode, 1, 0)

        # 安抚过程实时显示
        box_soothe = QtWidgets.QGroupBox("安抚过程实时显示")
        bs = QtWidgets.QVBoxLayout(box_soothe)
        self.lbl_soothe_state = QtWidgets.QLabel("状态：等待中")
        self.lbl_soothe_session = QtWidgets.QLabel("会话：-")
        self.lbl_soothe_measure = QtWidgets.QLabel("当前措施：-")
        self.lbl_soothe_result = QtWidgets.QLabel("结果：-")
        self.lbl_soothe_state.setWordWrap(True)
        self.lbl_soothe_session.setWordWrap(True)
        self.lbl_soothe_measure.setWordWrap(True)
        self.lbl_soothe_result.setWordWrap(True)
        bs.addWidget(self.lbl_soothe_state)
        bs.addWidget(self.lbl_soothe_session)
        bs.addWidget(self.lbl_soothe_measure)
        bs.addWidget(self.lbl_soothe_result)
        grid.addWidget(box_soothe, 0, 4)

        # 安抚记录操作
        box_record = QtWidgets.QGroupBox("安抚记录操作")
        br = QtWidgets.QGridLayout(box_record)
        self.btn_record_get = QtWidgets.QPushButton("获取安抚记录")
        self.btn_record_del = QtWidgets.QPushButton("删除当前记录")
        self.btn_record_get.clicked.connect(self._send_record_get)
        self.btn_record_del.clicked.connect(self._send_record_del)
        self.lbl_record_info = QtWidgets.QLabel("记录信息：-")
        self.lbl_record_info.setWordWrap(True)
        self.txt_record_detail = QtWidgets.QTextEdit()
        self.txt_record_detail.setReadOnly(True)
        self.txt_record_detail.setMaximumHeight(120)
        br.addWidget(self.btn_record_get, 0, 0)
        br.addWidget(self.btn_record_del, 0, 1)
        br.addWidget(self.lbl_record_info, 1, 0, 1, 2)
        br.addWidget(self.txt_record_detail, 2, 0, 1, 2)
        grid.addWidget(box_record, 1, 2)

        self._init_record_state()

        # 安抚策略
        box_strategy = QtWidgets.QGroupBox("安抚策略接口")
        b4 = QtWidgets.QGridLayout(box_strategy)
        self.chk_music = QtWidgets.QCheckBox("音乐")
        self.chk_owner = QtWidgets.QCheckBox("主人录音")
        self.chk_us = QtWidgets.QCheckBox("超声")
        self.chk_snack = QtWidgets.QCheckBox("零食投喂")
        self.chk_music.setChecked(True)
        self.chk_us.setChecked(True)
        self.ed_measure_order = QtWidgets.QLineEdit("1,3")
        self.ed_us_order = QtWidgets.QLineEdit("1,2,3")
        self.cmb_strategy_mode = QtWidgets.QComboBox()
        self.cmb_strategy_mode.addItem("自动策略(0)", 0)
        self.cmb_strategy_mode.addItem("手动策略(1)", 1)
        btn_strategy_set = QtWidgets.QPushButton("策略设置")
        btn_strategy_get = QtWidgets.QPushButton("策略查询")
        btn_strategy_set.clicked.connect(self._send_strategy_set)
        btn_strategy_get.clicked.connect(self._send_strategy_get)
        b4.addWidget(self.chk_music, 0, 0)
        b4.addWidget(self.chk_owner, 0, 1)
        b4.addWidget(self.chk_us, 0, 2)
        b4.addWidget(self.chk_snack, 0, 3)
        b4.addWidget(QtWidgets.QLabel("措施顺序(1,2,3,4):"), 1, 0)
        b4.addWidget(self.ed_measure_order, 1, 1, 1, 3)
        b4.addWidget(QtWidgets.QLabel("超声顺序(1,2,3):"), 2, 0)
        b4.addWidget(self.ed_us_order, 2, 1, 1, 3)
        b4.addWidget(QtWidgets.QLabel("查询策略:"), 3, 0)
        b4.addWidget(self.cmb_strategy_mode, 3, 1)
        b4.addWidget(btn_strategy_set, 4, 1)
        b4.addWidget(btn_strategy_get, 4, 2)
        # 零食奖励开关（0x35/0x36）：安抚成功时是否附带投喂一次零食
        self.chk_reward = QtWidgets.QCheckBox("零食奖励(成功时投喂)")
        btn_reward_set = QtWidgets.QPushButton("奖励设置")
        btn_reward_get = QtWidgets.QPushButton("奖励查询")
        btn_reward_set.clicked.connect(self._send_reward_set)
        btn_reward_get.clicked.connect(self._send_reward_get)
        self.lbl_reward_query = QtWidgets.QLabel("零食奖励开关：-")
        b4.addWidget(self.chk_reward, 5, 0)
        b4.addWidget(btn_reward_set, 5, 1)
        b4.addWidget(btn_reward_get, 5, 2)
        self.lbl_strategy_query = QtWidgets.QLabel("策略查询结果：-")
        b4.addWidget(self.lbl_strategy_query, 6, 0, 1, 3)
        grid.addWidget(box_strategy, 1, 1)

        self.log = QtWidgets.QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.document().setDefaultFont(QtGui.QFont("Consolas", 10))
        btn_clear = QtWidgets.QPushButton("清空日志")
        btn_clear.clicked.connect(self.log.clear)
        root.addWidget(btn_clear, 0)
        root.addWidget(self.log, 1)

    def _select_ota_firmware(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "选择安抚蛋固件", self.ota_path.text(), "Telink 固件 (*.bin)"
        )
        if path:
            self.ota_path.setText(path)

    def _start_ota(self) -> None:
        if self.ctrl.start_ota(self.ota_path.text()):
            self.btn_ota_start.setEnabled(False)

    def _setup_timer(self) -> None:
        self.timer = QtCore.QTimer(self)
        self.timer.setInterval(80)
        self.timer.timeout.connect(self._flush_log)
        self.timer.start()

    def _send(self, cmd: int, payload: bytes, desc: str) -> None:
        self.ctrl.send_cmd(cmd, payload, desc)

    def _send_motor(self, direction: int, label: str) -> None:
        self._send(CTRL_CMD_MOTOR_SET, bytes((direction,)), f"电机{label}")

    def _update_ultra_light(self) -> None:
        enabled = self.ultra_light_mode.currentIndex() != 0
        for check in self.ultra_colors:
            check.setEnabled(enabled)
        self.ultra_light_hz.setEnabled(self.ultra_light_mode.currentIndex() == 2)

    def _send_ultra_light(self) -> None:
        cmd = self.ultra_light.currentData()
        mode = self.ultra_light_mode.currentIndex()
        color = sum(1 << i for i, check in enumerate(self.ultra_colors) if check.isChecked()) if mode else 0
        if mode and not color:
            self.ctrl._log("[ULTRA] 常亮或闪烁时，请至少选择一种颜色")
            return
        hz = self.ultra_light_hz.value() if mode == 2 else 0
        self._send(cmd, bytes((mode, color, hz)), self.ultra_light.currentText())

    def _send_time_now(self) -> None:
        epoch = int(datetime.datetime.now().timestamp())
        tz_q15 = int(
            datetime.datetime.now().astimezone().utcoffset().total_seconds() // 900
        )
        payload = bytes(
            [
                epoch & 0xFF,
                (epoch >> 8) & 0xFF,
                (epoch >> 16) & 0xFF,
                (epoch >> 24) & 0xFF,
                tz_q15 & 0xFF,
            ]
        )
        self._send(
            CTRL_CMD_TIME_SET, payload, f"TIME_SET epoch={epoch} tz_q15={tz_q15}"
        )

    def _parse_csv_u8(self, txt: str) -> Optional[list]:
        try:
            if not txt.strip():
                return []
            arr = [int(x.strip()) for x in txt.split(",") if x.strip()]
            for v in arr:
                if v < 0 or v > 255:
                    return None
            return arr
        except Exception:
            return None

    def _send_owner_rec_play(self) -> None:
        src = int(self.cmb_play_src.currentData())
        self._send(CTRL_CMD_OWNER_REC_PLAY, bytes([src]), f"OWNER_REC_PLAY src={src}")

    def _send_calm_music_select(self) -> None:
        index = int(self.cmb_calm_music.currentData())
        self._send(
            CTRL_CMD_CALM_MUSIC_SELECT,
            bytes([index]),
            f"CALM_MUSIC_SELECT index={index}",
        )

    def _query_calm_music_select(self) -> None:
        self._send(CTRL_CMD_CALM_MUSIC_SELECT, b"", "CALM_MUSIC_SELECT query")

    def _send_mode_set(self) -> None:
        mode = int(self.cmb_mode.currentData())
        self._send(CTRL_CMD_CALM_MODE_SET, bytes([mode]), f"CALM_MODE_SET mode={mode}")

    def _send_strategy_set(self) -> None:
        mode = int(self.cmb_strategy_mode.currentData())
        enabled = 0
        if self.chk_music.isChecked():
            enabled |= 1 << 0
        if self.chk_owner.isChecked():
            enabled |= 1 << 1
        if self.chk_us.isChecked():
            enabled |= 1 << 2
        if self.chk_snack.isChecked():
            enabled |= 1 << 3
        if enabled == 0:
            QtWidgets.QMessageBox.warning(self, "参数错误", "至少勾选一种安抚措施")
            return

        measure_order = self._parse_csv_u8(self.ed_measure_order.text())
        us_order = self._parse_csv_u8(self.ed_us_order.text())
        if measure_order is None or us_order is None:
            QtWidgets.QMessageBox.warning(
                self, "参数错误", "顺序输入格式错误，请用逗号分隔整数"
            )
            return
        if mode == 0 and ((enabled & (1 << 3)) or 4 in measure_order):
            QtWidgets.QMessageBox.warning(
                self, "参数错误", "自动策略禁止配置零食投喂"
            )
            return
        if len(measure_order) > 4 or len(us_order) > 3:
            QtWidgets.QMessageBox.warning(
                self, "参数错误", "措施顺序最多 4 项，超声顺序最多 3 项"
            )
            return

        payload = bytes(
            [mode, enabled, len(measure_order)]
            + measure_order
            + [len(us_order)]
            + us_order
        )
        self._send(CTRL_CMD_CALM_STRATEGY_SET, payload, "CALM_STRATEGY_SET")

    def _send_reward_set(self) -> None:
        enabled = 1 if self.chk_reward.isChecked() else 0
        self._send(
            CTRL_CMD_REWARD_FLAG_SET,
            bytes([enabled]),
            f"REWARD_FLAG_SET enabled={enabled}",
        )

    def _send_reward_get(self) -> None:
        self._send(CTRL_CMD_REWARD_FLAG_GET, b"", "REWARD_FLAG_GET")

    def _flush_log(self) -> None:
        self._flush_rsp_frames()
        lines = []
        while True:
            try:
                lines.append(self.ctrl.lines.get_nowait())
            except queue.Empty:
                break
        if lines:
            self.log.appendPlainText("\n".join(lines))
            self.log.verticalScrollBar().setValue(
                self.log.verticalScrollBar().maximum()
            )
        # 连接建立瞬间自动查询零食奖励开关，恢复 UI 勾选态
        now_conn = self.ctrl.connected
        if now_conn and not getattr(self, "_conn_prev", False):
            self._send(CTRL_CMD_REWARD_FLAG_GET, b"", "REWARD_FLAG_GET")
        self._conn_prev = now_conn
        self.status.setText("已连接" if now_conn else "未连接")
        ota_active, ota_percent, ota_message = self.ctrl.ota_state()
        self.btn_ota_start.setEnabled(now_conn and not ota_active and bool(self.ota_path.text()))
        self.ota_progress.setValue(ota_percent)
        self.ota_status.setText(ota_message)
        # 每 tick 刷新电池显示
        bat = getattr(self.ctrl, '_bat_percent', 0)
        chg = getattr(self.ctrl, '_charging', 0)
        icon = self._battery_icon(bat, chg)
        self.lbl_charging.setText(f"{icon} {bat}%")
        if chg:
            self.lbl_charging.setStyleSheet("color: #00FF00; font-weight: bold;")
        else:
            self.lbl_charging.setStyleSheet("color: #FFFFFF;")

    def _flush_rsp_frames(self) -> None:
        while True:
            try:
                frame = self.ctrl.rsp_frames.get_nowait()
            except queue.Empty:
                break
            self._apply_rsp_to_ui(frame)

    def _apply_rsp_to_ui(self, frame: CtrlFrame) -> None:
        if not frame.payload:
            return

        # SOC 事件：payload 首字节不是 status，直接处理
        if frame.cmd_id in (
            CTRL_CMD_WORK_STATE_CHANGED,
            CTRL_CMD_SOC_SESSION_START,
            CTRL_CMD_SOC_MEASURE_EXEC,
            CTRL_CMD_SOC_SESSION_RESULT,
        ):
            if frame.cmd_id == CTRL_CMD_WORK_STATE_CHANGED:
                self._apply_soothe_work_state(frame)
            elif frame.cmd_id == CTRL_CMD_SOC_SESSION_START:
                self._apply_soothe_session_start(frame)
            elif frame.cmd_id == CTRL_CMD_SOC_MEASURE_EXEC:
                self._apply_soothe_measure_exec(frame)
            elif frame.cmd_id == CTRL_CMD_SOC_SESSION_RESULT:
                self._apply_soothe_session_result(frame)
            return

        status = frame.payload[0]
        if status != 0x00:
            return

        if frame.cmd_id == CTRL_CMD_CALM_MUSIC_SELECT and len(frame.payload) >= 2:
            self.cmb_calm_music.setCurrentIndex(self.cmb_calm_music.findData(frame.payload[1]))
            return

        if frame.cmd_id == CTRL_CMD_STATUS_GET and len(frame.payload) >= 8:
            _, pwr, ws, bt, vol, mode, enabled_mask, us_mask = frame.payload[:8]
            self.sp_volume.setValue(int(vol))
            self._set_mode_combo(mode)
            self.chk_music.setChecked(bool(enabled_mask & 0x01))
            self.chk_owner.setChecked(bool(enabled_mask & 0x02))
            self.chk_us.setChecked(bool(enabled_mask & 0x04))
            self.chk_snack.setChecked(bool(enabled_mask & 0x08))
            # 充电状态（byte8），电池百分比来自标准 Battery Service
            chg = frame.payload[8] if len(frame.payload) >= 9 else 0
            self.ctrl._charging = chg
            bat = getattr(self.ctrl, '_bat_percent', 0)
            icon = self._battery_icon(bat, chg)
            self.lbl_charging.setText(f"{icon} {bat}%")
            if chg:
                self.lbl_charging.setStyleSheet("color: #00FF00; font-weight: bold;")
            else:
                self.lbl_charging.setStyleSheet("color: #FFFFFF;")
            return

        if frame.cmd_id == CTRL_CMD_CALM_MODE_GET and len(frame.payload) >= 2:
            mode = frame.payload[1]
            self._set_mode_combo(mode)
            self.lbl_mode_query.setText(f"模式查询结果：mode={mode}")
            return

        if frame.cmd_id == CTRL_CMD_CALM_STRATEGY_GET and len(frame.payload) >= 4:
            p = frame.payload
            idx = 1
            mode = p[idx]
            idx += 1
            enabled = p[idx]
            idx += 1
            m_cnt = p[idx]
            idx += 1
            if m_cnt > 4 or idx + m_cnt + 1 > len(p):
                return
            measure_order = list(p[idx : idx + m_cnt])
            idx += m_cnt
            u_cnt = p[idx]
            idx += 1
            if u_cnt > 3 or idx + u_cnt > len(p):
                return
            us_order = list(p[idx : idx + u_cnt])

            self._set_mode_combo(mode)
            self._set_strategy_mode_combo(mode)
            self.chk_music.setChecked(bool(enabled & 0x01))
            self.chk_owner.setChecked(bool(enabled & 0x02))
            self.chk_us.setChecked(bool(enabled & 0x04))
            self.chk_snack.setChecked(bool(enabled & 0x08))
            self.ed_measure_order.setText(",".join(str(v) for v in measure_order))
            self.ed_us_order.setText(",".join(str(v) for v in us_order))
            measure_names = [self._measure_name(v) for v in measure_order]
            us_names = [self._us_name(v) for v in us_order]
            mode_name = "自动" if mode == 0 else ("手动" if mode == 1 else f"未知({mode})")
            self.lbl_strategy_query.setText(
                f"策略查询结果({mode_name})："
                f"enabledMask=0x{enabled:02X} "
                f"measureOrder={measure_order}{measure_names} "
                f"usOrder={us_order}{us_names}"
            )
            return

        if frame.cmd_id in (CTRL_CMD_REWARD_FLAG_SET, CTRL_CMD_REWARD_FLAG_GET) and len(frame.payload) >= 2:
            enabled = frame.payload[1]
            self.chk_reward.setChecked(bool(enabled))
            self.lbl_reward_query.setText(
                f"零食奖励开关：{'开启' if enabled else '关闭'}"
            )
            return

        if frame.cmd_id == CTRL_CMD_CALM_RECORD_GET:
            self._apply_record_rsp(frame)
            return

        if frame.cmd_id == CTRL_CMD_CALM_RECORD_DELETE:
            self._apply_record_del_rsp(frame)
            return

    def _init_soothe_display(self) -> None:
        self._soothe_session_id = 0
        self._soothe_measure_idx = 0
        self._soothe_result_pending = False

    WORK_STATE_NAMES = {
        0: "OFF",
        1: "监测中",
        2: "识别中",
        3: "执行中",
        4: "休息中",
    }

    WORK_REASON_NAMES = {
        0: "power_on",
        1: "bark_detected",
        2: "acting",
        3: "success_rest",
        4: "fail_rest",
        5: "rest_done",
        6: "post_measure",
        7: "identify_timeout",
        8: "post_measure_bark",
    }

    MEASURE_NAMES = {
        1: "音乐",
        2: "主人录音",
        3: "超声",
        4: "零食投喂",
    }

    US_SUB_NAMES = {
        1: "25KHz",
        2: "30KHz",
        3: "双频",
    }

    def _apply_soothe_work_state(self, frame: CtrlFrame) -> None:
        p = frame.payload
        if len(p) >= 2:
            ws = p[0]
            reason = p[1]
            ws_name = self.WORK_STATE_NAMES.get(ws, f"未知({ws})")
            reason_name = self.WORK_REASON_NAMES.get(reason, f"未知({reason})")
            self.lbl_soothe_state.setText(f"状态：{ws_name} (reason={reason_name})")
            if ws == 4:  # RESTING — 安抚结束
                self.lbl_soothe_measure.setText("当前措施：- (会话结束)")

    def _apply_soothe_session_start(self, frame: CtrlFrame) -> None:
        p = frame.payload
        if len(p) >= 8:
            sid = int.from_bytes(p[0:4], "little", signed=False)
            ts = int.from_bytes(p[4:8], "little", signed=False)
            self._soothe_session_id = sid
            self._soothe_measure_idx = 0
            self._soothe_result_pending = True
            self.lbl_soothe_session.setText(f"会话：#{sid} 开始 @{ts}")
            self.lbl_soothe_measure.setText("当前措施：准备执行...")
            self.lbl_soothe_result.setText("结果：等待中...")

    def _apply_soothe_measure_exec(self, frame: CtrlFrame) -> None:
        p = frame.payload
        if len(p) >= 11:
            sid = int.from_bytes(p[0:4], "little", signed=False)
            step = p[4]
            measure = p[5]
            sub = p[6]
            m_name = self.MEASURE_NAMES.get(measure, f"未知({measure})")
            if measure == 3 and sub in self.US_SUB_NAMES:
                m_name += f" ({self.US_SUB_NAMES[sub]})"
            self._soothe_measure_idx = step
            self.lbl_soothe_measure.setText(f"当前措施：第{step+1}步 — {m_name}")

    def _apply_soothe_session_result(self, frame: CtrlFrame) -> None:
        p = frame.payload
        if len(p) >= 11:
            sid = int.from_bytes(p[0:4], "little", signed=False)
            result = p[4]
            ok_measure = p[9]
            reward = p[11] if len(p) >= 12 else 0
            result_str = "✅ 成功" if result == 1 else "❌ 失败"
            if result == 1 and reward:
                result_str += " 🦴含零食奖励"
            m_name = self.MEASURE_NAMES.get(ok_measure, f"未知({ok_measure})")
            self._soothe_result_pending = False
            self.lbl_soothe_result.setText(f"结果：{result_str} (有效措施={m_name})")

    def _init_record_state(self) -> None:
        self._rec_entries = []       # 当前记录的 entry 列表 [(type, ts_str), ...]
        self._rec_session_id = 0     # 当前记录的 session_id（用于删除）
        self._rec_total = 0          # 本条记录总 entry 数
        self._rec_received = 0       # 已收到 entry 数

    def _send_record_get(self) -> None:
        self._init_record_state()
        self.txt_record_detail.clear()
        self.lbl_record_info.setText("正在获取安抚记录...")
        self._send(CTRL_CMD_CALM_RECORD_GET, b"", "CALM_RECORD_GET")

    def _send_record_del(self) -> None:
        sid = getattr(self, "_rec_session_id", 0)
        payload = bytes([sid & 0xFF])
        self._send(CTRL_CMD_CALM_RECORD_DELETE, payload, f"CALM_RECORD_DELETE session_id={sid}")

    @staticmethod
    def _record_type_name(t: int) -> str:
        names = {
            0x01: "BARK",
            0x02: "MUSIC",
            0x03: "OWNER",
            0x04: "US_25K",
            0x05: "US_30K",
            0x06: "US_DUAL",
            0x07: "SNACK",
            0x10: "SUCCESS",
            0x11: "FAIL",
        }
        return names.get(t, f"UNKNOWN(0x{t:02X})")

    @staticmethod
    def _battery_icon(percent: int, charging: bool) -> str:
        if charging:
            return "🔌"
        if percent >= 80:
            return "🟢"
        if percent >= 30:
            return "🟡"
        return "🔴"

    def _set_mode_combo(self, mode: int) -> None:
        idx = self.cmb_mode.findData(int(mode))
        if idx >= 0:
            self.cmb_mode.setCurrentIndex(idx)

    def _set_strategy_mode_combo(self, mode: int) -> None:
        idx = self.cmb_strategy_mode.findData(int(mode))
        if idx >= 0:
            self.cmb_strategy_mode.setCurrentIndex(idx)

    def _apply_record_rsp(self, frame: CtrlFrame) -> None:
        p = frame.payload
        if len(p) == 1 and p[0] == 0x00:
            self.lbl_record_info.setText("记录信息：无更多安抚记录")
            self.txt_record_detail.clear()
            return

        # 格式 9 字节: [status, entryIdx, totalEntries, session_id(1), type, ts(4)]
        # 最后一条结果条目（SUCCESS/FAIL）为 10 字节，末尾追加 reward(1)
        if len(p) >= 9 and p[0] == 0x00:
            entry_idx = p[1]
            total_entries = p[2]
            session_id = p[3]
            entry_type = p[4]
            ts = int.from_bytes(p[5:9], "little", signed=False)
            reward = p[9] if len(p) >= 10 else 0
            is_last = (entry_idx + 1) >= total_entries
            ts_str = datetime.datetime.fromtimestamp(ts).strftime("%H:%M:%S")

            if entry_idx == 0:
                self._init_record_state()
                self._rec_total = total_entries
                self._rec_session_id = session_id
                self.txt_record_detail.clear()

            self._rec_received = entry_idx + 1
            type_name = self._record_type_name(entry_type)
            self._rec_entries.append((type_name, ts_str))

            # 更新显示
            lines = []
            for i, (tn, ts_s) in enumerate(self._rec_entries):
                icon = "🐶" if tn == "BARK" else (
                       "✅" if tn == "SUCCESS" else (
                       "❌" if tn == "FAIL" else (
                       "🎵" if tn in ("MUSIC", "OWNER") else "📡")))
                lines.append(f"  {icon} [{i}] {tn}  @{ts_s}")
            if is_last and reward:
                lines.append("  🦴 本次安抚成功附带零食投喂奖励")
            self.txt_record_detail.setText("\n".join(lines))

            info = f"记录信息：第 {entry_idx+1}/{total_entries} 条, session_id={session_id}"
            if is_last:
                info += " (记录完整)"
            self.lbl_record_info.setText(info)
            return

        self.lbl_record_info.setText(f"记录信息：异常响应 payload={p.hex()}")

    def _apply_record_del_rsp(self, frame: CtrlFrame) -> None:
        p = frame.payload
        if len(p) >= 1 and p[0] == 0x00:
            self.lbl_record_info.setText("记录信息：已删除")
            self.txt_record_detail.clear()
            self._init_record_state()
            return
        self.lbl_record_info.setText("记录信息：删除失败")

    def _send_strategy_get(self) -> None:
        mode = int(self.cmb_strategy_mode.currentData())
        payload = bytes([mode])
        self._send(CTRL_CMD_CALM_STRATEGY_GET, payload, f"CALM_STRATEGY_GET mode={mode}")

    @staticmethod
    def _measure_name(v: int) -> str:
        return {1: "music", 2: "owner_voice", 3: "ultrasonic", 4: "snack_feed"}.get(v, f"unknown({v})")

    @staticmethod
    def _us_name(v: int) -> str:
        return {1: "25k", 2: "30k", 3: "25k+30k"}.get(v, f"unknown({v})")

    def closeEvent(self, event) -> None:
        self.ctrl.stop()
        super().closeEvent(event)


def apply_dark_theme(app: QtWidgets.QApplication) -> None:
    app.setStyle("Fusion")
    palette = QtGui.QPalette()
    palette.setColor(QtGui.QPalette.Window, QtGui.QColor(36, 38, 44))
    palette.setColor(QtGui.QPalette.WindowText, QtGui.QColor(220, 220, 220))
    palette.setColor(QtGui.QPalette.Base, QtGui.QColor(28, 30, 34))
    palette.setColor(QtGui.QPalette.AlternateBase, QtGui.QColor(45, 48, 56))
    palette.setColor(QtGui.QPalette.ToolTipBase, QtGui.QColor(220, 220, 220))
    palette.setColor(QtGui.QPalette.ToolTipText, QtGui.QColor(220, 220, 220))
    palette.setColor(QtGui.QPalette.Text, QtGui.QColor(220, 220, 220))
    palette.setColor(QtGui.QPalette.Button, QtGui.QColor(58, 62, 72))
    palette.setColor(QtGui.QPalette.ButtonText, QtGui.QColor(220, 220, 220))
    palette.setColor(QtGui.QPalette.Highlight, QtGui.QColor(90, 140, 255))
    palette.setColor(QtGui.QPalette.HighlightedText, QtGui.QColor(240, 240, 240))
    app.setPalette(palette)


def parse_args():
    parser = argparse.ArgumentParser(description="BLE 可视化控制工具（PyQt 夜间模式）")
    parser.add_argument(
        "--ble-address", default="", help="BLE MAC 地址，可在界面里再修改"
    )
    return parser.parse_args()


def main():
    args = parse_args()
    app = QtWidgets.QApplication(sys.argv)
    apply_dark_theme(app)
    controller = BleController()
    controller.start()
    win = MainWindow(controller, args.ble_address)
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
