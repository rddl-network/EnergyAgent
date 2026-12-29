#!/usr/bin/env python3
import binascii
from Crypto.Cipher import AES
from Crypto.Util import Counter

# ==== CONFIG ====
GUEK = bytes.fromhex("1744D0C39EBEE39753B2446AF7568ADE")
GUEK = bytes.fromhex("5913F89BDEDBF557D3A2C85442856C98")

frame_hex = """
7E A0 69 CF 00 02 00 23 13 10 33 E6 E7 00 DB 08
53 4D 53 67 70 99 57 27 4F 20 02 25 20 CE 08 69
1D D6 C4 9E 8D 39 8D 16 B1 58 B6 AB 33 52 FF 14
A0 90 30 22 E6 9F EE E9 73 7A F0 6D 9E 86 9D 4C
C9 0A 73 8E A5 7D 52 52 C2 5F 91 96 0B 63 85 38
C8 CD 6A AA F2 76 19 B0 60 F5 3C 9A 5F 6F D6 9B
A1 76 EF 64 B8 35 2B 36 67 35 7E
"""
frame_hex = """
7e 7e 20 67
4f 02 23 13 7b 71 66 67 00 5b 08 49 53 4b 69 74
5d 27 20 4f 20 00 01 4d 4c 2c 63 13 60 39 64 4b
56 0b 09 15 6b 3e 1d 30 64 6b 29 30 29 6f 70 76
74 6c 36 69 59 06 29 62 44 0a 38 3c 5c 04 2a 6b
2b 0d 22 18 46 14 6d 78 31 44 7e
"""

# ==== CRC16/X25 ====
def crc16_x25(data: bytes):
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0x8408
            else:
                crc >>= 1
    return (~crc) & 0xFFFF


# ==== Main decryptor ====
def decrypt_wienernetze(frame: bytes, key: bytes):
    if frame[0] != 0x7E or frame[-1] != 0x7E:
        raise ValueError("Frame delimiters incorrect")

    datalen = len(frame)
    expected = frame[2] + 2
    if datalen != expected:
        print(f"[!] Length mismatch: got {datalen}, expected {expected}")

    # --- CRC Check ---
    calc_crc = crc16_x25(frame[1:-3])
    recv_crc = frame[-3] | (frame[-2] << 8)
    if calc_crc != recv_crc:
        print(f"[!] CRC mismatch: {calc_crc:04X} != {recv_crc:04X}")
    else:
        print(f"[+] CRC OK ({calc_crc:04X})")

    # --- Detect Meter Type ---
    offset = 0
    ident = bytes(frame[16:19])
    if b"SMS" in ident:
        print("Detected Siemens IM150/IM350/IM351")
    elif b"ISK" in ident:
        print("Detected Iskra AM550 → applying offset -2")
        offset = -2
    elif b"LGZgs" in ident:
        print("Detected Landis+Gyr E450 → applying offset -2")
        offset = -2
    else:
        print(f"Unknown vendor ID {ident.hex()} (no offset)")

    # --- Build Nonce (16 bytes, DLMS AES-CTR) ---
    nonce = bytearray(16)
    nonce[0:8] = frame[16 + offset : 24 + offset]   # SystemTitle
    nonce[8:12] = frame[26 + offset : 30 + offset]  # InvocationCounter
    nonce[15] = 0x02                                # DLMS CTR spec byte

    # --- Ciphertext extraction ---
    msglen = datalen - 33 - offset
    ciphertext = frame[30 + offset : 30 + offset + msglen]

    # --- AES-CTR decrypt with full 128-bit IV ---
    ctr = Counter.new(128, initial_value=int.from_bytes(nonce, 'big'))
    cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
    plaintext = cipher.decrypt(ciphertext)

    print("Nonce:", nonce.hex())
    print("Plaintext:", plaintext.hex())

    # --- Basic pattern validation ---
    if not (plaintext[0] == 0x0F and plaintext[-5] == 0x06):
        print("[!] Decryption warning: pattern mismatch — key may be wrong or data misaligned")
    else:
        print("[+] Plausible DLMS payload")

    # --- Helper to convert bytes → int ---
    def bytes_to_int(data, start, length):
        v = 0
        for i in range(start, start + length):
            v = (v << 8) + data[i]
        return v

    # --- OBIS-style positional decoding (as in ESPHome) ---
    if len(plaintext) > 40:
        active_energy_pos_raw = bytes_to_int(plaintext, msglen - 4 - 5 * 7, 4)
        active_energy_neg_raw = bytes_to_int(plaintext, msglen - 4 - 5 * 6, 4)
        reactive_energy_pos_raw = bytes_to_int(plaintext, msglen - 4 - 5 * 5, 4)
        reactive_energy_neg_raw = bytes_to_int(plaintext, msglen - 4 - 5 * 4, 4)
        active_power_pos = bytes_to_int(plaintext, msglen - 4 - 5 * 3, 4)
        active_power_neg = bytes_to_int(plaintext, msglen - 4 - 5 * 2, 4)
        reactive_power_pos = bytes_to_int(plaintext, msglen - 4 - 5 * 1, 4)
        reactive_power_neg = bytes_to_int(plaintext, msglen - 4 - 5 * 0, 4)

        active_energy_pos = (active_energy_pos_raw % 1000000) / 1000.0
        active_energy_neg = (active_energy_neg_raw % 1000000) / 1000.0
        reactive_energy_pos = (reactive_energy_pos_raw % 1000000) / 1000.0
        reactive_energy_neg = (reactive_energy_neg_raw % 1000000) / 1000.0

        print("\n--- Decoded Values ---")
        print(f"Active Energy +  : {active_energy_pos:.3f} kWh")
        print(f"Active Energy -  : {active_energy_neg:.3f} kWh")
        print(f"Reactive Energy +: {reactive_energy_pos:.3f} kVArh")
        print(f"Reactive Energy -: {reactive_energy_neg:.3f} kVArh")
        print(f"Active Power +   : {active_power_pos:.0f} W")
        print(f"Active Power -   : {active_power_neg:.0f} W")
        print(f"Reactive Power + : {reactive_power_pos:.0f} var")
        print(f"Reactive Power - : {reactive_power_neg:.0f} var")
    else:
        print("[!] Plaintext too short for OBIS decoding")


# ==== Run test ====
if __name__ == "__main__":
    frame = bytes(int(x, 16) for x in frame_hex.split())
    decrypt_wienernetze(frame, GUEK)