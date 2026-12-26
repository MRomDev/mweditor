import struct
import os
import time
import gc
from enum import Enum
from dataclasses import dataclass

@dataclass
class Vector3:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    # Addition: v1 + v2
    def __add__(self, other):
        return Vector3(self.x + other.x, self.y + other.y, self.z + other.z)

    # Subtraction: v1 - v2
    def __sub__(self, other):
        return Vector3(self.x - other.x, self.y - other.y, self.z - other.z)

    # Scalar multiplication: v1 * 5
    def __mul__(self, scalar: float):
        return Vector3(self.x * scalar, self.y * scalar, self.z * scalar)

@dataclass
class Vector4:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    w: float = 0.0

    @classmethod
    def from_v3(cls, v3: Vector3, w: float = 1.0):
        """Creates Vector4 based on Vector3 and w value."""
        return cls(v3.x, v3.y, v3.z, w)

    def __add__(self, other):
        return Vector4(self.x + other.x, self.y + other.y, self.z + other.z, self.w + other.w)

@dataclass
class Color:
    r: float = 1.0
    g: float = 1.0
    b: float = 1.0
    a: float = 1.0

@dataclass
class Transform:
    pos: Vector3
    rot: Vector4
    scale: Vector3
    layer: str = "Default"

class DataType(Enum):
    FLOAT = bytes([0xFF, 0x6B, 0xD7, 0x3E, 0x6E])
    STRING = bytes([0xFF, 0xEE, 0xF1, 0xE9, 0xFD])
    INT = bytes([0xFF, 0x56, 0x08, 0xA8, 0xE2])
    BOOL = bytes([0XFF, 0X9C, 0X7C, 0X4D, 0XAD])
    COLOR = bytes([0xFF, 0x31, 0x4B, 0xCF, 0x32])
    VECTOR = bytes([0xFF, 0x46, 0xDC, 0x66, 0xEC])
    TRANSFORM = bytes([0xFF, 0x76, 0xFA, 0x7A, 0x09])
    LIST = bytes([0x53, 0xFF, 0xEE, 0xF1, 0xE9, 0xFD])
    DICTIONARY = bytes([0x52, 0xFF, 0xEE, 0xF1, 0xE9, 0xFD, 0xEE, 0xF1, 0xE9, 0xFD])


class ES2Reader:
    def __init__(self):
        # Set by read_bytes/read_file: None if the whole file was read, else why not
        # (empty, not an ES2 save, cut off). The caller must not save such a file back.
        self.last_problem = None

    def _process_element(self, ba):
        """Internal method to process a single element of byte array"""
        # element logic
        elementName = bytes(ba[2:ba[1] + 2]).decode("utf-8")
        dataTypeBytes = []
        dataBytes = []

        if ba[ba[1] + 6] == 0xFF:
            dataTypeBytes = ba[ba[1] + 6: ba[1] + 11]
            dataBytes = ba[ba[1] + 11: len(ba) - 1]
        elif ba[ba[1] + 6] == 0x52:
            dataTypeBytes = ba[ba[1] + 6: ba[1] + 16]
            dataBytes = ba[ba[1] + 16: len(ba) - 1]
        elif ba[ba[1] + 6] == 0x53:
            dataTypeBytes = ba[ba[1] + 6: ba[1] + 12]
            dataBytes = ba[ba[1] + 12: len(ba) - 1]
        else:
            dataBytes = ba[ba[1] + 6 : len(ba) - 1]
        type_name = "UNKNOWN"

        for dtype in DataType:
            if bytes(dataTypeBytes).hex() == bytes(dtype.value).hex():
                type_name = dtype.name
                break

        value = None  # Instead of NULL

        try:
            if type_name == "FLOAT":
                value = struct.unpack("<f", bytes(dataBytes))[0]
            elif type_name == "INT":
                value = struct.unpack("<i", bytes(dataBytes))[0]
            elif type_name == "BOOL":
                value = struct.unpack("<?", bytes(dataBytes))[0]
            elif type_name == "STRING":
                value = bytes(dataBytes[1: len(dataBytes)]).decode("utf-8")
            elif type_name == "COLOR":
                r = struct.unpack("<f", bytes(dataBytes[0: 4]))[0]
                g = struct.unpack("<f", bytes(dataBytes[4: 8]))[0]
                b = struct.unpack("<f", bytes(dataBytes[8: 12]))[0]
                a = struct.unpack("<f", bytes(dataBytes[12: 16]))[0]
                value = Color(r, g, b, a)
            elif type_name == "VECTOR":
                x = struct.unpack("<f", bytes(dataBytes[0: 4]))[0]
                y = struct.unpack("<f", bytes(dataBytes[4: 8]))[0]
                z = struct.unpack("<f", bytes(dataBytes[8: 12]))[0]
                value = Vector3(x, y, z)
            elif type_name == "TRANSFORM":
                # Unpack Transform
                px = struct.unpack("<f", bytes(dataBytes[1: 5]))[0]
                py = struct.unpack("<f", bytes(dataBytes[5: 9]))[0]
                pz = struct.unpack("<f", bytes(dataBytes[9: 13]))[0]
                rx = struct.unpack("<f", bytes(dataBytes[13: 17]))[0]
                ry = struct.unpack("<f", bytes(dataBytes[17: 21]))[0]
                rz = struct.unpack("<f", bytes(dataBytes[21: 25]))[0]
                rw = struct.unpack("<f", bytes(dataBytes[25: 29]))[0]
                sx = struct.unpack("<f", bytes(dataBytes[29: 33]))[0]
                sy = struct.unpack("<f", bytes(dataBytes[33: 37]))[0]
                sz = struct.unpack("<f", bytes(dataBytes[37: 41]))[0]
                layer = bytes(dataBytes[42: len(dataBytes)]).decode("utf-8")
                #value = [(px, py, pz), (rx, ry, rz, rw), (sx, sy, sz), layer]
                value = Transform(Vector3(px, py, pz), Vector4(rx, ry, rz, rw), Vector3(sx, sy, sz), layer)
            elif type_name == "LIST":
                listDataBytes = dataBytes[5: len(dataBytes)]
                listLength = struct.unpack("<i", bytes(dataBytes[1: 5]))[0]
                if listLength > 0:
                    bytePosList = 1
                    nextSizeByte = listDataBytes[0]
                    listElementByte = []
                    value = []
                    while bytePosList < len(listDataBytes):
                        if nextSizeByte < bytePosList:
                            nextSizeByte = bytePosList + listDataBytes[bytePosList]
                            value.append(bytes(listElementByte).decode("utf-8"))
                            listElementByte = []
                        else:
                            listElementByte.append(listDataBytes[bytePosList])
                        bytePosList += 1
                    value.append(bytes(listElementByte).decode("utf-8"))
                else:
                    value = []
            elif type_name == "DICTIONARY":
                listDataBytes = dataBytes[6: len(dataBytes)]
                listLength = struct.unpack("<i", bytes(dataBytes[2: 6]))[0]
                if listLength > 0:
                    bytePosList = 1
                    nextSizeByte = listDataBytes[0]
                    listElementByte = []
                    value = {}
                    keyText = ""
                    elementText = ""
                    key = True
                    while bytePosList < len(listDataBytes):
                        if nextSizeByte < bytePosList:
                            nextSizeByte = bytePosList + listDataBytes[bytePosList]
                            if key:
                                keyText = bytes(listElementByte).decode("utf-8")
                                key = False
                            else:
                                elementText = bytes(listElementByte).decode("utf-8")
                                key = True
                                value[keyText] = elementText
                            listElementByte = []
                        else:
                            listElementByte.append(listDataBytes[bytePosList])
                        bytePosList += 1
                    if key:
                        keyText = bytes(listElementByte).decode("utf-8")
                        key = False
                    else:
                        elementText = bytes(listElementByte).decode("utf-8")
                        key = True
                        value[keyText] = elementText
                else:
                    value = {}  # Empty dict
            elif type_name == "UNKNOWN":
                value = ba
        except Exception as e:
            # print(f"Error parsing element {elementName}: {e}")
            return elementName, None

        return elementName, value, type_name

    def _bytearr_from_string(self, strVal):
        if not isinstance(strVal, str):
            strVal = str(strVal)
        strDataArrayT = strVal.encode("utf-8")
        strDataArray = [len(strDataArrayT)]
        strDataArray.extend(strDataArrayT)
        return strDataArray

    def save_file(self, data: dict, filepath: str) -> int:
        saveByteArray = []
        for key, content in data.items():
            val = content["value"]
            dtype = content["type"]
            if dtype == "FLOAT":
                elementByteArray = [0x7E, len(key)]
                elementByteArray.extend(bytearray(key.encode("utf-8")))
                dataByteArray = [0xFF, 0x6B, 0xD7, 0x3E, 0x6E]
                dataByteArray.extend(struct.pack('<f', float(val)))
                dataByteArray.extend([0x7B])
                dataLengthArray = struct.pack('<i', len(dataByteArray))
                elementByteArray.extend(dataLengthArray)
                elementByteArray.extend(dataByteArray)
                saveByteArray.extend(elementByteArray)
                # print(f"{key}: {dtype} saved!")
            if dtype == "INT":
                elementByteArray = [0x7E, len(key)]
                elementByteArray.extend(bytearray(key.encode("utf-8")))
                dataByteArray = [0xFF, 0x56, 0x08, 0xA8, 0xE2]
                dataByteArray.extend(struct.pack('<i', int(val)))
                dataByteArray.extend([0x7B])
                dataLengthArray = struct.pack('<i', len(dataByteArray))
                elementByteArray.extend(dataLengthArray)
                elementByteArray.extend(dataByteArray)
                saveByteArray.extend(elementByteArray)
                # print(f"{key}: {dtype} saved!")
            if dtype == "STRING":
                elementByteArray = [0x7E, len(key)]
                elementByteArray.extend(bytearray(key.encode("utf-8")))
                dataByteArray = [0xFF, 0xEE, 0xF1, 0xE9, 0xFD]
                dataByteArray.extend(self._bytearr_from_string(val))
                dataByteArray.extend([0x7B])
                dataLengthArray = struct.pack('<i', len(dataByteArray))
                elementByteArray.extend(dataLengthArray)
                elementByteArray.extend(dataByteArray)
                saveByteArray.extend(elementByteArray)
                # print(f"{key}: {dtype} saved!")
            if dtype == "BOOL":
                elementByteArray = [0x7E, len(key)]
                elementByteArray.extend(bytearray(key.encode("utf-8")))
                dataByteArray = [0xFF, 0x9C, 0x7C, 0x4D, 0xAD]
                dataByteArray.extend([0x01] if val else [0x00])
                dataByteArray.extend([0x7B])
                dataLengthArray = struct.pack('<i', len(dataByteArray))
                elementByteArray.extend(dataLengthArray)
                elementByteArray.extend(dataByteArray)
                saveByteArray.extend(elementByteArray)
                # print(f"{key}: {dtype} saved!")
            if dtype == "COLOR":
                elementByteArray = [0x7E, len(key)]
                elementByteArray.extend(bytearray(key.encode("utf-8")))
                dataByteArray = [0xFF, 0x31, 0x4B, 0xCF, 0x32]
                dataByteArray.extend(struct.pack('<f', float(val.r)))
                dataByteArray.extend(struct.pack('<f', float(val.g)))
                dataByteArray.extend(struct.pack('<f', float(val.b)))
                dataByteArray.extend(struct.pack('<f', float(val.a)))
                dataByteArray.extend([0x7B])
                dataLengthArray = struct.pack('<i', len(dataByteArray))
                elementByteArray.extend(dataLengthArray)
                elementByteArray.extend(dataByteArray)
                saveByteArray.extend(elementByteArray)
                # print(f"{key}: {dtype} saved!")
            if dtype == "VECTOR":
                elementByteArray = [0x7E, len(key)]
                elementByteArray.extend(bytearray(key.encode("utf-8")))
                dataByteArray = [0xFF, 0x46, 0xDC, 0x66, 0xEC]
                dataByteArray.extend(struct.pack('<f', float(val.x)))
                dataByteArray.extend(struct.pack('<f', float(val.y)))
                dataByteArray.extend(struct.pack('<f', float(val.z)))
                dataByteArray.extend([0x7B])
                dataLengthArray = struct.pack('<i', len(dataByteArray))
                elementByteArray.extend(dataLengthArray)
                elementByteArray.extend(dataByteArray)
                saveByteArray.extend(elementByteArray)
                # print(f"{key}: {dtype} saved!")
            if dtype == "TRANSFORM":
                elementByteArray = [0x7E, len(key)]
                elementByteArray.extend(bytearray(key.encode("utf-8")))
                dataByteArray = [0xFF, 0x76, 0xFA, 0x7A, 0x09]
                dataByteArray.extend([0x04])
                dataByteArray.extend(struct.pack('<f', float(val.pos.x)))
                dataByteArray.extend(struct.pack('<f', float(val.pos.y)))
                dataByteArray.extend(struct.pack('<f', float(val.pos.z)))
                dataByteArray.extend(struct.pack('<f', float(val.rot.x)))
                dataByteArray.extend(struct.pack('<f', float(val.rot.y)))
                dataByteArray.extend(struct.pack('<f', float(val.rot.z)))
                dataByteArray.extend(struct.pack('<f', float(val.rot.w)))
                dataByteArray.extend(struct.pack('<f', float(val.scale.x)))
                dataByteArray.extend(struct.pack('<f', float(val.scale.y)))
                dataByteArray.extend(struct.pack('<f', float(val.scale.z)))
                dataByteArray.extend(self._bytearr_from_string(val.layer))
                dataByteArray.extend([0x7B])
                dataLengthArray = struct.pack('<i', len(dataByteArray))
                elementByteArray.extend(dataLengthArray)
                elementByteArray.extend(dataByteArray)
                saveByteArray.extend(elementByteArray)
                # print(val.layer)
                # print(f"{key}: {dtype} saved!")
            if dtype == "LIST":
                elementByteArray = [0x7E, len(key)]
                elementByteArray.extend(bytearray(key.encode("utf-8")))
                dataByteArray = [0x53, 0xFF, 0xEE, 0xF1, 0xE9, 0xFD]
                dataByteArray.extend([0x00])
                dataByteArray.extend(struct.pack('<i', len(val)))
                for v in val:
                    dataByteArray.extend(self._bytearr_from_string(v))
                dataByteArray.extend([0x7B])
                dataLengthArray = struct.pack('<i', len(dataByteArray))
                elementByteArray.extend(dataLengthArray)
                elementByteArray.extend(dataByteArray)
                saveByteArray.extend(elementByteArray)
                # print(f"{key}: {dtype} saved!")
            if dtype == "DICTIONARY":
                elementByteArray = [0x7E, len(key)]
                elementByteArray.extend(bytearray(key.encode("utf-8")))
                dataByteArray = [0x52, 0xFF, 0xEE, 0xF1, 0xE9, 0xFD, 0xEE, 0xF1, 0xE9, 0xFD]
                dataByteArray.extend([0x00, 0x00])
                dataByteArray.extend(struct.pack('<i', len(val)))
                for k, v in val.items():
                    dataByteArray.extend(self._bytearr_from_string(k))
                    dataByteArray.extend(self._bytearr_from_string(v))
                dataByteArray.extend([0x7B])
                dataLengthArray = struct.pack('<i', len(dataByteArray))
                elementByteArray.extend(dataLengthArray)
                elementByteArray.extend(dataByteArray)
                saveByteArray.extend(elementByteArray)
                # print(f"{key}: {dtype} saved!")
            if dtype == "UNKNOWN":
                saveByteArray.extend(val)
                # print(f"{key}: {dtype} saved!")
        max_attempts = 5
        delay = 0.05
        for attempt in range(max_attempts):
            try:
                f = open(filepath, "wb")
                try:
                    f.write(bytearray(saveByteArray))
                    f.flush()
                    try:
                        os.fsync(f.fileno())
                    except OSError:
                        pass
                finally:
                    f.close()
                del f
                gc.collect()
                return 1
            except PermissionError as e:
                if attempt == max_attempts - 1:
                    raise e
                time.sleep(delay)
            except Exception as e:
                if attempt == max_attempts - 1:
                    raise e
                time.sleep(delay)
        return 0
    def read_bytes(self, data: bytes) -> dict:
        """Parses bytes or bytearray object and returns a dictionary"""
        ba = bytearray(data)
        elementBA = []
        bytePos = 0
        elementsArray = {}
        sectionStarted = False
        sectionEnd = 0
        self.last_problem = None
        broken = False

        while bytePos < len(ba):
            # Check for section start (0x7E)
            if ba[bytePos] == 0x7E and not sectionStarted:
                sectionStarted = True

                # Calculate section end based on offset and data inside
                try:
                    offset_val = \
                    struct.unpack("<i", bytes(ba[bytePos + ba[bytePos + 1] + 2: bytePos + ba[bytePos + 1] + 6]))[0]
                    sectionEnd = bytePos + ba[bytePos + 1] + 5 + offset_val
                except struct.error:
                    broken = True
                    break

                elementBA = [ba[bytePos]]
                bytePos = bytePos + 1
                continue

            # Check for section end (0x7B)
            elif ba[bytePos] == 0x7B and sectionStarted and sectionEnd == bytePos:
                sectionStarted = False
                elementBA.append(ba[bytePos])

                # Process found element
                name, val, type_str = self._process_element(elementBA)

                if name:
                    # SAVE AS DICTIONARY
                    elementsArray[name] = {
                        "value": val,
                        "type": type_str
                    }

                bytePos = bytePos + 1
                continue

            if sectionStarted:
                elementBA.append(ba[bytePos])

            bytePos = bytePos + 1

        if not ba:
            self.last_problem = "the file is empty"
        elif not elementsArray:
            self.last_problem = "this is not an ES2 save file (no values found)"
        elif broken or sectionStarted:
            self.last_problem = (f"the file is cut off or damaged after {len(elementsArray)} values "
                                 f"(at byte {bytePos} of {len(ba)})")
        return elementsArray

    def read_file(self, filepath: str) -> dict:
        """Reads file from disk and returns parsed dictionary"""
        max_attempts = 5
        delay = 0.05
        data = None
        for attempt in range(max_attempts):
            try:
                f = open(filepath, "rb")
                try:
                    data = f.read()
                finally:
                    f.close()
                del f
                gc.collect()
                break
            except PermissionError as e:
                if attempt == max_attempts - 1:
                    raise e
                time.sleep(delay)
            except FileNotFoundError:
                return {}
            except Exception as e:
                if attempt == max_attempts - 1:
                    raise e
                time.sleep(delay)

        if data is None:
            return {}
        return self.read_bytes(data)